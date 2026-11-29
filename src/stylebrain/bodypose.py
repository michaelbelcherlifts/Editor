"""The body's joints in every frame of a clip, read by a local pose model (MediaPipe Pose Landmarker).

Both the lift reader (`lifts.py`) and the bodybuilding pose recognizer (`posing.py`) start here. The
model runs on the computer (CPU is fine: about 30 frames a second on a laptop at 360 pixels wide), it is
free, and its weights are downloaded once into `library/models/` (Apache 2.0). Needs the `people` extra:
`uv sync --extra people`.

A reading is saved next to the edit in `.stylebrain/pose/`, so a clip is read once.

Each frame holds the people found in it (`num_poses`, two by default). One person is followed through
the clip, the one who stays biggest and nearest the middle, so a spotter or a lifter walking past in the
back does not take over.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .edl import EditError
from .media import info, read_frames

MODELS = {
    "lite": "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "full": "pose_landmarker_full/float16/latest/pose_landmarker_full.task",
    "heavy": "pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task",
}
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
MODEL_DIR = Path("library") / "models"
FOLDER = Path(".stylebrain") / "pose"
PER_SECOND = 10.0
WIDTH = 360
CHUNK = 20.0

# MediaPipe's 33 landmarks: the ones used here.
NOSE, L_EYE, R_EYE, L_EAR, R_EAR = 0, 2, 5, 7, 8
L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST = 11, 12, 13, 14, 15, 16
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 23, 24, 25, 26, 27, 28
L_INDEX, R_INDEX, L_HEEL, R_HEEL, L_FOOT, R_FOOT = 19, 20, 29, 30, 31, 32
COUNT = 33


@dataclass
class Track:
    """One person through a clip. `image[i]` is (33, 4): x, y as shares of the frame width and height,
    z, and how visible the joint is (0 to 1). `world[i]` is (33, 3) in metres around the hips. A frame
    where the person was not found holds None."""
    video: str
    times: list[float]
    image: list = field(default_factory=list)
    world: list = field(default_factory=list)
    width: int = 0
    height: int = 0
    per_second: float = PER_SECOND

    def found(self) -> float:
        return sum(p is not None for p in self.image) / max(1, len(self.image))

    def to_json(self) -> dict:
        def q(a, n):
            return None if a is None else [[round(float(v), n) for v in row] for row in a]
        return {"video": self.video, "times": [round(t, 3) for t in self.times], "width": self.width,
                "height": self.height, "per_second": self.per_second,
                "image": [q(a, 4) for a in self.image], "world": [q(a, 4) for a in self.world]}

    @classmethod
    def from_json(cls, d: dict) -> "Track":
        import numpy as np
        arr = (lambda a: None if a is None else np.asarray(a, np.float32))
        return cls(d["video"], d["times"], [arr(a) for a in d["image"]], [arr(a) for a in d["world"]],
                   d.get("width", 0), d.get("height", 0), d.get("per_second", PER_SECOND))

    def series(self, joint: int, axis: int):
        """One coordinate of one joint over time (image coordinates), NaN where the person was lost."""
        import numpy as np
        return np.array([np.nan if p is None else p[joint, axis] for p in self.image], float)


def model_path(kind: str = "full") -> Path:
    if kind not in MODELS:
        raise EditError(f"the pose model is one of {', '.join(MODELS)}")
    p = MODEL_DIR / Path(MODELS[kind]).name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL + MODELS[kind], p)
    return p


def _landmarker(kind: str, people: int):
    try:
        import mediapipe as mp  # noqa: F401
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        raise EditError("reading body joints needs MediaPipe: run `uv sync --extra people`") from None
    opts = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model_path(kind))),
                                        running_mode=vision.RunningMode.VIDEO, num_poses=people,
                                        min_pose_detection_confidence=0.4, min_tracking_confidence=0.4)
    return vision.PoseLandmarker.create_from_options(opts)


def follow(frames_people: list[list], keep: int = 0) -> list:
    """Pick one person per frame from everyone found: the one nearest where the followed person was a
    moment ago, starting from the biggest. `frames_people[i]` is a list of (image, world) pairs.
    `keep` picks the n-th biggest person at the start instead (0 is the biggest)."""
    import numpy as np

    def middle(img):
        return np.array([np.nanmean(img[[L_SHOULDER, R_SHOULDER, L_HIP, R_HIP], 0]),
                         np.nanmean(img[[L_SHOULDER, R_SHOULDER, L_HIP, R_HIP], 1])])

    def size(img):
        return float(np.ptp(img[:, 1]) * max(np.ptp(img[:, 0]), 0.05))

    out, last = [], None
    for people in frames_people:
        if not people:
            out.append(None)
            continue
        if last is None:
            ranked = sorted(people, key=lambda p: size(p[0]), reverse=True)
            pick = ranked[min(keep, len(ranked) - 1)]
        else:
            pick = min(people, key=lambda p: float(np.linalg.norm(middle(p[0]) - last)) - 0.2 * size(p[0]))
            if float(np.linalg.norm(middle(pick[0]) - last)) > 0.35:
                # Everyone found is far from where the person was: they were lost, or it is another shot.
                pick = max(people, key=lambda p: size(p[0]))
        last = middle(pick[0])
        out.append(pick)
    return out


def read(video: str, start: float = 0.0, end: float | None = None, per_second: float = PER_SECOND,
         width: int = WIDTH, kind: str = "full", people: int = 2, keep: int = 0) -> Track:
    """Read the body joints of the main person in a clip."""
    import numpy as np

    i = info(video)
    end = i.duration if end is None else min(end, i.duration)
    if end - start < 0.2:
        raise EditError("that is too short to read")
    import mediapipe as mp
    found, times = [], []
    with _landmarker(kind, people) as landmarker:
        a, n = start, 0
        while a < end - 1e-6:
            b = min(a + CHUNK, end)
            try:
                frames = read_frames(video, a, b, fps=per_second, width=width)
            except EditError:
                break
            for k, f in enumerate(frames):
                t = a + k / per_second
                r = landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,
                                                         data=np.ascontiguousarray(f)), int(round(n * 1000 / per_second)))
                n += 1
                each = []
                for im, wo in zip(r.pose_landmarks or [], r.pose_world_landmarks or []):
                    each.append((np.array([[p.x, p.y, p.z, p.visibility] for p in im], np.float32),
                                 np.array([[p.x, p.y, p.z] for p in wo], np.float32)))
                found.append(each)
                times.append(round(t, 3))
            a = b
    picked = follow(found, keep)
    return Track(str(video), times, [p[0] if p else None for p in picked], [p[1] if p else None for p in picked],
                 i.width, i.height, per_second)


def cache_path(video: str, per_second: float, base: str | Path = ".") -> Path:
    p = Path(video)
    try:
        stamp = f"{p.stat().st_size}-{int(p.stat().st_mtime)}"
    except OSError:
        stamp = "x"
    key = hashlib.sha1(f"{p.resolve()}|{stamp}|{per_second}".encode()).hexdigest()[:10]
    return Path(base) / FOLDER / f"{p.stem}-{key}.json"


def load(video: str, per_second: float = PER_SECOND, base: str | Path = ".", fresh: bool = False, **kw) -> Track:
    """The joints of a whole clip, read once and then taken from the saved reading."""
    p = cache_path(video, per_second, base)
    if p.exists() and not fresh:
        return Track.from_json(json.loads(p.read_text()))
    track = read(video, per_second=per_second, **kw)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(track.to_json()))
    return track


def fill(x, longest: int = 5):
    """Fill short gaps (NaN) in a line by straight lines between the known points around them."""
    import numpy as np
    x = np.asarray(x, float).copy()
    bad = np.isnan(x)
    if bad.all() or not bad.any():
        return x
    idx = np.arange(len(x))
    filled = np.interp(idx, idx[~bad], x[~bad])
    # Only gaps up to `longest` samples are filled; longer ones stay unknown.
    run_start = None
    for k in range(len(x) + 1):
        if k < len(x) and bad[k]:
            run_start = k if run_start is None else run_start
        elif run_start is not None:
            if k - run_start <= longest and run_start > 0 and k < len(x):
                x[run_start:k] = filled[run_start:k]
            run_start = None
    return x


def from_npz(path: str | Path, video: str = "") -> Track:
    """A reading saved by data/pose-research/export_tracks.py (numbers only)."""
    import numpy as np
    d = np.load(path)
    img, wor = d["image"].astype(np.float32), d["world"].astype(np.float32)
    seen = ~np.isnan(img[:, 0, 0])
    w, h = (int(x) for x in d["size"])
    return Track(video or str(path), [float(t) for t in d["times"]], [img[i] if seen[i] else None for i in range(len(img))],
                 [wor[i] if seen[i] else None for i in range(len(wor))], w, h, float(d["per_second"]))

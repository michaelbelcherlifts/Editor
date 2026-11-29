"""Bodybuilding poses, recognized from the body's joints: which pose is held, when it is hit, how long
it is held, and the transitions between, so a posing edit (the Breathedivinity or David Laid kind) can
cut and time to each pose hit.

How it works:

1. `bodypose` reads the main person's joints (MediaPipe, local and free).
2. Each frame becomes a set of measurements that do not depend on where the camera is: the body is
   turned so the shoulders face forward, scaled to the torso, and measured as angles (elbows, shoulders,
   knees), where the hands are against the head, chest and hips, how far apart the hands are, whether
   one leg is forward, plus which way the body faces the camera (the face seen or not, how wide the
   shoulders look).
3. A small classifier (`library/poses/model.json`, trained by `data/pose-research/train_poses.py` on
   public posing footage labelled from the judges' calls in prejudging videos and by hand) gives each
   frame a pose and how sure it is.
4. Frames are smoothed over time. A pose is "hit" where the body comes to rest in it: the moment the
   movement drops after a transition. Each held pose is one segment with its hit time.

The poses: the eight bodybuilding mandatories (front double biceps, front lat spread, side chest, back
double biceps, rear lat spread, side triceps, abs and thigh, most muscular), the vacuum, the relaxed
front, side and back (quarter turns), a single-arm biceps flex, and `transition` (moving between).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from . import bodypose as B
from .edl import EditError

POSES = {
    "front_double_biceps": "front double biceps",
    "front_lat_spread": "front lat spread",
    "side_chest": "side chest",
    "back_double_biceps": "back double biceps",
    "rear_lat_spread": "rear lat spread",
    "side_triceps": "side triceps",
    "abs_and_thigh": "abs and thigh",
    "most_muscular": "most muscular",
    "vacuum": "vacuum",
    "classic_favorite": "favourite classic pose",
    "relaxed_front": "relaxed, front",
    "relaxed_side": "relaxed, side (quarter turn)",
    "relaxed_back": "relaxed, back",
    "single_biceps": "single biceps flex",
    "other": "not posing (standing, walking, talking)",
    "transition": "moving between poses",
}
MODEL = Path(__file__).parent / "data" / "pose_model.json"
STILL = 0.35        # body movement (torso lengths a second) under this is holding a pose
SHORTEST = 0.6      # a pose held less than this many seconds is part of a transition
MOVING = 1.2        # body movement over this is a transition between poses, whatever the arms look like
UNSURE = 0.5        # a frame the classifier is less sure of than this is not called a pose

# The judges' calls in prejudging, as they appear in captions, for labelling training footage.
CALLS = [
    (r"front double bi[cs]e?p", "front_double_biceps"),
    (r"front lat", "front_lat_spread"),
    (r"side chest", "side_chest"),
    (r"back double bi[cs]e?p|rear double bi[cs]e?p", "back_double_biceps"),
    (r"rear lat|back lat", "rear_lat_spread"),
    (r"side tri[cs]e?p", "side_triceps"),
    (r"abdominals? and thighs?|abs and thighs?|abdominal and thigh", "abs_and_thigh"),
    (r"most muscular", "most_muscular"),
    (r"vacuum", "vacuum"),
    (r"favou?rite (classic )?pose|classic pose", "classic_favorite"),
]


# ---------------------------------------------------------------- measurements

def _unit(v):
    import numpy as np
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v * 0


def _angle(a, b, c) -> float:
    """The angle at b, in degrees."""
    import numpy as np
    u, w = _unit(a - b), _unit(c - b)
    return float(np.degrees(np.arccos(np.clip(np.dot(u, w), -1, 1))))


def body_frame(world):
    """The 3D joints turned so the hips are at the middle, up is +y, the shoulders run along x (left
    shoulder at -x is the anatomical left as the model reads it) and scaled to the torso length. Also
    the yaw: the angle the chest faces away from the camera (0 facing it, 180 facing away)."""
    import numpy as np
    w = np.asarray(world, float).copy()
    w[:, 1] *= -1                                   # MediaPipe's y points down
    hips = (w[B.L_HIP] + w[B.R_HIP]) / 2
    w -= hips
    shoulders = (w[B.L_SHOULDER] + w[B.R_SHOULDER]) / 2
    torso = float(np.linalg.norm(shoulders)) or 1.0
    up = _unit(shoulders)
    across = w[B.R_SHOULDER] - w[B.L_SHOULDER]
    across = _unit(across - np.dot(across, up) * up)
    forward = np.cross(across, up)                  # the way the chest faces
    rot = np.stack([across, up, forward])
    # MediaPipe's z grows away from the camera, so a chest facing the camera points to -z.
    yaw = float(np.degrees(np.arctan2(forward[0], -forward[2])))
    return (w @ rot.T) / torso, yaw


def features(image, world) -> list[float]:
    """The measurements of one frame (see the module notes). Mirrored poses measure the same where it
    matters (left and right arms are given as the higher-raised and the lower one)."""
    import numpy as np
    p, yaw = body_frame(world)
    img = np.asarray(image, float)
    vis = img[:, 3]

    def arm(s, e, w):
        elbow = _angle(p[s], p[e], p[w])
        raise_ = _angle(p[e], p[s], p[s] + np.array([0, -1, 0]))        # 0 hanging, 90 out level, 180 overhead
        hand = p[w]
        return [elbow / 180, raise_ / 180, hand[0] * np.sign(p[s][0] or 1), hand[1], hand[2],
                p[e][0] * np.sign(p[s][0] or 1), p[e][1], p[e][2]]
    left = arm(B.L_SHOULDER, B.L_ELBOW, B.L_WRIST)
    right = arm(B.R_SHOULDER, B.R_ELBOW, B.R_WRIST)
    high, low = (left, right) if left[1] >= right[1] else (right, left)
    head = p[B.NOSE]
    knees = [_angle(p[B.L_HIP], p[B.L_KNEE], p[B.L_ANKLE]) / 180, _angle(p[B.R_HIP], p[B.R_KNEE], p[B.R_ANKLE]) / 180]
    leg_forward = float(p[B.L_ANKLE][2] - p[B.R_ANKLE][2])
    hands_apart = float(np.linalg.norm(p[B.L_WRIST] - p[B.R_WRIST]))
    elbows_apart = float(np.linalg.norm(p[B.L_ELBOW] - p[B.R_ELBOW]))
    hands_to_head = min(float(np.linalg.norm(p[B.L_WRIST] - head)), float(np.linalg.norm(p[B.R_WRIST] - head)))
    hands_height = float((p[B.L_WRIST][1] + p[B.R_WRIST][1]) / 2)
    hands_depth = float((p[B.L_WRIST][2] + p[B.R_WRIST][2]) / 2)      # + in front of the body, - behind
    # Which way the body faces the camera, from the picture: the face seen, the shoulders wide or narrow.
    sh_img = abs(img[B.L_SHOULDER, 0] - img[B.R_SHOULDER, 0])
    torso_img = abs((img[B.L_SHOULDER, 1] + img[B.R_SHOULDER, 1]) / 2 - (img[B.L_HIP, 1] + img[B.R_HIP, 1]) / 2) or 1e-3
    face = float(np.mean(vis[[B.NOSE, B.L_EYE, B.R_EYE]]))
    ears = float(np.mean(vis[[B.L_EAR, B.R_EAR]]))
    rad = np.radians(yaw)
    # The model's left/right in the picture: facing the camera, the left shoulder is on the right.
    order = float(np.sign(img[B.L_SHOULDER, 0] - img[B.R_SHOULDER, 0]))
    return [*high, *low, *knees, abs(leg_forward), hands_apart, elbows_apart, hands_to_head, hands_height,
            hands_depth, float(np.cos(rad)), abs(float(np.sin(rad))), min(sh_img / torso_img, 3) / 3, face, ears,
            abs(float(vis[B.L_SHOULDER] - vis[B.R_SHOULDER])), order, float(head[2]), float(head[1]),
            *picture_arms(img)]


def picture_arms(img) -> list[float]:
    """The arms measured in the picture itself (the 3D joints are guessed and jitter): each elbow's bend,
    how high each upper arm is raised against the torso, and where each hand and elbow is against the
    shoulders, in torso lengths. The more raised arm comes first, so mirrored poses measure alike."""
    import numpy as np
    p = np.asarray(img, float)[:, :2]
    mid_s = (p[B.L_SHOULDER] + p[B.R_SHOULDER]) / 2
    mid_h = (p[B.L_HIP] + p[B.R_HIP]) / 2
    down = mid_h - mid_s
    torso = float(np.linalg.norm(down)) or 1e-3
    down = down / torso
    across = np.array([-down[1], down[0]])

    def arm(s, e, w):
        bend = _angle(p[s], p[e], p[w]) / 180
        lift = _angle(p[e], p[s], p[s] + down) / 180
        hand = (p[w] - p[s]) / torso
        elbow = (p[e] - p[s]) / torso
        return [bend, lift, float(hand @ down), abs(float(hand @ across)), float(elbow @ down), abs(float(elbow @ across))]
    a, b = arm(B.L_SHOULDER, B.L_ELBOW, B.L_WRIST), arm(B.R_SHOULDER, B.R_ELBOW, B.R_WRIST)
    hi, lo = (a, b) if a[1] >= b[1] else (b, a)
    wide = float(np.linalg.norm(p[B.L_SHOULDER] - p[B.R_SHOULDER])) / torso
    hands_apart = float(np.linalg.norm(p[B.L_WRIST] - p[B.R_WRIST])) / torso
    return [*hi, *lo, wide, hands_apart]




MAIN = [B.NOSE, B.L_SHOULDER, B.R_SHOULDER, B.L_ELBOW, B.R_ELBOW, B.L_WRIST, B.R_WRIST, B.L_HIP, B.R_HIP,
        B.L_KNEE, B.R_KNEE, B.L_ANKLE, B.R_ANKLE]


def motion(track: B.Track):
    """How fast the body moves in each frame, in torso lengths a second: the median movement of the main
    joints in the picture (the 3D joints jitter too much frame to frame to tell a held pose from a slow
    move). The median ignores one joint that flickers; a camera pan does count, so a held pose filmed by
    a moving camera reads as slow movement."""
    import numpy as np
    n = len(track.image)
    aspect = (track.width / track.height) if track.height else 1.0
    out = np.full(n, np.nan)
    for i in range(1, n):
        p, q = track.image[i - 1], track.image[i]
        if p is None or q is None:
            continue
        torso = float(np.hypot(((q[B.L_SHOULDER, 0] + q[B.R_SHOULDER, 0]) - (q[B.L_HIP, 0] + q[B.R_HIP, 0])) / 2 * aspect,
                               ((q[B.L_SHOULDER, 1] + q[B.R_SHOULDER, 1]) - (q[B.L_HIP, 1] + q[B.R_HIP, 1])) / 2))
        if torso < 1e-3:
            continue
        d = np.hypot((q[MAIN, 0] - p[MAIN, 0]) * aspect, q[MAIN, 1] - p[MAIN, 1])
        out[i] = float(np.median(d)) / torso * track.per_second
    return out


# ---------------------------------------------------------------- the classifier

class Model:
    """The pose classifier saved as plain numbers, so running it needs only numpy: either a small neural
    network (`layers`) or a forest of decision trees (`trees`, each as parallel lists: feature, threshold,
    left, right, and at a leaf the share of each pose as [label index, share] pairs; a leaf has feature
    -1)."""

    def __init__(self, d: dict):
        import numpy as np
        self.labels = d["labels"]
        self.mean = np.asarray(d["mean"], float)
        self.scale = np.asarray(d["scale"], float)
        self.layers = [(np.asarray(w, float), np.asarray(b, float)) for w, b in d.get("layers", [])]
        self.trees = []
        for t in d.get("trees", []):
            value = np.zeros((len(t["value"]), len(self.labels)))
            for i, cell in enumerate(t["value"]):
                for k, share in cell:
                    value[i, int(k)] = share
            self.trees.append({"feature": np.asarray(t["feature"], int), "threshold": np.asarray(t["threshold"], float),
                               "left": np.asarray(t["left"], int), "right": np.asarray(t["right"], int), "value": value})
        self.about = d.get("about", {})

    @classmethod
    def load(cls, path: str | Path = MODEL) -> "Model":
        path = Path(path)
        if not path.exists():
            raise EditError(f"no pose model at {path}: train one with data/pose-research/train_poses.py")
        return cls(json.loads(path.read_text()))

    def probabilities(self, x):
        import numpy as np
        h = (np.atleast_2d(np.asarray(x, float)) - self.mean) / self.scale
        if self.trees:
            out = np.zeros((len(h), len(self.labels)))
            rows = np.arange(len(h))
            for t in self.trees:
                node = np.zeros(len(h), int)
                while True:
                    f = t["feature"][node]
                    inner = f >= 0
                    if not inner.any():
                        break
                    go_left = h[rows[inner], f[inner]] <= t["threshold"][node[inner]]
                    node[inner] = np.where(go_left, t["left"][node[inner]], t["right"][node[inner]])
                out += t["value"][node]
            return out / len(self.trees)
        for k, (w, b) in enumerate(self.layers):
            h = h @ w + b
            if k < len(self.layers) - 1:
                h = np.maximum(h, 0)
        h = h - h.max(axis=1, keepdims=True)
        e = np.exp(h)
        return e / e.sum(axis=1, keepdims=True)


# ---------------------------------------------------------------- reading a clip

@dataclass(frozen=True)
class Held:
    pose: str
    start: float          # the body arrives in the pose (movement starts to drop)
    hit: float            # the pose is hit: the body comes to rest in it
    end: float            # the body leaves it
    sure: float           # the classifier's average certainty while held

    @property
    def seconds(self) -> float:
        return round(self.end - self.hit, 2)


def frame_poses(track: B.Track, model: Model | None = None):
    """Each frame's pose, certainty and the body's movement: (labels, certainty, movement)."""
    import numpy as np
    model = model or Model.load()
    n = len(track.times)
    rows, have = [], []
    for i in range(n):
        if track.image[i] is None or track.world[i] is None:
            continue
        rows.append(features(track.image[i], track.world[i]))
        have.append(i)
    probs = np.zeros((n, len(model.labels)))
    if rows:
        probs[have] = model.probabilities(np.array(rows))
    # Smooth over about half a second so one odd frame does not flip the pose.
    k = max(1, int(round(track.per_second * 0.5)))
    kernel = np.ones(k) / k
    smooth = np.stack([np.convolve(probs[:, j], kernel, mode="same") for j in range(probs.shape[1])], axis=1)
    labels = [model.labels[j] for j in smooth.argmax(axis=1)]
    sure = smooth.max(axis=1)
    move = motion(track)
    for i in range(n):
        if track.image[i] is None:
            labels[i], sure[i] = "", 0.0
        elif move[i] > MOVING:
            labels[i] = "transition"
    return labels, sure, move


def held_poses(times, labels, sure, move, still: float = STILL, shortest: float = SHORTEST) -> list[Held]:
    """The poses held in a clip: runs of frames with the same pose where the body is still enough."""
    import numpy as np
    t = np.asarray(times, float)
    move = np.nan_to_num(np.asarray(move, float), nan=still * 2)
    k = 3
    move = np.convolve(move, np.ones(k) / k, mode="same")
    out: list[Held] = []
    i, n = 0, len(t)
    while i < n:
        lab = labels[i]
        if not lab or lab in ("transition", "other") or sure[i] < UNSURE:
            i += 1
            continue
        j = i
        while j + 1 < n and labels[j + 1] == lab and sure[j + 1] >= UNSURE * 0.8:
            j += 1
        span = np.arange(i, j + 1)
        resting = span[move[span] < still]
        if len(resting) and t[resting[-1]] - t[resting[0]] >= shortest:
            hit = float(t[resting[0]])
            out.append(Held(lab, round(float(t[i]), 2), round(hit, 2), round(float(t[j]), 2),
                            round(float(np.mean(sure[span])), 2)))
        i = j + 1
    # Two holds of the same pose with a short wobble between are one hold.
    merged: list[Held] = []
    for h in out:
        if merged and merged[-1].pose == h.pose and h.start - merged[-1].end < 0.6:
            m = merged[-1]
            merged[-1] = Held(m.pose, m.start, m.hit, h.end, round((m.sure + h.sure) / 2, 2))
        else:
            merged.append(h)
    return merged


def read_poses(track: B.Track, model: Model | None = None) -> dict:
    labels, sure, move = frame_poses(track, model)
    holds = held_poses(track.times, labels, sure, move)
    seen = sum(1 for p in track.image if p is not None) / max(1, len(track.image))
    out = {"video": track.video, "poses": [asdict(h) | {"seconds": h.seconds, "name": POSES.get(h.pose, h.pose)}
                                           for h in holds],
           "hits": [h.hit for h in holds], "seen": round(seen, 2)}
    if seen < 0.6:
        out["note"] = f"UNSURE: the person was seen in only {round(seen * 100)}% of the frames."
    return out


def text(result: dict) -> str:
    if not result["poses"]:
        return result.get("note", "no held pose found")
    lines = [f"{len(result['poses'])} pose{'s' if len(result['poses']) != 1 else ''} held:"]
    for h in result["poses"]:
        lines.append(f"  {h['hit']:6.2f}s  {h['name']:<30} held {h['seconds']:.1f}s "
                     f"(moving in from {h['start']:.2f}s, out at {h['end']:.2f}s, sure {h['sure']:.2f})")
    if result.get("note"):
        lines.append("  note: " + result["note"])
    return "\n".join(lines)


# ---------------------------------------------------------------- labelling training footage

def calls(vtt_text: str) -> list[tuple[float, str]]:
    """The poses called in a caption file (WebVTT), with the time each call is said: the time of the
    call's first word where the captions time each word (YouTube's automatic captions), else the
    caption's start."""
    stamp = re.compile(r"(\d+):(\d\d):(\d\d)\.(\d+)")

    def secs(m):
        h, mi, s_, ms = m.groups()
        return int(h) * 3600 + int(mi) * 60 + int(s_) + int(ms) / 1000

    out: list[tuple[float, str]] = []
    t0 = None
    for line in vtt_text.splitlines():
        if "-->" in line:
            m = stamp.search(line)
            t0 = secs(m) if m else None
            continue
        if t0 is None or not line.strip():
            continue
        # Split the line into words with their times: "<00:00:10.900><c> front</c>" starts at 10.9 s.
        words, at = [], t0
        for piece in re.split(r"(<\d+:\d\d:\d\d\.\d+>)", line):
            m = stamp.fullmatch(piece.strip("<>")) if piece.startswith("<") else None
            if m:
                at = secs(m)
                continue
            for w in re.sub(r"<[^>]+>", "", piece).split():
                words.append((at, w.lower()))
        text, starts = "", []
        for when, w in words:
            starts.append((len(text), when))
            text += w + " "
        for pattern, pose in CALLS:
            for m in re.finditer(pattern, text):
                when = max((w for pos, w in starts if pos <= m.start()), default=t0)
                # YouTube repeats each caption line once more without word times: a call already
                # heard within a few seconds is the same call.
                if not any(p == pose and abs(a - when) < 4 for a, p in out):
                    out.append((round(when, 2), pose))
    return sorted(out)


def sheet(video: str, poses: list[dict], out: str | Path, width: int = 220) -> Path:
    """The frame at each pose hit, with the pose and time written on it, three to a row."""
    from .media import run
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd, parts = ["ffmpeg", "-v", "error", "-y"], []
    for i, h in enumerate(poses):
        cmd += ["-ss", f"{h['hit']:.3f}", "-i", str(video)]
        label = f"{h['hit']:.1f}s {h['pose'].replace('_', ' ')}"
        parts.append(f"[{i}:v]trim=end_frame=1,scale={width}:-2,setsar=1,drawtext=text='{label}':fontcolor=white:"
                     f"fontsize=14:box=1:boxcolor=black@0.6:x=4:y=4[f{i}]")
    n = len(poses)
    cols = min(3, n)
    if n == 1:
        graph = parts[0].replace("[f0]", "[o]")
    else:
        layout = "|".join(f"{'+'.join(['w0'] * (i % cols)) or '0'}_{'+'.join(['h0'] * (i // cols)) or '0'}"
                          for i in range(n))
        grid = "".join(f"[f{i}]" for i in range(n))
        graph = ";".join(parts) + f";{grid}xstack=inputs={n}:layout={layout}:fill=black[o]"
    run(cmd + ["-filter_complex", graph, "-map", "[o]", "-frames:v", "1", str(out)])
    return out

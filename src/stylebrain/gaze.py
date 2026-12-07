"""Is he looking at the camera? His face read in every sampled frame by a local model.

Michael, after the height boosters reel (7 Dec 2026): "while we were editing the video, it couldn't tell
that I was looking away. There could be a tool that automates when I'm looking at the camera and not."
He looks away after most lines, so a take that runs on past its last word ends on a look-away.

MediaPipe's Face Landmarker gives, per frame: where the head is turned (yaw, pitch, from the face's
transformation matrix), where the eyes point inside the head (the eyeLook blendshapes), blinks, and where
the face sits in the frame and how big it is. Head turn plus eye turn is where he is looking. Nobody
looks down the exact axis of the lens, so "at the camera" is measured against where he looks most of the
time while talking (the peak of his own gaze, not zero). Free, local, CPU. Needs the `people` extra.

The same reading holds his head's place and size in the frame, which `head_match` uses so his head does
not jump across cuts ("make sure my head position is the same in all of the clips because it looks like
I'm jumping around").

A reading is saved in `.stylebrain/face/`, so a clip is read once.
"""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import subprocess
import urllib.request
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .edl import EditError, EditList

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/"
             "face_landmarker.task")
MODEL = Path("library") / "models" / "face_landmarker.task"
FOLDER = Path(".stylebrain") / "face"
PER_SECOND = 10.0
WIDTH = 480

EYE_H = 25.0      # degrees of gaze one full unit of sideways eye turn is worth
EYE_V = 12.0      # the up and down eye reading is noisier (eyelids), so it counts for less
LIMIT = 13.0      # degrees off his usual gaze that count as looking away
BLINK = 0.45      # eyes this closed: the eye reading means nothing, the frame takes its neighbours' answer
MIN_AWAY = 0.25   # a look-away shorter than this is a flick, not a look
MIN_BACK = 0.25   # back on the camera for less than this between two look-aways: still away
TAIL = 0.20       # seconds kept after a line's last word (he said line endings were clipped)


@dataclass(frozen=True)
class Sample:
    t: float
    found: bool = False
    yaw: float = 0.0      # head turn, degrees (left and right)
    pitch: float = 0.0    # head tilt, degrees (up and down)
    eye_h: float = 0.0    # eyes inside the head, about -1..1
    eye_v: float = 0.0
    blink: float = 0.0
    cx: float = 0.5       # middle of the face, shares of the frame
    cy: float = 0.5
    size: float = 0.0     # face height as a share of the frame height

    @property
    def gaze(self) -> tuple[float, float]:
        """Where he is looking, in degrees: head turn plus eye turn."""
        return (self.yaw + EYE_H * self.eye_h, self.pitch + EYE_V * self.eye_v)


@dataclass(frozen=True)
class Away:
    start: float
    end: float
    kind: str = "away"      # "away": looking off the camera; "no face": turned right round, or out of frame
    by: float = 0.0         # most degrees off

    @property
    def seconds(self) -> float:
        return self.end - self.start


# ---------------------------------------------------------------- reading a clip

def model_path() -> Path:
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL)
    return MODEL


def _saved_path(video: str, per_second: float, base: str | Path = ".") -> Path:
    p = Path(video)
    try:
        stamp = f"{p.stat().st_size}-{int(p.stat().st_mtime)}"
    except OSError:
        stamp = "0"
    key = hashlib.sha1(f"{p.resolve()}|{stamp}|{per_second}".encode()).hexdigest()[:10]
    return Path(base) / FOLDER / f"{p.stem}-{key}.json"


def read(video: str, per_second: float = PER_SECOND, width: int = WIDTH) -> list[Sample]:
    """His face in every sampled frame of the whole clip. About real time on a laptop CPU."""
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        raise EditError("reading where he looks needs MediaPipe: run `uv sync --extra people`") from None
    from .media import info
    i = info(video)
    w = width // 2 * 2
    h = round(i.height * w / i.width / 2) * 2
    lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_path())), output_face_blendshapes=True,
        output_facial_transformation_matrixes=True, running_mode=vision.RunningMode.VIDEO))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={per_second},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    out, n = [], 0
    try:
        while True:
            b = p.stdout.read(w * h * 3)
            if len(b) < w * h * 3:
                break
            t = n / per_second
            frame = np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
            r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame), int(t * 1000))
            n += 1
            if not r.face_landmarks:
                out.append(Sample(round(t, 3)))
                continue
            shape = {c.category_name: c.score for c in r.face_blendshapes[0]}
            m = np.array(r.facial_transformation_matrixes[0])[:3, :3]
            xs, ys = [q.x for q in r.face_landmarks[0]], [q.y for q in r.face_landmarks[0]]
            out.append(Sample(
                round(t, 3), True,
                round(math.degrees(math.atan2(m[0, 2], m[2, 2])), 2),
                round(math.degrees(math.asin(max(-1.0, min(1.0, -m[1, 2])))), 2),
                round((shape["eyeLookOutLeft"] - shape["eyeLookInLeft"]
                       + shape["eyeLookInRight"] - shape["eyeLookOutRight"]) / 2, 3),
                round((shape["eyeLookUpLeft"] + shape["eyeLookUpRight"]
                       - shape["eyeLookDownLeft"] - shape["eyeLookDownRight"]) / 2, 3),
                round((shape["eyeBlinkLeft"] + shape["eyeBlinkRight"]) / 2, 3),
                round((min(xs) + max(xs)) / 2, 4), round((min(ys) + max(ys)) / 2, 4), round(max(ys) - min(ys), 4)))
    finally:
        p.stdout.close()
        p.wait()
        lm.close()
    if not out:
        raise EditError(f"no frames could be read from {video}")
    return out


def load(video: str, per_second: float = PER_SECOND, base: str | Path = ".", fresh: bool = False) -> list[Sample]:
    """The saved reading of a clip, made now if there is none."""
    path = _saved_path(video, per_second, base)
    if path.exists() and not fresh:
        return [Sample(**s) for s in json.loads(path.read_text())["samples"]]
    samples = read(video, per_second)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"video": str(video), "per_second": per_second,
                                "samples": [asdict(s) for s in samples]}))
    return samples


# ---------------------------------------------------------------- looking at the camera or not

def usual_gaze(samples: list[Sample], speech: list[tuple[float, float]] | None = None, step: float = 2.0
               ) -> tuple[float, float]:
    """Where he looks most of the time: the peak of his gaze, taken as the camera. With `speech`
    (seconds where he talks) only those frames vote, so a minute of setting up the camera does not."""
    def talking(t):
        return speech is None or any(a <= t <= b for a, b in speech)
    votes = [s.gaze for s in samples if s.found and s.blink < BLINK and talking(s.t)]
    if len(votes) < 5:
        votes = [s.gaze for s in samples if s.found and s.blink < BLINK]
    if not votes:
        raise EditError("no face was found in this clip, so there is no gaze to read")
    bins: dict[tuple[int, int], int] = {}
    for gh, gv in votes:
        key = (round(gh / step), round(gv / step))
        for dx in (-1, 0, 1):               # each look also votes for its neighbours, so the peak is not a fluke bin
            for dy in (-1, 0, 1):
                bins[(key[0] + dx, key[1] + dy)] = bins.get((key[0] + dx, key[1] + dy), 0) + (2 if dx == dy == 0 else 1)
    kx, ky = max(bins, key=lambda k: (bins[k], -abs(k[0]), -abs(k[1])))
    near = [(gh, gv) for gh, gv in votes if abs(gh / step - kx) <= 1.5 and abs(gv / step - ky) <= 1.5]
    return (round(statistics.median(g[0] for g in near), 2), round(statistics.median(g[1] for g in near), 2))


def off_by(sample: Sample, usual: tuple[float, float]) -> float:
    """Degrees between where he looks in this frame and the camera. Up and down counts for less than
    sideways: the reading is noisier there, and a nod while talking is not a look-away."""
    gh, gv = sample.gaze
    return math.hypot(gh - usual[0], (gv - usual[1]) * 0.5)


def looks_away(samples: list[Sample], usual: tuple[float, float] | None = None, limit: float = LIMIT,
               min_away: float = MIN_AWAY, min_back: float = MIN_BACK,
               speech: list[tuple[float, float]] | None = None) -> list[Away]:
    """Every stretch where he is not looking at the camera, in seconds of the clip."""
    if not samples:
        return []
    usual = usual or usual_gaze(samples, speech)
    step = (samples[-1].t - samples[0].t) / max(1, len(samples) - 1) or 1 / PER_SECOND
    state: list[str | None] = []            # "on", "away", "no face", None = blink (takes its neighbours' answer)
    by: list[float] = []
    for s in samples:
        if not s.found:
            state.append("no face"); by.append(0.0)
        elif s.blink >= BLINK:
            state.append(None); by.append(0.0)
        else:
            d = off_by(s, usual)
            state.append("away" if d > limit else "on"); by.append(d)
    for i, st in enumerate(state):          # a blink is whatever came before it (or after, at the start)
        if st is None:
            state[i] = next((x for x in reversed(state[:i]) if x), None) or next((x for x in state[i:] if x), "on")

    def runs():
        out, a = [], 0
        for i in range(1, len(state) + 1):
            if i == len(state) or state[i] != state[a]:
                out.append([a, i, state[a]]); a = i
        return out

    rs = runs()
    for r in rs:                            # a short return to the camera between two look-aways is still away
        i = rs.index(r)
        if r[2] == "on" and 0 < i < len(rs) - 1 and (r[1] - r[0]) * step < min_back:
            for k in range(r[0], r[1]):
                state[k] = rs[i - 1][2]
    found = []
    for a, b, kind in runs():
        # a glance of a frame or two still counts when it is far off: in a finished cut that is a take's tail
        if kind != "on" and ((b - a) * step >= min_away or max(by[a:b]) >= limit * 1.7):
            found.append(Away(round(samples[a].t, 3), round(samples[b - 1].t + step, 3), kind,
                              round(max(by[a:b]), 1)))
    return found


def share_on_camera(samples: list[Sample], away: list[Away], start: float | None = None, end: float | None = None) -> float:
    """The share of [start, end] spent looking at the camera."""
    a = samples[0].t if start is None else start
    b = samples[-1].t if end is None else end
    if b <= a:
        return 1.0
    lost = sum(max(0.0, min(b, w.end) - max(a, w.start)) for w in away)
    return max(0.0, 1 - lost / (b - a))


def text(video: str, samples: list[Sample], away: list[Away], usual: tuple[float, float]) -> str:
    seen = sum(s.found for s in samples) / len(samples)
    length = samples[-1].t - samples[0].t
    lines = [f"{Path(video).name}: looking at the camera {share_on_camera(samples, away):.0%} of {length:.1f}s"
             f" (face found in {seen:.0%} of frames; his usual gaze sits {usual[0]:+.0f} deg across,"
             f" {usual[1]:+.0f} deg up)"]
    for w in away:
        what = "no face in frame" if w.kind == "no face" else f"looks away, up to {w.by:.0f} deg off"
        lines.append(f"  {w.start:7.2f}-{w.end:7.2f}s  {w.seconds:5.2f}s  {what}")
    if not away:
        lines.append("  no look-aways found")
    return "\n".join(lines)


def by_line(words, samples: list[Sample], away: list[Away], gap: float = 0.5) -> list[dict]:
    """Each spoken line (a run of words with no pause over `gap`) with its eye contact: the share of the
    line on camera, and when his eyes leave after the last word. That is where a take should end."""
    from .transcript import phrases
    out = []
    for a, b in phrases(words, gap):
        start, end = words[a].start, words[b - 1].end
        leaves = next((w.start for w in away if w.end > end and w.start < end + 3.0), None)
        out.append({"start": round(start, 2), "end": round(end, 2), "text": " ".join(w.text for w in words[a:b]),
                    "on_camera": round(share_on_camera(samples, away, start, end), 2),
                    "eyes_leave": None if leaves is None else round(max(leaves, start), 2)})
    return out


def lines_text(rows: list[dict]) -> str:
    out = []
    for r in rows:
        leave = ("eyes stay on the camera after it" if r["eyes_leave"] is None
                 else "LOOKS AWAY DURING THE LINE" if r["eyes_leave"] < r["end"] - 0.05 and r["on_camera"] < 0.8
                 else f"eyes leave {max(0.0, r['eyes_leave'] - r['end']):.2f}s after the last word")
        out.append(f"  {r['start']:7.2f}-{r['end']:7.2f}s  on camera {r['on_camera']:4.0%}  {leave}  | {r['text'][:70]}")
    return "\n".join(out)


def sheet(video: str, away: list[Away], out: str | Path, width: int = 200, limit: int = 12) -> Path:
    """A picture to check the reading by eye: for each look-away, the frame just before it, its middle,
    and the frame just after."""
    from .media import run
    if not away:
        raise EditError("there are no look-aways to show")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    moments = [m for w in away[:limit] for m in ((max(0.0, w.start - 0.3), "on"), ((w.start + w.end) / 2, "AWAY"),
                                                  (w.end + 0.3, "on"))]
    from .media import info
    i = info(video)
    last = max(0.0, i.frames / i.fps - 0.1)
    moments = [(min(t, last), label) for t, label in moments]
    cmd, parts = ["ffmpeg", "-v", "error", "-y"], []
    for i, (t, label) in enumerate(moments):
        cmd += ["-ss", f"{t:.3f}", "-i", str(video)]
        parts.append(f"[{i}:v]trim=end_frame=1,scale={width}:-2,setsar=1,drawtext=text='{t:.1f}s {label}':"
                     f"fontcolor=white:fontsize=16:box=1:boxcolor=black@0.6:x=4:y=4[f{i}]")
    layout = "|".join(f"{'+'.join(['w0'] * (i % 3)) or '0'}_{'+'.join(['h0'] * (i // 3)) or '0'}"
                      for i in range(len(moments)))
    graph = ";".join(parts) + ";" + "".join(f"[f{i}]" for i in range(len(moments))) \
        + f"xstack=inputs={len(moments)}:layout={layout}[o]"
    run(cmd + ["-filter_complex", graph, "-map", "[o]", "-frames:v", "1", str(out)])
    return out


# ---------------------------------------------------------------- the edit: look-aways in each piece

def in_edit(edit: EditList, base: str | Path = ".", limit: float = LIMIT, readings: dict | None = None
            ) -> list[dict]:
    """Every piece of the edit with the look-aways inside it, in timeline seconds, and whether each one
    touches the piece's start or end (those can be trimmed without a new cut in the middle of a line).
    `readings` maps a source to (samples, away) for tests; otherwise each source is read (once) from disk."""
    cache: dict = dict(readings or {})
    out, at = [], 0
    for n, seg in enumerate(edit.segments, 1):
        if seg.source not in cache:
            samples = load(seg.source, base=base)
            cache[seg.source] = (samples, looks_away(samples, limit=limit))
        samples, away = cache[seg.source]
        a, b = seg.src_in / edit.fps, seg.src_out / edit.fps
        hits = []
        for w in away:
            s, e = max(a, w.start), min(b, w.end)
            if e - s < 2 / edit.fps:
                continue
            edge = "start" if s <= a + 0.05 else "end" if e >= b - 0.05 else "middle"
            hits.append({"start": round(at / edit.fps + s - a, 3), "end": round(at / edit.fps + e - a, 3),
                         "edge": edge, "kind": w.kind, "by": w.by})
        out.append({"piece": n, "source": seg.source, "at": round(at / edit.fps, 3),
                    "seconds": round(b - a, 3), "away": hits,
                    "on_camera": round(share_on_camera(samples, away, a, b), 2)})
        at += seg.duration
    return out


def edit_text(rows: list[dict]) -> str:
    bad = [r for r in rows if r["away"]]
    total = sum(r["seconds"] for r in rows) or 1
    on = sum(r["seconds"] * r["on_camera"] for r in rows) / total
    lines = [f"Eye contact across the edit: {on:.0%}. {len(bad)} of {len(rows)} pieces hold a look-away."]
    for r in bad:
        for h in r["away"]:
            where = {"start": "at its start (can be trimmed)", "end": "at its end (can be trimmed)",
                     "middle": "in the middle (pick another take, or cover it with a cutaway)"}[h["edge"]]
            what = "no face" if h["kind"] == "no face" else "looks away"
            lines.append(f"  piece {r['piece']} ({Path(r['source']).name}): {what} {h['start']:.2f}-{h['end']:.2f}s, {where}")
    return "\n".join(lines)


def trims(edit: EditList, rows: list[dict], spoken: list[tuple[float, float]] | None = None,
          tail: float = TAIL, keep: float = 0.6) -> list[tuple[int, int, str]]:
    """Timeline frame ranges to cut so no piece starts or ends on a look-away. A trim never reaches
    into a spoken word: with `spoken` (timeline seconds where he talks) it stops `tail` after the last
    word and just before the first. A piece is never trimmed below `keep` seconds."""
    out = []
    for r in rows:
        for h in r["away"]:
            if h["edge"] == "middle":
                continue
            a, b = h["start"], h["end"]
            for s, e in spoken or []:
                if e + tail > a and s < b:              # speech overlaps the look-away
                    if h["edge"] == "end":
                        a = max(a, e + tail)
                    else:
                        b = min(b, s - 0.05)
            left = r["seconds"] - (b - a)
            if b - a < 2 / edit.fps or left < keep:
                continue
            fa, fb = round(a * edit.fps), round(b * edit.fps)
            out.append((fa, fb, f"piece {r['piece']}: {b - a:.2f}s of look-away off its {h['edge']} "
                                f"({a:.2f}-{b:.2f}s)"))
    return out


# ---------------------------------------------------------------- his head in the same place across cuts

def head_in(samples: list[Sample], away: list[Away], start: float, end: float) -> tuple[float, float, float] | None:
    """Where his head sits in a stretch of a clip and how big: (cx, cy, size), from frames where he is on camera."""
    ok = [s for s in samples if start <= s.t <= end and s.found and not any(w.start <= s.t < w.end for w in away)]
    if len(ok) < 2:
        ok = [s for s in samples if start <= s.t <= end and s.found]
    if not ok:
        return None
    return (statistics.median(s.cx for s in ok), statistics.median(s.cy for s in ok),
            statistics.median(s.size for s in ok))


def head_match(edit: EditList, sizes: dict[str, tuple[int, int]], width: int = 1080, height: int = 1920,
               base: str | Path = ".", readings: dict | None = None, max_zoom: float = 1.35,
               at: tuple[float, float] | None = None, base_zoom: float = 1.0) -> tuple[EditList, list[str]]:
    """Set each piece's framing so his head is the same size and in the same place in every piece.

    The biggest head sets the size (a piece can be punched in, never pulled out); pieces that would
    need more than `max_zoom` keep what they can and are named in the notes. The place is `at` (shares
    of the finished frame) or, by default, where his head can sit in the biggest-head piece with it in the
    middle across (that piece has the least picture to spare, so the others come to it). `base_zoom`
    punches every piece in first, which leaves room to move the picture. `sizes` maps each source to its
    (width, height)."""
    from .reframe import geometry
    cache: dict = dict(readings or {})
    heads = []
    for seg in edit.segments:
        if seg.source not in cache:
            samples = load(seg.source, base=base)
            cache[seg.source] = (samples, looks_away(samples))
        heads.append(head_in(*cache[seg.source], seg.src_in / edit.fps, seg.src_out / edit.fps))
    known = [(seg, h) for seg, h in zip(edit.segments, heads) if h]
    if not known:
        raise EditError("no face was found in any piece, so there is no head to match")

    def shown(seg, h, zoom):
        """His head height as a share of the finished frame at this zoom."""
        sw, sh = sizes[seg.source]
        return h[2] * sh * geometry(sw, sh, width, height, zoom=zoom)["scale"] / height

    lead_seg, lead = max(known, key=lambda p: shown(p[0], p[1], 1.0))
    target = shown(lead_seg, lead, 1.0) * base_zoom
    if at is None:
        sw, sh = sizes[lead_seg.source]
        g = geometry(sw, sh, width, height, zoom=base_zoom)
        w, hgt = sw * g["scale"], sh * g["scale"]
        left = min(max(lead[0] * w - width / 2, 0.0), w - width)
        top = min(max(lead[1] * hgt - height * 0.42, 0.0), hgt - height)      # his head a little above the middle
        at = ((lead[0] * w - left) / width, (lead[1] * hgt - top) / height)
    notes, new = [], []
    for n, (seg, h) in enumerate(zip(edit.segments, heads), 1):
        if h is None:
            notes.append(f"piece {n}: no face found, framing left as it was")
            new.append(seg); continue
        sw, sh = sizes[seg.source]
        want = target / shown(seg, h, 1.0)
        zoom = min(max(want, 1.0), max_zoom * base_zoom, 4.0)
        if want > zoom + 0.01:
            notes.append(f"piece {n}: his head is {1 / want:.0%} of the biggest; punched in {zoom:.2f}x, not the "
                         f"{want:.2f}x a full match needs")
        g = geometry(sw, sh, width, height, zoom=zoom)
        w, hgt = sw * g["scale"], sh * g["scale"]
        # the crop's middle is at x*w; his head is at cx*w; it should land at at[0]*width inside the crop
        x = (h[0] * w - at[0] * width + width / 2) / w
        y = (h[1] * hgt - at[1] * height + height / 2) / hgt
        lo_x, hi_x = (width / 2) / w, 1 - (width / 2) / w
        lo_y, hi_y = (height / 2) / hgt, 1 - (height / 2) / hgt
        cx, cy = min(max(x, lo_x), hi_x), min(max(y, lo_y), hi_y)
        if abs(cx - x) > 0.01 or abs(cy - y) > 0.01:
            notes.append(f"piece {n}: the picture runs out before his head reaches the spot; it sits as near as it can")
        new.append(replace(seg, x=round(cx, 4), y=round(cy, 4), zoom=round(zoom, 4)))
    return replace(edit, segments=tuple(new), fill=True), notes


def head_jumps(edit: EditList, sizes: dict[str, tuple[int, int]], width: int = 1080, height: int = 1920,
               base: str | Path = ".", readings: dict | None = None) -> list[dict]:
    """How far his head moves and how much it changes size across each cut, as the edit is framed now."""
    from .reframe import geometry
    cache: dict = dict(readings or {})
    spots = []
    for seg in edit.segments:
        if seg.source not in cache:
            samples = load(seg.source, base=base)
            cache[seg.source] = (samples, looks_away(samples))
        a, b = seg.src_in / edit.fps, seg.src_out / edit.fps
        pair = []
        for s, e in ((a, min(b, a + 0.5)), (max(a, b - 0.5), b)):       # the head just after the cut in, just before the cut out
            h = head_in(*cache[seg.source], s, e) or head_in(*cache[seg.source], a, b)
            if h is None:
                pair.append(None); continue
            sw, sh = sizes[seg.source]
            g = geometry(sw, sh, width, height, seg.x, seg.y, seg.zoom) if edit.fill else None
            if g:
                pair.append(((h[0] * sw * g["scale"] - g["left"]) / width, (h[1] * sh * g["scale"] - g["top"]) / height,
                             h[2] * sh * g["scale"] / height))
            else:
                pair.append(h)
        spots.append(pair)
    out, at = [], 0
    for n in range(1, len(edit.segments)):
        at += edit.segments[n - 1].duration
        before, after = spots[n - 1][1], spots[n][0]
        if before is None or after is None:
            continue
        out.append({"cut": n, "at": round(at / edit.fps, 2),
                    "moved": round(math.hypot(after[0] - before[0], after[1] - before[1]), 3),
                    "size": round(after[2] / before[2], 3) if before[2] else 1.0})
    return out


JUMP = 0.03       # his head moving more than this share of the frame across a cut reads as a jump
GROW = 0.08       # or changing size by more than this


def jumps_text(rows: list[dict]) -> str:
    bad = [r for r in rows if r["moved"] > JUMP or abs(r["size"] - 1) > GROW]
    lines = [f"His head across {len(rows)} cuts: {len(bad)} jump(s)."]
    for r in bad:
        lines.append(f"  cut {r['cut']} at {r['at']:.2f}s: head moves {r['moved']:.1%} of the frame, size x{r['size']:.2f}")
    if bad:
        lines.append("  `stylebrain head-match` sets each piece's framing so his head stays put.")
    return "\n".join(lines)

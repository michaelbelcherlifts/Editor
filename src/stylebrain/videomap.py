"""The video map: what is in a finished video, second by second, read by scripts instead of by eye.

The remix engine's first stage (docs/remix-engine.md). Every later stage (planning openings, placing
graphics, scoring) reads this map rather than frames, so nothing has to be measured by hand:

- shots: where the picture cuts.
- text: words burned into the video, read with the Mac's own text recogniser (Vision, through
  `ocrmac`), grouped into tracks with their box and when they show, and sorted into the reel's old
  **title** (a block that holds at the top), **captions** (short words that come and go in one band,
  reported as that band) and other **labels** (a meme's words, an inset's caption).
- insets: pictures laid over the shot (a photo, a meme, a card) found from where the picture changes:
  a rectangle that appears and later leaves while the rest of the frame carries on.
- people: per shot, the faces and the person's outline (MediaPipe), so text never lands on a face.
- reps: per shot, the reps the rep finder sees, and whether it is sure.
- colours: per shot, the main colours, for picking a look.
- lines: his spoken lines with the hook types each one fits (from the transcript).

Boxes are [left, top, right, bottom] as shares of the frame. Times are seconds in the video.
Nothing here changes an edit.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from .edl import EditError
from .media import info, read_frames

SAMPLE_FPS = 5.0          # frames a second read for text and insets
MIN_CONF = 0.5            # text recogniser confidence kept
TITLE_MARGIN = 0.02       # added round an old title's plate, so a cover hides a tilted tag or a soft edge too
FACE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_detector/"
                  "blaze_face_short_range/float16/1/blaze_face_short_range.tflite")
FACE_MODEL = Path("library") / "models" / "blaze_face_short_range.tflite"


# ---------------------------------------------------------------- shots

def scene_cuts(video: str, threshold: float = 0.25) -> list[float]:
    """Times where the picture changes at once (a cut), from ffmpeg's scene score."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{threshold})',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    return [round(float(t), 3) for t in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def shots_from(cuts: list[float], duration: float, min_len: float = 0.15) -> list[dict]:
    """Shots between cuts. Cuts closer than `min_len` to the last are one cut (a flash or a dissolve)."""
    edges = [0.0]
    for c in sorted(cuts):
        if min_len <= c <= duration - min_len and c - edges[-1] >= min_len:
            edges.append(c)
    edges.append(round(duration, 3))
    return [{"start": a, "end": b} for a, b in zip(edges, edges[1:])]


# ---------------------------------------------------------------- text on screen

@dataclass
class Det:
    t: float
    text: str
    conf: float
    box: tuple[float, float, float, float]   # left, top, right, bottom


@dataclass
class Track:
    text: str
    box: list[float]
    start: float
    end: float
    seen: int = 1
    kind: str = "label"                    # title, caption, label
    lines: list[str] = field(default_factory=list)


def ocr_image(rgb) -> list[tuple[str, float, tuple[float, float, float, float]]]:
    """Words in one picture with the Mac's text recogniser. Boxes top-left origin, shares of the frame."""
    try:
        from ocrmac import ocrmac
        from PIL import Image
    except ImportError:
        raise EditError("reading text on screen needs the Mac's recogniser; run `uv sync --extra ocr` on a Mac") from None
    out = []
    for text, conf, (x, y, w, h) in ocrmac.OCR(Image.fromarray(rgb), recognition_level="accurate").recognize():
        out.append((text, float(conf), (x, 1 - y - h, x + w, 1 - y)))
    return out


def read_text(video: str, fps: float = SAMPLE_FPS, width: int = 720, ocr=ocr_image) -> list[Det]:
    """Every word block the recogniser finds, `fps` times a second."""
    d = info(video).duration
    frames = read_frames(video, 0.0, d, fps=fps, width=width)
    dets = []
    for i, f in enumerate(frames):
        t = round(i / fps, 3)
        for text, conf, box in ocr(f):
            if conf >= MIN_CONF and len(text.strip()) >= 1:
                dets.append(Det(t, text.strip(), conf, tuple(round(v, 4) for v in box)))
    return dets


def _iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _same_words(a: str, b: str) -> bool:
    a, b = re.sub(r"\W+", "", a.lower()), re.sub(r"\W+", "", b.lower())
    return bool(a) and bool(b) and SequenceMatcher(None, a, b).ratio() >= 0.7


def track_text(dets: list[Det], step: float = 1 / SAMPLE_FPS, gap: int = 2) -> list[Track]:
    """Join the same words in the same place across samples into tracks. A track may skip `gap` samples
    (the recogniser misses a frame now and then)."""
    tracks: list[Track] = []
    open_: list[Track] = []
    for t in sorted({d.t for d in dets}):
        now = [d for d in dets if d.t == t]
        for d in now:
            best = None
            for tr in open_:
                if t - tr.end <= gap * step + 1e-6 and _same_words(tr.text, d.text) and _iou(tr.box, d.box) >= 0.3:
                    best = tr
                    break
            if best:
                best.end, best.seen = t, best.seen + 1
                best.box = [min(best.box[0], d.box[0]), min(best.box[1], d.box[1]),
                            max(best.box[2], d.box[2]), max(best.box[3], d.box[3])]
            else:
                tr = Track(d.text, list(d.box), t, t)
                tracks.append(tr)
                open_.append(tr)
        open_ = [tr for tr in open_ if t - tr.end <= gap * step + 1e-6]
    for tr in tracks:
        tr.end = round(tr.end + step, 3)       # a word seen at t shows until about the next sample
    return tracks


def merge_lines(tracks: list[Track], slack: float = 0.25) -> list[Track]:
    """Lines of one block (a two-line title) shown over the same time, stacked and overlapping across,
    become one track."""
    out: list[Track] = []
    for tr in sorted(tracks, key=lambda x: (x.start, x.box[1])):
        for o in out:
            h = max(o.box[3] - o.box[1], tr.box[3] - tr.box[1])
            stacked = -0.2 * h <= tr.box[1] - o.box[3] <= 1.2 * h
            across = min(o.box[2], tr.box[2]) - max(o.box[0], tr.box[0]) > 0
            if abs(o.start - tr.start) <= slack and abs(o.end - tr.end) <= slack and stacked and across:
                o.lines = (o.lines or [o.text]) + [tr.text]
                o.text = " ".join(o.lines)
                o.box = [min(o.box[0], tr.box[0]), min(o.box[1], tr.box[1]), max(o.box[2], tr.box[2]),
                         max(o.box[3], tr.box[3])]
                o.seen = max(o.seen, tr.seen)
                break
        else:
            out.append(tr)
    return out


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9%]+", "", w.lower())


def spoken_words(words_json: str | Path | None) -> list[tuple[float, float, str]]:
    if not words_json:
        return []
    d = json.loads(Path(words_json).read_text())
    if isinstance(d, dict) and "segments" in d:
        ws = [w for s in d["segments"] for w in (s.get("words") or [])]
    else:
        ws = d if isinstance(d, list) else d.get("words", [])
    return [(float(w["start"]), float(w["end"]), _norm(w["word"])) for w in ws if _norm(w["word"])]


def is_spoken(track: Track, words: list[tuple[float, float, str]], slack: float = 0.7) -> bool:
    """A track is a caption when its words are said while it shows."""
    said = {w for a, b, w in words if a - slack <= track.end and b + slack >= track.start}
    toks = [_norm(t) for t in track.text.split() if _norm(t)]
    return bool(toks) and sum(t in said for t in toks) >= max(1, len(toks) // 2 + len(toks) % 2)


def classify(tracks: list[Track], duration: float, words: list[tuple[float, float, str]] | None = None) -> dict:
    """Sort text tracks into the old title, the caption band and other labels.

    Captions: short-lived tracks (under 1.5 s) of a word or two; their band is where most of them sit.
    Title: the longest-held block above the middle of the frame that is not in the caption band.
    """
    short = [t for t in tracks if t.end - t.start < 1.5 and len(t.text.split()) <= 3]
    if words:
        short = [t for t in short if is_spoken(t, words)]
    band = None
    if len(short) >= 5:
        mids = sorted((t.box[1] + t.box[3]) / 2 for t in short)
        mid = mids[len(mids) // 2]
        near = [t for t in short if abs((t.box[1] + t.box[3]) / 2 - mid) < 0.06]
        if len(near) >= 5:
            pct = lambda xs, q: sorted(xs)[min(len(xs) - 1, int(q * len(xs)))]
            band = {"top": round(pct([t.box[1] for t in near], 0.1), 3), "bottom": round(pct([t.box[3] for t in near], 0.9), 3),
                    "left": round(pct([t.box[0] for t in near], 0.1), 3), "right": round(pct([t.box[2] for t in near], 0.9), 3),
                    "words": len(near)}
            for t in near:
                t.kind = "caption"
    titles = []
    for t in tracks:
        if t.kind == "caption":
            continue
        held = t.end - t.start
        in_band = band and band["top"] - 0.02 <= (t.box[1] + t.box[3]) / 2 <= band["bottom"] + 0.02
        if held >= 1.0 and (t.box[1] + t.box[3]) / 2 < 0.4 and not in_band and len(t.text) >= 6 and t.seen >= 4:
            titles.append(t)
    if titles:
        top = max(titles, key=lambda t: (t.end - t.start) * (t.box[2] - t.box[0]))
        for t in tracks:                              # every stretch it shows, short ones too
            if t is top or (t.kind != "caption" and _same_words(t.text, top.text) and _iou(t.box, top.box) > 0.3):
                t.kind = "title"
        # pieces of it read apart (a head passing in front splits the words) start while it is up
        zone = [top.box[0] - 0.05, top.box[1] - 0.05, top.box[2] + 0.05, top.box[3] + 0.06]
        changed = True
        while changed:
            changed = False
            spans = [(t.start, t.end) for t in tracks if t.kind == "title"]
            for t in tracks:
                if t.kind != "label" or t.end - t.start < 0.4:
                    continue
                cx, cy = (t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2
                inside = zone[0] <= cx <= zone[2] and zone[1] <= cy <= zone[3]
                if inside and any(a - 0.1 <= t.start < b - 0.1 for a, b in spans):
                    t.kind, changed = "title", True
    return {"caption_band": band, "tracks": tracks}


def title_spans(tracks: list[Track], pad: tuple[float, float] = (0.03, 0.02)) -> list[dict]:
    """The old title as one entry per stretch it shows, with its box grown by `pad` (the pill around the
    words), so a cover sized to it hides the whole title."""
    out = []
    for t in sorted((t for t in tracks if t.kind == "title"), key=lambda t: t.start):
        if out and t.start <= out[-1]["end"] + 0.3:
            o = out[-1]
            o["end"] = max(o["end"], t.end)
            o["box"] = [min(o["box"][0], t.box[0]), min(o["box"][1], t.box[1]), max(o["box"][2], t.box[2]),
                        max(o["box"][3], t.box[3])]
            if t.text not in o["text"]:
                o["text"] += " / " + t.text
        else:
            out.append({"text": t.text, "start": t.start, "end": t.end, "box": list(t.box)})
    for o in out:
        b = o["box"]
        o["box"] = [round(max(0.0, b[0] - pad[0]), 3), round(max(0.0, b[1] - pad[1]), 3),
                    round(min(1.0, b[2] + pad[0]), 3), round(min(1.0, b[3] + pad[1]), 3)]
    return out


def grow_to_plate(frame, box: list[float], tol: float = 30.0, limit: tuple[float, float] = (0.06, 0.03),
                  gap: float = 0.05) -> list[float]:
    """Grow a text box out to the edge of the plate behind it (a title's pill or box). Each side moves out
    to the last strip that is still mostly the plate's colour, skipping up to `gap` of the frame that is
    not (an emoji, a tag), and no further than `limit` (across, down) of the frame. The text reader's box is tight on the letters, so
    without this a cover leaves the pill's ends and the emoji showing."""
    import numpy as np
    h, w = frame.shape[:2]
    f = frame.astype(np.float32)
    x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
    ring = np.concatenate([f[max(y0 - 2, 0), x0:x1], f[min(y1 + 1, h - 1), x0:x1]])
    plate = np.median(ring, axis=0)

    def like(strip) -> bool:
        px = strip.reshape(-1, 3)
        return px.size > 0 and (np.abs(px - plate).mean(axis=1) < tol).mean() >= 0.6

    def reach(side: str) -> int:
        span, miss = (int(limit[1] * h), int(gap * h)) if side in "tb" else (int(limit[0] * w), int(gap * w))
        last, misses = 0, 0
        for k in range(1, span + 1):
            if side == "t":
                ok = y0 - k >= 0 and like(f[y0 - k, x0:x1])
            elif side == "b":
                ok = y1 + k < h and like(f[y1 + k, x0:x1])
            elif side == "l":
                ok = x0 - k >= 0 and like(f[y0:y1, x0 - k])
            else:
                ok = x1 + k < w and like(f[y0:y1, x1 + k])
            if ok:
                last, misses = k, 0
            else:
                misses += 1
                if misses > max(miss, 2):
                    break
        return last

    t, b_, l, r = reach("t"), reach("b"), reach("l"), reach("r")
    return [round((x0 - l) / w, 3), round((y0 - t) / h, 3), round((x1 + r) / w, 3), round((y1 + b_) / h, 3)]


def snap_to_cuts(spans: list[dict], cuts: list[float], within: float = 0.1) -> list[dict]:
    """Move a start or end that lands just off a cut onto the cut: a title leaves with its shot."""
    for s in spans:
        for key in ("start", "end"):
            near = [c for c in cuts if abs(c - s[key]) <= within]
            if near:
                s[key] = min(near, key=lambda c: abs(c - s[key]))
    return spans


def refine_edges(video: str, spans: list[dict], fps: float = 30.0, window: float = 0.25) -> list[dict]:
    """Move each span's start and end onto the frame where its box changes most, read at full rate."""
    import numpy as np
    d = info(video).duration
    for s in spans:
        for key, sign in (("start", 1), ("end", -1)):
            t = s[key]
            if t <= window or t >= d - window:            # at the very start or end of the video: keep it
                continue
            a, b = max(0.0, t - window), min(d, t + window)
            if b - a < 2 / fps:
                continue
            try:
                fr = read_frames(video, a, b, fps=fps, width=180).astype(np.int16)
            except EditError:
                continue
            h, w = fr.shape[1:3]
            x0, y0, x1, y1 = (int(s["box"][0] * w), int(s["box"][1] * h), int(s["box"][2] * w), int(s["box"][3] * h))
            region = fr[:, y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]
            if len(region) < 2:
                continue
            change = np.abs(np.diff(region, axis=0)).mean(axis=(1, 2, 3))
            k = int(np.argmax(change)) + 1
            s[key] = round(a + k / fps, 3)
    return spans


# ---------------------------------------------------------------- insets

def _seam(frame, x0: int, y0: int, x1: int, y1: int, k: int = 2) -> float:
    """How sharply the picture breaks along a box's border: the mean step between the pixels just inside
    and just outside, over the sides that are not the frame's edge. A laid-over picture has a hard seam."""
    import numpy as np
    h, w = frame.shape
    steps = []
    if y0 - k >= 0:
        steps.append(np.abs(frame[y0 + k, x0:x1] - frame[y0 - k, x0:x1]).mean())
    if y1 + k < h:
        steps.append(np.abs(frame[y1 - k - 1, x0:x1] - frame[y1 + k, x0:x1]).mean())
    if x0 - k >= 0:
        steps.append(np.abs(frame[y0:y1, x0 + k] - frame[y0:y1, x0 - k]).mean())
    if x1 + k < w:
        steps.append(np.abs(frame[y0:y1, x1 - k - 1] - frame[y0:y1, x1 + k]).mean())
    return float(np.mean(steps)) if steps else 99.0


def find_insets(frames, fps: float, cuts: list[float] | None = None, min_area: float = 0.03, max_area: float = 0.7,
                min_fill: float = 0.75, jump: float = 35.0, seam: float = 20.0) -> list[dict]:
    """Pictures laid over the shot (a photo, a meme, a card): a solid rectangle of the frame that changes
    in one step while the rest does not. It lasts until that rectangle changes in one step again, or the
    shot cuts. Returns [{"start", "end", "box"}].

    `frames` is (n, h, w, 3) sampled `fps` times a second (10 works; the step must be short enough that a
    hand moving between samples does not look like a solid block)."""
    import cv2
    import numpy as np
    g = frames.mean(axis=3).astype(np.float32)
    n, h, w = g.shape
    cuts = sorted(cuts or [])
    events = []
    for i in range(1, n):
        m = (np.abs(g[i] - g[i - 1]) > jump).astype(np.uint8)
        if m.mean() > 0.6:                        # the whole picture changed: a cut, not an inset
            continue
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        k, _lab, st, _ = cv2.connectedComponentsWithStats(m)
        for j in range(1, k):
            x, y, bw, bh, ar = st[j]
            area, fill = bw * bh / (w * h), ar / (bw * bh)
            edges = (x <= 1) + (y <= 1) + (x + bw >= w - 1) + (y + bh >= h - 1)
            # a rectangle touching the frame's edge is usually the scene moving at the side; only a big
            # one (a photo filling most of the width) is kept there
            if (min_area <= area <= max_area and fill >= min_fill and bw > 0.15 * w and bh > 0.06 * h
                    and (edges == 0 or (edges == 1 and area >= 0.25))):
                events.append((i, [x / w, y / h, (x + bw) / w, (y + bh) / h]))
    out = []
    for i, box in events:
        t0 = i / fps
        if any(o["start"] <= t0 <= o["end"] + 0.15 and _iou(o["box"], box) > 0.5 for o in out):
            continue                              # this is the same inset leaving or changing
        x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
        after = g[i, y0:y1, x0:x1]
        back = [np.abs(after - g[k, y0:y1, x0:x1]).mean() for k in range(max(0, i - int(3 * fps)), i - 1)]
        if back and min(back) < 25:               # the picture went back to what it was: something left
            # an inset that came in on a cut (so its arrival was hidden) shows only as it leaves
            before = [c for c in cuts if t0 - 5.0 <= c < t0 - 0.3]
            covered = any(o["start"] <= t0 - 0.2 and o["end"] >= t0 - 0.2 and _iou(o["box"], box) > 0.3 for o in out)
            if before and not covered and _seam(g[i - 1], x0, y0, x1, y1) >= seam:
                out.append({"start": round(before[-1], 3), "end": round(t0, 3), "box": [round(float(v), 3) for v in box]})
            continue
        if _seam(g[i], x0, y0, x1, y1) < seam:    # no edge round it after the change: the scene, not a picture
            continue
        end = n
        for j in range(i + 1, n):
            region = np.abs(g[j, y0:y1, x0:x1] - g[j - 1, y0:y1, x0:x1]) > jump
            if region.mean() >= 0.5:
                end = j
                break
        t1 = end / fps
        nxt = [c for c in cuts if t0 + 0.05 < c < t1]
        if nxt:
            t1 = nxt[0]
        if t1 - t0 >= 0.4:
            out.append({"start": round(t0, 3), "end": round(t1, 3), "box": [round(float(v), 3) for v in box]})
    return out


# ---------------------------------------------------------------- people, reps, colours

def _face_model() -> Path:
    if not FACE_MODEL.exists():
        import urllib.request
        FACE_MODEL.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(FACE_MODEL_URL, FACE_MODEL)
    return FACE_MODEL


def faces_in(rgb) -> list[list[float]]:
    """Face boxes in one picture, biggest first."""
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError:
        raise EditError("finding faces needs MediaPipe; run `uv sync --extra people`") from None
    det = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(_face_model())), min_detection_confidence=0.75))
    h, w = rgb.shape[:2]
    with det:
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    out = []
    for d in r.detections:
        b = d.bounding_box
        out.append([round(b.origin_x / w, 3), round(b.origin_y / h, 3), round((b.origin_x + b.width) / w, 3),
                    round((b.origin_y + b.height) / h, 3)])
    return sorted(out, key=lambda f: -(f[2] - f[0]) * (f[3] - f[1]))


def person_box(rgb) -> list[float] | None:
    """The box round the person (MediaPipe matte above one half)."""
    import numpy as np
    from .people import person_matte_raw
    m = person_matte_raw(rgb) > 0.5
    if m.mean() < 0.01:
        return None
    rows, cols = np.where(m.any(axis=1))[0], np.where(m.any(axis=0))[0]
    h, w = m.shape
    return [round(cols.min() / w, 3), round(rows.min() / h, 3), round((cols.max() + 1) / w, 3), round((rows.max() + 1) / h, 3)]


def people_in_shot(video: str, shot: dict, samples: int = 3) -> dict:
    """Faces (union over a few frames) and the person's box for one shot."""
    from .media import read_frame
    a, b = shot["start"], shot["end"]
    times = [a + (b - a) * (k + 0.5) / samples for k in range(samples)]
    faces, persons = [], []
    for t in times:
        f = read_frame(video, t, width=540)
        faces += faces_in(f)
        p = person_box(f)
        if p:
            persons.append(p)
    union = lambda boxes: [round(min(x[0] for x in boxes), 3), round(min(x[1] for x in boxes), 3),
                           round(max(x[2] for x in boxes), 3), round(max(x[3] for x in boxes), 3)] if boxes else None
    groups: list[list] = []
    for f in faces:
        for g in groups:
            if _iou(g[0], f) > 0.2:
                g.append(f)
                break
        else:
            groups.append([f])
    return {"faces": [union(g) for g in groups if len(g) >= max(1, samples // 2)] or [union(g) for g in groups],
            "person": union(persons)}


def body_lift(video: str, shot: dict) -> str | None:
    """The lift the body is doing in a shot (bench, squat, deadlift...), from its joints, or None: a talking
    head nods and waves, which moves like reps, but its body is not lying, squatting or hinging."""
    try:
        from . import lifts
        return lifts.measure(video, (shot["start"], shot["end"])).get("lift") or None
    except Exception:                             # no MediaPipe, no body found, or a shot it cannot read
        return None


def reps_in_shot(video: str, shot: dict) -> dict:
    from . import reps as rp
    if shot["end"] - shot["start"] < 1.0:
        return {"reps": [], "unsure": True, "body": None}
    try:
        r = rp.measure(video, between=(shot["start"], shot["end"]))
    except EditError:
        r = {"reps": [], "unsure": True}
    inside = [x for x in r["reps"] if x["start"] >= shot["start"] - 0.05 and x["end"] <= shot["end"] + 0.05]
    return {"reps": [{"start": x["start"], "end": x["end"], "depth": x.get("depth")} for x in inside],
            "unsure": bool(r.get("unsure")) or len(inside) != len(r["reps"]), "body": body_lift(video, shot)}


# ---------------------------------------------------------------- spoken lines

def spoken_lines(words_json: str | Path) -> list[dict]:
    """His lines from a transcript (whisper-style segments, or a flat word list) with the hook types each fits."""
    from .story import classify_hook
    d = json.loads(Path(words_json).read_text())
    segs = d.get("segments") if isinstance(d, dict) else None
    out = []
    if segs:
        for s in segs:
            text = s["text"].strip()
            ws = s.get("words") or []
            out.append({"start": round(ws[0]["start"] if ws else s["start"], 2),
                        "end": round(ws[-1]["end"] if ws else s["end"], 2), "text": text,
                        "hook_types": classify_hook(text)})
    return out


# ---------------------------------------------------------------- the map

def build(video: str, words: str | Path | None = None, people: bool = True, reps: bool = True,
          ocr=ocr_image, fps: float = SAMPLE_FPS) -> dict:
    """The whole map of one video."""
    from .reference import palette
    meta = info(video)
    shots = shots_from(scene_cuts(video), meta.duration)
    tracks = merge_lines(track_text(read_text(video, fps=fps, ocr=ocr), step=1 / fps))
    sorted_ = classify(tracks, meta.duration, spoken_words(words))
    titles = title_spans(tracks, pad=(0.0, 0.0))
    from .media import read_frame
    for t in titles:                              # out to its plate (pill, tag, emoji), plus a hair
        f = read_frame(video, (t["start"] + t["end"]) / 2, width=540)
        b = grow_to_plate(f, t["box"])
        t["box"] = [round(max(0.0, b[0] - TITLE_MARGIN), 3), round(max(0.0, b[1] - TITLE_MARGIN), 3),
                    round(min(1.0, b[2] + TITLE_MARGIN), 3), round(min(1.0, b[3] + TITLE_MARGIN), 3)]
    titles = snap_to_cuts(refine_edges(video, titles), [s["start"] for s in shots[1:]])
    cuts = [s["start"] for s in shots[1:]]
    frames = read_frames(video, 0.0, meta.duration, fps=10.0, width=180)
    insets = [i for i in find_insets(frames, 10.0, cuts)
              if not any(_iou(i["box"], t["box"]) > 0.5 and i["start"] < t["end"] and t["start"] < i["end"]
                         for t in titles)]
    insets = refine_edges(video, insets)
    for s in shots:
        mid = (s["start"] + s["end"]) / 2
        s["colours"] = palette(video, mid, colours=4)
        if people:
            s.update(people_in_shot(video, s))
        if reps:
            s["lift"] = reps_in_shot(video, s)
            # a talking head nods and gestures, which the rep finder reads as reps: a lift is a shot
            # whose reps are sure and where no face fills the frame
            big_face = any(f[3] - f[1] > 0.12 for f in s.get("faces") or [])
            lf = s["lift"]
            lf["likely"] = bool(lf["body"]) or (bool(lf["reps"]) and not lf["unsure"] and not big_face)
    return {
        "video": str(video), "width": meta.width, "height": meta.height, "fps": meta.fps,
        "duration": round(meta.duration, 3), "shots": shots,
        "title": titles, "caption_band": sorted_["caption_band"], "insets": insets,
        "labels": [{"text": t.text, "start": t.start, "end": t.end, "box": [round(v, 3) for v in t.box]}
                   for t in tracks if t.kind == "label" and t.end - t.start >= 0.6],
        "lines": spoken_lines(words) if words else [],
    }


def save(m: dict, out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n")
    return out


def summary(m: dict) -> str:
    lines = [f"{Path(m['video']).name}: {m['duration']:.1f}s, {len(m['shots'])} shots, {len(m['lines'])} spoken lines"]
    for t in m["title"]:
        lines.append(f"  title {t['start']:.2f}-{t['end']:.2f}s at {t['box']}: {t['text']}")
    b = m["caption_band"]
    if b:
        lines.append(f"  captions in a band {b['top']:.0%}-{b['bottom']:.0%} down ({b['words']} words seen)")
    for i in m["insets"]:
        lines.append(f"  inset {i['start']:.2f}-{i['end']:.2f}s at {i['box']}")
    for lb in m["labels"][:8]:
        lines.append(f"  label {lb['start']:.2f}-{lb['end']:.2f}s at {lb['box']}: {lb['text'][:40]}")
    for s in m["shots"]:
        bits = []
        if s.get("faces"):
            bits.append(f"{len(s['faces'])} face(s)")
        if s.get("lift", {}).get("likely"):
            bits.append(f"a lift, {len(s['lift']['reps'])} rep(s)")
        lines.append(f"  shot {s['start']:.2f}-{s['end']:.2f}s {', '.join(bits)}")
    return "\n".join(lines)

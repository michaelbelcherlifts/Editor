"""The mask glitch transition (DM reel #11, anderson.taii's "top five transitions", number 2).

In the last few frames before a cut, the next shot's subject, cut out by a mask, blinks over the outgoing
shot on alternate frames: a white silhouette of it, the outgoing shot, the subject in colour, the outgoing
shot, and then the cut to the full next shot. About 4 frames (0.17 s), no movement.

The subject's mask comes from, in order: a mask picture you give (`mask`, white = the subject), the person
matte (MediaPipe) when the next shot has a person in it, or GrabCut on the middle of the frame (OpenCV), which
finds a central object such as a building, a barbell or a plate stack. The outgoing frames are baked into a
new clip; lengths do not change.
"""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import replace
from pathlib import Path

from .edl import EditError, EditList, _join
from .media import info

_VIDEO_OUT = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]
PATTERN = ("silhouette", "outgoing", "colour", "outgoing")   # the beat, repeated back from the cut


def centre_matte(rgb, box: float = 0.12):
    """The main object in the middle of the frame (GrabCut seeded with a box inset by `box` of each side),
    feathered: floats 0..1, H x W."""
    import cv2
    import numpy as np
    h, w = rgb.shape[:2]
    scale = min(1.0, 360 / w)                        # GrabCut is slow; find the shape small, then scale up
    small = cv2.resize(rgb, (max(8, int(w * scale)), max(8, int(h * scale))))
    sh, sw = small.shape[:2]
    mask = np.zeros((sh, sw), np.uint8)
    rect = (int(sw * box), int(sh * box), int(sw * (1 - 2 * box)), int(sh * (1 - 2 * box)))
    bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), mask, rect, bg, fg, 4, cv2.GC_INIT_WITH_RECT)
    m = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
    m = cv2.resize(m, (w, h))
    return cv2.GaussianBlur(m, (0, 0), max(w * 0.004, 1.0))


def subject_matte(rgb, mask: str | None = None, method: str = "auto"):
    """The incoming shot's subject as a matte 0..1. method "auto" (person if one fills at least 3% of the
    frame, else the centre object), "person" or "centre"; `mask` (a picture, white = subject) wins."""
    import numpy as np
    h, w = rgb.shape[:2]
    if mask:
        import cv2
        if not Path(mask).exists():
            raise EditError(f"no mask picture at {mask}")
        g = cv2.imread(str(mask), cv2.IMREAD_GRAYSCALE)
        if g is None:
            raise EditError(f"could not read the mask picture {mask}")
        return cv2.resize(g, (w, h)).astype(np.float32) / 255.0
    if method not in ("auto", "person", "centre"):
        raise EditError("the mask method is auto, person or centre")
    if method in ("auto", "person"):
        try:
            from .people import person_matte_image
            m = person_matte_image(rgb)
            if method == "person" or float((m > 0.5).mean()) >= 0.03:
                return m
        except Exception:
            if method == "person":
                raise EditError("finding the person needs MediaPipe (the people extra)") from None
    return centre_matte(rgb)


def glitch_frame(frame, incoming, matte, beat: str):
    """One frame of the blink: `beat` is "silhouette" (the subject's shape in white over the outgoing frame),
    "colour" (the subject itself over it) or "outgoing" (left alone)."""
    import numpy as np
    if beat == "outgoing":
        return frame
    m = np.asarray(matte, np.float32)[..., None]
    top = np.full_like(frame, 255, dtype=np.float32) if beat == "silhouette" else incoming.astype(np.float32)
    return np.clip(frame.astype(np.float32) * (1 - m) + top * m, 0, 255).astype(np.uint8)


def beats(n: int) -> list[str]:
    """The pattern for n frames, lined up so the last frame before the cut is an "outgoing" one."""
    return [PATTERN[(k - n) % len(PATTERN)] for k in range(n)]


def _read(src: str, start: float, frames: int, fps: float, w: int, h: int):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.6f}", "-i", src, "-vf", f"fps={fps:g},scale={w}:{h}",
                          "-frames:v", str(frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    got = len(raw) // (w * h * 3)
    if got == 0:
        raise EditError(f"could not read frames from {Path(src).name} at {start:.2f}s")
    pics = np.frombuffer(raw[:got * w * h * 3], dtype=np.uint8).reshape(got, h, w, 3)
    while len(pics) < frames:
        pics = np.concatenate([pics, pics[-1:]])
    return pics


def bake(src: str, start: float, frames: int, out: str | Path, fps: float, incoming: str, incoming_at: float,
         mask: str | None = None, method: str = "auto", max_width: int = 1920) -> Path:
    """Write `frames` frames of `src` from `start` with the incoming shot's subject (its frame at
    `incoming_at` seconds in `incoming`) blinking over them."""
    i = info(src)
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    pics = _read(src, start, frames, fps, w, h)
    nxt = _read(incoming, incoming_at, 1, fps, w, h)[0]
    matte = subject_matte(nxt, mask, method)
    body = b"".join(glitch_frame(p, nxt, matte, b).tobytes() for p, b in zip(pics, beats(frames)))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", f"{fps:g}", "-i", "-", *_VIDEO_OUT, str(out)], input=body, capture_output=True, check=True)
    return out


def apply(edit: EditList, at: int, folder: str | Path, frames: int = 4, mask: str | None = None,
          method: str = "auto", baker=bake) -> tuple[EditList, list[str]]:
    """Put the mask glitch on the cut at timeline frame `at` (or the nearest cut within half a second):
    the last `frames` frames before it are baked with the next shot's subject blinking over them."""
    if not 2 <= frames <= 12:
        raise EditError("the mask glitch is 2 to 12 frames (4 is the reel's)")
    cuts = [s for s, _ in edit.pieces()][1:]
    if not cuts:
        raise EditError("the edit has no cuts to put a mask glitch on")
    cut = min(cuts, key=lambda c: abs(c - at))
    if abs(cut - at) > edit.fps / 2:
        raise EditError(f"no cut within half a second of that time; the nearest is at frame {cut}")
    starts = [s for s, _ in edit.pieces()]
    k = starts.index(cut)
    before, after = edit.segments[k - 1], edit.segments[k]
    n = min(frames, before.duration)
    split = edit.split_at(cut - n)
    fps = edit.fps
    nxt_at = after.src_in / fps
    new_segs = []
    for start, seg in split.pieces():
        if start != cut - n:
            new_segs.append(seg)
            continue
        a = seg.src_in / fps
        key = hashlib.sha1(f"{Path(seg.source).resolve()}|{seg.src_in}|{seg.duration}|{Path(after.source).resolve()}|"
                           f"{after.src_in}|{mask}|{method}|{fps}".encode()).hexdigest()[:12]
        path = Path(folder) / f"{Path(seg.source).stem}-maskglitch-{key}.mp4"
        if not path.exists():
            baker(seg.source, a, seg.duration, path, fps, after.source, nxt_at, mask, method)
        new_segs.append(replace(seg, source=str(path), src_in=0, src_out=seg.duration,
                                note=f"mask glitch from {Path(seg.source).name} {a:.2f}s"))
    lines = [f"  mask glitch over the last {n} frames before the cut at frame {cut}: "
             f"the subject of {Path(after.source).name} blinks in"]
    return replace(split, segments=_join(new_segs)), lines

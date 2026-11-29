"""Blur transitions on a cut: a whip pan or a zoom blur, baked into the footage.

Resolve's scripting API cannot add a transition with a changing blur, so the
frames around the cut are baked: ffmpeg decodes the last few frames of the
outgoing clip and the first few of the incoming one, each frame is blurred
with numpy (strongest right at the cut, easing off on both sides), and the
two short pieces are written as new clips. The edit list then points at the
baked pieces. Lengths do not change, so overlays, sounds and the cut itself
stay where they were.

whip: a sideways smear, as if the camera was flicked from one shot to the next.
zoom: a radial smear out from the centre, as if rushing into the frame.
spin: the picture turns (up to a quarter turn) and smears round its centre, zoomed so no corner shows.
stretch: the picture stretches tall and smears up and down (Instagram Edits' Vertical Stretch).
ripple: rings ripple out from the centre while it pushes in (Edits' Zoom Ripple).
pixel: the house look's dissolve: the picture breaks into ever bigger blocks up to the cut
and comes back out of them after it, in steps like an old handheld.
Both are the transitions in cinematic military and gym edits that hide a
cut on a beat or a hit.
"""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import replace
from pathlib import Path

from .edl import EditError, EditList, _join
from .media import info

KINDS = ("whip", "zoom", "pixel", "spin", "stretch", "ripple")
PIXEL_STEPS = (1, 4, 8, 16, 28, 44, 64)   # block sizes, in pixels of a 1080-wide frame
_VIDEO_OUT = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]


def strengths(n: int, outgoing: bool) -> list[float]:
    """Blur strength 0 to 1 for each of n frames: rising to the cut on the outgoing side, falling after it."""
    if n <= 0:
        return []
    up = [((i + 1) / n) ** 2 for i in range(n)]  # eases in, strongest on the frame before the cut
    return up if outgoing else up[::-1]


def blur_frame(frame, amount: float, kind: str, direction: int = 1, samples: int | None = None):
    """Blur one frame (an H x W x 3 uint8 array). amount 0 to 1; whip slides by up to a third of the width."""
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    if kind == "pixel":
        k = amount ** 0.5   # the blocks start growing early, so the dissolve reads over every frame
        step = PIXEL_STEPS[min(len(PIXEL_STEPS) - 1, int(round(k * (len(PIXEL_STEPS) - 1))))]
        return mosaic(frame, max(2 if step > 1 else 1, int(round(step * min(w, h) / 1080))))
    acc = np.zeros(frame.shape, dtype=np.float32)
    # enough copies that neighbours sit a few pixels apart, so the smear reads as motion, not ghosts
    reach = amount * w / 3 if kind == "whip" else amount * w * 0.125
    samples = samples or int(min(48, max(9, reach / 4)))
    if kind == "whip":
        for k in range(samples):
            dx = int(round(direction * reach * (k / (samples - 1) - 0.5 + 0.5 * amount)))
            xs = np.clip(np.arange(w) - dx, 0, w - 1)
            acc += frame[:, xs]
    elif kind == "zoom":
        top = 1 + 0.25 * amount
        ys0, xs0 = np.arange(h) - h / 2, np.arange(w) - w / 2
        for k in range(samples):
            s = 1 + (top - 1) * k / (samples - 1)
            ys = np.clip((ys0 / s + h / 2).astype(int), 0, h - 1)
            xs = np.clip((xs0 / s + w / 2).astype(int), 0, w - 1)
            acc += frame[ys][:, xs]
    elif kind in ("spin", "stretch", "ripple"):
        samples = 7 if kind != "ripple" else 1
        ys0, xs0 = np.mgrid[0:h, 0:w].astype(np.float32)
        ys0 -= h / 2
        xs0 -= w / 2
        for k in range(samples):
            f = amount * (0.7 + 0.3 * k / max(samples - 1, 1))
            if kind == "spin":
                a = -direction * f * np.pi / 2
                c, si = np.cos(a), np.sin(a)
                z = abs(c) + abs(si) * max(w, h) / min(w, h)   # just enough zoom that no corner shows
                xs = (c * xs0 - si * ys0) / z
                ys = (si * xs0 + c * ys0) / z
            elif kind == "stretch":
                xs = xs0 / (1 + 0.15 * f)
                ys = ys0 / (1 + 2.0 * f)
            else:
                r = np.sqrt(xs0 ** 2 + ys0 ** 2) + 1e-3
                wave = 1 + 0.06 * amount * np.sin(r / (min(w, h) * 0.035) - amount * 12)
                z = 1 + 0.35 * amount
                xs, ys = xs0 * wave / z, ys0 * wave / z
            xi = np.clip((xs + w / 2).astype(np.int32), 0, w - 1)
            yi = np.clip((ys + h / 2).astype(np.int32), 0, h - 1)
            acc += frame[yi, xi]
    else:
        raise EditError(f"transition kind is one of: {', '.join(KINDS)}")
    return (acc / samples).astype(np.uint8)


def mosaic(frame, block: int):
    """Blocks of `block` pixels, each filled with its own average colour (the frame keeps its size)."""
    import numpy as np
    if block <= 1:
        return frame
    h, w = frame.shape[:2]
    hb, wb = -(-h // block), -(-w // block)
    pad = np.pad(frame, ((0, hb * block - h), (0, wb * block - w), (0, 0)), mode="edge").astype(np.float32)
    small = pad.reshape(hb, block, wb, block, 3).mean(axis=(1, 3))
    return np.repeat(np.repeat(small, block, 0), block, 1)[:h, :w].astype(np.uint8)


def bake(src: str, start: float, frames: int, out: str | Path, fps: float, kind: str, outgoing: bool,
         direction: int = 1, max_width: int = 1920) -> Path:
    """Write `frames` frames of `src` from `start` seconds, blurred for one side of a transition."""
    import numpy as np
    i = info(src)
    w, h = i.width, i.height
    if w > max_width:  # keep the blur quick on 4K; the export scales to the frame anyway
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    dec = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.6f}", "-i", src, "-vf", f"fps={fps:g},scale={w}:{h}",
                          "-frames:v", str(frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    got = len(dec) // (w * h * 3)
    if got == 0:
        raise EditError(f"could not read frames from {Path(src).name} at {start:.2f}s")
    pics = np.frombuffer(dec[:got * w * h * 3], dtype=np.uint8).reshape(got, h, w, 3)
    while len(pics) < frames:  # a short read at the end of a file: hold the last frame
        pics = np.concatenate([pics, pics[-1:]])
    amt = strengths(frames, outgoing)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    body = b"".join(blur_frame(p, a, kind, direction).tobytes() for p, a in zip(pics, amt))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", f"{fps:g}", "-i", "-", *_VIDEO_OUT, str(out)], input=body, capture_output=True, check=True)
    return out


def apply(edit: EditList, at: int, kind: str, folder: str | Path, frames: int = 6, direction: int = 1,
          baker=bake) -> tuple[EditList, list[str]]:
    """Put a `kind` blur transition on the cut at timeline frame `at` (or the nearest cut within half a second).

    `frames` is how many frames on each side are blurred. Returns the new edit and lines to report.
    """
    if kind not in KINDS:
        raise EditError(f"transition kind is one of: {', '.join(KINDS)}")
    if frames < 1:
        raise EditError("frames must be at least 1")
    cuts = [s for s, _ in edit.pieces()][1:]
    if not cuts:
        raise EditError("the edit has no cuts to put a transition on")
    cut = min(cuts, key=lambda c: abs(c - at))
    if abs(cut - at) > edit.fps / 2:
        raise EditError(f"no cut within half a second of that time; the nearest is at frame {cut}")
    starts = [s for s, _ in edit.pieces()]
    i = starts.index(cut)
    before, after = edit.segments[i - 1], edit.segments[i]
    n = min(frames, before.duration, after.duration)
    split = edit.split_at(cut - n).split_at(cut + n)
    fps = edit.fps
    new_segs, lines = [], []
    for start, seg in split.pieces():
        side = "out" if cut - n <= start < cut else "in" if cut <= start < cut + n else None
        if side is None:
            new_segs.append(seg)
            continue
        a = seg.src_in / fps
        key = hashlib.sha1(f"{Path(seg.source).resolve()}|{seg.src_in}|{seg.duration}|{kind}|{side}|{direction}|{fps}"
                           .encode()).hexdigest()[:12]
        path = Path(folder) / f"{Path(seg.source).stem}-{kind}-{side}-{key}.mp4"
        if not path.exists():
            baker(seg.source, a, seg.duration, path, fps, kind, side == "out", direction)
        note = f"{kind} transition ({side}) from {Path(seg.source).name} {a:.2f}s"
        new_segs.append(replace(seg, source=str(path), src_in=0, src_out=seg.duration, note=note))
    lines.append(f"  {kind} {'dissolve' if kind == 'pixel' else 'blur'} over {n} frames each side of the cut at frame {cut}")
    return replace(split, segments=_join(new_segs)), lines

"""Stickers: a picture with its background taken off, a white die-cut border and a soft shadow, slapped onto a
clip with a pop and left rocking (meme stickers, reaction stickers, rotating stickers).

The background goes by the picture's own alpha (a PNG), or `cut="person"` (the person mask, for a photo of
someone), or `cut="flat"` (a plain backdrop keyed out from the corners' colour), or `cut="none"` (a square
photo sticker). Moves (`MOTIONS`): rock (tilts side to side), spin (keeps turning), bob (floats up and down),
pulse (beats bigger and back), still.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from .edl import EditError

CUTS = ("auto", "person", "flat", "none")
MOTIONS = ("rock", "spin", "bob", "pulse", "still")


def cut_out(rgba, cut: str = "auto"):
    """The picture with its background taken away (RGBA uint8)."""
    import cv2
    import numpy as np
    if cut not in CUTS:
        raise EditError(f"cut is one of {', '.join(CUTS)}")
    if cut == "auto":
        cut = "none" if rgba[..., 3].min() < 250 else "flat"
        if cut == "none":                                   # it already has its own alpha
            return rgba
    if cut == "none":
        return rgba
    rgb = np.ascontiguousarray(rgba[..., :3])
    if cut == "person":
        from .people import person_matte_raw
        a = person_matte_raw(rgb)
        a = np.clip((a - 0.4) / 0.3, 0, 1)
    else:
        h, w = rgb.shape[:2]
        k = max(2, min(h, w) // 40)
        corners = np.concatenate([rgb[:k, :k].reshape(-1, 3), rgb[:k, -k:].reshape(-1, 3), rgb[-k:, :k].reshape(-1, 3),
                                  rgb[-k:, -k:].reshape(-1, 3)]).astype(np.float32)
        bg = np.median(corners, axis=0)
        d = np.sqrt(((rgb.astype(np.float32) - bg) ** 2).sum(2))
        tol = max(24.0, float(np.percentile(np.sqrt(((corners - bg) ** 2).sum(1)), 95)) * 2.2)
        fg = (d > tol).astype(np.uint8)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(fg)      # keep the solid shapes, drop specks
        keep = np.zeros_like(fg)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] > 0.01 * fg.size:
                keep[labels == i] = 1
        keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.2)
    out = rgba.copy()
    out[..., 3] = (np.minimum(rgba[..., 3] / 255, a) * 255).astype(np.uint8)
    return out


def die_cut(rgba, border: float = 0.035, colour: str = "#ffffff", shadow: float = 0.45):
    """The sticker look: a solid border round the shape and a soft drop shadow (RGBA uint8, padded)."""
    import cv2
    import numpy as np
    h, w = rgba.shape[:2]
    b = max(2, int(border * max(h, w)))
    pad = b * 3
    a = np.pad(rgba[..., 3], pad).astype(np.float32) / 255
    rgb = np.pad(rgba[..., :3], ((pad, pad), (pad, pad), (0, 0))).astype(np.float32) / 255
    ring = cv2.dilate((a > 0.4).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * b + 1, 2 * b + 1)))
    ring = cv2.GaussianBlur(ring.astype(np.float32), (0, 0), 0.8)
    c = np.array([int(colour.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)], np.float32)
    body_rgb = rgb * a[..., None] + c * (1 - a[..., None])
    body_a = np.maximum(a, ring)
    sh = cv2.GaussianBlur(body_a, (0, 0), b * 0.9)
    sh = np.roll(np.roll(sh, b // 2, axis=0), b // 3, axis=1) * shadow
    out_a = body_a + sh * (1 - body_a)
    out_rgb = np.where(out_a[..., None] > 1e-4, body_rgb * body_a[..., None] / np.maximum(out_a[..., None], 1e-4), 0)
    return (np.dstack([out_rgb, out_a]) * 255 + 0.5).clip(0, 255).astype(np.uint8)


def _pose(motion: str, u: float, dur: float, tilt: float):
    """(scale, angle) of the sticker u seconds after it lands."""
    pop = 0.22
    if u < pop:                                                  # slapped on: grows past full size and settles
        v = u / pop
        s = 1.25 * math.sin(v * math.pi / 2) if v < 0.7 else 1.25 - 0.25 * (v - 0.7) / 0.3
        return max(0.0, s), tilt - 14 * (1 - v)
    t = u - pop
    if dur - u < 0.18:                                           # and flicked off at the end
        v = 1 - (dur - u) / 0.18
        k = 1 - v * v
    else:
        k = 1.0
    if motion == "rock":
        return k, tilt + 7 * math.sin(t * 5.0)
    if motion == "spin":
        return k, tilt + 120 * t
    if motion == "bob":
        return k * (1 + 0.03 * math.sin(t * 4)), tilt + 2 * math.sin(t * 2.2)
    if motion == "pulse":
        return k * (1 + 0.08 * max(0.0, math.sin(t * 2 * math.pi * 2))), tilt
    return k, tilt


def place(clip: str, image: str, out: str, at: float = 0.0, dur: float = 2.0, x: float = 0.5, y: float = 0.3,
          size: float = 0.35, cut: str = "auto", motion: str = "rock", tilt: float = -6.0, border: float = 0.035,
          colour: str = "#ffffff") -> dict:
    """The sticker on `clip` from `at` for `dur` seconds, centred at (x, y) of the frame, `size` of its width.
    The clip's sound is kept."""
    import cv2
    import numpy as np
    from PIL import Image

    from .media import has_audio, info
    if motion not in MOTIONS:
        raise EditError(f"motion is one of {', '.join(MOTIONS)}")
    if not Path(image).exists():
        raise EditError(f"no picture at {image}")
    i = info(clip)
    fps = i.fps or 30
    w, h = i.width - i.width % 2, i.height - i.height % 2
    pic = np.array(Image.open(image).convert("RGBA"))
    st = die_cut(cut_out(pic, cut), border, colour)
    sw = max(8, int(w * size))
    st = cv2.resize(st, (sw, max(8, int(st.shape[0] * sw / st.shape[1]))), interpolation=cv2.INTER_AREA)
    src = st.astype(np.float32) / 255
    src[..., :3] *= src[..., 3:4]
    sh_, sw_ = src.shape[:2]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", clip, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                            "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    tmp = str(Path(out).with_suffix(".video.mp4"))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                            "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    n, size_px = 0, w * h * 3
    try:
        while True:
            buf = dec.stdout.read(size_px)
            if len(buf) < size_px:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            u = n / fps - at
            if 0 <= u < dur:
                s, ang = _pose(motion, u, dur, tilt)
                if s > 0.01:
                    m = cv2.getRotationMatrix2D((sw_ / 2, sh_ / 2), -ang, s)
                    m[0, 2] += x * w - sw_ / 2
                    m[1, 2] += y * h - sh_ / 2
                    lay = cv2.warpAffine(src, m, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
                    f = frame.astype(np.float32) / 255
                    f = lay[..., :3] + f * (1 - lay[..., 3:4])
                    frame = (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)
            enc.stdin.write(frame.tobytes())
            n += 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the sticker")
    if has_audio(clip):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", clip, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
        Path(tmp).unlink(missing_ok=True)
    else:
        Path(tmp).replace(out)
    return {"out": out, "frames": n, "length": round(n / fps, 3)}


def make_png(image: str, out: str, cut: str = "auto", border: float = 0.035, colour: str = "#ffffff") -> str:
    """The sticker as a PNG (to drop on a track in DaVinci and key its own moves)."""
    import numpy as np
    from PIL import Image
    pic = np.array(Image.open(image).convert("RGBA"))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(die_cut(cut_out(pic, cut), border, colour)).save(out)
    return out

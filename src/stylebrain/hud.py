"""The HUD tracker (burner report 29 Nov, session 2: damnn_.danny's "This took forever.." edit): green
tracking boxes pinned to points on him, joined by dotted lines, small readouts beside each box, a grey
picture-in-picture panel showing a zoomed detail, and glitch panels that jump on the beat. For a lift:
boxes on the hands (the bar runs between them) and the head, the inset zoomed on the grip.

The points come from body tracking (`bodypose`, MediaPipe, local) through `follow.anchor_path`. The frames
are drawn with OpenCV and baked into a copy of the clip; outside `start` to `end` the picture is untouched.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .edl import EditError
from .media import has_audio, info

_VIDEO_OUT = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]
LABELS = {"head": "HEAD", "chest": "CORE", "hips": "HIPS", "left_hand": "GRIP L", "right_hand": "GRIP R",
          "feet": "BASE"}


def _hex(colour: str):
    c = colour.lstrip("#")
    if len(c) != 6:
        raise EditError("colours are #rrggbb")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return (r, g, b)


def _at(path: list, t: float):
    """The point on a [[t, x, y]] path at time t (linear between samples, held at the ends)."""
    if t <= path[0][0]:
        return path[0][1], path[0][2]
    for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:]):
        if t <= t1:
            k = (t - t0) / max(t1 - t0, 1e-6)
            return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
    return path[-1][1], path[-1][2]


def _dotted(img, p, q, colour, thick, gap):
    import cv2
    import numpy as np
    d = float(np.hypot(q[0] - p[0], q[1] - p[1]))
    for s in np.arange(0, d, gap * 2):
        a = (int(p[0] + (q[0] - p[0]) * s / d), int(p[1] + (q[1] - p[1]) * s / d))
        e = min(d, s + gap)
        b = (int(p[0] + (q[0] - p[0]) * e / d), int(p[1] + (q[1] - p[1]) * e / d))
        cv2.line(img, a, b, colour, thick, cv2.LINE_AA)


def _corners(img, c, half, colour, thick):
    """A tracking box drawn as four corner brackets."""
    import cv2
    x, y = c
    k = int(half * 0.45)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = int(x + sx * half), int(y + sy * half)
            cv2.line(img, (cx, cy), (cx - sx * k, cy), colour, thick, cv2.LINE_AA)
            cv2.line(img, (cx, cy), (cx, cy - sy * k), colour, thick, cv2.LINE_AA)
    cv2.circle(img, (int(x), int(y)), max(2, thick), colour, -1, cv2.LINE_AA)


def _glitch(img, seed: int, amount: float):
    """A few horizontal panels shifted sideways, with the red and blue pulled apart."""
    import numpy as np
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    out = img.copy()
    for _ in range(4):
        y0 = int(rng.uniform(0, h * 0.9))
        bh = int(rng.uniform(h * 0.02, h * 0.08))
        out[y0:y0 + bh] = np.roll(out[y0:y0 + bh], int(rng.uniform(-1, 1) * w * 0.08 * amount), axis=1)
    s = max(1, int(w * 0.006 * amount))
    out[..., 0] = np.roll(out[..., 0], s, axis=1)
    out[..., 2] = np.roll(out[..., 2], -s, axis=1)
    return out


def hud_frame(frame, points: dict, t: float, colour=(57, 255, 20), inset: str | None = None, zoom: float = 2.5,
              glitch: float = 0.0, seed: int = 0, panel: tuple = (0.6, 0.12)):
    """One frame with the HUD drawn on it. `points` maps a name to (x, y) in shares of the frame."""
    import cv2
    import numpy as np
    img = np.ascontiguousarray(frame.copy())
    h, w = img.shape[:2]
    u = w / 1080
    thick = max(1, int(round(3 * u)))
    half = 56 * u
    px = {k: (x * w, y * h) for k, (x, y) in points.items()}
    names = list(px)
    for a, b in zip(names, names[1:]):
        _dotted(img, px[a], px[b], colour, max(1, thick - 1), 10 * u)
    font = cv2.FONT_HERSHEY_SIMPLEX
    for i, k in enumerate(names):
        c = px[k]
        _corners(img, c, half, colour, thick)
        lbl = f"{LABELS.get(k, k.upper())} {i + 1:02d}"
        read = f"X{points[k][0]:.3f} Y{points[k][1]:.3f}"
        org = (int(c[0] + half + 8 * u), int(c[1] - half * 0.4))
        cv2.putText(img, lbl, org, font, 0.75 * u, colour, max(1, thick - 1), cv2.LINE_AA)
        cv2.putText(img, read, (org[0], int(org[1] + 26 * u)), font, 0.55 * u, colour, 1, cv2.LINE_AA)
    if inset and inset in px:
        cx, cy = px[inset]
        side = int(w * 0.34)
        r = max(4, int(side / (2 * zoom)))          # the crop is the panel's size divided by the zoom
        x0, y0 = int(np.clip(cx - r, 0, w - 2 * r)), int(np.clip(cy - r, 0, h - 2 * r))
        crop = frame[y0:y0 + 2 * r, x0:x0 + 2 * r]
        if crop.size:
            g = cv2.cvtColor(cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
            g = cv2.resize(g, (side, side), interpolation=cv2.INTER_LINEAR)
            ix, iy = int(w * panel[0]), int(h * panel[1])
            ix = min(ix, w - side - int(8 * u))
            img[iy:iy + side, ix:ix + side] = g
            cv2.rectangle(img, (ix, iy), (ix + side, iy + side), colour, thick)
            cv2.putText(img, f"ZOOM x{zoom:.1f}  {LABELS.get(inset, inset.upper())}", (ix, iy - int(10 * u)), font,
                        0.6 * u, colour, max(1, thick - 1), cv2.LINE_AA)
            _dotted(img, (cx, cy), (ix, iy + side), colour, max(1, thick - 1), 8 * u)
            cv2.rectangle(img, (x0, y0), (x0 + 2 * r, y0 + 2 * r), colour, 1)
    if glitch > 0:
        img = _glitch(img, seed, glitch)
    return img


def bake(src: str, out: str, paths: dict, start: float = 0.0, end: float | None = None, colour: str = "#39ff14",
         inset: str | None = "right_hand", zoom: float = 2.5, beats: list | None = None, fade: float = 0.2,
         panel: tuple = (0.6, 0.12)) -> str:
    """A copy of `src` with the HUD on it from `start` to `end` seconds. `paths` maps point names to
    [[t, x, y]] paths (t from `start`); `inset` is the point the grey zoom panel shows; `beats` are clip
    times where the picture glitches for about 0.1 s. The HUD flickers on over `fade` seconds. `panel` is the
    zoom panel's top-left corner in shares of the frame (keep it off the hook text)."""
    import numpy as np
    if not paths:
        raise EditError("the HUD needs at least one point to track")
    if inset and inset not in paths:
        raise EditError(f"the inset point {inset} is not one of the tracked points")
    if not 1.2 <= zoom <= 6:
        raise EditError("zoom is 1.2 to 6")
    i = info(src)
    w, h = i.width - i.width % 2, i.height - i.height % 2
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("the HUD needs end after start")
    rgb = _hex(colour)
    beats = sorted(float(b) for b in (beats or []))
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"crop={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    out_p = Path(out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{i.fps:g}",
           "-i", "-", "-i", src, "-map", "0:v"]
    cmd += (["-map", "1:a", "-c:a", "copy"] if has_audio(src) else [])
    enc = subprocess.Popen(cmd + _VIDEO_OUT + ["-shortest", str(out_p)], stdin=subprocess.PIPE)
    n, size = 0, w * h * 3
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / i.fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            on = min(1.0, (t - start) / max(fade, 1e-3))
            if on < 1 and int(t * 30) % 2:            # flicker on, like a display waking up
                enc.stdin.write(buf)
                continue
            pts = {k: _at(p, t - start) for k, p in paths.items()}
            g = next((1.0 - (t - b) / 0.1 for b in beats if 0 <= t - b < 0.1), 0.0)
            enc.stdin.write(hud_frame(frame, pts, t, rgb, inset, zoom, g, seed=n, panel=panel).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the HUD clip")
    return str(out_p)

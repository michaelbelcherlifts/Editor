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
flip: the picture turns away on its vertical axis in perspective and the next shot turns in from the
other side (Edits' 3D rotate), over a dim, soft copy of the frame.
glitch: colour channels split and slices of the picture jump sideways (Edits' Glitch Out).
displace: the picture warps in liquid waves (Edits' Displace).
maskflash: everything but him flashes white into the cut and fades back after it, so he stays in the
frame through the flash (the Resolve mask flash; his matte from MediaPipe, a plain flash without a person).
particles: the picture breaks into squares that drift apart and fade (Edits' Particles In and Out).
pixel: the house look's dissolve: the picture breaks into ever bigger blocks up to the cut
and comes back out of them after it, in steps like an old handheld.
slice: a band slice (ishaanthakurr's physique reel, Nov 2026): the picture splits into horizontal
bands that slide sideways in turn, furthest on the frame either side of the cut. Cleaner than glitch:
no colour split.
burn: a film burn / light leak: warm orange and red light floods in from one edge (`direction` 1 from the
left, -1 from the right), the picture overexposes and softens towards white at the cut, then the light
drains away off the incoming shot. The cinematic cross-cut of film and travel edits; gentle, no smear.
invertglitch: the inverted glitch (nunagnextdoor's Resolve tutorial, Dec 2026): the frames right at the cut
turn negative, jump sideways and split red from blue; the frames either side get a lighter shake. Best at
2 frames a side.
blastoff: the villain-team blast-off (Michael, 7 Dec: the cartoon villains' exit): the outgoing picture
spins away, shrinking, up into a deep evening sky trailed by speed lines, and leaves a twinkle star on the
cut; the next shot opens out of a spinning crest (our own star badge, no show's emblem). Give it 12 to 16
frames a side so the flight reads.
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

KINDS = ("whip", "zoom", "pixel", "spin", "stretch", "ripple", "flip", "glitch", "displace", "particles", "maskflash", "slice", "burn", "invertglitch", "blastoff", "vortex")
SLICE_BANDS = 8         # bands in the band slice, top to bottom
PIXEL_STEPS = (1, 4, 8, 16, 28, 44, 64)   # block sizes, in pixels of a 1080-wide frame
_VIDEO_OUT = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p"]


def strengths(n: int, outgoing: bool) -> list[float]:
    """Blur strength 0 to 1 for each of n frames: rising to the cut on the outgoing side, falling after it."""
    if n <= 0:
        return []
    up = [((i + 1) / n) ** 2 for i in range(n)]  # eases in, strongest on the frame before the cut
    return up if outgoing else up[::-1]


def blur_frame(frame, amount: float, kind: str, direction: int = 1, samples: int | None = None,
               outgoing: bool = True, matte=None, axis: str = "x", distance: float = 1.0, smear: float = 1.0):
    """Blur one frame (an H x W x 3 uint8 array). amount 0 to 1; whip slides by up to a third of the width.
    `outgoing` says which side of the cut the frame is on (flip turns the other way coming in).
    The whip takes the three settings of a camera whip (burner report 5 Dec, rooksportsdidit): `axis` "x" or
    "y" with `direction` for which way the camera moves, `distance` for how far it throws the picture and
    `smear` for how much it smears (1 and 1 are the old whip)."""
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    if kind == "slice":
        return slice_frame(frame, amount, direction)
    if kind == "maskflash":
        return mask_flash(frame, amount, matte)
    if kind == "burn":
        return burn_frame(frame, amount, direction, outgoing)
    if kind == "invertglitch":
        return invert_glitch(frame, amount, direction, outgoing)
    if kind == "blastoff":
        return blast_off(frame, amount, direction, outgoing)
    if kind in ("flip", "glitch", "displace", "particles"):
        return _in_out(frame, amount, kind, direction, outgoing)
    if kind == "pixel":
        k = amount ** 0.5   # the blocks start growing early, so the dissolve reads over every frame
        step = PIXEL_STEPS[min(len(PIXEL_STEPS) - 1, int(round(k * (len(PIXEL_STEPS) - 1))))]
        return mosaic(frame, max(2 if step > 1 else 1, int(round(step * min(w, h) / 1080))))
    acc = np.zeros(frame.shape, dtype=np.float32)
    # enough copies that neighbours sit a few pixels apart, so the smear reads as motion, not ghosts
    span = w if axis == "x" else h
    reach = amount * span / 3 * smear if kind == "whip" else amount * w * 0.125
    samples = samples or int(min(48, max(9, reach / 4)))
    if kind == "whip":
        throw = amount * span / 3 * 0.5 * amount * distance
        for k in range(samples):
            d = int(round(direction * (reach * (k / max(samples - 1, 1) - 0.5) + throw)))
            if axis == "x":
                acc += frame[:, np.clip(np.arange(w) - d, 0, w - 1)]
            else:
                acc += frame[np.clip(np.arange(h) - d, 0, h - 1)]
    elif kind == "zoom":
        top = 1 + 0.25 * amount
        ys0, xs0 = np.arange(h) - h / 2, np.arange(w) - w / 2
        for k in range(samples):
            s = 1 + (top - 1) * k / (samples - 1)
            ys = np.clip((ys0 / s + h / 2).astype(int), 0, h - 1)
            xs = np.clip((xs0 / s + w / 2).astype(int), 0, w - 1)
            acc += frame[ys][:, xs]
    elif kind in ("spin", "stretch", "ripple", "vortex"):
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
            elif kind == "vortex":
                # vortex blur (burner report 5 Dec, themotionpulse): the picture twists round the centre,
                # hardest in the middle and fading to the edges, smeared along the turn, with a small push in
                r = np.sqrt(xs0 ** 2 + ys0 ** 2) / (0.5 * np.hypot(w, h))
                a = -direction * f * np.pi * 1.6 * np.clip(1 - r, 0, 1) ** 2
                c, si = np.cos(a), np.sin(a)
                z = 1 + 0.12 * f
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


def mask_flash(frame, amount: float, matte=None):
    """The room flashes white while the person (matte 0..1, H x W) stays as he is; no matte flashes it all."""
    import numpy as np
    f = frame.astype(np.float32)
    k = min(1.0, amount * 1.15)
    bg = f + (255 - f) * k
    if matte is None:
        return bg.astype(np.uint8)
    m = np.asarray(matte, np.float32)[..., None]
    rim = np.clip(m * (1 - m) * 4, 0, 1) * 60 * k          # a bright edge where he meets the flash
    return np.clip(f * m + bg * (1 - m) + rim, 0, 255).astype(np.uint8)


def burn_frame(frame, amount: float, direction: int = 1, outgoing: bool = True):
    """One frame of the film burn: a warm leak (orange into red at its edge, near white at its heart) blooms
    in from the left (direction 1) or right edge, screen-blended so it lightens and never darkens, with the
    picture softening as the light peaks. The leak drifts a little across the cut so it reads as moving light."""
    import cv2
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    a = float(min(1.0, amount))
    f = frame.astype(np.float32) / 255
    if a > 0.4:                                       # the picture softens as the light takes over
        f = cv2.GaussianBlur(f, (0, 0), max(0.5, (a - 0.4) * w * 0.012))
    xs = np.linspace(0, 1, w, dtype=np.float32)
    if direction < 0:
        xs = xs[::-1]
    ys = np.linspace(0, 1, h, dtype=np.float32)
    drift = 0.08 * (a if outgoing else 2 - a)         # the hot spot keeps moving the same way through the cut
    cx, cy = -0.15 + 1.1 * a ** 1.4 + drift, 0.35 + 0.1 * np.sin(3 * drift)
    d = np.sqrt((xs[None, :] - cx) ** 2 * 1.0 + ((ys[:, None] - cy) * h / w) ** 2 * 0.6)
    glow = np.exp(-(d / (0.25 + 0.9 * a)) ** 2) * (0.35 + 0.65 * a)
    edge = np.clip(1 - xs[None, :] / (0.15 + 0.7 * a), 0, 1) ** 1.5 * a   # light pouring in from its edge
    lum = np.clip(glow + edge * 0.8, 0, 1)[..., None]
    l0 = lum[..., 0]
    colour = np.stack([np.ones_like(l0), 0.22 + 0.68 * l0 ** 1.6, 0.04 + 0.6 * l0 ** 3.5], -1)                              # red at the fringe, orange, then near white at the core
    leak = lum * colour
    out = 1 - (1 - f) * (1 - leak)                     # screen blend
    out = out + (1 - out) * max(0.0, a - 0.75) * 2.4   # a white flash frame right at the cut
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def invert_glitch(frame, amount: float, direction: int = 1, outgoing: bool = True):
    """One frame of the inverted glitch: at full strength (the frames on the cut) the picture goes negative,
    jumps sideways by up to 6% of the width and splits red from blue, with a few bands thrown further; below
    0.6 only the shake and a light split, so the inversion reads as one hard hit."""
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    rng = np.random.default_rng(int(amount * 997) + (0 if outgoing else 13))
    shift = int(round(amount * w * 0.06)) * direction * (1 if outgoing else -1)
    out = np.roll(frame, shift, axis=1)
    split = max(1, int(round(amount * w * 0.025)))
    out[..., 0] = np.roll(out[..., 0], split, axis=1)
    out[..., 2] = np.roll(out[..., 2], -split, axis=1)
    for _ in range(int(2 + amount * 5)):
        y0 = int(rng.integers(0, max(1, h - 2)))
        y1 = min(h, y0 + int(rng.integers(max(2, h // 60), max(3, h // 12))))
        out[y0:y1] = np.roll(out[y0:y1], int(rng.normal(0, amount * w * 0.1)), axis=1)
    if amount >= 0.6:
        out = 255 - out
    return out


BLAST_SKY = ((22, 18, 70), (110, 60, 150))      # evening sky, top to bottom (RGB)
BLAST_CREST = ((235, 60, 80), (255, 236, 120))  # the crest's red and its gold rim


def _sky(h: int, w: int):
    import numpy as np
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, bot = (np.array(c, np.float32) for c in BLAST_SKY)
    return np.broadcast_to(top * (1 - t) + bot * t, (h, w, 3)).copy()


def _star(points: int, cx: float, cy: float, r: float, inner: float, turn: float):
    """The corners of a star polygon (int32 for cv2)."""
    import numpy as np
    a = turn + np.arange(points * 2) * np.pi / points
    rr = np.where(np.arange(points * 2) % 2 == 0, r, r * inner)
    return np.stack([cx + rr * np.sin(a), cy - rr * np.cos(a)], 1).astype(np.int32)


def twinkle(img, cx: float, cy: float, size: float, shine: float = 1.0):
    """A four-point twinkle star (thin cross with a soft glow) drawn in place on a float image."""
    import cv2
    import numpy as np
    h, w = img.shape[:2]
    layer = np.zeros((h, w), np.float32)
    s = max(2.0, size)
    cv2.fillPoly(layer, [_star(4, cx, cy, s, 0.12, 0)], 1.0, lineType=cv2.LINE_AA)
    cv2.fillPoly(layer, [_star(4, cx, cy, s * 0.45, 0.2, np.pi / 4)], 1.0, lineType=cv2.LINE_AA)
    glow = cv2.GaussianBlur(layer, (0, 0), max(1.0, s * 0.35))
    a = np.clip(layer + glow * 1.5, 0, 1)[..., None] * shine
    img[:] = img * (1 - a) + 255 * a
    return img


def blast_off(frame, amount: float, direction: int = 1, outgoing: bool = True):
    """One frame of the villain-team blast-off. Outgoing (amount rising to 1 at the cut): the picture
    shrinks and spins away up into an evening sky (`direction` 1 up to the right, -1 up to the left) with
    speed lines behind it, and a twinkle star where it vanishes. Incoming (amount falling from 1): a spinning
    crest (our own star badge) fills the frame and shrinks away as the new shot opens out of a growing
    circle round it."""
    import cv2
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    a = float(min(1.0, amount))
    out = _sky(h, w)
    f = frame.astype(np.float32)
    if outgoing:
        e = a ** 1.6
        tx, ty = w / 2 + direction * e * w * 0.32, h / 2 - e * h * 0.38
        scale = max(0.004, 1 - 0.985 * e)
        rng = np.random.default_rng(3)
        for _ in range(14):                                    # speed lines, streaming away from the flight
            x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
            ln = (0.08 + 0.2 * rng.random()) * h * e
            cv2.line(out, (int(x0), int(y0)), (int(x0 - direction * ln * 0.55), int(y0 + ln)),
                     (255, 255, 255), max(1, w // 400), cv2.LINE_AA)
        out = out * (1 - 0.25 * e) + _sky(h, w) * 0.25 * e
        M = cv2.getRotationMatrix2D((w / 2, h / 2), -direction * e * 540, scale)
        M[0, 2] += tx - w / 2
        M[1, 2] += ty - h / 2
        pic = cv2.warpAffine(f, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        m = cv2.warpAffine(np.ones((h, w), np.float32), M, (w, h), flags=cv2.INTER_LINEAR)[..., None]
        out = pic * m + out * (1 - m)
        if a > 0.7:                                            # the twinkle where they vanish
            twinkle(out, tx, ty, w * 0.09 * ((a - 0.7) / 0.3) ** 0.7)
        return np.clip(out + 0.5, 0, 255).astype(np.uint8)
    # incoming: the crest spins and shrinks while the shot opens in a growing circle round it
    r_open = (1 - a) * np.hypot(w, h) * 0.55
    ys, xs = np.mgrid[0:h, 0:w]
    hole = np.clip((r_open - np.hypot(xs - w / 2, ys - h / 2)) / max(2.0, w * 0.01), 0, 1)[..., None]
    out = f * hole + out * (1 - hole)
    r = w * (0.08 + 0.5 * a)
    turn = (1 - a) * np.pi * 1.5 * direction
    red, gold = BLAST_CREST
    cv2.fillPoly(out, [_star(5, w / 2, h / 2, r * 1.12, 0.5, turn)], gold, lineType=cv2.LINE_AA)
    cv2.fillPoly(out, [_star(5, w / 2, h / 2, r, 0.5, turn)], red, lineType=cv2.LINE_AA)
    cv2.circle(out, (w // 2, h // 2), int(r * 0.32), gold, max(2, int(r * 0.07)), cv2.LINE_AA)
    k = max(0.0, (a - 0.15) / 0.85)                           # the crest fades as it shrinks to nothing
    out = out * k + (f * hole + _sky(h, w) * (1 - hole)) * (1 - k) if a < 0.15 else out
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _backdrop(frame):
    """A dim, soft copy of the frame for what shows behind a turned or broken picture."""
    import numpy as np
    h, w = frame.shape[:2]
    small = mosaic(frame, max(8, w // 24))[::max(8, w // 24), ::max(8, w // 24)].astype(np.float32)
    ys = np.linspace(0, small.shape[0] - 1, h)          # stretched back up smoothly (bilinear), no blocks
    xs = np.linspace(0, small.shape[1] - 1, w)
    y0, x0 = ys.astype(int), xs.astype(int)
    y1, x1 = np.minimum(y0 + 1, small.shape[0] - 1), np.minimum(x0 + 1, small.shape[1] - 1)
    fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    top = small[y0][:, x0] * (1 - fx) + small[y0][:, x1] * fx
    bot = small[y1][:, x0] * (1 - fx) + small[y1][:, x1] * fx
    return ((top * (1 - fy) + bot * fy) * 0.3).astype(np.uint8)


def _in_out(frame, amount: float, kind: str, direction: int, outgoing: bool):
    import numpy as np
    h, w = frame.shape[:2]
    if kind == "flip":
        th = (1 if outgoing else -1) * direction * amount * np.radians(84)
        d = 1.6 * w                                     # camera distance: a phone-held perspective
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        xs -= w / 2
        ys -= h / 2
        den = d * np.cos(th) - xs * np.sin(th)
        u = np.where(den > 1, xs * d / np.maximum(den, 1), 1e9)
        v = ys * (d + u * np.sin(th)) / d
        ok = (np.abs(u) < w / 2) & (np.abs(v) < h / 2)
        out = _backdrop(frame)
        xi = np.clip((u + w / 2).astype(np.int32), 0, w - 1)
        yi = np.clip((v + h / 2).astype(np.int32), 0, h - 1)
        shade = (1 - 0.35 * amount)                      # the turned face catches less light
        out[ok] = (frame[yi[ok], xi[ok]].astype(np.float32) * shade).astype(np.uint8)
        return out
    rng = np.random.default_rng(int(amount * 1000) + (0 if outgoing else 7))
    if kind == "glitch":
        out = frame.copy()
        shift = int(round(amount * w * 0.03)) * direction
        out[..., 0] = np.roll(frame[..., 0], shift, axis=1)
        out[..., 2] = np.roll(frame[..., 2], -shift, axis=1)
        for _ in range(int(3 + amount * 9)):          # slices that jump sideways
            y0 = int(rng.integers(0, h - 2))
            y1 = min(h, y0 + int(rng.integers(max(2, h // 120), max(3, h // 18))))
            out[y0:y1] = np.roll(out[y0:y1], int(rng.normal(0, amount * w * 0.08)), axis=1)
        if amount > 0.6:                              # a hard flicker frame near the cut
            out = np.clip(out.astype(np.int16) + int(60 * (amount - 0.6)), 0, 255).astype(np.uint8)
        return out
    if kind == "displace":
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        k = 2 * np.pi / (min(w, h) * 0.22)
        dx = amount * w * 0.045 * np.sin(ys * k + amount * 9) * direction
        dy = amount * h * 0.02 * np.sin(xs * k * 1.3 + amount * 7)
        xi = np.clip((xs + dx).astype(np.int32), 0, w - 1)
        yi = np.clip((ys + dy).astype(np.int32), 0, h - 1)
        return frame[yi, xi]
    # particles: squares drift outward and fade, the ones furthest out going first
    cell = max(8, w // 36)
    out = _backdrop(frame)
    rows, cols = -(-h // cell), -(-w // cell)
    rr = np.random.default_rng(11)                    # the same squares every frame, so they travel
    thr = rr.random((rows, cols)) * 0.8
    ang = rr.random((rows, cols)) * 2 * np.pi
    for r in range(rows):
        for c in range(cols):
            y0, x0 = r * cell, c * cell
            tile = frame[y0:y0 + cell, x0:x0 + cell]
            go = max(0.0, amount - thr[r, c]) / 0.2
            if go >= 1:
                continue
            off = go * cell * 6
            ny = int(y0 + np.sin(ang[r, c]) * off - go * cell * 3)
            nx = int(x0 + np.cos(ang[r, c]) * off)
            if ny < 0 or nx < 0 or ny + tile.shape[0] > h or nx + tile.shape[1] > w:
                continue
            a = 1 - go
            dst = out[ny:ny + tile.shape[0], nx:nx + tile.shape[1]]
            dst[:] = (tile * a + dst * (1 - a)).astype(np.uint8)
    return out


def slice_offsets(n: int, seed: int = 7) -> list[float]:
    """How far each of n bands slides, -1 to 1: neighbours go opposite ways, by uneven amounts,
    so it reads as a glitch and not as a wave. Fixed by the seed, so a re-bake matches."""
    import random
    rnd = random.Random(seed)
    return [(1 if i % 2 == 0 else -1) * (0.35 + 0.65 * rnd.random()) for i in range(n)]


def slice_frame(frame, amount: float, direction: int = 1, bands: int = SLICE_BANDS):
    """The band slice on one frame: horizontal bands slid sideways by up to a fifth of the width.
    The bands wrap round (what leaves one side comes in the other), so no black edge shows."""
    import numpy as np
    if amount <= 0:
        return frame
    h, w = frame.shape[:2]
    out = frame.copy()
    edges = np.linspace(0, h, bands + 1).astype(int)
    for (a, b), off in zip(zip(edges, edges[1:]), slice_offsets(bands)):
        dx = int(round(direction * off * amount * w / 5))
        out[a:b] = np.roll(frame[a:b], dx, axis=1)
    return out


def dark_runs(levels: list[float], fps: float, threshold: float = 0.08, min_frames: int = 2) -> list[tuple[float, float]]:
    """Where the picture goes nearly black for a moment (a hand over the lens, a body passing the
    camera): (start, end) seconds of each run of at least `min_frames` frames whose mean level
    (0 to 1) is under `threshold`. A blackout cut goes in the middle of one of these."""
    runs, start = [], None
    for i, v in enumerate(list(levels) + [1.0]):
        if v < threshold and start is None:
            start = i
        elif v >= threshold and start is not None:
            if i - start >= min_frames:
                runs.append((start / fps, i / fps))
            start = None
    return runs


def cover_points(src: str, fps: float = 24.0, threshold: float = 0.08) -> list[tuple[float, float]]:
    """The blackout moments in a clip (see dark_runs), read from a small grey copy of every frame."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps={fps:g},scale=32:18", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (32 * 18)
    if n == 0:
        raise EditError(f"could not read frames from {Path(src).name}")
    levels = np.frombuffer(raw[:n * 32 * 18], np.uint8).reshape(n, -1).mean(axis=1) / 255
    return dark_runs(levels.tolist(), fps, threshold)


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
         direction: int = 1, max_width: int = 1920, whip: dict | None = None) -> Path:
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
    mattes = [None] * len(pics)
    if kind == "maskflash":
        try:
            from .people import person_matte_image
            mattes = [person_matte_image(p) for p in pics]
        except Exception:      # no MediaPipe or no person: a plain white flash
            mattes = [None] * len(pics)
    body = b"".join(blur_frame(p, a, kind, direction, outgoing=outgoing, matte=m, **(whip or {})).tobytes()
                    for p, a, m in zip(pics, amt, mattes))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", f"{fps:g}", "-i", "-", *_VIDEO_OUT, str(out)], input=body, capture_output=True, check=True)
    return out


def apply(edit: EditList, at: int, kind: str, folder: str | Path, frames: int = 6, direction: int = 1,
          baker=bake, whip: dict | None = None) -> tuple[EditList, list[str]]:
    """Put a `kind` blur transition on the cut at timeline frame `at` (or the nearest cut within half a second).

    `frames` is how many frames on each side are blurred. `whip` holds a whip's axis, distance and smear
    (see blur_frame). Returns the new edit and lines to report.
    """
    whip = {k: v for k, v in (whip or {}).items() if v is not None}
    if whip and kind != "whip":
        raise EditError("axis, distance and smear are settings of the whip only")
    if whip.get("axis", "x") not in ("x", "y") or not 0 <= whip.get("distance", 1) <= 3 \
            or not 0.2 <= whip.get("smear", 1) <= 3:
        raise EditError("whip axis is x or y, distance 0 to 3 and smear 0.2 to 3")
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
        key = hashlib.sha1(f"{Path(seg.source).resolve()}|{seg.src_in}|{seg.duration}|{kind}|{side}|{direction}|{fps}|{sorted(whip.items())}"
                           .encode()).hexdigest()[:12]
        path = Path(folder) / f"{Path(seg.source).stem}-{kind}-{side}-{key}.mp4"
        if not path.exists():
            if whip:
                baker(seg.source, a, seg.duration, path, fps, kind, side == "out", direction, whip=whip)
            else:
                baker(seg.source, a, seg.duration, path, fps, kind, side == "out", direction)
        note = f"{kind} transition ({side}) from {Path(seg.source).name} {a:.2f}s"
        new_segs.append(replace(seg, source=str(path), src_in=0, src_out=seg.duration, note=note))
    lines.append(f"  {kind} {'band slice' if kind == 'slice' else 'dissolve' if kind in ('pixel', 'particles') else 'turn' if kind == 'flip' else 'film burn' if kind == 'burn' else 'inverted glitch' if kind == 'invertglitch' else 'blast-off' if kind == 'blastoff' else 'blur'} over {n} frames each side of the cut at frame {cut}")
    return replace(split, segments=_join(new_segs)), lines

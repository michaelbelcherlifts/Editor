"""Compositing and VFX (Michael's checklist, 7 Dec 2026): green screen keying, lightning and energy arcs, sparks,
chalk bursts, drifting smoke, embers, a muscle pump glow and muscle definition, all made locally on each frame
(numpy and OpenCV; his person mask from MediaPipe where an effect sits on him).

`stylebrain vfx CLIP --effect NAME --out OUT [--at T] [--dur S] [--set key=value]`, and
`stylebrain key CLIP --bg BACKGROUND --out OUT` for green screen. Every effect is seeded, so the same command
always gives the same picture. No effect raises saturation; light is added, never colour boosted.

`RESOLVE` says how to make the same thing in DaVinci Resolve Studio for each.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from .edl import EditError

RESOLVE = {
    "outline": "Fusion: Magic Mask him on the Colour page (or Delta Keyer), then in Fusion an ErodeDilate (Amount +) minus "
               "the matte for the ring, Background coloured through it, SoftGlow, Merge Screen; key the ring's Polygon "
               "or a Wipe for the draw-on. Freeze first with a Freeze Frame (Retime).",
    "depthflash": "Colour page: ResolveFX Depth Map (Studio) on a node, Output Depth Map, then a Colorize or a 2-point "
                  "gradient map (Curves) to sepia, pink or orange; turn the node on for 3-4 frames on each beat (keyframe "
                  "its Key Output Gain 0/1).",
    "key": "Colour page: a 3D Keyer node (pick the screen, Despill on, Clean Black/White to taste) with an alpha output; "
           "or Fusion: Delta Keyer > Merge over the background.",
    "lightning": "Fusion: a Lightning-style macro (Paint strokes or the free Reactor 'Lightning' fuse) over a SoftGlow, "
                 "Merge in Screen mode; key Glow Gain for the flicker.",
    "sparks": "Fusion: pEmitter (Velocity 0.3, Angle spread 120, Gravity) > pRender, SoftGlow, Merge Add.",
    "chalk": "Fusion: pEmitter (white, soft blob, low velocity, wind) > pRender > Blur; or a stock chalk-burst overlay in Screen.",
    "smoke": "Fusion: FastNoise (Detail 6, Seethe Rate 0.1, Center keyed upward) as the alpha of a grey Background, Merge Screen.",
    "embers": "Fusion: pEmitter orange points rising with turbulence > pRender > Glow, Merge Add.",
    "pump": "Colour page: Magic Mask him, then on that node a little warm Gain and ResolveFX Glow (Shine threshold high), "
            "key the Gain on each flex.",
    "definition": "Colour page: Magic Mask him, Midtone Detail +40 to +60, Contrast up a touch and a Custom curve that "
                  "deepens the shadows only inside the mask.",
}


def _hex(c: str):
    c = c.lstrip("#")
    return [int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)]


def _glow(img, radius: float):
    import cv2
    r = max(1.0, radius)
    return cv2.GaussianBlur(img, (0, 0), sigmaX=r, sigmaY=r)


# Green screen ----------------------------------------------------------------------------------------------

def key_matte(rgb, colour: str = "green", tolerance: float = 0.35, soft: float = 0.12):
    """How solid each pixel is (1 = keep, 0 = screen), from how much the screen colour beats the other two."""
    import numpy as np
    f = rgb.astype(np.float32) / 255
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    if colour == "green":
        excess = g - np.maximum(r, b)
    elif colour == "blue":
        excess = b - np.maximum(r, g)
    else:
        raise EditError("the screen colour is green or blue")
    lo = tolerance * 0.35
    return np.clip(1 - (excess - lo) / max(1e-4, soft), 0, 1).astype(np.float32)


def despill(rgb, colour: str = "green"):
    """Take the screen's colour cast off the edges and the skin (the screen colour limited to the others' mean)."""
    import numpy as np
    f = rgb.astype(np.float32)
    if colour == "green":
        f[..., 1] = np.minimum(f[..., 1], (f[..., 0] + f[..., 2]) / 2 + 6)
    else:
        f[..., 2] = np.minimum(f[..., 2], (f[..., 0] + f[..., 1]) / 2 + 6)
    return f.astype(np.uint8)


def key_frame(fg, bg, colour: str = "green", tolerance: float = 0.35, soft: float = 0.12, shrink: int = 1):
    import cv2
    import numpy as np
    a = key_matte(fg, colour, tolerance, soft)
    if shrink > 0:
        a = cv2.erode(a, np.ones((2 * shrink + 1, 2 * shrink + 1), np.uint8))
    a = cv2.GaussianBlur(a, (0, 0), 0.8)[..., None]
    out = despill(fg, colour).astype(np.float32) * a + bg.astype(np.float32) * (1 - a)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def key(src: str, bg: str, out: str, colour: str = "green", tolerance: float = 0.35, soft: float = 0.12,
        shrink: int = 1, max_width: int = 1080) -> str:
    """The clip keyed over a background (a picture or a clip, cover-cropped and looped). Sound kept."""
    from .media import info
    i = info(src)
    w, h = _size(i, max_width)
    fps = i.fps or 30
    still = Path(bg).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
    bgcmd = ["ffmpeg", "-v", "error"] + ([] if still else ["-stream_loop", "-1"]) + ["-i", bg, "-vf",
             f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps:g}" + ("" if not still else ",loop=-1:1"),
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    if still:
        bgcmd = ["ffmpeg", "-v", "error", "-i", bg, "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
                 "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    import numpy as np
    pic = None
    bgp = None
    if still:
        raw = subprocess.run(bgcmd, capture_output=True, check=True).stdout
        pic = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
    else:
        bgp = subprocess.Popen(bgcmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def frame_fn(f, n):
        b = pic if pic is not None else np.frombuffer(bgp.stdout.read(w * h * 3), np.uint8).reshape(h, w, 3)
        return key_frame(f, b, colour, tolerance, soft, shrink)
    try:
        _stream(src, out, w, h, fps, frame_fn)
    finally:
        if bgp is not None:
            bgp.kill()
            bgp.wait()
    return out


# Light and particles -----------------------------------------------------------------------------------------

def bolt(p0, p1, rng, depth: int = 6, jag: float = 0.22) -> list:
    """A jagged lightning path from p0 to p1 (midpoint displacement), as a list of points, with forks."""
    pts = [p0, p1]
    off = jag * math.dist(p0, p1)
    for _ in range(depth):
        nxt = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy) or 1
            k = rng.uniform(-off, off)
            nxt += [(mx - dy / ln * k, my + dx / ln * k), b]
        pts = nxt
        off *= 0.55
    return pts


def lightning(f, n, fps, ctx, colour="#9fd8ff", strikes=3, rate=12, width=0.004, glow=0.035, source="him", seed=4):
    """Electric arcs crackling round him (from his outline out into the room; or from the top with
    source="sky"), re-drawn `rate` times a second so they flicker."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    rng = np.random.default_rng(seed + int(n / max(1, fps / rate)) * 7919)
    layer = np.zeros((h, w), np.float32)
    edge = None
    if source == "him":
        m = ctx.matte(f)
        if m is not None and m.mean() > 0.01:
            e = cv2.Canny((m > 0.5).astype(np.uint8) * 255, 50, 150)
            ys, xs = np.nonzero(e)
            if len(xs):
                edge = (xs, ys)
    for _ in range(int(strikes)):
        if edge is not None:
            k = rng.integers(len(edge[0]))
            x0, y0 = float(edge[0][k]), float(edge[1][k])
            ang = rng.uniform(0, 2 * math.pi)
            reach = rng.uniform(0.12, 0.3) * max(w, h)
            p1 = (x0 + math.cos(ang) * reach, y0 + math.sin(ang) * reach)
            p0 = (x0, y0)
        else:
            p0 = (rng.uniform(0.2, 0.8) * w, -0.02 * h)
            p1 = (rng.uniform(0.2, 0.8) * w, rng.uniform(0.45, 0.95) * h)
        pts = bolt(p0, p1, rng)
        thick = max(1, int(width * w))
        cv2.polylines(layer, [np.int32(pts)], False, 1.0, thick, cv2.LINE_AA)
        if rng.random() < 0.7:                                    # a fork off the middle
            a = pts[len(pts) // 3]
            b = (a[0] + rng.uniform(-0.15, 0.15) * w, a[1] + rng.uniform(0.02, 0.15) * h)
            cv2.polylines(layer, [np.int32(bolt(a, b, rng, 5))], False, 0.8, max(1, thick // 2), cv2.LINE_AA)
    tint = np.array(_hex(colour), np.float32)
    light = layer[..., None] * 1.0 + (_glow(layer, glow * w) * 2.2 + _glow(layer, glow * 3 * w) * 1.2)[..., None] * tint
    flash = 0.06 * float(layer.mean() > 0) * rng.uniform(0.5, 1.0)             # the room catches the flash
    return 1 - (1 - f) * (1 - np.clip(light, 0, 1)) + flash * tint


class _Particles:
    """A burst of particles from a point: each with a speed, a direction, a life and a size; gravity and drag."""

    def __init__(self, count, x, y, speed, spread, up, gravity, drag, life, size, seed, wind=0.0, vmin=0.35):
        import numpy as np
        rng = np.random.default_rng(seed)
        ang = up + rng.uniform(-spread / 2, spread / 2, count)
        v = speed * rng.uniform(vmin, 1.0, count) ** (1.0 if vmin >= 0.3 else 2.0)
        self.vx, self.vy = np.cos(ang) * v, np.sin(ang) * v
        self.x0, self.y0, self.g, self.drag, self.wind = x, y, gravity, drag, wind
        self.life = life * rng.uniform(0.5, 1.0, count)
        self.size = size * rng.uniform(0.5, 1.4, count)

    def at(self, t):
        import numpy as np
        k = (1 - np.exp(-self.drag * t)) / self.drag if self.drag > 0 else t
        x = self.x0 + self.vx * k + self.wind * t * t / 2
        y = self.y0 + self.vy * k + self.g * t * t / 2
        alive = np.clip(1 - t / self.life, 0, 1)
        return x, y, alive


def _burst(f, n, fps, ctx, x, y, at, kind, seed, colour, count, size):
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    t = n / fps - at
    if t < 0:
        return f
    if ctx.burst is None:
        if kind == "sparks":
            ctx.burst = _Particles(count, x * w, y * h, 1.3 * h, math.radians(150), -math.pi / 2, 1.3 * h, 1.0, 1.3,
                                   size * w, seed)
        else:   # chalk: a soft puff that billows out, drifts up and fades
            ctx.burst = _Particles(count, x * w, y * h, 0.55 * h, math.radians(360), -math.pi / 2, -0.08 * h, 3.2, 2.2,
                                   size * w, seed, wind=0.05 * w, vmin=0.02)
    px, py, alive = ctx.burst.at(t)
    if not alive.any():
        return f
    layer = np.zeros((h, w), np.float32)
    if kind == "sparks":
        tx, ty, _ = ctx.burst.at(max(0.0, t - 0.035))                      # a short streak behind each spark
        for k in np.nonzero(alive > 0)[0]:
            cv2.line(layer, (int(tx[k]), int(ty[k])), (int(px[k]), int(py[k])), float(alive[k]),
                     max(1, int(ctx.burst.size[k])), cv2.LINE_AA)
        tint = np.array(_hex(colour), np.float32)
        light = layer[..., None] + (_glow(layer, 0.012 * w) * 1.8)[..., None] * tint
        return 1 - (1 - f) * (1 - np.clip(light, 0, 1))
    for k in np.nonzero(alive > 0)[0]:
        grow = 1 + 5 * min(1.0, t / ctx.burst.life[k])
        cv2.circle(layer, (int(px[k]), int(py[k])), max(1, int(ctx.burst.size[k] * grow)), float(alive[k]) * 0.8, -1,
                   cv2.LINE_AA)
    puff = np.clip(_glow(layer, 0.014 * w) * 2.4, 0, 0.92)[..., None]
    white = np.array(_hex(colour), np.float32)
    return f * (1 - puff) + white * puff


def sparks(f, n, fps, ctx, x=0.5, y=0.6, at=0.0, colour="#ffb347", count=90, size=0.003, seed=2):
    """A shower of sparks from a point (a bar hitting the pins, a plate slam), with streaks and glow."""
    return _burst(f, n, fps, ctx, x, y, at, "sparks", seed, colour, int(count), size)


def chalk(f, n, fps, ctx, x=0.5, y=0.45, at=0.0, colour="#f4f2ee", count=120, size=0.008, seed=3):
    """A chalk clap: a soft white puff that billows out from his hands, drifts and thins away."""
    return _burst(f, n, fps, ctx, x, y, at, "chalk", seed, colour, int(count), size)


def _noise_field(h, w, t, scale, seed, octaves=4):
    """Smooth value noise (several octaves) drifting upward with time, 0..1."""
    import cv2
    import numpy as np
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = max(2, int(scale * (2 ** o)))
        rng = np.random.default_rng(seed + o * 131)
        grid = rng.random((cells * 3 + 3, cells + 3)).astype(np.float32)
        rows = grid.shape[0]
        shift = (t * (0.12 + 0.05 * o) * cells) % (rows - cells - 2)
        i0 = int(shift)
        frac = shift - i0
        a = grid[i0:i0 + cells + 2]
        b = grid[i0 + 1:i0 + cells + 3]
        g = a * (1 - frac) + b * frac
        g = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        out += amp * g
        total += amp
        amp *= 0.5
    return np.clip(out / total, 0, 1)


def smoke(f, n, fps, ctx, density=0.75, colour="#d9dde2", scale=3.0, low=0.35, seed=5):
    """Drifting smoke or haze rising through the frame, thicker low down (screen-blended, so light stays light)."""
    import numpy as np
    h, w = f.shape[:2]
    sh, sw = max(16, h // 4), max(9, w // 4)
    field = _noise_field(sh, sw, n / fps, scale, seed)
    import cv2
    field = cv2.resize(field, (w, h), interpolation=cv2.INTER_LINEAR)
    ramp = np.linspace(0, 1, h, dtype=np.float32)[:, None] ** 1.2
    amount = np.clip((field - 0.46) * 4.0, 0, 1) ** 1.5 * density * (low + (1 - low) * ramp)
    c = np.array(_hex(colour), np.float32)
    return 1 - (1 - f) * (1 - amount[..., None] * c)


def embers(f, n, fps, ctx, count=80, colour="#ff7a2a", speed=0.18, size=0.006, seed=6):
    """Glowing embers rising and swaying through the frame (a fire's sparks without the fire)."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    rng = np.random.default_rng(seed)
    x0 = rng.random(int(count))
    phase = rng.random(int(count))
    sp = speed * rng.uniform(0.5, 1.5, int(count))
    life = rng.uniform(0.4, 1.0, int(count))
    t = n / fps
    y = 1.05 - ((phase + t * sp) % 1.1)
    x = x0 + 0.03 * np.sin(t * 2.3 + phase * 9) + 0.02 * np.sin(t * 5.1 + x0 * 7)
    flick = 0.6 + 0.4 * np.sin(t * 13 + phase * 20)
    layer = np.zeros((h, w), np.float32)
    for k in range(int(count)):
        fade = np.clip((y[k] + 0.05) * 1.4, 0, 1) * life[k] * flick[k]
        cv2.circle(layer, (int(x[k] * w), int(y[k] * h)), max(1, int(size * w * rng.uniform(0.7, 1.3))), float(fade), -1,
                   cv2.LINE_AA)
    tint = np.array(_hex(colour), np.float32)
    light = layer[..., None] * (0.55 + 0.45 * tint) + (_glow(layer, 0.01 * w) * 3.0)[..., None] * tint
    return 1 - (1 - f) * (1 - np.clip(light, 0, 1))


def pump(f, n, fps, ctx, strength=0.5, colour="#ffd2a1", pulse=0.0, rim=0.6):
    """A muscle pump glow: a warm sheen on his highlights and a soft rim of light round his outline, only on him.
    `pulse` > 0 breathes it that many times a second (time it to the flexes)."""
    import cv2
    import numpy as np
    m = ctx.matte(f)
    if m is None or m.mean() < 0.005:
        return f
    h, w = f.shape[:2]
    s = strength * (1 if pulse <= 0 else 0.55 + 0.45 * math.sin(2 * math.pi * pulse * n / fps))
    lum = f[..., 0] * 0.2126 + f[..., 1] * 0.7152 + f[..., 2] * 0.0722
    sheen = np.clip((lum - 0.45) / 0.4, 0, 1) * m
    tint = np.array(_hex(colour), np.float32)
    out = f + (_glow(sheen, 0.006 * w) * 0.35 * s)[..., None] * tint
    edge = np.clip(m - cv2.erode(m, np.ones((9, 9), np.uint8)), 0, 1)
    out = 1 - (1 - out) * (1 - np.clip(_glow(edge, 0.008 * w) * rim * s * 1.5, 0, 1)[..., None] * tint)
    return out


def definition(f, n, fps, ctx, amount=0.6, shadows=0.25, radius=0.012):
    """Muscle definition: local contrast (clarity) and deeper shadows on him only, so cuts and striations read;
    the room is left as it is and no colour is added."""
    import numpy as np
    m = ctx.matte(f)
    if m is None or m.mean() < 0.005:
        return f
    h, w = f.shape[:2]
    lum = f[..., 0] * 0.2126 + f[..., 1] * 0.7152 + f[..., 2] * 0.0722
    base = _glow(lum, radius * w)
    detail = lum - base
    deeper = np.where(lum < 0.45, (0.45 - lum) / 0.45, 0) * shadows
    gain = 1 + (detail * 2.2 * amount - deeper * 0.5) / np.maximum(lum, 0.04)
    gain = 1 + (np.clip(gain, 0.5, 1.6) - 1) * m
    return f * gain[..., None]


def depth(f, ctx):
    """A rough depth map (1 near, 0 far) without a depth model: him (the person mask) nearest, then the floor and
    lower frame nearer than the top, with the picture's own shading for texture."""
    import numpy as np
    h, w = f.shape[:2]
    ramp = np.linspace(0.15, 0.75, h, dtype=np.float32)[:, None].repeat(w, 1)
    lum = f[..., 0] * 0.2126 + f[..., 1] * 0.7152 + f[..., 2] * 0.0722
    d = ramp * 0.8 + _glow(lum, 0.004 * w) * 0.2
    m = ctx.matte(f)
    if m is not None and m.mean() > 0.005:
        d = d * (1 - m) + (0.85 + 0.15 * lum) * m
    return np.clip(d, 0, 1)


def depthflash(f, n, fps, ctx, beats=None, every=0.5, hold=0.12, tint="#ffb36b", far="#120a06"):
    """The shot flips into its own tinted depth map (near bright, far dark) for `hold` seconds on each beat
    (_logans_lens): sepia by default, tint="#ff7ac8" pink or "#ff8a2a" orange. Beats are times from the effect's
    start; without them it flips every `every` seconds."""
    import numpy as np
    t = n / fps
    hits = beats if beats else [k * every for k in range(int(t / max(every, 1e-3)) + 2)]
    if not any(b <= t < b + hold for b in hits):
        return f
    d = depth(f, ctx)[..., None]
    near, back = np.array(_hex(tint), np.float32), np.array(_hex(far), np.float32)
    return back + (near - back) * d ** 1.2


def outline(f, n, fps, ctx, colour="#7fd3ff", width=0.006, glow=0.9, dim=0.35, draw=0.25):
    """A glowing outline traced round him (the freeze-frame player intro): a bright stroke on his edge with a
    glow, the room dimmed by `dim`. The stroke draws on round him over the first `draw` seconds (0 = at once).
    Put it after `keyframe --preset freeze-hold` for the freeze with outline glow."""
    import cv2
    import numpy as np
    m = ctx.matte(f)
    if m is None or m.mean() < 0.005:
        return f
    h, w = f.shape[:2]
    hard = (m > 0.5).astype(np.uint8)
    px = max(2, int(width * w))
    ring = cv2.dilate(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * px + 1, 2 * px + 1))) - hard
    ring = ring.astype(np.float32)
    if draw > 0:
        t = (n - ctx.start_n) / fps if getattr(ctx, "start_n", None) is not None else n / fps
        v = min(1.0, max(0.0, t / draw))
        if v < 1:                                            # sweeps round him clockwise from the top
            ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
            cy, cx = (ys * m).sum() / m.sum(), (xs * m).sum() / m.sum()
            ang = (np.arctan2(xs - cx, -(ys - cy)) / (2 * np.pi)) % 1.0
            ring = ring * (ang <= v)
    tint = np.array(_hex(colour), np.float32)
    out = f * (1 - dim * (1 - m))[..., None]
    halo = np.clip(_glow(ring, 0.012 * w) * glow * 2.2, 0, 1)
    out = 1 - (1 - out) * (1 - halo[..., None] * tint)
    out = out + (tint * 0.6 + 0.4 - out) * ring[..., None] * 0.95
    return out


EFFECTS = {"outline": outline, "depthflash": depthflash, "lightning": lightning, "sparks": sparks, "chalk": chalk, "smoke": smoke, "embers": embers, "pump": pump,
           "definition": definition}


class Context:
    """What the effects share across frames: his mask (worked out once a frame, only if asked) and a burst."""

    def __init__(self, fps: float):
        self.fps, self.burst, self._tracker, self._n, self._m = fps, None, None, -1, None
        self.n = 0

    def matte(self, f):
        import numpy as np
        if self._n == self.n:
            return self._m
        if self._tracker is None:
            from .moves import Tracker
            self._tracker = Tracker(smooth=0.0)
        self._tracker((np.clip(f, 0, 1) * 255).astype(np.uint8), self.fps)
        self._n, self._m = self.n, self._tracker.matte
        return self._m

    def close(self):
        if self._tracker is not None:
            self._tracker.close()


def _size(i, max_width):
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    return w - w % 2, h - h % 2


def _stream(src: str, out: str, w: int, h: int, fps: float, frame_fn) -> None:
    from .bake import _VIDEO_OUT
    from .media import has_audio
    import numpy as np
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt",
                            "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}", "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(np.ascontiguousarray(frame_fn(frame, n)).tobytes())
            n += 1
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0 or n == 0:
        raise EditError("could not write the clip")


def bake(src: str, out: str, effect: str, at: float = 0.0, dur: float | None = None, fade: float = 0.15,
         settings: dict | None = None, max_width: int = 1080) -> str:
    """The clip with one effect from `at` for `dur` seconds (to the end without), eased in and out over `fade`."""
    import numpy as np

    from .media import info
    if effect not in EFFECTS:
        raise EditError(f"effect is one of {', '.join(EFFECTS)}")
    i = info(src)
    w, h = _size(i, max_width)
    fps = i.fps or 30
    stop = at + dur if dur else i.duration
    fn = EFFECTS[effect]
    settings = dict(settings or {})
    if effect in ("sparks", "chalk"):
        settings.setdefault("at", 0.0)
    ctx = Context(fps)

    def frame_fn(frame, n):
        t = n / fps
        if not at - 1e-6 <= t <= stop:
            return frame
        ctx.n = n
        mix = 1.0 if fade <= 0 or effect in ("sparks", "chalk") else min(1.0, (t - at) / fade, (stop - t) / fade)
        f = frame.astype(np.float32) / 255
        try:
            g = fn(f, n - int(round(at * fps)), fps, ctx, **settings)
        except TypeError as e:
            raise EditError(f"{effect}: {e}") from None
        g = f + (g - f) * max(0.0, mix)
        return (np.clip(g, 0, 1) * 255 + 0.5).astype(np.uint8)
    try:
        _stream(src, out, w, h, fps, frame_fn)
    finally:
        ctx.close()
    return out

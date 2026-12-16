"""Light, lens and film effects (Michael, 7 Dec 2026: "halation, masking ... a professional editing suite"):
halation, bloom, diffusion (mist filter), light leaks, film grain, gate weave, flicker, vignette, chromatic
aberration, lens distortion and dust, each a small function on one frame, run by one streaming bake
(`stylebrain fx`). Presets are named settings, and a preset can stack several effects in order (a Super 8
look is grain, weave, flicker, vignette, a leak and dust).

Light is added the way the grading research says (docs/grading-pipeline.md): halation and bloom come only from
the brightest sources and are added in linear light, then the picture goes back to display. No effect here
raises saturation.

Each preset also says how to make the same thing by hand in DaVinci Resolve Studio (`resolve`: the built-in
ResolveFX and its settings), so the baked version and a Resolve version match.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from .edl import EditError

DATA = Path(__file__).parent / "data" / "lightfx.json"


def _blur(img, radius: float):
    """A gaussian blur; wide ones are done at a quarter size and scaled back (the same look, far faster)."""
    import cv2
    k = max(1.0, float(radius))
    if k < 12:
        return cv2.GaussianBlur(img, (0, 0), sigmaX=k, sigmaY=k)
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigmaX=k / 4, sigmaY=k / 4)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def _lin(x):
    return x ** 2.2


def _disp(x):
    import numpy as np
    return np.clip(x, 0, 1) ** (1 / 2.2)


def _luma(x):
    return x[..., 0] * 0.2126 + x[..., 1] * 0.7152 + x[..., 2] * 0.0722


def _hex(c: str):
    c = c.lstrip("#")
    if len(c) != 6:
        raise EditError("colours are #rrggbb")
    return [int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)]


# Every effect takes a float frame (H x W x 3, display values 0 to 1), the frame number, the fps and its
# settings, and returns a float frame.

def halation(f, n, fps, threshold=0.75, radius=0.012, strength=0.35, colour="#ff5a1e"):
    """Red-orange glow bleeding round the brightest lights only (film's red layer catching the bounce)."""
    import numpy as np
    lin = _lin(f)
    lum = _luma(lin)
    t = threshold ** 2.2
    key = np.clip((lum - t) / max(1e-4, 1 - t), 0, 1)[..., None] * lin
    h, w = f.shape[:2]
    glow = _blur(key, radius * max(h, w)) + 0.5 * _blur(key, radius * 2.5 * max(h, w))
    tint = np.array(_hex(colour), np.float32)
    tint = tint / max(1e-4, (tint * [0.2126, 0.7152, 0.0722]).sum())
    return _disp(lin + strength * _luma(glow)[..., None] * tint * 0.6)


def bloom(f, n, fps, threshold=0.65, radius=0.03, strength=0.3):
    """Soft white glow round the highlights (a lens with a little haze), colour kept."""
    lin = _lin(f)
    lum = _luma(lin)
    import numpy as np
    t = threshold ** 2.2
    key = np.clip((lum - t) / max(1e-4, 1 - t), 0, 1)[..., None] * lin
    h, w = f.shape[:2]
    glow = _blur(key, radius * max(h, w))
    return _disp(lin + strength * glow)


def diffusion(f, n, fps, strength=0.25, radius=0.015, black=0.0):
    """A mist filter: highlights spread softly into their surroundings and contrast eases (Pro-Mist);
    `black` > 0 is a Black Pro-Mist, keeping the blacks down."""
    import numpy as np
    lin = _lin(f)
    h, w = f.shape[:2]
    soft = _blur(lin, radius * max(h, w))
    out = lin + strength * np.maximum(soft - lin, 0) + strength * 0.25 * soft
    if black > 0:
        out = out - black * 0.02 * (1 - _luma(lin))[..., None]
    return _disp(out)


LEAK_EDGES = ("left", "right", "top", "bottom", "corner")


def light_leak(f, n, fps, colour="#ff8a3d", edge="left", strength=0.55, speed=0.6, size=0.7, seed=3):
    """A warm light leak drifting in from an edge (film fogged by light at the camera door), screened on."""
    import numpy as np
    h, w = f.shape[:2]
    if edge not in LEAK_EDGES:
        raise EditError(f"edge is one of {', '.join(LEAK_EDGES)}")
    t = n / fps
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    xs /= w
    ys /= h
    rnd = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for k in range(3):
        ph = rnd.random() * 6.28
        drift = 0.18 * math.sin(t * speed + ph)
        if edge == "left":
            cx, cy = -0.1 + 0.15 * k + drift * 0.5, 0.2 + 0.3 * k + drift
        elif edge == "right":
            cx, cy = 1.1 - 0.15 * k - drift * 0.5, 0.2 + 0.3 * k + drift
        elif edge == "top":
            cx, cy = 0.2 + 0.3 * k + drift, -0.1 + 0.12 * k + drift * 0.4
        elif edge == "bottom":
            cx, cy = 0.2 + 0.3 * k + drift, 1.1 - 0.12 * k - drift * 0.4
        else:
            cx, cy = -0.05 + 0.12 * k + drift * 0.4, -0.05 + 0.1 * k + drift * 0.4
        r = size * (0.35 + 0.15 * k) * (1 + 0.1 * math.sin(t * speed * 1.7 + ph))
        out += np.exp(-(((xs - cx) * (w / max(h, w))) ** 2 + ((ys - cy) * (h / max(h, w))) ** 2) / (r * r * 0.12))
    a = np.clip(out, 0, 1)[..., None] * strength
    tint = np.array(_hex(colour), np.float32)
    return 1 - (1 - f) * (1 - a * tint)


GRAIN_SIZE = {"8mm": 2.2, "16mm": 1.5, "35mm": 1.0, "65mm": 0.6}


def grain(f, n, fps, stock="35mm", strength=0.06):
    """Film grain: luminance only (no colour noise), strongest in the mid-tones, new every frame."""
    import numpy as np
    if stock not in GRAIN_SIZE:
        raise EditError(f"stock is one of {', '.join(GRAIN_SIZE)}")
    h, w = f.shape[:2]
    rng = np.random.default_rng(1000 + n)
    s = GRAIN_SIZE[stock] * max(h, w) / 1920
    noise = rng.standard_normal((h, w)).astype(np.float32)
    if s > 1.05:
        noise = _blur(noise, s * 0.6)
        noise /= max(1e-4, noise.std())
    lum = _luma(f)
    mid = 4 * lum * (1 - lum)
    return np.clip(f + (0.4 * strength * mid * noise)[..., None], 0, 1)


def gate_weave(f, n, fps, amount=0.0015, rotate=0.08, seed=5):
    """The frame drifting a little in the projector gate: slow sub-pixel wander and a touch of rotation."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    rng = np.random.default_rng(seed)
    ph = rng.random(4) * 6.28
    t = n / fps
    dx = amount * w * (math.sin(t * 2.1 + ph[0]) + 0.5 * math.sin(t * 5.3 + ph[1]))
    dy = amount * h * 0.6 * (math.sin(t * 1.7 + ph[2]) + 0.5 * math.sin(t * 4.1 + ph[3]))
    ang = rotate * math.sin(t * 1.3 + ph[0])
    m = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.01)
    m[:, 2] += (dx, dy)
    return cv2.warpAffine(f, m, (w, h), borderMode=cv2.BORDER_REFLECT)


def flicker(f, n, fps, amount=0.04, seed=9):
    """Exposure flicker from frame to frame (an old projector or a cheap shutter), in linear light."""
    import numpy as np
    g = 1 + amount * float(np.random.default_rng(seed * 7919 + n).standard_normal())
    return _disp(_lin(f) * g)


def vignette(f, n, fps, strength=0.35, roundness=0.6, softness=0.6):
    """Edges darkened in linear light (a lens falling off), stop for stop, colour unchanged."""
    import numpy as np
    h, w = f.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    xs = (xs / w - 0.5) * 2
    ys = (ys / h - 0.5) * 2
    ar = w / h
    xs = xs * (roundness + (1 - roundness) * ar) / max(ar, 1)
    r = np.sqrt(xs ** 2 + ys ** 2) / math.sqrt(2)
    fall = np.clip((r - (1 - softness)) / max(1e-3, softness), 0, 1) ** 2
    return _disp(_lin(f) * (1 - strength * fall)[..., None] ** 2.2)


def aberration(f, n, fps, amount=0.004):
    """Chromatic aberration: red and blue spread apart towards the edges, as in a cheap or vintage lens."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    out = f.copy()
    for ch, s in ((0, 1 + amount), (2, 1 - amount)):
        m = cv2.getRotationMatrix2D((w / 2, h / 2), 0, s)
        out[..., ch] = cv2.warpAffine(np.ascontiguousarray(f[..., ch]), m, (w, h), borderMode=cv2.BORDER_REFLECT)
    return out


def lens_distort(f, n, fps, amount=0.08):
    """Barrel (amount > 0, a wide lens or fisheye feel) or pincushion (< 0) distortion, edges filled."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = (xs - w / 2) / (w / 2), (ys - h / 2) / (w / 2)
    r2 = nx * nx + ny * ny
    k = 1 + amount * r2
    z = 1 + max(0.0, amount) * (1 + (h / w) ** 2) * 0.5
    mx = (nx * k / z) * (w / 2) + w / 2
    my = (ny * k / z) * (w / 2) + h / 2
    return cv2.remap(f, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def dust(f, n, fps, amount=0.5, scratches=True, seed=13):
    """Specks of dust and the odd hair or scratch, different every frame, as on a worn print."""
    import cv2
    import numpy as np
    h, w = f.shape[:2]
    rng = np.random.default_rng(seed * 104729 + n)
    out = f.copy()
    for _ in range(int(rng.poisson(6 * amount))):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        r = max(1, int(rng.uniform(0.6, 2.5) * w / 1080))
        v = 0.05 if rng.random() < 0.7 else 0.95
        cv2.circle(out, (x, y), r, (v, v, v), -1, lineType=cv2.LINE_AA)
    if scratches and rng.random() < 0.25 * amount:
        x = int(rng.integers(0, w))
        cv2.line(out, (x, 0), (x + int(rng.integers(-8, 8)), h), (0.85, 0.85, 0.82), max(1, w // 900), cv2.LINE_AA)
    return out


def mono(f, n, fps, contrast=1.15, tone="#ffffff"):
    """Black and white (luma only), a touch more contrast, an optional faint paper tone."""
    import numpy as np
    lum = _luma(f)[..., None]
    lum = np.clip((lum - 0.5) * contrast + 0.5, 0, 1)
    return lum * np.array(_hex(tone), np.float32)


def soften(f, n, fps, radius=0.004, mix=0.5):
    """A light overall blur mixed in (a dreamy, out-of-focus finish)."""
    h, w = f.shape[:2]
    return f + (_blur(f, radius * max(h, w)) - f) * mix


_SEG: list = []


def _person(f):
    """The person matte of a float frame (0..1), or None without MediaPipe. One image segmenter, kept."""
    import cv2
    import numpy as np
    if not _SEG:
        try:
            from .people import _segmenter
            _SEG.append(_segmenter(False))
        except Exception:
            _SEG.append(None)
    if _SEG[0] is None:
        return None
    mp, seg = _SEG[0]
    h, w = f.shape[:2]
    small = cv2.resize((np.clip(f, 0, 1) * 255).astype(np.uint8), (256, max(2, int(256 * h / w))))
    r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(small)))
    m = 1 - np.squeeze(r.confidence_masks[0].numpy_view())
    m = np.clip((m.astype(np.float32) - 0.35) / 0.4, 0, 1)        # tight to his edge: no halo on the wall
    return cv2.resize(m, (w, h))


def skin_mask(f, person: bool = True):
    """0..1 where the picture is skin (YCrCb skin range, softened), for a secondary on skin only. With
    `person` it is skin on him only (a wall or floor in a skin colour is left out), when MediaPipe is there."""
    import cv2
    import numpy as np
    u8 = (np.clip(f, 0, 1) * 255).astype(np.uint8)
    ycc = cv2.cvtColor(u8, cv2.COLOR_RGB2YCrCb).astype(np.float32)
    cr, cb, y = ycc[..., 1], ycc[..., 2], ycc[..., 0]
    m = (np.clip((cr - 131) / 6, 0, 1) * np.clip((182 - cr) / 8, 0, 1) * np.clip((cb - 77) / 8, 0, 1)
         * np.clip((142 - cb) / 8, 0, 1) * np.clip((y - 40) / 20, 0, 1))
    if person:
        pm = _person(f)
        if pm is not None:
            m = m * pm
    h, w = m.shape
    return np.clip(_blur(m, 0.004 * max(h, w)), 0, 1)


def skin(f, n, fps, even=0.5, smooth=0.25, warmth=0.0, exposure=0.0, sat=1.0, bg_cool=0.0, bg_exposure=0.0,
         person=True, show=False):
    """A secondary on his skin only (the rest untouched): `even` pulls blotchy reds toward the face's own average
    tone, `smooth` softens texture a little, `warmth` -1..1 shifts it cooler or warmer, `exposure` in stops,
    `sat` at most 1 (it can calm skin, never boost it); `bg_cool` 0..1 and `bg_exposure` (stops) act on everything
    that is not skin, for separation. show=True paints the mask white to check it."""
    import numpy as np
    m = skin_mask(f, person)
    if show:
        return np.repeat(m[..., None], 3, axis=2)
    if m.mean() < 1e-4:
        return f
    k = m[..., None]
    g = f
    lum = _luma(g)[..., None]
    chroma = g - lum
    wsum = m.sum()
    mean_chroma = (chroma * k).reshape(-1, 3).sum(0) / wsum
    chroma = chroma + (mean_chroma - chroma) * even * 0.6           # blotches drift to the face's own tone
    chroma = chroma * min(1.0, max(0.0, sat))
    if warmth:
        chroma = chroma + np.array([0.025, 0.006, -0.03], np.float32) * warmth
    g = lum + chroma
    if smooth > 0:
        h, w = f.shape[:2]
        soft = _blur(g, 0.0025 * max(h, w))
        detail = g - soft
        g = soft + detail * (1 - 0.7 * smooth)
    if exposure:
        g = g * (2.0 ** exposure)
    out = f + (g - f) * k
    if bg_cool or bg_exposure:
        bg = f * (2.0 ** bg_exposure) + np.array([-0.03, 0.0, 0.035], np.float32) * bg_cool * _luma(f)[..., None] * 2
        out = out + (bg - out) * (1 - k)
    return out


EFFECTS = {"skin": skin, "mono": mono, "soften": soften, "halation": halation, "bloom": bloom, "diffusion": diffusion, "light_leak": light_leak, "grain": grain,
           "gate_weave": gate_weave, "flicker": flicker, "vignette": vignette, "aberration": aberration,
           "lens_distort": lens_distort, "dust": dust}


def presets() -> dict:
    """The named presets in src/stylebrain/data/lightfx.json: {name: {about, steps: [[effect, settings]], resolve}}."""
    return json.loads(DATA.read_text())


def steps_for(preset: str | None = None, effect: str | None = None, settings: dict | None = None) -> list:
    if preset:
        ps = presets()
        if preset not in ps:
            raise EditError(f"no fx preset {preset!r}; `stylebrain fx-list` lists them")
        steps = [[e, dict(s)] for e, s in ps[preset]["steps"]]
        if settings:
            steps[0][1].update(settings)
        return steps
    if effect not in EFFECTS:
        raise EditError(f"effect is one of {', '.join(EFFECTS)}")
    return [[effect, dict(settings or {})]]


def apply_frame(frame, steps: list, n: int = 0, fps: float = 30.0, mix: float = 1.0):
    """One uint8 frame through the steps, mixed with the original by `mix`."""
    import numpy as np
    f = frame.astype(np.float32) / 255
    out = f
    for name, s in steps:
        try:
            out = EFFECTS[name](out, n, fps, **s)
        except TypeError as e:
            raise EditError(f"{name}: {e}") from None
    if mix < 1:
        out = f + (out - f) * mix
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def bake_fx(src: str, out: str, steps: list, start: float = 0.0, end: float | None = None, fade: float = 0.0,
            max_width: int = 1080) -> str:
    """The clip with the steps applied from `start` to `end` (fading in and out over `fade` seconds), the rest
    and the sound untouched."""
    import subprocess

    import numpy as np

    from .bake import _VIDEO_OUT
    from .media import has_audio, info
    i = info(src)
    stop = end if end is not None else i.duration
    if stop <= start:
        raise EditError("fx needs end after start")
    for name, _ in steps:
        if name not in EFFECTS:
            raise EditError(f"effect is one of {', '.join(EFFECTS)}")
    w, h = i.width, i.height
    if w > max_width:
        h, w = int(round(h * max_width / w / 2) * 2), max_width
    w, h = w - w % 2, h - h % 2
    fps = i.fps or 30
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:g}",
           "-i", "-"]
    if has_audio(src):
        cmd += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "copy", "-shortest"]
    enc = subprocess.Popen(cmd + _VIDEO_OUT + [out], stdin=subprocess.PIPE)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / fps
            n += 1
            if not start <= t <= stop:
                enc.stdin.write(buf)
                continue
            mix = 1.0 if fade <= 0 else min(1.0, (t - start) / fade, (stop - t) / fade)
            f = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            enc.stdin.write(apply_frame(f, steps, n - 1, fps, max(0.0, mix)).tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        enc.wait()
    if enc.returncode != 0:
        raise EditError("could not write the fx clip")
    return out


def still_fx(src: str, out: str, steps: list) -> str:
    """A photo through the same steps (for photo posts and carousels)."""
    import cv2
    img = cv2.imread(src)
    if img is None:
        raise EditError(f"could not read the picture {src}")
    rgb = apply_frame(img[..., ::-1].copy(), steps)
    cv2.imwrite(out, rgb[..., ::-1])
    return out


def list_text() -> str:
    lines = []
    for name, p in presets().items():
        lines.append(f"{name:<26} {p['about']}")
    return "\n".join(lines)


def draw_previews(photo: str, folder: str | Path, width: int = 270, height: int = 480, only_missing: bool = True) -> int:
    """A picture of every light preset and colour grade in the arsenal, made from one of his stills, named by
    arsenal id (the dashboard's Effects page shows them)."""
    import cv2
    import numpy as np

    from . import arsenal, grades
    img = cv2.imread(photo)
    if img is None:
        raise EditError(f"could not read {photo}")
    h, w = img.shape[:2]                       # cover-crop to the preview's shape
    s = max(width / w, height / h)
    img = cv2.resize(img, (int(w * s + 0.5), int(h * s + 0.5)))
    y0, x0 = (img.shape[0] - height) // 2, (img.shape[1] - width) // 2
    rgb = np.ascontiguousarray(img[y0:y0 + height, x0:x0 + width, ::-1])
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    made = 0
    for e in arsenal.load():
        out = folder / f"{e['id']}.jpg"
        if only_missing and out.exists():
            continue
        if e["kind"] == "light" and e.get("preset"):
            pic = apply_frame(rgb, steps_for(e["preset"]), n=5)
        elif e["kind"] == "look" and e.get("grade"):
            pic = (np.clip(grades.apply(rgb.astype(np.float32) / 255, e["grade"]), 0, 1) * 255 + 0.5).astype(np.uint8)
        else:
            continue
        cv2.imwrite(str(out), np.ascontiguousarray(pic[..., ::-1]), [cv2.IMWRITE_JPEG_QUALITY, 80])
        made += 1
    return made

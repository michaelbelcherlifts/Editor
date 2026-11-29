"""Michael's signature look: one recognisable grade, made the same way on every clip.

A creator's look reads as theirs because it is the same on every video: the same
tone curve, the same skin, the same colour in the shadows and highlights, the same
grain. So a signature look here is a fixed recipe (a `Signature`), not a match to one
reference. Each recipe becomes a `.cube` LUT for Resolve and ffmpeg, and a "finish"
(grain and vignette) that a LUT cannot carry.

Lighting differs from gym to gym, so before the recipe each clip is measured
(`assess`): a mild colour cast or a dim clip is evened out first, and where the light
is hard to grade (strong coloured LEDs, blown windows, very dark rooms, HDR files
not yet converted) the look is softened and the reason given. Each clip then gets its
own LUT (evening-out plus the signature), saved next to the recipe's.

The three candidates were drawn from measuring Blaze Kennedy's and Dylan Turner's
reels (see `docs/signature-look.md`). All values are for Rec.709 footage as it is
normally seen (not log).
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .edl import EditError
from .media import info, read_frames, run

SIZE = 33
LUMA = (0.2126, 0.7152, 0.0722)


@dataclass(frozen=True)
class Signature:
    name: str
    about: str
    # Tone: input black is crushed to output black; output white is the ceiling (below 1 rolls off).
    contrast: float = 1.0          # S-curve power around the pivot (1 = none)
    pivot: float = 0.42
    crush: float = 0.0             # input level that becomes the darkest output
    black: float = 0.0             # output black (above 0 = matte, faded blacks)
    white: float = 1.0             # output white
    exposure: float = 0.0          # stops, applied in linear light
    target_mid: float = 0.38       # median brightness a clip is evened out toward
    # Colour
    saturation: float = 1.0
    skin_saturation: float = 1.0   # skin (hue 10-50 degrees) keeps this much instead
    skin_hue: float = 0.0          # degrees to turn skin (+ toward yellow, - toward red)
    gold: float = 0.0              # extra saturation on yellows and oranges outside skin (0.2 = +20%)
    greens_to_teal: float = 0.0    # 0..1: turn greens toward teal and quieten them
    blues: float = 1.0             # saturation on blues and cyans
    shadow_tint: tuple[float, float, float] = (0.0, 0.0, 0.0)
    highlight_tint: tuple[float, float, float] = (0.0, 0.0, 0.0)
    # Finish (not in the LUT)
    reds: float = 0.0              # dense reds: more saturation, a little darker (print film)
    grain: float = 0.0             # 0..1
    vignette: float = 0.0          # 0..1
    relight: float = 0.0           # 0..1: darken around the subject, like arena spot light (finish)
    halation: float = 0.0          # 0..1: warm glow bleeding from bright highlights (finish)
    # A look built by the staged pipeline in grade.py (its recipe is the `Grade` of this name); the
    # fields above other than target_mid are then unused.
    grade: str = ""
    darken: float = 0.35           # the most a bright clip is lowered when evened out (stops)

    def to_dict(self) -> dict:
        return asdict(self)


SIGNATURES: dict[str, Signature] = {s.name: s for s in (
    Signature(
        "film",
        "Michael's signature grade, built stage by stage like a colourist's node tree (grade.py): deeper "
        "contrast with colour held at or under the original, dense reds, highlights rolling off toward "
        "white, clean blacks, the room falling around him, a tight glow on lights, fine grain.",
        target_mid=0.38, relight=1.0, grade="film", darken=0.15),
    Signature(
        "neon",
        "A night-city look in the same stages as film: hard contrast, cyan-blue blacks and magenta-pink "
        "bright neutrals with skin left out, the room falling into cyan and magenta light around him, "
        "bloom and halation on lamps, a touch of lens fringing, grain.",
        target_mid=0.34, relight=1.0, grade="neon", darken=0.3),
    Signature(
        "blaze",
        "Blaze Kennedy's arena look, from frame study of his gymnastics, cheer and military films: deep "
        "inky blacks with teal in the shadows, a soft roll-off below white, warm golden skin, dense crimson "
        "reds, greens turned teal, the background falling dark around a lit subject, warm halation on "
        "lights and fine grain. Built like a print-film emulation (Kodak 2383 family).",
        contrast=1.4, pivot=0.40, crush=0.02, black=0.01, white=0.97, exposure=-0.1, target_mid=0.40,
        saturation=0.88, skin_saturation=1.0, skin_hue=0.0, gold=0.0, greens_to_teal=0.75, blues=0.85,
        reds=0.4, shadow_tint=(-0.03, 0.008, 0.026), highlight_tint=(0.02, 0.012, -0.025),
        grain=0.3, vignette=0.3, relight=0.7, halation=0.6),
    Signature(
        "iron-gold",
        "Bright and clean with golden highlights and punchy contrast, skin kept natural. From Dylan Turner's "
        "commercial-gym reels: neutral shadows, highlights pushed warm-yellow, near-white whites.",
        contrast=1.2, crush=0.008, black=0.0, white=0.99, target_mid=0.40,
        saturation=1.05, skin_saturation=0.95, skin_hue=0.0, gold=0.25, greens_to_teal=0.2, blues=0.9,
        shadow_tint=(-0.008, 0.0, 0.014), highlight_tint=(0.05, 0.028, -0.07),
        grain=0.25, vignette=0.2),
    Signature(
        "night-ops",
        "Dark, low-colour and cinematic: crushed blacks, highlights rolled off below white, greens turned "
        "teal, cool shadows, skin kept warm. From Blaze Kennedy's military and sports films.",
        contrast=1.25, crush=0.03, black=0.0, white=0.9, exposure=-0.2, target_mid=0.32,
        saturation=0.7, skin_saturation=0.85, skin_hue=-1.0, gold=0.0, greens_to_teal=0.7, blues=0.85,
        shadow_tint=(-0.02, 0.006, 0.022), highlight_tint=(-0.012, 0.012, 0.0),
        grain=0.55, vignette=0.45),
    Signature(
        "chalk-steel",
        "A matte middle ground: lifted, faded blacks, softer contrast, teal shadows and warm highlights "
        "(steel and chalk), colour turned down but skin left alone. Holds up best in mixed gym light.",
        contrast=1.12, crush=0.0, black=0.03, white=0.96, target_mid=0.37,
        saturation=0.86, skin_saturation=1.05, skin_hue=0.5, gold=0.05, greens_to_teal=0.5, blues=0.88,
        shadow_tint=(-0.028, 0.004, 0.032), highlight_tint=(0.03, 0.014, -0.04),
        grain=0.4, vignette=0.3),
)}


# Michael's pick, 28 Nov 2026: "I like the calm neon as the default". `film` stays as the plain variant.
DEFAULT = "neon"


# Looks he turned down (28 Nov 2026: oversaturated, "not aesthetic"). Kept for study; `signature-use` refuses
# them unless asked for by name with --anyway. The list lives in the knowledge base (rejected-grades).
REJECTED = ("blaze", "iron-gold", "night-ops", "chalk-steel")


def rejected(name: str) -> bool:
    from . import knowledge
    return name in (knowledge.param("rejected-grades", "rejected") or REJECTED)


def get(name: str | None = None) -> Signature:
    name = name or DEFAULT
    if name not in SIGNATURES:
        raise EditError(f"no signature look named {name!r} ({', '.join(SIGNATURES)})")
    return SIGNATURES[name]


# ---- the colour transform -------------------------------------------------

def _to_linear(x):
    import numpy as np
    return np.power(np.clip(x, 0, 1), 2.4)


def _to_display(x):
    import numpy as np
    return np.power(np.clip(x, 0, 1), 1 / 2.4)


def _hsv(rgb):
    import numpy as np
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    d = mx - mn
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    safe = np.where(d > 1e-9, d, 1)
    h = np.where(mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60
    h = np.where(d > 1e-9, h, 0.0)
    s = np.where(mx > 1e-9, d / np.where(mx > 1e-9, mx, 1), 0.0)
    return h, s, mx


def _band(h, centre, width):
    """1 at the centre hue, falling smoothly to 0 at +-width degrees."""
    import numpy as np
    dist = np.abs((h - centre + 180) % 360 - 180)
    return np.where(dist < width, 0.5 + 0.5 * np.cos(np.pi * dist / width), 0.0)


def transform(rgb, sig: Signature, gains=(1.0, 1.0, 1.0), stops: float = 0.0, strength: float = 1.0,
              source: str = "rec709"):
    """The signature applied to display-referred Rec.709 values (n x 3, 0..1).

    gains and stops even a clip out first (white balance and exposure, in linear light);
    strength blends the whole result with the untouched input.
    """
    import numpy as np

    if sig.grade:
        from . import grade
        return grade.render(rgb, grade.get(sig.grade), source, gains, stops, strength)
    if not 0 <= strength <= 1:
        raise EditError("strength is between 0 and 1")
    src = np.asarray(rgb, dtype=np.float64)
    w = np.array(LUMA)
    # 1. Even out the clip (white balance), then exposure: in linear light, with a curve that keeps
    #    white at white (a plain gain would grey out windows and lights when darkening).
    lin = _to_linear(src) * np.array(gains)
    k = 2.0 ** (stops + sig.exposure)
    lin = lin * k / (1 + (k - 1) * np.clip(lin, 0, 1))
    x = np.clip(_to_display(lin), 0, 1)
    # 2. Tone on brightness only, then each pixel scaled by the change: contrast without the
    #    extra colour a per-channel S-curve adds (that doubled saturation in the first try).
    luma = x @ w
    t = np.clip((luma - sig.crush) / (1 - sig.crush), 0, 1)
    p, c = sig.pivot, sig.contrast
    t = np.where(t < p, p * (t / p) ** c, 1 - (1 - p) * ((1 - t) / (1 - p)) ** c)
    t = sig.black + (sig.white - sig.black) * t
    ratio = np.where(luma > 1e-4, t / np.maximum(luma, 1e-4), 0.0)[:, None]
    x = np.where(luma[:, None] > 1e-4, x * ratio, t[:, None])
    # Anything pushed past 1 is pulled toward its grey rather than clipped to a new hue.
    over = np.maximum(x.max(axis=1), 1.0)[:, None]
    x = t[:, None] + (x - t[:, None]) / np.where(over > 1, (over - t[:, None]) / np.maximum(1 - t[:, None], 1e-4), 1)
    # 3. Colour, by hue, around luma so brightness holds.
    h, s, _ = _hsv(np.clip(x, 0, 1))
    luma = (x @ w)[:, None]
    skin = _band(h, 28, 26) * np.clip((s - 0.08) / 0.15, 0, 1) * np.clip(1 - (s - 0.65) / 0.25, 0, 1)
    gold = _band(h, 48, 22) * (1 - skin)
    green = _band(h, 115, 50)
    blue = _band(h, 210, 50)
    sat = sig.saturation * (1 - skin) + sig.skin_saturation * skin
    sat = sat * (1 + sig.gold * gold) * (1 - 0.35 * sig.greens_to_teal * green)
    sat = sat * (1 + (sig.blues - 1) * blue)
    red = _band(h, 358, 22) * (1 - skin) * np.clip((s - 0.25) / 0.2, 0, 1)
    sat = sat * (1 + sig.reds * red)
    x = luma + (x - luma) * sat[:, None]
    x = x * (1 - 0.18 * sig.reds * red)[:, None]  # print film makes reds dense, not bright
    # Turn greens toward teal and skin a touch: a small rotation of the chroma around grey.
    turn = np.radians(sig.greens_to_teal * 35 * green + sig.skin_hue * skin)
    if np.any(turn):
        chroma = x - luma
        k = np.array([1.0, 1.0, 1.0]) / math.sqrt(3)
        cos, sin = np.cos(turn)[:, None], np.sin(turn)[:, None]
        rot = chroma * cos + np.cross(k, chroma) * sin + k * (chroma @ k)[:, None] * (1 - cos)
        x = luma + rot
    # 4. Split tone, brightness-neutral.
    luma = np.clip(x @ w, 0, 1)[:, None]
    # The highlight tint fades out from 75% to 95% brightness so whites stay clean (white shirts, plates).
    hi = luma ** 2 * np.clip((0.95 - luma) / 0.2, 0, 1)
    # The shadow tint sits in the dark mid tones and fades toward pure black: added to near-black
    # pixels a small offset is a lot of colour (it doubled saturation on his stills).
    lo = (1 - luma) ** 2.2 * np.clip(luma / 0.12, 0, 1)
    for tint, weight in ((sig.shadow_tint, lo), (sig.highlight_tint, hi)):
        t = np.array(tint, dtype=np.float64)
        if t.any():
            x = x + weight * (t - t @ w)
    x = np.clip(x, 0, 1)
    return src + (x - src) * strength


def table(sig: Signature, gains=(1.0, 1.0, 1.0), stops: float = 0.0, strength: float = 1.0, size: int = SIZE,
          source: str = "rec709"):
    import numpy as np
    g = np.linspace(0.0, 1.0, size)
    bb, gg, rr = np.meshgrid(g, g, g, indexing="ij")
    rgb = np.stack([rr, gg, bb], axis=-1).reshape(-1, 3)  # red changes fastest
    return transform(rgb, sig, gains, stops, strength, source)


def write(path: str | Path, sig: Signature, gains=(1.0, 1.0, 1.0), stops: float = 0.0, strength: float = 1.0,
          size: int = SIZE, source: str = "rec709") -> Path:
    from .look import write_cube3d
    return write_cube3d(path, table(sig, gains, stops, strength, size, source), sig.name, size)


def lut_path(name: str, base: str | Path = ".") -> Path:
    from .look import root
    return root(base) / f"sig-{name}.cube"


def make(name: str, strength: float = 1.0, base: str | Path = ".", source: str = "rec709") -> Path:
    """The plain recipe as a LUT (no evening-out), for any clip or by hand in Resolve.

    A staged look can also be made for camera log files (`source` "slog3" or "hlg"): the LUT then
    takes the camera's own values and gives the finished Rec.709 picture."""
    sig = get(name)
    if source != "rec709":
        if not sig.grade:
            raise EditError(f"{name} is made for Rec.709 pictures only")
        path = lut_path(name, base)
        return write(path.with_name(f"{path.stem}-{source}.cube"), sig, strength=strength, source=source)
    return write(lut_path(name, base), sig, strength=strength)


# ---- finish: grain and vignette (ffmpeg) -----------------------------------

def light_mask(path: str | Path, width: int, height: int, x: float = 0.5, y: float = 0.45,
               relight: float = 0.0, vignette: float = 0.0) -> Path:
    """A grey picture to multiply the frame by: 1 on the subject, falling softly away from it.

    Relight is flat around (x, y) and falls smoothly away, never below 1 - 0.45 * relight; vignette darkens the
    corners a little. Made as an image (not ffmpeg's vignette, which works on brightness only, so
    colour shot up where it darkened, and which cut to a hard black edge when moved off centre).
    """
    import numpy as np

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    nx, ny = xx / width, yy / height
    aspect = height / width
    # Distance from the subject in units of frame width; the light is taller than wide (a person)
    # and reaches lower than the face, so the body stays lit. Flat on the subject, then a slow fall.
    dy = (ny - y) * aspect
    dy = np.where(dy > 0, dy / 2.2, dy)  # light reaches further down (torso, legs, bar) than up
    d = np.sqrt(((nx - x) / 0.5) ** 2 + (dy / (0.5 * 1.6)) ** 2)
    fall = np.clip((d - 0.35) / 1.1, 0, 1)
    fall = fall * fall * (3 - 2 * fall)  # smoothstep: no edge anywhere
    m = 1 - 0.45 * relight * fall
    corner = ((nx - 0.5) ** 2 + ((ny - 0.5)) ** 2) / 0.5
    m = m * (1 - 0.3 * vignette * corner ** 2)
    return save_gray(np.clip(m, 0, 1), path)


def save_gray(arr, out: str | Path) -> Path:
    import numpy as np
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    h, w = arr.shape
    data = (np.clip(arr, 0, 1) * 65535 + 0.5).astype("<u2")
    run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray16le", "-s", f"{w}x{h}", "-i", "-",
         "-frames:v", "1", str(out)], input=data.tobytes())
    return out


def _movie(path: str | Path) -> str:
    escaped = str(Path(path).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"movie='{escaped}'"


# Multiply by the light mask, sparing bright values: lights and whites stay lit where the room falls.
_SPARE = "x*(y+(255-y)*pow(x/255,6))/255"


def finish_filter(name: str, x: float = 0.5, y: float = 0.45, tag: str = "f",
                  size: tuple[int, int] | None = None, work: str | Path | None = None,
                  matte: str | Path | None = None, matte_at: float = 0.0, fps: float | None = None,
                  matte_pre: str = "") -> str:
    """An ffmpeg filter for the recipe's finish ("" when it has none).

    Halation: the brightest parts blurred, tinted warm and screened back (light bleeding through
    film). Relight and vignette: the frame multiplied by `light_mask` (needs `size`, the frame's
    width and height, and `work`, a folder for the mask; without them they are left out). Then grain.
    `tag` keeps labels unique in a graph.
    """
    sig = get(name)
    if sig.grade:
        from . import grade
        return grade.finish(grade.get(sig.grade), x, y, tag, size, work, matte=matte, matte_at=matte_at,
                            fps=fps, matte_pre=matte_pre)
    parts = []
    w = size[0] if size else 1080
    if sig.halation > 0:
        op = 0.3 + 0.7 * sig.halation
        parts.append(f"format=gbrp,split[{tag}a][{tag}b];[{tag}b]curves=all='0/0 0.5/0 0.8/0.7 1/1',"
                     f"gblur=sigma={max(w * 0.03, 3):.1f},colorchannelmixer=rr=1:gg=0.5:bb=0.25[{tag}h];"
                     f"[{tag}a][{tag}h]blend=all_mode=screen:all_opacity={op:.2f}")
    if (sig.relight > 0 or sig.vignette > 0) and size and work:
        mask = light_mask(Path(work) / f"light_{tag}_{x:.3f}_{y:.3f}.png", size[0], size[1], x, y,
                          sig.relight, sig.vignette)
        parts.append(f"format=gbrp[{tag}c];{_movie(mask)},format=gbrp,scale={size[0]}:{size[1]}[{tag}m];"
                     f"[{tag}c][{tag}m]lut2=c0='{_SPARE}':c1='{_SPARE}':c2='{_SPARE}'")
    if sig.grain > 0:
        parts.append(f"noise=c0s={2 + 10 * sig.grain:.1f}:c0f=t+u")
    return ",".join(parts)


def subject_of(lut: str | Path) -> tuple[float, float]:
    """Where a clip's subject sits, saved beside its LUT by sign_edit (middle if unknown)."""
    side = Path(str(lut) + ".json")
    if side.exists():
        d = json.loads(side.read_text())
        return float(d.get("x", 0.5)), float(d.get("y", 0.45))
    return 0.5, 0.45


def matte_of(lut: str | Path) -> tuple[str | None, float]:
    """A clip's person matte video and the source time it starts at, saved by sign_edit (None if
    there is none: MediaPipe not installed, or an older look)."""
    side = Path(str(lut) + ".json")
    if side.exists():
        d = json.loads(side.read_text())
        m = Path(str(lut) + ".matte.mp4")
        if d.get("matte") and m.exists():
            return str(m), float(d.get("matte_start", 0.0))
    return None, 0.0


_NO_MATTE_SAID = False


def still_matte(pixels, out: str | Path) -> Path | None:
    """The person matte of one picture as a grey image, or None without MediaPipe (said once)."""
    global _NO_MATTE_SAID
    try:
        from .people import person_matte_image
        return save_gray(person_matte_image(pixels), out)
    except EditError as e:
        if not _NO_MATTE_SAID:
            print(f"no person mask, skin only: {e}")
            _NO_MATTE_SAID = True
        return None


# ---- measuring a clip ------------------------------------------------------

@dataclass
class Assessment:
    source: str
    gains: tuple[float, float, float] = (1.0, 1.0, 1.0)
    stops: float = 0.0
    strength: float = 1.0
    reasons: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def line(self) -> str:
        what = "full look" if self.strength >= 0.99 else ("skipped" if self.strength == 0 else
                                                          f"softened to {self.strength:.0%}")
        even = []
        if abs(self.stops) >= 0.05:
            even.append(f"{self.stops:+.2f} stops")
        if max(abs(g - 1) for g in self.gains) >= 0.01:
            even.append("colour cast evened out")
        extra = f" ({', '.join(even)})" if even else ""
        why = f": {'; '.join(self.reasons)}" if self.reasons else ""
        return f"{Path(self.source).name}: {what}{extra}{why}"


def _hdr(path: str) -> bool:
    try:
        out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                   "-of", "csv=p=0", str(path)], text=True).stdout.strip()
    except Exception:
        return False
    return out in ("arib-std-b67", "smpte2084")


def measure(pixels) -> dict:
    """Lighting measurements from pixels (n x 3 uint8 or 0..1 floats)."""
    import numpy as np
    px = np.asarray(pixels, dtype=np.float64)
    if px.max() > 1.5:
        px = px / 255.0
    px = px.reshape(-1, 3)
    luma = px @ np.array(LUMA)
    h, s, v = _hsv(px)
    mids = (luma > 0.15) & (luma < 0.85) & (s < 0.6)
    lin = _to_linear(px[mids]) if mids.sum() > 50 else _to_linear(px)
    m = lin.mean(axis=0)
    coloured = (s > 0.55) & (v > 0.25)
    skinish = (h > 5) & (h < 50)
    hist = np.histogram(h[coloured & ~skinish], bins=12, range=(0, 360))[0]
    return {
        "median": float(np.median(luma)),
        "p99": float(np.percentile(luma, 99)),
        "clipped": float((px.max(axis=1) > 0.985).mean()),
        "cast": [float(v) for v in m / max(m.mean(), 1e-6)],
        "coloured_light": float(hist.max() / len(px)) if len(px) else 0.0,
        "coloured_hue": float(np.argmax(hist) * 30 + 15),
    }


def assess_pixels(pixels, sig: Signature, source: str = "", hdr: bool = False) -> Assessment:
    """How to treat one clip: how much to even it out, and how strong the look should be."""
    st = measure(pixels)
    a = Assessment(source, stats=st)
    strength = 1.0
    if st["coloured_light"] > 0.12:
        strength = min(strength, 0.5)
        a.reasons.append(f"strong coloured light (around {st['coloured_hue']:.0f} degrees hue on "
                         f"{st['coloured_light']:.0%} of the frame); its colour is kept")
    else:
        # Even out a cast part of the way: the room's light is part of the picture.
        cast = st["cast"]
        # Only a clear cast (over 4%) is touched, and only 40% of the way.
        gains = [min(max(1 / max(c, 1e-6), 0.85), 1.15) for c in cast]
        if max(abs(c - 1) for c in cast) < 0.04:
            gains = [1.0, 1.0, 1.0]
        gains = [1 + 0.4 * (g - 1) for g in gains]
        a.gains = tuple(round(g, 3) for g in gains)
        if max(abs(c - 1) for c in cast) > 0.35:
            strength = min(strength, 0.7)
            a.reasons.append("heavy colour cast, only partly evened out")
    if st["median"] < 0.08:
        strength = min(strength, 0.6)
        a.reasons.append("very dark clip")
    else:
        stops = 0.5 * math.log2(max(sig.target_mid, 0.05) ** 2.4 / max(st["median"], 0.02) ** 2.4)
        a.stops = round(max(min(stops, 0.6), -sig.darken), 2)
    if st["clipped"] > 0.12:
        strength = min(strength, 0.7)
        a.reasons.append(f"blown highlights on {st['clipped']:.0%} of the frame (window or backlight)")
    if hdr:
        strength = min(strength, 0.0)
        a.reasons.append("HDR file (iPhone HLG): convert it to Rec.709 first, then the look applies")
    a.strength = round(strength, 2)
    return a


def assess(video: str, sig: Signature, samples: int = 12, start: float = 0.0, end: float | None = None) -> Assessment:
    d = info(video).duration
    end = d if end is None else min(end, d)
    if end - start < 0.1:
        start, end = 0.0, d
    span = end - start
    frames = read_frames(video, start + span * 0.02, start + span * 0.98,
                         fps=max(samples / max(span * 0.96, 0.01), 0.01), width=160)
    return assess_pixels(frames, sig, video, _hdr(video))


def _subject(video: str, start: float, end: float) -> tuple[float, float]:
    """The subject's place in a clip (face, else movement), for relight. Middle if not found."""
    try:
        from .reframe import subject, track
        sub = subject(track(video, start, end, per_second=2.0, width=320))
    except Exception:
        return 0.5, 0.45
    if sub.method == "centre":
        return 0.5, 0.45
    # A face sits above the body: centre the light a little below it.
    return round(sub.x, 3), round(min(sub.y + (0.12 if sub.method == "face" else 0.0), 0.8), 3)


def clip_lut(sig: Signature, a: Assessment, out_dir: str | Path) -> Path:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(a.source).stem) or "clip"
    path = Path(out_dir) / f"{stem}.cube"
    return write(path, sig, a.gains, a.stops, a.strength)


def sign_edit(edit, name: str, out_dir: str | Path, base: str | Path = ".") -> tuple[dict, list[Assessment]]:
    """Per-clip LUTs for every source in an edit list. Returns ({source: lut path}, assessments)."""
    sig = get(name)
    looks, found = {}, []
    by_source: dict[str, list] = {}
    for seg in edit.segments:
        by_source.setdefault(seg.source, []).append(seg)
    for source, segs in by_source.items():
        start = min(s.src_in for s in segs) / edit.fps
        end = max(s.src_out for s in segs) / edit.fps
        a = assess(source, sig, start=start, end=end)
        path = clip_lut(sig, a, out_dir).resolve()
        if sig.relight > 0:
            x, y = _subject(source, start, end)
            a.stats["subject"] = [x, y]
            side = {"x": x, "y": y}
            if sig.grade:
                # Depth: a matte of him, so the look's light and glow go on the room only.
                try:
                    from .people import person_matte_video
                    person_matte_video(source, str(path) + ".matte.mp4", start, end, edit.fps)
                    side.update(matte=True, matte_start=start)
                except EditError as e:
                    a.reasons.append(f"no person mask, skin only ({e})")
            Path(str(path) + ".json").write_text(json.dumps(side))
        looks[source] = str(path)
        found.append(a)
    (Path(out_dir) / "assessments.json").write_text(json.dumps(
        [{"source": a.source, "gains": a.gains, "stops": a.stops, "strength": a.strength,
          "reasons": a.reasons, "stats": a.stats} for a in found], indent=1))
    return looks, found


# ---- before / after sheets -------------------------------------------------

def grade_image(src: str | Path, out: str | Path, name: str | None, finish: bool = True, width: int = 540,
                lut: str | Path | None = None, at: tuple[float, float] = (0.5, 0.45),
                matte: str | Path | None = None) -> Path:
    """One still (or a video's first frame) through a look and its finish, scaled to `width`."""
    from .look import _lut_filter
    chain = [f"scale={width}:-2"]
    if name:
        chain.append(_lut_filter(lut or make_tmp(name)))
        if finish and finish_filter(name):
            import tempfile
            from .media import info as _info
            i = _info(str(src))
            size = (width, round(i.height * width / i.width / 2) * 2)
            chain[0] = f"scale={size[0]}:{size[1]}"
            chain.append(finish_filter(name, *at, size=size, work=tempfile.mkdtemp(), matte=matte))
    jpeg = str(out).lower().endswith((".jpg", ".jpeg"))
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-frames:v", "1", "-vf", ",".join(chain)]
        + (["-pix_fmt", "yuvj444p", "-q:v", "2"] if jpeg else []) + [str(out)])
    return Path(out)


_TMP: dict[str, Path] = {}


def make_tmp(name: str) -> Path:
    import tempfile
    if name not in _TMP or not _TMP[name].exists():
        _TMP[name] = write(Path(tempfile.mkdtemp()) / f"{name}.cube", get(name))
    return _TMP[name]


def _label(text: str, width: int, height: int = 40):
    """A white strip with dark text, as an array (ffmpeg draws the text)."""
    import numpy as np
    font = str(Path(__file__).parent / "fonts" / "Inter.ttf").replace("\\", "/").replace(":", "\\:")
    safe = text.replace("'", "").replace(":", " ")
    raw = run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=white:s={width}x{height}:d=0.1",
               "-frames:v", "1", "-vf", f"drawtext=fontfile='{font}':text='{safe}':fontsize=22:x=10:y=9:fontcolor=black",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]).stdout
    return np.frombuffer(raw, np.uint8).reshape(height, width, 3)


def save_image(arr, out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    h, w = arr.shape[:2]
    run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
         "-frames:v", "1", "-q:v", "2", str(out)], input=arr.tobytes())
    return out


def _still_subject(arr) -> tuple[float, float]:
    import numpy as np
    from .reframe import _faces
    face = _faces((arr.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)).astype(np.uint8))
    return (round(face[0], 3), round(min(face[1] + 0.12, 0.8), 3)) if face else (0.5, 0.45)


def sheet(stills: list[str], names: list[str], out: str | Path, width: int = 360, even_out: bool = True) -> Path:
    """A grid: one row per still, columns: original, then each look (evened out per still, with finish)."""
    import tempfile

    import numpy as np
    from .media import read_frame

    work = Path(tempfile.mkdtemp())
    rows = []
    for i, still in enumerate(stills):
        orig = read_frame(str(grade_image(still, work / f"{i}_orig.png", None, width=width)), 0)
        cells = [orig]
        matte = still_matte(orig, work / f"{i}_matte.png")
        for name in names:
            sig = get(name)
            a = assess_pixels(orig, sig, still)
            lut = write(work / f"{i}_{name}.cube", sig, a.gains if even_out else (1, 1, 1),
                        a.stops if even_out else 0.0, a.strength if even_out else 1.0)
            cells.append(read_frame(str(grade_image(still, work / f"{i}_{name}.png", name, lut=lut,
                                                    width=width, at=_still_subject(orig), matte=matte)), 0))
        h = min(c.shape[0] for c in cells)
        rows.append(np.concatenate([c[:h] for c in cells], axis=1))
    head = np.concatenate([_label(t, width) for t in ["original"] + names], axis=1)
    return save_image(np.concatenate([head] + rows, axis=0), out)


def trace(still: str | Path, name: str = DEFAULT, width: int = 360) -> list[dict]:
    """The colour budget of a staged look on one still: how bright and how colourful the picture is
    after each stage, against the neutral rendering. The check that no stage piles colour on."""
    import tempfile

    import numpy as np
    from . import grade as G
    from .look import _lut_filter
    from .media import info as _info, read_frame

    sig = get(name)
    if not sig.grade:
        raise EditError(f"{name} is not a staged look (try: {', '.join(n for n, s in SIGNATURES.items() if s.grade)})")
    g = G.get(sig.grade)
    work = Path(tempfile.mkdtemp())
    orig = read_frame(str(grade_image(still, work / "orig.png", None, width=width)), 0)
    shape = orig.shape
    px = orig.reshape(-1, 3) / 255.0
    a = assess_pixels(orig, sig, str(still))
    base = G.colourfulness(px)
    rows = []

    def row(stage, out):
        out = np.asarray(out, dtype=np.float64).reshape(-1, 3)
        luma = out @ np.array(LUMA)
        rows.append({"stage": stage, "median": round(float(np.median(luma)), 3),
                     "white": round(float(np.percentile(out.max(axis=1), 99)), 3),
                     "colour": round(G.colourfulness(out), 3),
                     "ratio": round(G.colourfulness(out) / max(base, 1e-9), 2),
                     **(G.skin_tone(out) or {})})

    row("source", px)
    for i, (label, step) in enumerate(G.staged(g)):
        if i == 0:
            row("even-out (balance, exposure)", G.render(px, step, "rec709", a.gains, a.stops))
        else:
            row(label, G.render(px, step, "rec709", a.gains, a.stops))
    if a.strength < 1:
        row(f"softened to {a.strength:.0%}", G.render(px, g, "rec709", a.gains, a.stops, a.strength))
    lut = write(work / "look.cube", sig, a.gains, a.stops, a.strength)
    i = _info(str(still))
    size = (width, round(i.height * width / i.width / 2) * 2)
    at = _still_subject(orig)
    matte = still_matte(orig, work / "matte.png")
    parts: tuple[str, ...] = ()
    for part in ("halation", "bloom", "relight", "aberration", "grain"):
        parts += (part,)
        f = G.finish(g, *at, size=size, work=work, parts=parts, matte=matte)
        if not f:
            continue
        out = work / f"{part}.png"
        run(["ffmpeg", "-v", "error", "-y", "-i", str(still), "-frames:v", "1", "-vf",
             f"scale={size[0]}:{size[1]},{_lut_filter(lut)},{f}", str(out)])
        row(part, read_frame(str(out), 0)[:shape[0]] / 255.0)
    return rows

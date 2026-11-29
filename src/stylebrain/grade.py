"""A grade built the way a colourist builds one: a fixed order of stages, each in the right space.

The first signature looks worked on finished Rec.709 values with hue-band boosts, and came out
oversaturated on Michael's footage ("crazy oversaturation", 28 Nov 2026). This module follows the
researched node order instead (`docs/grading-pipeline.md`):

    1 input      camera values to scene-linear light in one working space (DaVinci Wide Gamut)
    2 exposure   and white balance: plain gain in linear light
    3 contrast   on luminance only, colour ratios kept (adds no saturation)
    4 saturation around luminance, at or below 1
    5 density    saturated colours get darker, not brighter (reds a little more)
    6 display    one tone curve on luminance, colour fading toward white and toward black,
                 a faint split tone on near-neutrals only, gamut compression, Rec.709 gamma 2.4
    -- the finish, on pictures (ffmpeg), in linear light --
    7 halation   a tight red-orange glow from the very brightest parts only
    8 relight    the room around the subject lowered in stops, same factor on all three channels
    9 grain      on brightness only, last

Every stage has a colour budget: `trace` reports how colourful the picture is after each one, and
the tests hold the whole look at or under the colourfulness of a neutral rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .edl import EditError
from .media import run

SOURCES = ("rec709", "slog3", "hlg")
LUMA709 = (0.2126, 0.7152, 0.0722)
# DaVinci Wide Gamut: matrices computed from the published primaries (D65).
LUMA_DWG = (0.274119, 0.873632, -0.147750)
TO_DWG = {
    "rec709": ((0.562767, 0.323517, 0.113716), (0.077755, 0.749577, 0.172668), (0.064669, 0.191999, 0.743332)),
    "slog3": ((0.852787, 0.132476, 0.014737), (-0.014981, 0.987029, 0.027952), (0.037908, 0.091679, 0.870413)),
    "hlg": ((0.892112, 0.024369, 0.083519), (0.032617, 0.786138, 0.181246), (0.069977, 0.104749, 0.825273)),
}
DWG_TO_709 = ((1.898615, -0.792176, -0.106439), (-0.168949, 1.488976, -0.320027), (-0.121539, -0.315676, 1.437215))

# The display tone curve (Naka-Rushton): scene grey 0.18 lands at 0.10 display light (0.383 code).
_G, _M = 1.2, 1.04
_K = 0.18 * (_M / 0.10 - 1) ** (1 / _G)


@dataclass(frozen=True)
class Grade:
    name: str
    about: str = ""
    exposure: float = 0.0        # 2 stops, linear gain
    contrast: float = 1.0        # 3 power on luminance around 18% grey (1.15 to 1.30 is the usual range)
    saturation: float = 1.0      # 4 (0.90 to 1.00)
    density: float = 0.0         # 5 how much saturated colours darken (0.10 to 0.20)
    red_density: float = 0.0     # 5 extra on reds (plates, pads), instead of any saturation boost
    roll_off: float = 1.0        # 6 colour fading toward white and black (0 = none)
    shadow_tint: tuple[float, float, float] = (0.0, 0.0, 0.0)     # 6 on near-neutrals only
    highlight_tint: tuple[float, float, float] = (0.0, 0.0, 0.0)
    compress: float = 1.0        # 6 gamut compression of the strongest colours (0 = none)
    white: float = 1.0           # 6 output white as a code value (a print never reaches paper white)
    halation: float = 0.0        # 7 strength (0 to 1)
    halation_from: float = 0.6   # 7 linear light above which a red channel glows (0.6 is 81% on screen)
    relight: float = 0.0         # 8 stops the room falls around the subject
    vignette: float = 0.0        # 8 extra stops in the corners
    grain: float = 0.0           # 9 (0 to 1)
    # Stylised looks only (all at rest in `film`):
    bloom: float = 0.0           # 7 a wide soft glow from every bright light, in the light's own colour
    bloom_tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    room_colour: float = 0.0     # 8 how far the falling room takes the two colours below (0 to 1)
    room_left: tuple[float, float, float] = (1.0, 1.0, 1.0)    # 8 coloured light left of the subject
    room_right: tuple[float, float, float] = (1.0, 1.0, 1.0)   # 8 and right of them (like two gelled lamps)
    aberration: float = 0.0      # 9 red and blue pulled apart, in thousandths of the frame width
    subject_lift: float = 0.0    # 8 stops the subject is raised (needs a subject matte): he comes forward


NEUTRAL = Grade("neutral", "the source shown as shot: every stage at rest", compress=0.0)

GRADES: dict[str, Grade] = {g.name: g for g in (
    Grade(
        "film",
        "Michael's signature grade: a restrained film-print look. Deeper contrast with colour held at or under "
        "the original, reds dense instead of bright, highlights rolling off and fading toward white, clean "
        "blacks, a faint cool-shadow warm-highlight split on greys only, the room falling about two thirds of "
        "a stop around him, a tight glow on lights, fine grain.",
        exposure=-0.08, contrast=1.2, saturation=0.95, density=0.12, red_density=0.08, roll_off=1.0,
        shadow_tint=(-0.0035, 0.001, 0.0035), highlight_tint=(0.003, 0.0012, -0.0035), compress=1.0, white=0.975,
        halation=0.5, halation_from=0.6, relight=0.75, vignette=0.2, grain=0.3, subject_lift=0.1),
    Grade(
        "neon",
        "A calm night-city look in the same stages, meant to sit behind him, not on him: a slightly darker "
        "key, greys and blacks leaning cyan-blue and bright neutrals leaning magenta (skin and coloured "
        "things left out), the room falling most of a stop and picking up a little cyan light on one side "
        "and magenta on the other, a soft bloom and tight halation on lamps, a trace of lens fringing, grain.",
        exposure=-0.12, contrast=1.2, saturation=0.95, density=0.13, red_density=0.07, roll_off=1.0,
        shadow_tint=(-0.018, 0.003, 0.022), highlight_tint=(0.012, -0.012, 0.008), compress=1.0, white=0.975,
        halation=0.5, halation_from=0.6, relight=0.85, vignette=0.25, grain=0.3,
        bloom=0.3, bloom_tint=(1.0, 0.8, 0.95), room_colour=0.5,
        room_left=(0.45, 0.85, 1.0), room_right=(1.0, 0.5, 0.85), aberration=1.0, subject_lift=0.12),
)}


def get(name: str) -> Grade:
    if name == "neutral":
        return NEUTRAL
    if name not in GRADES:
        raise EditError(f"no grade named {name!r} ({', '.join(GRADES)})")
    return GRADES[name]


# ---- stage 1: input ---------------------------------------------------------

def _tone(y):
    import numpy as np
    yg = np.maximum(y, 0) ** _G
    return _M * yg / (yg + _K ** _G)


def _untone(yd):
    import numpy as np
    yd = np.clip(yd, 0, 1.0)
    return _K * (yd / (_M - yd)) ** (1 / _G)


def decode(values, source: str = "rec709"):
    """Camera code values (n x 3, 0..1) to scene-linear DaVinci Wide Gamut.

    rec709: finished camera pictures. Their own tone curve is undone on luminance (the inverse of
    the display curve used at the end), so a white wall is several stops over grey again and can be
    darkened without going grey, and a grade at rest gives the picture back unchanged.
    slog3: Sony S-Log3 / S-Gamut3.Cine. hlg: iPhone HLG (Rec.2020).
    """
    import numpy as np

    v = np.clip(np.asarray(values, dtype=np.float64), 0, 1)
    if source == "rec709":
        d = v ** 2.4
        yd = np.maximum(d @ np.array(LUMA709), 1e-9)
        lin = d * (_untone(yd) / yd)[:, None]
    elif source == "slog3":
        code = v * 1023
        lin = np.where(code >= 171.2102946929, 10 ** ((code - 420) / 261.5) * 0.19 - 0.01,
                       (code - 95) * 0.01125 / (171.2102946929 - 95))
    elif source == "hlg":
        a, b, c = 0.17883277, 0.28466892, 0.55991073
        lin = np.where(v <= 0.5, v * v / 3, (np.exp((v - c) / a) + b) / 12) * 3.74  # 18% grey sits near 0.38
    else:
        raise EditError(f"no source type {source!r} ({', '.join(SOURCES)})")
    return lin @ np.array(TO_DWG[source]).T


# ---- stages 2 to 6: the per-pixel grade (what the LUT carries) ---------------

def _hue_sat(rgb):
    import numpy as np
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    d = np.maximum(mx - mn, 1e-9)
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    s = np.clip((mx - np.maximum(mn, 0)) / np.maximum(mx, 1e-9), 0, 1)
    return h, np.where(mx > 1e-9, s, 0.0)


def _fade(y):
    """How much colour a pixel keeps at display light y: less toward white, less in the deepest black."""
    import numpy as np
    return (1 - np.clip(y / _M, 0, 1) ** 2) * (0.6 + 0.4 * np.sqrt(np.clip(y / 0.02, 0, 1)))


def _compress(rgb, amount: float):
    """Pull the strongest colours inside the display's range instead of clipping them (the ACES curve)."""
    import numpy as np
    if amount <= 0:
        return rgb
    th, lim, p = 0.92, 1.15, 1.2  # only the near-pure colours: this runs on Rec.709, not a wide gamut
    ach = np.maximum(rgb.max(axis=1), 1e-9)[:, None]
    dist = (ach - rgb) / ach
    scale = (lim - th) / ((((1 - th) / (lim - th)) ** -p - 1) ** (1 / p))
    n = np.maximum(dist - th, 0) / scale
    squeezed = np.where(dist > th, th + scale * n / (1 + n ** p) ** (1 / p), dist)
    return ach - (dist + (squeezed - dist) * amount) * ach


def render(values, grade: Grade, source: str = "rec709", gains=(1.0, 1.0, 1.0), stops: float = 0.0,
           strength: float = 1.0):
    """Stages 1 to 6 on camera code values (n x 3, 0..1): Rec.709 gamma 2.4 code values out.

    gains and stops are the per-clip evening-out (stage 2). strength blends the look with the
    neutral rendering of the same clip, so a softened look is still a correct picture.
    """
    import numpy as np

    if not 0 <= strength <= 1:
        raise EditError("strength is between 0 and 1")
    out = _render(values, grade, source, gains, stops)
    if strength < 1:
        plain = _render(values, NEUTRAL, source)
        out = plain + (out - plain) * strength
    return np.clip(out, 0, 1)


def _render(values, grade: Grade, source: str, gains=(1.0, 1.0, 1.0), stops: float = 0.0):
    import numpy as np

    yw = np.array(LUMA_DWG)
    src = np.clip(np.asarray(values, dtype=np.float64), 0, 1)
    x = decode(src, source)                                                    # 1 input
    y_in = _tone(np.maximum(x @ yw, 0))
    x = x * (2.0 ** (stops + grade.exposure)) * np.array(gains)                # 2 exposure and balance
    y = np.maximum(x @ yw, 1e-9)
    yc = 0.18 * (y / 0.18) ** grade.contrast                                   # 3 contrast, ratios kept
    x = x * (yc / y)[:, None]
    x = yc[:, None] + (x - yc[:, None]) * grade.saturation                     # 4 saturation
    h, s = _hue_sat(x @ np.array(DWG_TO_709).T)                                # 5 density
    red = np.clip(1 - np.abs((h + 180) % 360 - 180) / 25, 0, 1)
    x = x * (1 - (grade.density + grade.red_density * red) * s ** 1.5)[:, None]
    y = np.maximum(x @ yw, 1e-9)                                               # 6 display
    yt = _tone(y)
    x = x * (yt / y)[:, None]
    # Colour fades toward white and black. A Rec.709 camera has already done this once, so there
    # only the extra fade the grade causes is applied (never more colour than came in).
    keep = _fade(yt)
    if source == "rec709":
        keep = np.minimum(keep / np.maximum(_fade(y_in), 1e-6), 1.0)
    keep = 1 - grade.roll_off * (1 - keep)
    x = yt[:, None] + (x - yt[:, None]) * keep[:, None]
    _, s = _hue_sat(x @ np.array(DWG_TO_709).T)
    # Skin is never tinted, however strong the look (judged as it will show on screen).
    skin = skin_weight(np.clip(x @ np.array(DWG_TO_709).T, 0, 1) ** (1 / 2.4))
    code = np.clip(yt, 0, 1) ** (1 / 2.4)
    lo = (1 - code) ** 2.2 * np.clip(code / 0.12, 0, 1)
    hi = code ** 2 * np.clip((0.9 - code) / 0.25, 0, 1)
    for tint, weight in ((grade.shadow_tint, lo), (grade.highlight_tint, hi)):
        t = np.array(tint, dtype=np.float64)
        if t.any():  # on near-neutrals only: a tint is never stacked onto a coloured pixel
            x = x + (weight * (1 - s) ** 2 * (1 - skin) * 2.4 * yt / np.maximum(code, 1e-6))[:, None] * (t - t @ yw)
    r = _compress(x @ np.array(DWG_TO_709).T, grade.compress)
    return np.clip(r, 0, 1) ** (1 / 2.4) * grade.white


def staged(grade: Grade) -> list[tuple[str, Grade]]:
    """The grade built up one stage at a time, for `trace`."""
    g = replace(NEUTRAL, name=grade.name)
    steps = [("neutral (as shot)", g)]
    for label, fields in (("exposure", ("exposure",)), ("contrast", ("contrast",)),
                          ("saturation", ("saturation",)), ("density", ("density", "red_density")),
                          ("roll-off, tint, gamut", ("roll_off", "shadow_tint", "highlight_tint", "compress",
                                                     "white"))):
        g = replace(g, **{f: getattr(grade, f) for f in fields})
        steps.append((label, g))
    return steps


# ---- stages 7 to 9: the finish (ffmpeg, on pictures) -------------------------

def light_mask(path: str | Path, width: int, height: int, x: float = 0.5, y: float = 0.45,
               relight: float = 0.0, vignette: float = 0.0, colour: float = 0.0,
               left=(1.0, 1.0, 1.0), right=(1.0, 1.0, 1.0)) -> Path:
    """A picture of linear gain: 1 on the subject, the room falling by `relight` stops around
    them (flat on the subject, reaching down the body, a smooth fall with no edge), the corners by
    `vignette` stops more. With `colour`, the fallen room takes the `left` colour on one side of
    the subject and the `right` on the other, like two gelled lamps; the subject stays in clean light."""
    import numpy as np

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    nx, ny = xx / width, yy / height
    dy = (ny - y) * height / width
    dy = np.where(dy > 0, dy / 2.2, dy)
    d = np.sqrt(((nx - x) / 0.5) ** 2 + (dy / 0.8) ** 2)
    fall = np.clip((d - 0.3) / 0.8, 0, 1)
    fall = fall * fall * (3 - 2 * fall)
    corner = (((nx - 0.5) ** 2 + (ny - 0.5) ** 2) / 0.5) ** 2
    gain = (2.0 ** -(relight * fall + vignette * corner))[:, :, None] * np.ones(3)
    if colour > 0:
        side = np.clip((nx - x) / 0.5 + 0.5, 0, 1)
        side = (side * side * (3 - 2 * side))[:, :, None]
        tint = np.array(left) * (1 - side) + np.array(right) * side
        reach = np.clip((d - 0.2) / 0.5, 0, 1)  # the colour starts closer in than the darkness
        reach = reach * reach * (3 - 2 * reach)
        gain = gain * (1 + (tint - 1) * (colour * reach)[:, :, None])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(gain, 0, 1) * 65535 + 0.5).astype("<u2")
    run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{width}x{height}",
         "-i", "-", "-frames:v", "1", str(path)], input=data.tobytes())
    return path


def skin_weight(rgb):
    """How much a finished (Rec.709 code value) pixel is skin, 0 to 1: hue 0 to 60 degrees, some
    colour but not a lot, not near black. Light and dark skin both sit in this band."""
    import numpy as np
    rgb = np.asarray(rgb, dtype=np.float64)
    h, s = _hue_sat(rgb)
    v = rgb.max(axis=1)
    return (np.clip((32 - np.abs(h - 30)) / 10, 0, 1) * np.clip((s - 0.17) / 0.1, 0, 1)
            * np.clip((0.8 - s) / 0.1, 0, 1) * np.clip((v - 0.06) / 0.08, 0, 1))


# Skin after the creators' grades, measured on 5 reference Shorts (docs/techniques/skin-tone.md, round 23):
# skin-weighted median hue 15 to 30 degrees, saturation 0.27 to 0.48. A grade that moves skin out of this
# band has tinted it.
SKIN_HUE = (12.0, 32.0)
SKIN_SAT = (0.22, 0.52)


def skin_tone(rgb) -> dict | None:
    """Skin in a finished picture (Rec.709 code values 0-1, any shape ending in 3): the skin-weighted median
    hue and saturation, the share of pixels that read as skin, and whether hue and saturation sit in the band
    the reference creators' skin sits in. None when under 1% of the picture is skin."""
    import numpy as np
    px = np.asarray(rgb, dtype=np.float64).reshape(-1, 3)
    w = skin_weight(px)
    keep = w > 0.5
    if keep.mean() < 0.01:
        return None
    h, s = _hue_sat(px[keep])
    wk = w[keep]

    def median(v):
        o = np.argsort(v)
        c = np.cumsum(wk[o])
        return float(v[o][np.searchsorted(c, c[-1] / 2)])

    hue, sat = median(h), median(s)
    return {"skin_hue": round(hue, 1), "skin_sat": round(sat, 3), "skin_share": round(float(keep.mean()), 3),
            "skin_ok": SKIN_HUE[0] <= hue <= SKIN_HUE[1] and SKIN_SAT[0] <= sat <= SKIN_SAT[1]}


def skin_matte(path: str | Path, size: int = 33) -> Path:
    """A LUT that turns a picture into its skin matte (white where skin), for the finish."""
    import numpy as np
    from .look import write_cube3d
    path = Path(path)
    if not path.exists():
        g = np.linspace(0.0, 1.0, size)
        bb, gg, rr = np.meshgrid(g, g, g, indexing="ij")
        k = skin_weight(np.stack([rr, gg, bb], axis=-1).reshape(-1, 3))
        write_cube3d(path, np.stack([k, k, k], axis=1), "skin", size)
    return path


def _movie(path: str | Path) -> str:
    escaped = str(Path(path).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"movie='{escaped}'"


def _rgb(expr: str) -> str:
    return f"lutrgb=r='{expr}':g='{expr}':b='{expr}'"


def finish(grade: Grade, x: float = 0.5, y: float = 0.45, tag: str = "f",
           size: tuple[int, int] | None = None, work: str | Path | None = None,
           parts: tuple[str, ...] = ("halation", "bloom", "relight", "aberration", "grain"),
           matte: str | Path | None = None, matte_at: float = 0.0, fps: float | None = None,
           matte_pre: str = "") -> str:
    """The ffmpeg filter for stages 7 to 9 ("" when the grade has none).

    The picture is taken to linear light (16 bit), where light adds up the way it does on film:
    halation is the red channel above `halation_from`, blurred tight, tinted red-orange and added;
    relight multiplies all three channels by the same mask (a true exposure change, so no colour
    shifts), with lamps and windows kept by brightness, not by channel. Back to gamma 2.4, then
    grain on brightness only. Relight needs `size` and `work` (a folder for the mask).

    Depth: all of that is for the room. Wherever the picture is the subject, the clean graded
    picture is put back (raised by `subject_lift`), so he sits in front of the look instead of
    inside it. The subject is `matte` (a grey picture, or a grey video read from `matte_at` seconds
    at `fps`, passed through `matte_pre`, the same crop the clip had) joined with a skin matte made
    from the picture itself; without `matte` it is the skin matte alone.
    """
    w = size[0] if size else 1080
    hal = grade.halation > 0 and "halation" in parts
    rel = (grade.relight > 0 or grade.vignette > 0) and bool(size and work) and "relight" in parts
    blo = grade.bloom > 0 and "bloom" in parts
    chain, fx = [], []
    if hal:
        t = grade.halation_from
        a = 0.6 * grade.halation
        fx.append(f"split[{tag}a][{tag}b];[{tag}b]lutrgb=r='clip((val-{t:.3f}*65535)/{1 - t:.3f},0,65535)':g=0:b=0,"
                     f"gblur=sigma={max(w * 0.006, 1.5):.1f},"
                     f"colorchannelmixer=rr={a:.3f}:gr={a * 0.33:.3f}:br={a * 0.07:.3f}:gg=0:bb=0[{tag}h];"
                     f"[{tag}a][{tag}h]blend=all_mode=addition")
    if blo:
        # Every channel above 91% on screen spreads wide (lamps and windows, not a bright wall), so a lamp blooms in its own colour.
        b = 0.5 * grade.bloom
        tr, tg, tb = grade.bloom_tint
        fx.append(f"split[{tag}n][{tag}o];[{tag}o]" + _rgb("clip((val-0.8*65535)/0.2,0,65535)") +
                     f",gblur=sigma={max(w * 0.03, 3):.1f},"
                     f"colorchannelmixer=rr={b * tr:.3f}:gg={b * tg:.3f}:bb={b * tb:.3f}[{tag}p];"
                     f"[{tag}n][{tag}p]blend=all_mode=addition")
    if rel:
        mask = light_mask(Path(work) / f"light_{tag}_{x:.3f}_{y:.3f}.png", size[0], size[1], x, y,
                          grade.relight, grade.vignette, grade.room_colour, grade.room_left, grade.room_right)
        # Lamps, windows and white kit were far brighter than the file can hold: they stay lit.
        # (Under coloured room light only the lamps themselves do, so white walls take the colour.)
        lamp = 0.8 if grade.room_colour > 0 else 0.55
        fx.append(f"split=3[{tag}c][{tag}d][{tag}e];"
                     f"{_movie(mask)},format=gbrp16le,scale={size[0]}:{size[1]}[{tag}m];"
                     f"[{tag}c][{tag}m]blend=all_mode=multiply[{tag}r];"
                     f"[{tag}e]format=gray16le,lut=y='clip((val-{lamp:.2f}*65535)/{1 - lamp - 0.08:.2f},0,65535)',"
                     f"gblur=sigma={max(w * 0.002, 0.8):.1f},format=gbrp16le[{tag}k];"
                     f"[{tag}r][{tag}d][{tag}k]maskedmerge")
    if fx:
        lin, enc = _rgb("65535*pow(val/65535,2.4)"), _rgb("65535*pow(val/65535,1/2.4)")
        body = ",".join(fx)
        if work and (rel or blo):
            from .look import _lut_filter
            key = f"{_lut_filter(skin_matte(Path(work) / 'skin.cube'))},gblur=sigma={max(w * 0.012, 1.5):.1f}"
            person = ""
            if matte and size:
                seek = f":seek_point={max(matte_at, 0):.4f}" if matte_at > 0 else ""
                timing = f",fps={fps:g},setpts=PTS-STARTPTS" if fps else ""
                pre = f",{matte_pre}" if matte_pre else ""
                person = (f"{_movie(matte)}{seek}{timing}{pre},format=gbrp16le,scale={size[0]}:{size[1]},"
                          f"tpad=stop=-1:stop_mode=clone[{tag}pm];"   # never shorter than the piece,
                          f"[{tag}sk0][{tag}pm]blend=all_mode=lighten:shortest=1[{tag}sk];")  # never longer
                key += f"[{tag}sk0];"
            else:
                key += f"[{tag}sk];"
            lift = (f"," + _rgb(f"min(val*{2 ** grade.subject_lift:.4f},65535)")) if grade.subject_lift and matte else ""
            chain.append(f"format=gbrp16le,split[{tag}s0][{tag}s1];[{tag}s1]{key}{person}"
                         f"[{tag}s0]{lin},split[{tag}u][{tag}v0];[{tag}v0]null{lift}[{tag}v];"
                         f"[{tag}u]{body}[{tag}w];[{tag}w][{tag}v][{tag}sk]maskedmerge,{enc}")
        else:
            chain.append(f"format=gbrp16le,{lin},{body},{enc}")
    if grade.aberration > 0 and "aberration" in parts:
        px = max(round(w * grade.aberration / 1000), 1)
        chain.append(f"rgbashift=rh=-{px}:bh={px}")
    if grade.grain > 0 and "grain" in parts:
        chain.append(f"format=yuv444p,noise=c0s={2 + 10 * grade.grain:.1f}:c0f=t+u")
    return ",".join(chain).replace(";,", ";")


# ---- the colour budget -------------------------------------------------------

def colourfulness(pixels) -> float:
    """How colourful a picture is, 0 to 1: the spread between channels over the brightest channel,
    summed over the picture. (A plain mean of per-pixel saturation blows up on dark, noisy pixels.)"""
    import numpy as np
    px = np.asarray(pixels, dtype=np.float64).reshape(-1, 3)
    if px.max() > 1.5:
        px = px / 255.0
    return float((px.max(axis=1) - px.min(axis=1)).sum() / max(px.max(axis=1).sum(), 1e-9))

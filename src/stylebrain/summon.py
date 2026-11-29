"""A creature (or any character) standing behind the person in a photo, in the house pixel look.

Michael, 2026-11-28, on carousel photos: "remove the background, or at least add in the background some cool
effects ... add like [monster-game creatures], or anime characters, or superheroes, or change the background",
with a reference of a giant glowing creature behind a man on a wet street, and "this but pixelated like our
edits". He then asked that creatures be real ones downloaded from the web, never made up, and that the
backgrounds may be drawn by us.

Steps, all local and free:

1. The person is cut out with MediaPipe's selfie segmenter (`uv sync --extra people`), or a mask you give.
2. The character comes from a file, a web address, or `dex:NAME` (the creature by its name or number, fetched
   from the open PokeAPI sprites repository on GitHub: `art` official artwork, `gba` the handheld-era sprite
   for numbers 1 to 386, `home` the 3D render). A picture with no see-through background has its flat
   background keyed out from the corners.
3. It is turned into pixel art: shrunk to a few dozen big pixels tall, cut to a small palette and given a
   dark one-pixel outline, then blown back up with hard edges (`--detail`; `--raw` keeps the art as is).
4. It stands behind him on the same ground line, `--height` times his height, on the side with more room.
5. Shared light so it does not look pasted on: an aura round the creature, its colour spilling on the room
   and in a pool on the ground, a contact shadow, a rim of its light on his near edge, the creature dimmed
   and tinted to the room's exposure, and pixel sparks round it.
6. The background can stay (`keep`), be pixelated (`pixel`), be swapped for an image, or for one of our
   drawn pixel scenes (`route`, `night-city`, `cave`, `sunset`).

Nothing names the franchise on screen; there is no on-screen text at all. Characters are other people's
art: fine for his personal posts (his call, see the media-licensing memory), not for paid or brand posts.
"""

from __future__ import annotations

import json
import math
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .edl import EditError

SPRITES_RAW = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
DEX_INDEX = "https://raw.githubusercontent.com/PokeAPI/api-data/master/data/api/v2/pokemon/index.json"
DEX_INFO = "https://raw.githubusercontent.com/PokeAPI/api-data/master/data/api/v2/pokemon/{n}/index.json"
DEX_SPECIES = "https://raw.githubusercontent.com/PokeAPI/api-data/master/data/api/v2/pokemon-species/{n}/index.json"
# Poses: each source draws the creature in a different stance (the artwork, the 3D render, the game sprites
# of different eras, and the sprite seen from behind). The last number is the highest creature that has one.
DEX_STYLES = {"art": ("other/official-artwork/{n}.png", 99999), "home": ("other/home/{n}.png", 99999),
              "front": ("{n}.png", 99999), "back": ("back/{n}.png", 99999),
              "gba": ("versions/generation-iii/emerald/{n}.png", 386),
              "dp": ("versions/generation-iv/diamond-pearl/{n}.png", 493),
              "bw": ("versions/generation-v/black-white/{n}.png", 649),
              # the other handheld eras: each era drew the creature again, often looking another way
              "pt": ("versions/generation-iv/platinum/{n}.png", 493),
              "hgss": ("versions/generation-iv/heartgold-soulsilver/{n}.png", 493),
              "frlg": ("versions/generation-iii/firered-leafgreen/{n}.png", 151),
              "rs": ("versions/generation-iii/ruby-sapphire/{n}.png", 386),
              "crystal": ("versions/generation-ii/crystal/{n}.png", 251),
              "showdown": ("other/showdown/{n}.gif", 99999), "showdown-back": ("other/showdown/back/{n}.gif", 99999),
              "shiny": ("other/official-artwork/shiny/{n}.png", 99999),
              "dream": ("other/dream-world/{n}.svg", 649),      # a second set of drawn poses, often in action
              "bw-back": ("versions/generation-v/black-white/back/{n}.png", 649)}
AUTO_POSES = ("art", "dream")    # tried in turn when the pose is left to the editor; drawn 2D art only, never
# the 3D `home` renders (Michael, 29 Nov: "I dont like the 3d sprites"); `--pose home` still asks for one
# a small creature on the floor or a shoulder: the game's idle sprite stands square on its feet, where the
# artwork often leaps or waves (Michael: a Pikachu "flying" on his arm made no sense)
RESTING_POSES = ("front", "bw")
# how the creature is drawn into the photo: our pixelation of its art, its real game sprite blown up whole, or
# its vector drawing scaled with every line kept
FINISHES = ("pixel", "sprite", "vector")
SPRITE_POSES = ("bw", "pt", "hgss", "dp", "gba", "frlg", "rs", "crystal", "front")   # hand-pixelled game
# sprites, best first; which way each one looks is in data/creature-photos/sprite-gaze.json
CACHE = Path("library") / "creatures"
SCENES = ("route", "night-city", "cave", "sunset")
BACKGROUNDS = ("keep", "pixel") + SCENES
UA = {"User-Agent": "stylebrain/0.1 (photo tool)"}


def _np():
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise EditError("photo creatures need numpy and OpenCV; run `uv sync --extra people`") from None
    return cv2, np


# ---- getting the character -------------------------------------------------------------------

def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            dest.write_bytes(r.read())
    except Exception as e:  # noqa: BLE001 - any network failure reads the same to him
        raise EditError(f"could not download {url}: {e}") from None
    return dest


def dex_number(name: str, index: dict | None = None, cache: Path = CACHE) -> tuple[int, str]:
    """The number and canonical name for a creature given by number or name ("rayquaza", "Mr. Mime",
    "charizard-mega-x"). Names come from the open index; nothing is made up."""
    key = name.strip().lower().replace(" ", "-").replace(".", "").replace("'", "")
    if index is None:
        index = json.loads(_download(DEX_INDEX, cache / "index.json").read_text(encoding="utf-8"))
    rows = [(int(r["url"].rstrip("/").split("/")[-1]), r["name"]) for r in index["results"]]
    if key.isdigit():
        for n, nm in rows:
            if n == int(key):
                return n, nm
        raise EditError(f"no creature number {key}")
    for n, nm in rows:
        if nm == key:
            return n, nm
    close = [nm for _, nm in rows if nm.startswith(key)] or [nm for _, nm in rows if key in nm]
    if len(close) == 1:
        return next((n, nm) for n, nm in rows if nm == close[0])
    hint = f"; did you mean {', '.join(close[:6])}?" if close else ""
    raise EditError(f"no creature named {name!r}{hint}")


def dex_info(n: int, cache: Path = CACHE) -> dict:
    """Real height in metres and types of creature number n, from the open data (cached)."""
    try:
        d = json.loads(_download(DEX_INFO.format(n=n), cache / "info" / f"{n}.json").read_text(encoding="utf-8"))
    except (EditError, ValueError):
        return {"height_m": None, "types": []}
    info = {"height_m": d.get("height", 0) / 10 or None, "types": [t["type"]["name"] for t in d.get("types", [])],
            "shape": None, "habitat": None, "name": d.get("name")}
    try:
        sp_url = (d.get("species") or {}).get("url", "")
        sn = int(sp_url.rstrip("/").split("/")[-1]) if sp_url else n
        sp = json.loads(_download(DEX_SPECIES.format(n=sn), cache / "species" / f"{sn}.json").read_text(encoding="utf-8"))
        info["shape"] = (sp.get("shape") or {}).get("name")
        info["habitat"] = (sp.get("habitat") or {}).get("name")
    except (EditError, ValueError):
        pass
    return info


def fetch_character(spec: str, cache: Path = CACHE) -> Path:
    """A local image for `spec`: a file path, an http(s) address, or dex:NAME[:POSE] (see DEX_STYLES)."""
    if spec.startswith("dex:"):
        parts = spec[4:].split(":")
        style = parts[1] if len(parts) > 1 else "art"
        if style not in DEX_STYLES:
            raise EditError(f"dex pose is one of {', '.join(DEX_STYLES)}")
        n, nm = dex_number(parts[0], cache=cache)
        path, last = DEX_STYLES[style]
        if n > last:
            raise EditError(f"{nm} has no {style} sprite (numbers 1 to {last}); use :art")
        return _download(SPRITES_RAW + path.format(n=n), cache / f"{nm}-{style}{Path(path).suffix}")
    if spec.startswith(("http://", "https://")):
        name = spec.rstrip("/").split("/")[-1].split("?")[0] or "character.png"
        return _download(spec, cache / "web" / name)
    if not Path(spec).exists():
        raise EditError(f"no character image at {spec}")
    return Path(spec)


def read_rgba(path: str | Path):
    """An image as height x width x 4 uint8 RGBA. GIF and WebP go through ffmpeg (first frame)."""
    cv2, np = _np()
    p = Path(path)
    img = None
    if p.suffix.lower() == ".svg":
        tmp = p.with_suffix(".svg.2000.png")     # drawn big: a vector is only ever scaled down from here
        if not tmp.exists():
            try:
                import cairosvg
            except (ImportError, OSError) as e:
                raise EditError("drawing SVG poses needs cairosvg (pip install cairosvg)") from e
            cairosvg.svg2png(url=str(p), write_to=str(tmp), output_height=2000)
        img = cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED)
    elif p.suffix.lower() not in (".gif", ".webp", ".avif"):
        img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    if img is None:
        tmp = p.with_suffix(".frame.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-frames:v", "1", str(tmp)], check=False)
        img = cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED)
        tmp.unlink(missing_ok=True)
    if img is None:
        raise EditError(f"could not read the image {path}")
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    elif img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    if img.dtype != np.uint8:
        img = (img / 257).astype(np.uint8)
    return img


def key_background(rgba, tolerance: float = 38.0):
    """Give a picture with no see-through background one: the flat colour found at the corners is flooded
    out from the edges. A picture that already has transparency is returned as is."""
    cv2, np = _np()
    if (rgba[..., 3] < 250).mean() > 0.02:
        return rgba
    rgb = np.ascontiguousarray(rgba[..., :3])
    h, w = rgb.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    t = (int(tolerance),) * 3
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)):
        if mask[y + 1, x + 1] == 0:
            cv2.floodFill(rgb.copy(), mask, (x, y), 0, t, t, cv2.FLOODFILL_MASK_ONLY | 4 | (255 << 8))
    out = rgba.copy()
    out[..., 3] = np.where(mask[1:-1, 1:-1] > 0, 0, 255).astype(np.uint8)
    out[..., 3] = cv2.GaussianBlur(out[..., 3], (3, 3), 0)
    return out


def trim(rgba, pad: int = 0):
    """Crop to the see-through bounding box."""
    _, np = _np()
    ys, xs = np.nonzero(rgba[..., 3] > 16)
    if len(xs) == 0:
        raise EditError("the character image is empty after removing its background")
    y0, y1, x0, x1 = max(ys.min() - pad, 0), ys.max() + 1 + pad, max(xs.min() - pad, 0), xs.max() + 1 + pad
    return rgba[y0:y1, x0:x1]


def jpeg_params():
    """JPEG settings that keep pixel art crisp: high quality and full colour resolution (4:4:4). The usual 4:2:0
    halves the colour detail, which smears red and pink pixel edges (Michael: the Lickitung's tongue looked
    "just stretched")."""
    cv2, _ = _np()
    params = [cv2.IMWRITE_JPEG_QUALITY, 95]
    if hasattr(cv2, "IMWRITE_JPEG_SAMPLING_FACTOR"):
        params += [cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
    return params


# ---- pixel art ---------------------------------------------------------------------------------

def pixelize(rgba, detail: int = 84, colours: int = 18, outline: str | None = "auto"):
    """Turn a character picture into pixel art `detail` big pixels tall: hard alpha, a palette of
    `colours`, and a one-pixel dark outline. A picture already that small (a real handheld sprite) keeps its
    own pixels. Returns the small sprite (RGBA, one value per big pixel)."""
    cv2, np = _np()
    src = trim(rgba)
    h, w = src.shape[:2]
    if h > detail * 1.15:
        a = src[..., 3:4].astype(np.float32) / 255
        pre = src[..., :3].astype(np.float32) * a
        sw = max(1, round(w * detail / h))
        small_pre = cv2.resize(pre, (sw, detail), interpolation=cv2.INTER_AREA)
        small_a = cv2.resize(a[..., 0], (sw, detail), interpolation=cv2.INTER_AREA)
        rgb = small_pre / np.maximum(small_a[..., None], 1e-4)
        keep = small_a > 0.5
        sprite = np.zeros((detail, sw, 4), np.uint8)
        sprite[..., :3] = rgb.clip(0, 255).astype(np.uint8)
        sprite[..., 3] = np.where(keep, 255, 0)
        sprite = quantize(sprite, colours)
        # keep the drawing's line art: a big pixel that held a fair share of dark ink becomes an ink pixel, as a
        # sprite artist draws it, instead of averaging into a grey smear (the Lucario sprite Michael sent has
        # bold dark lines inside the body too)
        lum = src[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
        ink = ((lum < 70) & (src[..., 3] > 127)).astype(np.float32)
        ink_share = cv2.resize(ink, (sw, detail), interpolation=cv2.INTER_AREA)
        lines = (ink_share > 0.22) & keep
        if lines.any():
            body = sprite[..., :3][keep & ~lines]
            tone = (np.median(body, axis=0) * 0.18).astype(np.uint8) if len(body) else np.zeros(3, np.uint8)
            sprite[..., :3][lines] = np.maximum(tone, 18)
        if outline:
            sprite = add_outline(sprite, outline)
        return sprite
    sprite = src.copy()
    sprite[..., 3] = np.where(sprite[..., 3] > 127, 255, 0).astype(np.uint8)
    return sprite


def quantize(sprite, colours: int = 18):
    """Cut the opaque pixels to `colours` colours (k-means), the way a handheld palette is limited."""
    cv2, np = _np()
    on = sprite[..., 3] > 0
    px = sprite[..., :3][on].astype(np.float32)
    k = min(colours, len(np.unique(px, axis=0)))
    if k < 2:
        return sprite
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(7)
    _, labels, centres = cv2.kmeans(px, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    out = sprite.copy()
    out[..., :3][on] = centres[labels.ravel()].clip(0, 255).astype(np.uint8)
    return out


def add_outline(sprite, colour: str = "auto"):
    """A one-pixel outline round the sprite, outside it: each new pixel takes a much darker copy of the
    sprite colour it touches ("auto"), or a fixed hex colour."""
    cv2, np = _np()
    pad = np.zeros((sprite.shape[0] + 2, sprite.shape[1] + 2, 4), np.uint8)
    pad[1:-1, 1:-1] = sprite
    on = pad[..., 3] > 0
    ring = cv2.dilate(on.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~on
    if colour == "auto":
        dark = cv2.dilate(pad[..., :3] * on[..., None], np.ones((3, 3), np.uint8)).astype(np.float32) * 0.22
        rgb = (dark + np.array([14, 12, 24], np.float32)).clip(0, 255).astype(np.uint8)
    else:
        rgb = np.broadcast_to(np.array(hex_rgb(colour), np.uint8), pad[..., :3].shape)
    pad[..., :3][ring] = rgb[ring]
    pad[..., 3][ring] = 255
    return pad


def upscale(sprite, height: int):
    """Blow a small sprite up to `height` screen pixels with hard edges (nearest neighbour)."""
    cv2, _ = _np()
    h, w = sprite.shape[:2]
    scale = height / h
    return cv2.resize(sprite, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_NEAREST)


def hex_rgb(colour: str) -> tuple[int, int, int]:
    c = colour.lstrip("#")
    if len(c) != 6:
        raise EditError(f"colour {colour!r} is not #rrggbb")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def key_colour(rgba) -> tuple[int, int, int]:
    """The character's glow colour: its main body colour (not a small accent), made bright."""
    from .compose import body_colour, glow_from
    return glow_from(body_colour(rgba))


# ---- drawn pixel backgrounds ----------------------------------------------------------------------

def scene(name: str, width: int, height: int, block: int = 8, seed: int = 3):
    """One of our pixel backgrounds, drawn in blocks of `block` screen pixels; ground at 78% down."""
    cv2, np = _np()
    if name not in SCENES:
        raise EditError(f"scene is one of {', '.join(SCENES)}")
    rng = np.random.default_rng(seed)
    w, h = math.ceil(width / block), math.ceil(height / block)
    g = int(h * 0.78)
    img = np.zeros((h, w, 3), np.uint8)
    y = np.arange(h)[:, None]

    def band(top, bot, c0, c1, steps=6):
        t = np.clip((y - top) / max(bot - top, 1), 0, 1)
        t = np.floor(t * steps) / steps
        return (np.array(c0) * (1 - t) + np.array(c1) * t)[:, None, :] * np.ones((1, w, 1))

    if name == "route":
        img[:] = band(0, g, (96, 160, 248), (184, 224, 248)).astype(np.uint8)
        for _ in range(4):
            cx, cy, cw = rng.integers(0, w), rng.integers(h // 12, h // 3), rng.integers(w // 8, w // 4)
            cv2.ellipse(img, (int(cx), int(cy)), (int(cw), int(cw // 3)), 0, 0, 360, (248, 248, 248), -1)
            cv2.ellipse(img, (int(cx), int(cy + cw // 5)), (int(cw), int(cw // 6)), 0, 0, 360, (216, 232, 248), -1)
        hills = (g - h * 0.08 + np.sin(np.arange(w) / w * 6.3 + 1) * h * 0.03).astype(int)
        for x in range(w):
            img[hills[x]:g, x] = (72, 152, 72)
        for i in range(-1, w // 14 + 2):
            tx = i * 14 + int(rng.integers(-2, 3))
            ty = g - int(h * 0.02)
            cv2.rectangle(img, (tx + 3, ty - 6), (tx + 5, ty + 2), (112, 72, 40), -1)
            cv2.circle(img, (tx + 4, ty - 12), 7, (40, 112, 56), -1)
            cv2.circle(img, (tx + 2, ty - 14), 3, (80, 160, 80), -1)
        img[g:] = (112, 200, 88)
        for yy in range(g, h, 3):
            for x in range((yy // 3) % 4, w, 4):
                img[yy, x] = (88, 176, 72)
        cv2.rectangle(img, (w // 3, g + 2), (w * 2 // 3, h), (216, 184, 120), -1)
    elif name == "night-city":
        img[:] = band(0, g, (16, 16, 48), (72, 40, 96)).astype(np.uint8)
        for _ in range(w * h // 90):
            img[int(rng.integers(0, g // 2)), int(rng.integers(0, w))] = (232, 232, 248)
        cv2.circle(img, (int(w * 0.8), int(h * 0.12)), max(4, w // 16), (248, 240, 200), -1)
        cv2.circle(img, (int(w * 0.8 + w / 40), int(h * 0.11)), max(4, w // 16), (16, 16, 48), -1)
        x = 0
        while x < w:
            bw, bh = int(rng.integers(w // 12, w // 6)), int(rng.integers(h // 6, h // 2))
            shade = int(rng.integers(24, 48))
            cv2.rectangle(img, (x, g - bh), (x + bw, g), (shade, shade, shade + 24), -1)
            for wy in range(g - bh + 3, g - 3, 4):
                for wx in range(x + 2, min(x + bw - 1, w), 3):
                    if rng.random() < 0.45:
                        img[wy:wy + 2, wx] = (248, 216, 96) if rng.random() < 0.8 else (120, 200, 248)
            x += bw + 1
        img[g:] = (40, 40, 56)
        for yy in range(g + 2, h, 5):
            img[yy, ::2] = (56, 56, 80)
        cv2.rectangle(img, (0, g), (w, g + 1), (96, 96, 128), -1)
    elif name == "cave":
        img[:] = band(0, h, (40, 32, 48), (24, 20, 32)).astype(np.uint8)
        for _ in range(w * h // 40):
            cx, cy = int(rng.integers(0, w)), int(rng.integers(0, g))
            r = int(rng.integers(1, 4))
            cv2.circle(img, (cx, cy), r, (64, 52, 72), -1)
        for i in range(0, w, 6):
            ln = int(rng.integers(h // 20, h // 7))
            pts = np.array([[i, 0], [i + 6, 0], [i + 3, ln]], np.int32)
            cv2.fillPoly(img, [pts], (56, 44, 64))
        for _ in range(8):
            cx, cy = int(rng.integers(0, w)), int(rng.integers(h // 5, g))
            cv2.fillPoly(img, [np.array([[cx, cy], [cx + 2, cy - 4], [cx + 4, cy]], np.int32)], (120, 200, 248))
        img[g:] = (72, 60, 80)
        for yy in range(g, h, 4):
            img[yy, (yy // 4) % 3::5] = (88, 76, 96)
    else:  # sunset
        img[:] = band(0, g, (56, 40, 120), (248, 152, 72), 8).astype(np.uint8)
        cv2.circle(img, (w // 2, int(g - h * 0.04)), max(6, w // 7), (248, 216, 112), -1)
        for k in range(1, 4):
            img[int(g - h * 0.04) + k * 3 - 6, :] = img[0, 0] if k % 2 else img[int(g * 0.9), 0]
        hills = (g - h * 0.05 + np.sin(np.arange(w) / w * 9) * h * 0.025).astype(int)
        for x in range(w):
            img[hills[x]:g, x] = (64, 32, 72)
        img[g:] = (88, 48, 64)
        for yy in range(g + 1, h, 3):
            img[yy, (yy // 3) % 2::4] = (112, 64, 72)
    return cv2.resize(img, (w * block, h * block), interpolation=cv2.INTER_NEAREST)[:height, :width]


def pixelate(rgb, block: int = 8, colours: int = 32):
    """A photo turned to pixels: blocks of `block` screen pixels, cut to `colours` colours."""
    cv2, np = _np()
    h, w = rgb.shape[:2]
    small = cv2.resize(rgb, (max(1, w // block), max(1, h // block)), interpolation=cv2.INTER_AREA)
    rgba = np.dstack([small, np.full(small.shape[:2], 255, np.uint8)])
    small = quantize(rgba, colours)[..., :3]
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


# ---- placing it --------------------------------------------------------------------------------------
#
# How these edits are staged (docs/creature-photos.md): the creature is in the scene, not pasted on him.
# - Real size: scaled from its real height against his (a 0.4 m creature sits on his shoulder, a 2 m one stands
#   beside him, a 7 m one towers behind or flies above).
# - Never through him: no part of it may show on both sides of his body at the same height (that reads as a
#   spear through his torso), and its head and face are never hidden behind him.
# - Depth: behind him means its feet are higher in the frame than his and it overlaps only a little of his
#   outline (a shoulder, an arm); beside him means the same ground line and no overlap.
# - Facing: it leans or looks toward him or the camera, not out of the frame.
# - Room: it goes where the frame is open, inside the frame, with head room above it.

MODES = ("auto", "behind", "beside", "sky", "air", "float", "shoulder", "ground")
FRONT_MODES = ("shoulder", "ground")


@dataclass
class Placement:
    x: int          # left edge of the creature, screen pixels
    y: int          # top edge
    w: int
    h: int
    ground: int     # y of his ground line (his feet)
    side: str
    person: tuple[int, int, int, int]  # x0, y0, x1, y1
    mode: str = "behind"
    flip: bool = False
    score: float = 0.0
    base: int = 0   # y of the creature's own ground contact (higher than his feet when it stands further back)


def person_box(mask, threshold: float = 0.5) -> tuple[int, int, int, int]:
    _, np = _np()
    ys, xs = np.nonzero(mask > threshold)
    if len(xs) < 50:
        raise EditError("no person found in the photo; give a mask with --mask")
    return int(np.percentile(xs, 1)), int(ys.min()), int(np.percentile(xs, 99)), int(ys.max())


def shoulder_line(mask, box) -> tuple[float, tuple[float, float]]:
    """Height of his shoulders and their outer points: the first row below the head where he is clearly wider
    than his head."""
    _, np = _np()
    x0, y0, x1, y1 = box
    rows = []
    for r in range(y0, y1 + 1, max(1, (y1 - y0) // 200)):
        cols = np.nonzero(mask[r] > 0.5)[0]
        rows.append((r, cols.min(), cols.max()) if len(cols) else (r, 0, -1))
    widths = [(c1 - c0, r, c0, c1) for r, c0, c1 in rows if c1 >= c0]
    if not widths:
        return y0 + (y1 - y0) * 0.2, (x0, x1)
    top = [w for w, r, *_ in widths if r < y0 + min((y1 - y0) * 0.12, (x1 - x0) * 0.6)]
    head = max(top) if top else widths[0][0]
    for w, r, c0, c1 in widths:
        if r > y0 + (y1 - y0) * 0.05 and w > head * 1.7:
            return float(r), (float(c0), float(c1))
    return y0 + (y1 - y0) * 0.2, (float(x0), float(x1))


# Body shapes in the open data: what kind of mover each is.
FLIER_SHAPES = ("wings", "bug-wings")
FLOATER_SHAPES = ("ball", "heads", "tentacles")
# known to hover though their body shape says otherwise
LEVITATES = {"mew", "celebi", "jirachi", "latias", "latios", "darkrai", "cresselia", "uxie", "mesprit", "azelf",
             "giratina-origin", "deoxys-normal", "hoopa", "mimikyu-disguised", "gardevoir"}


def behaviour(types: list[str], shape: str | None, name: str | None = None) -> str:
    """How the creature moves, from its body shape and kind: `flies` (wings, or a flying serpent), `floats`
    (a ghost or psychic ball, heads or tentacles: hovers just off the floor), else `walks` (stands on the floor;
    a fish or serpent rests on it)."""
    types = types or []
    if name in LEVITATES:
        return "floats"
    if shape in FLIER_SHAPES or ("flying" in types and shape == "squiggle"):
        return "flies"
    if shape in FLOATER_SHAPES and ("ghost" in types or "psychic" in types or "flying" in types):
        return "floats"
    if "flying" in types and shape not in ("quadruped", "upright", "legs", "humanoid", "armor", "fish"):
        return "flies"
    return "walks"


def pick_mode(height_m: float | None, types: list[str], my_height: float = 1.8, shape: str | None = None,
              name: str | None = None) -> str:
    """Where a creature of this real size and kind goes when nobody says. Fliers are in the air (big ones in
    the sky), never standing; walkers stand on the floor (small ones at his feet like a pet), never flying;
    floaters hover just off the floor."""
    how = behaviour(types, shape, name)
    if not height_m:
        return {"flies": "air", "floats": "float"}.get(how, "behind")
    if how == "flies":
        if height_m <= 0.55:
            return "shoulder"       # a small bird perches on a shoulder or a raised arm
        return "sky" if height_m >= 3 else "air"
    if how == "floats":
        return "shoulder" if height_m <= 0.55 else "float"     # a small floater hovers at his shoulder
    if height_m <= 1.0:
        return "ground"
    if height_m <= 1.5:
        return "beside"
    return "behind"     # bigger than him: it stands further back on the same floor


def _fit_terms(alpha, person, box, head_rows: float = 0.4):
    """For a creature alpha (h x w, bool) laid at box (x, y) on the person grid: how much of it is in frame,
    how much of it and of its head is hidden behind him, and how much of it straddles him (shows on both of his
    sides at the same height, which reads as going through him)."""
    _, np = _np()
    H, W = person.shape
    x, y = box
    h, w = alpha.shape
    rows_in = max(0, min(h, H - y))
    total = alpha[:rows_in].sum() if y + h > H else alpha.sum()   # below the frame bottom is the ground: fine
    if total == 0:
        return 0.0, 1.0, 1.0, 1.0, 0.0, 0.0
    ax0, ay0, ax1, ay1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if ax1 <= ax0 or ay1 <= ay0:
        return 0.0, 0.0, 0.0, 0.0, 1.0, 1.0
    a = np.zeros((H, W), bool)
    a[ay0:ay1, ax0:ax1] = alpha[ay0 - y:ay1 - y, ax0 - x:ax1 - x]
    inside = a.sum() / total
    hidden = (a & person).sum() / max(a.sum(), 1)
    rows = np.nonzero(alpha.any(1))[0]
    head_end = y + rows[0] + int((rows[-1] - rows[0] + 1) * head_rows)
    head = a.copy()
    head[max(head_end, 0):] = False
    head_hidden = (head & person).sum() / max(head.sum(), 1)
    head_total = alpha[: max(head_end - y, 0)].sum()
    head_out = 1 - head.sum() / max(head_total, 1)      # its head cut by the frame edge
    # straddle: it shows on both sides of him (left of his left edge and right of his right edge, on rows where he
    # is), which reads as it going through him. Measured as the smaller side's share of it.
    left = right = 0
    for r in range(max(ay0, 0), ay1):
        pc = np.nonzero(person[r])[0]
        if len(pc) == 0:
            continue
        cr = np.nonzero(a[r])[0]
        if len(cr):
            left += int((cr < pc.min() - 1).sum())
            right += int((cr > pc.max() + 1).sum())
    straddle = min(left, right) / max(a.sum(), 1) * 4
    cut_left = alpha[:, :max(0, -x)].sum() / max(total, 1)
    cut_right = alpha[:, max(0, W - x):].sum() / max(total, 1)
    return (float(inside), float(hidden), float(head_hidden) + float(head_out),
            float(min(straddle, 1.0)), float(cut_left), float(cut_right))


def _facing(alpha) -> float:
    """-1 if the creature leans or looks left (its head left of its body), +1 if right, 0 if square on."""
    _, np = _np()
    rows = np.nonzero(alpha.any(1))[0]
    if len(rows) < 4:
        return 0.0
    cut = rows[0] + max(1, (rows[-1] - rows[0]) // 3)
    hy, hx = np.nonzero(alpha[:cut])
    by, bx = np.nonzero(alpha)
    if len(hx) == 0:
        return 0.0
    lean = (hx.mean() - bx.mean()) / max(alpha.shape[1], 1)
    return float(np.clip(lean * 6, -1, 1))


def plan(mask, sprites: list, size: tuple[int, int], mode: str = "auto", height_m: float | None = None,
         types: list[str] | None = None, my_height: float = 1.8, height: float | None = None, side: str = "auto",
         lift: float = 0.0, offset: float = 0.0, flip: bool | None = None, grid: int = 8, fallback: bool = True,
         options: int = 1, avoid=None, compose: float = 1.0, head_limit: float = 0.15,
         shape: str | None = None, camera: float = 1.0, name: str | None = None, partner: bool = False,
         feet: tuple[float, bool] | None = None):
    """Choose a pose (one of `sprites`), size and place for the creature, by scoring candidates on a coarse grid
    of the photo. Returns (index of the chosen sprite, Placement). `height` (times his height) overrides the
    real-size scaling; side, flip and mode pin those choices. With options > 1, returns a list of that many
    different choices (by pose, side and mirror), best first. `avoid` is the silhouette of a creature already in
    the photo: this one keeps clear of it. `compose` weighs the composition score (balance, heads on a diagonal,
    thirds; compose.composition). `camera` is the camera's height in metres: the horizon at that height on
    him decides how big a creature standing further back on the same floor is (perspective)."""
    from .compose import composition
    cv2, np = _np()
    W, H = size
    x0, y0, x1, y1 = person_box(mask)
    ph, pw = y1 - y0, x1 - x0
    ground = H if y1 >= H - 3 else y1
    if mode == "auto":
        mode = pick_mode(height_m, types or [], my_height, shape, name)
    if mode not in MODES:
        raise EditError(f"place is one of {', '.join(MODES)}")
    if mode == "sky" and y0 < H * 0.22 and height is None:
        mode = "air"         # no open sky above him in this framing: it flies beside him instead
    if side not in ("auto", "left", "right", "centre"):
        raise EditError("side is auto, left, right or centre")
    if height is not None:
        rel = height
    elif height_m:
        rel = height_m / my_height
    else:
        rel = 1.6
    rel = {"shoulder": min(max(rel, 0.3), 0.4), "ground": min(max(rel, 0.3), 0.55),
           "beside": min(max(rel, 0.85), 1.3), "behind": min(max(rel, 1.3), 2.2),
           "sky": min(max(rel, 0.8), 1.6), "air": min(max(rel, 0.4), 0.9),
           "float": min(max(rel, 0.3), 0.8)}[mode] if height is None else rel
    shoulder_y, shoulders = shoulder_line(mask, (x0, y0, x1, y1))
    cut_off = y1 >= H - 3
    if cut_off and (shoulder_y - y0) / 0.24 <= ph * 1.06:
        cut_off = False      # his feet just touch the frame bottom: the floor is in the picture
    if feet is not None:
        # where his feet are, read from his body (posematch.floor_line): in the picture or below it
        fy, seen = feet
        cut_off = not seen
        if seen:
            # the landmarks sit at the ankles and toes; his silhouette's bottom is the sole on the floor
            ground = int(min(max(fy, y1 if y1 - fy < ph * 0.1 else fy), H))
    if cut_off and feet is not None:
        full = max(feet[0] - y0, ph)
        ground = int(y0 + full)
        ph_scale = full
        if mode == "ground":
            mode = "shoulder" if (height_m or 1.0) <= 0.6 or height is not None and height <= 0.35 else "behind"
    elif cut_off:
        # cut off by the frame (a close shot): his feet, and so the ground, are below the picture. Head to
        # the shoulder caps is about a quarter of a standing man.
        full = min(max(ph, (shoulder_y - y0) / 0.24), ph * 1.8)
        ground = int(y0 + full)
        ph_scale = full
        if mode == "ground" and full > H * 1.05:
            # no floor in a close shot: a small one sits on his shoulder instead, a bigger one stands behind
            mode = "shoulder" if (height_m or 1.0) <= 0.6 or height is not None and height <= 0.35 else "behind"
        if mode == "sky" and full > H * 1.15:
            mode = "air"
    elif pw > ph * 0.6:
        ph_scale = ph * 1.35     # crouched or squatting: size things against him standing
    else:
        ph_scale = ph
    if feet is not None and feet[1] and pw <= ph * 0.6:
        ph_scale = ground - y0
    # the horizon is at the camera's height: every figure standing on the floor is cut by it at that height, so a
    # creature of real height R with its feet at y is (y - horizon) * R / camera tall on screen
    horizon = ground - ph_scale * camera / my_height
    real = (height_m if height is None else height * my_height) or rel * my_height
    real = min(real, {"behind": 2.2, "beside": 1.3 * 1.8, "ground": 1.0}.get(mode, real) * my_height / 1.8)
    perspective = (mode in ("behind", "beside", "ground") and (not cut_off or feet is not None)
                   and ground > horizon + 4)
    gw, gh = max(8, W // grid), max(8, H // grid)
    person = cv2.resize(mask.astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA) > 0.5
    # a posing partner never touches him: its outline keeps a clear gap from his (composition.MIN_GAP), so a
    # tongue or a hand never reads as licking or grabbing him (Michael, 29 Nov: "why does it look like it's
    # licking me?")
    near = (cv2.dilate(person.astype(np.uint8), np.ones((3, 3), np.uint8),
                       iterations=max(1, round(0.025 * W / grid))) > 0) if partner else None
    sx, sy = gw / W, gh / H
    face = person.copy()
    face[int(shoulder_y * sy):] = False     # his head and neck: nothing in front may cover it
    taken = None
    if avoid is not None:
        taken = cv2.resize(avoid.astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA) > 0.3
    best = None
    found = []
    flips = (flip,) if flip is not None else (False, True)
    for si, spr in enumerate(sprites):
        sh, sw = spr.shape[:2]
        for fl in flips:
            alpha_full = spr[..., 3] > 0
            if fl:
                alpha_full = alpha_full[:, ::-1]
            lean = _facing(alpha_full)
            for shrink in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4):
                depths = {"behind": (0.0, 0.05, 0.1), "sky": (0.3, 0.5, 0.7), "air": (0.35, 0.5, 0.65),
                          "float": (0.08, 0.15)}.get(mode, (0.0,))
                if cut_off and mode in ("behind", "beside"):
                    # his feet are below the picture and so are its: never stood further back on a floor that
                    # isn't in the picture (Michael: the Lucarios were "just kind of floating")
                    depths = (0.0, 0.05, 0.1, 0.15)
                if perspective:
                    if shrink != 1.0:
                        continue     # its size comes from where its feet are, not a free choice
                    # how far back its feet are, as a share of the way from his feet to the horizon
                    depths = {"behind": (0.0, 0.03, 0.1, 0.17) if partner else (0.04, 0.1, 0.17, 0.25, 0.35, 0.45, 0.55, 0.65),
                              "beside": (0.0, 0.04) if partner else (0.0, 0.04, 0.1, 0.17),
                              "ground": (-0.04, 0.0, 0.06)}[mode]
                for dz in depths:
                    ch = ph_scale * rel * shrink
                    if perspective:
                        base = ground - dz * (ground - horizon)
                        ch = (base - horizon) * real / camera
                        if cut_off and base < H - 2:
                            continue     # its feet would show where the floor isn't in the picture
                    if perspective:
                        pass
                    elif mode == "sky":
                        # flying above and behind him: as big as the open sky allows
                        base = y0 + ph * dz - lift * ph
                        ch = min(ch, (base - H * 0.03)) * (shrink + 0.4) / 1.4
                        if ch < ph * 0.3:
                            continue
                    elif mode == "shoulder":
                        base = shoulder_y + ch * 0.12     # sitting on it: its bottom just below the top of the shoulder
                    elif cut_off and mode in ("behind", "beside"):
                        # his feet are out of the picture, so are its: it stands cut by the frame bottom with its
                        # head level with or above his shoulders (dz picks how much of it is cut off)
                        # dz past 0.15: further back, its feet on the floor behind him, above the frame bottom
                        base = H + ch * (0.45 - dz * 3)
                    elif mode in ("air", "float"):
                        # off the floor: its bottom at this share of his height above his feet, beside him
                        base = ground - dz * ph_scale - lift * ph
                    else:
                        base = ground - dz * ph - lift * ph
                    if mode == "ground" and not perspective:
                        base = ground + ph * 0.01
                    top = base - ch
                    if top < H * 0.02 and mode not in FRONT_MODES:
                        continue
                    cw = ch * sw / sh
                    if cw > W * (1.5 if cut_off else 1.0):
                        continue
                    gh_c, gw_c = max(2, int(ch * sy)), max(2, int(cw * sx))
                    alpha = cv2.resize(alpha_full.astype(np.uint8), (gw_c, gh_c), interpolation=cv2.INTER_NEAREST) > 0
                    if mode == "shoulder":
                        xs = [shoulders[0] + cw * 0.15 - cw / 2, shoulders[1] - cw * 0.15 - cw / 2]
                    else:
                        edge = 0.35 if cut_off else 0.15     # how far it may run off the side of the frame
                        xs = list(np.linspace(-cw * edge, W - cw * (1 - edge), 28))
                    for cx in xs:
                        cx += offset * W
                        on_right = cx + cw / 2 > (x0 + x1) / 2
                        sd = "centre" if abs(cx + cw / 2 - (x0 + x1) / 2) < pw * 0.1 else ("right" if on_right else "left")
                        if side != "auto" and sd != side:
                            continue
                        gx, gy = int(cx * sx), int(top * sy)
                        inside, hidden, head_hidden, straddle, cut_l, cut_r = _fit_terms(alpha, person, (gx, gy))
                        if top + ch * 0.35 > H * 0.9 or (min(base, H) - top) < ch * 0.5:
                            continue     # its head must be in the picture, and at least half of it
                        if cut_off and mode in ("behind", "beside") and top > shoulder_y + (
                                0.2 * ph_scale if partner else 0):
                            continue     # in a close shot it is only worth having if it looks him in the eye (a
                            # partner its real size may come up to his chest: it stands on his floor, not on a box)
                        # the frame may cut its bottom, and the side away from its head, never its head
                        head_cut = cut_l if lean < -0.15 else cut_r if lean > 0.15 else max(cut_l, cut_r)
                        if mode == "ground" and (base > H + 2 or max(cut_l, cut_r) > 0.05):
                            continue     # a pet at his feet is seen whole, standing on a floor that is in the picture
                        if head_cut > 0.03 or max(cut_l, cut_r) > (0.04 if partner else 0.35) or inside < (0.85 if mode == "ground" else 0.6):
                            continue
                        if near is not None:
                            a4 = np.zeros_like(near)
                            ys0, xs0 = max(gy, 0), max(gx, 0)
                            ys1, xs1 = min(gy + alpha.shape[0], gh), min(gx + alpha.shape[1], gw)
                            if ys1 > ys0 and xs1 > xs0:
                                a4[ys0:ys1, xs0:xs1] = alpha[ys0 - gy:ys1 - gy, xs0 - gx:xs1 - gx]
                            if (a4 & near).any():
                                continue
                        if mode not in FRONT_MODES and (hidden > 0.45 or head_hidden > head_limit
                                                        or straddle > 0.15):
                            continue     # mostly hidden, or its face behind his: it reads as a stray shape
                        if mode not in FRONT_MODES:
                            # nothing growing out of his head: it stays clear of the space behind his head and neck
                            a3 = np.zeros_like(person)
                            ys0, xs0 = max(gy, 0), max(gx, 0)
                            ys1, xs1 = min(gy + gh_c, gh), min(gx + gw_c, gw)
                            if ys1 > ys0 and xs1 > xs0:
                                a3[ys0:ys1, xs0:xs1] = alpha[ys0 - gy:ys1 - gy, xs0 - gx:xs1 - gx]
                            behind_head = (a3 & face).sum() / max(face.sum(), 1)
                            if behind_head > head_limit / 3:
                                continue
                        score = shrink * (3.0 if mode == "sky" else 2.0) - (1 - inside) * 8
                        if mode == "shoulder":
                            # it must sit on him: under its feet is his shoulder or arm, not air
                            fy = min(int(base * sy), gh - 1)
                            fx0, fx1 = max(int((cx + cw * 0.25) * sx), 0), min(int((cx + cw * 0.75) * sx), gw)
                            under = person[fy:min(fy + 2, gh), fx0:fx1]
                            if under.size == 0 or under.mean() < 0.5:
                                continue
                        if mode in FRONT_MODES:
                            # in front of him: never over his face, little of him covered
                            a = np.zeros_like(person)
                            ys0, xs0 = max(gy, 0), max(gx, 0)
                            ys1, xs1 = min(gy + gh_c, gh), min(gx + gw_c, gw)
                            if ys1 > ys0 and xs1 > xs0:
                                a[ys0:ys1, xs0:xs1] = alpha[ys0 - gy:ys1 - gy, xs0 - gx:xs1 - gx]
                            over_face = (a & face).sum() / max(a.sum(), 1)
                            score -= over_face * 30 + max(hidden - 0.35, 0) * 4
                            if mode == "ground":
                                score -= hidden * 3
                        else:
                            score -= head_hidden * 25 + straddle * 60
                            target = {"behind": 0.12, "beside": 0.0, "sky": 0.05, "air": 0.0, "float": 0.0}[mode]
                            # a posing partner stands clear of him, not tucked behind (the composition check's
                            # clear_of_him; Michael's tongue still had Lickilicky's tongue hidden behind his arm)
                            score -= abs(hidden - target) * (25 if partner and mode == "beside" else 6)
                            if mode == "behind" and hidden < 0.03 and not perspective:
                                score -= 1.5      # not behind him at all: then it is just beside
                        if perspective:
                            score -= dz * 2       # as near as fits: further back it shrinks
                        # lean toward him (or straight on)
                        toward = -1 if on_right else 1
                        score += 0.4 * lean * toward
                        if taken is not None:
                            a2 = np.zeros_like(person)
                            ys0, xs0 = max(gy, 0), max(gx, 0)
                            ys1, xs1 = min(gy + gh_c, gh), min(gx + gw_c, gw)
                            if ys1 > ys0 and xs1 > xs0:
                                a2[ys0:ys1, xs0:xs1] = alpha[ys0 - gy:ys1 - gy, xs0 - gx:xs1 - gx]
                            score -= (a2 & taken).sum() / max(a2.sum(), 1) * 20
                        if compose:
                            score += compose * composition((x0, y0, x1, y1), (cx, top, cw, ch), (W, H), mode)
                        cand = (score, si, Placement(int(cx), round(top), int(cw), round(top + ch) - round(top), int(ground), sd,
                                                     (x0, y0, x1, y1), mode, fl, score, int(base)))
                        found.append(cand)
                        if best is None or score > best[0]:
                            best = cand
    if best is None and head_limit < 0.3:
        # nothing with its face fully clear: allow a little more of its head behind him before moving it
        try:
            return plan(mask, sprites, size, mode, height_m, types, my_height, height, side, lift, offset, flip,
                        grid, fallback=fallback, options=options, avoid=avoid, compose=compose, head_limit=0.3,
                        shape=shape, camera=camera, name=name,
                        partner=partner, feet=feet)
        except EditError:
            pass
    if best is None:
        small = (height_m or 1.5) <= 0.9 and height is None
        # a small creature is never blown up to stand behind him: it goes on the floor or his shoulder or nowhere
        big = (height_m or 1.5) > 1.0 and height is None
        # and a big one is never shrunk to stand in front of him at his feet: it would cover him and lose its size
        how = behaviour(types or [], shape, name)
        if how == "flies":
            others = ("air", "sky", "shoulder") if small else ("air", "sky")
        elif how == "floats":
            others = ("float", "air")
        else:
            perch = ("shoulder",) if (height_m or 1.0) <= 0.6 or height is not None else ()
            others = (("ground",) + perch if small else ("behind", "beside") if big
                      else ("behind", "beside", "ground"))
            if "flying" in (types or []):
                others += ("air",)     # a winged walker (a dragon) can take off when there is no floor room
        for other in others:
            if fallback and other != mode:
                try:
                    return plan(mask, sprites, size, other, height_m, types, my_height, height, side, lift,
                                offset, flip, grid, fallback=False, options=options,
                                avoid=avoid, compose=compose, head_limit=head_limit, shape=shape, camera=camera, name=name,
                        partner=partner, feet=feet)
                except EditError:
                    pass
        raise EditError("no room for the creature in this photo; try another --place or a smaller --height")
    if options <= 1:
        return best[1], best[2]
    picked, seen = [], set()
    for sc, si, pl in sorted(found, key=lambda c: -c[0]):
        key = (si, pl.side, pl.flip)
        if key not in seen:
            seen.add(key)
            picked.append((si, pl))
        if len(picked) == options:
            break
    return picked


def place(mask, sprite_shape: tuple[int, int], size: tuple[int, int], height: float = 1.6, side: str = "auto",
          lift: float = 0.0, offset: float = 0.0, mode: str = "behind") -> Placement:
    """The placement for one sprite shape (kept for callers that need no pose search)."""
    _, np = _np()
    dummy = np.zeros((*sprite_shape, 4), np.uint8)
    dummy[..., 3] = 255
    return plan(mask, [dummy], size, mode=mode, height=height, side=side, lift=lift, offset=offset, flip=False)[1]


def _paste_alpha(canvas_shape, layer, x: int, y: int):
    """layer (RGBA) laid into an empty RGBA canvas of canvas_shape at x, y (clipped)."""
    _, np = _np()
    H, W = canvas_shape[:2]
    out = np.zeros((H, W, 4), np.float32)
    h, w = layer.shape[:2]
    ax0, ay0, ax1, ay1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if ax1 <= ax0 or ay1 <= ay0:
        return out
    out[ay0:ay1, ax0:ax1] = layer[ay0 - y:ay1 - y, ax0 - x:ax1 - x].astype(np.float32)
    return out


def _screen(base, colour, amount):
    """Screen blend: light added the way a glow adds, never past white. amount is H x W x 1 in 0..1."""
    _, np = _np()
    c = np.asarray(colour, np.float32) / 255
    b = base / 255
    return (1 - (1 - b) * (1 - c * amount)) * 255


def load_poses(character: str, pose: str | None = None, cache: Path = CACHE) -> tuple[list, list[str], dict]:
    """The character's pictures to choose from: for dex:NAME with no pose, several official poses; otherwise
    the one asked for. Returns (RGBA pictures, their pose names, real-size info)."""
    info = {"height_m": None, "types": [], "shape": None}
    if character.startswith("dex:"):
        parts = character[4:].split(":")
        n, nm = dex_number(parts[0], cache=cache)
        info = dex_info(n, cache)
        resting = (info.get("height_m") or 9) <= 0.9 and behaviour(info.get("types", []), info.get("shape"),
                                                                   info.get("name")) == "walks"
        poses = [pose or parts[1]] if (pose or len(parts) > 1) else list(RESTING_POSES if resting else AUTO_POSES)
        pics, names = [], []
        for ps in poses:
            try:
                pics.append(key_background(read_rgba(fetch_character(f"dex:{nm}:{ps}", cache))))
                names.append(ps)
            except EditError:
                if len(poses) == 1:
                    raise
        if not pics:
            raise EditError(f"could not download any pose of {nm}")
        return pics, names, info
    return [key_background(read_rgba(fetch_character(character, cache)))], ["as given"], info


def summon(photo: str, character: str, out: str, mask_path: str | None = None, height: float | None = None,
           side: str = "auto", lift: float = 0.0, offset: float = 0.0, detail: int | None = None,
           colours: int = 18, pixel: int | None = None, raw: bool = False, glow: str | None = None,
           finish: str = "pixel",
           glow_amount: float = 1.0, background: str = "keep",
           block: int | None = None, sparks: int = 22, flip: bool | None = None, seed: int = 5,
           mode: str = "auto", pose: str | None = None, my_height: float = 1.8, cache: Path = CACHE,
           choice: tuple | None = None, prepared: tuple | None = None, stage: str = "none", avoid=None,
           compose: float = 1.0, person_rgb=None, camera: float = 1.0, rim: float = 0.0) -> dict:
    """Make the picture; returns what was done (for the report and tests). `stage` calms the room so he and the
    creature lead (compose.STAGES). `avoid` is a creature already in the photo to keep clear of; `person_rgb` is
    the untouched photo to put him back from (when this photo already has a creature in it)."""
    cv2, np = _np()
    dest = Path(out)
    img = cv2.imread(str(photo), cv2.IMREAD_COLOR)
    if img is None:
        raise EditError(f"could not read the photo {photo}")
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    H, W = rgb.shape[:2]
    if prepared:
        mask = prepared[0]
    elif mask_path:
        m = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        if m is None:
            raise EditError(f"could not read the mask {mask_path}")
        mask = cv2.resize(m, (W, H)).astype(np.float32) / 255
    else:
        from .people import person_matte_raw
        mask = person_matte_raw(rgb)
    if not prepared:
        mask = cv2.GaussianBlur(np.clip((mask - 0.35) / 0.3, 0, 1).astype(np.float32), (0, 0), max(W / 900, 0.8))

    pics, names, info = prepared[1] if prepared else load_poses(character, pose, cache)
    shapes = [trim(a) for a in pics]
    if choice is None:
        pick, p = plan(mask, shapes, (W, H), mode=mode, height_m=info["height_m"], types=info["types"],
                       my_height=my_height, height=height, side=side, lift=lift, offset=offset, flip=flip,
                       avoid=avoid, compose=compose, shape=info.get("shape"), camera=camera,
                       name=info.get("name"))
    else:
        pick, p = choice
    # the same size of pixel on screen whatever the creature's size, so every edit has one pixel grid
    # a game sprite's grid: about 90 pixels across the short side, so a creature his size is some 60 pixels tall
    # like a handheld battle sprite (Michael, 29 Nov, with a Lucario sprite: "too fine ... almost lower res like
    # this"; the earlier "stretched" look was blurred edges, fixed by keeping them crisp, not by finer pixels)
    px = pixel or max(3, round(min(W, H) / 90))      # by the short side: a widened room keeps the grid
    rows = detail or max(12, round(p.h / px))
    if finish not in FINISHES:
        raise EditError(f"finish is one of {', '.join(FINISHES)}")
    if raw or finish == "vector":
        # the drawing as it is, drawn from the vector at full size and only ever scaled down: every eye and line
        # kept (Michael, 29 Nov, on coarse pixelation: "You've removed their eyeballs ... convert them to vectors
        # and then just scale them up from there")
        sprite, interp = shapes[pick], cv2.INTER_AREA
    elif finish == "sprite":
        # a real game sprite: hand-drawn pixels, each one blown up whole (nearest neighbour), so nothing is lost;
        # the pixel-art equivalent of scaling a vector
        sprite, interp = shapes[pick], cv2.INTER_NEAREST
        sprite = sprite.copy()
        sprite[..., 3] = np.where(sprite[..., 3] > 127, 255, 0).astype(np.uint8)
    else:
        sprite, interp = pixelize(pics[pick], rows, colours), cv2.INTER_NEAREST
    sprite = sprite[:, ::-1] if p.flip else sprite
    big = cv2.resize(sprite, (p.w, p.h), interpolation=interp)
    unit = max(1, round(p.h / sprite.shape[0]))    # one sprite pixel on screen
    gcol = hex_rgb(glow) if glow else key_colour(sprite)
    front = p.mode in FRONT_MODES

    # background
    if background == "keep":
        bg = rgb.astype(np.float32)
    elif background == "pixel":
        bg = pixelate(rgb, block or max(unit, 6)).astype(np.float32)
    elif background in SCENES:
        bg = scene(background, W, H, block or max(unit, 6), seed).astype(np.float32)
        # put the drawn ground line at his feet
        shift = p.ground - int(H * 0.78)
        if shift:
            bg = np.roll(bg, shift, axis=0)
            if shift > 0:
                bg[:shift] = bg[shift]
            else:
                bg[shift:] = bg[shift - 1]
    else:
        other = cv2.imread(str(background), cv2.IMREAD_COLOR)
        if other is None:
            raise EditError(f"background is one of {', '.join(BACKGROUNDS)} or an image file")
        other = cv2.cvtColor(other, cv2.COLOR_BGR2RGB)
        s = max(W / other.shape[1], H / other.shape[0])
        other = cv2.resize(other, (math.ceil(other.shape[1] * s), math.ceil(other.shape[0] * s)))
        oy, ox = (other.shape[0] - H) // 2, (other.shape[1] - W) // 2
        bg = other[oy:oy + H, ox:ox + W].astype(np.float32)
        if block:
            bg = pixelate(bg.astype(np.uint8), block).astype(np.float32)

    if stage != "none":
        from .compose import opposite_rgb, stage_room
        x0, y0, x1, y1 = p.person
        fx0, fy0 = min(x0, p.x), min(y0, p.y)
        fx1, fy1 = max(x1, p.x + p.w), max(y1, p.y + p.h)
        bg = stage_room(bg, mask, ((fx0 + fx1) / 2, (fy0 + fy1) / 2, fx1 - fx0, fy1 - fy0), stage,
                        opposite_rgb(gcol))
    lum = float((bg[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)).mean() / 255)
    layer = _paste_alpha((H, W), big, p.x, p.y)
    a = layer[..., 3:4] / 255
    cx, cy = p.x + p.w / 2, p.y + p.h * 0.45
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = glow_amount * min(1.0, 0.35 + p.h / (H * 0.6))     # a small creature lights less of the room

    # he stays clean: none of its glow, haze or sparks lands on him or just round his outline (Michael: the
    # blue blur "bleeding into" him took away from him)
    clear = cv2.GaussianBlur(cv2.dilate((mask > 0.3).astype(np.float32), np.ones((max(3, W // 60),) * 2, np.uint8)),
                             (0, 0), max(W / 150, 2))[..., None]
    # 1. coloured light from the creature on the room, falling off with distance
    d = np.sqrt(((xx - cx) / (p.w * 0.9)) ** 2 + ((yy - cy) / (p.h * 0.8)) ** 2)
    # a giant would wash the whole room in its colour: keep the spill a light touch (no saturation boost)
    spill = (np.exp(-d * d * 1.1) * 0.24 * g)[..., None] * (1 - clear)
    scene_lit = _screen(bg, gcol, spill)
    # 2. a pool of its light on the ground, and a soft contact shadow right under it
    gd = np.sqrt(((xx - cx) / (p.w * 0.5)) ** 2 + ((yy - p.base) / (p.h * 0.05 + 4)) ** 2)
    grounded = p.mode in ("behind", "beside", "ground")
    if grounded:
        shadow = np.exp(-gd ** 2 * 2.5)[..., None] * 0.45 * (1 - clear)
        scene_lit = scene_lit * (1 - shadow)
        scene_lit = _screen(scene_lit, gcol, (np.exp(-((gd - 1.0) ** 2) * 3) * 0.35 * g)[..., None] * (1 - clear))
    # 3. aura: the creature's shape grown and blurred, in its colour
    k = max(3, int(p.h * 0.03)) | 1
    halo = cv2.GaussianBlur(cv2.dilate(a[..., 0], np.ones((k, k), np.uint8)), (0, 0), p.h * 0.035)
    scene_lit = _screen(scene_lit, gcol, (np.clip(halo * 1.1, 0, 1) * 0.45 * g)[..., None] * (1 - clear))
    # 4. the creature itself, brought to the room's exposure and colour
    crgb = layer[..., :3]
    room = bg.reshape(-1, 3).mean(0)
    expo = max(0.72 + 0.42 * lum, 0.92)     # it gives off light: never sunk into a dark room
    crgb = crgb * expo
    crgb = crgb * 0.88 + (crgb.mean(-1, keepdims=True) * room / max(room.mean(), 1)) * 0.12
    crgb = _screen(crgb, gcol, np.full((H, W, 1), 0.10 * g, np.float32))
    out = scene_lit if front else scene_lit * (1 - a) + crgb * a
    # 5. pixel sparks round it
    rng = np.random.default_rng(seed)
    sz = max(unit, 4)
    for i in range(sparks):
        ang = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.35, 0.62)
        sx = int(cx + math.cos(ang) * p.w * r * 1.1)
        sy = int(cy + math.sin(ang) * p.h * r * 0.75)
        s = sz * int(rng.integers(1, 3))
        col = (255, 255, 255) if i % 3 == 0 else gcol
        if 0 <= sx < W - s and 0 <= sy < H - s and clear[sy, sx, 0] < 0.2:
            out[sy:sy + s, sx:sx + s] = _screen(out[sy:sy + s, sx:sx + s], col, np.full((s, s, 1), 0.9, np.float32))
            if s >= sz * 2:
                half = s // 2
                out[sy - half:sy, sx + half // 2:sx + half // 2 + half // 1] = col
    # 6. the person back on top, lit on the edge facing the creature
    person = (rgb if person_rgb is None else person_rgb).astype(np.float32)
    if background != "keep":
        # his feet need a shadow on the new ground
        x0, y0, x1, y1 = p.person
        fd = np.sqrt(((xx - (x0 + x1) / 2) / ((x1 - x0) * 0.6 + 1)) ** 2 + ((yy - p.ground) / (H * 0.012 + 2)) ** 2)
        out = out * (1 - (np.exp(-fd ** 2 * 2) * 0.5)[..., None])
    edge = np.clip(mask - cv2.erode(mask, np.ones((max(3, W // 120),) * 2, np.uint8)), 0, 1)
    edge = cv2.GaussianBlur(edge, (0, 0), max(W / 500, 1))
    toward = np.clip(1 - np.abs(xx - cx) / (W * 0.75), 0, 1)
    if rim > 0:
        # only when asked: a thin edge of its light on his side facing it
        person = _screen(person, gcol, (edge * toward * 0.85 * g * rim)[..., None])
    # a firm edge, so the room behind him (and its glow) doesn't show through a soft halo round him
    m3 = np.clip((mask - 0.15) / 0.6, 0, 1)[..., None]
    out = out * (1 - m3) + person * m3
    if front:
        # on his shoulder or at his feet: drawn over him, with a soft shadow where it touches him
        sh_a = cv2.GaussianBlur(a[..., 0], (0, 0), max(p.h * 0.04, 2))
        sh_a = np.roll(sh_a, (int(p.h * 0.03), int(p.w * 0.04)), axis=(0, 1))
        out = out * (1 - (sh_a * 0.35)[..., None])
        out = out * (1 - a) + crgb * a
    result = cv2.cvtColor(out.clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), result, jpeg_params())
    return {"out": str(dest), "side": p.side, "mode": p.mode, "pose": names[pick], "flip": p.flip,
            "height_m": info["height_m"], "box": [p.x, p.y, p.w, p.h], "ground": p.ground,
            "glow": "#%02x%02x%02x" % gcol, "pixel": unit, "sprite": [int(sprite.shape[1]), int(sprite.shape[0])],
            "background": background, "person": list(p.person), "stage": stage,
            "_placement": p, "_alpha": sprite[..., 3] > 0}


def summon_options(photo: str, character: str, out_dir: str, count: int = 3, **kw) -> list[dict]:
    """`count` different takes (pose, side, mirror) of the same creature on the same photo, best first, written
    as OUT_DIR/<photo>-<creature>-1.jpg and so on, so he can pick the one that makes sense."""
    cv2, np = _np()
    from .people import person_matte_raw
    rgb = cv2.cvtColor(cv2.imread(str(photo), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    H, W = rgb.shape[:2]
    if kw.get("mask_path"):
        mask = cv2.resize(cv2.imread(str(kw["mask_path"]), cv2.IMREAD_GRAYSCALE), (W, H)).astype(np.float32) / 255
    else:
        mask = person_matte_raw(rgb)
    mask = cv2.GaussianBlur(np.clip((mask - 0.35) / 0.3, 0, 1).astype(np.float32), (0, 0), max(W / 900, 0.8))
    poses = load_poses(character, kw.get("pose"), kw.get("cache", CACHE))
    shapes = [trim(a) for a in poses[0]]
    info = poses[2]
    takes = plan(mask, shapes, (W, H), mode=kw.get("mode", "auto"), height_m=info["height_m"], types=info["types"],
                 my_height=kw.get("my_height", 1.8), height=kw.get("height"), side=kw.get("side", "auto"),
                 lift=kw.get("lift", 0.0), offset=kw.get("offset", 0.0), flip=kw.get("flip"), options=count,
                 shape=info.get("shape"), camera=kw.get("camera", 1.0), name=info.get("name"))
    name = character.split("/")[-1].replace("dex:", "").replace(":", "-").rsplit(".", 1)[0]
    results = []
    for i, take in enumerate(takes, 1):
        out = Path(out_dir) / f"{Path(photo).stem}-{name}-{i}.jpg"
        results.append(summon(photo, character, str(out), choice=take, prepared=(mask, poses), **kw))
    return results



def summon_group(photo: str, characters: list[str], out: str, stage: str = "pop", **kw) -> list[dict]:
    """Two or three creatures with him in one photo, composed as a group: the biggest first, then each next one
    on the other side of him and clear of the ones already there (a triangle of heads, like a family with pets).
    Returns each creature's report; the last one's `out` is the picture."""
    cv2, np = _np()
    from .people import person_matte_raw
    rgb = cv2.cvtColor(cv2.imread(str(photo), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    H, W = rgb.shape[:2]
    if kw.get("mask_path"):
        mask = cv2.resize(cv2.imread(str(kw.pop("mask_path")), cv2.IMREAD_GRAYSCALE), (W, H)).astype(np.float32) / 255
    else:
        mask = person_matte_raw(rgb)
    mask = cv2.GaussianBlur(np.clip((mask - 0.35) / 0.3, 0, 1).astype(np.float32), (0, 0), max(W / 900, 0.8))
    cache = kw.get("cache", CACHE)
    loaded = [(c, load_poses(c, None, cache)) for c in characters]
    loaded.sort(key=lambda t: -(t[1][2].get("height_m") or 1.5))      # biggest first: it anchors the picture
    dest = Path(out)
    tmp = dest.with_name(dest.stem + ".part" + dest.suffix)
    current, taken, results, used_sides = str(photo), None, [], []
    for i, (c, poses) in enumerate(loaded):
        last = i == len(loaded) - 1
        side = kw.get("side", "auto")
        if used_sides and side == "auto":
            side = "left" if used_sides[-1] == "right" else "right"
        target = dest if last else tmp.with_name(f"{tmp.stem}{i}{tmp.suffix}")
        args = {k: v for k, v in kw.items() if k not in ("side", "cache")}
        try:
            r = summon(current, c, str(target), prepared=(mask, poses), stage=stage if i == 0 else "none",
                       avoid=taken, person_rgb=rgb, side=side, cache=cache, **args)
        except EditError:
            r = summon(current, c, str(target), prepared=(mask, poses), stage=stage if i == 0 else "none",
                       avoid=taken, person_rgb=rgb, cache=cache, **args)
        from .compose import creature_mask
        cm = creature_mask((H, W), r["_placement"], r["_alpha"])
        taken = cm if taken is None else np.maximum(taken, cm)
        used_sides.append(r["side"])
        results.append(r)
        current = str(target)
    for i in range(len(loaded) - 1):
        tmp.with_name(f"{tmp.stem}{i}{tmp.suffix}").unlink(missing_ok=True)
    return results


def widen_room(rgb, mask, add: int, side: str | None = None):
    """More of the room beside him, for a partner his size where the photo is framed tight on him. The wall and
    floor are carried on from the strip of the photo between him and that edge, reflected back and forth (a
    reflection keeps the stripes, floor line and light continuous at the seam), and fall off a little in
    brightness outward like the room's own light. `side` left or right; by default the edge whose strip is
    plainest (fewest hard edges: a logo or a doorway repeated would give it away). Returns (wider picture, its
    person mask, the side)."""
    cv2, np = _np()
    H, W = rgb.shape[:2]
    x0, _, x1, _ = person_box(mask)
    # the strip used: clear of his arm's edge and of the frame's own last pixels (lens shading, a bright line)
    trim_edge = max(4, W // 200)
    gap = {"left": max(int(x0 - W * 0.03), 8 + trim_edge), "right": max(int(W - x1 - W * 0.03), 8 + trim_edge)}
    if side is None:
        # a logo or sign has horizontal strokes; a striped wall, a plain wall or a door edge mostly doesn't
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
        flat = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)) > 40
        busy = {"left": flat[:, :gap["left"]].mean(), "right": flat[:, W - gap["right"]:].mean()}
        side = min(busy, key=lambda k: busy[k])
    band = (rgb[:, trim_edge:gap["left"]] if side == "left"
            else rgb[:, W - gap["right"]:W - trim_edge][:, ::-1])
    # outward from the seam: the strip mirrored, then as it is, then mirrored...
    cols, flip = [], True
    while sum(c.shape[1] for c in cols) < add:
        cols.append(band[:, ::-1] if flip else band)
        flip = not flip
    ext = np.concatenate(cols, axis=1)[:, :add].astype(np.float32)   # ext[:, 0] sits next to the seam
    fall = np.linspace(1.0, 0.82, add, dtype=np.float32)[None, :, None]
    ext = (ext * fall).clip(0, 255).astype(np.uint8)
    if side == "left":
        wide = np.concatenate([ext[:, ::-1], rgb], axis=1)
        wmask = np.concatenate([np.zeros((H, add), mask.dtype), mask], axis=1)
    else:
        wide = np.concatenate([rgb, ext], axis=1)
        wmask = np.concatenate([mask, np.zeros((H, add), mask.dtype)], axis=1)
    return np.ascontiguousarray(wide), wmask, side


def blow_up(sprite, height: int = 640):
    """A small game sprite blown up by a whole number with hard edges (each pixel a block), so placement works
    on it like on a big drawing and its pixels stay square."""
    cv2, np = _np()
    k = max(1, height // max(sprite.shape[0], 1))
    return cv2.resize(sprite, (sprite.shape[1] * k, sprite.shape[0] * k), interpolation=cv2.INTER_NEAREST)


def _first_pose(name: str, poses, cache: Path) -> list[str]:
    """The first of `poses` this creature has (downloading it), as a one-item list, or an empty list."""
    for ps in poses:
        try:
            fetch_character(f"dex:{name}:{ps}", cache)
            return [ps]
        except EditError:
            continue
    return []


def summon_partner(photo: str, out_dir: str, count: int = 3, kind: str | None = None, theme: str | None = None,
                   look: str | None = "neon",
                   stage: str = "pop", camera: float = 1.0, cache: Path = CACHE, mask_path: str | None = None,
                   room: str | float = "auto", finish: str = "sprite", **kw) -> tuple[object, list[dict]]:
    """Creatures that complement his pose (posematch): reads his pose, tries each matching creature and pose,
    places it as his posing partner (mirrored, echoing, facing him, or where he points), and finishes the whole
    picture in his look with the depth matte (him and the creature lead, the room calms). Writes `count` takes,
    best first. `room`: when he fills the frame and no partner his size fits ("auto"), or always (a share of the
    width, such as 0.4), the room is carried on beside him (`widen_room`) and the picture comes out wider, up to
    square. Returns (his pose, the takes' reports)."""
    cv2, np = _np()
    widened = kw.pop("_widened", False)
    from .compose import creature_mask
    from .posematch import PARTNERS, THEMES, read_pose, silhouette_match
    from .people import person_matte_raw
    rgb = cv2.cvtColor(cv2.imread(str(photo), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    H, W = rgb.shape[:2]
    if mask_path:
        raw = cv2.resize(cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE), (W, H)).astype(np.float32) / 255
    else:
        raw = person_matte_raw(rgb)
    mask = cv2.GaussianBlur(np.clip((raw - 0.35) / 0.3, 0, 1).astype(np.float32), (0, 0), max(W / 900, 0.8))
    pose = read_pose(rgb, kind)
    x0, y0, x1, y1 = person_box(mask)
    centre = (x0 + x1) / 2
    open_side = "right" if (W - x1) >= x0 else "left"
    tried = []
    if theme and theme not in THEMES:
        raise EditError(f"theme is one of {', '.join(THEMES)}")
    from .composition import WANTS, check as composition_check, gaze as sprite_gaze, gaze_table, rank_gaze, want_flip
    table = gaze_table()
    feet_seen = bool(pose.feet and pose.feet[1])
    his_h = None
    try:
        his_h = (shoulder_line(mask, (x0, y0, x1, y1))[0] - y0) / 0.24     # his whole height, feet in shot or not
    except Exception:
        pass
    jobs = []
    for name, ps, relation in (THEMES[theme] if theme else PARTNERS[pose.kind]):
        if finish == "sprite":
            # every era's sprite it has, those whose eyes suit its part first (composition.rank_gaze)
            have = [p2 for p2 in SPRITE_POSES if _first_pose(name, (p2,), cache)]
            jobs += [(name, p2, relation) for p2 in rank_gaze(name, have, relation, table)[:3]]
        else:
            jobs.append((name, ps, relation))
    for name, ps, relation in jobs:
        try:
            if finish == "vector" and ps == "art":
                ps = next(iter(_first_pose(name, ("dream",), cache)), ps)
            pics, names, info = load_poses(f"dex:{name}", ps, cache)
            if finish == "sprite":
                pics = [blow_up(a) for a in pics]
        except EditError:
            continue
        spr = trim(pics[0])
        alpha = spr[..., 3] > 0
        if relation == "point-to" and pose.points:
            side = pose.points
        elif relation == "back":
            side = open_side
        else:
            side = open_side
        # which way it faces: a mirror image of him, the same way as him, toward him, or where he points
        lean = _facing(alpha)
        if relation == "mirror":
            match = {f: silhouette_match(alpha[:, ::-1] if f else alpha, mask, mirror=True) for f in (False, True)}
            fl = max(match, key=match.get)
        elif relation == "echo" and pose.facing in ("left", "right"):
            want = 1 if pose.facing == "right" else -1
            fl = lean * want < 0
            match = {fl: silhouette_match(alpha[:, ::-1] if fl else alpha, mask, mirror=False)}
        elif relation == "point-to":
            want = 1 if side == "right" else -1           # facing out, where he points
            fl = lean * want < 0
            match = {fl: silhouette_match(alpha[:, ::-1] if fl else alpha, mask, mirror=False)}
        else:                                              # face him (or square on)
            want = -1 if side == "right" else 1
            fl = lean * want < 0
            match = {fl: silhouette_match(alpha[:, ::-1] if fl else alpha, mask, mirror=True)}
        # its eyes decide the mirroring where they can: looking at him (or where he points), never past him
        g = sprite_gaze(name, ps, table) if finish == "sprite" else None
        if WANTS.get(relation) in ("him", "out"):
            toward = side if relation == "point-to" else ("left" if side == "right" else "right")
            f2 = want_flip(g, toward)
            if f2 is not None and f2 != fl:
                fl = f2
                match = {fl: silhouette_match(alpha[:, ::-1] if fl else alpha, mask, mirror=relation != "point-to")}
        real = info.get("height_m") or 1.5
        # a posing partner reads best near his size (the couples rule: heads close, a little apart in height)
        small = real < 1.0
        # its real height against his, never blown up past it (round 11: "some of the pokemon are huge!"); the
        # composition check's not_huge then steps a bulky one down a size
        rel = (min(max(real / 1.8, 0.5), 1.0) if relation in ("mirror", "echo", "back", "face-him") and not small
               else None)
        mode = "ground" if small else "beside"     # a small one stays its size, at his feet
        if small and not (pose.feet and pose.feet[1]):
            # a small one belongs on the floor at his feet; with his feet out of the picture there is no floor to
            # stand it on, and perched by his shoulder it reads as floating (Michael on the Pikachus: they "dont
            # make sense depth wise and location wise where they are standing")
            continue
        # its size: as near his as fits, then a step smaller; every placement that fits is checked and the
        # composition check (not the first fit) decides between them, so a big one isn't kept by covering him
        tries = [(mode, rel)]
        if not small:
            base = rel or 1.0
            tries += [("beside", base * 0.85), ("beside", base * 0.72), ("behind", None), ("behind", base * 0.65),
                      ("beside", base * 0.6), ("beside", base * 0.5)]
        found = 0
        for m2, r2 in tries:
            try:
                choice = plan(mask, [spr], (W, H), mode=m2, height_m=real, types=info["types"], height=r2,
                              side=side, flip=fl, shape=info.get("shape"), camera=camera, name=info.get("name"),
                              fallback=False, partner=True, feet=pose.feet)
            except EditError:
                continue
            score = match[fl] * 4 + choice[1].score * 0.3 - found * 0.2     # its own size first, other things equal
            report = composition_check((H, W), mask, (x0, y0, x1, y1), choice[1], alpha, relation=relation,
                                       gaze_as_drawn=g, feet_seen=feet_seen, small=small, his_height_px=his_h)
            tried.append((score, name, ps, relation, match[fl], choice, (pics, [ps], info), report))
            found += 1
            if not report["fails"] or found >= 3:
                break
    # takes that break a composition rule go last, however well their outline matches
    tried.sort(key=lambda t: (len(t[7]["fails"]), -t[0]))
    picked, seen = [], set()
    for t in tried:
        if t[1] not in seen:
            seen.add(t[1])
            picked.append(t)
        if len(picked) == count:
            break
    # no partner, or none that passes the composition check: carry the room on beside him and try again there
    # (with room "auto", any failing take also gets a second try in the wider room; each creature keeps whichever
    # of its two takes passes more checks)
    failing = bool(picked) and (any(t[7]["fails"] for t in picked) or len(picked) < count) and room == "auto" \
        and not widened
    second = None
    if not picked or failing or (room not in ("auto", None, 0) and not widened):
        if (room in (None, 0) or widened) and not picked:
            raise EditError(f"no partner fits beside you in this photo ({pose.line()})")
        share = 0.0 if room == "auto" else float(room)
        # room "auto": half the width again (or to square for a tall photo), then a whole width again
        adds = [int(W * share)] if share else [max(H - W, int(W * 0.5)), W]
        results, pose2 = None, None
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for add in adds:
            wide, wmask, wside = widen_room(rgb, np.clip((raw - 0.35) / 0.3, 0, 1), add)
            wide_path = out_dir / f"{Path(photo).stem}.room.png"
            cv2.imwrite(str(wide_path), cv2.cvtColor(wide, cv2.COLOR_RGB2BGR))
            wmask_path = out_dir / f"{Path(photo).stem}.room-mask.png"
            cv2.imwrite(str(wmask_path), (wmask * 255).astype(np.uint8))
            try:
                pose2, results = summon_partner(str(wide_path), str(out_dir), count, kind, theme, look, stage,
                                                camera, cache, str(wmask_path), room=None, _widened=True,
                                                finish=finish, **kw)
            except EditError:
                results = None
            finally:
                wide_path.unlink(missing_ok=True)
                wmask_path.unlink(missing_ok=True)
            if results and not all(r["composition"]["fails"] for r in results):
                break
        if results is None:
            if not picked:
                raise EditError(f"no partner fits beside you in this photo ({pose.line()})")
            results = []
        for r in results:
            r["room"] = f"room carried on {add}px to the {wside}"
        if not failing:
            return pose2, results
        second = results
        picked = [t for t in picked if not any(r["out"].split("-")[-2] == t[1] and
                                               len(r["composition"]["fails"]) < len(t[7]["fails"]) for r in results)]
    results = []
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, (score, name, ps, relation, match, choice, poses, report) in enumerate(picked, 1):
        out = out_dir / (f"{Path(photo).stem.replace('.room', '')}-{name}-{ps}" + (".room" if widened else "") + ".jpg")
        flat = out.with_suffix(".flat.png") if look else out     # lossless until the last step: hard pixel edges
        # a posing partner stands in the room's own light: a faint glow only, so neither its light on him nor a
        # dark ring where the glow is kept off him shows (Michael: "the glow behind them is affecting me")
        kw.setdefault("glow_amount", 0.3)
        r = summon(photo, f"dex:{name}", str(flat), choice=choice, prepared=(mask, poses), stage=stage, finish=finish,
                   camera=camera, cache=cache, **kw)
        if look:
            from .signature import grade_image, save_gray
            both = np.maximum(np.clip((raw - 0.35) / 0.3, 0, 1), creature_mask((H, W), r["_placement"], r["_alpha"]))
            matte = save_gray(both, out.with_suffix(".matte.png"))
            p = r["_placement"]
            at = ((min(x0, p.x) + max(x1, p.x + p.w)) / 2 / W, (y0 + (y1 - y0) * 0.35) / H)
            grade_image(flat, out, look, width=W - W % 2, at=at, matte=matte)
            flat.unlink(missing_ok=True)
            Path(matte).unlink(missing_ok=True)
        r.update(out=str(out), relation=relation, match=round(match, 3), his_pose=pose.kind, look=look, theme=theme,
                 composition=report)
        from .composition import save as save_composition
        save_composition(report, out, {"photo": str(photo), "creature": name, "pose": ps, "finish": finish,
                                       "relation": relation, "theme": theme, "his_pose": pose.kind,
                                       "side": r["side"], "flip": r["flip"], "look": look})
        results.append(r)
    if second:
        kept = {r["out"].split("-")[-2] for r in results}
        for r in second:
            if r["out"].split("-")[-2] in kept:
                Path(r["out"]).unlink(missing_ok=True)
                Path(r["out"]).with_suffix(".json").unlink(missing_ok=True)
            else:
                results.append(r)
        results.sort(key=lambda r: len(r["composition"]["fails"]))
        results = results[:count]
    return pose, results

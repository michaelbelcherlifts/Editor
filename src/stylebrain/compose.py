"""Composition for creature photos: which creature suits a photo (colour), where it reads best in the frame
(balance, thirds, two heads on a diagonal), and staging the room so he and the creature stand out.

The rules come from portrait, couples and pet-photo guides and colour-harmony guides; they are written out with
their sources in docs/creature-photos.md. In short:
- colour: one colour leads and its opposite (or near opposite, like teal and orange) is the small accent; a
  creature whose main colour sits opposite the room's colour pops, one in the room's own colour blends in.
- balance: a smaller second subject balances the main one across the frame; the two heads at different heights
  (a diagonal) read better than two heads side by side; leave space, don't crowd the frame edges.
- staging: a room brighter or busier than the subject competes with him, so darken and calm it toward the edges.
"""

from __future__ import annotations

import math
from pathlib import Path

from .edl import EditError

# Popular real creatures to choose among when none is named: a range of sizes, colours and kinds.
POOL = ("pikachu charizard mewtwo mew gengar lucario rayquaza lugia ho-oh gyarados dragonite snorlax blastoise "
        "venusaur greninja garchomp tyranitar machamp arcanine umbreon espeon sylveon eevee jolteon flareon vaporeon "
        "groudon kyogre dialga palkia giratina-altered zekrom reshiram darkrai zapdos moltres articuno scizor "
        "metagross salamence absol blaziken sceptile infernape haxorus hydreigon volcarona mimikyu-disguised "
        "incineroar decidueye zacian gardevoir alakazam golem onix steelix lapras suicune squirtle piplup froakie riolu "
        "totodile mudkip sobble marill oshawott gible charmander bulbasaur togepi psyduck gastly").split()


def _np():
    try:
        import cv2
        import numpy as np
    except ImportError as e:  # pragma: no cover
        raise EditError("needs opencv-python and numpy (pip install -e '.[people]')") from e
    return cv2, np


# ---- colour ----------------------------------------------------------------------------------------

def palette(rgba, k: int = 5) -> list[dict]:
    """The character's main colours, biggest share first: [{rgb, share, hue (0-360), sat, val}]. Dark outline and
    shading pixels are left out so the body colour wins, not the line work."""
    cv2, np = _np()
    on = rgba[..., 3] > 127
    rgb = rgba[..., :3][on].reshape(-1, 3)
    if len(rgb) < 10:
        return [{"rgb": (200, 190, 255), "share": 1.0, "hue": 250.0, "sat": 0.25, "val": 1.0}]
    hsv = cv2.cvtColor(rgb.reshape(-1, 1, 3), cv2.COLOR_RGB2HSV_FULL).reshape(-1, 3).astype(np.float32)
    keep = hsv[:, 2] > 45                              # not the outline
    pts = rgb[keep] if keep.sum() > 30 else rgb
    if len(pts) > 20000:
        pts = pts[np.random.default_rng(0).choice(len(pts), 20000, replace=False)]
    k = max(1, min(k, len(pts)))
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _, labels, centres = cv2.kmeans(pts.astype(np.float32), k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    out = []
    for i in np.argsort(-counts):
        c = np.clip(centres[i], 0, 255).astype(np.uint8)
        h, s, v = cv2.cvtColor(c.reshape(1, 1, 3), cv2.COLOR_RGB2HSV_FULL)[0, 0]
        out.append({"rgb": tuple(int(x) for x in c), "share": float(counts[i] / counts.sum()),
                    "hue": float(h) * 360 / 256, "sat": float(s) / 255, "val": float(v) / 255})
    return out


def body_colour(rgba) -> dict:
    """The colour the creature reads as: the hue that covers most of it, adding up its light and dark shades (a
    white or cream belly only wins when nothing else is coloured)."""
    pal = palette(rgba, 6)
    coloured = [c for c in pal if c["sat"] > 0.22 and c["val"] > 0.2]
    if not coloured:
        return pal[0]
    groups: dict[int, list] = {}
    for c in coloured:
        key = next((k for k in groups if hue_gap(k, c["hue"]) < 25), c["hue"])
        groups.setdefault(key, []).append(c)
    best = max(groups.values(), key=lambda g: sum(c["share"] for c in g))
    total = sum(c["share"] for c in best)
    if total < pal[0]["share"] * 0.45:
        return pal[0]
    lead = max(best, key=lambda c: c["share"])
    return {**lead, "share": total}


def glow_from(colour: dict) -> tuple[int, int, int]:
    """A bright light colour of the same hue (a grey creature gives a pale cool light)."""
    cv2, np = _np()
    if colour["sat"] < 0.18:
        return (205, 215, 255)
    h = int(colour["hue"] / 360 * 256) % 256
    c = cv2.cvtColor(np.array([[[h, 190, 255]]], np.uint8), cv2.COLOR_HSV2RGB_FULL)[0, 0]
    return int(c[0]), int(c[1]), int(c[2])


def _hue_stats(rgb_pixels):
    """Mean hue (circular, saturation weighted), saturation and brightness of a set of RGB pixels."""
    cv2, np = _np()
    if len(rgb_pixels) == 0:
        return {"hue": 0.0, "sat": 0.0, "val": 0.5}
    hsv = cv2.cvtColor(rgb_pixels.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2HSV_FULL).reshape(-1, 3)
    hsv = hsv.astype(np.float32)
    ang = hsv[:, 0] / 256 * 2 * math.pi
    wt = hsv[:, 1] / 255 * (hsv[:, 2] / 255)
    x, y = (np.cos(ang) * wt).sum(), (np.sin(ang) * wt).sum()
    hue = (math.degrees(math.atan2(y, x)) + 360) % 360
    return {"hue": float(hue), "sat": float(np.median(hsv[:, 1]) / 255), "val": float(np.median(hsv[:, 2]) / 255),
            "cast": float(math.hypot(x, y) / max(wt.sum(), 1e-6))}   # 1 = all one hue, 0 = no lead colour


def photo_colours(rgb, mask) -> dict:
    """The room's colour (everything that isn't him) and his own (below his head: clothes or skin)."""
    _, np = _np()
    small = rgb[::4, ::4]
    m = mask[::4, ::4]
    room = _hue_stats(small[m < 0.2])
    him = _hue_stats(small[m > 0.8])
    return {"room": room, "him": him}


def hue_gap(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def harmony(creature: dict, room: dict, him: dict | None = None) -> tuple[float, str]:
    """How well the creature's colour sits in this room, 0 to 1, with the reason in words.
    Opposite the room's colour (or teal against orange) pops; the room's own colour blends in; a quarter turn
    round the wheel tends to clash. A grey room lets any strong colour stand out."""
    cs = creature["sat"]
    if cs < 0.18:
        # a black, white or grey creature: stands out by brightness, not colour
        contrast = abs(creature["val"] - room["val"])
        return 0.3 + 0.3 * min(contrast * 2, 1), "no strong colour; stands out by light against dark"
    if room["val"] < 0.15 and him and him["sat"] > 0.2:
        # a dark room has no colour to play against: its light is the creature's own, so pair it against him
        # (his skin is warm, so a cool creature: the teal and orange of film posters)
        gap = hue_gap(creature["hue"], him["hue"])
        if gap >= 140:
            s, why = 0.9 + min(gap - 140, 40) / 40 * 0.1, "dark room: opposite his warm skin (teal against orange), it pops"
        elif gap >= 100:
            s, why = 0.75, "dark room: a cool colour beside his warm skin"
        elif gap <= 25:
            s, why = 0.45, "dark room: the same warm colour as his skin, blends with him"
        else:
            s, why = 0.6, "dark room: its light carries it"
        return max(0.0, min(1.0, s + 0.1 * min(cs / 0.6, 1) - 0.05)), why
    lead = room.get("cast", 1.0) * min(room["sat"] * 3, 1)    # how strongly the room has one colour
    if lead < 0.12:
        return 0.75 + 0.2 * min(cs * 1.5, 1), "the room is neutral, so a strong colour stands out"
    gap = hue_gap(creature["hue"], room["hue"])
    if gap >= 150:
        s, why = 0.9 + (gap - 150) / 30 * 0.1, "opposite the room's colour: it pops"
    elif gap >= 120:
        s, why = 0.85, "near opposite the room (like teal and orange)"
    elif gap <= 30:
        s, why = 0.55, "the room's own colour: calm, blends in"
    else:
        s, why = 0.35 + (gap - 30) / 90 * 0.25, "a quarter turn from the room's colour: may clash"
    s = s * (0.6 + 0.4 * lead) + (1 - lead) * 0.35 * 0.4
    s += 0.1 * min(cs / 0.6, 1) - 0.05     # a stronger colour carries the contrast further
    if him and him["sat"] > 0.3 and hue_gap(creature["hue"], him["hue"]) < 20:
        s -= 0.1
        why += "; close to his own colour"
    return max(0.0, min(1.0, s)), why


def creature_colours(names=POOL, cache=None) -> dict:
    """Body colour, real height and kinds of each named creature (downloads their art once)."""
    from . import summon as sm
    cache = cache or sm.CACHE
    out = {}
    for nm in names:
        try:
            n, name = sm.dex_number(nm, cache=cache)
            info = sm.dex_info(n, cache)
            rgba = sm.key_background(sm.read_rgba(sm.fetch_character(f"dex:{name}:art", cache)))
        except EditError:
            continue
        out[name] = {"n": n, "height_m": info.get("height_m"), "types": info.get("types", []),
                     "body": body_colour(rgba)}
    return out


def rank_creatures(rgb, mask, pool: dict, count: int = 5, close: bool | None = None) -> list[dict]:
    """The creatures from `pool` (as creature_colours gives) that suit this photo best, by colour and by whether
    their size has room to read in this framing."""
    _, np = _np()
    cols = photo_colours(rgb, mask)
    H = rgb.shape[0]
    ys = np.nonzero(mask.max(1) > 0.5)[0]
    if close is None:
        close = len(ys) > 0 and ys.max() >= H - 3
    ranked = []
    for name, c in pool.items():
        s, why = harmony(c["body"], cols["room"], cols["him"])
        hm = c.get("height_m") or 1.5
        if close and 0.6 < hm < 1.3:
            s -= 0.15       # waist-high: in a close shot only its head would show
        ranked.append({"name": name, "score": round(s, 3), "why": why, "colour": "#%02x%02x%02x" % c["body"]["rgb"],
                       "height_m": hm, "types": c.get("types", [])})
    ranked.sort(key=lambda r: -r["score"])
    return ranked[:count]


# ---- composition ------------------------------------------------------------------------------------

def composition(person: tuple[int, int, int, int], box: tuple[float, float, float, float], size: tuple[int, int],
                mode: str, his_head_y: float | None = None) -> float:
    """A score (higher is better, about -3..+1) for where the creature sits relative to him in the frame:
    visual balance across the middle, its head at a different height from his (a diagonal, like the couples and
    pet poses), its head near a line of thirds, and breathing room from the frame edges."""
    W, H = size
    x0, y0, x1, y1 = person
    cx, cy, cw, ch = box
    s = 0.0
    # balance: the frame's weight (area, him counted a little heavier as the main subject) near the middle
    wa = (x1 - x0) * (y1 - y0) * 1.3
    wb = cw * min(ch, H - cy)
    mid = ((x0 + x1) / 2 * wa + (cx + cw / 2) * wb) / max(wa + wb, 1)
    s -= abs(mid - W / 2) / W * 3
    # the two heads: on a diagonal, not level and not stacked
    head = cy + ch * 0.15
    mine = his_head_y if his_head_y is not None else y0 + (y1 - y0) * 0.07
    dy = abs(head - mine) / H
    if mode not in ("shoulder",):
        s += min(dy, 0.15) / 0.15 * 0.4 if dy > 0.04 else -0.3
    # its head near a third line (up or down)
    s -= min(abs(head - H / 3), abs(head - H * 2 / 3)) / H * 1.2 if mode in ("behind", "sky", "beside") else 0
    # room to breathe at the sides unless the frame cuts it on purpose
    gap = min(cx, W - (cx + cw)) / W
    if 0 <= gap < 0.03:
        s -= (0.03 - gap) * 15
    return s


# ---- staging the room -------------------------------------------------------------------------------

STAGES = ("none", "pop", "dusk", "tint")


def stage_room(bg, mask, focus: tuple[float, float, float, float], stage: str = "pop", tint_rgb=None):
    """The room (not him) calmed so he and the creature lead: `pop` darkens toward the edges and takes a little
    colour out; `dusk` darker still, for the glow to carry; `tint` also leans the room's colour a little toward
    `tint_rgb` (the opposite of the creature, so the creature stands out). Never adds saturation."""
    cv2, np = _np()
    if stage == "none":
        return bg
    if stage not in STAGES:
        raise EditError(f"stage is one of {', '.join(STAGES)}")
    H, W = bg.shape[:2]
    fx, fy, fw, fh = focus
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - fx) / (fw * 0.75 + W * 0.25)) ** 2 + ((yy - fy) / (fh * 0.7 + H * 0.2)) ** 2)
    burn = {"pop": 0.32, "dusk": 0.55, "tint": 0.32}[stage]
    dim = {"pop": 0.9, "dusk": 0.68, "tint": 0.9}[stage]
    falloff = np.clip((d - 0.6) / 1.2, 0, 1) ** 1.4
    lum = bg @ np.array([0.299, 0.587, 0.114], np.float32)
    desat = {"pop": 0.18, "dusk": 0.3, "tint": 0.25}[stage]
    out = bg * (1 - desat) + lum[..., None] * desat
    if stage == "tint" and tint_rgb is not None:
        t = np.asarray(tint_rgb, np.float32)
        tinted = lum[..., None] * (t / max(t.mean(), 1))
        out = out * 0.88 + tinted * 0.12
    out = out * dim * (1 - falloff * burn)[..., None]
    return out.clip(0, 255)


def opposite_rgb(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """The hue opposite on the screen wheel, kept muted."""
    cv2, np = _np()
    h, s, v = cv2.cvtColor(np.array([[rgb]], np.uint8), cv2.COLOR_RGB2HSV_FULL)[0, 0]
    c = cv2.cvtColor(np.array([[[(int(h) + 128) % 256, 110, 200]]], np.uint8), cv2.COLOR_HSV2RGB_FULL)[0, 0]
    return int(c[0]), int(c[1]), int(c[2])


def creature_mask(shape, placement, sprite_alpha):
    """The creature's own silhouette in the photo (for a second creature to keep clear of it)."""
    cv2, np = _np()
    H, W = shape
    p = placement
    a = cv2.resize(sprite_alpha.astype(np.uint8) * 255, (p.w, p.h), interpolation=cv2.INTER_NEAREST)
    out = np.zeros((H, W), np.float32)
    ax0, ay0, ax1, ay1 = max(p.x, 0), max(p.y, 0), min(p.x + p.w, W), min(p.y + p.h, H)
    if ax1 > ax0 and ay1 > ay0:
        out[ay0:ay1, ax0:ax1] = a[ay0 - p.y:ay1 - p.y, ax0 - p.x:ax1 - p.x] / 255
    return out


def save_pool(pool: dict, path: Path):
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(pool, indent=1, default=str))

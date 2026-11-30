"""PS2-style story cutscenes: a true story retold as a low-poly 3D animation.

The look is made the way the consoles made it, not by an AI model: blocky
characters (faceted, ~370 flat-shaded triangles) with 64 px face and clothing textures, per-vertex light, fog, 15-bit colour with
dither, a small frame scaled up with nearest filtering, and scanlines
(`ps2_engine.js`). It runs free and offline in the headless browser that
`render.py` already uses. Free local AI video was tried on paper and ruled out
(minutes to hours per second of video on his Mac, and characters fall apart).

A scene is JSON (see `library/ps2/*.json`):

- `duration`, `internal` ([w, h], the console resolution; 256x192 by default)
- `cast`: characters (`id`, `name`, `build`, `height`, `skin`, `hair`, `shirt`,
  `pants`, `shoes`, `sleeves`, `cap`, `beard`, `glasses`, `chain`, `logo`), each
  with `path` keyframes (`t`, `at`, `face` degrees), `acts` (`t`, `do`, `expr`)
  and an optional `show` [start, end]
- `props`: boxes and cylinders (`size`, `at`, `rot`, `color`, `tex`, `glow`,
  `show`, `path`, `spin`); `sets` names ready-made rooms from SETS
- `shots`: camera cuts (`t`, `from`, `to`, `look`, `look2`, `fov`, `shake`, `flash`)
- `lines`: subtitles typed on like a game text box (`t`, `dur`, `who`, `text`)
- `layout`: "full" fills the 9:16 frame like unemployed_corp (no headline bar, no text box): a small
  lowercase pixel `hook` 13% down until `hookUntil` (4 s), and subtitles 1 to 3 words at a time 64% down,
  white for the narrator and a colour per other speaker (`subColor` on a cast member)
- `captions`: "box" (default, a game text box under the picture) or "words" (big white words one at a
  time in the middle of the picture, as the PS2 reels on Instagram do)
- `pops`: big words (`t`, `dur`, `text`, `color`); `headline` and `headlineUntil`
- `uniform` on a cast member (cadet, camo, pt, gym) and `crowd`: extras with `at`, `face`, `do`, `acts`
- `music`: "chip" (an upbeat loop made in code) or {"file", "start", "gain", "duck"}; it dips under voices

Actions: idle, talk, walk, run, point, cheer, shock, shrug, facepalm, crossed,
flex, sit, drive, handout, wave, phone, sleep, laugh, bench (lying, pressing; give the
character `barbell`), curl (`dumbbells`), press, march, clap, write, jumpcheer, salute, raisehand,
desksleep, lookout, whisper, covermouth, slapdesk, laughback (seated reactions), spot, carry (with `plate`),
wipe (with `towel`), holdrod (with `rod`), drink (seated, with `can`), lever (a slot machine), slump, deal (cards).
`bib` gives fishing bib overalls in that colour. `skyTop` (scene or shot) draws a gradient sky from `sky` at the horizon to `skyTop`. A `beret` (its colour)
sits on the head. Set patterns are 64 px; besides main's kinds, brick, window (four panes and a glint),
books (shelves of spines) and poster with words (`["poster", paper, ink, "LINE|LINE"]`). A shot can
carry its own `sky`, `light` and `fog`; `vignette` and `scanlines` soften the frame.
Expressions: neutral, happy, shock, angry, sad, smug.
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError
from .pagekit import font_faces

ENGINE = Path(__file__).with_name("ps2_engine.js")
ACTIONS = ("idle", "talk", "walk", "run", "point", "cheer", "shock", "shrug", "facepalm", "crossed",
           "flex", "sit", "drive", "handout", "wave", "phone", "sleep", "laugh",
           "bench", "curl", "press", "march", "clap", "write", "jumpcheer",
           "salute", "raisehand", "desksleep", "lookout", "whisper", "covermouth", "slapdesk", "laughback",
           "spot", "carry", "wipe", "holdrod", "drink", "lever", "slump", "deal")
EXPRESSIONS = ("neutral", "happy", "shock", "angry", "sad", "smug")

# Vertical frame: the 4:3 picture sits in the middle of 1080x1920, the headline in the
# hook slot above it (10-30% down) and the text box in the caption slot below (63-78%).
W, H = 1080, 1920
PIC_W, PIC_H = 1080, 810
# look "pocket": defaults for the 3DS-era handheld 3D look (a scene can override any of them)
POCKET_DEFAULTS = {"layout": "full", "internal": [540, 960], "wobble": 0, "scanlines": 0, "vignette": 0.1, "outline": 0.009,
                   "chibi": 1.7, "chibiBody": 0.8, "shadowLift": "#000000", "ink": "#2a2438", "typeRate": 30}
PIC_TOP = 470
SUB_Y = 0.64          # full layout: subtitles 64% down, where unemployed_corp puts them


def _box(at, size, color, **kw):
    return {"at": list(at), "size": list(size), "color": color, **kw}


def set_classroom(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """A chemistry classroom in daylight: sunny windows down one wall, a green board and a periodic
    table, a flag, a clock, wood lab benches with stools and coloured beakers."""
    p = [
        _box((x0, -0.05, z0), (14, 0.05, 14), "#cfc6b0", tex=["tiles", "#cfc6b0", "#b3a98f"], repeat=[10, 10]),
        _box((x0, 0, z0 - 4), (14, 4, 0.2), "#efe3c4", tex=["noise", "#efe3c4", "#e2d3ad"], repeat=[6, 2]),
        _box((x0 + 5, 0, z0), (0.2, 4, 14), "#e8dbb8"),
        _box((x0, 3.9, z0), (14, 0.1, 14), "#f4efe2"),
        _box((x0, 1.0, z0 - 3.88), (3.6, 1.6, 0.05), "#2f6b4a", tex=["text", "#2f6b4a", "#f2f7ee", "CHEM 101"], texFront=True),
        _box((x0, 0.98, z0 - 3.86), (3.8, 0.06, 0.12), "#8a6a44"),
        _box((x0 - 3.0, 1.2, z0 - 3.88), (1.6, 1.1, 0.05), "#f8f4e8", tex=["periodic", "#f8f4e8", "#333"], texFront=True),
        _box((x0 + 2.75, 1.25, z0 - 3.88), (1.0, 0.62, 0.05), "#ffffff", tex=["flag", "#ffffff", "#c8202c"], texFront=True),
        _box((x0 + 2.75, 2.35, z0 - 3.88), (0.42, 0.42, 0.05), "#ffffff", tex=["text", "#ffffff", "#111111", "7:30"], texFront=True),
        _box((x0 + 3.9, 0, z0 - 3.86), (1.1, 2.3, 0.08), "#8a5a34", tex=["planks", "#8a5a34", "#6d4528"], repeat=[1, 2]),
        _box((x0 + 4.25, 1.1, z0 - 3.8), (0.08, 0.08, 0.08), "#e8c24a"),
        # the window wall: stone piers and bright panes that light the room
        _box((x0 - 5, 0, z0), (0.2, 4, 14), "#e8dbb8"),
    ]
    for k in range(4):
        z = z0 - 2.6 + k * 2.6
        p += [_box((x0 - 4.88, 1.0, z), (0.06, 2.2, 1.6), "#bfe2ff", tex=["windows", "#d9efff", "#ffffff"], repeat=[1, 1], glow=0.85),
              {"shape": "cyl", "size": [0.9, 0.02], "at": [x0 - 3.5, -0.01, z], "color": "#fff2c4", "seg": 8, "glow": 0.5, "outline": False}]
    for r in range(3):
        for c in (-1, 1):
            x, z = x0 + c * 1.7, z0 - 1.2 + r * 1.9
            p += [_box((x, 0.82, z), (2.2, 0.08, 0.9), "#b07a48", tex=["wood", "#b07a48", "#8d5e33"], repeat=[2, 1]),
                  _box((x - 1.0, 0, z), (0.1, 0.82, 0.8), "#6b4a2c"),
                  _box((x + 1.0, 0, z), (0.1, 0.82, 0.8), "#6b4a2c"),
                  {"shape": "cyl", "size": [0.06, 0.18], "at": [x + 0.7, 0.9, z - 0.2], "color": "#5fe0c8", "seg": 6, "glow": 0.35},
                  {"shape": "cyl", "size": [0.05, 0.24], "at": [x + 0.85, 0.9, z + 0.1], "color": "#d58cff", "seg": 6, "glow": 0.35},
                  {"shape": "cyl", "size": [0.05, 0.14], "at": [x - 0.6, 0.9, z - 0.15], "color": "#ffb347", "seg": 6, "glow": 0.35},
                  _box((x - 0.2, 0.9, z + 0.1), (0.36, 0.02, 0.26), "#ffffff", tex=["lines", "#ffffff", "#7aa1d6"])]
    return p


def set_westpoint(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """The academy on a bright day: the Plain's lawn, grey granite barracks with battlements down
    both sides, a Gothic clock tower ahead, the flag on its pole, the Hudson and green hills beyond."""
    stone, dark = "#a6a39b", "#7e7b74"
    p = [
        _box((x0, -0.05, z0), (80, 0.05, 80), "#5fae4a", tex=["grass", "#5fae4a", "#4c9a3a"], repeat=[24, 24]),
        _box((x0, -0.02, z0), (3.2, 0.03, 40), "#d8d2c4", tex=["tiles", "#d8d2c4", "#bdb6a6"], repeat=[2, 26]),
        _box((x0, -0.03, z0 - 34), (120, 0.03, 14), "#3d7fc0", tex=["water", "#3d7fc0", "#2d6aa8"], repeat=[20, 4]),
        _box((x0 - 30, 0, z0 - 48), (40, 12, 10), "#3f7a3a", tex=["grass", "#3f7a3a", "#35692f"], repeat=[8, 3]),
        _box((x0 + 22, 0, z0 - 50), (46, 16, 10), "#467f3e", tex=["grass", "#467f3e", "#3a6d33"], repeat=[8, 3]),
        # the clock tower at the end of the walk
        _box((x0, 0, z0 - 22), (5, 14, 5), stone, tex=["stone", stone, dark], repeat=[2, 6]),
        _box((x0, 9.5, z0 - 19.45), (2.2, 2.2, 0.1), "#f4efe0", tex=["text", "#f4efe0", "#1b1b1b", "XII"], texFront=True),
        _box((x0, 14, z0 - 22), (5.6, 0.6, 5.6), dark),
    ]
    for dx in (-2.4, 2.4):
        for dz in (-2.4, 2.4):
            p.append(_box((x0 + dx, 14.6, z0 - 22 + dz), (0.8, 1.6, 0.8), stone))
    # barracks down both sides, battlements along the roof line, rows of windows
    for side in (-1, 1):
        for k in range(4):
            bx, bz, bh = x0 + side * 11, z0 - 16 + k * 9, 9 + (k % 2) * 2
            p.append(_box((bx, 0, bz), (7, bh, 8), stone, tex=["windows", stone, "#cfe6ff"], repeat=[3, 4]))
            for c in range(5):
                p.append(_box((bx - side * 3.3, bh, bz - 3.2 + c * 1.6), (0.5, 0.8, 0.7), stone))
        for k in range(5):   # lamp posts along the walk
            p += [_box((x0 + side * 2.2, 0, z0 - 14 + k * 6), (0.1, 2.8, 0.1), "#2b2b2b"),
                  _box((x0 + side * 2.2, 2.8, z0 - 14 + k * 6), (0.3, 0.25, 0.3), "#fff2c4", glow=0.6)]
    p += [_box((x0 + 5, 0, z0 - 6), (0.14, 9, 0.14), "#e8e8e8"),
          _box((x0 + 5.75, 7.4, z0 - 6), (1.4, 0.9, 0.04), "#ffffff", tex=["flag", "#ffffff", "#c8202c"], texFront=True),
          {"shape": "cyl", "size": [0.25, 0.6], "at": [x0 + 5, 0, z0 - 6], "color": "#7e7b74", "seg": 8}]
    for k in range(8):       # trees on the Plain's edge
        tx, tz = x0 + (-1) ** k * (6 + (k % 3)), z0 - 12 + k * 3.2
        p += [{"shape": "cyl", "size": [0.18, 1.6], "at": [tx, 0, tz], "color": "#6b4a2c", "seg": 5},
              {"shape": "cyl", "size": [1.1, 1.8], "at": [tx, 1.4, tz], "color": "#3f9a3a", "seg": 6}]
    return p


def set_gym(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """The academy weight room, lights up: rubber floor, black and gold banners, tall windows, racks
    with bumper plates in colour, a clock on the wall."""
    p = [
        _box((x0, -0.05, z0), (16, 0.05, 16), "#3a3d42", tex=["rubber", "#3a3d42", "#ffd23f"], repeat=[8, 8]),
        _box((x0, 0, z0 - 4.5), (16, 4.4, 0.2), "#d9d4c8", tex=["noise", "#d9d4c8", "#cbc5b6"], repeat=[6, 2]),
        _box((x0 - 6, 0, z0), (0.2, 4.4, 16), "#d0cabd"),
        _box((x0, 2.6, z0 - 4.38), (0.5, 0.5, 0.05), "#ffffff", tex=["text", "#ffffff", "#111111", "5:30"], texFront=True),
        _box((x0 - 3.2, 3.2, z0 - 4.38), (3.4, 0.8, 0.05), "#111111", tex=["text", "#111111", "#ffd23f", "ARMY"], texFront=True),
        _box((x0 + 3.2, 3.2, z0 - 4.38), (3.4, 0.8, 0.05), "#ffd23f", tex=["text", "#ffd23f", "#111111", "BEAT NAVY"], texFront=True),
    ]
    for k in range(3):
        p.append(_box((x0 - 5.88, 1.2, z0 - 3 + k * 3), (0.06, 2.4, 1.6), "#d9efff", tex=["windows", "#d9efff", "#ffffff"], glow=0.8))
    plates = ["#d8262a", "#2a62d8", "#f2c230"]
    for i, x in enumerate((-3.2, 0.0, 3.2)):
        X = x0 + x
        p += [_box((X - 0.6, 0, z0 - 3.4), (0.1, 2.3, 0.1), "#26282c"), _box((X + 0.6, 0, z0 - 3.4), (0.1, 2.3, 0.1), "#26282c"),
              _box((X - 0.6, 0, z0 - 2.6), (0.1, 2.3, 0.1), "#26282c"), _box((X + 0.6, 0, z0 - 2.6), (0.1, 2.3, 0.1), "#26282c"),
              _box((X, 2.25, z0 - 3.0), (1.3, 0.06, 0.9), "#26282c"),
              _box((X, 1.4, z0 - 2.75), (2.0, 0.04, 0.04), "#c9ccd2"),
              {"shape": "cyl", "size": [0.22, 0.05], "at": [X - 0.85, 1.4, z0 - 2.75], "rot": [0, 0, 90], "color": plates[i], "seg": 10},
              {"shape": "cyl", "size": [0.22, 0.05], "at": [X + 0.8, 1.4, z0 - 2.75], "rot": [0, 0, 90], "color": plates[i], "seg": 10}]
    for k in range(6):       # plate trees and dumbbells along the wall
        p.append({"shape": "cyl", "size": [0.22, 0.05], "at": [x0 - 5.6, 0.25 + 0.06 * k, z0 + 2.5], "rot": [0, 0, 90], "color": plates[k % 3], "seg": 10})
        p.append(_box((x0 - 1.5 + 0.5 * k, 0.6, z0 + 3.6), (0.4, 0.12, 0.12), "#202226"))
    p.append(_box((x0, 0, z0 + 3.6), (3.6, 0.6, 0.5), "#3b3e44"))
    return p


def set_street(x0: float = 0.0, z0: float = 0.0) -> list[dict]:
    """A campus walk at night: stone path, grey buildings with lit windows, lamp posts."""
    p = [
        _box((x0, -0.05, z0), (30, 0.05, 30), "#2d3a2c"),
        _box((x0, -0.02, z0), (3, 0.03, 30), "#6c6a66", tex=["tiles", "#6c6a66", "#55534f"], repeat=[2, 20]),
    ]
    for side in (-1, 1):
        for k in range(4):
            p.append(_box((x0 + side * 7, 0, z0 - 12 + k * 7), (5, 7 + (k % 2) * 2, 5), "#7f8088",
                          tex=["windows", "#7f8088", "#f2d98a"], repeat=[2, 3]))
            p += [_box((x0 + side * 2, 0, z0 - 10 + k * 6), (0.08, 2.8, 0.08), "#222"),
                  _box((x0 + side * 2, 2.8, z0 - 10 + k * 6), (0.3, 0.2, 0.3), "#ffe9a8", glow=0.9)]
    return p


SETS = {"classroom": set_classroom, "gym": set_gym, "street": set_street, "westpoint": set_westpoint}


# Uniforms for the cast and crowd: the clothes are 64 px textures painted in the engine.
UNIFORMS = {
    "cadet": {"shirt": "#8b8e96", "shirtTex": "cadet", "pants": "#22252c", "pantsTex": "stripe", "sleeves": "long", "shoes": "#111111"},
    "camo": {"shirt": "#b5a47e", "shirtTex": "camo", "pants": "#b5a47e", "pantsTex": "camo", "sleeves": "long",
             "shoes": "#9a7b55", "hat": "patrol"},
    "pt": {"shirt": "#2a2a2e", "shirtTex": "tee", "pants": "#2a2a2e", "pantsTex": "tee", "logo": "#ffd23f", "shoes": "#e8e8e8"},
    "gym": {"shirt": "#3a6fd8", "shirtTex": "tee", "pants": "#2b2d33", "pantsTex": "jeans", "shoes": "#e8e8e8"},
}
SKINS = ["#f1c7a5", "#e0ac85", "#c98e68", "#a8714f", "#8a5a3c", "#6b4430", "#f4d2b8"]
HAIRS = ["#2a1d14", "#3a2718", "#111111", "#6b4a2c", "#a77b3f", "#1d1a18"]


def crowd_cast(scene: dict) -> list[dict]:
    """Extras from `crowd`: each entry needs `at` ([x, y, z]) and may give `face`, `do`, `expr`,
    `show`, `uniform`, `path` or `acts` (reactions over time); looks are varied by its place in the list."""
    out = []
    for i, e in enumerate(scene.get("crowd", [])):
        c = {"id": e.get("id", f"x{i}"), "build": 0.85 + 0.25 * ((i * 7) % 5) / 4, "height": 0.93 + 0.1 * ((i * 3) % 4) / 3,
             "skin": SKINS[(i * 5) % len(SKINS)], "hair": HAIRS[(i * 3) % len(HAIRS)]}
        if i % 4 == 1:
            c["body"], c["hairLen"], c["build"] = "f", "long", 0.8
        c.update(UNIFORMS.get(e.get("uniform", "cadet"), {}))
        c.update({k: v for k, v in e.items() if k not in ("at", "face", "do", "expr", "uniform")})
        if "path" not in c:
            c["path"] = [{"t": 0, "at": e.get("at", [0, 0, 0]), "face": e.get("face", 0)}]
        c.setdefault("acts", [{"t": 0, "do": e.get("do", "idle"), "expr": e.get("expr", "neutral")}])
        out.append(c)
    return out


def full_cast(scene: dict) -> list[dict]:
    """The cast with each `uniform` filled in, then the crowd."""
    cast = []
    for c in scene.get("cast", []):
        u = UNIFORMS.get(c.get("uniform"), {})
        cast.append({**u, **c})
    return cast + crowd_cast(scene)


def scene_props(scene: dict) -> list[dict]:
    props = []
    for s in scene.get("sets", []):
        name, at = (s, [0, 0]) if isinstance(s, str) else (s["name"], s.get("at", [0, 0]))
        if name not in SETS:
            raise EditError(f"no set called {name!r}; sets: {', '.join(SETS)}")
        props += SETS[name](*at)
    return props + list(scene.get("props", []))


def check_scene(scene: dict) -> list[str]:
    """Problems that would make a broken render, in plain words."""
    if scene.get("engine") == "overworld":
        from . import overworld
        return overworld.check_scene(scene)
    out = []
    if not scene.get("shots"):
        out.append("the scene has no camera shots")
    if float(scene.get("duration", 0)) <= 0:
        out.append("the scene needs a duration")
    for e in scene.get("crowd", []):
        if not e.get("at") and not e.get("path"):
            out.append("every crowd extra needs `at` or `path`")
    ids = {c.get("id") for c in scene.get("cast", [])}
    for c in full_cast(scene):
        for a in c.get("acts", []):
            if a.get("do") not in ACTIONS:
                out.append(f"{c.get('id')}: unknown action {a.get('do')!r}")
            if a.get("expr") and a["expr"] not in EXPRESSIONS:
                out.append(f"{c.get('id')}: unknown expression {a['expr']!r}")
    for ln in scene.get("lines", []):
        if ln.get("who") and ln["who"] not in ids:
            out.append(f"line at {ln.get('t')}s is spoken by {ln['who']!r}, who is not in the cast")
    times = [s.get("t", 0) for s in scene.get("shots", [])]
    if times != sorted(times):
        out.append("shots must be in time order")
    return out


def scene_html(scene: dict) -> str:
    if scene.get("engine") == "overworld":      # the DS-era overworld look has its own engine
        from . import overworld
        return overworld.scene_html(scene)
    problems = check_scene(scene)
    if problems:
        raise EditError("; ".join(problems))
    s = dict(scene)
    pocket = s.get("look") == "pocket"
    if pocket:      # the 3DS-era handheld look: a sharper frame, no wobble or scanlines, big heads, a clean talk box
        for k, v in POCKET_DEFAULTS.items():
            s.setdefault(k, v)
    s.setdefault("internal", [256, 192])
    s["props"] = scene_props(scene)
    s["cast"] = full_cast(scene)
    head = s.get("headline", "")
    accent = s.get("accent", "#ffe14a")
    full = s.get("layout") == "full"
    if full:      # unemployed_corp: the picture fills the 9:16 frame, no bars, no text box
        s.setdefault("internal", [270, 480])
        if s["internal"][0] > s["internal"][1]:
            s["internal"] = [270, 480]
        s["captions"] = "box" if pocket else "subs"
    hand = s.get("layout") == "handheld"
    top, pw, ph = (0, W, H) if full else (PIC_TOP, PIC_W, PIC_H)
    left = 0
    if hand:      # a two-screen handheld: the story on the top screen, the talk box on the bottom one
        s["captions"] = "box"
        top, left, pw, ph = 150, 40, 1000, 750
    extra = f"""
#hook{{position:absolute;left:90px;right:90px;top:{int(H * 0.13)}px;text-align:center;font:30px/1.5 'Press Start 2P',monospace;
  color:#fff;-webkit-text-stroke:7px #000;paint-order:stroke fill;opacity:0}}
#subs{{position:absolute;left:60px;right:60px;top:{int(H * SUB_Y)}px;text-align:center;font:30px/1.45 'Press Start 2P',monospace;
  text-transform:uppercase;color:#fff;-webkit-text-stroke:8px #000;paint-order:stroke fill;opacity:0}}
#head,#sub{{display:none}}""" if full else ""
    if full and pocket:      # a rounded white talk box in the caption slot (63 to 78% down), the speaker's name on a tab
        fr = s.get("frame", "#3c78d8")
        extra += f"""
#sub{{display:block!important;left:70px!important;right:70px!important;top:{int(H * 0.635)}px!important;min-height:250px!important;
  background:linear-gradient(180deg,#ffffff,#eef3fa)!important;border:6px solid {fr}!important;border-radius:34px!important;
  box-shadow:0 0 0 6px #ffffff,0 12px 0 6px rgba(20,30,60,.35)!important;padding:44px 46px 34px!important;
  font:600 50px/1.35 'Pixelify Sans',sans-serif!important;color:#2c3040!important;letter-spacing:.5px}}
#who{{top:-40px!important;left:36px!important;background:{fr}!important;color:#fff!important;border:5px solid #fff!important;
  border-radius:22px!important;padding:8px 26px!important;font:600 34px/1.2 'Pixelify Sans',sans-serif!important}}
#hook{{font:600 46px/1.3 'Pixelify Sans',sans-serif!important;-webkit-text-stroke:9px #1c2238!important;top:{int(H * 0.115)}px!important}}
#pop{{top:{int(H * 0.165)}px!important;font:700 104px/1 'Pixelify Sans',sans-serif!important;-webkit-text-stroke:12px #1c2238!important;
  text-shadow:0 10px 0 #1c2238!important}}
#gl{{image-rendering:auto}}"""
    if hand:
        fr, ac = s.get("frame", "#d84838"), s.get("accent", "#f8b070")
        extra = f"""
body{{background:linear-gradient(180deg,#2a2f3c 0%,#1d212b 48%,#161922 52%,#232836 100%)!important}}
#gl{{box-shadow:0 0 0 10px #0c0e13,0 0 0 14px #3a4050}}
#bot{{position:absolute;left:40px;top:1010px;width:1000px;height:750px;box-shadow:0 0 0 10px #0c0e13,0 0 0 14px #3a4050;
  background:repeating-linear-gradient(0deg,transparent 0 46px,#d6e4ef 46px 50px),
  repeating-linear-gradient(90deg,transparent 0 46px,#d6e4ef 46px 50px),#eaf2f8}}
#hinge{{position:absolute;left:0;right:0;top:918px;height:70px;display:flex;justify-content:center;gap:18px;align-items:center}}
#hinge i{{width:14px;height:14px;border-radius:7px;background:#3a4050;display:block}}
#place{{position:absolute;left:70px;top:1040px;padding:14px 26px;background:{fr};color:#fff;font:40px/1 'Pixelify Sans',monospace;
  box-shadow:0 0 0 6px #fff,0 0 0 12px {fr};letter-spacing:2px;opacity:0}}
#hook{{position:absolute;left:60px;right:60px;top:40px;text-align:center;font:26px/1.5 'Press Start 2P',monospace;color:#f0f0f8;opacity:0}}
#sub{{left:80px!important;right:80px!important;top:1330px!important;min-height:380px!important;background:#fbfbf6!important;
  border:8px solid {fr}!important;box-shadow:0 0 0 8px #fbfbf6,0 0 0 16px {ac},0 10px 0 16px #0004!important;border-radius:14px!important;
  padding:46px 44px!important;font:54px/1.45 'Pixelify Sans',monospace!important;color:#383840!important}}
#who{{top:-44px!important;left:30px!important;background:{fr}!important;color:#fff!important;font:34px 'Pixelify Sans',monospace!important;
  border:6px solid #fbfbf6!important;padding:8px 18px!important}}
#pop{{top:330px!important}}
#subs,#word,#head{{display:none}}"""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_faces('pressstart', 'anton', 'pixel')}
html,body{{margin:0;width:{W}px;height:{H}px;background:#000;overflow:hidden}}
#gl{{position:absolute;left:{left}px;top:{top}px;width:{pw}px;height:{ph}px;image-rendering:pixelated}}
#head{{position:absolute;left:70px;right:70px;bottom:{H - PIC_TOP + 36}px;
  text-align:center;font:64px/1.08 Anton,sans-serif;color:#fff;text-transform:uppercase;letter-spacing:1px;
  text-shadow:0 4px 0 #000,0 0 18px rgba(0,0,0,.8)}}
#head b{{color:{accent};font-weight:400}}
#sub{{position:absolute;left:70px;right:70px;top:{PIC_TOP + PIC_H + 40}px;min-height:150px;background:rgba(10,14,40,.92);
  border:5px solid #e9edf7;box-shadow:0 0 0 5px #1b2350;border-radius:10px;padding:26px 30px 24px;box-sizing:border-box;
  font:30px/1.6 'Press Start 2P',monospace;color:#fff}}
#who{{position:absolute;top:-30px;left:24px;background:{accent};color:#111;font:20px 'Press Start 2P',monospace;padding:10px 14px;
  border:4px solid #111}}
#word{{position:absolute;left:0;right:0;top:{PIC_TOP + int(PIC_H * 0.62)}px;text-align:center;font:84px/1 Anton,sans-serif;
  color:#fff;-webkit-text-stroke:5px #000;paint-order:stroke fill;text-shadow:0 6px 0 #000;opacity:0}}
#pop{{position:absolute;left:50%;top:{PIC_TOP + 150}px;font:110px/1 Anton,sans-serif;letter-spacing:2px;
  -webkit-text-stroke:6px #000;paint-order:stroke fill;text-shadow:0 8px 0 #000;white-space:nowrap}}{extra}
</style></head><body>
<canvas id="gl" width="{pw}" height="{ph}"></canvas>
{'<div id="bot"></div><div id="hinge"><i></i><i></i></div><div id="place"></div>' if hand else ''}
<div id="hook">{s.get("hook", "")}</div>
<div id="subs"></div>
<div id="head">{head}</div>
<div id="word"></div>
<div id="sub"><span id="who"></span><span id="txt"></span></div>
<div id="pop"></div>
<script>window.SCENE={json.dumps(s)};</script>
<script>{ENGINE.read_text()}</script>
</body></html>"""


def load_scene(path: str | Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise EditError(f"could not read the scene {path}: {e}") from None


def render_scene(scene: dict, out: str | Path, fps: float = 30.0):
    """Render the scene to an .mp4 (1080x1920, no sound; `story_sound` makes the bed)."""
    from .render import render_html
    return render_html(scene_html(scene), out, float(scene["duration"]), fps=fps, width=W, height=H, transparent=False)


def story_sound(scene: dict, out: str | Path, rate: int = 32000) -> Path:
    """A sound bed made from the scene: text blips while lines type on, a whoosh on each cut,
    a low hit under each pop word. 32 kHz like the console's mixer. Needs numpy."""
    import wave

    import numpy as np

    dur = float(scene["duration"])
    n = int(dur * rate)
    mix = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(7)
    type_rate = float(scene.get("typeRate", 38))

    def add(at: float, sig: np.ndarray, gain: float):
        i = int(at * rate)
        if i >= n:
            return
        j = min(n, i + len(sig))
        mix[i:j] += gain * sig[: j - i]

    voiced = {int(k): v for k, v in (scene.get("voice_files") or {}).items()}
    for idx, path in voiced.items():
        ln = scene["lines"][idx]
        add(ln["t"], _read_wav(path, rate, np), 1.0)
    blip_t = np.arange(int(0.035 * rate)) / rate
    for idx, ln in enumerate(scene.get("lines", [])):
        if idx in voiced:          # a spoken line needs no typing blips
            continue
        pitch = 520 if ln.get("who") else 400
        chars = len(ln["text"])
        for k in range(0, chars, 2):
            if ln["text"][k] == " ":
                continue
            f = pitch * (1 + 0.06 * ((k * 7) % 5 - 2) / 2)
            sq = np.sign(np.sin(2 * np.pi * f * blip_t)) * np.exp(-blip_t * 60)
            add(ln["t"] + k / type_rate, sq.astype(np.float32), 0.06)
    w_t = np.arange(int(0.35 * rate)) / rate
    env = np.sin(np.pi * w_t / w_t[-1]) ** 2
    for sh in scene.get("shots", [])[1:]:
        noise = rng.standard_normal(len(w_t)).astype(np.float32)
        noise = np.convolve(noise, np.ones(12) / 12, mode="same")
        add(max(0.0, sh["t"] - 0.2), (noise * env).astype(np.float32), 0.35)
    h_t = np.arange(int(0.6 * rate)) / rate
    for pw in scene.get("pops", []):
        hit = np.sin(2 * np.pi * (55 + 90 * np.exp(-h_t * 25)) * h_t) * np.exp(-h_t * 6)
        add(pw["t"], hit.astype(np.float32), 0.5)
    t = np.arange(n) / rate
    music = scene.get("music")
    if music:
        spec = {"style": "chip"} if music in ("chip", True) else dict(music)
        if spec.get("file"):
            bed = _read_wav(spec["file"], rate, np)[int(float(spec.get("start", 0)) * rate):]
        else:
            bed = chiptune(dur, rate, np, bpm=float(spec.get("bpm", 150)), key=int(spec.get("key", 0)))
        bed = np.pad(bed[:n], (0, max(0, n - len(bed))))
        duck = np.ones(n, dtype=np.float32)              # the song dips under every spoken line
        for idx in voiced:
            ln = scene["lines"][idx]
            a, b = int(ln["t"] * rate), int((ln["t"] + float(ln.get("dur", 2))) * rate)
            duck[max(0, a):max(0, min(n, b))] = float(spec.get("duck", 0.35))
        k = int(0.12 * rate)
        duck = np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32)
        peak_bed = float(np.abs(bed).max()) or 1.0
        mix += float(spec.get("gain", 0.45)) * bed / peak_bed * duck
    else:
        mix += 0.025 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t))
    peak = float(np.abs(mix).max()) or 1.0
    pcm = (mix / peak * 0.8 * 32767).astype(np.int16)
    out = Path(out)
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())
    return out


def chiptune(dur: float, rate: int, np, bpm: float = 150.0, key: int = 0):
    """An upbeat console-style loop made in code (free, nothing to license): I-V-vi-IV in a major
    key, square-wave arpeggios and a hook, a triangle bass, kick, snare and hats. Mono float."""
    n = int(dur * rate)
    out = np.zeros(n, dtype=np.float32)
    beat = 60.0 / bpm
    hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)              # noqa: E731  MIDI note to Hz
    chords = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]   # C G Am F
    hook = [76, 74, 72, 74, 76, 76, 79, 76, 74, 72, 74, 71, 72, 72, 74, 76]

    def put(at, sig, g):
        i = int(at * rate)
        if i < n:
            j = min(n, i + len(sig))
            out[i:j] += g * sig[: j - i]

    def tone(f, d, wave_="square", decay=6.0):
        tt = np.arange(int(d * rate)) / rate
        ph = (f * tt) % 1.0
        w = np.sign(np.sin(2 * np.pi * f * tt)) if wave_ == "square" else (4 * np.abs(ph - 0.5) - 1)
        return (w * np.exp(-tt * decay) * np.minimum(1, tt * 400)).astype(np.float32)

    rng = np.random.default_rng(3)
    bars = int(dur / (4 * beat)) + 1
    for bar in range(bars):
        ch = [m + key for m in chords[bar % 4]]
        t0 = bar * 4 * beat
        for s16 in range(16):                       # arpeggio in sixteenths
            put(t0 + s16 * beat / 4, tone(hz(ch[s16 % 3] + 12), beat / 4, decay=14), 0.10)
        for e in range(8):                          # bass in eighths, root and octave
            put(t0 + e * beat / 2, tone(hz(ch[0] - 24 + (12 if e % 2 else 0)), beat / 2, "tri", 3), 0.32)
        if bar % 2 == 1 or bar >= 2:                # the hook comes in after two bars
            for q in range(8):
                put(t0 + q * beat / 2, tone(hz(hook[(bar % 2) * 8 + q] + key), beat / 2 * 0.9, decay=4), 0.13)
        for b in range(4):
            kt = np.arange(int(0.18 * rate)) / rate
            if b in (0, 2):
                put(t0 + b * beat, (np.sin(2 * np.pi * (50 + 120 * np.exp(-kt * 30)) * kt) * np.exp(-kt * 14)).astype(np.float32), 0.55)
            else:
                put(t0 + b * beat, (rng.standard_normal(len(kt)) * np.exp(-kt * 22)).astype(np.float32), 0.22)
            ht = np.arange(int(0.04 * rate)) / rate
            for h in (0, 0.5):
                put(t0 + (b + h) * beat, (rng.standard_normal(len(ht)) * np.exp(-ht * 90)).astype(np.float32), 0.08)
    return out


def _read_wav(path, rate: int, np):
    """A wav as float mono at `rate` (linear resampling is fine for speech)."""
    import wave
    with wave.open(str(path)) as f:
        sr, ch, sw = f.getframerate(), f.getnchannels(), f.getsampwidth()
        raw = f.readframes(f.getnframes())
    a = np.frombuffer(raw, {2: np.int16, 4: np.int32}[sw]).astype(np.float32) / (2 ** (8 * sw - 1))
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != rate and len(a):
        a = np.interp(np.arange(int(len(a) * rate / sr)) * sr / rate, np.arange(len(a)), a).astype(np.float32)
    return a


# Voices. Every line can be spoken: by a stock voice (Kokoro-82M, Apache-2.0) or, for Michael's own
# lines, a clone of his voice from a short clean clip of him talking (Chatterbox, MIT). Both run on
# his own computer; models download once from Hugging Face. A scene says who sounds like what:
#   "voices": {"teacher": {"engine": "kokoro", "voice": "am_onyx", "speed": 0.92},
#              "me": {"engine": "clone", "ref": "voice/michael-10s.wav"}}
# and a line spoken by nobody on screen uses "narrator" (defaults to "me": the story is his).
# `say` replaces the spoken words (the text box keeps `text`), `bleep: true` ends the line on a bleep.
def line_voice(scene: dict, line: dict) -> dict | None:
    voices = scene.get("voices") or {}
    key = line.get("voice") or line.get("who") or scene.get("narrator", "me")
    return voices.get(key)


def speak_lines(scene: dict, folder: str | Path, engines: dict | None = None) -> dict:
    """Write one wav per voiced line and return a copy of the scene that uses them: each line's
    `dur` grows to fit its audio and its text types on in time with the speech. `engines` maps an
    engine name to a function (text, voice_spec) -> (samples float32, sample_rate), for tests."""
    import wave

    import numpy as np
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    engines = engines or {"kokoro": _kokoro, "clone": _chatterbox}
    out = json.loads(json.dumps(scene))
    files = {}
    for i, ln in enumerate(out.get("lines", [])):
        spec = line_voice(out, ln)
        if not spec:
            continue
        if spec.get("engine") not in engines:
            raise EditError(f"line {i}: unknown voice engine {spec.get('engine')!r} (kokoro or clone)")
        audio, sr = engines[spec["engine"]](ln.get("say") or ln["text"].replace("*", ""), spec)
        audio = np.asarray(audio, dtype=np.float32)
        if ln.get("bleep"):
            bt = np.arange(int(0.32 * sr)) / sr
            audio = np.concatenate([audio, 0.35 * np.sin(2 * np.pi * 1000 * bt).astype(np.float32)])
        peak = float(np.abs(audio).max()) or 1.0
        path = folder / f"line-{i:02d}.wav"
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(sr)
            f.writeframes((audio / peak * 0.9 * 32767).astype(np.int16).tobytes())
        secs = len(audio) / sr
        ln["dur"] = max(float(ln.get("dur", 2)), secs + 0.25)
        ln["typeRate"] = max(8.0, len(ln["text"]) / max(secs * 0.9, 0.3))
        files[str(i)] = str(path)
    out["voice_files"] = files
    return out


def _kokoro(text: str, spec: dict):
    try:
        from kokoro import KPipeline
    except ImportError:
        raise EditError("stock voices need Kokoro: `uv pip install kokoro soundfile` (and espeak-ng)") from None
    import numpy as np
    voice = spec.get("voice", "am_michael")
    pipe = _CACHE.setdefault(("kokoro", voice[0]), KPipeline(lang_code=voice[0]))
    parts = [np.asarray(a) for _, _, a in pipe(text, voice=voice, speed=float(spec.get("speed", 1.0)))]
    return np.concatenate(parts), 24000


def _chatterbox(text: str, spec: dict):
    try:
        from chatterbox.tts import ChatterboxTTS
    except ImportError:
        raise EditError("his cloned voice needs Chatterbox: `uv pip install chatterbox-tts`") from None
    import torch
    if "chatterbox" not in _CACHE:
        dev = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
        _CACHE["chatterbox"] = ChatterboxTTS.from_pretrained(device=dev)
    model = _CACHE["chatterbox"]
    wav = model.generate(text, audio_prompt_path=spec.get("ref"), exaggeration=float(spec.get("exaggeration", 0.5)),
                         cfg_weight=float(spec.get("cfg", 0.5)))
    return wav.squeeze().cpu().numpy(), model.sr


_CACHE: dict = {}


def render_story(scene: dict, out: str | Path, fps: float = 30.0) -> Path:
    """The scene as a postable 1080x1920 .mp4 with its sound bed, ready to cut against real footage."""
    import subprocess
    import tempfile

    out = Path(out)
    with tempfile.TemporaryDirectory() as tmp:
        pic = render_scene(scene, Path(tmp) / "pic.mp4", fps)
        snd = story_sound(scene, Path(tmp) / "bed.wav")
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pic.path, "-i", str(snd), "-c:v", "copy", "-c:a", "aac",
                            "-b:a", "192k", "-ar", "48000", "-shortest", str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            raise EditError(f"ffmpeg could not write {out}: {r.stderr.strip()[-300:]}")
    return out


def stills(scene: dict, times: list[float], folder: str | Path) -> list[Path]:
    """PNG frames at the given times, to check shots before a full render."""
    from playwright.sync_api import sync_playwright

    from .render import _browser
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": W, "height": H})
        page.set_content(scene_html(scene), wait_until="load")
        page.evaluate("document.fonts.ready")
        for t in times:
            page.evaluate(f"window.seek({float(t)})")
            path = folder / f"still-{float(t):06.2f}.png"
            page.screenshot(path=str(path))
            out.append(path)
        browser.close()
    return out

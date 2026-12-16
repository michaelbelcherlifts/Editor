"""Stories told as a DS-era monster-RPG overworld (our own pixel art, drawn in code by `overworld_engine.js`).

A scene with `"engine": "overworld"` goes through the same commands as a PS2 story (`ps2-story`, `ps2-stills`,
`ps2-voices`): a top-down tile world, small four-direction people, emote bubbles, a typing dialogue box.

    {"engine": "overworld", "duration": 30, "hook": "...", "hookUntil": 4,
     "maps": {"lot": {"w": 24, "h": 20, "base": "asphalt", "outdoor": true, "tint": "#fff0d8",
                      "fills": [{"tile": "pavement", "x": 0, "y": 6, "w": 24, "h": 3}],
                      "objects": [{"type": "tree", "x": 3, "y": 8}, ...]}},
     "cast": [{"id": "togi", "name": "TOGI", "map": "lot", "color": "#f8d030",
               "look": {"skin": "#f0c098", "hair": "#40302a", "shirt": "#ffffff", "hat": "cap", "build": "big"},
               "path": [{"t": 0, "x": 10, "y": 12}, {"t": 1, "x": 10, "y": 9}],
               "acts": [{"t": 1, "do": "stand", "face": "up", "emote": "!"}]}],
     "shots": [{"t": 0, "map": "lot", "at": [10, 9], "zoom": 2, "place": "MEGA MART"}],
     "lines": [{"t": 1, "dur": 2, "who": "togi", "text": "How much for all of them?"}],
     "pops": [{"t": 5, "dur": 2, "text": "$12,000", "color": "#58d080"}]}

Tiles: grass, tallgrass, flowers, asphalt, pavement, kerb, sand, wood, darkwood, tile, carpet, water, void.
Actions: stand, sit, cheer, hop, jump, shake, spin, look, laugh, sad, walkinplace. Emotes: ! ? ... heart $ note sweat zzz angry laugh.
Hats (drawn into the sprite, so they always sit on the head): cap, visor, sun, fedora.
The name of any game, its logo and its characters never appear; the look is the era's, the art is ours."""
from __future__ import annotations

import json
from pathlib import Path

from .pagekit import font_faces

ENGINE = Path(__file__).with_name("overworld_engine.js")
W, H = 1080, 1920
ACTIONS = ("stand", "sit", "cheer", "hop", "jump", "shake", "spin", "look", "laugh", "sad", "walkinplace")
EMOTES = ("!", "?", "...", "heart", "$", "note", "sweat", "zzz", "angry", "laugh")
BANNED_WORDS = ("pokemon", "pokémon", "soulsilver", "heartgold", "nintendo", "game freak")


def check_scene(scene: dict) -> list[str]:
    """Problems that would make a broken or unusable render, in plain words."""
    out = []
    maps = scene.get("maps") or {}
    if not maps:
        out.append("the scene has no maps")
    if not scene.get("shots"):
        out.append("the scene has no camera shots")
    if float(scene.get("duration", 0)) <= 0:
        out.append("the scene needs a duration")
    for s in scene.get("shots", []):
        if s.get("map") not in maps:
            out.append(f"shot at {s.get('t')}s is on the map {s.get('map')!r}, which does not exist")
    times = [s.get("t", 0) for s in scene.get("shots", [])]
    if times != sorted(times):
        out.append("shots must be in time order")
    ids = {c.get("id") for c in scene.get("cast", [])}
    for c in scene.get("cast", []):
        if c.get("map") not in maps:
            out.append(f"{c.get('id')} is on the map {c.get('map')!r}, which does not exist")
        for a in c.get("acts", []):
            if a.get("do", "stand") not in ACTIONS:
                out.append(f"{c.get('id')}: unknown action {a.get('do')!r}")
            if a.get("emote") and a["emote"] not in EMOTES:
                out.append(f"{c.get('id')}: unknown emote {a['emote']!r}")
    for ln in scene.get("lines", []):
        if ln.get("who") and ln["who"] not in ids:
            out.append(f"line at {ln.get('t')}s is spoken by {ln['who']!r}, who is not in the cast")
    words = json.dumps(scene).lower()
    for w in BANNED_WORDS:      # his rule: the look of the era, never the franchise's name or logo
        if w in words:
            out.append(f"the scene names {w!r}; the franchise's name never goes on screen")
    return out


def scene_html(scene: dict) -> str:
    from .edl import EditError
    problems = check_scene(scene)
    if problems:
        raise EditError("; ".join(problems))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_faces('pressstart')}
html,body{{margin:0;width:{W}px;height:{H}px;background:#000;overflow:hidden}}
#gl{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;image-rendering:pixelated}}
#f{{position:absolute;left:-999px;font:8px 'Press Start 2P'}}
</style></head><body>
<canvas id="gl" width="270" height="480"></canvas><div id="f">Aa$1</div>
<script>window.SCENE={json.dumps(scene)};</script>
<script>{ENGINE.read_text()}</script>
</body></html>"""

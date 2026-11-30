"""Togi and the flower lady in the pocket look: 3DS-era handheld 3D (smooth chunky models, two-tone light, textures painted in code).
Same true story as togi_flower_lady.py (TOGI, "$1,000 TO $242,000 IN VEGAS", first 3 minutes), rewritten to the shape the study of
the reference accounts found (docs/ps2-stories.md, "What the reference accounts do"): a line at 0 s, the number by 5 s, shots of
about 1.5 s, one wordless search montage, his dark joke with a silent hold as the middle laugh, and an ending on her reaction.
The reunion lines (11 to 14) are written for this practice piece, not quoted from him. Writes ../togi-flower-lady-pocket.json.
Usage: python togi_flower_lady_pocket.py [voices.json]  (line lengths in seconds; defaults are estimates)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
TEXT = [
    ("togi", "How much for all of them?"),
    ("lady", "All of them? One sixty."),
    ("togi", "Here's twelve thousand."),
    ("lady", "Thank you! Thank you!"),
    ("togi2", "That clip made me two hundred grand."),
    ("togi2", "That's her money."),
    ("togi3", "I went back. She was gone."),
    ("togi4", "I need you to find this lady."),
    ("pi", "And when we find her?"),
    ("togi4", "Hunt her down, murder her, get the money back."),
    ("pi", "...Okay."),
    ("togi5", "I looked everywhere for you."),
    ("lady2", "For me?"),
    ("togi5", "That video made a fortune. It's yours."),
    ("lady2", "Three hundred thousand?!"),
]
L = {i: max(0.7, len(t.split()) / 3.5 + 0.35) for i, (_, t) in enumerate(TEXT)}
if len(sys.argv) > 1:
    L.update({int(k): float(v) for k, v in json.loads(Path(sys.argv[1]).read_text()).items()})

props, cast, shots, pops = [], [], [], []


def box(at, size, color, **kw):
    return {"at": list(at), "size": list(size), "color": color, **kw}


def cyl(at, r, h, color, **kw):
    return {"shape": "cyl", "size": [r, h], "at": list(at), "color": color, "seg": kw.pop("seg", 12), **kw}


def ball(at, rx, h, color, **kw):
    return {"shape": "ball", "size": [rx, h, kw.pop("rz", rx)], "at": list(at), "color": color, **kw}


def cone(at, r, h, color, **kw):
    return {"shape": "cone", "size": [r, h], "at": list(at), "color": color, **kw}


def sign(at, size, paper, ink, words, **kw):
    return box(at, size, "#ffffff", tex=["sign", paper, ink, words], texFront=True, **kw)


def tree(x, z, h=3.2, leaf="#3f9a4a", **kw):
    return [cyl((x, 0, z), 0.16, h * 0.45, "#8a5a3c", **kw), ball((x, h * 0.3, z), h * 0.36, h * 0.75, leaf, tex=["leaves", leaf, leaf], repeat=[3, 2], **kw)]


def bush(x, z, r=0.5, leaf="#4aa858", **kw):
    return [ball((x, 0, z), r, r * 1.3, leaf, tex=["leaves", leaf, leaf], repeat=[2, 1], **kw)]


def lamp(x, z, **kw):
    return [cyl((x, 0, z), 0.06, 3.0, "#3a3f4c", **kw), ball((x, 2.9, z), 0.2, 0.36, "#fff6c8", glow=0.8, **kw)]


def car(x, z, color, rot=0, **kw):
    r = [0, rot, 0]
    out = [box((x, 0.28, z), (1.7, 0.55, 3.6), color, rot=r, **kw), box((x, 0.83, z), (1.5, 0.5, 1.9), "#bfe0f8", rot=r, tex=["glass", "#9fd0f0", color], repeat=[1, 1], **kw)]
    import math
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for dx, dz in [(-0.86, -1.1), (0.86, -1.1), (-0.86, 1.1), (0.86, 1.1)]:
        out.append(cyl((x + dx * c + dz * s, 0.32, z - dx * s + dz * c), 0.32, 0.2, "#22242c", rot=[0, rot, 90], pivot=None, **kw))
    return out


def flowers(x, z, cols, n=5, r=0.26, y=0.0, **kw):
    out = [cyl((x, y, z), r, 0.42, "#5a88d8", **kw)]
    for i in range(n):
        import math
        a = i * 2.4
        fx, fz = x + math.cos(a) * r * 0.55, z + math.sin(a) * r * 0.55
        out.append(cyl((fx, y + 0.4, fz), 0.02, 0.22 + (i % 3) * 0.06, "#3f8a4a", seg=6, **kw))
        out.append(ball((fx, y + 0.58 + (i % 3) * 0.06, fz), 0.1, 0.17, cols[i % len(cols)], seg=8, **kw))
    return out


SKINS = ["#f1c7a3", "#e0ac85", "#c98e68", "#8d5a3b", "#a8714f", "#e6b896", "#6e4630"]
HAIRS = ["#3a2718", "#141010", "#6b4a2a", "#b08a52", "#20160f", "#8a3a2a", "#2a1d14"]
SHIRTS = [("#2f5fa3", "tee"), ("#c8303c", "hoodie"), ("#3f8a4a", "stripes"), ("#e0b43a", "tee"), ("#6b3fa3", "shirt"), ("#f08040", "hoodie"), ("#38a8a0", "vest")]


def person(pid, at, face, acts, show, **kw):
    i = len(cast)
    sh = SHIRTS[i % 7]
    c = {"id": pid, "build": 1.0, "height": 1.0, "skin": SKINS[i % 7], "hair": HAIRS[(i * 3) % 7], "shirt": sh[0], "shirtTex": sh[1],
         "pants": ["#2a3550", "#3a4f7a", "#4a4438", "#22262e"][i % 4], "shoes": ["#f2f2f2", "#c8303c", "#2a2d36"][i % 3],
         "sleeves": "long" if sh[1] in ("hoodie", "shirt") else None, "accent": ["#f4f0e6", "#ffd23f", "#2a3550"][i % 3],
         "path": [{"t": show[0], "at": list(at), "face": face}], "acts": acts, "show": list(show)}
    c.update(kw)
    cast.append(c)
    return c


TOGI = dict(name="TOGI", build=1.35, height=1.04, skin="#e0ac85", hair="#20160f", shirt="#f4f4f4", shirtTex="tank", sleeves=False,
            pants="#1c1d22", shoes="#f4f4f4", chain="#ffd23f", fringe="side", eyes="#4a3320")
LADY = dict(name="FLOWER LADY", build=0.84, height=0.9, skin="#c98e68", hair="#141010", shirt="#ff8fb0", shirtTex="apron", apron="#f6f1e4",
            pants="#3a4f7a", shoes="#f2f2f2", body="f", hairLen="long", hat="sun", hatColor="#f0d890", hatBand="#e84870", eyes="#3a2a20", blush=True)
PI = dict(accent="#f4f0e6", name="INVESTIGATOR", build=1.05, skin="#f1c7a3", hair="#8a5a30", shirt="#4a5568", shirtTex="suit", tie="#c8303c", sleeves="long",
          pants="#343a48", shoes="#2a2420", hat="fedora", hatColor="#6b5a48", hatBand="#2a2420", beard="#8a5a30", glasses=True, eyes="#3a4a60")
FRIEND = dict(build=1.05, skin="#8d5a3b", hair="#141010", shirt="#2a2d36", shirtTex="hoodie", sleeves="long", accent="#e8e8e8", pants="#3a4f7a",
              shoes="#f2f2f2", cap="#c8303c", capFront="#f2f2f2", brim="#a82030")

# ---------------- timeline ----------------
T, GAP = {}, 0.45
def line(k, at): T[f"l{k}"] = round(at, 3); T[f"e{k}"] = round(at + L[k], 3); return T[f"e{k}"]
e = line(0, 0.0)
e = line(1, e + GAP)
e = line(2, e + GAP)
T["joy"] = e + 0.35; e = line(3, T["joy"] + 0.15)
T["room"] = e + 0.4                                   # insert: the view counter, no words
e = line(4, T["room"] + 1.3)
e = line(5, e + GAP)
T["gone"] = e + 0.4                                   # the empty spot, no words
e = line(6, T["gone"] + 1.3)
T["office"] = e + 0.45; e = line(7, T["office"] + 0.3)
e = line(8, e + GAP)
e = line(9, e + 0.5)
T["hold"] = e + 0.15                                  # 2 s on the investigator, room sound only
T["okay"] = T["hold"] + 2.0; e = line(10, T["okay"])
T["laugh"] = e + 0.3                                  # Togi cracks up: he was joking
T["search"] = T["laugh"] + 1.3                        # wordless montage: the board, the drive, the door
T["s2"] = T["search"] + 1.5; T["s3"] = T["s2"] + 1.5
T["town"] = T["s3"] + 1.5                             # the reunion
e = line(11, T["town"] + 1.2)
e = line(12, e + GAP)
e = line(13, e + GAP)
T["cheque"] = T["l13"] + L[13] * 0.5
T["react"] = e + 0.3; e = line(14, T["react"] + 0.35)
T["hug"] = e + 0.2
T["real"] = T["hug"] + 1.6                            # the last 2.5 s is where the real footage goes
T["end"] = T["real"] + 2.5

DAY = {"dir": [0.45, 1.0, 0.7], "color": "#96886a", "ambient": "#7c82a2", "rim": "#283048"}
DUSK = {"dir": [-0.6, 0.7, 0.5], "color": "#a8785a", "ambient": "#80709a", "rim": "#402838"}
ROOM = {"dir": [0.3, 1.0, 0.8], "color": "#8a7c8c", "ambient": "#766c9c", "rim": "#302050"}
WARM = {"dir": [0.5, 1.0, 0.6], "color": "#9c8a6c", "ambient": "#84786c", "rim": "#30281c"}
SKY = dict(sky="#cfe8ff", skyTop="#3f86e0", skyLift=0.15, fog=[40, 120], light=DAY)
SUNSET = dict(sky="#ffd0a0", skyTop="#6a6cc8", skyLift=0.1, fog=[40, 120], light=DUSK)
IN_ROOM = dict(sky="#2a2450", fog=[40, 120], light=ROOM)
IN_OFFICE = dict(sky="#3a3028", fog=[40, 120], light=WARM)


def shot(t, frm, look, fov=40, env=SKY, **kw):
    shots.append({"t": round(t, 3), "from": list(frm), "look": list(look), "fov": fov, **env, **kw})


# ======================= set A: the store car park (origin) =======================
A_END = T["office"]
props += [
    box((0, -0.06, 6), (60, 0.06, 26), "#5a5e68", tex=["tarmac", "#5a5e68", "#4a4e58"], repeat=[20, 9]),
    box((0, -0.03, -4.6), (60, 0.06, 3.4), "#d8d0c0", tex=["cobble", "#d8d0c0", "#b0a898"], repeat=[40, 2.2]),      # the pavement
    box((0, -0.01, -2.85), (60, 0.14, 0.18), "#f0ece0"),                                                           # the kerb
    box((0, 0, -9.4), (26, 5.6, 6), "#f0e2c8", tex=["bricks", "#f0e2c8", "#d8c8a8"], repeat=[13, 5.6]),              # the store
    box((0, 3.9, -6.38), (26, 1.7, 0.12), "#d8404c"),
    sign((-1.5, 4.1, -6.3), (6.4, 1.3, 0.06), "#d8404c", "#ffffff", "MEGA MART"),
    box((0, 5.6, -9.4), (26.6, 0.3, 6.4), "#b83440"),
    box((-1.5, 0, -6.36), (4.4, 3.0, 0.1), "#2a3040"),
    box((-2.6, 0.1, -6.3), (2.0, 2.8, 0.05), "#ffffff", tex=["glass", "#9fd0f0", "#3a4458"], repeat=[1, 1]),
    box((-0.4, 0.1, -6.3), (2.0, 2.8, 0.05), "#ffffff", tex=["glass", "#9fd0f0", "#3a4458"], repeat=[1, 1]),
    box((-1.5, 3.1, -5.6), (5.4, 0.14, 1.6), "#ffffff", tex=["stripes", "#f4f0e6", "#d8404c"], repeat=[1, 4]),      # the awning
    box((5.2, 0.7, -6.3), (3.6, 2.4, 0.05), "#ffffff", tex=["glass", "#9fd0f0", "#3a4458"], repeat=[2, 1]),
    box((-8.2, 0.7, -6.3), (3.6, 2.4, 0.05), "#ffffff", tex=["glass", "#9fd0f0", "#3a4458"], repeat=[2, 1]),
    sign((2.5, 0.9, -6.3), (1.5, 2.0, 0.05), "#fff4d8", "#d8404c", "SALE|50%|OFF"),
    sign((-5.2, 0.9, -6.3), (1.5, 2.0, 0.05), "#ffd23f", "#2a2420", "OPEN|24|HRS"),
    sign((9.2, 0.9, -6.3), (1.5, 2.0, 0.05), "#d8f0ff", "#2f5fa3", "FRESH|FRUIT"),
    box((-11.5, 0, -6.0), (1.1, 1.9, 0.8), "#3a78d8"), sign((-11.5, 0.9, -5.58), (0.8, 0.8, 0.03), "#d8f0ff", "#2a3550", "ICE"),      # vending
    box((7.4, 0, -4.6), (2.4, 0.9, 0.9), "#b0b8c8", tex=["fence", "#d0d4dc", "#8a90a0"], repeat=[3, 1]),                              # trolley bay
    box((3.9, 0, -5.9), (1.4, 0.45, 0.5), "#a87848", tex=["boards", "#a87848", "#8a5a3c"], repeat=[2, 1]),                             # a bench
    box((3.9, 0.45, -6.1), (1.4, 0.5, 0.1), "#a87848", tex=["boards", "#a87848", "#8a5a3c"], repeat=[2, 1]),
]
for x in (-9, -6, -3, 0, 3, 6, 9):                    # parking lines
    props.append(box((x, 0.005, 1.6), (0.14, 0.02, 4.2), "#f4f4f0"))
for x in (-4.4, 1.6, 4.6, -7.6):
    props.append(cyl((x, 0, -3.1), 0.13, 0.75, "#d8404c")); props.append(ball((x, 0.68, -3.1), 0.13, 0.2, "#f4f4f0"))
props += tree(-13.5, -4.2, 3.6) + tree(12.5, -4.0, 3.4, "#58a848") + tree(-16, 3, 4.0, "#3a9050") + tree(15, 4, 3.8)
props += bush(-6.6, -5.7, 0.55) + bush(1.3, -5.9, 0.5, "#58b060") + bush(10.6, -5.6, 0.6) + lamp(-9, -2.4) + lamp(9.5, -2.4)
props += car(-7.5, 1.4, "#3a78d8") + car(4.5, 1.6, "#e8b838") + car(7.5, 1.3, "#e8e8f0") + car(-1.5, 6.5, "#58a868", 90) + car(-10.5, 1.5, "#c85a48")
for i, (x, y, z, r) in enumerate([(-20, 14, -30, 5), (-6, 17, -34, 6.5), (10, 15, -32, 5.5), (24, 13, -30, 4.5), (36, 16, -20, 5), (-34, 15, -18, 5)]):
    props.append(ball((x, y, z), r, r * 0.55, "#ffffff", rz=r * 0.6, glow=0.55, outline=False))                  # clouds
# the flower cart: only while she is there
CART = dict(show=[0, T["room"]])
props += [box((1.75, 0.25, -4.25), (1.5, 0.7, 0.85), "#d8404c", **CART), box((1.75, 0.95, -4.25), (1.6, 0.06, 0.95), "#f0ece0", **CART),
          cyl((1.15, 0.15, -3.85), 0.16, 0.1, "#2a2d36", rot=[0, 0, 90], pivot=None, **CART), cyl((2.35, 0.15, -3.85), 0.16, 0.1, "#2a2d36", rot=[0, 0, 90], pivot=None, **CART),
          sign((1.75, 0.35, -3.8), (0.9, 0.5, 0.03), "#fff4d8", "#d8404c", "ROSES|$10", **CART)]
for i, (x, z, cols) in enumerate([(1.3, -4.3, ["#e83850", "#f87890"]), (1.75, -4.15, ["#f8d048", "#f8f8f8"]), (2.2, -4.3, ["#e83850", "#b048d8"]), (1.5, -4.5, ["#f87890", "#f8f8f8"]), (2.0, -4.5, ["#e83850", "#f8a030"])]):
    props += flowers(x, z, cols, n=6, r=0.2, y=1.0, **CART)
props += flowers(0.75, -4.6, ["#e83850", "#f87890", "#f8f8f8"], **CART) + flowers(2.85, -4.0, ["#f8d048", "#e83850"], **CART) + flowers(2.75, -4.75, ["#b048d8", "#f8f8f8"], **CART)
# later: one bucket knocked over and a few petals where the cart was
GONE = dict(show=[T["gone"], A_END])
props += [cyl((1.9, 0.2, -4.2), 0.2, 0.42, "#5a88d8", rot=[0, 0, 90], pivot=None, **GONE), ball((1.35, 0.0, -4.05), 0.1, 0.12, "#e83850", **GONE),
          ball((1.1, 0.0, -4.4), 0.07, 0.06, "#f87890", **GONE), ball((2.3, 0.0, -3.9), 0.07, 0.06, "#e83850", **GONE), ball((1.6, 0.0, -3.7), 0.06, 0.05, "#f87890", **GONE)]
# a stack of cash in his hand while he pays
props += [box((0.12, 1.12, -3.38), (0.3, 0.12, 0.16), "#58c070", show=[T["l2"], T["joy"]]), box((0.12, 1.24, -3.38), (0.3, 0.02, 0.05), "#f4f0e6", show=[T["l2"], T["joy"]])]

person("togi", (-0.55, 0, -3.35), 90, [{"t": 0, "do": "point", "expr": "happy"}, {"t": T["e0"], "do": "idle", "expr": "smug"}, {"t": T["l2"], "do": "handout", "expr": "happy"}, {"t": T["joy"], "do": "idle", "expr": "happy"}], (0, T["room"]), **TOGI)
person("lady", (1.05, 0, -3.45), -90, [{"t": 0, "do": "idle", "expr": "neutral"}, {"t": T["l1"], "do": "talk", "expr": "happy"}, {"t": T["l2"], "do": "shock", "expr": "shock"}, {"t": T["joy"], "do": "jumpcheer", "expr": "happy"}], (0, T["room"]), **LADY)
person("cam", (-2.0, 0, -2.5), 62, [{"t": 0, "do": "phone", "expr": "happy"}, {"t": T["l2"], "do": "phone", "expr": "shock"}], (0, T["room"]), **FRIEND)
for i, (x, z, f, do, ex) in enumerate([(-4.2, -4.4, 70, "idle", "happy"), (4.0, -5.2, -50, "phone", "neutral"), (3.2, -3.5, -85, "idle", "shock"), (-3.3, -5.4, 40, "wave", "happy"), (6.2, -4.0, -70, "clap", "happy")]):
    person(f"shop{i}", (x, 0, z), f, [{"t": 0, "do": do, "expr": ex}, {"t": T["l2"], "do": "shock" if i % 2 else do, "expr": "shock"}, {"t": T["joy"], "do": "clap", "expr": "happy"}], (0, T["room"]), body="f" if i % 2 else None, hairLen="long" if i % 2 else None)
person("walker", (9, 0, -4.2), -90, [{"t": 0, "do": "walk"}], (0, T["room"]), path=[{"t": 0, "at": [9, 0, -4.2], "face": -90}, {"t": T["room"], "at": [3.5, 0, -4.2], "face": -90, "linear": True}])

shot(0.0, (-0.6, 3.0, 4.2), (0.3, 1.25, -3.8), 46, to=(-0.4, 2.4, 2.6), place="MEGA MART CAR PARK")
shot(T["l0"] + 0.95, (-2.6, 1.9, -1.6), (0.9, 1.1, -3.5), 40)
shot(T["l1"] - 0.1, (-1.2, 1.5, -2.2), (1.05, 1.12, -3.45), 34)
shot(T["l2"] - 0.1, (1.5, 1.65, -1.6), (-0.55, 1.3, -3.35), 34, to=(1.4, 1.65, -1.75))
shot(T["l2"] + L[2] * 0.55, (-1.0, 1.75, -2.5), (1.05, 1.5, -3.45), 30, shake=0.012)
shot(T["joy"], (-1.3, 1.55, -2.0), (1.05, 1.2, -3.45), 36, to=(-1.2, 1.55, -2.1))
pops.append({"t": T["l2"] + 0.5, "dur": T["joy"] - T["l2"] - 0.5, "text": "$12,000", "color": "#58d080"})

# ======================= set B: his streaming room (x = 40) =======================
BX = 40
B = dict(show=[T["room"], T["gone"]])
props += [
    box((BX, -0.06, 0), (9, 0.06, 8), "#b08058", tex=["boards", "#b08058", "#8a5a3c"], repeat=[9, 2], **B),
    box((BX, 0, -3.2), (9, 4.2, 0.2), "#5a48a8", tex=["plaster", "#5a48a8", "#3a2c78"], repeat=[4, 1], **B),
    box((BX - 4.5, 0, 0), (0.2, 4.2, 8), "#4c3c98", tex=["plaster", "#4c3c98", "#3a2c78"], repeat=[4, 1], **B),
    box((BX + 4.5, 0, 0), (0.2, 4.2, 8), "#4c3c98", tex=["plaster", "#4c3c98", "#3a2c78"], repeat=[4, 1], **B),
    box((BX, 0.0, 0.4), (4.2, 0.03, 3.0), "#ffffff", tex=["diamond", "#e84878", "#f8a8c0"], repeat=[4, 3], **B),            # rug
    box((BX, 0.78, -1.6), (3.4, 0.08, 1.1), "#3a3048", **B), box((BX - 1.5, 0, -1.6), (0.12, 0.78, 0.9), "#2a2238", **B), box((BX + 1.5, 0, -1.6), (0.12, 0.78, 0.9), "#2a2238", **B),
    box((BX, 1.0, -1.95), (1.5, 0.9, 0.08), "#14141c", **B), sign((BX, 1.05, -1.9), (1.4, 0.8, 0.02), "#181830", "#ffd23f", "1 BILLION|VIEWS", glow=0.75, **B),
    box((BX - 1.35, 0.95, -1.85), (0.95, 0.7, 0.08), "#14141c", rot=[0, 22, 0], **B), sign((BX - 1.33, 1.0, -1.8), (0.85, 0.6, 0.02), "#10281c", "#58e088", "+$200K", rot=[0, 22, 0], glow=0.75, **B),
    box((BX + 1.35, 0.95, -1.85), (0.95, 0.7, 0.08), "#14141c", rot=[0, -22, 0], **B), sign((BX + 1.33, 1.0, -1.8), (0.85, 0.6, 0.02), "#281018", "#f87890", "LIVE|CHAT", rot=[0, -22, 0], glow=0.75, **B),
    box((BX, 0.86, -1.35), (0.9, 0.04, 0.3), "#e8e8f0", **B), box((BX + 0.75, 0.86, -1.3), (0.14, 0.05, 0.22), "#e8e8f0", **B), cyl((BX - 0.8, 0.86, -1.3), 0.07, 0.2, "#e84878", **B),
    box((BX, 0.0, -0.15), (0.75, 0.5, 0.7), "#2a2238", **B), box((BX, 0.5, 0.2), (0.75, 0.95, 0.12), "#e84878", **B),                # his chair
    box((BX, 3.6, -3.05), (8.6, 0.1, 0.1), "#f848c8", glow=0.9, outline=False, **B), box((BX, 0.12, -3.05), (8.6, 0.08, 0.1), "#48d8f8", glow=0.9, outline=False, **B),
    box((BX - 3.4, 0, -2.6), (1.6, 2.6, 0.6), "#3a3048", tex=["books", "#3a3048", "#2a2238"], repeat=[1, 1], **B),
    box((BX + 3.3, 0, -2.5), (1.5, 1.1, 0.7), "#3a3048", **B), cyl((BX + 3.3, 1.1, -2.5), 0.12, 0.4, "#ffd23f", **B), ball((BX + 3.3, 1.45, -2.5), 0.2, 0.22, "#ffd23f", glow=0.3, **B),
    sign((BX - 2.2, 2.3, -3.08), (1.1, 1.4, 0.03), "#181830", "#48d8f8", "GG|WP", **B), sign((BX + 2.0, 2.4, -3.08), (1.3, 1.0, 0.03), "#281018", "#ffd23f", "100M|SUBS", **B),
    box((BX + 3.2, 0, 1.4), (1.1, 0.5, 2.2), "#48a8d8", **B), box((BX + 3.75, 0.5, 1.4), (0.3, 0.6, 2.2), "#3a90c0", **B),              # couch
    cyl((BX - 3.6, 0, 1.2), 0.25, 0.5, "#c87848", **B),
] + [dict(p, **B) for p in bush(BX - 3.6, 1.2, 0.5)]
props[-1]["at"][1] = 0.45
person("togi2", (BX, 0, -0.15), 180, [{"t": T["room"], "do": "sit", "expr": "shock"}, {"t": T["l4"], "do": "sit", "expr": "happy"}, {"t": T["l5"] - 0.2, "do": "slump", "expr": "sad"}], (T["room"], T["gone"]), **TOGI)
person("friend2", (BX + 3.1, 0, 1.4), -90, [{"t": T["room"], "do": "drink", "expr": "happy"}, {"t": T["l5"], "do": "sit", "expr": "shock"}], (T["room"], T["gone"]), **dict(FRIEND, can="#58c070"))
shot(T["room"], (BX + 0.6, 2.0, 2.6), (BX, 1.25, -1.9), 40, IN_ROOM, to=(BX + 0.4, 1.9, 1.8), place="HIS ROOM")
shot(T["l4"] - 0.05, (BX + 0.6, 1.5, -1.5), (BX, 0.98, -0.15), 46, IN_ROOM)
shot(T["l4"] + L[4] * 0.55, (BX - 0.7, 1.7, -1.5), (BX, 1.28, -0.15), 42, IN_ROOM)
shot(T["l5"] - 0.15, (BX + 0.3, 1.4, -1.5), (BX, 0.95, -0.15), 38, IN_ROOM, to=(BX + 0.3, 1.4, -1.4))
pops.append({"t": T["l4"] + 0.7, "dur": T["l5"] - T["l4"] - 0.9, "text": "+$200,000", "color": "#58d080"})

# ======================= set C: back at the car park, at sunset =======================
person("togi3", (-3.2, 0, -3.5), 90, [{"t": T["gone"], "do": "walk", "expr": "happy"}, {"t": T["l6"] - 0.2, "do": "shrug", "expr": "sad"}], (T["gone"], T["office"]),
       path=[{"t": T["gone"], "at": [-3.2, 0, -3.5], "face": 90}, {"t": T["l6"] - 0.2, "at": [0.2, 0, -3.6], "face": 90, "linear": True}, {"t": T["office"], "at": [0.2, 0, -3.6], "face": 60}], **dict(TOGI, name="TOGI"))
person("sweeper", (5.0, 0, -4.6), -60, [{"t": T["gone"], "do": "wipe"}], (T["gone"], T["office"]))
shot(T["gone"], (3.6, 2.3, -0.4), (1.5, 0.35, -4.2), 40, SUNSET, to=(3.0, 1.9, -1.0), place="THE NEXT WEEK")
shot(T["l6"] - 0.1, (2.4, 1.6, -1.9), (0.2, 1.3, -3.6), 32, SUNSET)
pops.append({"t": T["l6"] + 0.9, "dur": T["office"] - T["l6"] - 1.0, "text": "GONE", "color": "#f05838"})

# ======================= set D: the private investigator's office (x = 80) =======================
DX = 80
D = dict(show=[T["office"], T["s2"]])
props += [
    box((DX, -0.06, 0), (9, 0.06, 9), "#a87848", tex=["boards", "#a87848", "#7a5234"], repeat=[9, 2], **D),
    box((DX, 0, -3.6), (9, 4.2, 0.2), "#e8d4a0", tex=["plaster", "#e8d4a0", "#8a5a3c"], repeat=[4, 1], **D),
    box((DX - 4.5, 0, 0), (0.2, 4.2, 9), "#dcc890", tex=["plaster", "#dcc890", "#8a5a3c"], repeat=[4, 1], **D),
    box((DX + 4.5, 0, 0), (0.2, 4.2, 9), "#dcc890", tex=["plaster", "#dcc890", "#8a5a3c"], repeat=[4, 1], **D),
    box((DX, 0.0, -0.9), (4.6, 0.03, 3.4), "#ffffff", tex=["diamond", "#a83838", "#d87858"], repeat=[5, 4], **D),
    box((DX, 0.0, -1.5), (2.6, 0.82, 1.0), "#7a4a2c", tex=["boards", "#8a5a3c", "#5a3a20"], repeat=[3, 1], **D), box((DX, 0.82, -1.5), (2.8, 0.06, 1.15), "#5a3a20", **D),
    cyl((DX - 0.95, 0.88, -1.4), 0.1, 0.05, "#2a2420", **D), cyl((DX - 0.95, 0.9, -1.4), 0.025, 0.4, "#c8a848", seg=6, **D), cone((DX - 0.95, 1.25, -1.4), 0.2, 0.22, "#58a868", glow=0.25, **D),
    box((DX + 0.2, 0.88, -1.35), (0.5, 0.02, 0.36), "#f4f0e6", **D), box((DX + 0.85, 0.88, -1.45), (0.28, 0.12, 0.22), "#2a2420", **D), cyl((DX - 0.4, 0.88, -1.2), 0.06, 0.13, "#f4f0e6", **D),
    sign((DX + 0.2, 0.9, -1.1), (0.34, 0.3, 0.02), "#f4f0e6", "#2a2420", "CASE|#47", rot=[-70, 0, 0], **D),
    box((DX, 0.0, -2.75), (0.8, 0.5, 0.7), "#3a2c20", **D), box((DX, 0.5, -3.05), (0.8, 1.0, 0.12), "#5a3a20", **D),                    # his chair
    box((DX - 0.55, 0, -0.1), (0.65, 0.45, 0.6), "#5a3a20", **D), box((DX - 0.55, 0.45, 0.17), (0.65, 0.7, 0.1), "#7a4a2c", **D),
    box((DX + 0.55, 0, -0.1), (0.65, 0.45, 0.6), "#5a3a20", **D), box((DX + 0.55, 0.45, 0.17), (0.65, 0.7, 0.1), "#7a4a2c", **D),
    box((DX - 2.6, 1.3, -3.46), (2.2, 1.5, 0.06), "#c89858", **D), sign((DX - 3.2, 1.9, -3.4), (0.5, 0.6, 0.02), "#f4f0e6", "#2a2420", "?", **D),
    sign((DX - 2.5, 2.0, -3.4), (0.55, 0.5, 0.02), "#fff4a8", "#c8303c", "WHO|IS|SHE", **D), sign((DX - 1.9, 1.5, -3.4), (0.5, 0.55, 0.02), "#d8f0ff", "#2f5fa3", "MAP", **D),
    box((DX - 2.9, 1.82, -3.39), (1.1, 0.03, 0.02), "#d82838", rot=[0, 0, -24], **D), box((DX - 2.2, 1.7, -3.39), (0.8, 0.03, 0.02), "#d82838", rot=[0, 0, 40], **D),
    box((DX + 2.3, 1.2, -3.46), (2.0, 1.8, 0.06), "#ffffff", tex=["glass", "#ffd8a0", "#5a3a20"], repeat=[2, 1], **D),                        # window
    sign((DX + 0.2, 2.5, -3.46), (1.5, 0.6, 0.04), "#2a2420", "#c8a848", "PRIVATE EYE", **D), cyl((DX - 0.8, 2.75, -3.46), 0.3, 0.05, "#f4f0e6", rot=[90, 0, 0], pivot=None, **D),
    box((DX + 3.7, 0, -2.6), (1.0, 1.5, 0.7), "#6a7888", **D), box((DX + 3.7, 1.5, -2.6), (0.7, 0.3, 0.5), "#c8a068", **D),
    box((DX - 3.8, 0, -1.0), (0.8, 2.6, 1.8), "#7a4a2c", tex=["books", "#7a4a2c", "#5a3a20"], repeat=[1, 1], **D),
    cyl((DX + 3.6, 0, 0.8), 0.25, 0.5, "#c87848", **D), cyl((DX - 3.4, 0, 1.6), 0.05, 1.9, "#3a2c20", seg=6, **D), ball((DX - 3.4, 1.75, 1.6), 0.22, 0.3, "#6b5a48", **D),
] + [dict(p, **D) for p in bush(DX + 3.6, 0.8, 0.5)]
props[-1]["at"][1] = 0.45
person("pi", (DX, 0, -2.6), 0, [{"t": T["office"], "do": "write", "expr": "neutral"}, {"t": T["l7"] + 0.5, "do": "sit", "expr": "neutral"}, {"t": T["l8"], "do": "sit", "expr": "smug"},
                                 {"t": T["l9"] + 0.9, "do": "sit", "expr": "shock"}, {"t": T["okay"], "do": "sit", "expr": "sad"}, {"t": T["laugh"], "do": "facepalm", "expr": "sad"}], (T["office"], T["search"]), **PI)
person("togi4", (DX - 0.55, 0, -0.15), 180, [{"t": T["office"], "do": "sit", "expr": "neutral"}, {"t": T["l9"], "do": "sit", "expr": "angry"}, {"t": T["hold"], "do": "sit", "expr": "angry"},
                                               {"t": T["laugh"], "do": "laughback", "expr": "happy"}], (T["office"], T["search"]), **dict(TOGI, name="TOGI"))
person("friend4", (DX + 0.55, 0, -0.15), 180, [{"t": T["office"], "do": "sit", "expr": "neutral"}, {"t": T["l9"] + 1.0, "do": "covermouth", "expr": "shock"}, {"t": T["laugh"], "do": "slapdesk", "expr": "happy"}], (T["office"], T["search"]), **FRIEND)
shot(T["office"], (DX + 2.4, 2.2, 1.7), (DX - 0.1, 0.85, -1.5), 44, IN_OFFICE, to=(DX + 1.9, 2.0, 1.3), place="PRIVATE INVESTIGATOR")
shot(T["l7"] + 0.6, (DX - 0.2, 1.5, -2.1), (DX - 0.55, 1.0, -0.15), 38, IN_OFFICE)
shot(T["l8"] - 0.1, (DX + 0.1, 1.45, -0.5), (DX, 1.05, -2.6), 36, IN_OFFICE)
shot(T["l9"] - 0.1, (DX - 0.35, 1.4, -1.9), (DX - 0.55, 1.02, -0.15), 30, IN_OFFICE, to=(DX - 0.38, 1.4, -1.7))
shot(T["l9"] + L[9] * 0.55, (DX + 2.2, 1.6, -2.2), (DX, 0.95, -0.2), 40, IN_OFFICE)
shot(T["hold"], (DX + 0.1, 1.45, -0.5), (DX, 1.05, -2.6), 34, IN_OFFICE, fov2=25, ease=False)
shot(T["laugh"], (DX + 2.3, 1.7, -2.2), (DX - 0.1, 0.9, -0.3), 44, IN_OFFICE, shake=0.01)
pops.append({"t": T["laugh"] + 0.15, "dur": 1.0, "text": "JOKING", "color": "#ffd23f"})

# ---- montage 1: the board. He pins her photo and runs the red string ----
person("pi_b", (DX - 2.5, 0, -2.75), 180, [{"t": T["search"], "do": "point", "expr": "smug"}], (T["search"], T["s2"]), **dict(PI, name=None))
shot(T["search"], (DX - 1.0, 1.9, 0.2), (DX - 2.5, 1.5, -3.4), 36, IN_OFFICE, to=(DX - 1.3, 1.85, -0.3))

# ---- montage 2: the drive (x = 120) ----
RX = 120
R = dict(show=[T["s2"], T["s3"]])
props += [box((RX, -0.06, 0), (80, 0.06, 40), "#7cc46a", tex=["meadow", "#7cc46a", "#f8d048"], repeat=[40, 20], **R),
          box((RX, -0.03, 0), (80, 0.06, 3.4), "#5a5e68", tex=["tarmac", "#5a5e68", "#4a4e58"], repeat=[30, 1.3], **R)]
for x in range(-30, 31, 3):
    props.append(box((RX + x, 0.005, 0), (1.3, 0.02, 0.14), "#f4f0c0", **R))
for i, x in enumerate(range(-26, 27, 4)):
    props += [dict(p, **R) for p in tree(RX + x, -3.4 - (i % 3) * 0.8, 3.0 + (i % 3) * 0.5, ["#3f9a4a", "#58a848", "#3a9050"][i % 3])]
    props += [dict(p, **R) for p in bush(RX + x + 2, -2.4 - (i % 2) * 0.5, 0.5)]
for x, z, r in [(-14, -22, 9), (4, -26, 12), (22, -22, 8), (-30, -24, 7)]:
    props.append(ball((RX + x, -r * 0.5, z), r, r, "#68b860", tex=["leaves", "#68b860", "#68b860"], repeat=[6, 3], outline=False, **R))
for i, (x, y, z, r) in enumerate([(-12, 12, -30, 5), (8, 14, -34, 6), (26, 11, -30, 4.5)]):
    props.append(ball((RX + x, y, z), r, r * 0.55, "#ffffff", rz=r * 0.6, glow=0.55, outline=False, **R))
CAR_PATH = [{"t": T["s2"], "at": [RX - 5, 0.28, 0.75]}, {"t": T["s3"], "at": [RX + 5, 0.28, 0.75]}]
props += [box((RX - 5, 0.28, 0.75), (3.6, 0.55, 1.7), "#6b5a48", path=CAR_PATH, **R),
          box((RX - 5, 0.83, 0.75), (1.9, 0.5, 1.5), "#ffffff", tex=["glass", "#9fd0f0", "#6b5a48"], repeat=[1, 1], path=[{"t": T["s2"], "at": [RX - 5.1, 0.83, 0.75]}, {"t": T["s3"], "at": [RX + 4.9, 0.83, 0.75]}], **R)]
for dx in (-1.1, 1.1):
    for dz in (-0.12, 1.62):
        props.append(cyl((RX, 0.32, 0), 0.32, 0.2, "#22242c", rot=[90, 0, 0], pivot=None, path=[{"t": T["s2"], "at": [RX - 5 + dx, 0.32, dz]}, {"t": T["s3"], "at": [RX + 5 + dx, 0.32, dz]}], **R))
shots.append({"t": round(T["s2"], 3), "from": [RX - 3.0, 2.2, 13.0], "to": [RX + 3.0, 2.2, 13.0], "look": [RX - 5, 1.6, 0.75], "look2": [RX + 5, 1.6, 0.75], "fov": 44, "ease": False, **SKY})

# ======================= set F: the old town market (x = 160) =======================
FX = 160
F = dict(show=[T["s3"], T["end"] + 1])
props += [box((FX, -0.06, 0), (40, 0.06, 30), "#d8c8a8", tex=["cobble", "#d8c8a8", "#a89878"], repeat=[26, 20], **F)]
HOUSES = [(-9.5, "#f0d0a0", "#c85a48", 5.0), (-4.6, "#f8e8c8", "#58a0c8", 5.8), (0.6, "#e8b8a0", "#8a5a3c", 4.8), (5.6, "#f4e0b0", "#58a868", 5.6), (10.6, "#e8c8d8", "#c85a48", 5.0)]
for i, (x, wall, roof, h) in enumerate(HOUSES):
    props += [box((FX + x, 0, -8.0), (4.8, h, 4), wall, tex=["plaster", wall, "#8a6a4c"], repeat=[2, 1], **F),
              box((FX + x, h, -8.0), (5.3, 0.5, 4.5), roof, tex=["shingle", roof, roof], repeat=[4, 1], **F),
              box((FX + x, h + 0.5, -8.0), (3.9, 0.5, 3.3), roof, tex=["shingle", roof, roof], repeat=[3, 1], **F),
              box((FX + x, h + 1.0, -8.0), (2.4, 0.45, 2.0), roof, tex=["shingle", roof, roof], repeat=[2, 1], **F),
              box((FX + x - 1.1, 0, -5.96), (1.1, 2.1, 0.08), "#7a4a2c", tex=["boards", "#8a5a3c", "#5a3a20"], repeat=[3, 1], **F),
              box((FX + x + 0.9, 1.1, -5.96), (1.3, 1.2, 0.06), "#ffffff", tex=["glass", "#a8d8f0", "#f4f0e6"], repeat=[1, 1], **F),
              box((FX + x + 0.9, 0.85, -5.85), (1.5, 0.22, 0.3), "#8a5a3c", **F),
              box((FX + x - 0.2, h * 0.62, -5.96), (1.1, 1.1, 0.06), "#ffffff", tex=["glass", "#a8d8f0", "#f4f0e6"], repeat=[1, 1], **F)]
    for k in range(3):
        props.append(ball((FX + x + 0.45 + k * 0.45, 1.05, -5.82), 0.16, 0.24, ["#e83850", "#f8d048", "#f87890"][(i + k) % 3], seg=8, **F))
# her new stall, with a striped awning
props += [box((FX + 0.6, 0, -3.3), (2.8, 0.9, 1.0), "#a87848", tex=["boards", "#a87848", "#7a5234"], repeat=[4, 1], **F),
          cyl((FX - 0.75, 0, -2.85), 0.05, 2.5, "#f4f0e6", seg=6, **F), cyl((FX + 1.95, 0, -2.85), 0.05, 2.5, "#f4f0e6", seg=6, **F),
          cyl((FX - 0.75, 0, -3.75), 0.05, 2.7, "#f4f0e6", seg=6, **F), cyl((FX + 1.95, 0, -3.75), 0.05, 2.7, "#f4f0e6", seg=6, **F),
          box((FX + 0.6, 2.5, -3.3), (3.2, 0.12, 1.5), "#ffffff", tex=["stripes", "#f4f0e6", "#e84870"], repeat=[1, 5], rot=[10, 0, 0], **F),
          sign((FX + 0.6, 0.2, -2.78), (1.5, 0.55, 0.03), "#fff4d8", "#e84870", "FLOWERS", **F)]
for i, (x, z, cols) in enumerate([(-0.4, -3.2, ["#e83850", "#f87890"]), (0.1, -3.35, ["#f8d048", "#f8f8f8"]), (0.6, -3.2, ["#b048d8", "#f87890"]), (1.1, -3.35, ["#e83850", "#f8a030"]), (1.6, -3.2, ["#f8f8f8", "#f8d048"])]):
    props += [dict(p, **F) for p in flowers(FX + x, z, cols, n=6, r=0.2, y=0.9)]
for x, z, cols in [(-1.3, -2.6, ["#e83850", "#f8f8f8"]), (2.5, -2.7, ["#f8d048", "#f87890"]), (-1.6, -3.5, ["#b048d8", "#f8d048"]), (2.7, -3.6, ["#e83850", "#f87890"])]:
    props += [dict(p, **F) for p in flowers(FX + x, z, cols)]
# the square: a fountain, benches, lamps, trees, bunting
props += [cyl((FX - 5.5, 0, 0.5), 1.5, 0.5, "#c8c0b0", seg=16, **F), cyl((FX - 5.5, 0.5, 0.5), 1.3, 0.04, "#68b8e8", seg=16, glow=0.3, outline=False, **F),
          cyl((FX - 5.5, 0, 0.5), 0.25, 1.4, "#c8c0b0", **F), ball((FX - 5.5, 1.3, 0.5), 0.5, 0.4, "#c8c0b0", **F),
          box((FX + 5.5, 0, -1.0), (1.6, 0.45, 0.5), "#a87848", tex=["boards", "#a87848", "#7a5234"], repeat=[2, 1], **F), box((FX + 5.5, 0.45, -1.22), (1.6, 0.5, 0.08), "#a87848", **F)]
props += [dict(p, **F) for p in tree(FX - 8.5, -4.6, 3.8) + tree(FX + 13.0, -4.4, 3.6, "#58a848") + lamp(FX - 2.6, -5.2) + lamp(FX + 3.9, -5.2) + bush(FX - 7.0, -5.3, 0.5) + bush(FX + 7.2, -5.3, 0.55, "#58b060")]
for i in range(15):
    props.append(box((FX - 7 + i, 4.3 - 0.4 * (1 - abs(i - 7) / 7) ** 0.5 * 0 - (0.05 * (7 - abs(i - 7))), -5.6), (0.4, 0.42, 0.02), ["#e84870", "#ffd23f", "#58a0c8", "#58c070"][i % 4], **F))
for i, (x, y, z, r) in enumerate([(-18, 15, -30, 5.5), (0, 17, -36, 6.5), (18, 14, -32, 5)]):
    props.append(ball((FX + x, y, z), r, r * 0.55, "#ffffff", rz=r * 0.6, glow=0.55, outline=False, **F))
# montage 3: the investigator asks at a door; a neighbour points the way
person("pi_c", (FX + 9.0, 0, -5.0), 80, [{"t": T["s3"], "do": "handout", "expr": "neutral"}], (T["s3"], T["town"]), **dict(PI, name=None))
person("neighbour", (FX + 10.3, 0, -5.3), -100, [{"t": T["s3"], "do": "point", "expr": "happy"}], (T["s3"], T["town"]), body="f", hairLen="bun", shirt="#58a0c8", shirtTex="dress", accent="#f4f0e6",
       path=[{"t": T["s3"], "at": [FX + 10.3, 0, -5.3], "face": -100}])
shot(T["s3"], (FX + 9.6, 1.6, -1.6), (FX + 9.65, 1.15, -5.2), 44, to=(FX + 9.6, 1.55, -1.9))
pops.append({"t": T["s3"] + 0.6, "dur": 0.85, "text": "FOUND HER", "color": "#58d080"})
# the reunion
person("lady2", (FX + 0.6, 0, -2.2), 20, [{"t": T["s3"], "do": "idle", "expr": "neutral"}, {"t": T["l11"], "do": "shock", "expr": "shock"}, {"t": T["l12"], "do": "idle", "expr": "sad"},
                                            {"t": T["cheque"], "do": "shock", "expr": "shock"}, {"t": T["hug"], "do": "jumpcheer", "expr": "happy"}], (T["s3"], T["end"] + 1),
       path=[{"t": T["s3"], "at": [FX + 0.6, 0, -2.2], "face": 20}, {"t": T["l11"], "at": [FX + 0.6, 0, -2.2], "face": 20}, {"t": T["l11"] + 0.4, "at": [FX + 0.6, 0, -2.2], "face": 90}, {"t": T["e14"], "at": [FX + 0.6, 0, -2.2], "face": 90}, {"t": T["hug"] + 0.3, "at": [FX + 0.6, 0, -2.2], "face": 50}], **dict(LADY, name="FLOWER LADY"))
person("togi5", (FX + 6.5, 0, -2.0), -90, [{"t": T["s3"], "do": "walk", "expr": "happy"}, {"t": T["l11"], "do": "idle", "expr": "happy"}, {"t": T["l13"], "do": "handout", "expr": "neutral"}, {"t": T["hug"], "do": "cheer", "expr": "happy"}], (T["town"], T["end"] + 1),
       path=[{"t": T["town"], "at": [FX + 6.5, 0, -2.0], "face": -90}, {"t": T["l11"], "at": [FX + 2.2, 0, -2.1], "face": -90, "linear": True}, {"t": T["e14"], "at": [FX + 2.2, 0, -2.1], "face": -90}, {"t": T["hug"] + 0.3, "at": [FX + 1.6, 0, -2.15], "face": -60}, {"t": T["end"] + 1, "at": [FX + 1.6, 0, -2.15], "face": -60}], **dict(TOGI, name="TOGI"))
person("friend5", (FX + 7.6, 0, -1.2), -80, [{"t": T["town"], "do": "walk"}, {"t": T["l11"], "do": "phone", "expr": "happy"}, {"t": T["hug"], "do": "clap", "expr": "happy"}], (T["town"], T["end"] + 1),
       path=[{"t": T["town"], "at": [FX + 7.6, 0, -1.2], "face": -80}, {"t": T["l11"], "at": [FX + 3.9, 0, -0.9], "face": -70, "linear": True}, {"t": T["end"] + 1, "at": [FX + 3.9, 0, -0.9], "face": -70}], **FRIEND)
for i, (x, z, f, do) in enumerate([(-2.6, -1.4, 80, "idle"), (-3.6, -2.8, 60, "phone"), (4.6, -4.2, -120, "idle"), (-6.4, -2.2, 100, "wave")]):
    person(f"town{i}", (FX + x, 0, z), f, [{"t": T["s3"], "do": do, "expr": "neutral"}, {"t": T["cheque"] + 0.5, "do": "shock", "expr": "shock"}, {"t": T["hug"], "do": "clap" if i % 2 else "cheer", "expr": "happy"}], (T["s3"], T["end"] + 1),
           body="f" if i % 2 == 0 else None, hairLen=["long", None, "bun", None][i])
# the cheque: in his hands, then hers
CHQ = [{"t": T["cheque"], "at": [FX + 1.72, 0.78, -2.12]}, {"t": T["react"], "at": [FX + 1.72, 0.78, -2.12]}, {"t": T["react"] + 0.3, "at": [FX + 1.25, 0.6, -2.0]}, {"t": T["e14"], "at": [FX + 1.25, 0.6, -2.0]}, {"t": T["hug"] + 0.3, "at": [FX + 1.1, 0.45, -1.75]}, {"t": T["end"] + 1, "at": [FX + 1.1, 0.45, -1.75]}]
props += [sign((FX + 1.72, 0.78, -2.12), (0.8, 0.42, 0.03), "#f4fff0", "#2a6a3a", "PAY HER|$300,000", rot=[0, 0, 0], path=CHQ, show=[T["cheque"], T["end"] + 1])]

shot(T["town"], (FX + 1.5, 3.4, 5.2), (FX + 1.4, 1.1, -3.0), 44, to=(FX + 1.5, 2.6, 3.4), place="THREE WEEKS LATER")
shot(T["l11"] - 0.1, (FX - 0.2, 1.6, -0.2), (FX + 2.2, 1.3, -2.1), 32)
shot(T["l12"] - 0.15, (FX + 2.9, 1.5, -0.4), (FX + 0.6, 1.12, -2.2), 30)
shot(T["l13"] - 0.1, (FX - 0.1, 1.6, -0.3), (FX + 2.2, 1.3, -2.1), 30)
shot(T["cheque"], (FX + 1.5, 1.3, 0.9), (FX + 1.65, 0.95, -2.12), 36, to=(FX + 1.5, 1.25, 0.6))
shot(T["react"], (FX + 2.9, 1.45, -0.6), (FX + 0.6, 1.15, -2.2), 26, shake=0.012)
shot(T["hug"], (FX + 1.05, 1.45, 1.3), (FX + 1.05, 1.1, -2.2), 42, to=(FX + 1.05, 1.6, 1.9))
shot(T["real"], (FX + 1.05, 1.6, 1.9), (FX + 1.05, 1.3, -2.2), 42, to=(FX + 1.05, 2.8, 5.0), look2=(FX + 1.05, 3.0, -4.0))
pops.append({"t": T["real"] + 0.3, "dur": 2.2, "text": "REAL CLIP HERE", "color": "#ffffff"})

lines = [{"t": T[f"l{i}"], "dur": round(L[i], 3), "who": who, "text": text} for i, (who, text) in enumerate(TEXT)]
scene = {
    "title": "Togi and the flower lady (pocket look, 3D)", "look": "pocket", "duration": round(T["end"], 3),
    "hook": "pov: tipping a flower lady $12,000 made you $200,000", "hookUntil": 3.2, "accent": "#ffd23f", "frame": "#3c78d8",
    "sky": "#cfe8ff", "light": DAY, "fog": [40, 120], "music": "chip",
    "cast": cast, "props": props, "shots": sorted(shots, key=lambda s: s["t"]), "lines": lines, "pops": pops, "T": T,
    "source": {"creator": "TOGI", "video": "https://www.youtube.com/watch?v=Sf3tZ3vuzss", "from": "0:00", "to": "3:03",
               "note": "practice only; lines 11 to 14 are written, not quoted; the last 2.5 s is the slot for his real footage"},
}
(HERE.parent / "togi-flower-lady-pocket.json").write_text(json.dumps(scene, indent=1))
print(json.dumps({k: round(v, 2) for k, v in T.items()}))
print(len(cast), "people,", len(props), "things,", len(shots), "shots")

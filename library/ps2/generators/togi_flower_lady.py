"""Practice scene from a long-form video: Togi and the flower lady (TOGI, "$1,000 TO $242,000 IN VEGAS", first 3 minutes).
He once paid a flower seller $12,000 for her cart, the clip made him about $200,000, he felt it was her money,
went back and she was gone, so he hired a private investigator. Writes ../togi-flower-lady.json.
Usage: python togi_flower_lady.py [voices.json]  (line lengths in seconds; defaults are estimates)."""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
EST = [1.5, 0.8, 1.5, 1.3, 2.2, 1.2, 1.9, 1.7, 1.4, 2.6, 0.7]
L = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {str(i): v for i, v in enumerate(EST)}
L = {int(k): float(v) for k, v in L.items()}


def box(at, size, color, **kw):
    return {"at": list(at), "size": list(size), "color": color, **kw}


def cyl(at, r, h, color, **kw):
    return {"shape": "cyl", "size": [r, h], "at": list(at), "color": color, "seg": kw.pop("seg", 8), **kw}


props, cast = [], []
SKINS = ["#e0ac85", "#c98e68", "#8d5a3b", "#f1c7a3", "#a8714f", "#e6b896", "#6e4630"]
HAIRS = ["#3a2718", "#141010", "#6b4a2a", "#20160f", "#b08a52", "#141010", "#2a1d14"]
SHIRTS = ["#2f5fa3", "#c8202f", "#3f8a4a", "#e0b43a", "#6b3fa3", "#d9d2c0", "#e07a3a"]


def person(pid, at, face, acts, show, **kw):
    i = len(cast)
    c = {"id": pid, "build": 1.0, "height": 1.0, "skin": SKINS[i % 7], "hair": HAIRS[(i * 3) % 7],
         "shirt": SHIRTS[i % 7], "pants": "#2a2d36", "shoes": "#141414", "shirtTex": "tee", "pantsTex": "jeans",
         "path": [{"t": show[0], "at": list(at), "face": face}], "acts": acts, "show": list(show)}
    c.update(kw)
    cast.append(c)
    return c


# ---------------- timeline: one held shot per line, lines about a second apart ----------------
T = {}
def line(k, at): T[f"l{k}"] = at; T[f"e{k}"] = at + L[k]; return at
T["lot"] = 0.0; line(0, 0.5)                                   # "How much for all of them?"
T["lady"] = T["e0"] + 0.4; line(1, T["lady"] + 0.25)           # "One sixty."
T["pay"] = T["e1"] + 0.45; line(2, T["pay"] + 0.25)            # "Here's twelve thousand."
T["joy"] = T["e2"] + 0.35; line(3, T["joy"] + 0.2)             # "Thank you! Thank you!"
T["room"] = T["e3"] + 0.5; line(4, T["room"] + 0.4)            # "That clip made me two hundred grand."
T["guilt"] = T["e4"] + 0.45; line(5, T["guilt"] + 0.25)        # "That's her money."
T["gone"] = T["e5"] + 0.5; line(6, T["gone"] + 0.5)            # "So I went back. She was gone."
T["office"] = T["e6"] + 0.6; line(7, T["office"] + 0.5)        # "I need you to find this lady."
T["ask"] = T["e7"] + 0.45; line(8, T["ask"] + 0.25)            # "And when we find her?"
T["joke"] = T["e8"] + 0.5; line(9, T["joke"] + 0.25)           # "Hunt her down, murder her, get the money back."
T["hold"] = T["e9"] + 0.2                                      # 2.4 s on the investigator's face, room tone only
T["okay"] = T["hold"] + 2.4; line(10, T["okay"] + 0.1)         # "...Okay."
T["payoff"] = T["e10"] + 0.5                                   # he laughs: the real plan on screen, the song
T["end"] = T["payoff"] + 2.8

# ---------------- set 1: the store car park, a bright afternoon (x = -60) ----------------
X = -60
ASPH = ["noise", "#4a4c52", "#3f4147"]
props += [
    box((X, -0.05, 4), (60, 0.05, 44), "#4a4c52", tex=ASPH, repeat=[20, 14]),
    box((X, -0.03, -8.6), (60, 0.05, 4.6), "#c9c4b8", tex=["tiles", "#c9c4b8", "#b0ab9f"], repeat=[30, 3]),        # the pavement
    box((X, 0, -16), (44, 7.5, 10), "#d9d2c0", tex=["brick", "#d9d2c0", "#c4bca8"], repeat=[12, 3]),               # the store
    box((X, 5.2, -10.95), (44, 2.3, 0.1), "#c8202f"),
    box((X - 2, 5.5, -10.88), (9, 1.7, 0.05), "#c8202f", tex=["text", "#c8202f", "#ffffff", "MEGA MART"], texFront=True),
    box((X + 9, 5.6, -10.88), (1.5, 1.5, 0.05), "#ffffff", tex=["text", "#ffffff", "#c8202f", "O"], texFront=True),
    box((X - 2, 0, -10.95), (6, 3.2, 0.1), "#20242c"),                                                           # the doors
    box((X - 3.5, 0.1, -10.88), (2.6, 2.9, 0.04), "#3b3a38", tex=["window", "#3b3a38", "#9fd0ff", "#ffffff"], texFront=True),
    box((X - 0.5, 0.1, -10.88), (2.6, 2.9, 0.04), "#3b3a38", tex=["window", "#3b3a38", "#9fd0ff", "#ffffff"], texFront=True),
    box((X - 2, 3.3, -10.2), (7, 0.15, 1.6), "#a81a27"),                                                         # the awning
    box((X + 7, 1.0, -10.9), (2.2, 2.6, 0.05), "#f4efe1", tex=["poster", "#f4efe1", "#c8202f", "SALE|50%|OFF"], texFront=True),
    box((X - 11, 1.0, -10.9), (2.2, 2.6, 0.05), "#ffd23f", tex=["poster", "#ffd23f", "#1d1d1d", "OPEN|24|HRS"], texFront=True),
    box((X + 13, 0.6, -10.9), (4, 3.2, 0.05), "#3b3a38", tex=["window", "#3b3a38", "#9fd0ff", "#ffffff"], texFront=True),
    box((X - 16, 0.6, -10.9), (4, 3.2, 0.05), "#3b3a38", tex=["window", "#3b3a38", "#9fd0ff", "#ffffff"], texFront=True),
]
for k in range(7):                       # red bollards by the doors, a bin, a bench, a row of carts
    props.append(cyl((X - 8 + k * 2, 0, -6.5), 0.22, 0.75, "#c8202f", seg=8))
props += [cyl((X + 5.2, 0, -9.6), 0.3, 0.9, "#3b3e45", seg=8), cyl((X + 5.2, 0.9, -9.6), 0.33, 0.08, "#2a2c31", seg=8),
          box((X + 9, 0.42, -9.8), (2.0, 0.08, 0.5), "#7a5a3a", tex=["wood", "#7a5a3a", "#684a2e"]),
          box((X + 8.2, 0, -9.8), (0.1, 0.42, 0.45), "#2b2d31"), box((X + 9.8, 0, -9.8), (0.1, 0.42, 0.45), "#2b2d31")]
for k in range(5):
    props += [box((X - 9 - k * 0.35, 0.45, -9.6), (0.3, 0.5, 0.75), "#c9ccd2", tex=["lines", "#c9ccd2", "#8f939c"]),
              box((X - 9 - k * 0.35, 1.0, -9.25), (0.3, 0.05, 0.05), "#c8202f")]
for row, z0 in enumerate((0.5, 9.5)):    # parking rows: white lines, cars in most bays, a lamp post per row
    for k in range(13):
        x = X - 18 + k * 3
        props.append(box((x, -0.02, z0), (0.12, 0.03, 5), "#e9e9e9", outline=False))
        if (k * 7 + row * 3) % 5 not in (0, 3) and not (row == 0 and 4 <= k <= 7):
            col = ["#c8202f", "#e9e9e9", "#2f5fa3", "#1c1d22", "#9aa0aa", "#3f8a4a", "#e0b43a"][(k * 3 + row) % 7]
            cx, cz = x + 1.5, z0 + (0.4 if k % 2 else -0.3)
            props += [box((cx, 0.3, cz), (1.8, 0.65, 4.0), col), box((cx, 0.95, cz + 0.2), (1.6, 0.6, 2.1), col),
                      box((cx, 1.0, cz - 0.86), (1.45, 0.45, 0.04), "#9fd0ff", glow=0.3), box((cx, 1.0, cz + 1.26), (1.45, 0.45, 0.04), "#9fd0ff", glow=0.3),
                      box((cx - 0.6, 0.55, cz - 2.01), (0.3, 0.16, 0.03), "#fff3b0", glow=0.7), box((cx + 0.6, 0.55, cz - 2.01), (0.3, 0.16, 0.03), "#fff3b0", glow=0.7)]
            for wx in (-0.88, 0.88):
                for wz in (-1.3, 1.3):
                    props.append(cyl((cx + wx, 0.32, cz + wz), 0.32, 0.2, "#141414", rot=[0, 0, 90], seg=8))
    props += [cyl((X + 3, 0, z0 + 3), 0.1, 7, "#8f939c", seg=6), box((X + 3, 7, z0 + 3), (1.8, 0.12, 0.3), "#8f939c"),
              cyl((X - 12, 0, z0 + 3), 0.1, 7, "#8f939c", seg=6), box((X - 12, 7, z0 + 3), (1.8, 0.12, 0.3), "#8f939c")]
for k, (x, z) in enumerate(((-14, -7.4), (-6.5, -7.2), (12, -7.4), (17, -7.2), (5.5, -7.3))):   # palm trees along the pavement
    props.append(cyl((X + x, 0, z), 0.16, 5.2 + (k % 2) * 0.8, "#8a6a46", seg=6))
    for a in range(5):
        props.append(box((X + x, 5.1 + (k % 2) * 0.8, z), (2.6, 0.12, 0.5), "#3f8a4a", rot=[(a % 2) * 14 - 7, a * 36, 14]))
props += [box((X + 24, 0, -2), (0.3, 4, 30), "#8f8c86"), box((X - 26, 0, 20), (10, 9, 8), "#b8b0a0", tex=["windows", "#b8b0a0", "#6f8fb0"], repeat=[3, 3]),
          box((X + 20, 0, 22), (12, 12, 8), "#a8b4c0", tex=["windows", "#a8b4c0", "#5f7f9f"], repeat=[4, 4]),
          box((X - 6, 0, 24), (9, 6, 6), "#d6c6a8", tex=["windows", "#d6c6a8", "#7f8fa0"], repeat=[3, 2])]
for k in range(6):                       # blocky clouds drifting, and the sun
    cx, cy, cz = X - 30 + k * 12, 15 + (k % 3) * 3, -40 - (k % 2) * 8
    for j in range(3):
        a = [cx + j * 2.2, cy + (j % 2) * 0.8, cz]
        props.append(box(a, (3.0 - j * 0.6, 1.4, 2.0), "#ffffff", glow=0.55, outline=False,
                         path=[{"t": 0, "at": a}, {"t": 30, "at": [a[0] + 5, a[1], a[2]]}]))
props.append(cyl((X + 16, 24, -52), 3.0, 0.3, "#fff3b0", glow=1.0, rot=[90, 0, 0], seg=12, outline=False))

# the flower lady's stall on the pavement: a shopping cart of roses, buckets, a hand-written sign
FX, FZ = X + 1.6, -7.6
STALL = (0, T["room"])                   # there in the first scene; gone when he comes back
def stall(p): p["show"] = list(STALL); props.append(p)
stall(box((FX, 0.5, FZ), (0.7, 0.5, 1.1), "#c9ccd2", tex=["lines", "#c9ccd2", "#8f939c"]))
stall(box((FX, 1.05, FZ + 0.6), (0.7, 0.05, 0.05), "#c8202f"))
for wx in (-0.3, 0.3):
    for wz in (-0.45, 0.45):
        stall(cyl((FX + wx, 0.08, FZ + wz), 0.08, 0.05, "#141414", rot=[0, 0, 90], seg=6))
        stall(box((FX + wx, 0.1, FZ + wz), (0.04, 0.4, 0.04), "#8f939c"))
ROSES = ["#e0263a", "#ff6f91", "#ffd23f", "#ffffff", "#e0263a", "#ff8fb0", "#c8202f"]
n = 0
for i in range(4):
    for j in range(6):
        x, z = FX - 0.26 + i * 0.17, FZ - 0.45 + j * 0.18
        h = 0.12 + ((i * 5 + j * 3) % 4) * 0.04
        stall(box((x, 1.0, z), (0.03, h, 0.03), "#3f8a4a", outline=False))
        stall(box((x, 1.0 + h, z), (0.11, 0.1, 0.11), ROSES[n % 7], glow=0.25)); n += 1
for b, (bx, bz) in enumerate(((0.9, 0.2), (1.25, -0.35), (-0.95, 0.1), (0.95, -0.9))):   # buckets of bunches
    stall(cyl((FX + bx, 0, FZ + bz), 0.2, 0.36, ["#2f5fa3", "#e9e9e9", "#3f8a4a", "#e0b43a"][b], seg=8))
    for i in range(5):
        dx, dz = [(0, 0), (0.1, 0.06), (-0.1, 0.05), (0.05, -0.1), (-0.06, -0.09)][i]
        stall(box((FX + bx + dx, 0.36, FZ + bz + dz), (0.03, 0.3 + (i % 3) * 0.05, 0.03), "#3f8a4a", outline=False))
        stall(box((FX + bx + dx, 0.66 + (i % 3) * 0.05, FZ + bz + dz), (0.1, 0.09, 0.1), ROSES[(b * 2 + i) % 7], glow=0.25))
stall(box((FX - 0.95, 0, FZ - 0.7), (0.06, 0.9, 0.06), "#8a6a46"))
stall(box((FX - 0.95, 0.9, FZ - 0.7), (0.9, 0.6, 0.04), "#f4efe1", tex=["poster", "#f4efe1", "#c8202f", "ROSES|$10"], texFront=True, rot=[0, 180, 0]))
# when he comes back: an empty pavement, one dropped rose and a paper sign on a bollard
props += [box((FX, 0.0, FZ), (0.03, 0.02, 0.3), "#3f8a4a", show=[T["gone"], T["office"]], outline=False),
          box((FX, 0.0, FZ + 0.17), (0.1, 0.06, 0.1), "#e0263a", show=[T["gone"], T["office"]])]

props.append(box((FX + 0.1, 1.1, FZ + 0.7), (0.2, 0.09, 0.11), "#3f8a4a", tex=["lines", "#3f8a4a", "#d9f2d0"], glow=0.3, show=[T["pay"], T["room"]],
                 path=[{"t": T["pay"], "at": [FX + 0.1, 1.1, FZ + 0.7]}, {"t": T["l2"] + 0.8, "at": [FX + 0.1, 1.1, FZ + 0.7]},
                       {"t": T["joy"], "at": [FX, 1.3, FZ - 0.45]}, {"t": T["room"], "at": [FX, 1.3, FZ - 0.45]}]))    # the stack of cash changes hands
lady = person("lady", (FX, 0, FZ - 0.8), 0, [
    {"t": 0, "do": "handout", "expr": "happy"}, {"t": T["lady"], "do": "talk", "expr": "happy"},
    {"t": T["pay"], "do": "idle", "expr": "neutral"}, {"t": T["l2"] + 0.8, "do": "shock", "expr": "shock"},
    {"t": T["joy"], "do": "jumpcheer", "expr": "happy"}], (0, T["room"]),
    name="FLOWER LADY", body="f", build=0.82, height=0.88, skin="#c98e68", hair="#141010", hairLen="long",
    shirt="#ff8fb0", pants="#3a4f7a", shoes="#e9e9e9", subColor="#ff8fb0")
togi_lot = person("togi", (FX + 0.1, 0, FZ + 1.15), 180, [
    {"t": 0, "do": "walk", "expr": "happy"}, {"t": 0.5, "do": "point", "expr": "happy"},
    {"t": T["lady"], "do": "idle", "expr": "happy"}, {"t": T["pay"], "do": "handout", "expr": "smug"},
    {"t": T["joy"], "do": "laugh", "expr": "happy"},
    {"t": T["gone"], "do": "walk", "expr": "neutral"}, {"t": T["gone"] + 1.0, "do": "shrug", "expr": "sad"}], (0, T["office"]),
    name="TOGI", build=1.35, height=1.04, skin="#e0ac85", hair="#20160f", shirt="#f2f2f2", shirtTex="tank", sleeves=False,
    pants="#1c1d22", pantsTex=None, shoes="#f2f2f2", chain="#ffd23f", subColor="#ffd23f",
    path=[{"t": 0, "at": [FX + 0.2, 0, FZ + 2.6], "face": 180}, {"t": 0.5, "at": [FX + 0.1, 0, FZ + 1.15], "face": 180},
          {"t": T["room"], "at": [FX + 0.1, 0, FZ + 1.15], "face": 180},
          {"t": T["gone"], "at": [FX + 0.2, 0, FZ + 3.6], "face": 180}, {"t": T["gone"] + 1.0, "at": [FX + 0.2, 0, FZ + 1.4], "face": 180},
          {"t": T["office"], "at": [FX + 0.2, 0, FZ + 1.4], "face": 180}])
person("cam", (FX - 1.5, 0, FZ + 2.0), 142, [{"t": 0, "do": "phone", "expr": "happy"}, {"t": T["joy"], "do": "phone", "expr": "shock"}],
       (0, T["room"]), build=1.05, shirt="#1c1d22", cap="#c8202f")                      # his friend filming on a phone
# shoppers with things to do: pushing carts, loading a boot, talking, a kid tugging an arm, a worker collecting carts
walkers = [((-9, -8.9), (9, -8.9), 90, "walk"), ((12, -8.6), (-10, -8.6), -90, "walk"), ((-4, 3), (-4, -8), 180, "carry"),
           ((7, -8.2), (7, 6), 0, "walk"), ((-14, 5), (-2, 5), 90, "run")]
for i, (a, b, f, do) in enumerate(walkers):
    for part, (t0, t1) in enumerate(((0, T["room"]), (T["gone"], T["office"]))):
        person(f"shopper{i}_{part}", (X + a[0], 0, a[1]), f, [{"t": t0, "do": do}], (t0, t1), build=0.9 + 0.08 * (i % 3),
               body="f" if i % 2 else None, plate="#c9a36a" if do == "carry" else None,
               path=[{"t": t0, "at": [X + a[0], 0, a[1]], "face": f},
                     {"t": t0 + 14, "at": [X + b[0], 0, b[1]], "face": f, "linear": True}])
for part, (t0, t1) in enumerate(((0, T["room"]), (T["gone"], T["office"]))):
    person(f"chat_a{part}", (X - 5.2, 0, -8.8), 80, [{"t": t0, "do": "talk", "expr": "happy"}], (t0, t1), body="f", hairLen="long")
    person(f"chat_b{part}", (X - 4.3, 0, -8.7), -100, [{"t": t0, "do": "laugh", "expr": "happy"}], (t0, t1))
    person(f"worker{part}", (X - 8.2, 0, -9.0), -90, [{"t": t0, "do": "wipe"}], (t0, t1), shirt="#c8202f", pants="#c2b280", cap="#c8202f")
    person(f"bench{part}", (X + 9, 0, -9.75), 0, [{"t": t0, "do": "phone"}], (t0, t1), build=0.95)
    person(f"wave{part}", (X + 4.6, 0, -4.2), -60, [{"t": t0, "do": "wave", "expr": "happy"}], (t0, t1), body="f")
person("gasp1", (FX - 2.2, 0, FZ + 1.6), 110, [{"t": 0, "do": "idle"}, {"t": T["l2"] + 0.8, "do": "shock", "expr": "shock"},
                                                 {"t": T["joy"], "do": "clap", "expr": "happy"}], (0, T["room"]), body="f", hairLen="long")
person("gasp2", (FX - 2.9, 0, FZ + 0.9), 100, [{"t": 0, "do": "phone"}, {"t": T["l2"] + 0.8, "do": "point", "expr": "shock"},
                                                 {"t": T["joy"], "do": "cheer", "expr": "happy"}], (0, T["room"]))

# ---------------- set 2: his room, screens glowing (x = 0) ----------------
X = 0
props += [
    box((X, -0.05, 0), (10, 0.05, 10), "#3a2f4a", tex=["planks", "#4a3a2a", "#3d2f22"], repeat=[5, 5]),
    box((X, 0, -3.5), (10, 4, 0.2), "#2a2440"), box((X - 4, 0, 0), (0.2, 4, 10), "#2e2746"), box((X + 4, 0, 0), (0.2, 4, 10), "#2e2746"),
    box((X, 0, 4.5), (10, 4, 0.2), "#2a2440"),
    box((X, 0.02, 0.4), (3.4, 0.02, 2.4), "#6b3fa3", tex=["checker", "#6b3fa3", "#5a3490"], repeat=[6, 4]),                 # a rug
    box((X, 0.78, -2.6), (3.4, 0.08, 1.1), "#1c1d22"), box((X - 1.6, 0, -2.6), (0.1, 0.78, 1.0), "#2b2d31"), box((X + 1.6, 0, -2.6), (0.1, 0.78, 1.0), "#2b2d31"),
    box((X, 1.0, -3.0), (1.5, 0.85, 0.06), "#111318"), box((X, 1.05, -2.96), (1.38, 0.74, 0.02), "#ffffff", glow=0.9,
        tex=["poster", "#16121f", "#ffd23f", "1 BILLION|VIEWS"], texFront=True),
    box((X - 1.25, 1.0, -2.9), (0.9, 0.6, 0.05), "#111318", rot=[0, 25, 0]),
    box((X - 1.25, 1.04, -2.86), (0.8, 0.5, 0.02), "#3fe07a", glow=0.9, tex=["text", "#10241a", "#3fe07a", "+$200K"], texFront=True, rot=[0, 25, 0]),
    box((X + 1.25, 1.0, -2.9), (0.9, 0.6, 0.05), "#111318", rot=[0, -25, 0]),
    box((X + 1.25, 1.04, -2.86), (0.8, 0.5, 0.02), "#ff6f91", glow=0.9, tex=["lines", "#2a1020", "#ff6f91"], texFront=True, rot=[0, -25, 0]),
    box((X, 0.86, -2.35), (0.9, 0.03, 0.3), "#2a2c31"), box((X + 0.7, 0.86, -2.35), (0.12, 0.04, 0.18), "#c8202f", glow=0.5),
    cyl((X - 0.9, 0.86, -2.3), 0.06, 0.2, "#3fe07a", glow=0.4, seg=6),                                                    # an energy drink
    box((X, 0.02, -1.6), (0.55, 0.45, 0.55), "#1c1d22"), box((X, 0.47, -1.9), (0.55, 0.95, 0.1), "#1c1d22"),              # the gaming chair
    box((X, 0.6, -1.84), (0.12, 0.8, 0.02), "#c8202f"), box((X + 1.15, 0.02, -0.9), (0.4, 0.45, 0.4), "#4a4c52"),
    box((X, 3.3, -3.38), (8, 0.08, 0.04), "#ff3fd0", glow=1.0, outline=False), box((X, 0.1, -3.38), (8, 0.06, 0.04), "#3fd0ff", glow=1.0, outline=False),
    box((X - 3.88, 1.2, -1.0), (0.04, 1.6, 1.2), "#f4efe1", tex=["poster", "#16121f", "#ff4b3e", "ROAD|TO|$10M"], texFront=True, rot=[0, 90, 0]),
    box((X + 3.88, 1.4, -1.5), (0.04, 1.3, 1.9), "#3b3a38", tex=["window", "#3b3a38", "#ffb48a", "#ffffff"], texFront=True, rot=[0, -90, 0]),
    box((X + 3.3, 0, 1.6), (0.9, 2.2, 1.8), "#4a3a2a", tex=["books", "#4a3a2a", "#2a1f16"], repeat=[2, 2], rot=[0, -90, 0]),
    box((X - 3.2, 0, 1.8), (1.2, 0.5, 2.2), "#3f8a4a"), box((X - 3.5, 0.5, 1.8), (0.4, 0.6, 2.2), "#3f8a4a"),            # a couch
    cyl((X - 3.2, 0, -2.8), 0.22, 0.4, "#c9a36a", seg=8), box((X - 3.2, 0.4, -2.8), (0.7, 1.1, 0.7), "#3f8a4a"),         # a plant
    box((X + 2.6, 0, -2.9), (0.9, 0.9, 0.7), "#1c1d22"), box((X + 2.6, 0.9, -2.9), (0.5, 0.5, 0.5), "#ffd23f", glow=0.4), # a trophy on a safe
]
for i in range(9):                       # stacks of cash on the desk and floor, a play button on the wall
    props.append(box((X + 0.9 + (i % 3) * 0.22, 0.86 + (i // 3) * 0.07, -2.75), (0.2, 0.07, 0.11), "#3f8a4a", tex=["lines", "#3f8a4a", "#d9f2d0"]))
props += [box((X - 2.2, 2.3, -3.38), (0.9, 0.62, 0.04), "#c9ccd2"), box((X - 2.2, 2.45, -3.35), (0.3, 0.3, 0.02), "#c8202f", glow=0.4),
          box((X + 2.3, 2.3, -3.38), (0.9, 0.62, 0.04), "#ffd23f"), box((X + 2.3, 2.45, -3.35), (0.3, 0.3, 0.02), "#c8202f", glow=0.4)]
person("togi_room", (X, 0, -1.6), 0, [
    {"t": T["room"], "do": "phone", "expr": "shock"}, {"t": T["l4"] + 0.9, "do": "slapdesk", "expr": "happy"},
    {"t": T["guilt"], "do": "sit", "expr": "sad"}], (T["room"], T["gone"]),
    name="TOGI", build=1.35, height=1.04, skin="#e0ac85", hair="#20160f", shirt="#f2f2f2", shirtTex="tank", sleeves=False,
    pants="#1c1d22", pantsTex=None, shoes="#f2f2f2", chain="#ffd23f", subColor="#ffd23f")
cast[-1]["acts"][0]["do"] = "sit"
person("editor", (X + 1.15, 0, -0.9), -20, [{"t": T["room"], "do": "write"}, {"t": T["l4"] + 0.9, "do": "clap", "expr": "happy"},
                                          {"t": T["guilt"], "do": "sit", "expr": "shock"}], (T["room"], T["gone"]), cap="#1c1d22")
person("friend_room", (X - 1.2, 0, -1.1), 25, [{"t": T["room"], "do": "curl"}, {"t": T["l4"] + 0.9, "do": "jumpcheer", "expr": "happy"},
                                                 {"t": T["guilt"], "do": "shrug", "expr": "neutral"}], (T["room"], T["gone"]),
       build=1.2, dumbbells=True, shirt="#1c1d22")

# ---------------- set 3: the private investigator's office (x = 60) ----------------
X = 60
props += [
    box((X, -0.05, 0), (9, 0.05, 9), "#5a4632", tex=["planks", "#5a4632", "#4a3826"], repeat=[5, 5]),
    box((X, 0, -3.2), (9, 3.6, 0.2), "#c9b68f", tex=["wood", "#b8a47c", "#a8946c"], repeat=[6, 1]),
    box((X - 3.6, 0, 0), (0.2, 3.6, 9), "#d6c6a0"), box((X + 3.6, 0, 0), (0.2, 3.6, 9), "#d6c6a0"), box((X, 0, 4), (9, 3.6, 0.2), "#d6c6a0"),
    box((X, 0.02, 0.2), (3.6, 0.02, 2.6), "#7b2430", tex=["checker", "#7b2430", "#68202a"], repeat=[6, 4]),
    box((X, 0.78, -1.3), (2.6, 0.1, 1.1), "#6b4f35", tex=["wood", "#6b4f35", "#5c432c"], repeat=[2, 1]),                   # the desk
    box((X - 1.15, 0, -1.3), (0.25, 0.78, 1.0), "#5c432c"), box((X + 1.15, 0, -1.3), (0.25, 0.78, 1.0), "#5c432c"),
    box((X, 0.1, -0.85), (2.0, 0.6, 0.05), "#5c432c"),
    box((X, 0.02, -2.2), (0.7, 0.45, 0.7), "#3a2718"), box((X, 0.47, -2.5), (0.7, 1.1, 0.12), "#3a2718"),                # his leather chair
    box((X - 0.45, 0.02, 0.15), (0.55, 0.45, 0.55), "#4a4c52"), box((X - 0.45, 0.47, 0.42), (0.55, 0.6, 0.08), "#4a4c52"),  # the client chairs
    box((X + 0.75, 0.02, 0.15), (0.55, 0.45, 0.55), "#4a4c52"), box((X + 0.75, 0.47, 0.42), (0.55, 0.6, 0.08), "#4a4c52"),
    # the wall behind him: a pin board with photos and red string, a licence, the name on frosted glass
    box((X - 1.6, 1.4, -3.08), (2.2, 1.5, 0.05), "#b08a52", tex=["noise", "#b08a52", "#a07a44"], texFront=True),
    box((X + 1.9, 1.6, -3.08), (0.8, 1.0, 0.04), "#f4efe1", tex=["poster", "#f4efe1", "#1d1d1d", "PRIVATE|EYE|LIC."], texFront=True),
    box((X + 3.48, 1.2, 0.6), (0.04, 1.8, 2.6), "#3b3a38", tex=["window", "#3b3a38", "#ffd9a0", "#ffffff"], texFront=True, rot=[0, -90, 0]),
    box((X - 3.48, 0, 1.6), (0.06, 2.3, 1.1), "#7a5a3a", tex=["wood", "#7a5a3a", "#684a2e"], rot=[0, 90, 0]),            # the door
    box((X - 3.44, 1.3, 1.6), (0.03, 0.8, 0.8), "#cfe3ee", glow=0.4, tex=["poster", "#cfe3ee", "#1d1d1d", "PRIVATE|INVEST-|IGATOR"], texFront=True, rot=[0, 90, 0]),
    # on the desk: a lamp, a phone, coffee, a magnifier, a folder with her picture, a name plate
    cyl((X - 1.0, 0.88, -1.5), 0.1, 0.03, "#2b2d31", seg=8), cyl((X - 1.0, 0.9, -1.5), 0.02, 0.4, "#2b2d31", seg=6),
    box((X - 0.9, 1.3, -1.45), (0.34, 0.14, 0.2), "#3f8a4a", glow=0.5), box((X - 0.9, 0.885, -1.3), (0.5, 0.01, 0.4), "#fff3c4", glow=0.6, outline=False),
    box((X + 0.95, 0.88, -1.55), (0.28, 0.1, 0.22), "#1c1d22"), box((X + 0.95, 0.98, -1.55), (0.3, 0.05, 0.08), "#1c1d22"),
    cyl((X + 0.5, 0.88, -1.1), 0.05, 0.11, "#f2f2f2", seg=8), cyl((X + 0.5, 0.985, -1.1), 0.04, 0.01, "#3a2718", seg=8),
    box((X, 0.885, -1.05), (0.5, 0.012, 0.36), "#d9b76a"), box((X + 0.02, 0.9, -1.05), (0.22, 0.01, 0.26), "#ff8fb0", glow=0.3),
    cyl((X - 0.45, 0.89, -1.0), 0.07, 0.015, "#9fd0ff", glow=0.4, seg=8), box((X - 0.45, 0.89, -0.88), (0.03, 0.015, 0.14), "#2b2d31"),
    box((X + 0.1, 0.88, -0.84), (0.6, 0.1, 0.05), "#1c1d22", tex=["text", "#1c1d22", "#ffd23f", "CHRIS P.I."], texFront=True, rot=[0, 180, 0]),
    cyl((X + 1.9, 0, -2.8), 0.04, 1.75, "#3a2718", seg=6), box((X + 1.9, 1.25, -2.7), (0.5, 0.5, 0.25), "#8a7a5a"),         # a trench coat on a stand
    cyl((X + 1.9, 1.78, -2.8), 0.2, 0.1, "#5a4a32", seg=8),
    cyl((X - 3.0, 0, -2.6), 0.22, 0.4, "#c9a36a", seg=8), box((X - 3.0, 0.4, -2.6), (0.7, 1.2, 0.7), "#3f8a4a"),
    box((X, 3.3, 0), (0.1, 0.25, 0.1), "#2b2d31"), box((X, 3.2, 0), (1.3, 0.06, 0.16), "#5c432c", rot=[0, 30, 0]),       # a ceiling fan
    box((X, 3.2, 0), (1.3, 0.06, 0.16), "#5c432c", rot=[0, 120, 0]),
]
for k in range(3):                       # filing cabinets with open drawers, boxes of case files
    props += [box((X + 3.1, 0, -2.2 + k * 0.62), (0.6, 1.4, 0.6), "#8f939c"), box((X + 2.78, 1.0, -2.2 + k * 0.62), (0.04, 0.3, 0.5), "#c9ccd2"),
              box((X + 2.78, 0.5, -2.2 + k * 0.62), (0.04, 0.3, 0.5), "#c9ccd2"),
              box((X - 2.9, k * 0.34, 3.2), (0.6, 0.32, 0.45), "#c9a36a"), box((X - 2.9, k * 0.34 + 0.2, 2.97), (0.3, 0.1, 0.02), "#f4efe1")]
PHOTOS = [(-2.4, 1.9, "#ff8fb0"), (-1.9, 2.5, "#9fd0ff"), (-1.3, 1.8, "#ffd23f"), (-0.8, 2.4, "#f4efe1"), (-2.3, 2.5, "#f4efe1"), (-1.6, 2.1, "#e0263a")]
for i, (px, py, col) in enumerate(PHOTOS):
    props += [box((X + px, py, -3.04), (0.3, 0.3, 0.02), col, glow=0.2), box((X + px, py + 0.3, -3.02), (0.04, 0.04, 0.02), "#c8202f", glow=0.5)]
    if i:
        a, b = PHOTOS[i - 1], PHOTOS[i]
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.3
        ln = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
        props.append(box((X + mx, my, -3.03), (ln, 0.02, 0.01), "#e0263a", glow=0.5, outline=False,
                         rot=[0, 0, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))]))
for z in (-0.4, 0.5, 1.4):               # blinds: bars of late sun across the floor
    props.append(box((X + 2.2, 0.03, z), (2.2, 0.01, 0.35), "#ffe2a0", glow=0.5, outline=False))

person("pi", (X, 0, -2.15), 0, [
    {"t": T["office"], "do": "write", "expr": "neutral"}, {"t": T["l7"] + 0.6, "do": "sit", "expr": "neutral"},
    {"t": T["ask"], "do": "sit", "expr": "happy"}, {"t": T["e8"], "do": "sit", "expr": "happy"},
    {"t": T["l9"] + 1.0, "do": "sit", "expr": "shock"}, {"t": T["payoff"], "do": "covermouth", "expr": "sad"}], (T["office"], T["end"] + 1),
    name="INVESTIGATOR", build=1.05, skin="#f1c7a3", hair="#6b4a2a", shirt="#7a6a52", shirtTex=None, sleeves="long",
    pants="#3a2718", pantsTex=None, beard="#6b4a2a", subColor="#8fe3ff")
person("togi_office", (X - 0.45, 0, 0.1), 180, [
    {"t": T["office"], "do": "sit", "expr": "neutral"}, {"t": T["l7"], "do": "handout", "expr": "neutral"},
    {"t": T["ask"], "do": "sit", "expr": "neutral"}, {"t": T["joke"], "do": "sit", "expr": "angry"},
    {"t": T["hold"], "do": "sit", "expr": "neutral"}, {"t": T["payoff"], "do": "laughback", "expr": "happy"}], (T["office"], T["end"] + 1),
    name="TOGI", build=1.35, height=1.04, skin="#e0ac85", hair="#20160f", shirt="#f2f2f2", shirtTex="tank", sleeves=False,
    pants="#1c1d22", pantsTex=None, shoes="#f2f2f2", chain="#ffd23f", subColor="#ffd23f")
cast[-1]["acts"][1] = {"t": T["l7"], "do": "sit", "expr": "happy"}
person("friend", (X + 0.75, 0, 0.1), 180, [
    {"t": T["office"], "do": "sit", "expr": "happy"}, {"t": T["joke"], "do": "covermouth", "expr": "happy"},
    {"t": T["hold"], "do": "lookout", "expr": "shock"}, {"t": T["payoff"], "do": "slapdesk", "expr": "happy"}], (T["office"], T["end"] + 1),
    build=1.05, shirt="#1c1d22", cap="#c8202f")
person("clerk", (X + 2.5, 0, -1.4), 90, [{"t": T["office"], "do": "wipe"}, {"t": T["l9"] + 1.0, "do": "shock", "expr": "shock"},
                                        {"t": T["payoff"], "do": "shrug"}], (T["office"], T["end"] + 1), body="f", hairLen="long", shirt="#3a4f7a")

# ---------------- camera ----------------
DAY = {"skyTop": "#2f6fd1", "skyLift": 0.2, "sky": "#d6ecff", "fog": [34, 95], "light": {"dir": [0.45, 1.0, 0.7], "color": "#fff3d6", "ambient": "#9aa2b8", "rim": "#3a4a70"}}
EVE = {"skyTop": "#3a4f9a", "skyLift": 0.2, "sky": "#ffc9a0", "fog": [30, 90], "light": {"dir": [0.7, 0.6, 0.7], "color": "#ffd9a8", "ambient": "#9a94b0", "rim": "#ff9a5a"}}
NEON = {"sky": "#241e38", "fog": [12, 36], "light": {"dir": [0.2, 0.8, 0.9], "color": "#e8dcff", "ambient": "#8a7ab8", "rim": "#ff3fd0"}}
OFFICE = {"sky": "#e8d8b0", "fog": [14, 40], "light": {"dir": [-0.8, 0.9, 0.5], "color": "#ffe8c0", "ambient": "#a8a0a0", "rim": "#6a4a40"}}
LX = -60 + 1.6
PI_FACE = dict(**{"from": [60 - 0.15, 1.3, -0.3], "to": [60 - 0.13, 1.3, -0.35]}, look=[60, 1.22, -2.15], fov=42, **OFFICE)
TOGI_FACE = dict(**{"from": [60 + 0.15, 1.25, -1.5], "to": [60 + 0.13, 1.25, -1.45]}, look=[60 - 0.45, 1.3, 0.1], fov=46, **OFFICE)
shots = [
    dict(t=0.0, **{"from": [LX + 3.6, 1.7, FZ + 2.6], "to": [LX + 3.1, 1.6, FZ + 2.1]}, look=[LX, 0.95, FZ + 0.5], fov=62, **DAY),
    dict(t=T["lady"], **{"from": [LX + 1.15, 1.6, FZ + 0.75], "to": [LX + 1.1, 1.6, FZ + 0.7]}, look=[LX, 1.22, FZ - 0.8], fov=40, **DAY),
    dict(t=T["pay"], **{"from": [LX - 1.0, 1.55, FZ - 0.5], "to": [LX - 0.95, 1.55, FZ - 0.45]}, look=[LX + 0.1, 1.4, FZ + 1.15], fov=48, **DAY),
    dict(t=T["joy"], **{"from": [LX + 3.3, 1.2, FZ + 2.3], "to": [LX + 3.1, 1.25, FZ + 2.1]}, look=[LX - 0.1, 1.1, FZ - 0.1], fov=56, **DAY),
    dict(t=T["room"], **{"from": [0.5, 1.5, 2.7], "to": [0.4, 1.45, 2.3]}, look=[0, 1.1, -1.6], fov=58, **NEON),
    dict(t=T["guilt"], **{"from": [0.2, 1.28, -0.2], "to": [0.18, 1.28, -0.3]}, look=[0, 1.2, -1.6], fov=40, **NEON),
    dict(t=T["gone"], **{"from": [LX + 3.6, 1.8, FZ + 3.4], "to": [LX + 3.2, 1.7, FZ + 2.9]}, look=[LX, 0.8, FZ + 0.3], fov=56, **EVE),
    dict(t=T["office"], **{"from": [60 + 1.5, 1.8, 2.9], "to": [60 + 1.35, 1.75, 2.6]}, look=[60 + 0.1, 1.0, -1.2], fov=58, **OFFICE),
    dict(t=T["ask"], **PI_FACE),
    dict(t=T["joke"], **TOGI_FACE),
    dict(t=T["hold"], **{**PI_FACE, "fov": 40, "to": [60 - 0.1, 1.28, -0.75]}),
    dict(t=T["payoff"], **{"from": [60 + 1.45, 1.6, -2.8], "to": [60 + 1.4, 1.6, -2.7]}, look=[60 - 0.1, 1.05, -0.9], fov=66, **OFFICE),
]

lines = [
    {"t": T["l0"], "dur": L[0] + 0.2, "who": "togi", "text": "How much for all of them?"},
    {"t": T["l1"], "dur": L[1] + 0.2, "who": "lady", "text": "One sixty."},
    {"t": T["l2"], "dur": L[2] + 0.2, "who": "togi", "text": "Here's twelve thousand.", "say": "Here's twelve thousand."},
    {"t": T["l3"], "dur": L[3] + 0.2, "who": "lady", "text": "Thank you! Thank you!"},
    {"t": T["l4"], "dur": L[4] + 0.2, "who": "togi_room", "text": "That clip made me two hundred grand."},
    {"t": T["l5"], "dur": L[5] + 0.2, "who": "togi_room", "text": "That's her money."},
    {"t": T["l6"], "dur": L[6] + 0.2, "who": "togi", "text": "So I went back. She was gone."},
    {"t": T["l7"], "dur": L[7] + 0.2, "who": "togi_office", "text": "I need you to find this lady."},
    {"t": T["l8"], "dur": L[8] + 0.2, "who": "pi", "text": "And when we find her?"},
    {"t": T["l9"], "dur": L[9] + 0.2, "who": "togi_office", "text": "Hunt her down, murder her, get the money back."},
    {"t": T["l10"], "dur": L[10] + 0.3, "who": "pi", "text": "...Okay."},
]
pops = [
    {"t": T["l2"] + 0.5, "dur": T["room"] - T["l2"] - 0.6, "text": "$12,000", "color": "#3fe07a"},
    {"t": T["room"] + 0.2, "dur": 1.2, "text": "1 BILLION VIEWS", "color": "#ffffff"},
    {"t": T["l4"] + 0.9, "dur": T["guilt"] - T["l4"] - 0.95, "text": "+$200,000", "color": "#3fe07a"},
    {"t": T["gone"] + 1.0, "dur": T["office"] - T["gone"] - 1.1, "text": "GONE", "color": "#ff4b3e"},
    {"t": T["payoff"] + 0.25, "dur": T["end"] - T["payoff"] - 0.25, "text": "$300,000 FOR HER", "color": "#ffd23f"},
]

scene = {
    "title": "Togi and the flower lady (practice from his long-form video)",
    "duration": round(T["end"], 3), "layout": "full", "wobble": 1, "vignette": 0.18, "scanlines": 0.07,
    "shadowLift": "#241e38", "ink": "#16121f", "outline": 0.012,
    "hook": "pov: you paid a flower lady $12,000 and it made you $200,000", "hookUntil": 4,
    "accent": "#ffd23f", "sky": DAY["sky"], "light": DAY["light"], "fog": DAY["fog"],
    "cast": cast, "props": props, "shots": shots, "lines": lines, "pops": pops,
    "narrator": "togi", "T": T,
    "source": {"creator": "TOGI", "video": "https://www.youtube.com/watch?v=Sf3tZ3vuzss", "from": "0:00", "to": "3:03"},
}
(HERE.parent / "togi-flower-lady.json").write_text(json.dumps(scene, indent=1))
print(json.dumps({k: round(v, 2) for k, v in T.items()}))
print(len(cast), "people,", len(props), "props")

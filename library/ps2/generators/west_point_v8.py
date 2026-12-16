"""West Point remake: bright, busy, every frame doing something. Writes ../west-point-chem-teacher-v8.json.
Usage: python west_point_v8.py [voices.json]  (line lengths in seconds; defaults are estimates)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
L = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {str(i): 1.4 for i in range(10)}
L = {int(k): float(v) for k, v in L.items()}

def box(at, size, color, **kw):
    return {"at": list(at), "size": list(size), "color": color, **kw}

def cyl(at, r, h, color, **kw):
    return {"shape": "cyl", "size": [r, h], "at": list(at), "color": color, "seg": kw.pop("seg", 8), **kw}

props, cast = [], []
SKINS = ["#e0ac85", "#c98e68", "#8d5a3b", "#f1c7a3", "#a8714f", "#e6b896", "#6e4630"]
HAIRS = ["#3a2718", "#141010", "#6b4a2a", "#20160f", "#b08a52", "#141010", "#2a1d14"]

def person(pid, at, face, acts, show, **kw):
    i = len(cast)
    c = {"id": pid, "build": 1.0, "height": 1.0, "skin": SKINS[i % 7], "hair": HAIRS[(i * 3) % 7],
         "shirt": "#9a9ca3", "pants": "#22252c", "shoes": "#141414",
         "path": [{"t": show[0], "at": list(at), "face": face}], "acts": acts, "show": list(show)}
    c.update(kw)
    cast.append(c)
    return c

# ---------------- timeline: short lines about a second apart, one held shot per line ----------------
T = {}
def line(k, at): T[f"l{k}"] = at; T[f"e{k}"] = at + L[k]; return at
T["campus"] = 0.0; line(0, 0.4)
T["class"] = max(2.4, T["e0"] + 0.6); line(1, T["class"] + 0.4)          # the Ranger fills the doorway
T["me1"] = T["e1"] + 0.5; line(2, T["me1"] + 0.25)                        # "...Me, sir."
T["loom"] = T["e2"] + 0.45; line(3, T["loom"] + 0.3)                      # low angle: "How much do you weigh?"
T["me2"] = T["e3"] + 0.45; line(4, T["me2"] + 0.25)                       # "One twenty-eight, sir."
T["lean"] = T["e4"] + 0.45                                                # classmates lean in: 0.8 s of nothing
T["insult"] = T["lean"] + 0.8; line(5, T["insult"] + 0.15)                # "You're a skinny b*tch."
T["laugh"] = T["e5"] + 0.05; line(6, T["laugh"] + 0.1)                    # "OOOOH"
T["plead"] = T["e6"] + 0.45; line(7, T["plead"] + 0.25)                   # "Sir, my chem homework..."
T["order"] = T["e7"] + 0.45; line(8, T["order"] + 0.2)                    # "Stop doing chem homework. Go to the gym."
T["hold"] = T["e8"] + 0.35                                                # 2.5 s on his face, room tone only
T["gym"] = T["hold"] + 2.5; line(9, T["gym"] + 0.5)                       # "So I did. Every day."
T["later"] = T["e9"] + 0.6                                                # the payoff: flex, crowd, the song
T["end"] = T["later"] + 2.6
T["dawn"] = T["gym"]; T["study"] = T["later"]                             # (sets below key off these)

# ---------------- set 1: West Point campus, morning (x = -60) ----------------
X = -60
props += [
    box((X - 18.5, -0.05, 0), (23, 0.05, 60), "#5f9a4a", tex=["noise", "#5f9a4a", "#4f8a3e"], repeat=[8, 20]),
    box((X + 18.5, -0.05, 0), (23, 0.05, 60), "#5f9a4a", tex=["noise", "#5f9a4a", "#4f8a3e"], repeat=[8, 20]),
    box((X, -0.05, -25), (14, 0.05, 10), "#5f9a4a", tex=["noise", "#5f9a4a", "#4f8a3e"], repeat=[5, 4]),
    box((X, -0.05, 0), (14, 0.05, 40), "#c3bdb0", tex=["stone", "#c3bdb0", "#a29c90", "#d6d0c4"], repeat=[6, 16]),
]
for side in (-1, 1):                     # granite halls with towers and crenellations
    for k in range(3):
        z = -16 + k * 11
        props.append(box((X + side * 11, 0, z), (7, 9, 9), "#8f8c86", tex=["stone", "#8f8c86", "#6f6c66", "#a6a39c"], repeat=[3, 4]))
        for w in range(3):
            props.append(box((X + side * 7.46, 3 + (w % 2) * 2.6, z - 3 + w * 3), (1.2, 1.8, 0.04), "#3b3a38",
                             tex=["window", "#3b3a38", "#9fd0ff", "#ffffff"], texFront=True, rot=[0, -90 * side, 0]))
        for c in range(4):
            props.append(box((X + side * 7.7, 9, z - 4 + c * 2.6), (0.7, 0.8, 0.9), "#8f8c86"))
props += [box((X - 2, 0, -24), (4, 14, 4), "#8f8c86", tex=["stone", "#8f8c86", "#6f6c66", "#a6a39c"], repeat=[2, 6]),
          box((X - 2, 14, -24), (4.4, 0.9, 4.4), "#7d7a74"),
          box((X - 2, 9, -21.98), (1.6, 1.6, 0.05), "#f2efe6", tex=["text", "#f2efe6", "#1d1d1d", "XII"], texFront=True)]
props += [cyl((X + 3.5, 0, -6), 0.06, 8, "#d9d9d9", seg=6),
          box((X + 3.5 + 0.9, 6.6, -6), (1.8, 1.2, 0.03), "#c8202f", tex=["flag", "#c8202f", "#ffffff"], texFront=True,
              path=[{"t": 0, "at": [X + 4.4, 6.6, -6]}, {"t": 1.5, "at": [X + 4.4, 6.65, -6.05]}, {"t": 3, "at": [X + 4.4, 6.6, -6]}])]
for i, (x, z) in enumerate([(-5.5, -3), (5.8, -9), (-6, 6), (6.2, 4), (-5.8, -14)]):   # trees
    props += [cyl((X + x, 0, z), 0.18, 1.6, "#5a3e28", seg=6), box((X + x, 1.5, z), (1.8, 1.4, 1.8), "#3f7a35"),
              box((X + x, 2.8, z), (1.2, 1.0, 1.2), "#4c8c3f")]
for r in range(2):                       # cadets marching across in two ranks
    for c in range(4):
        x0 = X - 5.5 + c * 1.1
        person(f"cadet{r}{c}", (x0, 0, -12.5 - r * 1.2), 90, [{"t": 0, "do": "march"}], (0, T["class"]),
               shirt="#8b8e96", pants="#22252c", shirtTex="cadet", pantsTex="stripe", sleeves="long", cap="#1f2a44", build=1.05,
               path=[{"t": 0, "at": [x0, 0, -12.5 - r * 1.2], "face": 90},
                     {"t": T["class"], "at": [x0 + 1.5 * T["class"], 0, -12.5 - r * 1.2], "face": 90, "linear": True}])
person("me18_out", (X + 0.6, 0, 6), 180, [{"t": 0, "do": "walk", "expr": "neutral"}], (0, T["class"]),
       name="ME (18)", build=0.72, height=0.97, skin="#e0ac85", hair="#3a2718", shirt="#8b8e96", shirtTex="cadet", pantsTex="stripe", sleeves="long",
       book="#7b2430", subColor="#ffffff", path=[{"t": 0, "at": [X + 0.6, 0, -9], "face": 0}, {"t": T["class"], "at": [X + 0.6, 0, -9 + 1.1 * T["class"]], "face": 0, "linear": True}])
person("jogger", (X + 4.5, 0, 12), 180, [{"t": 0, "do": "run"}], (0, T["class"]), shirt="#2f5fa3", pants="#2a2d36",
       path=[{"t": 0, "at": [X + 4.5, 0, 12], "face": 180}, {"t": T["class"], "at": [X + 4.5, 0, -6], "face": 180, "linear": True}])

# ---------------- set 2: chemistry classroom, sunlit (x = 0) ----------------
X = 0
props += [
    box((X, -0.05, 0), (12, 0.05, 12), "#cfc8b4", tex=["tiles", "#cfc8b4", "#b3ac98"], repeat=[8, 8]),
    box((X, 0, -4), (12, 4, 0.2), "#efe6cf", tex=["brick", "#efe6cf", "#d9cfb6"], repeat=[4, 2]),
    box((X - 5, 0, 0), (0.2, 4, 12), "#e8dfc6"), box((X + 5, 0, 0), (0.2, 4, 12), "#e8dfc6"),
    box((X, 0, 6), (12, 4, 0.2), "#e8dfc6"),
    box((X, 0.95, -3.88), (4.4, 1.7, 0.05), "#2b5a3e", tex=["text", "#2b5a3e", "#eef5ee", "CHEM 101"], texFront=True),
    box((X, 0.93, -3.86), (4.6, 0.06, 0.12), "#8a6a46"),
    box((X - 3.4, 1.0, -3.86), (1.1, 1.3, 0.04), "#f4efe1", tex=["poster", "#f4efe1", "#c8202f", "H  He|Li Be|Na Mg"], texFront=True),
    box((X + 3.5, 0, -3.88), (1.1, 2.3, 0.08), "#7a5a3a", tex=["wood", "#7a5a3a", "#684a2e"], repeat=[1, 2]),
    box((X + 3.5, 2.5, -3.86), (0.45, 0.45, 0.04), "#f2f2f2", tex=["text", "#f2f2f2", "#111111", "8:00"], texFront=True),
    box((X - 1.5, 2.9, -3.86), (1.4, 0.9, 0.03), "#c8202f", tex=["flag", "#c8202f", "#ffffff"], texFront=True),
]
for z in (-2.2, 0.6, 3.4):              # tall windows on the sunny wall, light falling on the floor
    props += [box((X + 4.88, 0.9, z), (1.8, 2.4, 0.04), "#f2efe6", tex=["window", "#f2efe6", "#a9dcff", "#ffffff"], texFront=True, rot=[0, -90, 0]),
              box((X + 3.6, 0.03, z - 0.1), (1.6, 0.01, 1.4), "#fff3c4", glow=0.55, outline=False)]
for r in range(3):
    for c in (-1, 1):
        x, z = X + c * 1.7, -1.2 + r * 1.9
        props += [box((x, 0.82, z), (2.2, 0.08, 0.9), "#6b4f35", tex=["wood", "#6b4f35", "#5c432c"], repeat=[2, 1]),
                  box((x - 1.0, 0, z), (0.1, 0.82, 0.8), "#4a4c52"), box((x + 1.0, 0, z), (0.1, 0.82, 0.8), "#4a4c52"),
                  cyl((x + 0.7, 0.9, z - 0.2), 0.06, 0.18, "#5fe0c8", glow=0.35, seg=6),
                  cyl((x + 0.85, 0.9, z + 0.1), 0.05, 0.24, "#d07af0", glow=0.35, seg=6)]
# classmates: writing, lean in for the question, laugh at the insult, go quiet for the order
seats = [(-1.7, 0.6, -0.9), (1.7, -1.2, -0.5), (1.7, 0.6, 0.5), (-1.7, 2.5, -0.5), (1.7, 2.5, 0.5), (1.7, 0.6, -0.5), (-1.7, -1.2, 0.5)]
for i, (sx, sz, off) in enumerate(seats):
    x, z = X + sx + off, sz + 0.75
    before = ["whisper", "write", "lookout", "desksleep", "raisehand", "whisper", "write"][i]
    react = ["covermouth", "slapdesk", "point", "laughback", "laugh", "slapdesk", "covermouth"][i]
    person(f"kid{i}", (x, 0, z), 180, [{"t": T["class"], "do": before}, {"t": T["l1"] + 0.3 + 0.1 * i, "do": "sit", "expr": "neutral"},
                                       {"t": T["lean"], "do": "sit", "expr": "shock"},
                                       {"t": T["laugh"] + 0.04 * i, "do": react, "expr": "happy"},
                                       {"t": T["order"], "do": "sit", "expr": "shock"}],
           (T["class"], T["gym"]), build=0.95 + 0.1 * (i % 3), shirt=["#8b8e96", "#9a9ca3"][i % 2], shirtTex="cadet", pantsTex="stripe",
           sleeves="long", subColor="#8fe3ff")
person("me18", (X - 1.7 - 0.5, 0, -1.2 + 0.75), 180,
       [{"t": T["class"], "do": "write"}, {"t": T["me1"], "do": "sit", "expr": "shock"}, {"t": T["me2"], "do": "sit", "expr": "neutral"},
        {"t": T["laugh"], "do": "sit", "expr": "sad"}, {"t": T["plead"], "do": "handout", "expr": "sad"},
        {"t": T["order"], "do": "idle", "expr": "shock"}, {"t": T["hold"], "do": "idle", "expr": "shock"}],
       (T["class"], T["gym"]), name="ME (18)", build=0.72, height=0.97, skin="#e0ac85", hair="#3a2718", shirt="#8b8e96", shirtTex="cadet",
       pantsTex="stripe", sleeves="long", book="#f2f2f2", subColor="#ffffff")
teacher = person("teacher", (X + 3.5, 0, -3.3), 0, [], (T["class"], T["gym"]), name="ARMY RANGER", build=1.75, height=1.12,
                 skin="#c98e68", hair="#20160f", shirt="#b5a47e", pants="#b5a47e", shirtTex="camo", pantsTex="camo",
                 sleeves="long", shoes="#9a7b55", beret="#b39a6a", subColor="#ffd23f",
                 path=[{"t": T["class"], "at": [X + 3.5, 0, -3.1], "face": -20},
                       {"t": T["e1"] + 0.1, "at": [X + 3.5, 0, -3.1], "face": -60},
                       {"t": T["loom"], "at": [X - 0.6, 0, -0.75], "face": -95}])
teacher["acts"] = [{"t": T["class"], "do": "crossed", "expr": "angry"}, {"t": T["e1"] + 0.1, "do": "walk", "expr": "angry"},
                   {"t": T["loom"], "do": "crossed", "expr": "angry"}, {"t": T["insult"], "do": "point", "expr": "angry"},
                   {"t": T["laugh"], "do": "crossed", "expr": "smug"}, {"t": T["order"], "do": "point", "expr": "neutral"},
                   {"t": T["hold"], "do": "crossed", "expr": "neutral"}]

# ---------------- set 3: sunrise run (x = 60) ----------------
X = 60
props += [box((X - 10.8, -0.05, 0), (18.4, 0.05, 60), "#6f8f4a", tex=["noise", "#6f8f4a", "#5f7f3e"], repeat=[8, 16]),
          box((X + 10.8, -0.05, 0), (18.4, 0.05, 60), "#6f8f4a", tex=["noise", "#6f8f4a", "#5f7f3e"], repeat=[8, 16]),
          box((X, -0.05, 0), (3.2, 0.05, 60), "#b9b0a0", tex=["stone", "#b9b0a0", "#9c9384", "#cbc3b4"], repeat=[2, 24]),
          cyl((X, 3.5, -40), 4.0, 0.2, "#ffb347", glow=1.0, rot=[90, 0, 0], seg=12, outline=False)]
for side in (-1, 1):
    for k in range(5):
        props.append(box((X + side * 8, 0, -30 + k * 9), (6, 6 + (k % 2) * 3, 6), "#9a8f86",
                         tex=["windows", "#9a8f86", "#ffd59a"], repeat=[2, 3]))
        props += [cyl((X + side * 2.6, 0, -24 + k * 8), 0.15, 1.4, "#5a3e28", seg=6), box((X + side * 2.6, 1.3, -24 + k * 8), (1.5, 1.4, 1.5), "#4c8c3f")]
person("me_jog", (X, 0, 6), 180, [{"t": T["dawn"], "do": "run", "expr": "angry"}], (T["dawn"], T["gym"]),
       build=0.8, height=0.97, skin="#e0ac85", hair="#3a2718", shirt="#2a2f3a", pants="#1d1f25", shoes="#d9d9d9",
       path=[{"t": T["dawn"], "at": [X, 0, 6], "face": 180}, {"t": T["gym"], "at": [X, 0, 6 - 4.2 * (T["gym"] - T["dawn"])], "face": 180, "linear": True}])
for i in range(3):
    person(f"runner{i}", (X - 1 + i, 0, -8 - i * 3), 0, [{"t": T["dawn"], "do": "run"}], (T["dawn"], T["gym"]),
           shirt=["#c8202f", "#2f5fa3", "#e0b43a"][i],
           path=[{"t": T["dawn"], "at": [X - 1 + i, 0, -10 - i * 3], "face": 0}, {"t": T["gym"], "at": [X - 1 + i, 0, -1 - i * 3], "face": 0, "linear": True}])

# ---------------- set 4: the gym, morning light (x = 120) ----------------
X = 120
props += [box((X, -0.05, 0), (16, 0.05, 16), "#4a4f58", tex=["noise", "#4a4f58", "#565b64"], repeat=[8, 8]),
          box((X, 0, -4.5), (16, 4.5, 0.2), "#b0634a", tex=["brick", "#b0634a", "#e0d6c6"], repeat=[6, 2]),
          box((X - 6, 0, 0), (0.2, 4.5, 16), "#b0634a", tex=["brick", "#b0634a", "#e0d6c6"], repeat=[6, 2]),
          box((X + 6, 0, 0), (0.2, 4.5, 16), "#b0634a", tex=["brick", "#b0634a", "#e0d6c6"], repeat=[6, 2]),
          box((X - 2.5, 1.6, -4.38), (2.2, 1.3, 0.03), "#c8202f", tex=["flag", "#c8202f", "#ffffff"], texFront=True),
          box((X + 2.2, 1.3, -4.38), (3.0, 1.8, 0.03), "#bfe6ff", glow=0.35, outline=False),      # mirror
          box((X + 2.2, 3.4, -4.37), (2.2, 0.6, 0.03), "#1f2a44", tex=["text", "#1f2a44", "#ffd23f", "ARMY"], texFront=True),
          box((X - 5.88, 1.0, -1), (2.4, 2.2, 0.04), "#f2efe6", tex=["window", "#f2efe6", "#bfe6ff", "#ffffff"], texFront=True, rot=[0, 90, 0]),
          box((X - 5.88, 1.0, 2.2), (2.4, 2.2, 0.04), "#f2efe6", tex=["window", "#f2efe6", "#bfe6ff", "#ffffff"], texFront=True, rot=[0, 90, 0]),
          box((X - 4.4, 0.03, -0.5), (2.0, 0.01, 3.2), "#fff3c4", glow=0.45, outline=False),
          box((X + 4.8, 2.9, -4.37), (0.5, 0.5, 0.04), "#f2f2f2", tex=["text", "#f2f2f2", "#111111", "6AM"], texFront=True)]
for i, x in enumerate((-3.6, 3.6)):     # racks with loaded bars
    XX = X + x
    props += [box((XX - 0.6, 0, -3.4), (0.1, 2.3, 0.1), "#2b2d31"), box((XX + 0.6, 0, -3.4), (0.1, 2.3, 0.1), "#2b2d31"),
              box((XX - 0.6, 0, -2.6), (0.1, 2.3, 0.1), "#2b2d31"), box((XX + 0.6, 0, -2.6), (0.1, 2.3, 0.1), "#2b2d31"),
              box((XX, 1.4, -2.75), (2.0, 0.04, 0.04), "#c9ccd2"),
              cyl((XX - 0.85, 1.4, -2.75), 0.24, 0.06, "#c8202f", rot=[0, 0, 90], seg=10),
              cyl((XX + 0.8, 1.4, -2.75), 0.24, 0.06, "#2f5fa3", rot=[0, 0, 90], seg=10)]
for k in range(6):                       # dumbbell rack
    props.append(box((X + 5.2, 0.55, -2.5 + k * 0.5), (0.5, 0.18, 0.35), ["#2a2c31", "#c8202f", "#2f5fa3"][k % 3]))
props.append(box((X + 5.2, 0, -1.2), (0.7, 0.5, 3.4), "#3b3e45"))
props += [box((X, 0.36, -0.62), (0.3, 0.08, 1.3), "#1c1d22", tex=["noise", "#1c1d22", "#2b2d33"], repeat=[1, 2]),      # his bench: pad
          box((X, 0, -1.1), (0.08, 0.36, 0.08), "#2b2d31"), box((X, 0, -0.1), (0.08, 0.36, 0.08), "#2b2d31"),
          box((X, 0, -1.1), (0.5, 0.05, 0.12), "#2b2d31"), box((X, 0, -0.1), (0.5, 0.05, 0.12), "#2b2d31"),
          box((X - 0.6, 0, -1.42), (0.09, 1.45, 0.09), "#2b2d31"), box((X + 0.6, 0, -1.42), (0.09, 1.45, 0.09), "#2b2d31"),   # rack uprights
          box((X - 0.6, 0, -1.42), (0.12, 0.05, 0.6), "#2b2d31"), box((X + 0.6, 0, -1.42), (0.12, 0.05, 0.6), "#2b2d31"),
          box((X - 0.56, 1.12, -1.36), (0.06, 0.06, 0.12), "#c8202f"), box((X + 0.56, 1.12, -1.36), (0.06, 0.06, 0.12), "#c8202f"),  # J-hooks
          box((X, -0.0, -0.55), (1.3, 0.02, 2.6), "#7a5a3a", tex=["wood", "#7a5a3a", "#684a2e"], repeat=[2, 3])]   # a platform
person("me_bench", (X, 0, 0.45), 0, [{"t": T["gym"], "do": "bench", "expr": "angry"}], (T["gym"], T["study"]), subColor="#ffffff",
       build=1.0, height=0.97, skin="#e0ac85", hair="#3a2718", shirt="#9aa0aa", shirtTex="tank", pants="#2a2d36", shoes="#d9d9d9",
       sleeves=False, barbell="#c8202f")
person("spotter", (X, 0, -1.95), 0, [{"t": T["gym"], "do": "spot", "expr": "angry"}], (T["gym"], T["study"]),
       build=1.3, shirt="#e0b43a", pants="#2a2d36", sleeves=False)
person("loader", (X - 2.4, 0, 0.2), 120, [{"t": T["gym"], "do": "carry", "expr": "neutral"}], (T["gym"], T["study"]), build=1.25,
       shirt="#2f5fa3", sleeves=False, plate="#c8202f",
       path=[{"t": T["gym"], "at": [X - 2.6, 0, 0.6], "face": 120}, {"t": T["study"], "at": [X - 1.2, 0, 0.0], "face": 120, "linear": True}])
person("wiper", (X + 2.0, 0, 1.4), -90, [{"t": T["gym"], "do": "wipe", "expr": "neutral"}], (T["gym"], T["study"]), build=1.0,
       shirt="#d8d9dc", sleeves=False, towel="#ffffff")
person("curler", (X + 3.6, 0, -0.8), -30, [{"t": T["gym"], "do": "curl"}], (T["gym"], T["study"]), build=1.2,
       shirt="#3f8a4a", sleeves=False, dumbbells=True)
person("presser", (X - 3.4, 0, -1.6), 20, [{"t": T["gym"], "do": "press"}], (T["gym"], T["study"]), build=1.15,
       shirt="#c8202f", sleeves=False, barbell="#2a2c31")

# ---------------- set 5: library, late afternoon (x = 180) ----------------
X = 180
props += [box((X, -0.05, 0), (12, 0.05, 12), "#8a5a3a", tex=["wood", "#8a5a3a", "#7a4e31", "#5e3a24"], repeat=[6, 6]),
          box((X, 0, -3.5), (12, 4, 0.2), "#7a4e31")]
for k in range(4):
    props.append(box((X - 4.5 + k * 3, 0, -3.3), (2.8, 3.4, 0.5), "#5e3a24", tex=["books", "#5e3a24", "#3e2616"], repeat=[2, 2]))
props += [box((X - 0.8, 0.8, -0.8), (2.6, 0.08, 1.2), "#a8774e", tex=["wood", "#a8774e", "#946642"], repeat=[2, 1]),
          box((X - 1.9, 0, -0.8), (0.1, 0.8, 1.0), "#6b4630"), box((X + 0.3, 0, -0.8), (0.1, 0.8, 1.0), "#6b4630"),
          box((X - 1.2, 0.88, -0.75), (0.6, 0.06, 0.45), "#f2efe6", tex=["lines", "#f2efe6", "#7aa1d6"], repeat=[1, 1]),
          box((X - 0.3, 0.88, -1.1), (0.5, 0.42, 0.12), "#7b2430", tex=["text", "#7b2430", "#f3e6c8", "KINES"], texFront=True, rot=[12, 200, 0]),
          box((X - 0.05, 0.88, -0.6), (0.38, 0.14, 0.5), "#2f5fa3"), box((X - 0.05, 1.02, -0.6), (0.36, 0.12, 0.48), "#e0b43a"),
          box((X + 0.0, 1.14, -0.6), (0.34, 0.1, 0.46), "#3f8a4a"),
          cyl((X - 1.95, 0.88, -1.15), 0.05, 0.5, "#2b2d31", seg=6), box((X - 1.95, 1.35, -1.15), (0.36, 0.2, 0.36), "#ffe08a", glow=0.9)]
props += [box((X, 0, 4), (12, 4, 0.2), "#7a4e31"),
          box((X - 1.4, 1.1, 3.88), (2.0, 1.8, 0.04), "#f2efe6", tex=["window", "#f2efe6", "#ffd59a", "#ffffff"], texFront=True, rot=[0, 180, 0]),
          box((X + 1.3, 1.3, 3.88), (1.1, 1.3, 0.04), "#f4efe1", tex=["poster", "#f4efe1", "#7b2430", "KINES|101"], texFront=True, rot=[0, 180, 0]),
          box((X + 4.9, 0, 0), (0.2, 4, 8), "#7a4e31"), box((X - 4.9, 0, 0), (0.2, 4, 8), "#7a4e31")]
person("me_study", (X - 1.2, 0, 0.05), 180, [{"t": T["study"], "do": "write", "expr": "neutral"}], (T["study"], T["later"]),
       build=1.1, height=0.98, skin="#e0ac85", hair="#3a2718", shirt="#2a2f3a", sleeves=False, glasses=False)

# ---------------- set 6: three years later, the gym full (x = 120 again) ----------------
person("me_now", (120, 0, 0.6), 0, [{"t": T["later"], "do": "idle", "expr": "smug"}, {"t": T["later"] + 0.7, "do": "flex", "expr": "happy"}],
       (T["later"], T["end"]), name="ME (NOW)", build=1.5, height=1.0, skin="#e0ac85", hair="#3a2718", shirt="#111318",
       sleeves=False, shirtTex="tank", chain="#d8b443")
for i, (x, z, f) in enumerate([(-1.3, -0.6, 20), (1.3, -0.5, -20), (-2.3, 0.3, 50), (2.3, 0.4, -50), (-0.6, -1.5, 0), (0.7, -1.6, 0)]):
    person(f"fan{i}", (120 + x, 0, 0.6 + z), f, [{"t": T["later"] + 0.1 * i, "do": "jumpcheer" if i % 2 else "clap", "expr": "happy"}],
           (T["later"], T["end"]), build=1.0 + 0.1 * (i % 3), shirt=["#c8202f", "#2f5fa3", "#e0b43a", "#d8d9dc", "#3f8a4a", "#6b3fa3"][i], sleeves=False)
for i in range(26):                      # confetti
    x, z = 120 + ((i * 37) % 50) / 10 - 2.5, 0.6 + ((i * 53) % 30) / 10 - 1.5
    props.append(box((x, 3.5, z), (0.08, 0.02, 0.12), ["#ffd23f", "#c8202f", "#2f5fa3", "#ffffff"][i % 4], spin=300 + i * 13, outline=False,
                     path=[{"t": T["later"], "at": [x, 3.6 + (i % 5) * 0.3, z]}, {"t": T["end"], "at": [x + 0.3, 0.05, z]}],
                     show=[T["later"], T["end"]]))

# ---------------- detail: 15 to 25 things in every set (unemployed_corp's rooms are full) ----------------
def poster(at, w, h, words, rot=(0, 0, 0), paper="#f4efe1", ink="#1f2a44"):
    return box(at, (w, h, 0.03), paper, tex=["poster", paper, ink, words], texFront=True, rot=list(rot))
X = 0                                    # the classroom
props += [box((X, 4.0, 1), (12, 0.1, 12), "#efeadc"),                                                     # ceiling
          box((X - 3.6, 1.55, -3.86), (1.4, 0.9, 0.03), "#f4efe1", tex=["periodic", "#f4efe1", "#333"], texFront=True),
          box((X - 0.7, 1.32, -3.84), (1.3, 0.22, 0.02), "#2b5a3e", tex=["text", "#2b5a3e", "#eef5ee", "2H2+O2"], texFront=True),
          box((X + 0.8, 1.32, -3.84), (1.2, 0.22, 0.02), "#2b5a3e", tex=["text", "#2b5a3e", "#eef5ee", "=2H2O"], texFront=True),
          box((X, 0.62, -3.84), (1.8, 0.2, 0.02), "#2b5a3e", tex=["text", "#2b5a3e", "#eef5ee", "pH = 7"], texFront=True),
          box((X + 3.5, 1.4, -3.82), (0.4, 0.5, 0.02), "#bfe6ff", glow=0.2),                                 # the window in the door
          box((X + 2.8, 0, -2.85), (1.6, 0.78, 0.8), "#6b4f35", tex=["wood", "#6b4f35", "#5c432c"], repeat=[2, 1]),   # teacher's desk
          box((X + 2.6, 0.78, -2.85), (0.4, 0.03, 0.3), "#f2f2f2"), box((X + 3.1, 0.78, -2.9), (0.3, 0.1, 0.22), "#7b2430"),
          cyl((X + 3.35, 0.78, -2.7), 0.05, 0.09, "#c8202f", seg=6),                                          # an apple
          box((X - 4.45, 0, -1.6), (0.9, 0.95, 2.6), "#5e5f66"), box((X - 4.45, 0.95, -1.6), (0.95, 0.06, 2.65), "#2b2d31"),   # lab counter
          box((X - 4.45, 0.93, -2.2), (0.55, 0.05, 0.6), "#9aa0aa"), cyl((X - 4.75, 0.98, -2.2), 0.03, 0.35, "#c9ccd2", seg=6),   # sink, tap
          box((X - 4.75, 1.7, -1.6), (0.35, 0.04, 2.4), "#6b4f35"), box((X - 4.75, 2.3, -1.6), (0.35, 0.04, 2.4), "#6b4f35"),   # glassware shelves
          box((X - 4.3, 0, 3.6), (1.1, 2.2, 1.5), "#d9d6cc"), box((X - 3.74, 0.9, 3.6), (0.02, 0.9, 1.3), "#bfe6ff", glow=0.15, rot=[0, 0, 0]),  # fume hood
          box((X - 4.86, 1.4, 1.2), (0.05, 0.3, 1.1), "#e0b43a"), poster((X - 4.86, 1.9, 0.0), 0.8, 1.0, "SAFETY|FIRST", rot=(0, 90, 0), ink="#c8202f"),
          poster((X - 4.86, 1.9, 1.6), 0.8, 1.0, "GOGGLES|ON", rot=(0, 90, 0), ink="#1f2a44"),
          box((X, 1.2, 5.88), (3.2, 1.6, 0.04), "#b98a5a", tex=["noise", "#b98a5a", "#a47648"], repeat=[2, 1], rot=[0, 180, 0])]   # bulletin board
for k in range(6):
    props.append(poster((X - 1.2 + (k % 3) * 0.8, 1.5 - (k // 3) * 0.6, 5.84), 0.5, 0.4, ["A+", "LAB", "MOLE", "Fe", "NaCl", "H2O"][k], rot=(0, 180, 0),
                        paper=["#fff7c2", "#cfe6ff", "#ffd6e0", "#d9f2d0", "#ffffff", "#ffe6c2"][k], ink="#c8202f"))
for k in range(8):                       # glassware on the shelves
    props.append(cyl((X - 4.75, 1.72 + 0.6 * (k % 2), -2.6 + k * 0.28), 0.06, 0.18 + 0.06 * (k % 3), ["#5fe0c8", "#d07af0", "#ffd23f", "#8fe3ff"][k % 4], glow=0.3, seg=6))
for k in range(4):                       # goggles on the rack
    props.append(box((X - 4.82, 1.42, 0.8 + k * 0.25), (0.04, 0.08, 0.18), "#ffd23f"))
for zz in (-2.0, 0.6, 3.2):              # ceiling lights
    for xx in (-1.8, 1.8):
        props.append(box((X + xx, 3.92, zz), (1.4, 0.06, 0.35), "#fffbe8", glow=0.9, outline=False))
for r in range(3):                       # books, notebooks and a bag at every desk
    for c in (-1, 1):
        x, z = X + c * 1.7, -1.2 + r * 1.9
        for j, dx in enumerate((-0.55, 0.45)):
            props += [box((x + dx, 0.86, z + 0.05), (0.34, 0.03, 0.26), "#f2f2f2", tex=["lines", "#f2f2f2", "#7aa1d6"], repeat=[1, 1]),
                      box((x + dx + 0.25, 0.86, z - 0.22), (0.22, 0.07, 0.3), ["#2f5fa3", "#7b2430", "#3f8a4a"][(r + j) % 3])]
        props.append(box((x + (c * 1.15), 0, z + 0.55), (0.3, 0.4, 0.2), ["#1f2a44", "#3a3f4a", "#5b5a42"][r]))
X = -60                                  # the campus
for side in (-1, 1):
    for k in range(3):
        z = -16 + k * 11
        props += [box((X + side * 7.48, 0, z), (0.05, 2.6, 1.6), "#2a2622", rot=[0, -90 * side, 0]),         # arched doorway
                  box((X + side * 7.4, 2.6, z), (0.25, 0.4, 2.0), "#7d7a74")]
        for b in (-3.6, 3.6):
            props.append(box((X + side * 7.6, 0, z + b), (0.6, 7.0, 0.6), "#827f79"))                       # buttresses
        props.append(box((X + side * 11, 9, z + 2.5), (2.0, 3.0 + 2 * ((k + side) % 2), 2.0), "#8f8c86", tex=["stone", "#8f8c86", "#6f6c66", "#a6a39c"], repeat=[1, 1]))  # roofline turrets
    for k in range(5):                   # hedges and benches along the walk
        props += [box((X + side * 5.2, 0, -18 + k * 7), (0.9, 0.8, 3.0), "#3b6e31", tex=["noise", "#3b6e31", "#2f5c27"], repeat=[1, 2]),
                  box((X + side * 4.3, 0.42, -15 + k * 7), (0.5, 0.06, 1.6), "#6b4f35"), box((X + side * 4.3, 0, -15 + k * 7), (0.4, 0.42, 0.1), "#2b2d31")]
props += [box((X + 3.0, 0, -3.0), (1.4, 1.3, 1.4), "#a29c90", tex=["stone", "#a29c90", "#8a857a", "#b6b0a4"], repeat=[1, 1])]   # statue plinth
person("statue", (X + 3.0, 1.3, -3.0), 0, [{"t": 0, "do": "salute"}], (0, T["class"]), skin="#8f8c86", hair="#7d7a74", shirt="#8f8c86",
       pants="#8f8c86", shoes="#7d7a74", build=1.2, height=1.1, cap="#7d7a74")
for cx in (-3.2, 3.2):                   # cannons on the green
    props += [cyl((X + cx - 2.5, 0.45, -19), 0.16, 1.6, "#2b2d31", rot=[90, 0, 20], seg=8),
              cyl((X + cx - 2.5, 0.35, -18.6), 0.35, 0.08, "#4a3a2a", rot=[0, 0, 90], seg=10)]
props += [box((X, 0, -60), (200, 6, 20), "#5f8a5a"), box((X - 40, 0, -55), (60, 11, 15), "#6a9466"),            # distant hills
          box((X + 45, 0, -58), (70, 9, 15), "#5a8656"), box((X, -0.04, -42), (200, 0.05, 6), "#4f8fc9", glow=0.15)]   # the river
for k in range(4):                       # cadets with books, two saluting
    person(f"walker{k}", (X - 2 + k * 1.3, 0, -3 - k), 180 if k % 2 else 0, [{"t": 0, "do": "salute" if k < 2 else "walk"}], (0, T["class"]),
           shirt="#8b8e96", pants="#22252c", shirtTex="cadet", pantsTex="stripe", sleeves="long", cap="#1f2a44", book="#2f5fa3" if k >= 2 else None,
           path=[{"t": 0, "at": [X + (-3.2 if k % 2 else 3.4), 0, -8 - k * 1.6], "face": 90 if k < 2 else 0},
                 {"t": T["class"], "at": [X + (-3.2 if k % 2 else 3.4), 0, -8 - k * 1.6 + (0 if k < 2 else 2.5)], "face": 90 if k < 2 else 0, "linear": True}])
for k in range(6):                       # blocky clouds drifting; the sun
    cx, cy, cz = X - 30 + k * 13, 16 + (k % 3) * 3, -45 - (k % 2) * 8
    for j in range(3):
        props.append(box((cx + j * 2.2, cy + (j % 2) * 0.8, cz), (3.0 - j * 0.6, 1.4, 2.0), "#ffffff", glow=0.55, outline=False,
                         path=[{"t": 0, "at": [cx + j * 2.2, cy + (j % 2) * 0.8, cz]}, {"t": T["class"], "at": [cx + j * 2.2 + 1.6, cy + (j % 2) * 0.8, cz]}]))
props.append(cyl((X + 18, 26, -55), 3.2, 0.3, "#fff3b0", glow=1.0, rot=[90, 0, 0], seg=12, outline=False))
X = 120                                  # the gym
props += [box((X + 3.4, 0, 1.8), (1.2, 0.03, 2.4), "#7a5a3a", tex=["wood", "#7a5a3a", "#684a2e"], repeat=[1, 2]),   # second platform
          box((X - 3.6, 2.6, -4.37), (2.4, 0.7, 0.03), "#c8202f", tex=["text", "#c8202f", "#ffffff", "GO ARMY"], texFront=True),
          box((X + 5.88, 2.4, 0.5), (0.03, 0.7, 2.4), "#1f2a44", tex=["text", "#1f2a44", "#ffd23f", "BEAT NAVY"], texFront=True, rot=[0, -90, 0]),
          cyl((X - 1.6, 0, -3.6), 0.25, 0.9, "#9aa0aa", seg=8), cyl((X - 1.6, 0.9, -3.6), 0.28, 0.12, "#f2f2f2", glow=0.4, seg=8),   # chalk bowl
          box((X + 4.9, 0, -4.1), (0.5, 0.95, 0.4), "#c9ccd2"), box((X + 4.9, 0.95, -4.05), (0.4, 0.1, 0.3), "#9aa0aa"),         # water fountain
          box((X + 2.6, 0.3, 0.2), (0.3, 0.08, 1.1), "#1c1d22"), box((X + 2.6, 0, 0.2), (0.08, 0.3, 0.08), "#2b2d31")]           # a spare bench
for k, (px, pz) in enumerate(((-5.2, 1.5), (-5.2, 3.0), (4.6, 3.4))):   # plate trees
    props.append(cyl((X + px, 0, pz), 0.05, 1.3, "#2b2d31", seg=6))
    for j in range(4):
        props.append(cyl((X + px + (0.08 if j % 2 else -0.08), 0.3 + j * 0.25, pz), 0.12 + 0.05 * (3 - j), 0.06,
                         ["#c8202f", "#2f5fa3", "#e0b43a", "#3f8a4a"][j], rot=[0, 0, 90], seg=10))
for k in range(5):                       # a second dumbbell rack
    props.append(box((X - 5.3, 0.55, -2.8 + k * 0.45), (0.45, 0.16, 0.3), ["#2a2c31", "#c8202f", "#2f5fa3"][k % 3]))
props.append(box((X - 5.3, 0, -1.9), (0.6, 0.5, 2.4), "#3b3e45"))

# ---------------- camera ----------------
DAY = {"skyTop": "#2f6fd1", "skyLift": 0.2, "sky": "#d6ecff", "fog": [30, 90], "light": {"dir": [0.45, 1.0, -0.6], "color": "#fff3d6", "ambient": "#9aa2b8", "rim": "#3a4a70"}}
ROOM = {"sky": "#e9e2cf", "fog": [14, 40], "light": {"dir": [-0.8, 0.9, 0.3], "color": "#fff0cc", "ambient": "#a7a6b4", "rim": "#5a4a70"}}
DAWN = {"sky": "#ffb48a", "fog": [18, 55], "light": {"dir": [0.2, 0.5, -1.0], "color": "#ffc98f", "ambient": "#8a86a8", "rim": "#ff9a5a"}}
GYM = {"sky": "#d9dfea", "fog": [16, 45], "light": {"dir": [-0.9, 0.8, 0.4], "color": "#fff2d8", "ambient": "#a2a6b6", "rim": "#4a5a80"}}
LIB = {"sky": "#f0d6a8", "fog": [12, 35], "light": {"dir": [0.6, 0.9, -0.7], "color": "#ffe8c0", "ambient": "#b8b0b0", "rim": "#6a4a40"}}
GOLD = {"sky": "#ffd98a", "fog": [16, 45], "light": {"dir": [0.3, 0.9, 0.8], "color": "#fff0c0", "ambient": "#b0a4a0", "rim": "#ffcf6a"}}
def zme(t): return -9 + 1.1 * t                      # where he is on the campus walk
def zjog(t): return 6 - 4.2 * (t - T["dawn"])         # and on the sunrise run
# one held shot per line: the speaker on their line, a cut to the listener for the reply
ME_SEAT = dict(**{"from": [-2.2, 1.22, -1.25], "to": [-2.2, 1.22, -1.2]}, look=[-2.2, 1.15, -0.45], fov=46, **ROOM)
RANGER_UP = dict(**{"from": [-1.8, 1.15, -0.85], "to": [-1.79, 1.14, -0.86]}, look=[-0.6, 1.9, -0.75], fov=58, **ROOM)
RANGER_CLOSE = dict(**{"from": [-1.55, 1.8, -0.62], "to": [-1.52, 1.8, -0.63]}, look=[-0.6, 1.88, -0.75], fov=50, **ROOM)
KIDS = dict(**{"from": [0.4, 1.55, -3.1], "to": [0.42, 1.55, -3.0]}, look=[1.5, 1.05, 1.0], fov=55, **ROOM)
shots = [
    dict(t=0.0, **{"from": [-59.6, 1.5, zme(0) + 5.5], "to": [-59.45, 1.5, zme(T["class"]) + 2.0]},
         look=[-59.4, 1.6, zme(0)], look2=[-59.4, 1.45, zme(T["class"])], fov=52, ease=False, **DAY),
    dict(t=T["class"], **{"from": [-1.2, 1.7, 4.6], "to": [-1.1, 1.7, 4.4]}, look=[2.6, 1.3, -2.6], fov=55, **ROOM),
    dict(t=T["me1"], **ME_SEAT),
    dict(t=T["loom"], **RANGER_UP),
    dict(t=T["me2"], **{**ME_SEAT, "fov": 44}),
    dict(t=T["lean"], **KIDS),
    dict(t=T["insult"], **RANGER_CLOSE),
    dict(t=T["laugh"], **{**KIDS, "fov": 60, "from": [0.2, 1.5, -3.3], "to": [0.2, 1.5, -3.25]}),
    dict(t=T["plead"], **{"from": [-2.25, 1.62, -1.75], "to": [-2.25, 1.62, -1.7]}, look=[-2.2, 1.5, -0.45], fov=55, **ROOM),
    dict(t=T["order"], **{**RANGER_CLOSE, "fov": 46}),
    dict(t=T["hold"], **{"from": [-2.2, 1.66, -1.4], "to": [-2.2, 1.66, -1.2]}, look=[-2.2, 1.64, -0.45], fov=40, **ROOM),
    dict(t=T["gym"], **{"from": [120 + 2.3, 1.55, 1.3], "to": [120 + 2.2, 1.52, 1.2]}, look=[120, 0.75, -0.8], fov=52, **GYM),
    dict(t=T["later"], **{"from": [120, 1.35, 3.6], "to": [120, 1.35, 3.4]}, look=[120, 1.75, 0.6], fov=58, **GOLD),
]

lines = [
    {"t": T["l0"], "dur": L[0] + 0.2, "who": "me18_out", "text": "First day of chem. Let's go."},
    {"t": T["l1"], "dur": L[1] + 0.2, "who": "teacher", "text": "Who's Belcher?"},
    {"t": T["l2"], "dur": L[2] + 0.2, "who": "me18", "text": "...Me, sir?"},
    {"t": T["l3"], "dur": L[3] + 0.2, "who": "teacher", "text": "How much do you weigh?"},
    {"t": T["l4"], "dur": L[4] + 0.2, "who": "me18", "text": "One twenty-eight, sir."},
    {"t": T["l5"], "dur": L[5] + 0.2, "who": "teacher", "text": "You're a skinny b*tch."},
    {"t": T["l6"], "dur": L[6] + 0.2, "who": "kid1", "text": "OOOOH"},
    {"t": T["l7"], "dur": L[7] + 0.2, "who": "me18", "text": "Sir, my chem homework..."},
    {"t": T["l8"], "dur": L[8] + 0.2, "who": "teacher", "text": "Stop doing chem homework. Go to the gym."},
    {"t": T["l9"], "dur": L[9] + 0.2, "who": "me_bench", "text": "So I did. Every single day."},
]
pops = [
    {"t": T["loom"] + 0.1, "dur": 1.1, "text": "240 LB", "color": "#ff4b3e"},
    {"t": T["gym"] + 0.1, "dur": 1.0, "text": "DAY 1", "color": "#ffffff"},
    {"t": T["gym"] + 1.2, "dur": T["later"] - T["gym"] - 1.25, "text": "DAY 400", "color": "#8fe3ff"},
    {"t": T["later"] + 0.3, "dur": T["end"] - T["later"] - 0.3, "text": "ALL-AMERICAN", "color": "#ffd23f"},
]

scene = {
    "title": "West Point chemistry teacher (remake)",
    "duration": round(T["end"], 3), "layout": "full", "wobble": 1, "vignette": 0.18, "scanlines": 0.07,
    "shadowLift": "#241e38", "ink": "#16121f", "outline": 0.012,
    "hook": "pov: your chem teacher is a 240 lb army ranger", "hookUntil": 4,
    "accent": "#ffd23f", "sky": DAY["sky"], "light": DAY["light"], "fog": DAY["fog"],
    "cast": cast, "props": props, "shots": shots, "lines": lines, "pops": pops,
    "narrator": "me", "T": T,
}
(HERE.parent / "west-point-chem-teacher-v8.json").write_text(json.dumps(scene, indent=1))
print(json.dumps({k: round(v, 2) for k, v in T.items()}))
print(len(cast), "people,", len(props), "props")

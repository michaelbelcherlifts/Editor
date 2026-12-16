"""Togi and the flower lady, told as a DS-era monster-RPG overworld (engine "overworld", our own pixel art).
Same story as togi_flower_lady.py (TOGI, "$1,000 TO $242,000 IN VEGAS", first 3 minutes). Writes ../togi-flower-lady-overworld.json.
Usage: python togi_flower_lady_overworld.py [voices.json]  (line lengths in seconds; without it each line lasts as long as it types)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
TEXT = [
    ("togi", "How much for all of them?"),
    ("lady", "One sixty."),
    ("togi", "Here's twelve thousand."),
    ("lady", "Thank you! Thank you!"),
    ("togi_room", "That clip made me two hundred grand."),
    ("togi_room", "That's her money."),
    ("togi", "So I went back. She was gone."),
    ("togi_office", "I need you to find this lady."),
    ("pi", "And when we find her?"),
    ("togi_office", "Hunt her down, murder her, get the money back."),
    ("pi", "...Okay."),
]
L = {i: len(t) / 30 + 0.9 for i, (_, t) in enumerate(TEXT)}
if len(sys.argv) > 1:
    L.update({int(k): float(v) for k, v in json.loads(Path(sys.argv[1]).read_text()).items()})

T = {}
def line(k, at): T[f"l{k}"] = at; T[f"e{k}"] = at + L[k]; return at
T["lot"] = 0.0; line(0, 1.3)
T["lady"] = T["e0"] + 0.3; line(1, T["lady"] + 0.25)
T["pay"] = T["e1"] + 0.35; line(2, T["pay"] + 0.25)
T["joy"] = T["e2"] + 0.5; line(3, T["joy"] + 0.2)
T["room"] = T["e3"] + 0.6; line(4, T["room"] + 0.9)
T["guilt"] = T["e4"] + 0.35; line(5, T["guilt"] + 0.3)
T["gone"] = T["e5"] + 0.5; line(6, T["gone"] + 1.5)
T["office"] = T["e6"] + 0.6; line(7, T["office"] + 0.9)
T["ask"] = T["e7"] + 0.35; line(8, T["ask"] + 0.25)
T["joke"] = T["e8"] + 0.4; line(9, T["joke"] + 0.25)
T["hold"] = T["e9"] + 0.2
T["okay"] = T["hold"] + 2.2; line(10, T["okay"] + 0.1)
T["payoff"] = T["e10"] + 0.5
T["end"] = T["payoff"] + 3.0
DAY = (0, T["room"])                 # the first visit to the car park
EVE = (T["gone"], T["office"])       # when he comes back

SKIN = ["#f0c098", "#d8a070", "#a87048", "#f8d8b8", "#c08858", "#7a5038"]
HAIR = ["#40302a", "#1c1820", "#8a5a30", "#d8b060", "#a84830", "#585058"]
SHIRT = ["#4878c8", "#e83850", "#58a868", "#f8d848", "#8858b8", "#f8f0d8", "#e87820", "#38b0b0"]
cast = []


def person(pid, mp, x, y, face="down", acts=None, show=None, path=None, **look):
    i = len(cast)
    lk = {"skin": SKIN[i % 6], "hair": HAIR[(i * 5) % 6], "shirt": SHIRT[(i * 3) % 8], "pants": ["#384058", "#5a4a3a", "#2a2a38"][i % 3],
          "style": ["short", "long", "short", "fringe", "bun", "short"][i % 6],
          "pattern": [None, "stripes", "hoodie", None, "plaid", "vest"][(i * 5 + 2) % 6]}
    name, color = look.pop("name", None), look.pop("color", None)
    lk.update(look)
    c = {"id": pid, "map": mp, "x": x, "y": y, "face": face, "look": lk, "acts": acts or []}
    if path: c["path"] = path
    if show: c["show"] = list(show)
    if name: c["name"] = name
    if color: c["color"] = color
    cast.append(c)
    return c


def O(type_, x, y, **kw):
    return {"type": type_, "x": x, "y": y, **kw}


TOGI = dict(pattern=None, name="TOGI", color="#f0a020", skin="#f0c098", hair="#40302a", style="short", shirt="#ffffff", sleeves="none", tank=True,
            pants="#2a2a38", shoes="#f8f8f0", build="big", chain="#f8d848")

# ================= the store car park =================
lot = []
lot.append(O("building", 1, 5, w=24, h=6, wall="#ece0c4", roof="#d8404c", band="#c8303c", sign="MEGA MART", signAt=12.5, door=11.5,
             windows=[3, 6, 17, 20], posters=[[9.4, "#f8d848", "#c83838"], [14.6, "#f8f0d8", "#4878c8"], [15.8, "#58a868", "#f8f0d8"]]))
lot += [O("tower", -1, 2, w=2, h=5, color="#a8b8c8"), O("tower", 25, 3, w=3, h=7, color="#c8b8a8")]
for x in (0.2, 5.2, 19.6, 24.6):
    lot.append(O("palm", x, 6.3))
for x in (2.2, 3.4, 21.6, 22.8):
    lot.append(O("bush", x, 6.1))
lot += [O("carts", 6.6, 6.2), O("bench", 16.4, 6.2), O("bin", 18.6, 6.2), O("bin", 9.2, 6.15), O("crate", 19.6, 6.2), O("crate", 20.2, 6.3, color="#b08850")]
for i in range(13):                       # bollards along the kerb, with a gap at the stall
    x = 1.3 + i * 2
    if not 10.5 < x < 16.5:
        lot.append(O("bollard", x, 8.6, color="#e83850" if i % 2 else "#f8d848"))
for row, y in enumerate((14, 21)):        # two rows of bays: lines, cars, lamp posts, a hedge between
    for i in range(10):
        x = 1.5 + i * 2.6
        lot.append(O("line", x, y, h=3.4))
        if (i * 7 + row * 4) % 5 != 0 and i < 9:
            lot.append(O("car", x + 0.55, y - 0.15, color=["#e83850", "#f8f8f0", "#4878c8", "#383848", "#98a0b0", "#58a868", "#f8d848"][(i * 3 + row) % 7],
                         face="up" if (i + row) % 3 else "down"))
    lot += [O("lamp", 8.9, y - 3.2), O("lamp", 19.3, y - 3.2)]
lot.append(O("hedge", 2, 16.4, w=22))
for y in range(7, 24, 2):                 # a border of trees down both sides and along the bottom, as those maps have
    lot += [O("tree", -0.6, y + 0.4), O("tree", 24.6, y + 0.4)]
for x in range(1, 25, 2):
    lot.append(O("tree", x, 23.6))
lot += [O("flowerbed", 1.2, 6.25, w=1), O("flowerbed", 4.0, 6.25, w=1), O("flowerbed", 21.0, 6.3, w=1), O("flowerbed", 23.6, 6.25, w=1),
        O("vending", 10.3, 6.0), O("vending", 14.2, 6.0, color="#4888e8"), O("mailbox", 15.6, 6.2), O("post", 21.9, 8.3),
        O("fence", 0, 9.3, w=2), O("fence", 24, 9.3, w=2), O("mat", 11.5, 6.4, w=2, color="#58a868")]
for x in (3, 9, 15, 21):
    lot.append(O("tree", x, 16.2))
# her stall: there on the first visit, gone on the second
STALL = dict(show=list(DAY))
lot += [O("rosecart", 12.3, 7.3, **STALL), O("bucket", 11.2, 7.5, color="#4878c8", k=0, **STALL), O("bucket", 14.0, 7.6, color="#f8f8f0", k=2, **STALL),
        O("bucket", 14.7, 7.1, color="#58a868", k=3, **STALL), O("bucket", 10.6, 7.0, color="#f8d848", k=1, **STALL),
        O("sign", 9.0, 7.3, text="ROSES|$10", **STALL),
        O("cash", 12.9, 8.2, n=3, show=[T["l2"] + 0.5, T["room"]],
          path=[{"t": T["l2"] + 0.5, "x": 12.9, "y": 8.2}, {"t": T["joy"], "x": 12.9, "y": 6.9}, {"t": T["room"], "x": 12.9, "y": 6.9}], z=20)]
# back again: one dropped rose rolling off, a flyer on the sign post
lot += [O("rose", 12.6, 7.4, show=list(EVE), path=[{"t": T["gone"], "x": 12.6, "y": 7.4}, {"t": T["office"], "x": 10.2, "y": 7.6}]),
        O("emptycart", 15.5, 7.5, show=list(EVE))]

person("lady", "lot", 12.5, 6.2, "down", show=DAY, name="FLOWER LADY", color="#f068a0", skin="#d8a070", hair="#1c1820", style="long",
       shirt="#f890b0", pants="#4878c8", build="small", hat="sun", hatBand="#e83850", apron="#f8f0d8",
       acts=[{"t": 0, "do": "stand"}, {"t": T["lady"], "do": "stand", "emote": "note"}, {"t": T["l2"] + 0.7, "do": "shake", "emote": "!"},
             {"t": T["joy"], "do": "cheer", "emote": "heart", "emoteFor": 2.5}])
person("togi", "lot", 12.5, 8.6, "up", **TOGI, show=(0, T["office"]),
       path=[{"t": 0, "x": 12.5, "y": 13.0}, {"t": 1.1, "x": 12.5, "y": 8.6}, {"t": T["room"], "x": 12.5, "y": 8.6},
             {"t": T["gone"], "x": 19.0, "y": 8.9}, {"t": T["gone"] + 1.3, "x": 12.5, "y": 8.6}, {"t": T["office"], "x": 12.5, "y": 8.6}],
       acts=[{"t": 0, "do": "stand", "face": "up"}, {"t": T["pay"], "do": "hop", "face": "up", "emote": "$"},
             {"t": T["joy"], "do": "laugh", "face": "up"},
             {"t": T["gone"] + 1.3, "do": "look", "emote": "?"}, {"t": T["l6"] + 1.0, "do": "sad", "face": "down", "emote": "..."}])
person("cam", "lot", 14.4, 9.2, "left", show=DAY, hat="cap", hatColor="#e83850", shirt="#383848", hold="#22222a",
       acts=[{"t": 0, "do": "stand", "face": "left"}, {"t": T["l2"] + 0.7, "do": "hop", "face": "left", "emote": "!"}, {"t": T["joy"], "do": "jump", "face": "left", "emote": "laugh"}])
# shoppers, each with something to do
walks = [(2, 7.6, 24, 7.6), (24, 6.9, 1, 6.9), (6.3, 13, 6.3, 9.4), (20.5, 9.4, 20.5, 19), (1, 10.2, 25, 10.2), (17, 20, 17, 9.6)]
for part, (t0, t1) in enumerate((DAY, EVE)):
    for i, (ax, ay, bx, by) in enumerate(walks):
        if part and i % 2:
            continue
        person(f"walk{i}_{part}", "lot", ax, ay, show=(t0, t1), hold=[None, "#c8a060", None, "#f8f0d8", None, "#58a868"][i],
               hat=[None, "cap", None, None, "visor", None][i], hatColor=SHIRT[(i * 3 + 1) % 8],
               path=[{"t": t0, "x": ax, "y": ay}, {"t": t0 + 13 + i, "x": bx, "y": by}])
    person(f"chat_a{part}", "lot", 17.2, 7.3, "right", show=(t0, t1), acts=[{"t": t0, "do": "stand", "face": "right", "emote": "note", "emoteFor": 99}])
    person(f"chat_b{part}", "lot", 18.3, 7.3, "left", show=(t0, t1), acts=[{"t": t0, "do": "laugh", "face": "left"}])
    person(f"worker{part}", "lot", 7.4, 7.1, "left", show=(t0, t1), shirt="#e83850", pants="#c8b888", hat="cap", hatColor="#e83850",
           acts=[{"t": t0, "do": "walkinplace", "face": "left"}])
    person(f"sitter{part}", "lot", 16.9, 5.9, "down", show=(t0, t1), acts=[{"t": t0, "do": "sit", "face": "down", "emote": "zzz", "emoteFor": 99}])
    person(f"kid{part}", "lot", 9.8, 8.0, "right", show=(t0, t1), build="small", shirt="#f8d848", acts=[{"t": t0, "do": "jump", "face": "right"}])
for i, (x, y, f) in enumerate(((10.3, 9.0, "right"), (9.6, 8.5, "right"), (15.6, 8.5, "left"))):     # the people who stop and watch
    person(f"watch{i}", "lot", x, y, f, show=DAY,
           acts=[{"t": 0, "do": "stand", "face": f}, {"t": T["l2"] + 0.8 + 0.1 * i, "do": "hop", "face": f, "emote": "!"}, {"t": T["joy"] + 0.1 * i, "do": "cheer", "face": f}])

# ================= his room =================
room = [O("wall", 1, 2, w=10, h=3, color="#8878d0", stripes=True, z=-40),
        O("neon", 1, 0, w=10, color="#f858d8", dy=6, z=-30), O("neon", 1, 2, w=10, color="#58d8f8", dy=-8, z=-30),
        O("poster", 1.4, 2, text="10|M", color="#2a2238", ink="#f8d848", dy=-12, z=-20), O("poster", 9.6, 2, color="#f8f0d8", ink="#e83850", dy=-12, z=-20),
        O("plaque", 2.7, 2, color="#c8ccd8", dy=-22, z=-20), O("plaque", 8.5, 2, color="#f8d848", dy=-22, z=-20),
        O("window", 7.2, 2, color="#f8b888", dy=-10, z=-20), O("clock", 3.9, 2, dy=-26, z=-20),
        O("rug", 3, 8, w=6, h=3, color="#8858b8"),
        O("desk", 2, 4, w=8, color="#484058"),
        O("bigscreen", 3.5, 4, w=5, text="1 BILLION|VIEWS", color="#f8d848", dy=-14, z=1),
        O("monitor", 2.1, 4, text="+$", color="#58e0a0", dy=-6, z=1), O("monitor", 8.7, 4, color="#f890b0", dy=-6, z=1),
        O("keyboard", 5.5, 4, dy=-9, z=2), O("can", 4.2, 4, dy=-10, z=2), O("cash", 8.2, 4, n=3, dy=-4, z=3), O("cash", 7.5, 4, n=2, dy=-3, z=3),
        O("chair", 5.55, 4.85, color="#e83850"),
        O("couch", 1.3, 9.6, color="#58a868"), O("plant", 1.2, 3.6), O("plant", 10.1, 9.9),
        O("shelf", 9.0, 3.9, w=2, seed=4), O("crate", 1.3, 5.2), O("trophy", 1.45, 5.2, dy=-11, z=1),
        O("table", 8.2, 7.2, w=2), O("monitor", 8.6, 7.2, color="#88c8f0", dy=-8, z=1), O("chair", 8.7, 8.2, color="#505868", face="up", z=6),
        O("cash", 2.2, 7.3, n=3), O("cash", 2.9, 7.6, n=2), O("can", 3.4, 9.9, color="#f890b0"),
        O("light", 6.9, 4.6, w=2, h=2, color="#f8b888"),
        O("rug", 2, 14, w=8, h=3, color="#38b0b0"), O("couch", 4.2, 15.6, color="#e87820"), O("table", 4.5, 13.6, w=2, color="#6a4830"),
        O("cash", 4.8, 13.6, n=3, dy=-8, z=2), O("can", 5.9, 13.6, dy=-9, z=2), O("can", 5.5, 13.6, color="#f890b0", dy=-9, z=2),
        O("shelf", 1.2, 12.4, w=1, seed=6), O("plant", 10.1, 14.6), O("crate", 9.6, 12.2), O("crate", 10.1, 12.8, color="#b08850"), O("trophy", 9.75, 12.2, dy=-11, z=1),
        O("cabinet", 10.1, 6.0), O("bin", 1.3, 7.2), O("tv", 6.2, 12.4), O("console", 6.6, 13.0), O("bed", 9.7, 9.6, color="#f0a020"), O("mat", 5, 16.3, w=2), O("cash", 7.2, 10.4, n=2), O("cash", 3.1, 11.5, n=3), O("crate", 1.3, 15.8), O("plant", 1.2, 16.0, dx=14)]
person("gamer", "room", 6.9, 14.9, "up", show=(T["room"], T["gone"]), hat="cap", hatColor="#58a868",
       acts=[{"t": T["room"], "do": "sit", "face": "up"}, {"t": T["l4"] + 1.1, "do": "cheer", "face": "up"}, {"t": T["guilt"], "do": "sit", "face": "up", "emote": "..."}])
person("lifter", "room", 8.4, 10.6, "left", show=(T["room"], T["gone"]), build="big", shirt="#e83850", sleeves="none",
       acts=[{"t": T["room"], "do": "jump", "face": "left"}, {"t": T["l4"] + 1.2, "do": "cheer", "face": "left"}, {"t": T["guilt"], "do": "stand", "face": "up", "emote": "?"}])
person("togi_room", "room", 5.5, 5.0, "up", **TOGI, show=(T["room"], T["gone"]),
       acts=[{"t": T["room"], "do": "sit", "face": "up"}, {"t": T["room"] + 0.5, "do": "sit", "face": "down", "emote": "!"},
             {"t": T["l4"] + 0.9, "do": "cheer", "face": "down", "emote": "$", "emoteFor": 1.6}, {"t": T["guilt"], "do": "sad", "face": "down", "emote": "sweat", "emoteFor": 2.5}])
person("editor", "room", 8.7, 8.1, "up", show=(T["room"], T["gone"]), hat="cap", hatColor="#383848",
       acts=[{"t": T["room"], "do": "sit", "face": "up"}, {"t": T["l4"] + 1.0, "do": "sit", "face": "left", "emote": "!"}, {"t": T["guilt"], "do": "sit", "face": "left", "emote": "?"}])
person("friend_room", "room", 2.6, 8.6, "right", show=(T["room"], T["gone"]), build="big", shirt="#383848", hold="#505868",
       acts=[{"t": T["room"], "do": "jump", "face": "right"}, {"t": T["l4"] + 1.0, "do": "cheer", "face": "right"}, {"t": T["guilt"], "do": "stand", "face": "up", "emote": "..."}])

# ================= the private investigator's office =================
office = [O("wall", 1, 2, w=10, h=3, color="#f0dca8", panel=True, z=-40), O("mat", 5, 16.3, w=2, color="#4878c8"),
          O("board", 1.6, 2, dy=-8, z=-20), O("window", 5.4, 2, color="#f8d8a0", blinds=True, dy=-10, z=-20), O("poster", 7.6, 2, text="P|I", color="#f8f0d8", ink="#383848", dy=-12, z=-20),
          O("clock", 4.6, 2, dy=-26, z=-20), O("door", 9.3, 2, glass=True, dy=0, z=-20),
          O("rug", 3, 8, w=6, h=4, color="#b04858"),
          O("light", 4.6, 4.0, w=3, h=1, color="#f8e8a0"), O("light", 4.4, 5.4, w=3, h=1, color="#f8e8a0"),
          O("chair", 5.55, 4.2, color="#6a4830", z=-4),
          O("desk", 3.5, 5.6, w=5, color="#a87848"),
          O("desklamp", 3.8, 5.6, dy=-14, z=2), O("phone", 7.6, 5.6, dy=-14, z=2), O("mug", 6.9, 5.6, dy=-13, z=2), O("folder", 5.2, 5.6, dy=-12, z=2),
          O("chair", 4.6, 7.4, color="#505868", face="up", z=6), O("chair", 6.6, 7.4, color="#505868", face="up", z=6),
          O("cabinet", 1.2, 4.2), O("cabinet", 1.2, 5.3, open=True), O("cabinet", 1.2, 6.4),
          O("coatstand", 8.6, 3.5), O("plant", 10.0, 3.6), O("plant", 1.3, 10.0),
          O("shelf", 9.0, 6.6, w=2, seed=9), O("crate", 9.2, 9.6), O("crate", 9.9, 10.0, color="#b08850"), O("crate", 9.4, 8.9, color="#d8b070"),
          O("bin", 8.4, 6.2), O("table", 1.4, 8.4, w=1), O("mug", 1.7, 8.4, dy=-9, z=2),
          O("desk", 6.5, 12.2, w=3, color="#98a0b0"), O("pc", 7.4, 12.2, dy=-12, z=1), O("phone", 8.6, 12.2, dy=-14, z=2), O("chair", 7.5, 13.3, color="#4878c8", face="up", z=6),
          O("chair", 1.4, 13.6, color="#505868"), O("chair", 2.4, 13.6, color="#505868"), O("chair", 3.4, 13.6, color="#505868"), O("table", 1.6, 15.2, w=2), O("folder", 2.0, 15.2, dy=-8, z=2),
          O("plant", 10.0, 15.8), O("plant", 4.6, 13.4), O("cabinet", 10.1, 12.6), O("cabinet", 10.1, 13.7, open=True), O("crate", 5.4, 16.2), O("crate", 6.2, 16.3, color="#b08850"),
          O("poster", 1.3, 12.0, text="WA|NT", color="#f8f0d8", ink="#c83838", dy=-2), O("bin", 9.2, 14.2)]
person("recept", "office", 7.5, 13.2, "up", show=(T["office"], T["end"] + 1), style="long", shirt="#f890b0",
       acts=[{"t": T["office"], "do": "sit", "face": "up"}, {"t": T["l9"] + 1.5, "do": "sit", "face": "left", "emote": "!"}, {"t": T["payoff"], "do": "sit", "face": "left", "emote": "?"}])
person("waiting", "office", 2.4, 13.5, "down", show=(T["office"], T["end"] + 1), hat="visor",
       acts=[{"t": T["office"], "do": "sit", "face": "down", "emote": "zzz", "emoteFor": 99}])
person("pi", "office", 5.5, 4.3, "down", show=(T["office"], T["end"] + 1), name="INVESTIGATOR", color="#4898c8", skin="#f8d8b8", hair="#8a5a30",
       style="short", shirt="#f8f0d8", tie="#e83850", pants="#5a4a3a", beard="#8a5a30", hat="fedora", hatColor="#6a5840",
       acts=[{"t": T["office"], "do": "sit", "face": "down"}, {"t": T["ask"], "do": "sit", "face": "down", "emote": "?"},
             {"t": T["l9"] + 1.3, "do": "shake", "face": "down", "emote": "!"}, {"t": T["hold"], "do": "sit", "face": "down", "emote": "...", "emoteFor": 2.1},
             {"t": T["okay"], "do": "sit", "face": "down", "emote": "sweat", "emoteFor": 9}])
person("togi_office", "office", 4.6, 7.3, "up", **TOGI, show=(T["office"], T["end"] + 1),
       path=[{"t": T["office"], "x": 4.6, "y": 7.3}, {"t": T["joke"] - 0.01, "x": 4.6, "y": 7.3}, {"t": T["joke"], "x": 4.6, "y": 8.4}, {"t": T["end"] + 1, "x": 4.6, "y": 8.4}],
       acts=[{"t": T["office"], "do": "sit", "face": "up"}, {"t": T["joke"], "do": "stand", "face": "down", "emote": "angry", "emoteFor": 2.4},
             {"t": T["hold"], "do": "stand", "face": "up"}, {"t": T["payoff"], "do": "cheer", "face": "down", "emote": "laugh", "emoteFor": 3}])
person("friend", "office", 6.6, 7.3, "up", show=(T["office"], T["end"] + 1), hat="cap", hatColor="#e83850", shirt="#383848",
       acts=[{"t": T["office"], "do": "sit", "face": "up"}, {"t": T["l9"] + 1.3, "do": "sit", "face": "left", "emote": "!"},
             {"t": T["hold"], "do": "sit", "face": "left", "emote": "sweat", "emoteFor": 2.1}, {"t": T["payoff"], "do": "laugh", "face": "left", "emote": "laugh", "emoteFor": 3}])
person("clerk", "office", 2.3, 5.4, "left", show=(T["office"], T["end"] + 1), style="bun", shirt="#4878c8", hold="#e8c878",
       acts=[{"t": T["office"], "do": "walkinplace", "face": "left"}, {"t": T["l9"] + 1.4, "do": "hop", "face": "right", "emote": "!"},
             {"t": T["payoff"], "do": "stand", "face": "right", "emote": "?"}])

maps = {
    "lot": {"w": 26, "h": 24, "base": "asphalt", "outdoor": True, "tint": "#fffaf0",
            "fills": [{"tile": "pavement", "x": 0, "y": 6, "w": 26, "h": 3}, {"tile": "kerb", "x": 0, "y": 9, "w": 26, "h": 1},
                      {"tile": "grass", "x": 0, "y": 0, "w": 26, "h": 6}, {"tile": "grass", "x": 1, "y": 16, "w": 24, "h": 1},
                      {"tile": "flowers", "x": 1, "y": 16, "w": 1, "h": 1}, {"tile": "flowers", "x": 24, "y": 16, "w": 1, "h": 1, "color": "#f8d848"}],
            "objects": lot},
    "room": {"w": 12, "h": 18, "base": "void", "tint": "#ece0ff",
             "fills": [{"tile": "darkwood", "x": 1, "y": 3, "w": 10, "h": 14}], "objects": room},
    "office": {"w": 12, "h": 18, "base": "void", "tint": "#fff8e8",
               "fills": [{"tile": "wood", "x": 1, "y": 3, "w": 10, "h": 14}, {"tile": "tile", "x": 1, "y": 13, "w": 10, "h": 4, "color": "#e8e0d0"}], "objects": office},
}
shots = [
    {"t": 0.0, "map": "lot", "at": [13, 10.2], "to": [13, 8.6], "zoom": 2, "place": "MEGA MART CAR PARK"},
    {"t": T["lady"], "map": "lot", "at": [13, 7.6], "zoom": 3},
    {"t": T["pay"], "map": "lot", "at": [13, 7.9], "zoom": 3},
    {"t": T["joy"], "map": "lot", "at": [13, 8.4], "to": [13, 8.1], "zoom": 2, "shake": True},
    {"t": T["room"], "map": "room", "at": [6, 6.4], "to": [6, 5.6], "zoom": 2, "place": "TOGI'S ROOM"},
    {"t": T["guilt"], "map": "room", "at": [6, 5.9], "zoom": 3},
    {"t": T["gone"], "map": "lot", "at": [14.5, 8.6], "to": [13, 8.6], "zoom": 2, "tint": "#ffb890", "place": "MEGA MART, LATER"},
    {"t": T["office"], "map": "office", "at": [6, 6.6], "to": [6, 6.2], "zoom": 2, "place": "PRIVATE INVESTIGATOR"},
    {"t": T["ask"], "map": "office", "at": [6, 5.5], "zoom": 3},
    {"t": T["joke"], "map": "office", "at": [5.4, 8.2], "zoom": 3},
    {"t": T["hold"], "map": "office", "at": [6, 5.3], "to": [6, 5.1], "zoom": 4},
    {"t": T["payoff"], "map": "office", "at": [6, 7.6], "zoom": 2, "shake": True},
]
lines = [{"t": T[f"l{i}"], "dur": L[i], "who": who, "text": text} for i, (who, text) in enumerate(TEXT)]
pops = [
    {"t": T["l2"] + 0.6, "dur": T["room"] - T["l2"] - 0.9, "text": "$12,000", "color": "#58d080"},
    {"t": T["l4"] + 0.9, "dur": T["guilt"] - T["l4"] - 1.0, "text": "+$200,000", "color": "#58d080", "sub": "from one clip"},
    {"t": T["l6"] + 1.0, "dur": T["office"] - T["l6"] - 1.3, "text": "GONE", "color": "#f05838"},
    {"t": T["payoff"] + 0.3, "dur": T["end"] - T["payoff"] - 0.3, "text": "$300,000", "y": 272, "color": "#f8d848", "sub": "all for the flower lady"},
]
effects = [
    {"map": "lot", "t": T["l2"] + 0.6, "x": 12.5, "y": 7.6, "kind": "coins", "n": 18, "dur": 1.3},
    {"map": "lot", "t": T["joy"], "x": 12.5, "y": 6.6, "kind": "sparkle", "n": 20, "dur": 1.5, "seed": 9},
    {"map": "room", "t": T["l4"] + 0.9, "x": 5.5, "y": 4.4, "kind": "coins", "n": 22, "dur": 1.5, "seed": 3},
    {"map": "office", "t": T["payoff"] + 0.3, "x": 5.5, "y": 6.6, "kind": "coins", "n": 26, "dur": 1.8, "seed": 11},
]
scene = {
    "engine": "overworld", "title": "Togi and the flower lady (overworld look)",
    "duration": round(T["end"], 3), "hook": "pov: tipping a flower lady $12,000 made you $200,000", "hookUntil": 4,
    "accent": "#f8d030", "typeRate": 30, "music": {"style": "chip", "bpm": 132, "gain": 0.3},
    "maps": maps, "cast": cast, "shots": shots, "lines": lines, "pops": pops, "effects": effects, "T": T,
    "source": {"creator": "TOGI", "video": "https://www.youtube.com/watch?v=Sf3tZ3vuzss", "from": "0:00", "to": "3:03"},
}
(HERE.parent / "togi-flower-lady-overworld.json").write_text(json.dumps(scene, indent=1))
print(json.dumps({k: round(v, 2) for k, v in T.items()}))
print(len(cast), "people,", sum(len(m["objects"]) for m in maps.values()), "things")

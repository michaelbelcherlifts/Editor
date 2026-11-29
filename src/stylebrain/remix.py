"""The remix engine: one video in, a set of scored, different re-edits out (docs/remix-engine.md).

Stages here, after the video map (`videomap.py`) and with the placement solver (`solver.py`):

- plan: the building blocks the map offers: his spoken lines as whole-sentence pieces (never cutting a
  lift: a piece that touches a lift shot takes the whole shot), openings (a line that fits a hook type, a
  lift, an inset with proof on it), hook lines in his own words, labels for the numbers he says.
- generate: candidates. Bundles change the angle (a new first shot or line, a new hook line, a body to
  match, a look from the library tinted to the video, a song on the short ones). Single-change children
  each change one variable of a bundle (hook line only, opening only), so a win can be traced.
- gates: dropped or flagged before any render: house rules on every on-screen word (`knowledge`), a length
  in the intent's range, every graphic placed clear by the solver, old titles covered only while they show,
  a change on screen about every 2 s, no two candidates alike.
- score and pick: the virality score read through the intent lens, then the best few that differ most.
- render: each pick built with ordinary `stylebrain` commands (so undo, rep-check and placement-check
  apply), exported, its recipe written and a record added.

Nothing here posts, and nothing is placed by hand: every box comes from the solver.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

from . import solver as sv
from .edl import EditError

HOOK_PRIORITY = ["result", "number", "mistake", "contrarian", "stakes", "how-to", "curiosity", "question", "proof",
                 "pov", "challenge", "ranking", "underdog", "test", "versus", "how-many", "tribe", "constraint"]
FAMILY_WIDE = {"heavy", "clean"}


# ---------------------------------------------------------------- plan: pieces, openings, hook lines, labels

def lift_shots(m: dict) -> list[dict]:
    return [s for s in m["shots"] if (s.get("lift") or {}).get("likely")]


def whole(a: float, b: float, m: dict) -> tuple[float, float]:
    """Widen a piece so it never starts or ends inside a lift shot (the lift is shown whole)."""
    for s in lift_shots(m):
        if s["start"] < a < s["end"]:
            a = s["start"]
        if s["start"] < b < s["end"]:
            b = s["end"]
    return round(a, 3), round(b, 3)


def units(m: dict, pad: tuple[float, float] = (0.08, 0.15)) -> list[dict]:
    """His lines as pieces of the source: whole sentences, a little air each side, lifts whole."""
    out = []
    lines = m.get("lines") or []
    for i, ln in enumerate(lines):
        a = max(0.0, ln["start"] - pad[0])
        b = min(m["duration"], ln["end"] + pad[1])
        if i + 1 < len(lines):
            b = min(b, (ln["end"] + lines[i + 1]["start"]) / 2)
        if i > 0:
            a = max(a, (lines[i - 1]["end"] + ln["start"]) / 2)
        a, b = whole(a, b, m)
        out.append({"i": i, "in": a, "out": b, "text": ln["text"], "hook_types": ln.get("hook_types", [])})
    return out


CTA = re.compile(r"\bfollow (me|for)\b|\bsubscribe\b|\blink in (my )?bio\b|\bcomment\b", re.IGNORECASE)
RESULT_WORDS = re.compile(r"\b(gained|added|hit|recovered|fixed|stronger|pr|lost|broke|healed|won|took)\b", re.IGNORECASE)
UNIT = re.compile(r"\d+\s?(%|lb|lbs|pounds|kg|kilos?|kilograms|weeks?|months?|days?|seconds|reps?)\b", re.IGNORECASE)


def hook_rank(types: list[str], text: str = "", i: int = 0, n: int = 1) -> float:
    """Lower is a stronger opener: its best hook type, then a number with a unit, a result word, an early
    line. A call to action ("follow me") never opens."""
    if CTA.search(text):
        return 99.0
    ranks = [HOOK_PRIORITY.index(t) for t in types if t in HOOK_PRIORITY]
    r = float(min(ranks)) if ranks else float(len(HOOK_PRIORITY))
    if UNIT.search(text):
        r -= 2.0
    if RESULT_WORDS.search(text):
        r -= 1.5
    if n and i / n < 0.2:
        r -= 1.0
    return r


def openings(m: dict, us: list[dict]) -> list[dict]:
    """First shots to try, best first: a line that fits a hook type, a lift, an inset (proof on screen)."""
    out = []
    n = len(us)
    for u in sorted(us, key=lambda u: (hook_rank(u["hook_types"], u["text"], u["i"], n), u["i"])):
        if (u["hook_types"] or UNIT.search(u["text"])) and not CTA.search(u["text"]):
            out.append({"kind": "line", "unit": u["i"], "in": u["in"], "out": u["out"], "text": u["text"],
                        "type": next((t for t in HOOK_PRIORITY if t in u["hook_types"]), "number")})
    for s in lift_shots(m):
        if s["end"] - s["start"] >= 0.8:
            out.append({"kind": "lift", "in": s["start"], "out": s["end"], "text": "", "type": "result"})
    for i in m.get("insets") or []:
        area = (i["box"][2] - i["box"][0]) * (i["box"][3] - i["box"][1])
        if i["end"] - i["start"] >= 0.8 and area >= 0.35:          # a big picture (a proof photo), not a meme
            out.append({"kind": "inset", "in": i["start"], "out": i["end"], "text": "", "type": "proof", "box": i["box"]})
    if us and not any(o.get("unit") == 0 for o in out):
        out.append({"kind": "line", "unit": 0, "in": us[0]["in"], "out": us[0]["out"], "text": us[0]["text"],
                    "type": None})
    return out


def hook_line(text: str, max_words: int = 7) -> str:
    """An on-screen hook in his own words: the clause of his line with a number in it, or its first words,
    in capitals, broken onto two lines."""
    clauses = [c.strip() for c in re.split(r"[,.;:?!]| but | and then ", text) if c.strip()]
    pick = next((c for c in clauses if UNIT.search(c)), None) or next((c for c in clauses if re.search(r"\d", c)), None) \
        or (clauses[0] if clauses else text)
    words = re.sub(r"[^\w%+'/ -]", "", pick.replace("!", "")).split()
    words = [w for w in words if w.lower() not in {"so", "um", "uh", "like", "okay"}] or words
    if len(words) > max_words:
        words = words[:max_words]
        # never end on a word that leaves the line hanging, or on a number cut from its unit
        while len(words) > 2 and (words[-1].lower() in DANGLING or re.fullmatch(r"\d+", words[-1])):
            words = words[:-1]
    line = " ".join(words).upper()
    if len(words) >= 4:
        k = len(words) // 2
        line = " ".join(words[:k]).upper() + "|" + " ".join(words[k:]).upper()
    return line


DANGLING = {"in", "a", "an", "the", "to", "of", "and", "that", "my", "your", "at", "for", "with", "on", "is", "are",
            "it", "this", "you", "i", "be", "gonna", "going", "but", "or", "so", "than", "then", "when"}
NUMBER = re.compile(r"\b(\d+(?:[.,]\d+)?\s?(?:%|x\d+|lb|lbs|kg|kgs|pounds|kilograms|reps?|sets?|weeks?|days?|hours?)?)\b",
                    re.IGNORECASE)


NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                "eight": "8", "nine": "9", "ten": "10", "twelve": "12", "fifteen": "15", "twenty": "20",
                "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "hundred": "100"}


def _spoken_numbers(ws: list[tuple]) -> list[tuple]:
    """Numbers said as words become digits ("three by five" -> 3x5, "four to five" -> 4-5), so they label."""
    out, k = [], 0
    norm = lambda w: NUMBER_WORDS.get(re.sub(r"\W", "", w.lower()), re.sub(r"[^\w%]", "", w))
    while k < len(ws):
        s, e, raw, n = ws[k]
        a = norm(raw)
        if a.isdigit() and k + 2 < len(ws) and re.sub(r"\W", "", ws[k + 1][2].lower()) in ("by", "x", "to"):
            b = norm(ws[k + 2][2])
            if b.isdigit():
                sep = "x" if re.sub(r"\W", "", ws[k + 1][2].lower()) in ("by", "x") else "-"
                out.append((s, ws[k + 2][1], f"{a}{sep}{b}", n))
                k += 3
                continue
        out.append((s, e, a if a.isdigit() else raw, n))
        k += 1
    return out


LABEL_FILLER = {"that", "the", "a", "an", "and", "of", "to", "is", "it", "i", "you", "we", "so", "but", "or",
                "then", "this", "those", "these", "was", "are", "in", "on", "at", "for", "with", "my"}


def labels_in(words: list[tuple[float, float, str, str]], a: float, b: float) -> list[dict]:
    """Labels for the numbers he says between source seconds a and b: the number and the word after it."""
    out = []
    ws = _spoken_numbers([w for w in words if a <= w[0] < b])
    for k, (s, e, raw, _n) in enumerate(ws):
        if re.search(r"\d", raw):
            nxt = [ws[j][2] for j in range(k + 1, min(k + 3, len(ws)))]
            after = [w for w in nxt[:1] if not re.search(r"\d", w)]
            if after and re.sub(r"\W", "", after[0].lower()) in LABEL_FILLER:
                continue                    # "three that" says nothing on screen: no label
            text = " ".join([raw] + after).upper()
            text = re.sub(r"[^\w%+/ -]", "", text)[:18].strip()
            if out and s - out[-1]["src"] < 1.2:
                continue
            out.append({"src": s, "text": text})
    return out


def words_of(words_json: str | Path) -> list[tuple[float, float, str, str]]:
    """(start, end, word as said, word normalised) from a transcript."""
    d = json.loads(Path(words_json).read_text())
    ws = [w for s in d.get("segments", []) for w in (s.get("words") or [])] if isinstance(d, dict) else d
    return [(float(w["start"]), float(w["end"]), w["word"].strip(), re.sub(r"\W+", "", w["word"].lower())) for w in ws]


# ---------------------------------------------------------------- looks from the library

def looks_for(m: dict, n: int = 3) -> list[dict]:
    """Named looks from the library, tinted to this video's own colours, in an order seeded by the video so
    different videos start from different looks (style variety)."""
    from .arsenal import LOOKS, pick_accent
    cols = [c for s in m["shots"] for c in (s.get("colours") or [])]
    accent = pick_accent(cols) if cols else "#5a7a9a"
    seed = int(hashlib.sha1(Path(m["video"]).name.encode()).hexdigest(), 16)
    names = sorted(LOOKS)
    names = names[seed % len(names):] + names[:seed % len(names)]
    out = []
    for name in names[:n]:
        L = LOOKS[name]
        fam = L["fonts"][0]
        lib_accent = L["accents"][0]
        out.append({"name": name, "family": fam, "accent": accent, "library_accent": lib_accent,
                    "sign": {"template": "sign_card", "family": fam, "fill": "#111111", "color": "#ffffff",
                             "accent": accent, "radius": 0.18 if fam in FAMILY_WIDE else 0.08, "entry": "pop"},
                    "label": {"look": "box", "family": fam, "color": "#111111", "box": accent, "entry": "pop",
                              "size": 60 if fam in FAMILY_WIDE else 72}})
    return out


# ---------------------------------------------------------------- generate

def assemble(m: dict, us: list[dict], opening: dict, mode: str, target: tuple[float, float]) -> list[list[float]]:
    """The pieces of one edit: the opening first, then his lines in order (not repeating the opening);
    `short` keeps only the lines with a number or a hook type until the target length."""
    a0, b0 = whole(opening["in"], opening["out"], m)
    pieces = [[a0, b0]]
    rest = [u for u in us if u["out"] <= a0 + 0.05 or u["in"] >= b0 - 0.05]
    if mode == "short":
        keep = [u for u in rest if re.search(r"\d", u["text"]) or u["hook_types"]]
        total = b0 - a0
        chosen = []
        for u in keep:
            if total + (u["out"] - u["in"]) > target[1]:
                continue
            chosen.append(u)
            total += u["out"] - u["in"]
        for u in sorted(rest, key=lambda u: hook_rank(u["hook_types"], u["text"], u["i"], len(us))):
            if total >= target[0] or u in chosen or CTA.search(u["text"]):
                continue
            if total + (u["out"] - u["in"]) <= target[1] + 3:
                chosen.append(u)
                total += u["out"] - u["in"]
        rest = sorted(chosen, key=lambda u: u["in"])
    for u in rest:
        if pieces and abs(u["in"] - pieces[-1][1]) < 0.05:
            pieces[-1][1] = u["out"]                   # neighbours in the source join into one piece
        else:
            pieces.append([u["in"], u["out"]])
    return [[round(a, 3), round(b, 3)] for a, b in pieces]


def length(pieces: list[list[float]]) -> float:
    return round(sum(b - a for a, b in pieces), 3)


def punch_ins(m: dict, pieces: list[list[float]], every: float = 4.0) -> list[dict]:
    """Punch-ins on talking stretches so something changes on screen every few seconds; never on a lift or an
    inset. Where his old title shows (after the first window, which carries the hook on the title's cover),
    the punch-in is deep enough to crop the title out, so no cover has to sit there."""
    out, t, n = [], 0.0, 0
    titles = m.get("title") or []
    for a, b in pieces:
        x = a
        while x < b - 1.0:
            e = min(b, x + every)
            mid = (x + e) / 2
            shot = next((s for s in m["shots"] if s["start"] <= mid < s["end"]), None)
            busy = (shot and (shot.get("lift") or {}).get("likely")) or any(
                i["start"] < e and x < i["end"] for i in m.get("insets") or [])
            anchor = ((shot.get("faces") or [None])[0] or shot.get("person")) if shot else None
            title = next((tt for tt in titles if tt["start"] < e and x < tt["end"]), None)
            first = t == 0.0 and x == a
            if not busy and anchor and not first:
                f = anchor
                fx, fy = round((f[0] + f[2]) / 2, 3), (f[1] + f[3]) / 2
                if title:
                    # deep enough that the crop's top sits under the title even at the frame's foot
                    need = 1.0 / max(0.05, 1.0 - title["box"][3] - 0.015)
                    z = round(max((1.3, 1.38)[n % 2], need + (0.04 if n % 2 else 0.0)), 3)
                    if z > 1.6:
                        x = e
                        continue
                    cy = title["box"][3] + 0.5 / z + 0.01          # the crop's top sits just under the title
                    out.append({"from": round(t + x - a, 3), "to": round(t + e - a, 3), "zoom": z, "x": fx,
                                "y": round(min(cy, 1 - 0.5 / z), 3)})
                elif n % 2 == 1:
                    out.append({"from": round(t + x - a, 3), "to": round(t + e - a, 3), "zoom": 1.15, "x": fx,
                                "y": round(min(max(fy, 0.3), 0.6), 3)})
                n += 1
            x = e
        t += b - a
    return out


def candidate(m: dict, words: list, us: list[dict], opening: dict, mode: str, look: dict, intent: str,
              target: tuple[float, float], song: dict | None = None, hook: str | None = None) -> dict:
    pieces = assemble(m, us, opening, mode, target)
    hook = hook or (hook_line(opening["text"]) if opening.get("text") else None)
    if not hook:
        # a lift or an inset opens: the hook is his first line that fits a hook type, in his words
        best = sorted(us, key=lambda u: (hook_rank(u["hook_types"], u["text"], u["i"], len(us)), u["i"]))
        hook = hook_line(best[0]["text"]) if best else ""
    labels = []
    t = 0.0
    for a, b in pieces:
        for lb in labels_in(words, a, b):
            labels.append({"at": round(t + lb["src"] - a, 3), "text": lb["text"]})
        t += b - a
    return {
        "angle": f"{opening['kind']}-{mode}", "intent": intent, "mode": mode,
        "hook": {"line": hook, "type": opening.get("type"), "clip": None, "mode": "front", "draft": False},
        "opening": {"in": pieces[0][0], "out": pieces[0][1], "kind": opening["kind"]},
        "pieces": pieces, "framing": [] if mode == "short" else punch_ins(m, pieces),
        "look": look, "labels": [lb for lb in labels if lb["at"] > 2.0],
        "song": song, "length": length(pieces),
    }


def hook_options(m: dict, us: list[dict]) -> list[str]:
    """Hook lines in his own words, best first: his old title, then his strongest lines (no calls to action)."""
    ranked = sorted(us, key=lambda u: (hook_rank(u["hook_types"], u["text"], u["i"], len(us)), u["i"]))
    title = (m.get("title") or [{}])[0].get("text")
    out = []
    for h in ([hook_line(title.split(" / ")[0], 8) if title and not re.search(r"\d", title) else None]
              + [hook_line(u["text"]) for u in ranked if not CTA.search(u["text"])]):
        if h and h not in out and len(h.replace("|", " ")) >= 6:
            out.append(h)
    return out


def generate(m: dict, words_json: str | Path, intent: str = "viral", songs: list[str] | None = None,
             max_bundles: int = 6) -> list[dict]:
    """Bundles: each a new angle (first shot or line, hook line, a body to match, a look, a song on a short)."""
    from . import intent as it
    target = tuple(it.get(intent)["edit"]["seconds"])
    words = words_of(words_json)
    us = units(m)
    if not us:
        raise EditError("the video has no spoken lines to build from; transcribe it first")
    opens = openings(m, us)
    looks = looks_for(m, 3)
    hooks = hook_options(m, us)
    songs = songs or []
    cands, used = [], set()
    for k, op in enumerate(opens[:max_bundles]):
        mode = "short" if k % 3 == 2 else "full"
        look = looks[k % len(looks)]
        song = ({"id": Path(songs[k % len(songs)]).stem, "url": songs[k % len(songs)], "gain_db": -21}
                if songs and mode == "short" else None)
        own = hook_line(op["text"]) if op.get("text") and not CTA.search(op["text"]) else None
        hook = own if own and own not in used else next((h for h in hooks if h not in used), own or (hooks or [""])[0])
        used.add(hook)
        c = candidate(m, words, us, op, mode, look, intent, target, song, hook=hook)
        c.update(id=f"b{k + 1}", kind="bundle", parent=None, changed=[])
        cands.append(c)
    return cands


LIFT_WORDS = {"bench": "bench", "squat": "squat", "deadlift": "deadlift", "rdl": "deadlift", "rdls": "deadlift"}


def topic_lift(m: dict) -> str | None:
    """The lift the video talks about most (bench, squat or deadlift), from his words."""
    counts: dict[str, int] = {}
    for ln in m.get("lines") or []:
        for w in re.findall(r"[a-z]+", ln["text"].lower()):
            if w in LIFT_WORDS:
                counts[LIFT_WORDS[w]] = counts.get(LIFT_WORDS[w], 0) + 1
    return max(counts, key=counts.get) if counts else None


def cutaway(m: dict, words: list, c: dict, footage: list[dict], share: float = 0.3) -> dict | None:
    """A whole rep from another shoot laid over a talking stretch (picture only, his voice goes on): where he
    names the lift after the hook, else about 40% in. Never over a lift or an inset, never past `share` of
    the video, never in the first 3 s."""
    if not footage:
        return None
    rep = footage[int(hashlib.sha1(c["id"].encode()).hexdigest(), 16) % len(footage)]
    dur = round(rep["to"] - rep["from"], 3)
    if dur > share * c["length"]:
        return None
    tw = timeline_words(c, words)
    names = [w.start for w in tw if re.sub(r"\W", "", w.text.lower()) in LIFT_WORDS and w.start > 3.0]
    candidates = names + [round(0.4 * c["length"], 2)]
    for at in candidates:
        if at + dur > c["length"] - 1.0:
            continue
        src = sv.timeline_to_source(c["pieces"], at)
        src_end = sv.timeline_to_source(c["pieces"], at + dur)
        if src is None or src_end is None:
            continue
        clash = any((s.get("lift") or {}).get("likely") and s["start"] < src_end and src < s["end"] for s in m["shots"])
        clash = clash or any(i["start"] < src_end and src < i["end"] for i in m.get("insets") or [])
        if not clash:
            return {"at": round(at, 3), "dur": dur, "file": rep["file"], "from": rep["from"], "to": rep["to"],
                    "lift": rep.get("lift")}
    return None


def singles(m: dict, words_json: str | Path, base: dict, taken: set[str], given: list[str] | None = None,
            footage: list[dict] | None = None) -> list[dict]:
    """Children of one bundle that change one thing each: the hook line only, the opening only."""
    from . import intent as it
    target = tuple(it.get(base["intent"])["edit"]["seconds"])
    words = words_of(words_json)
    us = units(m)
    out = []
    alt_hook = next((h for h in (given or []) + hook_options(m, us) if h != base["hook"]["line"] and h not in taken),
                    None)
    if alt_hook:
        c = copy.deepcopy(base)
        c.update(id=f"{base['id']}-hook", kind="single", parent=base["id"], changed=["hook.line"])
        c["hook"]["line"] = alt_hook
        c.pop("score", None)
        out.append(c)
    if footage:
        c = copy.deepcopy(base)
        cut = cutaway(m, words, c, footage)
        if cut:
            c.update(id=f"{base['id']}-broll", kind="single", parent=base["id"], changed=["broll"])
            c["broll"] = [cut]
            c["labels"] = [lb for lb in c["labels"] if not cut["at"] - 0.5 < lb["at"] < cut["at"] + cut["dur"] + 0.3]
            c.pop("score", None)
            out.append(c)
    alt_open = next((o for o in openings(m, us) if abs(o["in"] - base["opening"]["in"]) > 0.3), None)
    if alt_open:
        c = candidate(m, words, us, alt_open, base["mode"], base["look"], base["intent"], target, base["song"],
                      hook=base["hook"]["line"])
        c.update(id=f"{base['id']}-open", kind="single", parent=base["id"], changed=["opening", "structure"])
        out.append(c)
    return out


# ---------------------------------------------------------------- gates and placement

def place_graphics(m: dict, c: dict) -> dict:
    """Ask the solver for every box: the old title's covers (the hook rides on the first), the hook sign,
    the labels. Graphics with no room are dropped and listed."""
    pieces, framing = c["pieces"], c["framing"]
    covers = sv.covers(m, pieces, framing=framing)
    hook_dur = 3.0
    fixed, graphics, dropped = [], [], []
    hook_on_cover = next((cv for cv in covers if cv["at"] <= 0.05), None)   # the title is up on frame 1
    if not hook_on_cover and covers and covers[0]["at"] < hook_dur:
        # a title arrives while the hook would be up: when its box is in the hook band and clear from frame 1,
        # the one sign starts on frame 1 there and stays over the title (never two signs with the same line)
        cv = covers[0]
        band = sv.SLOTS["hook"].y
        if band[0] <= cv["box"][1] and cv["box"][3] <= band[1] + 0.06 and \
                sv.clear(cv["box"], sv.blocks_over(m, pieces, 0.0, cv["at"], False, [], framing)):
            covers[0] = {**cv, "at": 0.0, "dur": round(cv["at"] + cv["dur"], 3)}
            hook_on_cover = covers[0]
    for cv in covers:
        graphics.append({"kind": "sign", "text": c["hook"]["line"], "at": cv["at"], "dur": cv["dur"], "box": cv["box"],
                         "cover": True})
        fixed.append(sv.Placed(f"cover@{cv['at']}", cv["at"], cv["dur"], cv["box"], 1.0, "cover"))
    reqs = []
    if not hook_on_cover:
        # the hook leaves when a title cover (which carries the same line) arrives, so it never shows twice
        until = min([hook_dur] + [cv["at"] for cv in covers if 0.05 < cv["at"] < hook_dur])
        w, h = sv.text_size(c["hook"]["line"], 70, c["look"]["family"])
        reqs.append(sv.Request("hook", 0.0, until, min(max(w, 0.5), 0.84), max(h, 0.1), "hook",
                               min_dur=min(1.5, until)))
    for k, lb in enumerate(c["labels"]):
        w, h = sv.text_size(lb["text"], c["look"]["label"]["size"], c["look"]["family"])
        real = sv.rendered_duration("pop-outline", {**c["look"]["label"], "text": lb["text"], "duration": 1.6}, 1.6)
        reqs.append(sv.Request(f"label{k}", lb["at"], real, w, h, "popup", min_dur=min(real, 0.8)))
    for p in sv.place(m, pieces, reqs, placed=fixed, framing=framing):
        if not p.box:
            dropped.append(p.id)
            continue
        if p.id == "hook":
            graphics.append({"kind": "sign", "text": c["hook"]["line"], "at": 0.0, "dur": p.dur, "box": p.box,
                             "cover": False})
        else:
            lb = c["labels"][int(p.id[5:])]
            graphics.append({"kind": "label", "text": lb["text"], "at": p.at, "dur": p.dur, "box": p.box,
                             "scale": p.scale})
    c["graphics"] = sorted(graphics, key=lambda g: g["at"])
    c["dropped"] = dropped
    return c


def source_cuts(m: dict | None, pieces: list[list[float]]) -> list[float]:
    """The video's own cuts that fall inside the pieces, as timeline seconds."""
    if not m:
        return []
    out, t = [], 0.0
    for a, b in pieces:
        out += [round(t + s["start"] - a, 3) for s in m["shots"] if a + 0.05 < s["start"] < b - 0.05]
        t += b - a
    return out


def max_gap(c: dict, m: dict | None = None) -> float:
    """The longest stretch with nothing new on screen (a cut, his own cuts too, a punch-in or a graphic)."""
    t, events = 0.0, [0.0]
    for a, b in c["pieces"]:
        t += b - a
        events.append(round(t, 3))
    events += source_cuts(m, c["pieces"])
    events += [f["from"] for f in c["framing"]] + [f["to"] for f in c["framing"]]
    events += [g["at"] for g in c.get("graphics", [])]
    events = sorted(set(e for e in events if e <= c["length"]))
    return max((b - a for a, b in zip(events, events[1:])), default=c["length"])


def gates(m: dict, c: dict, target: tuple[float, float]) -> list[str]:
    """Why a candidate may not go on: house rules on its words, its length, its hook placement, its pace."""
    from . import knowledge
    fails = []
    texts = [("on_screen", c["hook"]["line"].replace("|", " "))] + [("on_screen", g["text"]) for g in c.get("graphics", [])]
    for ctx, txt in texts:
        for br in knowledge.check_text(txt, ctx):
            fails.append(f"rule {br['id']}: {txt!r}")
    lo, hi = target
    if not lo - 3 <= c["length"] <= max(hi, 60):
        fails.append(f"length {c['length']:.1f}s outside {lo}-{hi}s")
    if not any(g["kind"] == "sign" and g["at"] <= 0.1 for g in c.get("graphics", [])):
        fails.append("the hook found no clear box on frame 1")
    if max_gap(c, m) > 8.0:
        fails.append(f"nothing new on screen for {max_gap(c, m):.1f}s")
    return fails


def signature(c: dict) -> tuple:
    return (round(c["opening"]["in"], 1), c["hook"]["line"], c["look"]["name"], c["mode"])


def plan_set(m: dict, words_json: str | Path, intent: str = "viral", songs: list[str] | None = None) -> list[dict]:
    """Generate, place and gate. Every candidate keeps its gate results; duplicates are dropped."""
    from . import intent as it
    target = tuple(it.get(intent)["edit"]["seconds"])
    out, seen = [], set()
    for c in generate(m, words_json, intent, songs):
        if signature(c) in seen:
            continue
        seen.add(signature(c))
        place_graphics(m, c)
        c["gates"] = gates(m, c, target)
        out.append(c)
    return out


def describe(cands: list[dict]) -> str:
    lines = []
    for c in cands:
        mark = "ok " if not c.get("gates") else "NO "
        lines.append(f"{mark}{c['id']:<10} {c['kind']:<6} {c['angle']:<12} {c['length']:5.1f}s  look {c['look']['name']:<14}"
                     f" hook {c['hook']['line']!r}" + (f"  changed {c['changed']}" if c.get("changed") else ""))
        for g in c.get("gates") or []:
            lines.append(f"      gate: {g}")
        if c.get("dropped"):
            lines.append(f"      dropped (no room): {', '.join(c['dropped'])}")
    return "\n".join(lines)


# ---------------------------------------------------------------- score and pick

def timeline_words(c: dict, words: list[tuple[float, float, str, str]]):
    """His words as they fall in the edit (seconds on the timeline)."""
    from .transcript import Word
    out, t = [], 0.0
    for a, b in c["pieces"]:
        for s, e, raw, _n in words:
            if a <= s and e <= b + 0.05:
                out.append(Word(raw, round(t + s - a, 3), round(t + min(e, b) - a, 3)))
        t += b - a
    return out


def visual_changes(c: dict, m: dict | None = None) -> list[float]:
    t, cuts = 0.0, source_cuts(m, c["pieces"])
    for a, b in c["pieces"][:-1]:
        t += b - a
        cuts.append(round(t, 3))
    cuts += [f["from"] for f in c["framing"]] + [f["to"] for f in c["framing"] if f["to"] < c["length"]]
    return sorted(set(cuts))


def score_candidate(c: dict, words: list, judge: dict | None = None, m: dict | None = None) -> dict:
    """The virality score read through the candidate's intent: total, tier and parts. With no judgements the
    lens holds the tier at B or below, as it should: Claude or Michael judge the story before an S or A."""
    from . import intent as it
    from . import score as sc
    tw = timeline_words(c, words)
    s = sc.score(tw, c["length"], visual_changes(c, m), {"width": 1080, "height": 1920}, None, judge or {})
    lens = it.lens(s, c["intent"], judge or {})
    c["score"] = {"total": s.total, "intent": lens["intent"], "lens_total": lens["total"], "tier": lens["tier"],
                  "gates": lens["gates"], "parts": [{"name": p["name"], "points": p["points"], "out_of": p["out_of"]}
                                                    for p in lens["parts"]]}
    return c


def pick(cands: list[dict], n: int = 5) -> list[dict]:
    """The best bundle, its single-change children (so a win can be traced to one change), then the best
    other bundles that differ from those already picked in opening, hook and look."""
    ok = [c for c in cands if not c.get("gates")]
    bundles = sorted((c for c in ok if c["kind"] == "bundle"), key=lambda c: -c["score"]["lens_total"])
    if not bundles:
        return []
    chosen = [bundles[0]]
    chosen += [c for c in ok if c.get("parent") == bundles[0]["id"]][: min(3, n - 2)]
    for c in bundles[1:]:
        if len(chosen) >= n:
            break
        same = sum(c["opening"]["in"] == p["opening"]["in"] for p in chosen) + sum(
            c["hook"]["line"] == p["hook"]["line"] for p in chosen)
        if same < 2:
            chosen.append(c)
    for c in bundles[1:]:                     # still short: take the next best anyway
        if len(chosen) >= n:
            break
        if c not in chosen:
            chosen.append(c)
    return chosen[:n]


# ---------------------------------------------------------------- render

def steps(c: dict, source: str, out: str) -> list[list[str]]:
    """The ordinary stylebrain commands that build one candidate, in order (one change per command)."""
    from .media import info
    dur = info(source).duration
    a0, b0 = c["pieces"][0]
    cmds: list[list[str]] = []
    if b0 < dur - 0.1:
        cmds.append(["cut", f"{b0:.3f}", f"{dur:.3f}"])
    if a0 > 0:
        cmds.append(["cut", "0", f"{a0:.3f}"])
    for a, b in c["pieces"][1:]:
        cmds.append(["add-source", source, "--from", f"{a:.3f}", "--to", f"{b:.3f}"])
    for f in c["framing"]:
        cmds.append(["reframe", "--from", f"{f['from']:.3f}", "--to", f"{f['to']:.3f}", "--zoom", str(f["zoom"]),
                     "--x", str(f["x"]), "--y", str(f["y"]), "--no-preview"])
    for k, br in enumerate(c.get("broll") or []):
        cmds.append(["broll", br["file"], "--from", f"{br['from']:.3f}", "--to", f"{br['to']:.3f}",
                     "--at", f"{br['at']:.3f}", "--name", f"broll{k}"])
    sign, label = c["look"]["sign"], c["look"]["label"]
    for k, g in enumerate(c.get("graphics", [])):
        if g["kind"] == "sign":
            sets = {k2: v for k2, v in sign.items() if k2 != "template"}
            sets.update(text=g["text"], rect=g["box"], duration=g["dur"])
            if g["at"] == 0:
                sets["entry"] = "cut"
            cmd = ["effect-place", "tx-sign-card", "--at", f"{g['at']:.3f}", "--label", f"sign{k}"]
            cmd += ["--frame1"] if g["at"] == 0 else []
        else:
            sets = dict(label)
            sets.update(text=g["text"], duration=g["dur"], x=round((g["box"][0] + g["box"][2]) / 2, 4),
                        y=round((g["box"][1] + g["box"][3]) / 2, 4), size=round(label["size"] * g.get("scale", 1.0)))
            cmd = ["effect-place", "pop-outline", "--at", f"{g['at']:.3f}", "--label", f"label{k}"]
        for key, v in sets.items():
            cmd += ["--set", f"{key}={json.dumps(v) if isinstance(v, (list, dict)) else v}"]
        cmds.append(cmd)
    if c.get("song"):
        cmds.append(["music-add", c["song"]["url"], "--gain", str(c["song"]["gain_db"])])
    meta = ["recipe-set", "--intent", c["intent"], "--angle", c["angle"], "--look", c["look"]["name"],
            "--fonts", c["look"]["family"], "--hook-line", c["hook"]["line"].replace("|", " "), "--hook-mode", "front"]
    if c["hook"].get("type"):
        meta += ["--hook-type", c["hook"]["type"]]
    if c["hook"].get("draft"):
        meta += ["--hook-draft"]
    if c.get("parent_recipe"):
        meta += ["--parent", c["parent_recipe"]]
    cmds.append(meta)
    cmds.append(["export", out])
    return cmds


def qa(c: dict, m: dict, out: str, ocr=None) -> list[str]:
    """Checks on the rendered file itself: the old title's words must not show anywhere they are not
    covered (read back with the text reader at each stretch it had, and at the cut points)."""
    from .media import read_frame
    from . import videomap
    ocr = ocr or videomap.ocr_image
    problems = []
    title_words = {w for t in m.get("title") or [] for w in re.findall(r"[a-z]{4,}", t["text"].lower())}
    if not title_words:
        return problems
    times = []
    for t in m.get("title") or []:
        for a, b in sv.source_spans(c["pieces"], t["start"], t["end"]):
            times.append(round((a + b) / 2, 2))
    times += [round(x + 0.1, 2) for x in visual_changes(c)[:6]]
    for t in sorted(set(x for x in times if x < c["length"])):
        try:
            seen = " ".join(txt.lower() for txt, conf, _box in ocr(read_frame(out, t, width=720)) if conf >= 0.5)
        except EditError:
            continue
        found = [w for w in title_words if w in seen and w not in c["hook"]["line"].lower()]
        if len(found) >= 2:
            problems.append(f"the old title shows at {t:.1f}s ({', '.join(sorted(found)[:4])})")
    return problems


def _run(project: str, args: list[str], base: str | Path = ".") -> str:
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "stylebrain.cli", "-p", project, *args], cwd=base, capture_output=True,
                       text=True)
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        raise EditError(f"`stylebrain {' '.join(args[:2])}` failed: {out[-400:]}")
    return out


def render(c: dict, source: str, out: str, project: str, map_path: str | None, words: list,
           base: str | Path = ".", log=print) -> dict:
    """Build and export one candidate as an ordinary project, then write its record."""
    import shutil
    from . import record as rec
    from . import recipes
    pdir = Path(base) / ".stylebrain" / project
    if pdir.exists():
        shutil.rmtree(pdir)
    cur = Path(base) / ".stylebrain" / "CURRENT"
    keep = cur.read_text() if cur.exists() else None
    _run(project, ["new", project, "--source", source], base)
    if keep is not None:
        cur.write_text(keep)
    report = []
    for cmd in steps(c, source, out):
        said = _run(project, cmd, base)
        if cmd[0] in ("export",):
            report = [ln for ln in said.splitlines() if "problem" in ln or "ready to post" in ln or "LUFS" in ln]
    m = json.loads(Path(map_path).read_text()) if map_path and Path(map_path).exists() else None
    c["render"] = {"file": out, "report": report, "qa": qa(c, m, out) if m else []}
    found = recipes.read(Path(out).with_suffix(".recipe.json")) if Path(out).with_suffix(".recipe.json").exists() else []
    if found:
        recipe = found[0]
        recipe.update({"angle": c["angle"], "parent": c.get("parent_recipe"), "changed": c.get("changed", [])})
        row = rec.from_recipe(recipe, c["intent"], base)
        row["map"] = map_path
        rec.measure(row, timeline_words(c, words), c["length"], visual_changes(c, m), {"width": 1080, "height": 1920})
        rec.save(row, base)
        c["record"] = row["id"]
    log(f"  rendered {Path(out).name}: " + "; ".join(report[-2:] + c["render"]["qa"]))
    return c


def _toks(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 or w.isdigit()}


def affinity(hook: dict, c: dict, m: dict) -> float:
    """How well a hook line fits a bundle's opening: shared words with the opening line, a number on a
    lift or a proof picture, and a matching hook type."""
    a, b = c["opening"]["in"], c["opening"]["out"]
    said = " ".join(ln["text"] for ln in m.get("lines") or [] if ln["start"] < b and a < ln["end"])
    score = len(_toks(hook["line"]) & _toks(said))
    kind = c["opening"].get("kind")
    if kind in ("lift", "inset") and re.search(r"\d", hook["line"]):
        score += 2
    if hook.get("type") and hook.get("type") == c["hook"].get("type"):
        score += 1
    return score


def pair_hooks(bundles: list[dict], hooks: list[dict], m: dict) -> list[dict]:
    """Give each bundle the free hook line that fits its opening best (then the next unused one)."""
    from itertools import permutations
    k = min(len(bundles), len(hooks))
    if k == 0:
        return []
    best, best_score = None, -1.0
    for perm in permutations(range(len(hooks)), k):          # at most a few hundred: try them all
        sc = sum(affinity(hooks[j], bundles[i], m) for i, j in enumerate(perm))
        if sc > best_score:
            best, best_score = perm, sc
    out = [hooks[j] for j in best]
    for i in range(k, len(bundles)):                          # more bundles than lines: reuse the best fits
        out.append(max(hooks, key=lambda h: affinity(h, bundles[i], m)))
    return out


def run(video: str, words_json: str, out_dir: str, name: str | None = None, map_path: str | None = None,
        intent: str = "viral", songs: list[str] | None = None, hooks: list[dict] | None = None, n: int = 5,
        plan_only: bool = False, base: str | Path = ".", log=print, footage_index: str | None = None) -> dict:
    """The whole engine on one video: map, plan, place, gate, score, pick, render. Returns the set."""
    from . import videomap
    name = name or Path(video).stem
    if map_path and Path(map_path).exists():
        m = json.loads(Path(map_path).read_text())
    else:
        log("reading the video (video map) ...")
        m = videomap.build(video, words=words_json)
        map_path = str(videomap.save(m, map_path or Path(base) / ".stylebrain" / "maps" / f"{name}.json"))
    cands = plan_set(m, words_json, intent, songs)
    if hooks:
        bundles = [c for c in cands if c["kind"] == "bundle"]
        for c, h in zip(bundles, pair_hooks(bundles, hooks, m)):
            c["hook"].update(line=h["line"], type=h.get("type") or c["hook"]["type"], draft=bool(h.get("draft")))
            place_graphics(m, c)
            from . import intent as it
            c["gates"] = gates(m, c, tuple(it.get(intent)["edit"]["seconds"]))
    words = words_of(words_json)
    for c in cands:
        if not c.get("gates"):
            score_candidate(c, words, m=m)
    from . import intent as it
    target = tuple(it.get(intent)["edit"]["seconds"])
    ok = sorted((c for c in cands if not c.get("gates")), key=lambda c: -c["score"]["lens_total"])
    if ok:
        given = [h["line"] for h in hooks or []]
        pool = None
        if footage_index and Path(footage_index).exists():
            from .clipindex import whole_reps
            pool = whole_reps(json.loads(Path(footage_index).read_text()), topic_lift(m), base=base)
        for c in singles(m, words_json, ok[0], {x["hook"]["line"] for x in cands if x["id"] == ok[0]["id"]}, given,
                         pool):
            place_graphics(m, c)
            c["gates"] = gates(m, c, target)
            if not c["gates"]:
                score_candidate(c, words, m=m)
            cands.append(c)
    picks = pick(cands, n)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    result = {"video": video, "map": map_path, "intent": intent, "candidates": cands, "picks": [c["id"] for c in picks]}
    if not plan_only:
        for k, c in enumerate(picks, 1):
            if c.get("parent"):
                parent = next((p for p in picks if p["id"] == c["parent"]), None)
                c["parent_recipe"] = parent.get("record") if parent else None
            c["file"] = str(out / f"{name}-v{k}-{c['angle']}.mp4")
            render(c, video, c["file"], f"remix-{name}-v{k}", map_path, words, base, log)
    (out / f"{name}.remix.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=str) + "\n")
    return result


def summary(result: dict) -> str:
    lines = [f"{len(result['candidates'])} candidates, {len(result['picks'])} picked (intent {result['intent']})"]
    for c in result["candidates"]:
        picked = "PICK" if c["id"] in result["picks"] else "    "
        sc = c.get("score") or {}
        lines.append(f"{picked} {c['id']:<9} {c['kind']:<6} {c['angle']:<12} {c['length']:5.1f}s  "
                     f"{sc.get('lens_total', '-'):>3} {sc.get('tier', '-'):<2} {c['look']['name']:<14} "
                     f"{c['hook']['line'].replace('|', ' ')!r}" + (f" [{', '.join(c['changed'])}]" if c.get("changed") else ""))
        for g in c.get("gates") or []:
            lines.append(f"       gate: {g}")
        if c.get("file"):
            lines.append(f"       -> {c['file']}")
            for ln in (c.get("render") or {}).get("report", []):
                if "problem" in ln:
                    lines.append(f"       {ln.strip()}")
            for q in (c.get("render") or {}).get("qa", []):
                lines.append(f"       check: {q}")
    return "\n".join(lines)

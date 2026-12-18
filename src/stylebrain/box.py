"""The box: checks that an idea, a hook or a script fits what Michael asked for on 9 and 10 Dec 2026.

Three things he said are held here so no thread has to remember them:

- An idea is planned as a loop chain, not a premise (`hook-loop-chain`): its note names the premise,
  loop 1 and the second it closes (six seconds at most, `loop1-closes-in-6s`), loop 2, the re-hook
  and the length. `loop_note` writes that note in one shape and `parse_note` reads it back.
- The box is stat maxing (`stat-maxing-is-the-box`): the lift stays in frame as proof and the hook is
  another stat, a test on himself or another person, never the lift, his physique or his knowledge
  (`box-hook-not-lift-physique-knowledge`). Ideas stay inside his program (`stay-on-program`), stay
  on fitness (`no-lockpicking-fitness-first`) and never use the coding twist (`box-no-coding-twist`).
- A script must not read as machine-written (`humanize-scripts`). `voice_check` is the cheap lint
  for the tells that kept showing up in scripts written for him; the full humanizer skill is the
  second pass, not a replacement.

`zyloh_ideas` turns the list of his old Minecraft clips into calendar ideas by formula, so a batch of
"then and now" reels costs a command and not a conversation.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

PARTS = ("PREMISE", "LOOP 1", "LOOP 2", "RE-HOOK", "LENGTH")
MAX_CLOSE_S = 6.0
BOX_LINE = "BOX: stat maxing (lift is the maxed stat and stays in frame; the hook is the other stat, the test or the person)."
FILMING_LINE = "FILMING: solo tripod and mic, inside his programmed session, no change to lifts, weights or sets."

# Length bands from the 49-video study he confirmed (`length-from-loops`): what a structure can carry.
LENGTH_BANDS = {"one loop": (8, 16), "two beats": (18, 35), "counted loop": (40, 90), "stake with checkpoints": (150, 180)}

# A hook that opens on the lift itself. A note, never a fail: his choice on 18 Dec 2026. The hook backtest does not
# prove lift openings help (3x the outlier odds on 134 hooks fell to 1.5x on 271, not a clear result).
LIFT_FIRST = (
    r"^\s*(new |all[- ]time |lifetime )?(pr|pb|personal (record|best))\b",
    r"^\s*\d{3,4}\s*(lb|lbs|kg|kilos?|pounds?)\b",
)
LIFT_NOTE = "hook opens on the lift (\"{0}\"): allowed; put a question or a stake on screen with it so the lift opens a loop"
# A hook that leads with his body or his expertise. Each pattern is one way those openers start.
LIFT_LED = (
    r"^\s*(how to|\d+ (cues?|tips?|mistakes?|exercises?|rules?) )",
    r"^\s*(the )?(best|top \d+|only) (exercise|cue|way|tip)s?\b",
    r"^\s*(stop|never) (doing|wasting)\b",
    r"^\s*as an? (elite|world[- ]class|516 dots) (power)?lifter\b",
    r"^\s*(elite )?powerlifter (rates|reacts|explains)\b",
    r"^\s*(physique|shredded|abs) (check|update)\b",
)
OFF_PROGRAM = (r"\bskip(s|ped)? (the|a|my) set\b", r"\bextra sets?\b", r"\b(until|till|to) (i )?fail(ure)?\b",
               r"\bmax(ing)? out\b", r"\b1 ?rm (test|attempt)\b", r"\bfor every (miss|loss|fail)\w* i (add|do)\b",
               r"\b(add|drop)s? (weight|plates?) (each|every) (time|round|loss|win)\b")
OFF_FITNESS = (r"\block ?pick\w*", r"\bpick(s|ing|ed)? (a|the|this|my) (pad)?lock\b", r"\bpadlock\b")
CODING_TWIST = (r"\bi (coded|programmed)\b", r"\bi (built|wrote|made) (an?|my own) (app|tool|script|program|bot)\b")


def loop_note(premise: str, loop1: str, close_s: float, loop2: str, rehook: str, length: str, extra: str = "") -> str:
    """The note every stat maxing idea carries, in the one shape `parse_note` reads."""
    def stop(s: str) -> str:
        s = s.strip()
        return s if s.endswith((".", "?", "!")) else s + "."
    close = f"{close_s:g}"
    parts = [BOX_LINE, f"PREMISE: {stop(premise)}", f"LOOP 1: {stop(loop1)} Closes at {close} s.", f"LOOP 2: {stop(loop2)}",
             f"RE-HOOK: {stop(rehook)}", f"LENGTH: {stop(length)}", FILMING_LINE]
    if extra.strip():
        parts.append(stop(extra))
    return " ".join(parts)


def parse_note(note: str | None) -> dict:
    """{"premise", "loop 1", "loop 2", "re-hook", "length", "close_s"} for the parts a note has."""
    note = note or ""
    marks = [(m.start(), m.group(1)) for m in re.finditer(r"\b(PREMISE|LOOP 1|LOOP 2|RE-HOOK|LENGTH|FILMING|BOX|EVIDENCE|LAWS):", note)]
    out: dict = {}
    for n, (pos, name) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(note)
        out[name.lower()] = note[pos + len(name) + 1:end].strip()
    m = re.search(r"closes?[^.]*?\b(?:at|in|within)\s+(?:about\s+)?(\d+(?:\.\d+)?)(?:\s*(?:to|-)\s*(\d+(?:\.\d+)?))?\s*s\b", out.get("loop 1", ""), re.IGNORECASE)
    if m:
        out["close_s"] = float(m.group(2) or m.group(1))
    m = re.search(r"(\d+)(?:\s*(?:to|-)\s*(\d+))?\s*s\b", out.get("length", ""))
    if m:
        out["seconds"] = (int(m.group(1)), int(m.group(2) or m.group(1)))
    return out


def _hits(patterns, text: str) -> list[str]:
    return [m.group(0).strip() for p in patterns for m in [re.search(p, text, re.IGNORECASE | re.MULTILINE)] if m]


def check_idea(idea: dict) -> list[str]:
    """What is wrong with one idea, in plain lines; an empty list when it fits the box."""
    out = []
    note = parse_note(idea.get("note"))
    missing = [p for p in PARTS if p.lower() not in note]
    if missing:
        out.append("no loop chain in the note: missing " + ", ".join(missing) + " (write it with `idea-loop`)")
    if "loop 1" in note:
        if "close_s" not in note:
            out.append("loop 1 does not say when it closes (\"Closes at N s.\")")
        elif note["close_s"] > MAX_CLOSE_S:
            out.append(f"loop 1 closes at {note['close_s']:g} s; his rule is {MAX_CLOSE_S:g} s at most")
    if "length" in note and "seconds" not in note:
        out.append("length has no seconds in it")
    hook = (idea.get("hook") or "").strip()
    if not hook:
        out.append("no hook line")
    elif hook.startswith("[") and hook.endswith("]"):
        out.append("hook is a placeholder")
    else:
        led = _hits(LIFT_LED, hook)
        if led:
            out.append(f"hook leads with his physique or his knowledge (\"{led[0]}\"); the hook is the twist")
        for v in voice_check(hook):
            if v["tell"] != "long-line":
                out.append(f"hook reads as machine-written: {v['tell']} (\"{v['found']}\")")
    words = " ".join(str(idea.get(k) or "") for k in ("title", "hook", "note")) + " " + " ".join(idea.get("shots") or [])
    words = re.sub(r"Old '[^']*' rule removed[^.]*\.", "", words)
    words = re.sub(r"\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b", "", words)  # a rule id named in a note is not the thing itself
    for patterns, line in ((OFF_PROGRAM, "changes his programmed session"), (OFF_FITNESS, "lock picking: fitness first for now"),
                           (CODING_TWIST, "the coding twist he rejected")):
        found = _hits(patterns, words)
        if found:
            out.append(f"{line} (\"{found[0]}\")")
    return out


def idea_notes(idea: dict) -> list[str]:
    """Reminders that never fail an idea."""
    led = _hits(LIFT_FIRST, (idea.get("hook") or "").strip())
    return [LIFT_NOTE.format(led[0])] if led else []


def check_plan(plan, ids: list[str] | None = None, start: str | None = None, days: int = 14, held: bool = False) -> dict[str, list[str]]:
    """Problems per idea: the ideas named, or every idea with a live post in the window."""
    if ids:
        ideas = [plan.idea(i) for i in ids]
    else:
        import datetime as dt
        first = dt.date.fromisoformat(start) if start else dt.date.today()
        last = first + dt.timedelta(days=days)
        want = {p["idea"] for p in plan.posts if p.get("status") != "dropped" and first.isoformat() <= p["date"] < last.isoformat()}
        ideas = [i for i in plan.ideas if i["id"] in want and i.get("format", "reel") == "reel"]
    out = {}
    for i in ideas:
        if i.get("hold") and not held:
            continue
        bad = check_idea(i)
        if bad:
            out[i["id"]] = bad
    return out


def format_plan_check(plan, found: dict[str, list[str]], checked: int | None = None, noted: list[str] | None = None) -> str:
    notes = [f"note  {i['id']}  {n}" for i in plan.ideas if i["id"] in (noted or ()) for n in idea_notes(i)]
    if not found:
        return "\n".join([("Every idea checked fits the box." if checked is None else f"All {checked} ideas checked fit the box.")] + notes)
    lines = notes
    for iid, bad in found.items():
        lines.append(f"{iid}  {plan.idea(iid)['title'][:70]}")
        lines += [f"    {b}" for b in bad]
    return "\n".join(lines)


def apply_loops(plan, items: list[dict]) -> list[tuple[str, list[str]]]:
    """Write many loop-chain notes at once: each item has id, premise, loop1, close, loop2, rehook, length and,
    if they change, hook, title, shots, series. An item with no id but a title and a pillar is added as a new idea,
    and a `date` puts it on the calendar. The note the idea had is kept after "EVIDENCE:" unless the item
    gives its own `extra` (an empty string drops it). Returns (id, problems left) per idea."""
    out = []
    for it in items:
        if not it.get("id"):  # a new idea: made first, then given its loop chain like any other
            new = {k: it[k] for k in ("title", "pillar", "format", "series", "cta", "location", "source", "hold", "hook_type",
                                      "topic", "pace", "goal") if k in it}
            it = {**it, "id": plan.import_ideas([new])[0]["id"]}
        idea = plan.idea(it["id"])
        old = (idea.get("note") or "").strip()
        if "extra" in it:
            extra = it["extra"]
        elif old and "PREMISE:" not in old:
            extra = "EVIDENCE: " + old
        else:
            extra = parse_note(old).get("evidence", "")
            extra = "EVIDENCE: " + extra if extra else ""
        fields = {"note": loop_note(it["premise"], it["loop1"], it["close"], it["loop2"], it["rehook"], it["length"], extra)}
        fields.update({k: it[k] for k in ("hook", "title", "shots", "series", "hook_type", "pillar", "cta") if k in it})
        bad = check_idea(plan.set_idea(it["id"], **fields))
        if it.get("laws"):
            tag_laws(plan, {it["id"]: it["laws"]})
        if it.get("date"):
            plan.schedule(it["id"], it["date"])
        out.append((it["id"], bad))
    return out


# His eleven content laws (`content-laws`, 16 Dec 2026) ------------------------------------------

LAWS = {
    "mirror": "viewers see themselves in him",
    "future-self": "he proves the life they want is possible",
    "messaging": "one clear message every video ties back to",
    "enemy": "a common enemy for the audience",
    "before": "his old self is his best marketing",
    "consistency": "the version of himself he wants to be known for",
    "polarity": "one thing the industry disagrees with",
    "transformation": "the process and the result, shown",
    "levels": "the first videos are meant to be bad; get through them",
    "gap": "the audience feels the distance to where they want to be",
    "repeated-offender": "one thing said a hundred different ways",
}


def idea_laws(idea: dict) -> list[str]:
    """The laws an idea's note says it serves ("LAWS: before, transformation.")."""
    raw = parse_note(idea.get("note")).get("laws", "")
    return [w for w in (x.strip(" .").lower() for x in raw.split(",")) if w in LAWS]


def tag_laws(plan, tags: dict[str, list[str]]) -> None:
    """Write or replace the LAWS line on each idea's note; an unknown law is an error, not a silent drop."""
    for iid, laws in tags.items():
        bad = [w for w in laws if w not in LAWS]
        if bad:
            raise ValueError(f"{iid}: not one of his laws: {', '.join(bad)} (laws: {', '.join(LAWS)})")
        note = re.sub(r"\s*LAWS:[^.]*\.", "", plan.idea(iid).get("note") or "").strip()
        plan.set_idea(iid, note=(note + " LAWS: " + ", ".join(laws) + ".").strip())


def law_cover(plan, start: str | None = None, days: int = 14) -> dict:
    """Per law, the planned reels in the window that serve it; `untagged` are the ones with no LAWS line."""
    import datetime as dt
    first = dt.date.fromisoformat(start) if start else dt.date.today()
    last = (first + dt.timedelta(days=days)).isoformat()
    want = {p["idea"] for p in plan.posts if p.get("status") != "dropped" and first.isoformat() <= p["date"] < last}
    ideas = [i for i in plan.ideas if i["id"] in want and i.get("format", "reel") == "reel" and not i.get("hold")]
    cover = {law: [i["id"] for i in ideas if law in idea_laws(i)] for law in LAWS}
    return {"ideas": len(ideas), "cover": cover, "untagged": [i["id"] for i in ideas if not idea_laws(i)]}


def format_law_cover(c: dict) -> str:
    lines = [f"{len(v):>3}  {law:<18}{LAWS[law]}" + ("" if v else "   <- nothing planned serves this") for law, v in c["cover"].items()]
    lines.append(f"{c['ideas']} reels in the window" + (f"; no LAWS line on: {', '.join(c['untagged'])}" if c["untagged"] else ""))
    return "\n".join(lines)


# A loop on every line (`loop-every-line`, 16 Dec 2026) ------------------------------------------

def spoken(text: str) -> str:
    """A script without its `# opens:` notes, for anything that times or reads the spoken lines."""
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))


def loop_lines(text: str) -> list[dict]:
    """[{"line", "said", "opens"}]: each spoken line and the question its `# opens:` note says it leaves."""
    out: list[dict] = []
    for ln in (x.strip() for x in text.splitlines() if x.strip()):
        m = re.match(r"#\s*opens:\s*(.+)", ln, re.IGNORECASE)
        if m and out:
            out[-1]["opens"] = m.group(1).strip()
        elif not ln.startswith("#"):
            out.append({"line": len(out) + 1, "said": ln, "opens": None})
    return out


def loop_check(text: str) -> list[str]:
    """Lines that leave the viewer nothing to wonder about. Every spoken line but the last needs a
    `# opens: the question` note under it; a line that is only a [blank for him] is his to fill and is skipped.
    The note is the writer's claim, so the output prints the chain for a reader to judge."""
    lines = loop_lines(text)
    bad = []
    for it in lines[:-1]:
        if re.fullmatch(r"\[[^\]]*\]", it["said"]):
            continue
        if not it["opens"]:
            bad.append(f"line {it['line']} opens nothing: \"{it['said'][:70]}\"")
        elif not it["opens"].rstrip().endswith("?"):
            bad.append(f"line {it['line']}: the opens note is not a question (\"{it['opens'][:60]}\")")
    seen = [it["opens"].lower() for it in lines if it["opens"]]
    if len(seen) != len(set(seen)):
        bad.append("the same question is opened twice; each answer should open a new one")
    return bad


def format_loops(text: str) -> str:
    return "\n".join(f"{it['line']:>3}. {it['said']}\n       -> {it['opens'] or '(nothing)'}" for it in loop_lines(text))


# The voice lint --------------------------------------------------------------------------------

STOCK = ("additionally", "crucial", "delve", "testament", "pivotal", "robust", "showcase", "tapestry", "landscape", "vibrant",
         "meticulous", "underscore", "game-changer", "game changer", "unlock your", "elevate", "journey", "seamless", "ultimate guide")
VOICE = (
    ("not-x-but-y", r"\b(it'?s|that'?s|this is|it is|it was)\s+not\s+(just\s+|only\s+|about\s+)?[^.?!]{1,60}[.,;]\s*(it'?s|that'?s|it is|it was)\b"),
    ("not-x-but-y", r"\bnot (just|only|merely)\b[^.?!]{1,80}\bbut\b"),
    ("not-x-but-y", r"\bi'?m not saying\b"),
    ("not-x-but-y", r"\bisn'?t (about|just)\b[^.?!]{1,60}[.,;]\s*it'?s\b"),
    ("closer", r"(?:^|[.?!]\s+)(that'?s (the|a|all|it|how|why|what)\b[^.?!]{0,30}[.!])\s*$"),
    ("closer", r"\b(let that sink in|read that again|that'?s the (real )?(secret|point|difference|lesson|win))\b"),
    ("staged-opener", r"^\s*(here'?s the thing|let'?s be honest|real talk|look,|honestly\?|here'?s what (nobody|no one) tells you|the truth is)"),
    ("staged-opener", r"\b(let'?s (dive|break (it|this) down)|without further ado)\b"),
    ("dash", r"[—–]| -- "),
    ("triad", r"\b(\w+),\s+(\w+),?\s+and\s+(\w+)\s*[.!]\s*$"),
    ("tidy-cta", r"\b(follow for more|smash (that|the) (like|follow)|don'?t forget to (like|follow|subscribe)|drop a (like|follow))\b"),
    ("question-then-answer", r"\b(the (result|answer|best part|catch|twist)\?)"),
)
MAX_LINE_WORDS = 26


def voice_check(text: str) -> list[dict]:
    """Machine-writing tells in a script, one spoken line per line: [{"line", "tell", "found"}]."""
    out = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    for n, ln in enumerate(lines, 1):
        said = re.sub(r"^\s*(\d+[.)]\s*)?(\([^)]*\)\s*)?", "", ln).strip().strip('"“”')
        for tell, pat in VOICE:
            m = re.search(pat, said, re.IGNORECASE)
            if m:
                out.append({"line": n, "tell": tell, "found": (m.group(1) if m.lastindex and tell == "closer" else m.group(0)).strip()})
        for w in STOCK:
            if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", said, re.IGNORECASE):
                out.append({"line": n, "tell": "stock-word", "found": w})
        count = len(said.split())
        if count > MAX_LINE_WORDS:
            out.append({"line": n, "tell": "long-line", "found": f"{count} words; split it where he would breathe"})
    # the same tidy short sentence ending line after line is a tell at paragraph scale
    lines = [x for x in (re.sub(r"\[[^\]]*\]", "", ln).strip() for ln in lines) if x]  # a blank left for him is not a punch line
    ends = [re.split(r"(?<=[.?!])\s+", ln)[-1] for ln in lines]
    short = [n for n, e in enumerate(ends, 1) if 0 < len(e.split()) <= 4 and len(lines[n - 1].split()) > 6]
    if len(lines) >= 5 and len(short) >= max(3, len(lines) // 2):
        out.append({"line": short[0], "tell": "closer-every-beat", "found": f"{len(short)} of {len(lines)} lines end on a short punch sentence"})
    return out


def format_voice(found: list[dict]) -> str:
    if not found:
        return "No machine-writing tells measured. Run the humanizer skill over it as the second pass."
    return "\n".join(f"  line {f['line']}: {f['tell']} ({f['found']})" for f in found)


# His old Minecraft clips as ideas ---------------------------------------------------------------

def read_clips(path: str | Path) -> list[dict]:
    """Rows of the clip list (id, upload_date, title, views, likes, duration_s), most viewed first."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                r["views"] = int(float(r.get("views") or 0))
            except ValueError:
                r["views"] = 0
            r["title"] = re.sub(r"\s*#\S+", "", r.get("title") or "").strip()
            rows.append(r)
    return sorted(rows, key=lambda r: -r["views"])


def views_words(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + " million"
    return f"{round(n / 1000)} thousand"


def plain_caption(title: str) -> str:
    """An old TikTok caption without emoji or mentions, for on-screen text."""
    t = re.sub(r"@\S+|Reply to\s*", "", title)
    t = re.sub(r"[^\w\s'?!.,:/-]", "", t)
    return re.sub(r"\s+", " ", t).strip(" .")


def zyloh_ideas(clips: list[dict], top: int = 20, lifts: tuple[str, ...] = ("squat", "bench", "deadlift")) -> list[dict]:
    """One "then and now" idea per old clip: the 2021 clip is the hook, the same caption lands on a lift."""
    out = []
    for n, c in enumerate(clips[:top]):
        cap = plain_caption(c["title"])
        if not cap:
            continue
        year = (c.get("upload_date") or "2021")[:4]
        lift = lifts[n % len(lifts)]
        out.append({
            "title": f"Then and now: \"{cap}\" ({year} Bedwars clip, {views_words(c['views'])} views)",
            "pillar": "strength", "format": "reel", "series": "zyloh", "cta": "follow", "location": "gym", "source": "own",
            "hook": f"{year}: {cap}",
            "shots": [f"Old clip {c['id']} full screen with its view count for the first 2 to 3 s",
                      f"One {lift} set from the programmed session, shown whole to lockout",
                      "The same caption in the 2021 style over the lift"],
            "hook_type": "proof", "topic": "minecraft", "pace": "fast", "goal": "reach",
            "note": loop_note(
                f"His {year} Bedwars clip \"{cap}\" plays first, then the same caption lands on a {lift} today.",
                "'is that Minecraft on a gym account?' The clip itself answers it within the first play",
                3,
                f"'what does \"{cap}\" look like on a barbell?', paid off when the caption drops on the {lift}",
                f"the old view count ({views_words(c['views'])}) stays on screen until the cut; the caption reappears on the lift",
                "12 to 18 s",
                f"Source clip: TikTok @maybezyloh video {c['id']}, {c['views']:,} views. Post to the old TikTok account as well.")})
    return out

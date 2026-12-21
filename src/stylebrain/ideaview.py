"""One idea as he plans from it: what it is, reels like it that worked, and hooks the research backs.

"When I click on an idea, it doesn't give me like shots and it's super scripted. It should just give me
ideas on what it is and then similar reels with links that I can see, and then that should help me plan a
video and then give me possible hooks to use. Based on all the research that we've done on what is a
successful hook. The stat should be backing it up. I don't need you to prove the stat to me, but it should
be based on facts and not just what you think would do good." (Michael, 21 Dec 2026)

So this view never shows the shot list, the written hook line or the script draft. Every hook on it is a
measured fact: a trait from the hook backtest with its odds, a hook type with its count, or the opening of a
real reel with that reel's multiple. No line here is written for him to say.
"""

from __future__ import annotations

import datetime as dt
import math
import re
import statistics
from pathlib import Path

from . import content, hookbacktest, inspiration, outliers

SIMILAR = 6             # reels shown beside an idea
OPENERS = 5             # real openings shown
STOP = set("""a about after again all also am an and any are as at be been before being both but by can did do does doing done down each
ever every for from get gets got had has have he her here him his how i if in into is it its just like make me more most my no not now of off
on one only or other our out over own same she so some still such than that the their them then there these they this those to too under up
us very was we were what when where which while who why will with would you your vs day week video reel short shorts first then really thing
things into going want got im ive dont big biggest best new old back good bad real full time year years made making""".split())
LABEL = re.compile(r"\b([A-Z][A-Z0-9 ]{2,24}):")
CUT = ("no cut in the first 3 s", "first cut by 1.5 s")


def _words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9']+", (text or "").lower()):
        w = w.replace("'", "")
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if len(w) > 2 and w not in STOP and not w.isdigit():
            out.append(w)
    return out


def premise(idea: dict) -> str:
    """What the idea is, in a sentence or two: the PREMISE part of its note when it has one. Loops, lines and
    shots in the note are left out."""
    note = idea.get("note") or ""
    parts = LABEL.split(note)
    for name, body in zip(parts[1::2], parts[2::2]):
        if name.strip() == "PREMISE":
            return body.strip().rstrip(".") + "."
    return ""


def about(plan: content.Plan, idea: dict) -> dict:
    return {"id": idea["id"], "title": idea["title"], "premise": (idea.get("what") or "").strip() or premise(idea), "pillar": idea.get("pillar") or "", "series": idea.get("series") or "",
            "episode": idea.get("episode"), "goal": idea.get("goal") or idea.get("intent") or "", "status": idea.get("status") or "",
            "hook_type": idea.get("hook_type") or "", "topic": idea.get("topic") or "", "post_on": plan._first_date(idea["id"]),
            "hold": idea.get("hold")}


def similar(idea: dict, reels: list[dict], top: int = SIMILAR) -> list[dict]:
    """Reels that share the idea's rarer words, in title or in what is said. A word every reel has counts for
    little; among equal matches the bigger multiple comes first."""
    core = set(_words(" ".join([idea.get("title") or "", idea.get("topic") or ""])))
    want = core | set(_words((idea.get("what") or "") + " " + premise(idea)))
    if not want or not reels:
        return []
    texts = {r["key"]: set(_words(" ".join([r["title"], r.get("said") or "", (r.get("auto") or {}).get("opening") or ""]))) for r in reels}
    seen: dict[str, int] = {}
    for ws in texts.values():
        for w in ws & want:
            seen[w] = seen.get(w, 0) + 1
    n = len(reels)
    weight = {w: math.log(1 + n / c) for w, c in seen.items()}
    rows = []
    for r in reels:
        shared = texts[r["key"]] & want
        score = sum(weight[w] for w in shared)
        if score and (len(shared) > 1 or shared & core):         # one word from the premise alone is chance, not likeness
            rows.append({**r, "match": round(score, 2), "shared": sorted(shared, key=lambda w: -weight[w])[:5]})
    rows.sort(key=lambda r: (-r["match"], -(r["x"] or 0)))
    out, per = [], {}
    for r in rows:                      # no more than two from one creator, so the list is not one channel
        if per.get(r["channel"], 0) < 2:
            out.append(r)
            per[r["channel"]] = per.get(r["channel"], 0) + 1
        if len(out) == top:
            break
    return out


def opening(r: dict) -> dict:
    """The first three seconds of a studied reel as measured: what is said and what is written on screen."""
    auto = r.get("auto") or {}
    said = hookbacktest.spoken(auto.get("hook_said"))
    if not said:
        said = " ".join(line["text"] for b in r.get("skeleton") or [] if b["beat"] == inspiration.BEATS[0][0] for line in b["lines"])
    shown = auto.get("hook_shown") or ""
    if isinstance(shown, list):
        shown = " / ".join(str(s) for s in shown)
    return {"said": said.strip(), "shown": str(shown).strip()}


def openers(idea: dict, reels: list[dict], near: list[dict], top: int = OPENERS) -> list[dict]:
    """Real openings to model: those of the similar reels first, then the biggest studied reels of the idea's
    hook type. Each comes with its reel's multiple and link."""
    kind = idea.get("hook_type") or ""
    pool = [dict(r, why="similar reel") for r in near]
    pool += [dict(r, why=f"same hook type ({kind})") for r in sorted(reels, key=lambda r: -(r["x"] or 0)) if kind and kind in (r.get("hook_types") or [])]
    out, used = [], set()
    for r in pool:
        o = opening(r)
        if r["key"] in used or not (o["said"] or o["shown"]):
            continue
        used.add(r["key"])
        out.append({"key": r["key"], "title": r["title"], "channel": r["channel"], "x": r["x"], "views": r["views"], "url": r["url"], "why": r["why"], **o})
        if len(out) == top:
            break
    return out


def backtest(base: str | Path = ".") -> dict | None:
    """The hook backtest as it stands on this computer, or None where no hooks were studied."""
    db = inspiration._db(outliers.root(base))
    if db is None:
        return None
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='hooks'").fetchone():
            return None
        bt = hookbacktest.backtest(hookbacktest.studied(db))
        return bt if bt["videos"] else None
    except Exception:           # a store from an older version: the page still opens
        return None
    finally:
        db.close()


def _say(trait: str, odds: float) -> str:
    """A measured trait as a plain direction."""
    plain = {"no cut in the first 3 s": ("Hold the first shot past 3 seconds", "Cut inside the first 3 seconds"),
             "first cut by 1.5 s": ("Cut by 1.5 seconds", "Hold the first shot past 1.5 seconds"),
             "opens on the lift": ("Open on the lift", "Open on something other than the lift"),
             "a number said or shown": ("Put a number in the first 3 seconds", "Keep numbers out of the first 3 seconds"),
             "a question in the hook": ("Open on a question", "Open on a statement, not a question"),
             "says you": ("Say “you” in the hook", "Leave “you” out of the hook"),
             "text on screen in the first 3 s": ("Put text on screen in the first 3 seconds", "No text on screen in the first 3 seconds"),
             "speaks in the first second": ("Speak in the first second", "Do not speak in the first second"),
             "nothing said in the first 3 s": ("Say nothing for the first 3 seconds", "Speak inside the first 3 seconds"),
             "6 words or fewer said in 3 s": ("6 words or fewer in the first 3 seconds", "More than 6 words in the first 3 seconds"),
             "a stake named by 10 s": ("Name the stake by 10 seconds", "No stake named by 10 seconds"),
             "loop 1 closes by 6 s": ("Close the first loop by 6 seconds", "Leave the first loop open past 6 seconds")}
    if trait.startswith("hook type: "):
        kind = trait.split(": ", 1)[1]
        return f"A {kind} hook" if odds >= 1 else f"Not a {kind} hook"
    do, avoid = plain.get(trait, (trait.capitalize(), "Not: " + trait))
    return do if odds >= 1 else avoid


def _basis(r: dict, bt: dict) -> str:
    n = r["outliers_with"] + r["ordinary_with"]
    odds = r["odds"] if r["odds"] >= 1 else (1 / r["odds"] if r["odds"] else 0)
    way = "with it" if r["odds"] >= 1 else "without it"
    return f"{odds:.1f}x the odds of an outlier {way} · {n} of {bt['videos']} hooks have it · {r['creators']} creators"


def rules(bt: dict | None) -> dict:
    """What the backtest supports. `clear` are the traits with enough videos and a range that stays on one side
    of even; `leans` are the next strongest, marked as not settled; `flat` names what showed no lean."""
    if not bt:
        return {"clear": [], "leans": [], "flat": [], "videos": 0, "creators": 0}
    solid = [r for r in bt["traits"] if r["solid"]]
    clear = [r for r in solid if r["clear"]]
    for family in (CUT, hookbacktest.SPEECH):                        # the same fact under two names: keep the stronger
        twins = sorted((r for r in clear if r["trait"] in family), key=lambda r: -abs(math.log(max(r["odds"], 0.01))))
        clear = [r for r in clear if r not in twins[1:]]
    rest = [r for r in solid if not r["clear"]]
    leans = [r for r in rest if abs(math.log(max(r["odds"], 0.01))) >= math.log(1.2)][:3]
    flat = [r["trait"] for r in rest if r not in leans]
    row = lambda r: {"do": _say(r["trait"], r["odds"]), "basis": _basis(r, bt), "trait": r["trait"], "odds": r["odds"]}     # noqa: E731
    return {"clear": [row(r) for r in clear], "leans": [row(r) for r in leans], "flat": flat, "videos": bt["videos"], "creators": bt["creators"]}


def types(reels: list[dict], bt: dict | None, mine: str = "", top: int = 5) -> list[dict]:
    """Hook types by how the studied outliers that use them did: how many, their middle multiple, and the
    backtest's odds where it has enough videos. The idea's own type is always listed."""
    by: dict[str, list[float]] = {}
    for r in reels:
        for kind in r.get("hook_types") or []:
            by.setdefault(kind, []).append(r["x"] or 0)
    odds = {r["trait"].split(": ", 1)[1]: r for r in (bt or {}).get("traits", []) if r["trait"].startswith("hook type: ")}
    rows = [{"type": k, "reels": len(xs), "median_x": round(statistics.median(xs), 1), "best_x": round(max(xs), 1), "mine": k == mine,
             "odds": odds[k]["odds"] if k in odds and odds[k]["solid"] else None} for k, xs in by.items()]
    rows.sort(key=lambda r: (-r["reels"], -r["median_x"]))
    keep = rows[:top] + [r for r in rows[top:] if r["mine"]]
    return keep


def view(base: str | Path, idea_id: str, today: dt.date | None = None) -> dict:
    """Everything the idea page shows."""
    plan = content.Plan(base)
    idea = next((i for i in plan.ideas if i["id"] == idea_id), None)
    if idea is None:
        raise content.EditError(f"no idea {idea_id!r} in the plan")
    reels = inspiration.gather(base, today=today)
    near = similar(idea, reels)
    if idea.get("similar"):             # the calendar's own picks (`idea-backtest --write`) come before the live match
        near = [{"key": r.get("url") or r.get("title"), "id": "", "title": r.get("title") or "", "channel": r.get("channel") or "", "x": r.get("x") or 0,
                 "views": r.get("views") or 0, "url": r.get("url") or "", "seconds": None, "shared": [], "auto": {}, "skeleton": []} for r in idea["similar"]]
    bt = backtest(base)
    from . import ideascore
    virality = ideascore.read(base, idea, ideascore.videos(base))
    kept = idea.get("backtest") or {}
    if kept.get("lift") is not None:    # the reading stored on the idea is the idea's number; the live one stays beside it
        virality["kept"] = kept
        lean = "even" if not kept.get("solid") else "above" if kept["lift"] > 1 else "below"
        virality["verdict"] = {"times": kept["lift"], "lean": lean, "from": "backtest", "text": f"{kept['lift']:g}x" + ("" if kept.get("solid") else " (thin)")}
    return {"idea": about(plan, idea), "virality": virality, "options": [h for h in idea.get("hooks") or [] if isinstance(h, dict)], "similar": near, "openers": openers(idea, reels, near), "rules": rules(bt),
            "types": types([r for r in reels if r["studied"]], bt, idea.get("hook_type") or ""), "reels": len(reels),
            "studied": sum(1 for r in reels if r["studied"])}


def text(v: dict) -> str:
    i = v["idea"]
    out = [f"{i['id']}  {i['title']}", *( [i["premise"]] if i["premise"] else [] ),
           "  ".join(x for x in (i["pillar"], i["series"] and f"series {i['series']}", i["goal"] and f"goal {i['goal']}",
                                 i["post_on"] and f"posts {i['post_on']}", i["status"]) if x), ""]
    out.append(f"Similar reels ({len(v['similar'])} of {v['reels']} outliers):")
    out += [f"  {r['x']:.1f}x  {r['views']:,} views  {r['channel']}: {r['title'][:70]}  {r['url']}" for r in v["similar"]] or ["  none share this idea's words yet"]
    out.append("")
    out.append("Openings that worked (first 3 s, as measured):")
    out += [f"  {o['x']:.1f}x  {o['channel']}: said \"{o['said'][:90]}\"" + (f" · on screen \"{o['shown'][:60]}\"" if o["shown"] else "") + f"  {o['url']}"
            for o in v["openers"]] or ["  no studied reel is close to this idea yet"]
    r = v["rules"]
    out.append("")
    out.append(f"Hook test ({r['videos']} hooks, {r['creators']} creators):" if r["videos"] else "Hook test: no hooks studied on this computer.")
    out += [f"  {x['do']}  ({x['basis']})" for x in r["clear"]]
    out += [f"  leaning, not settled: {x['do']}  ({x['basis']})" for x in r["leans"]]
    if r["flat"]:
        out.append("  no lean either way: " + ", ".join(r["flat"]))
    if v["types"]:
        out.append("")
        out.append("Hook types among studied outliers:")
        out += [f"  {t['type']}{' (this idea)' if t['mine'] else ''}: {t['reels']} reels, middle {t['median_x']}x, best {t['best_x']}x"
                + (f", {t['odds']}x odds in the hook test" if t["odds"] else "") for t in v["types"]]
    return "\n".join(out)

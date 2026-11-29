"""The video record: one row per video, from how it was made to what happened.

The model, the ledger, the projection and the weekly report each need the same join: how a
video was made (its recipe), what it was for (its intent), what a script measured in it, how
it was judged (cached, so a judgement is made once), the score and tier it got, his own
verdict, where it was posted and its results at fixed ages. Before this each tool kept its
own half. A record is that whole row, one JSON file per video in `library/records/`, which is
not committed.

    record id  the recipe's id
    recipe     the recipe as saved (never copied under new names)
    intent     the lens it was made for
    features   measured by script (learn.attributes)
    judge      the 1 to 5 judgements and flags, and when they were given
    score      rubric total, lens total, tier, gates
    breaks     his rules the words in the recipe break
    verdict    his tier, in his words
    map        the path of the video map the remix script made, when there is one
    posts      per post: platform, url, shortcode, time, trial or main, results by age
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
from pathlib import Path

from . import intent as it
from . import knowledge as kb
from .edl import EditError

AGES = {"24h": 24, "72h": 72, "7d": 168}       # the fixed ages results are read at, in hours
BEST_AGE = ("7d", "72h", "24h", "latest")       # the reading a comparison uses, the most settled first
METRICS = ("views", "reach", "likes", "comments", "shares", "saves", "follows", "skip_rate", "avg_watch")
PLATFORMS = ("instagram", "tiktok", "youtube", "facebook")
BASES = ("per_reach", "totals")                 # how counts are ranked: per 1,000 reached (pull) or as totals (size)
WINDOW = 40                                     # posts a post's results are ranked against, as in the ledger


def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "records"


def _check(rid: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", rid or ""):
        raise EditError("record ids use letters, numbers, . - and _ only")
    return rid


def path(rid: str, base: str | Path = ".") -> Path:
    return root(base) / f"{_check(rid)}.json"


def load(rid: str, base: str | Path = ".") -> dict:
    p = path(rid, base)
    if not p.exists():
        raise EditError(f"no record named {rid}; `stylebrain records` lists them")
    return json.loads(p.read_text())


def load_all(base: str | Path = ".") -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(root(base).glob("*.json"))]


def save(record: dict, base: str | Path = ".") -> Path:
    p = path(record["id"], base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    return p


def from_recipe(recipe: dict, intent: str | None = None, base: str | Path = ".", today: str | None = None) -> dict:
    """Start a record from a recipe, or refresh the recipe in one that exists (the rest is kept)."""
    rid = _check(str(recipe.get("id") or ""))
    p = path(rid, base)
    old = json.loads(p.read_text()) if p.exists() else {}
    chosen = intent or recipe.get("intent") or old.get("intent")
    record = {"id": rid, "made": recipe.get("made") or old.get("made") or today or dt.date.today().isoformat(),
              "recipe": recipe, "intent": it.get(chosen)["id"] if chosen else None,
              "features": old.get("features", {}), "judge": old.get("judge"), "score": old.get("score"),
              "breaks": kb.check_recipe(recipe), "verdict": old.get("verdict"), "map": old.get("map"),
              "posts": old.get("posts", [])}
    return record


def measure(record: dict, words: list, duration: float, cuts: list[float] | None = None, frame: dict | None = None,
            audio: dict | None = None, judge: dict | None = None, now: str | None = None) -> dict:
    """Measure and score the video. Judgements given once are kept and reused when none are passed."""
    from . import learn
    from . import score as sc
    if judge:
        record["judge"] = {"values": dict(judge), "at": now or dt.datetime.now().isoformat(timespec="minutes")}
    values = (record.get("judge") or {}).get("values") or {}
    record["features"] = {k: v for k, v in learn.attributes(words, duration, cuts, frame, audio, judge=values).items()
                          if not k.startswith("judge_")}
    s = sc.score(words, duration, cuts, frame, audio, values)
    lens = it.lens(s, record.get("intent"), values)
    record["score"] = {"total": s.total, "intent": lens["intent"], "lens_total": lens["total"], "tier": lens["tier"],
                       "gates": lens["gates"], "weakest": lens["weakest"], "post": lens["post"],
                       "parts": [{"name": p["name"], "points": p["points"], "out_of": p["out_of"]} for p in lens["parts"]],
                       "judged": bool(values), "projection": None}
    return record


def variables(recipe: dict) -> dict:
    """The recipe's choices as flat values a model can read. Names follow the recipe, not new ones."""
    hook = recipe.get("hook") or {}
    look = recipe.get("look")
    caps = recipe.get("captions")
    pace = recipe.get("pace") or {}
    out = {
        "template": recipe.get("template"), "series": recipe.get("series"), "angle": recipe.get("angle"),
        "hook.type": hook.get("type") if isinstance(hook, dict) else None,
        "hook.clip": bool(hook.get("clip")) if isinstance(hook, dict) else False,
        "hook.mode": hook.get("mode") if isinstance(hook, dict) else None,
        "hook.draft": bool(hook.get("draft")) if isinstance(hook, dict) else False,
        "look": (look.get("name") if isinstance(look, dict) else look) or None,
        "grade": recipe.get("grade"),
        "captions": (caps.get("preset") if isinstance(caps, dict) else caps) or None,
        "song": bool(recipe.get("song")),
        "effects": len(recipe.get("effects") or []), "sounds": len(recipe.get("sounds") or []),
        "length": recipe.get("length") if isinstance(recipe.get("length"), (int, float)) else None,
        "pace.shots": pace.get("shots") if isinstance(pace, dict) else None,
        "pace.cuts_per_minute": pace.get("cuts_per_minute") if isinstance(pace, dict) else None,
        "remix": bool(recipe.get("parent")), "changed": len(recipe.get("changed") or []),
    }
    return {k: v for k, v in out.items() if v is not None}


# Posts and results ---------------------------------------------------------------------------

def _shortcode(url: str) -> str | None:
    from .ledger import shortcode
    code = shortcode(url)
    if code:
        return code
    m = re.search(r"(?:shorts/|v=|youtu\.be/|/video/)([A-Za-z0-9_-]{6,})", url or "")
    return m.group(1) if m else None


def _platform(url: str) -> str:
    for name, marks in (("instagram", ("instagram.com",)), ("tiktok", ("tiktok.com",)),
                        ("youtube", ("youtube.com", "youtu.be")), ("facebook", ("facebook.com", "fb.watch"))):
        if any(m in url for m in marks):
            return name
    raise EditError(f"cannot tell the platform from {url}; pass --platform ({', '.join(PLATFORMS)})")


def add_post(record: dict, url: str, platform: str | None = None, trial: bool = False, posted: str | None = None,
             version: str | None = None) -> dict:
    """Note where the video went. Only when he has posted it; nothing here posts."""
    platform = platform or _platform(url)
    if platform not in PLATFORMS:
        raise EditError(f"platform is one of {', '.join(PLATFORMS)}")
    when = posted or dt.datetime.now().isoformat(timespec="minutes")
    try:
        dt.datetime.fromisoformat(when)
    except ValueError:
        raise EditError("posted looks like 2026-12-01T18:00") from None
    for p in record["posts"]:
        if p["url"] == url:
            p.update({"platform": platform, "trial": trial, "posted": when, "version": version or p.get("version")})
            return p
    post = {"platform": platform, "url": url, "shortcode": _shortcode(url), "posted": when, "trial": trial,
            "version": version, "results": {}}
    record["posts"].append(post)
    return post


def find_post(record: dict, key: str | None) -> dict:
    posts = record["posts"]
    if not posts:
        raise EditError(f"{record['id']} has no post yet; `record-post` first")
    if key is None:
        if len(posts) > 1:
            raise EditError("it has several posts; name one with --post (a link, a shortcode or a platform)")
        return posts[0]
    hits = [p for p in posts if key in (p["url"], p.get("shortcode"), p.get("version"))] or \
           [p for p in posts if p["platform"] == key]
    if len(hits) != 1:
        raise EditError(f"{len(hits)} posts match {key!r}")
    return hits[0]


def add_result(record: dict, numbers: dict, age: str = "latest", post: str | None = None, read: str | None = None) -> dict:
    """Store a post's numbers at one of the fixed ages (24h, 72h, 7d) or as the latest reading."""
    if age not in AGES and age != "latest":
        raise EditError(f"age is one of {', '.join(AGES)}, or latest")
    bad = [k for k in numbers if k not in METRICS]
    if bad:
        raise EditError(f"unknown number {bad[0]!r}; use {', '.join(METRICS)}")
    clean = {k: float(v) for k, v in numbers.items() if v is not None}
    if not clean:
        raise EditError("give at least one number, such as --reach")
    p = find_post(record, post)
    p["results"][age] = {**p["results"].get(age, {}), **clean, "read": read or dt.datetime.now().isoformat(timespec="minutes")}
    return p


def best_reading(post: dict) -> tuple[str, dict] | None:
    for age in BEST_AGE:
        if post["results"].get(age):
            return age, post["results"][age]
    return None


def main_post(record: dict) -> dict | None:
    """The post results are judged on: the main Instagram post, else the first with numbers."""
    with_numbers = [p for p in record["posts"] if best_reading(p)]
    for p in with_numbers:
        if p["platform"] == "instagram" and not p["trial"]:
            return p
    return with_numbers[0] if with_numbers else None


def due(record: dict, now: dt.datetime | None = None) -> list[dict]:
    """Readings that are owed: a post old enough for an age with no numbers stored for it."""
    now = now or dt.datetime.now()
    out = []
    for p in record["posts"]:
        hours = (now - dt.datetime.fromisoformat(p["posted"])).total_seconds() / 3600
        out += [{"id": record["id"], "post": p.get("shortcode") or p["url"], "platform": p["platform"], "age": age}
                for age, h in AGES.items() if hours >= h and age not in p["results"]]
    return out


def missing(record: dict) -> list[str]:
    """What the row still lacks before a model can use it."""
    out = []
    if not record.get("intent"):
        out.append("no intent")
    if not record.get("features"):
        out.append("not measured")
    if not (record.get("score") or {}).get("judged"):
        out.append("not judged")
    hook = (record.get("recipe") or {}).get("hook")
    if isinstance(hook, dict) and hook.get("draft"):
        out.append("hook line is still a draft")
    if record.get("breaks"):
        out.append("breaks " + ", ".join(sorted({b["id"] for b in record["breaks"]})))
    if not record["posts"]:
        out.append("not posted")
    return out


# Outcome: results ranked against the posts around it, through the lens ---------------------------

def _rate(reading: dict, metric: str, basis: str = "per_reach") -> float | None:
    if metric not in reading:
        return None
    if basis == "totals" or metric in ("reach", "views", "skip_rate", "avg_watch"):
        return reading[metric]
    base = reading.get("reach") or reading.get("views")
    return 1000.0 * reading[metric] / base if base else None


def outcome(record: dict, records: list[dict], basis: str | None = None) -> dict | None:
    """The video's results as a 0 to 1 score through its intent, ranked against the nearest posts.

    basis "totals" ranks the raw counts (size) and "per_reach" ranks them per 1,000 reached (pull). The
    default is the one in intents.json (`outcome_basis`: he chose size, with pull shown beside it). With
    fewer than five other posts to rank against there is no outcome yet.
    """
    from . import intent as _intent
    basis = basis or _intent.basis()
    if basis not in BASES:
        raise EditError(f"basis is one of {', '.join(BASES)}")
    mine = main_post(record)
    if not mine:
        return None
    others = []
    for r in records:
        p = main_post(r)
        if p and r["id"] != record["id"]:
            others.append((abs((dt.datetime.fromisoformat(p["posted"]) - dt.datetime.fromisoformat(mine["posted"])).total_seconds()), p))
    near = [p for _, p in sorted(others, key=lambda x: x[0])[:WINDOW]]
    if len(near) < 5:
        return None
    age, reading = best_reading(mine)
    ranks = {}
    for m in it.METRICS:
        v = _rate(reading, m, basis)
        pool = [x for x in (_rate(best_reading(p)[1], m, basis) for p in near) if x is not None]
        if v is not None and len(pool) >= 5:
            ranks[m] = round(sum(1 for x in pool if x < v) / len(pool), 3)
    lens = record.get("intent") or it.DEFAULT
    return {"age": age, "against": len(near), "basis": basis, "ranks": ranks, "intent": lens, "score": it.outcome_score(ranks, lens),
            "viral": it.outcome_score(ranks, it.DEFAULT)}


# Out to the model and to people ------------------------------------------------------------------

def row(record: dict, records: list[dict] | None = None) -> dict:
    """One flat row: what a table, a spreadsheet or a model reads."""
    s = record.get("score") or {}
    out = {"id": record["id"], "made": record.get("made"), "intent": record.get("intent"), "total": s.get("total"),
           "lens_total": s.get("lens_total"), "tier": s.get("tier"), "verdict": (record.get("verdict") or {}).get("tier")}
    out.update({f"recipe.{k}": v for k, v in variables(record.get("recipe") or {}).items()})
    out.update({f"judge.{k}": v for k, v in ((record.get("judge") or {}).get("values") or {}).items()})
    out.update({f"feature.{k}": v for k, v in (record.get("features") or {}).items()})
    p = main_post(record)
    if p:
        age, reading = best_reading(p)
        out.update({"posted": p["posted"], "platform": p["platform"], "trial": p["trial"], "result.age": age})
        out.update({f"result.{k}": v for k, v in reading.items() if k in METRICS})
    if records is not None:
        o = outcome(record, records)
        if o:
            out.update({"outcome": o["score"], "outcome.viral": o["viral"]})
            pull = outcome(record, records, basis="per_reach")
            out["outcome.pull"] = pull["viral"] if pull else None        # the same results per 1,000 reached, beside size
    return out


def to_csv(records: list[dict]) -> str:
    rows = [row(r, records) for r in records]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def as_clips(records: list[dict]) -> list[dict]:
    """The records in the shape `learn.fit` takes, so the model reads recipe choices as well as edit attributes.

    Words (hook type, look, intent, series) become yes/no columns; only posted videos with numbers are given.
    """
    out = []
    for r in records:
        p = main_post(r)
        if not p:
            continue
        _, reading = best_reading(p)
        attrs = dict(r.get("features") or {})
        attrs.update({f"judge_{k}": float(v) for k, v in ((r.get("judge") or {}).get("values") or {}).items()
                      if isinstance(v, (int, float, bool))})
        for k, v in {**variables(r.get("recipe") or {}), "intent": r.get("intent")}.items():
            name = re.sub(r"[^a-z0-9]+", "_", k.lower())
            if isinstance(v, bool):
                attrs[f"recipe_{name}"] = float(v)
            elif isinstance(v, (int, float)):
                attrs[f"recipe_{name}"] = float(v)
            elif v:
                attrs[f"recipe_{name}_{re.sub(r'[^a-z0-9]+', '_', str(v).lower()).strip('_')[:24]}"] = 1.0
        posted = dt.datetime.fromisoformat(p["posted"])
        attrs["age_days"] = max(0.0, round((dt.datetime.now() - posted).total_seconds() / 86400, 1))
        out.append({"id": r["id"], "about": "michael, " + str((r.get("recipe") or {}).get("project") or r["id"]),
                    "group": "michael", "mine": True, "attributes": attrs,
                    "outcome": {k: v for k, v in reading.items() if k in METRICS}})
    return out


def describe(record: dict, records: list[dict] | None = None) -> str:
    s = record.get("score") or {}
    lines = [f"{record['id']}  (made {record.get('made')}, intent {record.get('intent') or 'not set'})"]
    if s:
        lines.append(f"  score {s['total']} / 100; as {s['intent']} {s['lens_total']}, tier {s['tier']}"
                     + ("" if s.get("judged") else " (not judged yet, so held at B or below)"))
        lines += [f"  held down: {g}" for g in s.get("gates", [])]
    if record.get("verdict"):
        lines.append(f"  his verdict: {record['verdict']['tier']}" + (f" (\"{record['verdict']['words']}\")" if record['verdict'].get("words") else ""))
    for p in record["posts"]:
        got = best_reading(p)
        nums = ", ".join(f"{k} {v:g}" for k, v in got[1].items() if k in METRICS) if got else "no numbers yet"
        lines.append(f"  {p['platform']}{' trial' if p['trial'] else ''} {p['posted']}: {nums}" + (f" (at {got[0]})" if got else ""))
    if records is not None:
        o = outcome(record, records)
        if o and o["score"] is not None:
            pull = outcome(record, records, basis="per_reach")
            beside = f", pull {pull['viral']:.2f} per 1,000 reached" if pull and pull.get("viral") is not None else ""
            lines.append(f"  results rank {o['score']:.2f} through {o['intent']} (size {o['viral']:.2f} as viral{beside}), "
                         f"against {o['against']} posts at {o['age']}")
    lack = missing(record)
    if lack:
        lines.append("  still needs: " + "; ".join(lack))
    return "\n".join(lines)


def listing(records: list[dict], now: dt.datetime | None = None) -> str:
    if not records:
        return "No records yet. `stylebrain record-add RECIPE` after an export starts one."
    lines = []
    for r in records:
        s = r.get("score") or {}
        v = (r.get("verdict") or {}).get("tier")
        p = main_post(r)
        got = best_reading(p) if p else None
        lines.append(f"{r['id']:<28} {r.get('intent') or '-':<12} tier {s.get('tier', '-'):<2} his {v or '-':<2} "
                     + (f"reach {got[1].get('reach', 0):g} at {got[0]}" if got else "posted, no numbers" if r["posts"] else "not posted")
                     + ("" if not missing(r) else "  (needs: " + "; ".join(missing(r)) + ")"))
    owed = [d for r in records for d in due(r, now)]
    if owed:
        lines.append("Readings owed: " + "; ".join(f"{d['id']} {d['platform']} at {d['age']}" for d in owed))
    return "\n".join(lines)


# Look rotation -------------------------------------------------------------------------------

def look_of(record: dict) -> str | None:
    look = (record.get("recipe") or {}).get("look") if isinstance(record.get("recipe"), dict) else None
    look = look if look is not None else (record.get("variables") or {}).get("look")
    return (look.get("name") if isinstance(look, dict) else look) or None


def next_look(records: list[dict], looks: list[str] | None = None, avoid: int | None = None,
              fits: list[str] | None = None) -> dict:
    """The look for the next video so neighbouring videos differ (his style-variety rule).

    Looks used by the last `avoid` videos are left out; of the rest, the one used longest ago (or
    never) comes first. `fits` narrows the choice to looks that suit the video, when any is free.
    Returns {"look", "order", "recent", "why"}; `order` is every free look, best first.
    """
    from . import arsenal, knowledge
    looks = list(looks or arsenal.LOOKS)
    avoid = int(knowledge.param("style-variety", "avoid_last", 3) if avoid is None else avoid)
    avoid = max(0, min(avoid, len(looks) - 1))
    used = [look_of(r) for r in sorted(records, key=lambda r: (r.get("made") or "", r["id"]))]
    used = [u for u in used if u]
    recent = used[-avoid:] if avoid else []
    last = {name: max((i for i, u in enumerate(used) if u == name), default=-1) for name in looks}
    free = sorted((n for n in looks if n not in recent), key=lambda n: (last[n], looks.index(n)))
    order = [n for n in free if n in (fits or [])] + [n for n in free if n not in (fits or [])] if fits else free
    pick = order[0]
    why = ("never used" if last[pick] < 0 else f"last used {len(used) - last[pick]} videos ago")
    return {"look": pick, "order": order, "recent": recent,
            "why": f"{pick}: {why}" + (f"; the last {len(recent)} videos used {', '.join(recent)}" if recent else "")}

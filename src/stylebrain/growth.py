"""Growth: which watched creators grew fast and which are long established, and what the two do differently.

Michael, 18 Dec 2026: "We also want to see what differences between long established creators and people who
grew rapidly like nirvdoesfitness and milesanddmiles. These two creators do ironmans and grew rapidly so stuff
to steal from them as well."

All of it is counted from the creator database by script, no model:

- `profile`: one creator's numbers. How long they have been posting Shorts (the upload date of the oldest one
  stored, exact when the whole channel is stored and "at least" otherwise), uploads a week, subscribers gained
  a month over that time, and the trend: the usual views of their newest third against their oldest third.
- `group`: **fast** when the whole Shorts history is under FAST_MONTHS old and already has FAST_SUBS
  subscribers, or when the newest third does TREND times the oldest third on a channel that also has FAST_SUBS; **established** when they have been
  posting ESTABLISHED_MONTHS or more and are not trending up like that; otherwise **between**.
- `compare`: the two groups side by side: posting rate, share of videos in a numbered series, outlier rate,
  title length, video length, and the hook traits of their studied outliers (`hookbacktest`), each with how
  many creators or hooks it rests on.
- `card`: one creator in full, for taking from: the numbers, their series (titles that repeat with only the
  number changing) and how each series does, their biggest outliers with the hook as read, and the title
  words their outliers carry more than their ordinary videos.

`dates` fetches the two upload dates a profile needs (the oldest and the newest stored Short), two light
requests a creator.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import statistics
from collections import Counter, defaultdict

from . import outliers, universe

FAST_MONTHS = 24
FAST_SUBS = 10_000
ESTABLISHED_MONTHS = 36
TREND = 2.0             # newest third's usual views against the oldest third's
MIN_VIDEOS = 20         # fewer stored videos than this and there is no trend to read
BACKFILL = 250          # with fewer stored Shorts than this, a first scan (6 pages, about 288) reached the end of the channel
SERIES = re.compile(r"\b(day|part|pt|ep|episode|week|wk|round|level|lvl|vol|chapter|#)\s*\.?\s*#?\s*\d+", re.IGNORECASE)
SERIES_MIN = 3          # titles that repeat this often with only the number changing are a series


def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _videos(db, creator: str, kind: str = "short") -> list:
    return db.execute("SELECT * FROM videos WHERE creator=? AND kind=? ORDER BY last_seen DESC, pos ASC", (creator, kind)).fetchall()


def template(title: str) -> str:
    """A title with its numbers and hashtags taken out: two titles with the same template are one series."""
    t = re.sub(r"#\w+", " ", (title or "").lower())
    t = re.sub(r"\d[\d,.:]*", "N", t)
    return " ".join(re.sub(r"[^a-zN ]+", " ", t).split())


# ------------------------------------------------------------------ the dates a profile needs

def dates_needed(db, limit: int = 400) -> list[str]:
    """Video ids to date: the oldest and the newest settled Short of each watched creator that has none."""
    ids = []
    for c in db.execute("SELECT key FROM creators WHERE status='watched' AND platform='youtube' ORDER BY pinned DESC, key"):
        rows = _videos(db, c["key"])
        if len(rows) < outliers.MIN_ITEMS:
            continue
        for r in (rows[-1], rows[min(outliers.FRESH, len(rows) - 1)]):
            if not r["published"]:
                ids.append(r["id"])
    return list(dict.fromkeys(ids))[:limit]


def dates(db, post=None, pause: float = 1.0, limit: int = 400, sleep=None, say=print) -> int:
    ask = universe.polite(post or outliers._post, pause, **({"sleep": sleep} if sleep else {}))
    ids, n, refused = dates_needed(db, limit), 0, 0
    for i in range(0, len(ids), 20):
        try:
            n += universe.add_details(db, outliers.details(ids[i:i + 20], ask))
            refused = 0
        except Exception as err:
            refused += 1
            say(f"  dates not read ({str(err)[:80]})")
            if universe._refusal(err) or refused >= universe.REFUSALS:
                break
    return n


# ------------------------------------------------------------------ one creator

def profile(db, c, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    rows = _videos(db, c["key"])
    n = len(rows)
    settled = rows[outliers.FRESH:]
    dated = sorted(r["published"][:10] for r in rows if r["published"])
    oldest_known = rows[-1]["published"][:10] if rows and rows[-1]["published"] else None
    complete = bool(c["complete"]) or (c["complete"] is None and bool(c["backfilled"]) and n < BACKFILL)     # rows from before the flag: by size
    months = round((today - dt.date.fromisoformat(oldest_known)).days / 30.44, 1) if oldest_known else None
    span = (dt.date.fromisoformat(dated[-1]) - dt.date.fromisoformat(dated[0])).days if len(dated) >= 2 else 0
    k = min(30, max(5, len(settled) // 3))
    trend = None
    if len(settled) >= MIN_VIDEOS:
        new, old = _med([r["views"] for r in settled[:k]]), _med([r["views"] for r in settled[-k:]])
        trend = round(new / old, 2) if old else None
    titles = [r["title"] or "" for r in rows]
    xs = [r["x"] for r in rows if r["x"] is not None]
    p = {"key": c["key"], "handle": c["handle"] or c["channel_id"], "name": c["name"] or c["handle"], "subs": c["subs"], "videos": n,
         "complete": complete, "first_short": oldest_known, "months": months, "trend": trend,
         "per_week": round(n / (span / 7), 1) if span >= 14 and oldest_known and dated[0] == oldest_known else None,
         "subs_per_month": round(c["subs"] / months) if c["subs"] and months and complete and months >= 1 else None,
         "usual": _med([r["baseline"] for r in rows[:1]]), "outlier_rate": round(sum(x >= outliers.OUTLIER for x in xs) / len(xs), 3) if xs else None,
         "series_share": round(sum(bool(SERIES.search(t)) for t in titles) / n, 2) if n else None,
         "title_words": _med([len(re.sub(r"#\w+", "", t).split()) for t in titles]),
         "hashtags": round(sum(t.count("#") for t in titles) / n, 1) if n else None,
         "seconds": _med([r["seconds"] for r in rows if r["seconds"]])}
    p["group"] = group(p)
    return p


def group(p: dict) -> str:
    """fast, established, between, or unknown (no upload date yet, or too few videos)."""
    if p["months"] is None:
        return "unknown"
    # a rising trend on a tiny channel is not growth anyone can copy (first Mac run: a 1K channel came out fast)
    rising = p["trend"] is not None and p["trend"] >= TREND and (p["subs"] or 0) >= FAST_SUBS
    if rising or (p["complete"] and p["months"] <= FAST_MONTHS and (p["subs"] or 0) >= FAST_SUBS):
        return "fast"
    if p["months"] >= ESTABLISHED_MONTHS:
        return "established"
    return "between"


def profiles(db, today: dt.date | None = None) -> list[dict]:
    return [profile(db, c, today) for c in db.execute("SELECT * FROM creators WHERE status='watched' AND platform='youtube' ORDER BY key")]


def _n(x) -> str:
    return outliers._n(x) if x is not None else "?"


def profiles_text(ps: list[dict]) -> str:
    if not ps:
        return "No watched creators yet. Run `creator-round` first."
    out = []
    for g in ("fast", "established", "between", "unknown"):
        rows = sorted((p for p in ps if p["group"] == g), key=lambda p: -(p["trend"] or 0))
        if not rows:
            continue
        out.append(f"{g} ({len(rows)}):")
        for p in rows:
            age = f"{'' if p['complete'] else 'at least '}{p['months']:g} months of Shorts" if p["months"] is not None else "no upload date yet (`growth --dates`)"
            out.append(f"  {(p['name'] or '')[:24]:<24} {_n(p['subs']):>6} subs, {age}"
                       + (f", newest third does {p['trend']:g}x the oldest" if p["trend"] else "")
                       + (f", {p['per_week']:g} a week" if p["per_week"] else "") + (f", +{_n(p['subs_per_month'])} subs a month" if p["subs_per_month"] else ""))
    return "\n".join(out)


# ------------------------------------------------------------------ the two groups side by side

METRICS = (("per_week", "Shorts a week", "{:g}"), ("series_share", "share of titles in a numbered series", "{:.0%}"),
           ("outlier_rate", "share of videos at 3x their usual", "{:.1%}"), ("title_words", "words in a title", "{:g}"),
           ("hashtags", "hashtags a title", "{:g}"), ("seconds", "seconds long", "{:g}"), ("subs_per_month", "subscribers gained a month", "{:,.0f}"),
           ("usual", "usual views", "{:,.0f}"))


def compare(db, ps: list[dict]) -> dict:
    """Fast against established: the median creator of each group on each metric, and the hook traits of each
    group's studied outliers."""
    from . import hookbacktest as hb
    by = {g: [p for p in ps if p["group"] == g] for g in ("fast", "established")}
    metrics = []
    for key, label, fmt in METRICS:
        row = {"metric": label, "fmt": fmt}
        for g, rows in by.items():
            vals = [p[key] for p in rows if p[key] is not None]
            row[g], row[f"{g}_n"] = _med(vals), len(vals)
        metrics.append(row)
    who = {p["key"]: p["group"] for p in ps}
    counts: dict[str, dict[str, list[int]]] = defaultdict(lambda: {"fast": [0, 0], "established": [0, 0]})
    hooks = {"fast": 0, "established": 0}
    for r in hb.studied(db):
        g = who.get(r["creator"])
        if g not in hooks or r["group"] != "outlier":
            continue
        hooks[g] += 1
        for name in set(r["traits"]) | {t for t in counts if t.startswith("hook type: ")}:
            has = r["traits"].get(name, False if name.startswith("hook type: ") else None)
            if has is not None:
                counts[name][g][0] += bool(has)
                counts[name][g][1] += 1
    traits = [{"trait": t, "fast": c["fast"][0], "fast_n": c["fast"][1], "established": c["established"][0], "established_n": c["established"][1]}
              for t, c in counts.items() if c["fast"][1] and c["established"][1]]
    traits.sort(key=lambda r: -abs(r["fast"] / r["fast_n"] - r["established"] / r["established_n"]))
    return {"creators": {g: len(rows) for g, rows in by.items()}, "metrics": metrics, "hooks": hooks, "traits": traits}


def compare_text(cmp: dict) -> str:
    f, e = cmp["creators"]["fast"], cmp["creators"]["established"]
    if not f or not e:
        return (f"{f} fast and {e} established creators: both groups are needed to compare. Upload dates decide the group: "
                "run `growth --dates` on his Mac, and scan more creators with `creator-round`.")
    out = [f"{f} fast-growing creators against {e} long-established ones (the median creator of each group):"]
    for m in cmp["metrics"]:
        if m["fast"] is None or m["established"] is None:
            continue
        out.append(f"  {m['metric']:<38} fast {m['fmt'].format(m['fast']):>9} ({m['fast_n']})   established {m['fmt'].format(m['established']):>9} ({m['established_n']})")
    h = cmp["hooks"]
    if h["fast"] and h["established"]:
        out.append(f"Hooks of their outliers ({h['fast']} from fast creators, {h['established']} from established; under about 30 a side this is a hint):")
        for t in cmp["traits"][:12]:
            out.append(f"  {t['trait']:<34} fast {t['fast'] / t['fast_n']:>4.0%} ({t['fast']} of {t['fast_n']})   established {t['established'] / t['established_n']:>4.0%} ({t['established']} of {t['established_n']})")
    else:
        out.append(f"Hooks: {h['fast']} studied from fast creators and {h['established']} from established; `hook-study` reads more.")
    return "\n".join(out)


# ------------------------------------------------------------------ one creator, to take from

def series(rows: list) -> list[dict]:
    """Titles that repeat with only the number changing, with how the series does against the creator's usual."""
    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        t = template(r["title"])
        if t and "N" in t.split():
            groups[t].append(r)
    out = [{"template": t, "videos": len(g), "median_x": _med([r["x"] for r in g]), "best_x": max((r["x"] or 0) for r in g),
            "example": g[0]["title"]} for t, g in groups.items() if len(g) >= SERIES_MIN]
    return sorted(out, key=lambda s: -s["videos"])


def own_terms(rows: list, top: int = 10) -> list[dict]:
    """Title words and phrases this creator's outliers carry more than their own ordinary videos."""
    seen, hot = Counter(), Counter()
    scored = [r for r in rows if r["x"] is not None]
    outs = sum(r["x"] >= outliers.OUTLIER for r in scored)
    if not outs or outs == len(scored):
        return []
    for r in scored:
        for g in universe._grams(r["title"]):
            seen[g] += 1
            hot[g] += r["x"] >= outliers.OUTLIER
    rate = outs / len(scored)
    got = [{"phrase": g, "videos": n, "outliers": hot[g], "lift": round(hot[g] / n / rate, 1)} for g, n in seen.items() if n >= 3 and hot[g] >= 2 and hot[g] / n / rate >= 1.5]
    return sorted(got, key=lambda r: (-r["lift"], -r["videos"]))[:top]


def card(db, ref: str, today: dt.date | None = None, top: int = 8) -> dict:
    h = ref if ref.startswith("@") else "@" + ref
    c = universe.find_creator(db, "youtube", h) or db.execute("SELECT * FROM creators WHERE lower(name)=?", (ref.lower(),)).fetchone()
    if not c:
        raise universe.EditError(f"{ref} is not in the creator database; `watch-add youtube {h}` then `creator-crawl`")
    rows = _videos(db, c["key"])
    hooks = {r["video"]: json.loads(r["auto"] or "{}") for r in db.execute("SELECT h.video, h.auto FROM hooks h JOIN videos v ON v.key=h.video WHERE v.creator=?", (c["key"],))} \
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='hooks'").fetchone() else {}
    best = sorted((r for r in rows if r["x"]), key=lambda r: -r["x"])[:top]
    return {"profile": profile(db, c, today), "series": series(rows), "terms": own_terms(rows),
            "outliers": [{"x": r["x"], "views": r["views"], "title": r["title"], "published": r["published"], "seconds": r["seconds"],
                          "url": outliers._url("youtube", r["id"], r["kind"] == "short", c["handle"] or ""),
                          "said": (hooks.get(r["key"]) or {}).get("hook_said"), "shown": (hooks.get(r["key"]) or {}).get("hook_shown")} for r in best]}


def card_text(cd: dict) -> str:
    p = cd["profile"]
    if not p["videos"]:
        return f"{p['name'] or p['handle']}: no videos stored yet. Scan it with `creator-crawl` (it is due)."
    age = f"{'' if p['complete'] else 'at least '}{p['months']:g} months of Shorts" if p["months"] is not None else "no upload date yet"
    out = [f"{p['name']} ({p['handle']}): {p['group']}. {_n(p['subs'])} subscribers, {p['videos']} Shorts stored, {age}"
           + (f", {p['per_week']:g} a week" if p["per_week"] else "") + (f", newest third does {p['trend']:g}x the oldest" if p["trend"] else ""),
           f"  usual Short {_n(p['usual'])} views; {p['outlier_rate']:.1%} of videos at 3x or more; {p['series_share']:.0%} of titles in a numbered series; "
           f"titles {p['title_words']:g} words, {p['hashtags']:g} hashtags" if p["outlier_rate"] is not None else "  not scored yet"]
    if cd["series"]:
        out.append("Series (titles that repeat with only the number changing):")
        out += [f"  {s['videos']:>3} videos, usual {s['median_x']:g}x, best {s['best_x']:g}x: \"{s['example'][:70]}\"" for s in cd["series"][:6]]
    else:
        out.append("No numbered series in the titles.")
    if cd["terms"]:
        out.append("Title words their outliers carry more than their ordinary videos:")
        out.append("  " + ", ".join(f"{t['phrase']} ({t['outliers']} of {t['videos']}, {t['lift']:g}x)" for t in cd["terms"]))
    out.append("Biggest against their usual:")
    for o in cd["outliers"]:
        out.append(f"  {o['x']:>6.1f}x  {_n(o['views']):>6}  {o['title'][:70]}  {o['url']}")
        if o.get("said") or o.get("shown"):
            out.append(f"           hook said: \"{(o.get('said') or '')[:80]}\"" + (f"  shown: {' / '.join(o['shown'])[:60]}" if o.get("shown") else ""))
    return "\n".join(out)

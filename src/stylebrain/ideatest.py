"""Backtest an idea, not a script, against the creator database. No model.

Michael, 21 Dec 2026: "we can back test an idea, not a script, just an idea to see if it goes viral", and an idea on
the calendar should show "similar reels with links that I can see" and hooks "based on facts".

An idea carries `like`: a few short word groups that say what kind of video it is ("full day of eating",
"sprint 40 yard"). Every video of a watched creator whose title, transcript or on-screen text has all the words of
one group is a past video of that kind. Each of those already has x = its views against its own creator's usual, so:

- `rate`: the share of them that were outliers (3x their creator's usual or more);
- `base`: the same share over every video in the database;
- `lift`: rate / base, the idea's virality reading. 1.0 is no better than any video; 2.0 is twice the outlier rate;
- `solid`: 15 videos from 5 creators or more (the hook backtest's bar). Under that it is `thin`: a hint, not a result;
- `similar`: the biggest of them, with links, for him to watch.

What it is not: a view forecast. Titles are matched by words, so a group that is too loose counts videos of another
kind; `idea-backtest ID` prints the matches so that can be seen. The hook options of an idea are scored apart, by
`hook-score`, on what the hook backtest found.
"""

from __future__ import annotations

import datetime as dt
import statistics

from . import outliers

MIN_VIDEOS, MIN_CREATORS = 15, 5
SIMILAR = 6


def _match(db, group: str) -> set[str]:
    words = [w.replace('"', "") for w in group.split() if w.strip()]
    if not words:
        return set()
    fts = (db.execute("SELECT v FROM meta WHERE k='fts'").fetchone() or {"v": "0"})["v"] == "1"
    if fts:
        rows = db.execute("SELECT DISTINCT video FROM words WHERE words MATCH ?", (" ".join(f'"{w}"' for w in words),))
    else:
        rows = db.execute("SELECT DISTINCT video FROM words WHERE " + " AND ".join("body LIKE ?" for _ in words), [f"%{w}%" for w in words])
    return {r["video"] for r in rows}


def base_rate(db, kind: str | None = "short") -> tuple[float, int]:
    """The share of all scored videos that are outliers, and how many videos that is."""
    q = "SELECT COUNT(*) AS n, SUM(CASE WHEN x >= ? THEN 1 ELSE 0 END) AS hits FROM videos WHERE x IS NOT NULL"
    r = db.execute(q + (" AND kind = ?" if kind else ""), (outliers.OUTLIER, kind) if kind else (outliers.OUTLIER,)).fetchone()
    n = r["n"] or 0
    return ((r["hits"] or 0) / n if n else 0.0), n


def backtest(db, like: list[str], kind: str | None = "short", top: int = SIMILAR, today: dt.date | None = None) -> dict:
    """Past videos of the idea's kind and how often they beat their creator's usual."""
    keys: set[str] = set()
    per = {}
    for g in like:
        m = _match(db, g)
        per[g] = len(m)
        keys |= m
    rows = []
    for k in keys:
        v = db.execute("SELECT v.*, c.name, c.handle FROM videos v LEFT JOIN creators c ON c.key = v.creator WHERE v.key = ?", (k,)).fetchone()
        if v and v["x"] is not None and (not kind or v["kind"] == kind):
            rows.append(v)
    base, total = base_rate(db, kind)
    n = len(rows)
    hits = sum(1 for v in rows if v["x"] >= outliers.OUTLIER)
    creators = len({v["creator"] for v in rows})
    rate = hits / n if n else 0.0
    rows.sort(key=lambda v: -v["x"])
    similar = [{"title": v["title"], "channel": v["name"] or v["handle"] or "", "views": v["views"], "x": round(v["x"], 1),
                "url": outliers._url(v["platform"], v["id"], v["kind"] == "short", v["handle"] or ""), "published": v["published"] or ""}
               for v in rows[:top]]
    return {"like": like, "matched": per, "videos": n, "creators": creators, "outliers": hits, "rate": round(rate, 3),
            "base": round(base, 3), "of": total, "lift": round(rate / base, 2) if base and n else None,
            "median_x": round(statistics.median(v["x"] for v in rows), 2) if rows else None,
            "solid": n >= MIN_VIDEOS and creators >= MIN_CREATORS, "similar": similar,
            "at": (today or dt.date.today()).isoformat()}


def reading(bt: dict) -> str:
    """The backtest in one plain line."""
    if not bt["videos"]:
        return "no past video of this kind in the database: untested"
    lift = f"{bt['lift']:g}x the usual outlier rate" if bt["lift"] is not None else "no base rate yet"
    return (f"{lift} ({bt['outliers']} of {bt['videos']} similar videos from {bt['creators']} creators beat 3x their creator's usual; "
            f"all videos: {bt['base'] * 100:.0f}%), " + ("solid" if bt["solid"] else "thin: a hint, not a result"))


def text(bt: dict) -> str:
    out = [reading(bt)] + [f"  \"{g}\": {n} videos" for g, n in bt["matched"].items()]
    for s in bt["similar"]:
        out.append(f"  {s['x']:>6.1f}x  {outliers._n(s['views']):>6}  {s['channel'][:22]:<22} {s['title'][:60]}\n            {s['url']}")
    return "\n".join(out)


def apply(idea: dict, bt: dict) -> dict:
    """Write the backtest on the idea in the shape the dashboard's idea view reads."""
    idea["like"] = bt["like"]
    idea["similar"] = bt["similar"]
    idea["backtest"] = {k: bt[k] for k in ("videos", "creators", "outliers", "rate", "base", "lift", "median_x", "solid", "at")}
    idea["backtest"]["reading"] = reading(bt)
    return idea

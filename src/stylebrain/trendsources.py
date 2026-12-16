"""Trend roundup pages a growth round reads, and when each was last read.

The cloud cannot fetch these pages itself (the network proxy refuses them), so a round asks a web-fetch
agent to read the ones that are due. This keeps the list, the fixed question to ask, and the dates, so a
round does not search for roundups again or re-read a page it read yesterday:

- `trend-sources`: which pages are due (not read within their `every` days, in season).
- `trend-sources --prompt`: the exact instructions to give a web-fetch agent for the due pages.
- `trend-sources --read NAME ...`: mark pages read today.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

SOURCES = Path("library") / "knowledge" / "trend-sources.json"
SHARED_STATE = Path("/mnt/project-files/research/trend-sources-read.json")
LOCAL_STATE = Path(".stylebrain") / "trend-sources-read.json"

ASK = ("Read these pages. List every Instagram Reels or TikTok trend, format, meme or trending audio they name, "
       "with: name, the format in one line, any numbers (Reel uses, views, growth), the date the page gives, "
       "rising or fading if the page says, and which page. Skip generic marketing advice. Facts only, "
       "under 500 words.")


def _state_path() -> Path:
    if os.environ.get("STYLEBRAIN_TREND_STATE"):
        return Path(os.environ["STYLEBRAIN_TREND_STATE"])
    return SHARED_STATE if SHARED_STATE.parent.is_dir() else LOCAL_STATE


def load(base: Path = Path(".")) -> list[dict]:
    return json.loads((base / SOURCES).read_text())["sources"]


def read_dates(path: Path | None = None) -> dict:
    p = path or _state_path()
    return json.loads(p.read_text()) if p.exists() else {}


def due(sources: list[dict], dates: dict, today: dt.date) -> list[dict]:
    rows = []
    for s in sources:
        if s.get("season") and today.month not in s["season"]:
            continue
        last = dates.get(s["name"])
        age = (today - dt.date.fromisoformat(last)).days if last else None
        if age is None or age >= s.get("every", 7):
            rows.append({**s, "last": last, "age": age})
    return rows


def mark(names: list[str], sources: list[dict], today: dt.date, path: Path | None = None) -> list[str]:
    known = {s["name"] for s in sources}
    bad = [n for n in names if n not in known]
    if bad:
        raise ValueError(f"unknown source(s): {', '.join(bad)} (known: {', '.join(sorted(known))})")
    p = path or _state_path()
    dates = read_dates(p)
    for n in names:
        dates[n] = today.isoformat()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dates, indent=1, sort_keys=True))
    return names


def text(rows: list[dict]) -> str:
    if not rows:
        return "No trend roundup is due."
    lines = [f"{len(rows)} roundup page(s) due:"]
    for r in rows:
        when = f"read {r['age']} days ago" if r["last"] else "never read"
        lines.append(f"  {r['name']:<18}{when:<20}{r['gives']}")
    lines.append("Next: `trend-sources --prompt` for a web-fetch agent, then `trend-sources --read NAME ...`.")
    return "\n".join(lines)


def prompt(rows: list[dict]) -> str:
    if not rows:
        return "No trend roundup is due."
    return ASK + "\n" + "\n".join(f"{i}. {r['url']}" for i, r in enumerate(rows, 1))

"""Inspiration: a scrollable feed of viral reels from his niche, each with its numbers and how it is built.

"similar to the Instagram Edits app on how it has the inspiration that you can scroll through that are similar to
your niche, I'd like our app that we've built to have these viral reels that can help me structure my reels,
because I have a better understanding of storytelling flow and oration than you do, whereas you can see numbers
and virality quite a bit better." (Michael, 21 Dec 2026)

So the split is his: the page brings the reels, the numbers and the measured facts (what was said when, where the
cuts are, what was on screen); reading the storytelling is left to him, and he writes what he sees in a note that is
kept with the reel. Nothing here judges a story or writes lines.

The reels come from what the outlier scripts already gathered on this computer: the creator database
(`universe.db`: videos of watched creators, studies, hook studies) and the outlier store (`store.json`). Nothing is
fetched. His saves and notes live in `library/dashboard/inspiration.json`, which `dashboard-data` carries.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

from . import outliers
from .edl import EditError

MIN_X = 3.0             # a reel is in the feed when it did this many times its creator's usual
LENGTHS = (("under 20 s", 0, 20), ("20 to 40 s", 20, 40), ("40 to 60 s", 40, 60), ("over 60 s", 60, 10 ** 6))
SORTS = {"x": "Most over their usual", "views": "Most views", "new": "Newest", "pace": "Fastest now"}
BEATS = (("Hook", 0.0, 3.0), ("First loop", 3.0, 6.0))      # his rule: loop 1 closes by six seconds
END_S = 5.0             # the last seconds, shown as the ending


def saves_path(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "dashboard" / "inspiration.json"


def saves(base: str | Path = ".") -> dict:
    p = saves_path(base)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _write(base: str | Path, data: dict) -> None:
    p = saves_path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def save(base: str | Path, key: str, on: bool = True, today: dt.date | None = None) -> dict:
    """Keep a reel in his saved list, or take it out. A note he wrote stays either way."""
    data = saves(base)
    row = data.setdefault(key, {})
    if on:
        row["saved"] = (today or dt.date.today()).isoformat()
    else:
        row.pop("saved", None)
    if not row:
        data.pop(key)
    _write(base, data)
    return data.get(key, {})


def note(base: str | Path, key: str, text: str, today: dt.date | None = None) -> dict:
    """What he sees in a reel's structure, in his words. An empty note removes it."""
    data = saves(base)
    row = data.setdefault(key, {})
    text = text.strip()
    if text:
        row["note"], row["noted"] = text, (today or dt.date.today()).isoformat()
    else:
        row.pop("note", None)
        row.pop("noted", None)
    if not row:
        data.pop(key)
    _write(base, data)
    return data.get(key, {})


# ------------------------------------------------------------------ gathering the reels

def _db(where: Path):
    p = where / "universe.db"
    if not p.exists():
        return None
    try:
        db = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("SELECT 1 FROM videos LIMIT 1")
        return db
    except sqlite3.Error:
        return None


def _json(text) -> dict:
    try:
        return json.loads(text) if text else {}
    except ValueError:
        return {}


def _from_db(db, min_x: float) -> dict[str, dict]:
    tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master")}
    hooks = "LEFT JOIN hooks h ON h.video = v.key" if "hooks" in tables else ""
    rows = db.execute(
        f"SELECT v.*, c.name AS cname, c.handle AS chandle, c.subs AS csubs, s.auto AS sauto, s.words AS swords"
        f"{', h.traits AS htraits, h.auto AS hauto' if hooks else ''} FROM videos v JOIN creators c ON c.key = v.creator "
        f"LEFT JOIN study s ON s.video = v.key {hooks} WHERE v.x >= ? AND (c.status = 'watched' OR c.pinned = 1)", (min_x,)).fetchall()
    out = {}
    for r in rows:
        auto = _json(r["sauto"]) or (_json(r["hauto"]) if hooks else {})
        history = [[d["day"], d["views"]] for d in db.execute("SELECT day, views FROM views WHERE video=? ORDER BY day", (r["key"],))]
        said = db.execute("SELECT body FROM words WHERE video=? AND part='said'", (r["key"],)).fetchone() if "words" in tables else None
        short = r["kind"] == "short"
        out[r["key"]] = {"key": r["key"], "platform": r["platform"], "id": r["id"], "kind": r["kind"], "title": r["title"] or "", "views": r["views"] or 0,
                         "baseline": r["baseline"], "x": r["x"], "published": r["published"], "seconds": r["seconds"], "channel": r["cname"] or r["chandle"],
                         "handle": r["chandle"], "subs": r["csubs"], "url": outliers._url(r["platform"], r["id"], short, r["chandle"] or ""),
                         "auto": auto, "words": r["swords"], "said": said["body"] if said else "", "history": history,
                         "traits": [k for k, on in (_json(r["htraits"]) if hooks else {}).items() if on is True]}
    return out


def _from_store(data: dict, min_x: float) -> dict[str, dict]:
    out = {}
    for key, v in data.get("videos", {}).items():
        if (v.get("x") or 0) < min_x or not v.get("id"):
            continue
        out[key] = {"key": key, "platform": v.get("platform", "youtube"), "id": v["id"], "kind": v.get("kind", "short"), "title": v.get("title", ""),
                    "views": v.get("views") or 0, "baseline": v.get("baseline"), "x": v["x"], "published": v.get("published"), "seconds": v.get("seconds"),
                    "channel": v.get("channel") or v.get("handle", ""), "handle": v.get("handle", ""), "subs": None, "url": v.get("url", ""),
                    "auto": v.get("auto") or {}, "words": (v.get("study") or {}).get("words"), "said": "", "history": v.get("history") or [],
                    "traits": [], "why": (v.get("breakdown") or {})}
    return out


def segments(reel: dict, where: Path) -> list[dict]:
    """The timed transcript of a studied reel, when its words file is on this computer (under any folder name)."""
    from . import outlierstudy
    path = reel.get("words")
    for f in ([Path(path), where / "study" / Path(path).name] if path else []) + [where / "study" / f"{reel['id']}.words.json"]:
        try:
            if f.exists():
                return outlierstudy.segments(f)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return []


def skeleton(segs: list[dict], seconds: float | None) -> list[dict]:
    """What is said, in order, split by the clock only: the hook, the first loop, the middle, the last seconds.
    The names are time windows, not a reading of the story: that part is his."""
    if not segs:
        return []
    total = float(seconds or segs[-1]["end"])
    end_from = max(total - END_S, BEATS[-1][2])
    windows = [*BEATS, ("Middle", BEATS[-1][2], end_from), ("Ending", end_from, total + 1)]
    out = []
    for name, a, b in windows:
        lines = [{"at": round(s["start"], 1), "text": s["text"].strip()} for s in segs if a <= s["start"] < b and s["text"].strip()]
        if lines:
            out.append({"beat": name, "from": a, "to": min(b, total), "lines": lines})
    return out


def _pace(reel: dict, today: dt.date) -> float | None:
    """Views a day: between two readings when there are two, else over its whole life."""
    h = reel.get("history") or []
    if len(h) >= 2:
        days = (dt.date.fromisoformat(h[-1][0]) - dt.date.fromisoformat(h[0][0])).days
        if days > 0:
            return (h[-1][1] - h[0][1]) / days
    age = reel.get("age")
    return reel["views"] / age if age else None


def gather(base: str | Path = ".", min_x: float = MIN_X, today: dt.date | None = None) -> list[dict]:
    """Every reel of a watched creator that beat its creator's usual by `min_x`, with what the studies measured."""
    today = today or dt.date.today()
    where = outliers.root(base)
    reels = _from_store(outliers.load(where), min_x)
    db = _db(where)
    if db is not None:
        try:
            for key, r in _from_db(db, min_x).items():
                reels[key] = {**reels.get(key, {}), **{k: v for k, v in r.items() if v not in (None, "", [], {})}} if key in reels else r
        finally:
            db.close()
    mine = saves(base)
    out = []
    for key, r in reels.items():
        auto = r.get("auto") or {}
        r["age"] = outliers.age_days(r, today)
        r["pace"] = _pace(r, today)
        r["seconds"] = r.get("seconds") or auto.get("seconds")
        r["format"] = auto.get("format") or ""
        r["hook_types"] = auto.get("hook_types") or []
        segs = segments(r, where)
        r["skeleton"] = skeleton(segs, r["seconds"])
        r["studied"] = bool(auto)
        r["saved"], r["note"] = (mine.get(key) or {}).get("saved"), (mine.get(key) or {}).get("note", "")
        out.append(r)
    return out


def feed(base: str | Path = ".", *, q: str = "", fmt: str = "", hook: str = "", length: str = "", creator: str = "", days: int | None = None,
         sort: str = "x", saved: bool = False, studied: bool = False, min_x: float = MIN_X, top: int = 60, today: dt.date | None = None) -> dict:
    """The feed as the page shows it: the reels that pass the filters, in order, and what each filter could be set to."""
    reels = gather(base, min_x, today)
    counts = {"all": len(reels), "saved": sum(1 for r in reels if r["saved"]), "studied": sum(1 for r in reels if r["studied"])}
    formats, hooks, makers = {}, {}, {}
    for r in reels:
        if r["format"]:
            formats[r["format"]] = formats.get(r["format"], 0) + 1
        for h in r["hook_types"]:
            hooks[h] = hooks.get(h, 0) + 1
        makers[r["channel"]] = makers.get(r["channel"], 0) + 1
    words = [w for w in q.lower().split() if w]
    span = next(((a, b) for name, a, b in LENGTHS if name == length), None)
    rows = []
    for r in reels:
        text = " ".join([r["title"], r["channel"], r["format"], r.get("said") or "", (r.get("auto") or {}).get("opening") or "", r["note"]]).lower()
        if words and not all(w in text for w in words):
            continue
        if fmt and r["format"] != fmt or hook and hook not in r["hook_types"] or creator and r["channel"] != creator:
            continue
        if span and not (r["seconds"] is not None and span[0] <= r["seconds"] < span[1]):
            continue
        if days is not None and (r["age"] is None or r["age"] > days):
            continue
        if saved and not r["saved"] or studied and not r["studied"]:
            continue
        rows.append(r)
    order = {"x": lambda r: -(r["x"] or 0), "views": lambda r: -(r["views"] or 0), "new": lambda r: r["age"] if r["age"] is not None else 10 ** 6,
             "pace": lambda r: -(r["pace"] or 0)}
    rows.sort(key=order.get(sort, order["x"]))
    return {"rows": rows[:top], "found": len(rows), "counts": counts, "formats": sorted(formats.items(), key=lambda kv: -kv[1]),
            "hooks": sorted(hooks.items(), key=lambda kv: -kv[1]), "creators": sorted(makers.items(), key=lambda kv: -kv[1]),
            "q": q, "fmt": fmt, "hook": hook, "length": length, "creator": creator, "days": days, "sort": sort if sort in SORTS else "x",
            "saved": saved, "studied": studied}


def facts(r: dict) -> list[tuple[str, str]]:
    """The measured facts of one reel, as label and value, only those that are known."""
    n = outliers._n
    auto = r.get("auto") or {}
    out = [("Views", n(r["views"])), ("Their usual", n(r["baseline"]) if r.get("baseline") else ""),
           ("Views a day", n(r["pace"]) if r.get("pace") else ""), ("Posted", f'{r["age"]} days ago' if r.get("age") is not None else ""),
           ("Length", f'{r["seconds"]:g} s' if r.get("seconds") else ""),
           ("First cut", f'{auto["first_cut_at"]:g} s' if auto.get("first_cut_at") is not None else ""),
           ("Cuts per 10 s", f'{auto["cuts_per_10s"]:g}' if auto.get("cuts_per_10s") else ""),
           ("Words a minute", str(auto["words_per_min"]) if auto.get("words_per_min") else ""),
           ("Talk over", f'{auto["talk_share"]:.0%} of it' if auto.get("talk_share") else ""),
           ("First word at", f'{auto["first_word_at"]:g} s' if auto.get("first_word_at") is not None else ""),
           ("Stake named at", f'{auto["stake_at"]:g} s' if auto.get("stake_at") is not None else ""),
           ("Burned in", ", ".join(k for k, on in (("title", auto.get("title_on_screen")), ("captions", auto.get("captions_burned_in"))) if on))]
    return [(k, v) for k, v in out if v]


def text(rows: list[dict], top: int = 15) -> str:
    """The feed in plain lines, for a thread to read: the numbers, and his note where he left one."""
    if not rows:
        return "No reels in the feed on this computer. The outlier scripts fill it: creator-round, outlier-study, hook-study."
    out = []
    for r in rows[:top]:
        auto = r.get("auto") or {}
        bits = [f'{r["x"]:g}x', outliers._n(r["views"]), r["channel"], f'{r["seconds"]:g} s' if r.get("seconds") else "", r["format"]]
        out.append("  ".join(b for b in bits if b) + f'\n    {r["title"]}  [{r["key"]}]')
        if auto.get("hook_said"):
            out.append(f'    said first: "{auto["hook_said"]}"')
        if r["note"]:
            out.append(f'    HIS NOTE: {r["note"]}')
    return "\n".join(out)


def find(base: str | Path, key: str) -> dict:
    row = next((r for r in gather(base, 0.0) if r["key"] == key or r["id"] == key), None)
    if row is None:
        raise EditError(f"no reel {key!r} in the feed on this computer")
    return row

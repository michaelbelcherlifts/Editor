"""The creator universe: the outlier scripts at the size of every creator in his space, with no model in the loop.

Michael, 16 Dec 2026: "have everything be scripts that can be run to see literally all creators. That could be
down the road... The first iterations can be just a small selection that we start with. But the goal is to not
use an LLM just yet and have scripts that can pull everything and then transcribe and do OCR."

`outliers.py` scans a hand-kept watch list into one JSON file. That holds a few dozen channels. This module is
the same loop built to grow:

- A database (`universe.db`, SQLite, beside the outlier store) of every creator found, every video seen, each
  day's view count, each study and all the words (titles, what is said, what is on screen) in a search index.
- Discovery by script (`creator-discover`): YouTube searches and hashtag pages from `library/knowledge/
  creator-seeds.json`, and the videos YouTube lists beside his current outliers. Every channel found is a
  candidate. Nobody reads them: the first scan judges a candidate by counting how many of its titles carry a
  word from the niche word list, and by whether it has enough videos and views to have a usual.
- A crawl that can stop and resume (`creator-crawl`): each creator has a next-due date (daily while it has a
  fresh outlier or is on his own list, every 3 to 14 days otherwise), a round has a budget of channels and
  minutes, requests are spaced out, a creator is saved the moment it is read, and three refusals in a row end
  the round instead of hammering YouTube.
- The shortlist (`universe.to_store`): the current outliers go into `store.json`, where `outlier-study` (download,
  transcribe, read the on-screen text, delete the download), `outlier-break`, `outlier-remix` and the dashboard
  already read them. Studies come back into the database's search index (`from_store`).
- Counting over everything: `outlier-terms` (title words and phrases that outliers carry more often than
  ordinary videos, across at least three creators) and `outlier-search` (every title, transcript and on-screen
  word).

`creator-round` runs all of it in one command. The download-and-transcribe step is the only heavy one: it runs
only when no edit holds his machine, and takes the one-edit lock while it does.
"""

from __future__ import annotations

import datetime as dt
import json
import random
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import outliers
from .edl import EditError

DB = "universe.db"
SEEDS = Path("library") / "knowledge" / "creator-seeds.json"
WINDOW = 100            # a creator's usual is the median of its newest this-many videos (the newest 3 left out)
NEWEST = 20             # "fresh" means it sits in the creator's newest this-many
MIN_SHARE = 0.3         # share of a candidate's titles that must carry a niche word
MIN_BASELINE = 1000     # a usual under this many views is too small to learn from
MIN_LIFT = 1.5          # a phrase is worth listing when outliers carry it at least this much more often
MAX_FAILS = 5           # failed scans in a row before a creator is marked gone
REFUSALS = 3            # refusals in a row (HTTP 403 or 429) that end a round
NEAR = 0.1              # an off-niche creator this close to the bar is judged again later; so is every small one
RECHECK_DAYS = 30
STATUSES = ("candidate", "watched", "off-niche", "small", "gone")
STOP = set("a an and are as at be but by can do for from get got has have he her his how i i'm if in is it its just like me "
           "my of on or so that the then there they this to up was we what when who will with you your vs shorts short".split())
CHANNEL_ID = r"UC[\w-]{22}"

SCHEMA = """
CREATE TABLE IF NOT EXISTS creators (
 key TEXT PRIMARY KEY, platform TEXT, handle TEXT, channel_id TEXT, name TEXT, subs REAL, niche TEXT, why TEXT,
 status TEXT, source TEXT, hits INTEGER DEFAULT 1, pinned INTEGER DEFAULT 0, share REAL,
 added TEXT, scanned TEXT, next_due TEXT, fails INTEGER DEFAULT 0, backfilled INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS creators_due ON creators (status, next_due);
CREATE TABLE IF NOT EXISTS videos (
 key TEXT PRIMARY KEY, platform TEXT, id TEXT, creator TEXT, kind TEXT, title TEXT, views REAL, pos INTEGER,
 published TEXT, seconds INTEGER, description TEXT, first_seen TEXT, last_seen TEXT, baseline REAL, x REAL);
CREATE INDEX IF NOT EXISTS videos_creator ON videos (creator, kind, last_seen, pos);
CREATE INDEX IF NOT EXISTS videos_x ON videos (x);
CREATE TABLE IF NOT EXISTS views (video TEXT, day TEXT, views REAL, PRIMARY KEY (video, day));
CREATE TABLE IF NOT EXISTS study (video TEXT PRIMARY KEY, auto TEXT, words TEXT, map TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS seeds (source TEXT PRIMARY KEY, last_run TEXT, found INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""


# ------------------------------------------------------------------ the database

def open_db(where: str | Path) -> sqlite3.Connection:
    """The creator database in the outlier store's folder. Made on first use."""
    where = Path(where)
    where.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(where / DB, timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    if "complete" not in {r["name"] for r in db.execute("PRAGMA table_info(creators)")}:
        db.execute("ALTER TABLE creators ADD COLUMN complete INTEGER")      # 1: every video of theirs is stored; 0: older ones were not read
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='words'").fetchone():
        try:        # the search index; a Python built without it falls back to a plain table and LIKE
            db.execute("CREATE VIRTUAL TABLE words USING fts5(video UNINDEXED, part UNINDEXED, body)")
            db.execute("INSERT OR REPLACE INTO meta VALUES ('fts', '1')")
        except sqlite3.OperationalError:
            db.execute("CREATE TABLE words (video TEXT, part TEXT, body TEXT)")
            db.execute("INSERT OR REPLACE INTO meta VALUES ('fts', '0')")
    db.commit()
    return db


def _day(today: dt.date | None) -> dt.date:
    return today or dt.date.today()


def _set_words(db, video: str, part: str, body: str) -> None:
    db.execute("DELETE FROM words WHERE video=? AND part=?", (video, part))
    if body and body.strip():
        db.execute("INSERT INTO words (video, part, body) VALUES (?, ?, ?)", (video, part, body.strip()))


def seeds(base: str | Path = ".") -> dict:
    """Where discovery looks and the niche word list: `library/knowledge/creator-seeds.json`."""
    f = Path(base) / SEEDS
    d = json.loads(f.read_text()) if f.exists() else {}
    return {"queries": d.get("queries") or [], "hashtags": d.get("hashtags") or [], "terms": d.get("terms") or [],
            "min_share": d.get("min_share", MIN_SHARE), "min_baseline": d.get("min_baseline", MIN_BASELINE)}


# ------------------------------------------------------------------ creators

def find_creator(db, platform: str, handle: str = "", channel_id: str = ""):
    if channel_id:
        r = db.execute("SELECT * FROM creators WHERE platform=? AND channel_id=?", (platform, channel_id)).fetchone()
        if r:
            return r
    if handle:
        return db.execute("SELECT * FROM creators WHERE platform=? AND lower(handle)=?", (platform, handle.lower())).fetchone()
    return None


def add_creator(db, platform: str, handle: str = "", channel_id: str = "", *, name: str = "", source: str = "", status: str = "candidate",
                niche: str = "", why: str = "", pinned: bool = False, sighting: bool = True,
                today: dt.date | None = None) -> bool:
    """Add a creator, or count one more sighting of a known one. True when it is new."""
    if platform not in outliers.PLATFORMS:
        raise EditError(f"platform is one of {', '.join(outliers.PLATFORMS)}")
    handle = handle if not handle or handle.startswith(("@", "channel/")) else "@" + handle
    if handle.startswith("channel/"):
        channel_id, handle = channel_id or handle.split("/", 1)[1], ""
    if not handle and not channel_id:
        raise EditError("a creator needs a handle or a channel id")
    old = find_creator(db, platform, handle, channel_id)
    if old:
        db.execute("UPDATE creators SET hits=hits+?, handle=CASE WHEN handle='' THEN ? ELSE handle END, "
                   "channel_id=CASE WHEN channel_id='' THEN ? ELSE channel_id END, name=CASE WHEN name='' THEN ? ELSE name END, "
                   "niche=CASE WHEN ?<>'' THEN ? ELSE niche END, why=CASE WHEN ?<>'' THEN ? ELSE why END, "
                   "pinned=MAX(pinned, ?), "
                   "status=CASE WHEN ? THEN 'watched' ELSE status END WHERE key=?",
                   (int(sighting), handle, channel_id, name, niche, niche, why, why, int(pinned), int(pinned), old["key"]))
        return False
    db.execute("INSERT INTO creators (key, platform, handle, channel_id, name, niche, why, status, source, pinned, added) "
               "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               (f"{platform}:{channel_id or handle.lower()}", platform, handle, channel_id, name, niche, why,
                "watched" if pinned else status, source, int(pinned), _day(today).isoformat()))
    return True


def seed_watchlist(db, rows: list[dict], today: dt.date | None = None) -> int:
    """His own watch list goes in pinned: always watched, scanned daily, never judged off-niche by a script."""
    n = 0
    for r in rows:
        n += add_creator(db, r["platform"], r["handle"], name=r.get("name", ""), source="watchlist", niche=r.get("niche", ""),
                         why=r.get("why", ""), pinned=True, sighting=False, today=today)
    db.commit()
    return n


def scan_ref(c) -> str:
    """What the scanner is asked for: the handle, or the channel id while no handle is known."""
    return c["handle"] or f"channel/{c['channel_id']}"


def due(db, today: dt.date | None = None, limit: int = 50, platform: str = "youtube") -> list:
    """Creators whose next scan is due: his own list first, then the longest overdue, then candidates.

    Candidates found by a search, a hashtag or a Short come before those found beside an outlier: on the
    first real run (18 Dec 2026) 14 of 15 off-niche channels came from "beside an outlier" (MrBeast, SNL), and
    being sighted often they took the scan slots from lifters. A small creator, and an off-niche one that
    was close to the bar, come due again after RECHECK_DAYS."""
    return db.execute(
        "SELECT * FROM creators WHERE platform=? AND (status IN ('watched', 'candidate', 'small') OR (status='off-niche' AND next_due IS NOT NULL)) "
        "AND (next_due IS NULL OR next_due<=?) "
        "ORDER BY pinned DESC, COALESCE(next_due, '') ASC, (source LIKE 'related:%') ASC, hits DESC, key LIMIT ?",
        (platform, _day(today).isoformat(), limit)).fetchall()


def relevance(titles: list[str], terms: list[str]) -> float:
    """The share of titles that carry a niche word (hashtags count). No model: a word list and a count."""
    if not titles or not terms:
        return 0.0
    pat = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(t.lower()) for t in terms) + r")", re.IGNORECASE)
    return round(sum(1 for t in titles if pat.search(t or "")) / len(titles), 2)


# ------------------------------------------------------------------ scans in

def rebase(db, creator: str, kind: str) -> float | None:
    """A creator's usual again from what is stored, and every one of its videos scored against it.

    Newest first is: last seen in the latest scan, then its place on the page. A refresh reads only the top of
    a channel, so anything it did not see is older than everything it did."""
    rows = db.execute("SELECT views FROM videos WHERE creator=? AND kind=? ORDER BY last_seen DESC, pos ASC LIMIT ?",
                      (creator, kind, WINDOW)).fetchall()
    base = outliers.baseline([{"views": r["views"], "pos": n} for n, r in enumerate(rows)])
    if base:
        db.execute("UPDATE videos SET baseline=?, x=ROUND(views / ?, 1) WHERE creator=? AND kind=?", (base, base, creator, kind))
    else:
        db.execute("UPDATE videos SET baseline=NULL, x=NULL WHERE creator=? AND kind=?", (creator, kind))
    return base


def _interval(db, c, new: int, day: str) -> int:
    """Days until the next scan: daily for his own list and for a creator with an outlier among its newest
    videos, 3 days while it is posting, a week when a scan found nothing new, two when it has gone quiet."""
    if c["pinned"]:
        return 1
    if db.execute("SELECT 1 FROM videos WHERE creator=? AND x>=? AND pos<? AND last_seen=? LIMIT 1",
                  (c["key"], outliers.OUTLIER, NEWEST, day)).fetchone():
        return 1
    if new:
        return 3
    newest = db.execute("SELECT MAX(first_seen) AS d FROM videos WHERE creator=?", (c["key"],)).fetchone()["d"]
    quiet = newest and (dt.date.fromisoformat(day) - dt.date.fromisoformat(newest)).days > 30
    return 14 if quiet else 7


def failed(db, c, error: str, today: dt.date | None = None) -> None:
    """A scan that did not work: try again later, each time further off, and give up after MAX_FAILS."""
    fails = c["fails"] + 1
    nxt = _day(today) + dt.timedelta(days=min(2 ** fails, 30))
    db.execute("UPDATE creators SET fails=?, next_due=?, status=CASE WHEN ?>=? AND pinned=0 THEN 'gone' ELSE status END, why=CASE WHEN pinned=0 THEN ? ELSE why END WHERE key=?",
               (fails, nxt.isoformat(), fails, MAX_FAILS, f"scan failed: {error}"[:200], c["key"]))


def ingest_channel(db, ch: dict, platform: str = "youtube", day: str | None = None, sd: dict | None = None, deep: bool = True) -> dict:
    """One scanned channel (the shape `outliers.scan_channel` and the browser script write) into the database.
    Returns {"key", "new", "videos", "outliers", "status", "baseline"}. `deep` says this scan read the
    creator's back catalogue; a candidate is judged on a short scan and read deep only once it is kept."""
    day = day or dt.date.today().isoformat()
    sd = sd or {"terms": [], "min_share": MIN_SHARE, "min_baseline": MIN_BASELINE}
    handle = ch.get("handle") or ""
    cid = ch.get("channel_id") or (handle.split("/", 1)[1] if handle.startswith("channel/") else "")
    at = handle if handle.startswith("@") else ""
    c = (find_creator(db, platform, at) if at else None) or find_creator(db, platform, "", cid)
    if not c:
        add_creator(db, platform, at, cid, name=ch.get("title", ""), source="scan", today=dt.date.fromisoformat(day))
        c = find_creator(db, platform, at, cid)
    if ch.get("error"):
        failed(db, c, ch["error"], dt.date.fromisoformat(day))
        return {"key": c["key"], "error": ch["error"], "new": 0, "videos": 0, "outliers": 0, "status": c["status"], "baseline": None}
    twin = db.execute("SELECT * FROM creators WHERE platform=? AND channel_id=? AND key<>?", (platform, cid, c["key"])).fetchone() if cid else None
    if twin and not (twin["pinned"] and c["pinned"]):     # the same channel found twice, by id and by handle: keep one
        keep, drop = (twin, c) if twin["pinned"] else (c, twin)
        db.execute("UPDATE videos SET creator=? WHERE creator=?", (keep["key"], drop["key"]))
        db.execute("UPDATE creators SET hits=hits+? WHERE key=?", (drop["hits"], keep["key"]))
        db.execute("DELETE FROM creators WHERE key=?", (drop["key"],))
        c = db.execute("SELECT * FROM creators WHERE key=?", (keep["key"],)).fetchone()
    kind = "long" if ch.get("tab") in ("videos", "long") else "short"
    items = outliers._items(ch)
    new = 0
    for it in items:
        if not it.get("id"):
            continue
        key = f"{platform}:{it['id']}"
        old = db.execute("SELECT 1 FROM videos WHERE key=?", (key,)).fetchone()
        if old:
            db.execute("UPDATE videos SET views=?, pos=?, last_seen=?, creator=?, title=CASE WHEN ?<>'' THEN ? ELSE title END WHERE key=?",
                       (it["views"], it["pos"], day, c["key"], it.get("title") or "", it.get("title") or "", key))
        else:
            new += 1
            db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, pos, published, seconds, first_seen, last_seen) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (key, platform, it["id"], c["key"], kind, it.get("title") or "", it["views"],
                                                                         it["pos"], it.get("published"), it.get("seconds") if isinstance(it.get("seconds"), int) else None, day, day))
            _set_words(db, key, "title", it.get("title") or "")
        db.execute("INSERT OR REPLACE INTO views VALUES (?, ?, ?)", (key, day, it["views"]))
    if ch.get("packed") or "baseline" in ch:       # a packed scan carries only the outliers and its own baseline
        base = ch.get("baseline")
        if base:
            db.execute("UPDATE videos SET baseline=?, x=ROUND(views / ?, 1) WHERE creator=? AND kind=? AND last_seen=?", (base, base, c["key"], kind, day))
    else:
        base = rebase(db, c["key"], kind)
    status, share = c["status"], c["share"]
    if not c["pinned"] and "baseline" not in ch:    # the script's verdict on a creator he did not pick himself
        # judged on everything stored, so a refresh that read only the top of the channel does not shrink it
        titles = [r["title"] for r in db.execute("SELECT title FROM videos WHERE creator=? ORDER BY last_seen DESC, pos ASC LIMIT ?", (c["key"], WINDOW))]
        share = relevance(titles + [ch.get("description", "")] * bool(ch.get("description")), sd["terms"])
        status = ("small" if len(titles) < outliers.MIN_ITEMS or not base or base < sd["min_baseline"]
                  else "watched" if share >= sd["min_share"] else "off-niche")
    c = db.execute("SELECT * FROM creators WHERE key=?", (c["key"],)).fetchone()
    again = status == "small" or (status == "off-niche" and (share or 0) >= sd["min_share"] - NEAR)
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=_interval(db, c, new, day) if status == "watched" else RECHECK_DAYS)
           if status == "watched" or again else None)
    vanity = handle if handle.startswith("@") else c["handle"]
    db.execute("UPDATE creators SET handle=?, channel_id=CASE WHEN ?<>'' THEN ? ELSE channel_id END, name=CASE WHEN ?<>'' THEN ? ELSE name END, "
               "subs=COALESCE(?, subs), status=?, share=?, scanned=?, next_due=?, fails=0, backfilled=? WHERE key=?",
               (vanity, cid, cid, ch.get("title") or "", ch.get("title") or "", ch.get("subs") or None, status, share, day,
                nxt.isoformat() if nxt else None, int(bool(c["backfilled"] or deep)), c["key"]))
    if "more" in ch and kind == "short":       # a scan that reached the end holds the whole channel; a refresh cannot undo that
        db.execute("UPDATE creators SET complete=CASE WHEN ? THEN 1 WHEN complete IS NULL AND ? THEN 0 ELSE complete END WHERE key=?",
                   (int(not ch["more"]), int(deep), c["key"]))
    outs = db.execute("SELECT COUNT(*) AS n FROM videos WHERE creator=? AND kind=? AND x>=? AND last_seen=?", (c["key"], kind, outliers.OUTLIER, day)).fetchone()["n"]
    return {"key": c["key"], "new": new, "videos": len(items), "outliers": outs, "status": status, "baseline": base}


def ingest_scan(db, scan: dict, sd: dict | None = None) -> dict:
    """A whole scan file (from `outlier-scan` or the browser script) into the database."""
    day = (scan.get("at") or dt.date.today().isoformat())[:10]
    seen = Counter()
    for ch in scan.get("channels") or []:
        ch = {**ch, "packed": scan.get("packed")} if scan.get("packed") else ch
        got = ingest_channel(db, ch, scan.get("platform", "youtube"), day, sd)
        seen.update(channels=1, new=got["new"], videos=got["videos"], outliers=got["outliers"], failed=bool(got.get("error")))
        db.commit()
    return dict(seen)


def add_details(db, rows: list[dict], platform: str = "youtube") -> int:
    n = 0
    for r in rows:
        key = f"{platform}:{r['id']}"
        if db.execute("UPDATE videos SET published=COALESCE(NULLIF(?, ''), published), seconds=COALESCE(NULLIF(?, 0), seconds), "
                      "description=COALESCE(NULLIF(?, ''), description) WHERE key=?",
                      (r.get("published") or "", r.get("seconds") or 0, r.get("description") or "", key)).rowcount:
            _set_words(db, key, "description", r.get("description") or "")
            n += 1
    db.commit()
    return n


# ------------------------------------------------------------------ asking YouTube politely

class Refused(EditError):
    """YouTube said no several times running. The round ends; nothing is retried in a loop."""


def _refusal(err: Exception) -> bool:
    return getattr(err, "code", None) in (403, 429)


def polite(post, pause: float = 1.0, sleep=time.sleep, jitter=random.random):
    """The same request function with a wait before each call (half to one and a half times `pause`)."""
    def go(path, body, **kw):
        if pause > 0:
            sleep(pause * (0.5 + jitter()))
        return post(path, body, **kw)
    return go


def crawl(db, sd: dict | None = None, *, today: dt.date | None = None, max_channels: int = 40, minutes: float = 20, pages: int = 2,
          backfill_pages: int = 6, tab: str = "shorts", details: int = 60, post=None, pause: float = 1.0, clock=time.monotonic,
          sleep=time.sleep, say=print) -> dict:
    """Scan the creators that are due, inside a budget. Each creator is saved as soon as it is read, so a
    stopped round loses nothing and the next one picks up where this ended."""
    today = _day(today)
    day = today.isoformat()
    ask = polite(post or outliers._post, pause, sleep)
    start, refused = clock(), 0
    rep = Counter()
    for c in due(db, today, max_channels):
        if (clock() - start) / 60 >= minutes:
            rep["stopped"] = "out of time"
            break
        try:
            deep = not c["backfilled"] and c["status"] == "watched"       # a candidate is judged on a short scan first
            ch = outliers.scan_channel(scan_ref(c), tab, backfill_pages if deep else pages, ask)
            refused = 0
        except Exception as err:      # one bad channel never stops the round; a wall of refusals does
            if _refusal(err):
                refused += 1
                if refused >= REFUSALS:
                    db.commit()
                    rep["stopped"] = f"YouTube refused {REFUSALS} requests in a row ({err}); stopped, try again later"
                    break
                continue             # not this creator's fault: it stays due
            deep, ch = False, {"handle": scan_ref(c), "channel_id": c["channel_id"], "tab": tab, "error": str(err)[:160]}
        if not ch.get("channel_id"):
            ch["channel_id"] = c["channel_id"]
        got = ingest_channel(db, ch, c["platform"], day, sd, deep)
        db.commit()
        rep.update(channels=1, new=got["new"], videos=got["videos"], failed=bool(got.get("error")),
                   **{got["status"]: 1 if c["status"] == "candidate" else 0})
        say(f"  {(ch.get('title') or scan_ref(c))[:28]:<28} {got['videos']:>4} videos, {got['new']:>3} new, {got['outliers']:>2} at {outliers.OUTLIER:g}x"
            + (f"  [{got['status']}]" if c["status"] == "candidate" else "") + (f"  failed: {got['error']}" if got.get("error") else ""))
    if details and not rep.get("stopped"):      # publish dates for the outliers that have none, newest first
        ids = [r["id"] for r in db.execute("SELECT v.id FROM videos v JOIN creators c ON c.key=v.creator WHERE c.status='watched' AND v.x>=? AND v.published IS NULL "
                                           "AND v.last_seen=? AND v.pos<? ORDER BY v.x DESC LIMIT ?",
                                           (outliers.OUTLIER, day, NEWEST, details))]
        try:
            rep["dated"] = add_details(db, outliers.details(ids, ask))
        except Exception as err:
            rep["stopped"] = f"dates not read ({err})"
    rep["left"] = len(due(db, today, 100_000))
    return dict(rep)


# ------------------------------------------------------------------ discovery

def channels_in(page) -> list[dict]:
    """Every channel a YouTube page links to: any link whose target is a channel id. It does not care which
    kind of page or which layout, so a redesign of the results does not break it."""
    out: dict[str, dict] = {}
    for be in outliers._walk(page, "browseEndpoint"):
        cid = (be or {}).get("browseId") or ""
        if re.fullmatch(CHANNEL_ID, cid):
            d = out.setdefault(cid, {"channel_id": cid, "handle": ""})
            base = be.get("canonicalBaseUrl") or ""
            if base.startswith("/@"):
                d["handle"] = base[1:]
    return list(out.values())


def shorts_in(page) -> list[str]:
    """Shorts on a page. A Shorts tile does not name its channel, so these are looked up one by one."""
    ids = [e.get("videoId") for e in outliers._walk(page, "reelWatchEndpoint") if isinstance(e, dict)]
    return list(dict.fromkeys(i for i in ids if i))


def owners(ids: list[str], post) -> list[dict]:
    out = []
    for vid in ids:
        d = (post("player", {"videoId": vid}).get("videoDetails") or {})
        if re.fullmatch(CHANNEL_ID, d.get("channelId") or ""):
            out.append({"channel_id": d["channelId"], "handle": "", "name": d.get("author", "")})
    return out


def _sources(db, sd: dict, queries: int, related: int) -> list[tuple[str, str]]:
    """This round's places to look: the searches and hashtags run longest ago, and his current top outliers."""
    last = {r["source"]: r["last_run"] or "" for r in db.execute("SELECT * FROM seeds")}
    lists = [[("search", q) for q in sd["queries"]], [("hashtag", h.lstrip("#")) for h in sd["hashtags"]]]
    pool = [s for n in range(max(map(len, lists), default=0)) for ls in lists for s in ls[n:n + 1]]      # they take turns
    pool.sort(key=lambda s: last.get(f"{s[0]}:{s[1]}", ""))         # stable: never-run places keep their turn order
    top = db.execute("SELECT v.id FROM videos v JOIN creators c ON c.key=v.creator WHERE c.status='watched' AND v.x>=? AND v.platform='youtube' "
                     "ORDER BY v.last_seen DESC, v.x DESC LIMIT ?", (outliers.OUTLIER, related * 4)).fetchall()
    rel = [("related", r["id"]) for r in top if f"related:{r['id']}" not in last][:related]
    return pool[:queries] + rel


def discover(db, sd: dict, *, today: dt.date | None = None, queries: int = 6, related: int = 6, resolve: int = 20, post=None,
             pause: float = 1.0, sleep=time.sleep, say=print) -> dict:
    """Find creators nobody typed in: searches, hashtag pages and the videos beside his outliers. Each channel
    found becomes a candidate; a channel found again counts one more sighting, and the crawl reads the
    most-sighted candidates first."""
    day = _day(today).isoformat()
    ask = polite(post or outliers._post, pause, sleep)
    rep, refused, loose = Counter(), 0, []
    for kind, what in _sources(db, sd, queries, related):
        try:
            if kind == "search":
                page = ask("search", {"query": what})
            elif kind == "related":
                page = ask("next", {"videoId": what})
            else:
                be = ((ask("navigation/resolve_url", {"url": f"https://www.youtube.com/hashtag/{what}"}).get("endpoint") or {}).get("browseEndpoint") or {})
                page = ask("browse", {"browseId": be["browseId"], "params": be.get("params")}) if be.get("browseId") else {}
            refused = 0
        except Exception as err:
            if _refusal(err):
                refused += 1
                if refused >= REFUSALS:
                    rep["stopped"] = f"YouTube refused {REFUSALS} requests in a row ({err}); stopped, try again later"
                    break
            say(f"  {kind} {what}: not read ({str(err)[:80]})")
            continue
        found = channels_in(page)
        new = sum(add_creator(db, "youtube", f["handle"], f["channel_id"], source=f"{kind}:{what}", today=_day(today)) for f in found)
        loose += [i for i in shorts_in(page) if not db.execute("SELECT 1 FROM videos WHERE id=?", (i,)).fetchone()]
        db.execute("INSERT OR REPLACE INTO seeds VALUES (?, ?, ?)", (f"{kind}:{what}", day, len(found)))
        db.commit()
        rep.update(sources=1, found=len(found), new=new)
        say(f"  {kind:<8} {what[:40]:<40} {len(found):>3} channels, {new} new")
    if loose and resolve and not rep.get("stopped"):
        try:
            got = owners(list(dict.fromkeys(loose))[:resolve], ask)
            new = sum(add_creator(db, "youtube", "", f["channel_id"], name=f["name"], source="short", today=_day(today)) for f in got)
            db.commit()
            rep.update(found=len(got), new=new)
            say(f"  {len(got)} Shorts looked up for their channel, {new} new")
        except Exception as err:
            say(f"  Shorts not looked up ({str(err)[:80]})")
    return dict(rep)


def add_found(db, rows: list[dict], source: str = "file", today: dt.date | None = None) -> int:
    """Channels found elsewhere (the browser script's `OF.find`, or a list he hands over) as candidates."""
    n = sum(add_creator(db, r.get("platform", "youtube"), r.get("handle", ""), r.get("channel_id", ""), name=r.get("name", ""),
                        source=r.get("source") or source, today=today) for r in rows)
    db.commit()
    return n


# ------------------------------------------------------------------ the shortlist: database <-> store.json

def _store_handle(c) -> str:
    return c["handle"] or f"channel/{c['channel_id']}"


def to_store(db, data: dict, *, min_x: float = outliers.OUTLIER, days: int = 60, top: int = 200, today: dt.date | None = None) -> int:
    """The current outliers of watched creators into `store.json`, where study, breakdown, remix and the
    dashboard read them. Current is: published inside `days`, or undated and among its creator's newest."""
    today = _day(today)
    since = (today - dt.timedelta(days=days)).isoformat()
    rows = db.execute(
        "SELECT v.*, c.handle, c.channel_id, c.name FROM videos v JOIN creators c ON c.key=v.creator "
        "WHERE c.status='watched' AND v.x>=? AND v.last_seen>=? AND (v.published>=? OR (v.published IS NULL AND v.pos<?)) "
        "ORDER BY v.x DESC LIMIT ?", (min_x, since, since, NEWEST, top)).fetchall()
    for r in rows:
        handle = _store_handle(r)
        v = data["videos"].setdefault(r["key"], {})
        v.update({"platform": r["platform"], "id": r["id"], "handle": handle, "channel": r["name"] or handle, "title": r["title"],
                  "kind": r["kind"], "pos": r["pos"], "url": outliers._url(r["platform"], r["id"], r["kind"] == "short", handle),
                  "first_seen": r["first_seen"], "last_seen": r["last_seen"], "views": r["views"], "baseline": r["baseline"], "x": r["x"],
                  "history": [[h["day"], h["views"]] for h in db.execute("SELECT day, views FROM views WHERE video=? ORDER BY day", (r["key"],))]})
        for k in ("published", "seconds", "description"):
            if r[k]:
                v[k] = r[k]
        data["channels"][f"{r['platform']}:{handle}:{r['kind']}"] = {
            "platform": r["platform"], "handle": handle, "title": r["name"] or handle, "kind": r["kind"], "baseline": r["baseline"],
            "scanned": r["last_seen"], "channel_id": r["channel_id"]}
    return len(rows)


def _all_said(study: dict | None, auto: dict) -> tuple[str, str]:
    """Everything said and everything shown in a studied video, from its files when they are here."""
    from . import outlierstudy
    said, shown = auto.get("opening") or "", " / ".join(auto.get("hook_shown") or [])
    words, vmap = (study or {}).get("words"), (study or {}).get("map")
    try:
        if words and Path(words).exists():
            said = " ".join(s["text"] for s in outlierstudy.segments(words)) or said
        if vmap and Path(vmap).exists():
            m = json.loads(Path(vmap).read_text())
            texts = [t["text"] for t in (m.get("title") or []) + (m.get("labels") or []) if t.get("text")]
            shown = " / ".join(dict.fromkeys(texts)) or shown
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return said, shown


def from_store(db, data: dict, today: dt.date | None = None) -> dict:
    """What `store.json` knows that the database does not: videos scanned the old way, and every study
    (its measurements, and all its words into the search index)."""
    day = _day(today).isoformat()
    rep = Counter()
    for key, v in data.get("videos", {}).items():
        if not v.get("id") or not v.get("handle"):
            continue
        if not db.execute("SELECT 1 FROM videos WHERE key=?", (key,)).fetchone():
            add_creator(db, v.get("platform", "youtube"), v["handle"], name=v.get("channel", ""), source="store", status="watched", sighting=False)
            c = find_creator(db, v.get("platform", "youtube"), "" if v["handle"].startswith("channel/") else v["handle"],
                             v["handle"].split("/", 1)[1] if v["handle"].startswith("channel/") else "")
            db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, pos, published, seconds, description, first_seen, last_seen, baseline, x) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (key, v.get("platform", "youtube"), v["id"], c["key"], v.get("kind", "short"), v.get("title", ""), v.get("views") or 0,
                        v.get("pos") or 0, v.get("published"), v.get("seconds"), v.get("description"), v.get("first_seen") or day,
                        v.get("last_seen") or day, v.get("baseline"), v.get("x")))
            _set_words(db, key, "title", v.get("title", ""))
            for d, n in v.get("history") or []:
                db.execute("INSERT OR IGNORE INTO views VALUES (?, ?, ?)", (key, d, n))
            rep["videos"] += 1
        if v.get("auto"):
            auto = json.dumps(v["auto"], ensure_ascii=False)
            old = db.execute("SELECT auto FROM study WHERE video=?", (key,)).fetchone()
            if not old or old["auto"] != auto:
                st = v.get("study") or {}
                db.execute("INSERT OR REPLACE INTO study VALUES (?, ?, ?, ?, ?)", (key, auto, st.get("words"), st.get("map"), day))
                said, shown = _all_said(st, v["auto"])
                _set_words(db, key, "said", said)
                _set_words(db, key, "shown", shown)
                rep["studies"] += 1
    db.commit()
    return dict(rep)


# ------------------------------------------------------------------ counting over everything

def _grams(title: str) -> set[str]:
    words = re.findall(r"#?[a-z0-9']+", (title or "").lower())
    out = {w for w in words if w not in STOP and len(w) > 2 and not w.isdigit()}
    for n in (2, 3):
        out |= {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)
                if words[i] not in STOP or words[i + n - 1] not in STOP}
    return out


def terms(db, *, min_x: float = outliers.OUTLIER, min_videos: int = 5, min_creators: int = 3, days: int | None = 90, kind: str = "short",
          today: dt.date | None = None, top: int = 30) -> dict:
    """Title words and phrases that outliers carry more often than ordinary videos do.

    lift = (share of videos with the phrase that are outliers) / (share of all videos that are outliers). A
    phrase must be on `min_videos` videos from `min_creators` creators, so one creator's catchphrase is not a
    trend. Every scanned video of a watched creator is counted, studied or not, so this needs no download."""
    since = (_day(today) - dt.timedelta(days=days)).isoformat() if days else ""
    seen, hot, who = Counter(), Counter(), defaultdict(set)
    total = out = 0
    for r in db.execute("SELECT v.title, v.x, v.creator FROM videos v JOIN creators c ON c.key=v.creator "
                        "WHERE c.status='watched' AND v.x IS NOT NULL AND v.kind=? AND v.first_seen>=?", (kind, since)):
        total += 1
        is_out = r["x"] >= min_x
        out += is_out
        for g in _grams(r["title"]):
            seen[g] += 1
            hot[g] += is_out
            if len(who[g]) < min_creators:
                who[g].add(r["creator"])
    rate = out / total if total else 0
    rows = [{"phrase": g, "videos": n, "outliers": hot[g], "creators": len(who[g]), "lift": round(hot[g] / n / rate, 1)}
            for g, n in seen.items() if n >= min_videos and len(who[g]) >= min_creators and hot[g] and rate and hot[g] / n / rate >= MIN_LIFT]
    rows.sort(key=lambda r: (-r["lift"], -r["videos"], r["phrase"]))
    keep: list[dict] = []
    for r in rows:      # a longer phrase with the same counts says more than the words inside it
        if not any(r["phrase"] in k["phrase"] and r["outliers"] == k["outliers"] and r["videos"] == k["videos"] for k in keep):
            keep = [k for k in keep if not (k["phrase"] in r["phrase"] and r["outliers"] == k["outliers"] and r["videos"] == k["videos"])] + [r]
    return {"videos": total, "outliers": out, "rate": round(rate, 3), "rows": keep[:top]}


def terms_text(t: dict, min_x: float = outliers.OUTLIER) -> str:
    if not t["videos"]:
        return "No scored videos yet. Run `creator-crawl` first."
    if not t["rows"]:
        return (f"{t['videos']} videos counted, {t['outliers']} at {min_x:g}x or more: no phrase is on enough videos from enough "
                "creators yet. It fills in as more creators are scanned in full (a packed scan holds only the outliers, so it cannot be counted).")
    out = [f"{t['videos']} videos counted, {t['outliers']} at {min_x:g}x or more ({t['rate']:.1%}). Phrases outliers carry more often:"]
    out += [f"  {r['lift']:>5.1f}x as likely  {r['phrase']:<32} {r['outliers']} of {r['videos']} videos, {r['creators']}+ creators" for r in t["rows"]]
    return "\n".join(out)


def search(db, query: str, *, min_x: float = 0, part: str | None = None, top: int = 20) -> list[dict]:
    """Videos whose title, transcript, on-screen text or description has the words, biggest multiple first."""
    fts = (db.execute("SELECT v FROM meta WHERE k='fts'").fetchone() or {"v": "0"})["v"] == "1"
    if fts:
        q = " ".join('"' + w.replace('"', "") + '"' for w in query.split())
        hits = db.execute("SELECT video, part, snippet(words, 2, '[', ']', ' ... ', 12) AS bit FROM words WHERE words MATCH ?", (q,)).fetchall()
    else:
        hits = db.execute("SELECT video, part, substr(body, 1, 120) AS bit FROM words WHERE " + " AND ".join("body LIKE ?" for _ in query.split()),
                          [f"%{w}%" for w in query.split()]).fetchall()
    out: dict[str, dict] = {}
    for h in hits:
        if part and h["part"] != part:
            continue
        v = db.execute("SELECT v.*, c.name, c.handle FROM videos v LEFT JOIN creators c ON c.key=v.creator WHERE v.key=?", (h["video"],)).fetchone()
        if not v or (v["x"] or 0) < min_x:
            continue
        row = out.setdefault(h["video"], {"key": v["key"], "title": v["title"], "channel": v["name"] or v["handle"], "x": v["x"], "views": v["views"],
                                         "url": outliers._url(v["platform"], v["id"], v["kind"] == "short", v["handle"] or ""), "where": []})
        row["where"].append(f"{h['part']}: {h['bit']}")
    return sorted(out.values(), key=lambda r: -(r["x"] or 0))[:top]


def search_text(rows: list[dict]) -> str:
    if not rows:
        return "Nothing found. Titles are searchable after a crawl; what is said and shown, after `outlier-study`."
    out = []
    for r in rows:
        x = f"{r['x']:>6.1f}x" if r["x"] else "     ?x"
        out.append(f"{x}  {outliers._n(r['views']):>6}  {(r['channel'] or '')[:22]:<22} {r['title'][:70]}\n         {r['key']}  {r['url']}")
        out += [f"           {w[:150]}" for w in r["where"][:3] if not w.startswith("title:")]
    return "\n".join(out)


# ------------------------------------------------------------------ where it stands

def status(db, today: dt.date | None = None) -> dict:
    by = {r["status"]: r["n"] for r in db.execute("SELECT status, COUNT(*) AS n FROM creators GROUP BY status")}
    one = lambda sql, *a: db.execute(sql, a).fetchone()[0]       # noqa: E731
    return {"creators": by, "pinned": one("SELECT COUNT(*) FROM creators WHERE pinned=1"), "due": len(due(db, today, 100_000)),
            "videos": one("SELECT COUNT(*) FROM videos"), "outliers": one("SELECT COUNT(*) FROM videos WHERE x>=?", outliers.OUTLIER),
            "studied": one("SELECT COUNT(*) FROM study"), "view_readings": one("SELECT COUNT(*) FROM views"),
            "last_scan": one("SELECT MAX(scanned) FROM creators")}


def status_text(s: dict) -> str:
    by = s["creators"]
    total = sum(by.values())
    if not total:
        return "No creators yet. `creator-round` seeds his watch list, looks for more and scans them."
    return "\n".join([
        f"{total} creators: " + ", ".join(f"{by[k]} {k}" for k in STATUSES if by.get(k)) + f" ({s['pinned']} from his own list)",
        f"{s['videos']} videos seen, {s['outliers']} at {outliers.OUTLIER:g}x or more, {s['studied']} read by script, {s['view_readings']} view readings",
        f"{s['due']} due for a scan" + (f"; last scan {s['last_scan']}" if s.get("last_scan") else "; nothing scanned yet")])


def listing(db, status_: str | None = None, top: int = 40) -> str:
    rows = db.execute("SELECT c.*, (SELECT COUNT(*) FROM videos v WHERE v.creator=c.key) AS n, "
                      "(SELECT MAX(x) FROM videos v WHERE v.creator=c.key AND v.pos<?) AS best FROM creators c "
                      + ("WHERE c.status=? " if status_ else "") + "ORDER BY c.pinned DESC, c.hits DESC, c.key LIMIT ?",
                      (NEWEST, status_, top) if status_ else (NEWEST, top)).fetchall()
    out = []
    for r in rows:
        out.append(f"  {r['status']:<10} {(r['handle'] or r['channel_id'])[:26]:<26} {(r['name'] or '')[:22]:<22} {r['n']:>4} videos"
                   + (f", best recent {r['best']:g}x" if r["best"] else "") + (f", {r['share']:.0%} on-niche titles" if r["share"] is not None else "")
                   + (f", seen {r['hits']}x" if r["hits"] > 1 else "") + (", his list" if r["pinned"] else f", from {r['source']}")
                   + (f", next {r['next_due']}" if r["next_due"] else ", not scanned yet"))
    return "\n".join(out) or "  none"

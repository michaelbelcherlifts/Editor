"""Outliers: find the videos that did far better than their own creator's usual, break down why, remix them for him.

Michael, 16 Dec 2026, on a paid tool he watched: add creators with his target audience to a watch list, find
what is "currently ripping" for them (one reel did 18 times its creator's average), reverse engineer why it
blew up (hook, idea), then turn it into his own video. "We want to build the free version of this."

The free version, in four steps:

1. Watch list (`watch`, `watch-add`): creators whose audience is his, in `library/knowledge/watchlist.json`.
2. Scan: a channel's own Shorts or Videos tab, read signed out through YouTube's page API. On his Mac:
   `outlier-scan --watch` (Python, no key, no cost). From a cloud thread, which cannot reach YouTube:
   `data/outliers/youtube_outliers.js` in the browser pane, then `outlier-ingest FILE`.
3. Score (`outliers`): views divided by the creator's median video of the same kind (Shorts against Shorts),
   leaving out the newest few, which have not finished growing. The median and not the mean, so one old
   viral video does not set the bar. A video is an outlier at 3x and up; `--days` keeps it current.
4. Break down and remix (`outlier-break`, `outlier-remix`): the breakdown names the hook, the hook type, the idea,
   the format and why it worked. `outlier-remix` writes a batch in the shape `idea-loop --file` reads, with his box
   rules printed beside it, so the remix lands on the calendar as a loop chain and `box-check` passes it.

The thinking in step 4 is Claude's, in the thread, on his subscription: no paid model is called.
Instagram joins when the burner account is back: a scan file with `"platform": "instagram"` ingests the same way.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import statistics
import urllib.request
from pathlib import Path

from .edl import EditError

WATCHLIST = Path("library") / "knowledge" / "watchlist.json"
SHARED = Path("/mnt/project-files/outliers")
LOCAL = Path("library") / "outliers"
FRESH = 3           # the newest videos of a channel left out of its baseline: still growing
MIN_ITEMS = 8       # fewer videos than this and a channel has no baseline
OUTLIER = 3.0       # x its creator's median and up
PLATFORMS = ("youtube", "instagram", "tiktok")
KINDS = ("short", "long")
BREAK_FIELDS = ("hook", "hook_type", "idea", "format", "why", "payoff")
UNITS = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9}


# ------------------------------------------------------------------ where things live

def root(base: str | Path = ".") -> Path:
    """The outlier store: STYLEBRAIN_OUTLIERS, else the project's shared folder when there is one, else the repo."""
    if os.environ.get("STYLEBRAIN_OUTLIERS"):
        return Path(os.environ["STYLEBRAIN_OUTLIERS"])
    if SHARED.parent.is_dir():
        return SHARED
    return Path(base) / LOCAL


def load(where: Path) -> dict:
    f = Path(where) / "store.json"
    data = json.loads(f.read_text()) if f.exists() else {}
    data.setdefault("videos", {})
    data.setdefault("channels", {})
    return data


def save(where: Path, data: dict) -> Path:
    where = Path(where)
    where.mkdir(parents=True, exist_ok=True)
    f = where / "store.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.replace(f)
    return f


# ------------------------------------------------------------------ the watch list

def watchlist(base: str | Path = ".") -> list[dict]:
    f = Path(base) / WATCHLIST
    return json.loads(f.read_text()) if f.exists() else []


def _handle(handle: str) -> str:
    h = handle.strip()
    h = re.sub(r"^https?://(www\.)?(youtube\.com|instagram\.com|tiktok\.com)/", "", h).strip("/")
    if re.fullmatch(r"(channel/)?UC[\w-]{22}", h):       # a YouTube channel id: discovery finds these before a handle
        return h if h.startswith("channel/") else "channel/" + h
    return h if h.startswith("@") else "@" + h


def watch_add(base: str | Path, platform: str, handle: str, niche: str = "", why: str = "", name: str = "") -> dict:
    if platform not in PLATFORMS:
        raise EditError(f"platform is one of {', '.join(PLATFORMS)}")
    rows = watchlist(base)
    h = _handle(handle)
    if any(r["platform"] == platform and r["handle"].lower() == h.lower() for r in rows):
        raise EditError(f"{h} on {platform} is already watched")
    row = {"platform": platform, "handle": h, "name": name, "niche": niche, "why": why, "added": dt.date.today().isoformat()}
    rows.append(row)
    f = Path(base) / WATCHLIST
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    return row


def watch_drop(base: str | Path, platform: str, handle: str) -> None:
    rows = watchlist(base)
    h = _handle(handle).lower()
    keep = [r for r in rows if not (r["platform"] == platform and r["handle"].lower() == h)]
    if len(keep) == len(rows):
        raise EditError(f"{handle} on {platform} is not on the watch list")
    (Path(base) / WATCHLIST).write_text(json.dumps(keep, indent=1, ensure_ascii=False) + "\n")


def watch_text(rows: list[dict]) -> str:
    if not rows:
        return "The watch list is empty. Add a creator with `watch-add youtube @handle --niche gym --why \"...\"`."
    out = [f"{len(rows)} creators watched:"]
    for r in rows:
        out.append(f"  {r['platform']:<9} {r['handle']:<24} {r.get('niche') or '-':<12} {r.get('why') or ''}")
    return "\n".join(out)


# ------------------------------------------------------------------ counting

def count(text) -> float:
    """'926 thousand views', '1.2M', '8,412' or a number, as a number. 0 when there is none."""
    if isinstance(text, (int, float)):
        return float(text)
    m = re.search(r"([\d][\d,]*(?:\.\d+)?)\s*(thousand|million|billion|[kmb])?\b", str(text or ""), re.IGNORECASE)
    if not m:
        return 0.0
    return float(m.group(1).replace(",", "")) * UNITS.get((m.group(2) or "").lower(), 1)


def baseline(items: list[dict], fresh: int = FRESH) -> float | None:
    """A channel's usual video: the median of its views, newest `fresh` left out. None when too few to say."""
    settled = [i["views"] for i in items if i.get("pos", 0) >= fresh and i["views"] > 0]
    if len(settled) < MIN_ITEMS - fresh:
        return None
    return statistics.median(settled)


# ------------------------------------------------------------------ ingest

def _key(platform: str, vid: str) -> str:
    return f"{platform}:{vid}"


def _url(platform: str, vid: str, short: bool, handle: str = "") -> str:
    if platform == "youtube":
        return f"https://www.youtube.com/shorts/{vid}" if short else f"https://www.youtube.com/watch?v={vid}"
    if platform == "instagram":
        return f"https://www.instagram.com/reel/{vid}/"
    return f"https://www.tiktok.com/{handle}/video/{vid}"


def _items(ch: dict) -> list[dict]:
    """A scan's items as dicts, whether written out or packed as [id, title, views, pos] rows."""
    out = []
    for n, it in enumerate(ch.get("items") or []):
        if isinstance(it, list):
            it = dict(zip(("id", "title", "views", "pos"), it))
        it = dict(it)
        it["views"] = count(it.get("views"))
        it.setdefault("pos", n)
        out.append(it)
    return out


def ingest(data: dict, scan: dict, today: dt.date | None = None) -> dict:
    """Merge one scan into the store. A scan is {"platform", "at", "channels": [{handle, title, tab, items}]}
    as the scanners write it. Returns {"channels", "videos", "outliers"} counts."""
    today = today or dt.date.today()
    day = (scan.get("at") or today.isoformat())[:10]
    platform = scan.get("platform", "youtube")
    seen = {"channels": 0, "videos": 0, "outliers": 0}
    for ch in scan.get("channels") or []:
        if ch.get("error"):
            continue
        items = _items(ch)
        kind = "long" if ch.get("tab") in ("videos", "long") else "short"
        base = ch["baseline"] if "baseline" in ch else baseline(items)   # a packed scan brings its own (OF.pack)
        ckey = f"{platform}:{ch['handle']}:{kind}"
        data["channels"][ckey] = {"platform": platform, "handle": ch["handle"], "title": ch.get("title") or ch["handle"],
                                  "kind": kind, "baseline": base, "videos": ch.get("videos", len(items)), "scanned": day,
                                  "channel_id": ch.get("channel_id", "")}
        seen["channels"] += 1
        for it in items:
            if not it.get("id"):
                continue
            v = data["videos"].setdefault(_key(platform, it["id"]), {"first_seen": day})
            v.update({"platform": platform, "id": it["id"], "handle": ch["handle"], "channel": ch.get("title") or ch["handle"],
                      "title": it.get("title") or v.get("title", ""), "kind": kind, "pos": it["pos"],
                      "url": _url(platform, it["id"], kind == "short", ch["handle"]), "last_seen": day})
            for k in ("published", "seconds"):
                if it.get(k):
                    v[k] = it[k]
            hist = [h for h in v.get("history", []) if h[0] != day]
            v["history"] = sorted(hist + [[day, it["views"]]])
            v["views"] = it["views"]
            v["baseline"] = base
            v["x"] = round(it["views"] / base, 1) if base else None
            seen["videos"] += 1
            seen["outliers"] += bool(v["x"] and v["x"] >= OUTLIER)
    return seen


def add_details(data: dict, rows: list[dict], platform: str = "youtube") -> int:
    """Publish dates, lengths and descriptions (from the scanner's `dates`) onto videos already in the store."""
    n = 0
    for r in rows:
        v = data["videos"].get(_key(platform, r["id"]))
        if not v:
            continue
        for k in ("published", "seconds", "description", "keywords"):
            if r.get(k):
                v[k] = r[k]
        n += 1
    return n


def merge(data: dict, other: dict) -> int:
    """Fold another store into this one (his Mac's into the shared one, or back): scans, studies and
    breakdowns from both are kept; for one video the newer scan's numbers win. Returns videos touched."""
    n = 0
    for key, theirs in (other.get("videos") or {}).items():
        mine = data["videos"].get(key)
        if not mine:
            data["videos"][key] = theirs
            n += 1
            continue
        hist = {d: views for d, views in mine.get("history", [])} | {d: views for d, views in theirs.get("history", [])}
        newer = theirs if theirs.get("last_seen", "") > mine.get("last_seen", "") else mine
        older = mine if newer is theirs else theirs
        merged = {**older, **newer, "history": sorted([d, views] for d, views in hist.items())}
        firsts = [x["first_seen"] for x in (mine, theirs) if x.get("first_seen")]
        if firsts:
            merged["first_seen"] = min(firsts)
        for k in ("auto", "breakdown", "published", "seconds", "description", "study"):
            if not merged.get(k) and (mine.get(k) or theirs.get(k)):
                merged[k] = mine.get(k) or theirs.get(k)
        if merged != mine:
            data["videos"][key] = merged
            n += 1
    for key, c in (other.get("channels") or {}).items():
        if key not in data["channels"] or c.get("scanned", "") > data["channels"][key].get("scanned", ""):
            data["channels"][key] = c
    data.setdefault("breakdowns", {}).update(other.get("breakdowns") or {})
    return n


# ------------------------------------------------------------------ ranking

def age_days(v: dict, today: dt.date) -> int | None:
    try:
        return (today - dt.date.fromisoformat(v["published"][:10])).days
    except (KeyError, ValueError, TypeError):
        return None


def per_day(v: dict) -> float | None:
    """Views gained a day between its first and last scan, when it was scanned on two days."""
    h = v.get("history") or []
    if len(h) < 2:
        return None
    (d0, n0), (d1, n1) = h[0], h[-1]
    days = (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days
    return round((n1 - n0) / days) if days > 0 else None


def ranked(data: dict, min_x: float = OUTLIER, days: int | None = None, kind: str | None = None, platform: str | None = None,
           handles: set[str] | None = None, today: dt.date | None = None, top: int = 20) -> list[dict]:
    """Outliers, biggest multiple first. `days` keeps those published that recently (an undated one is kept
    only when it sits in its channel's newest 20, the place new videos are)."""
    today = today or dt.date.today()
    out = []
    for key, v in data["videos"].items():
        if not v.get("x") or v["x"] < min_x:
            continue
        if kind and v.get("kind") != kind or platform and v.get("platform") != platform:
            continue
        if handles and v.get("handle", "").lower() not in handles:
            continue
        age = age_days(v, today)
        if days is not None and (age is None and v.get("pos", 99) >= 20 or age is not None and age > days):
            continue
        out.append({**v, "key": key, "age": age, "per_day": per_day(v)})
    out.sort(key=lambda r: -r["x"])
    return out[:top]


def _n(x: float | None) -> str:
    if x is None:
        return "?"
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if x >= size:
            return f"{x / size:.1f}".rstrip("0").rstrip(".") + unit
    return f"{x:.0f}"


def ranked_text(rows: list[dict], data: dict) -> str:
    if not rows:
        return "No outliers in the store for that. Scan first (`outlier-scan --watch`, or the browser script then `outlier-ingest`)."
    out = []
    for r in rows:
        age = f"{r['age']}d ago" if r.get("age") is not None else "undated"
        done = " · broken down" if data.get("breakdowns", {}).get(r["key"]) else ""
        out.append(f"{r['x']:>6.1f}x  {_n(r['views']):>6} vs {_n(r['baseline']):>5}  {age:<10} {r['channel'][:22]:<22} "
                   f"{r['title'][:70]}\n         {r['key']}  {r['url']}{done}")
    return "\n".join(out)


# ------------------------------------------------------------------ breakdown and remix

def video(data: dict, ref: str) -> dict:
    """A stored video by key (youtube:ID), bare id, or URL."""
    m = re.search(r"(?:shorts/|v=|reel/|video/)([\w-]+)", ref)
    vid = m.group(1) if m else ref.split(":")[-1]
    for key, v in data["videos"].items():
        if key == ref or v.get("id") == vid:
            return {**v, "key": key}
    raise EditError(f"{ref} is not in the outlier store; scan its channel first")


def break_card(v: dict, today: dt.date | None = None) -> str:
    """What is known about one outlier, and the questions its breakdown answers."""
    from . import story
    today = today or dt.date.today()
    age = age_days(v, today)
    types = story.classify_hook(v.get("title", ""))
    lines = [f"{v['title']}", f"  {v['channel']} · {v['url']}",
             f"  {_n(v['views'])} views, {v['x']}x the channel's median {v.get('kind')} ({_n(v.get('baseline'))})"
             + (f", published {v['published']} ({age} days ago)" if v.get("published") else "")
             + (f", {v['seconds']} s long" if v.get("seconds") else ""),
             f"  title reads as hook type: {', '.join(types) if types else 'none of the 19'}"]
    if v.get("description"):
        lines.append(f"  description: {v['description'][:200]}")
    if v.get("auto"):
        from . import outlierstudy
        lines.append("  read by script:")
        lines += [f"    {ln}" for ln in outlierstudy.measure_text(v["auto"])]
    bd = v.get("breakdown")
    if bd:
        lines.append("  breakdown:")
        lines += [f"    {k}: {bd[k]}" for k in BREAK_FIELDS if bd.get(k)]
    else:
        lines += ["", "To break it down, watch it (browser pane: its opening line comes from youtube_hooks.js `HR.one(id)`) and save:",
                  f"  outlier-break {v['key']} --hook \"first line said or shown\" --hook-type TYPE --idea \"the premise in one line\"",
                  "    --format \"talking head / challenge / skit / montage ...\" --why \"why it beat the channel's usual\" --payoff \"what the end gives\"",
                  "Then `outlier-remix " + v["key"] + "` for his version."]
    return "\n".join(lines)


def save_breakdown(data: dict, ref: str, fields: dict) -> dict:
    from . import story
    v = video(data, ref)
    got = {k: str(fields[k]).strip() for k in BREAK_FIELDS if fields.get(k)}
    if got.get("hook_type") and got["hook_type"] not in story.HOOK_TYPES:
        raise EditError(f"hook type is one of {', '.join(story.HOOK_TYPES)}")
    if not got:
        raise EditError("give at least one of --hook --hook-type --idea --format --why --payoff")
    stored = data["videos"][v["key"]]
    stored["breakdown"] = {**stored.get("breakdown", {}), **got, "at": dt.date.today().isoformat()}
    data.setdefault("breakdowns", {})[v["key"]] = stored["breakdown"]["at"]
    return stored["breakdown"]


def evidence(v: dict) -> str:
    bd = v.get("breakdown") or {}
    s = (f"EVIDENCE: remix of {v['url']} ({v['channel']}, {_n(v['views'])} views, {v['x']}x their median {v.get('kind')}"
         + (f", published {v['published']}" if v.get("published") else "") + ").")
    if bd.get("why"):
        s += f" Why it worked: {bd['why'].rstrip('.')}."
    return s


def remix_batch(v: dict, n: int = 3, pillar: str = "strength") -> list[dict]:
    """`n` blank remixes of one outlier in the batch shape `idea-loop --file` reads; Claude fills the blanks."""
    bd = v.get("breakdown") or {}
    item = {"title": "", "pillar": pillar, "source": "outlier", "hook": "", "hook_type": bd.get("hook_type", ""),
            "premise": "", "loop1": "", "close": 5, "loop2": "", "rehook": "", "length": "", "shots": [],
            "spin": "", "changed": [], "extra": evidence(v)}
    return [dict(item) for _ in range(n)]


def remix_brief(v: dict) -> str:
    """What a remix keeps, what it swaps, and his rules it has to pass."""
    from . import box, outlierstudy
    bd = v.get("breakdown") or {}
    keep = [f"  {k}: {bd[k]}" for k in ("hook_type", "format", "why", "payoff") if bd.get(k)]
    return "\n".join([
        f"Remix of: {v['title']} ({v['channel']}, {v['x']}x)",
        "Keep what made it work:" if keep else "No breakdown saved yet: run outlier-break first, or the remix copies the surface.",
        *keep,
        "Swap in his: stat maxing (his life as a monster-RPG, levelling every stat in public; lifting is the maxed stat).",
        f"Box rules the remix must pass (`box-check`): {box.BOX_LINE}",
        "  The hook is the twist: never his lift, physique or knowledge first. Loop 1 closes by 6 s.",
        "  Inside his programmed session, fitness only, no coding twist, no machine-writing tells (voice-check).",
        "His own spin (his rule, 16 Dec): fill `spin` (what is his, in a line) and `changed` with at least 3 of "
        + ", ".join(outlierstudy.AXES) + "; one of them the structure or the frame. The same for every creator.",
        "Never copy the video bar for bar, and never share a run of 4 words with its hook or title.",
        "Then: fill the batch, `outlier-remix-check FILE`, `idea-loop --file FILE` (adds it to the calendar as an idea), `box-check ID`.",
    ])


def remix_check(items: list[dict], data: dict | None = None, watched: list[dict] | None = None) -> list[tuple[str, list[str]]]:
    """Problems with a filled remix batch before it touches the calendar: blanks, his box, his rules, and
    whether it is his own (`outlierstudy.spin_check` against the outlier it names; one rule for every creator)."""
    from . import box, outlierstudy
    from . import knowledge as kb
    out = []
    for it in items:
        title = it.get("title") or "(no title)"
        bad = [f"{k} is blank" for k in ("title", "hook", "premise", "loop1", "loop2", "rehook", "length") if not str(it.get(k, "")).strip()]
        if not bad:
            idea = {"hook": it["hook"], "title": it["title"],
                    "note": box.loop_note(it["premise"], it["loop1"], float(it.get("close") or 0), it["loop2"], it["rehook"], it["length"])}
            bad += box.check_idea(idea)
            for b in kb.check_text(f"{it['title']}. {it['hook']}", "idea"):
                bad.append(f"breaks {b['id']}: {b['rule']}")
        if "EVIDENCE:" not in (it.get("extra") or ""):
            bad.append("no EVIDENCE line naming the outlier it remixes")
        else:
            try:
                src = video(data or {"videos": {}}, outlierstudy.check_item_source(it))
            except EditError:
                src = {}       # the outlier is not in this store: the words cannot be compared, the changes still can
            bad += outlierstudy.spin_check(it, src)
        out.append((title, bad))
    return out


# ------------------------------------------------------------------ the scanner (his Mac; YouTube is closed to the cloud)

CLIENT = {"clientName": "WEB", "clientVersion": os.environ.get("STYLEBRAIN_YT_CLIENT", "2.20251210.01.00"), "hl": "en", "gl": "US"}


def _post(path: str, body: dict, timeout: float = 20) -> dict:
    req = urllib.request.Request(f"https://www.youtube.com/youtubei/v1/{path}?prettyPrint=false",
                                 data=json.dumps({"context": {"client": CLIENT}, **body}).encode(),
                                 headers={"content-type": "application/json", "user-agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _walk(o, key: str, out: list | None = None) -> list:
    out = [] if out is None else out
    if isinstance(o, list):
        for x in o:
            _walk(x, key, out)
    elif isinstance(o, dict):
        for k, x in o.items():
            if k == key:
                out.append(x)
            else:
                _walk(x, key, out)
    return out


def _text(t) -> str:
    if not t:
        return ""
    return t.get("simpleText") or t.get("content") or "".join(r.get("text", "") for r in t.get("runs", []))


def grid_items(page: dict, short: bool) -> list[dict]:
    """The videos on one page of a channel tab, in the shape a scan holds (YouTube's own JSON in)."""
    out = []
    if short:
        for v in _walk(page, "shortsLockupViewModel"):
            vid = (((v.get("onTap") or {}).get("innertubeCommand") or {}).get("reelWatchEndpoint") or {}).get("videoId") \
                or (v.get("entityId") or "").replace("shorts-shelf-item-", "")
            acc = v.get("accessibilityText") or ""
            m = re.search(r",\s*([^,]*views?)", acc)
            om = v.get("overlayMetadata") or {}
            out.append({"id": vid, "title": _text(om.get("primaryText")) or acc.split(",")[0],
                        "views": _text(om.get("secondaryText")) or (m.group(1) if m else "")})
    else:
        for v in _walk(page, "videoRenderer"):
            out.append({"id": v.get("videoId"), "title": _text(v.get("title")), "views": _text(v.get("viewCountText")),
                        "age": _text(v.get("publishedTimeText"))})
        for v in _walk(page, "lockupViewModel"):
            md = (v.get("metadata") or {}).get("lockupMetadataViewModel") or {}
            parts = [_text(p.get("text")) for p in _walk(md, "metadataParts") for p in (p if isinstance(p, list) else [p])]
            out.append({"id": v.get("contentId"), "title": _text(md.get("title")),
                        "views": next((p for p in parts if "view" in p), ""), "age": next((p for p in parts if "ago" in p), "")})
    return [o for o in out if o["id"]]


def scan_channel(handle: str, tab: str = "shorts", pages: int = 2, post=_post) -> dict:
    h = _handle(handle)
    res = post("navigation/resolve_url", {"url": f"https://www.youtube.com/{h}/{tab}"})
    be = (res.get("endpoint") or {}).get("browseEndpoint") or {}
    if not be.get("browseId"):
        return {"handle": h, "tab": tab, "error": "no such channel"}
    page = post("browse", {"browseId": be["browseId"], "params": be.get("params")})
    meta = (page.get("metadata") or {}).get("channelMetadataRenderer") or {}
    title = meta.get("title", "")
    vanity = re.search(r"/(@[\w.-]+)", meta.get("vanityChannelUrl") or "")
    subs = re.search(r"([\d.,]+\s*[KMB]?) subscribers?", json.dumps((_walk(page, "pageHeaderViewModel") or [{}])[0]))
    items: list[dict] = []

    def take(p):
        for it in grid_items(p, tab == "shorts"):
            if not any(i["id"] == it["id"] for i in items):
                items.append({**it, "pos": len(items)})
    take(page)
    for _ in range(pages - 1):
        conts = _walk(page, "continuationItemRenderer")
        token = (((conts[0] if conts else {}).get("continuationEndpoint") or {}).get("continuationCommand") or {}).get("token")
        if not token:
            break
        page = post("browse", {"continuation": token})
        take(page)
    more = bool(_walk(page, "continuationItemRenderer"))       # videos older than this scan read
    return {"handle": vanity.group(1) if vanity and h.startswith("channel/") else h, "channel_id": be["browseId"], "title": title,
            "more": more, "subs": count(subs.group(1)) if subs else 0, "description": (meta.get("description") or "")[:400], "tab": tab, "items": items}


def details(ids: list[str], post=_post) -> list[dict]:
    out = []
    for vid in ids:
        p = post("player", {"videoId": vid})
        d, m = p.get("videoDetails") or {}, (p.get("microformat") or {}).get("playerMicroformatRenderer") or {}
        out.append({"id": vid, "title": d.get("title", ""), "views": int(d.get("viewCount") or 0), "seconds": int(d.get("lengthSeconds") or 0),
                    "published": (m.get("publishDate") or "")[:10], "description": (d.get("shortDescription") or "")[:600],
                    "keywords": (d.get("keywords") or [])[:12]})
    return out


def scan(handles: list[str], tab: str = "shorts", pages: int = 2, post=_post) -> dict:
    chans = []
    for h in handles:
        try:
            chans.append(scan_channel(h, tab, pages, post))
        except Exception as err:  # one bad channel never stops the round
            chans.append({"handle": _handle(h), "tab": tab, "error": str(err)})
    return {"platform": "youtube", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "channels": chans}

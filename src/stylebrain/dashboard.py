"""The dashboard: one local page that says what to work on next.

Michael, 29 Nov 2026: "start building the dashboard ... so that I can start seeing what videos I
should start working on." It shows what the editor already knows and keeps no copy of anything:
the content plan, the video records, the footage index and the ledger are read each time a page
loads. Design and order of later pages: `docs/dashboard.md`. His requirements:
`stylebrain know --scope dashboard`.

Pages (first version): Next up (home, with his stat sheet and the repost-due list), the idea
board, work in progress and the calendar. The page data comes from plain functions that tests
call without a server; `serve` puts a small `http.server` on 127.0.0.1 around them. The only
things a page can change are the idea inbox (adding an idea) and his notes to Claude. The
Upload page posts a prepared reel through `publish.py`, only after he presses the button and confirms.
"""

from __future__ import annotations

import datetime as dt
import html
import re
import secrets
import shutil
import threading
import statistics
import http.server
import json
import urllib.parse
from pathlib import Path

from . import analytics, assets, clipindex, content, knowledge as kb, ledger, record as rec, research
from .edl import EditError

PAGES = (("/", "Next up"), ("/ideas", "Idea board"), ("/work", "Work in progress"), ("/calendar", "Calendar"),
         ("/stats", "Stats"), ("/viral", "Going viral"), ("/sounds", "Sounds"), ("/styles", "Sprite styles"),
         ("/upload", "Upload"), ("/resolve", "Resolve"), ("/chat", "Notes to Claude"),
         ("/effects", "Effects"), ("/assets", "Media library"), ("/research", "Research"), ("/analytics", "Analytics"), ("/outliers", "Outliers"),
         ("/inspiration", "Inspiration"))
PLATFORMS = ("instagram", "youtube", "tiktok", "facebook")
COUNTS = ("reach", "views", "likes", "comments", "shares", "saves", "follows")
REPORTS_SHOWN = 6     # trend reports the viral and sounds pages read, newest first
PREVIEW_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
REST_DAYS = 180       # a video is due a repost when it was posted, and last reposted, longer ago than this
REPOST_TOP = 10       # rows the repost list shows
SHOWN = 8             # rows each Next up section shows before "and N more"
REPO = Path(__file__).resolve().parents[2]
HIS = "michael"       # the `source` of an idea he typed in himself; every other source is Claude's
WAITING = ("recorded",)                 # filmed, no cut yet
READY = ("edited", "approved")          # cut, not posted
UPLOAD_BACK = 14      # the upload page lists reels dated from this many days ago onward
TOKEN = secrets.token_urlsafe(16)       # in every form that posts or writes: a page on another site cannot press his button


def rest_days() -> int:
    return int(kb.param("dashboard-repost-tracker", "rest_days", REST_DAYS))


# Page data ----------------------------------------------------------------------------------

def stat_sheet() -> list[dict]:
    """His skills as bars: how far each is toward its target (0 to 1), or locked."""
    from .pixel import SKILLS
    out = []
    for s in SKILLS:
        if s.get("locked"):
            out.append({"label": s["label"], "locked": True})
            continue
        v, t = s["value"], s["target"]
        if s["label"] == "RUNNING":       # a time: lower is better, so the bar is the target over the time
            share = t / v
        else:
            share = v / t
        text = s.get("text") or (f"{v:g} / {t:g} {s['unit']}" if s.get("unit") else "")
        out.append({"label": s["label"], "level": s.get("level", ""), "share": round(min(share, 1.0), 3), "text": text})
    return out


def to_film(plan: content.Plan, today: dt.date) -> list[dict]:
    """Pieces not filmed yet in this week's and next week's plan, soonest film-by date first."""
    monday = content.monday_of(today)
    out = []
    for week in (monday, monday + dt.timedelta(days=7)):
        for place, items in plan.shoot_list(week)["locations"].items():
            out += [{**i, "location": place} for i in items if i["post_on"] >= today.isoformat()]
    return sorted(out, key=lambda i: (i["film_by"], i["post_on"], i["idea"]))


def by_status(plan: content.Plan, statuses: tuple[str, ...]) -> list[dict]:
    rows = [{"idea": i["id"], "title": i["title"], "status": i["status"], "post_on": plan._first_date(i["id"])}
            for i in plan.ideas if i["status"] in statuses]
    return sorted(rows, key=lambda r: (r["post_on"] or "9999", r["idea"]))


def repost_due(led: dict, today: dt.date, rest: int | None = None, top: int = REPOST_TOP) -> list[dict]:
    """His reels that did well and have rested long enough, best first.

    "Say I have a video from 2 years ago that got millions of views and I haven't reposted it in a
    while. We're sitting on free engagement" (Michael, 29 Nov 2026). Ranked by Size (the viral score
    on totals) with Pull beside it; only hits (top fifth of the posts around them) are listed. A
    repost is noted with `repost-done`, which starts the rest again.
    """
    rest = rest_days() if rest is None else rest
    size, pull = ledger.standings(led, "viral"), ledger.standings(led, "pull")
    out = []
    for pid, s in size.items():
        p = led["posts"][pid]
        if (p.get("type") or "reel") != "reel" or not s["hit"] or not p.get("posted"):
            continue
        last = max([p["posted"][:10], *p.get("reposted", [])])
        days = (today - dt.date.fromisoformat(last)).days
        if days < rest:
            continue
        r = p.get("results") or {}
        out.append({"id": pid, "about": (p.get("about") or "").split("\n")[0][:80], "posted": p["posted"][:10],
                    "reposts": len(p.get("reposted", [])), "rested": days, "size": s["pct"],
                    "pull": (pull.get(pid) or {}).get("pct"), "reach": r.get("reach") or r.get("views")})
    return sorted(out, key=lambda r: (-r["size"], -(r["reach"] or 0)))[:top]


def mark_reposted(led: dict, pid: str, when: str | None = None) -> dict:
    if pid not in led["posts"]:
        raise EditError(f"no post {pid!r} in the ledger; the repost list shows each one's id")
    day = content.parse_date(when).isoformat() if when else dt.date.today().isoformat()
    p = led["posts"][pid]
    p["reposted"] = sorted({*p.get("reposted", []), day})
    return p


def _with_viral(base: str | Path, rows: list[dict]) -> list[dict]:
    from . import ideascore
    reads = ideascore.board(base, [r["idea"] for r in rows]) if rows else {}
    return [{**r, "viral": reads.get(r["idea"])} for r in rows]


def next_up(base: str | Path = ".", today: dt.date | None = None) -> dict:
    """Everything the home page shows: what to film, edit, post, read and repost."""
    today = today or dt.date.today()
    plan, records = content.Plan(base), rec.load_all(base)
    index = clipindex.load(base)
    unposted = [{"idea": r["id"], "title": r["id"], "status": (r.get("score") or {}).get("tier") or "no tier", "post_on": None}
                for r in records if not r["posts"]]
    return {"today": today.isoformat(),
            "film": _with_viral(base, to_film(plan, today)),
            "edit": by_status(plan, WAITING),
            "unused_clips": len(clipindex.find(index, unused=True)),
            "post": by_status(plan, READY) + unposted,
            "read": [d for r in records for d in rec.due(r, dt.datetime.combine(today, dt.time(23, 59)))],
            "repost": repost_due(ledger.load(base), today),
            "stats": stat_sheet(),
            "research": [{"name": r["name"], "ago": r["ago"]} for r in research.streams(base)],
            "library": library_counts(base)}


def library_counts(base: str | Path = ".") -> dict:
    """How much there is to work with: effects, and each kind of media asset."""
    from . import songs
    items = assets.load(base)
    return {"effects": len(_arsenal(base=base)), "song": len(songs.load(base)),
            **{k: sum(1 for a in items if a["kind"] == k) for k in assets.KINDS}}


def idea_rows(plan: content.Plan, who: str | None = None, pillar: str | None = None, series: str | None = None,
              intent: str | None = None, held: bool = False) -> list[dict]:
    """The backlog: ideas not made yet, his own first, then the highest score."""
    out = []
    for i in plan.ideas:
        if i["status"] not in ("idea", "planned") or bool(i.get("hold")) != held:
            continue
        mine = i.get("source") == HIS
        lens = plan.intent_of(i)[0]
        if (who == "his" and not mine) or (who == "claude" and mine) or (pillar and i["pillar"] != pillar) \
                or (series and i.get("series") != series) or (intent and lens != intent):
            continue
        out.append({"id": i["id"], "title": i["title"], "hook": i.get("hook"), "pillar": i["pillar"], "format": i["format"],
                    "series": i.get("series"), "intent": lens, "hook_type": i.get("hook_type"), "source": i.get("source"),
                    "his": mine, "score": i.get("score"), "added": i.get("added"), "hold": i.get("hold"),
                    "post_on": plan._first_date(i["id"])})
    return sorted(out, key=lambda r: (not r["his"], -(r["score"] or 0), r["post_on"] or "9999", r["id"]))


def inbox_path(base: str | Path = ".") -> Path:
    return content.root(base) / "idea-inbox.json"


def inbox(base: str | Path = ".") -> list[dict]:
    """Ideas he typed on the board that the plan has not taken in yet."""
    p = inbox_path(base)
    return json.loads(p.read_text()) if p.exists() else []


def add_idea(base: str | Path, title: str, pillar: str, hook: str = "") -> dict:
    """An idea he typed on the board, through the word check, into the idea inbox.

    The page never writes `plan.json`: other work writes that file, and on a computer whose plan
    is a copy of the live one a write there would be lost at the next refresh. The inbox is a JSON
    list in the shape `idea-import` reads; `idea-inbox --import` moves it into the plan.
    """
    title, hook = " ".join(title.split()), " ".join(hook.split())
    if not title:
        raise EditError("an idea needs a title")
    if pillar not in (content.Plan(base).settings.get("pillars") or content.PILLARS):
        raise EditError(f"no pillar named {pillar!r}")
    breaks = kb.check_text(title + "\n" + hook, "idea")
    if breaks:
        raise EditError("not added, it breaks a rule of his: " + kb.format_breaks(breaks))
    idea = {"title": title, "pillar": pillar, "hook": hook or None, "source": HIS, "added": dt.date.today().isoformat()}
    items = inbox(base) + [idea]
    inbox_path(base).parent.mkdir(parents=True, exist_ok=True)
    inbox_path(base).write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n")
    return idea


def import_inbox(base: str | Path = ".") -> list[dict]:
    """Move the inbox into the plan (each idea gets its id there) and empty it."""
    items = inbox(base)
    if not items:
        return []
    plan = content.Plan(base)
    made = plan.import_ideas([{k: v for k, v in i.items() if k != "added" and v is not None} for i in items], source=HIS)
    plan.save()
    inbox_path(base).write_text("[]\n")
    return made


def stage(record: dict) -> str:
    if not record["posts"]:
        return "exported"
    return "readings in" if all(rec.best_reading(p) for p in record["posts"]) else "posted"


def work(base: str | Path = ".", today: dt.date | None = None) -> dict:
    """Every video on its way: ideas past filming, the video records, and footage nothing has used."""
    plan, records, index = content.Plan(base), rec.load_all(base), clipindex.load(base)
    now = dt.datetime.combine(today or dt.date.today(), dt.time(23, 59))
    videos = [{"id": r["id"], "stage": stage(r), "intent": r.get("intent"), "tier": (r.get("score") or {}).get("tier"),
               "his": (r.get("verdict") or {}).get("tier"), "made": r.get("made"), "needs": rec.missing(r),
               "owed": [f"{d['platform']} at {d['age']}" for d in rec.due(r, now)]} for r in records]
    shoots: dict[str, list[dict]] = {}
    for c in clipindex.find(index, unused=True):
        shoots.setdefault(c.get("shoot") or "no shoot day", []).append(c)
    return {"ideas": by_status(plan, WAITING + READY), "videos": sorted(videos, key=lambda v: v["made"] or "", reverse=True),
            "footage": [{"shoot": k, "clips": len(v), "seconds": round(sum(c.get("seconds") or 0 for c in v)),
                         "lifts": sorted({c["lift"] for c in v if c.get("lift")}), "talking": sum(bool((c.get("speech") or {}).get("talks")) for c in v)}
                        for k, v in sorted(shoots.items(), reverse=True)],
            "indexed": len(index["clips"])}


# Stats ---------------------------------------------------------------------------------------

def home(base: str | Path = ".") -> Path:
    """The dashboard's own folder: account numbers he gives and preview pictures. Not committed."""
    return Path(base) / "library" / "dashboard"


def accounts(base: str | Path = ".") -> dict:
    p = home(base) / "accounts.json"
    return json.loads(p.read_text()) if p.exists() else {}


def set_account(base: str | Path, platform: str, followers: int, when: str | None = None) -> dict:
    """His follower count on one platform, kept with its date so the page can show how it moved."""
    if platform not in PLATFORMS:
        raise EditError(f"platform is one of {', '.join(PLATFORMS)}")
    if followers < 0:
        raise EditError("followers is a count")
    day = content.parse_date(when).isoformat() if when else dt.date.today().isoformat()
    acc = accounts(base)
    rows = [r for r in acc.get(platform, []) if r["date"] != day] + [{"date": day, "followers": int(followers)}]
    acc[platform] = sorted(rows, key=lambda r: r["date"])
    home(base).mkdir(parents=True, exist_ok=True)
    (home(base) / "accounts.json").write_text(json.dumps(acc, indent=1) + "\n")
    return acc


def _posts(base: str | Path) -> list[dict]:
    """Every post with numbers, from the ledger (his imported results) and the video records."""
    out, seen = [], set()
    for pid, p in ledger.load(base)["posts"].items():
        if p.get("results") and p.get("posted") and (p.get("type") or "reel") == "reel":
            out.append({"id": pid, "platform": p.get("platform") or "instagram", "posted": p["posted"][:10],
                        "about": (p.get("about") or "").split("\n")[0][:70], "results": p["results"]})
            seen.add(pid)
    for r in rec.load_all(base):
        for p in r["posts"]:
            got = rec.best_reading(p)
            key = p.get("shortcode") or p["url"]
            if got and key not in seen and not p.get("trial"):
                out.append({"id": key, "platform": p["platform"], "posted": p["posted"][:10], "about": r["id"], "results": got[1]})
    return out


def _sum(posts: list[dict]) -> dict:
    return {k: sum(p["results"].get(k) or 0 for p in posts) for k in COUNTS}


def stats(base: str | Path = ".", today: dt.date | None = None) -> dict:
    """The official numbers per platform with our measures beside them.

    "on the same page with the official Instagram, YouTube, Facebook stats, we have our stats that
    we're looking at too, like virality" (Michael, 29 Nov 2026)."""
    today = today or dt.date.today()
    posts, acc, led = _posts(base), accounts(base), ledger.load(base)
    size, pull = ledger.standings(led, "viral"), ledger.standings(led, "pull")
    cut30, cut60 = (today - dt.timedelta(days=30)).isoformat(), (today - dt.timedelta(days=60)).isoformat()
    platforms = []
    for name in PLATFORMS:
        mine = [p for p in posts if p["platform"] == name]
        months: dict[str, list[dict]] = {}
        for p in mine:
            months.setdefault(p["posted"][:7], []).append(p)
        rates = [1000.0 * (p["results"].get("follows") or 0) / p["results"]["reach"] for p in mine if p["results"].get("reach")]
        hits = [p for p in mine if (size.get(p["id"]) or {}).get("hit")]
        ranked = sorted((p for p in mine if p["id"] in size), key=lambda p: (-size[p["id"]]["pct"], -(p["results"].get("reach") or 0)))
        platforms.append({
            "name": name, "posts": len(mine), "followers": acc.get(name, []), "totals": _sum(mine),
            "last30": {"posts": sum(p["posted"] >= cut30 for p in mine), **_sum([p for p in mine if p["posted"] >= cut30])},
            "prev30": {"posts": sum(cut60 <= p["posted"] < cut30 for p in mine), **_sum([p for p in mine if cut60 <= p["posted"] < cut30])},
            "months": [{"month": m, "posts": len(v), **_sum(v), "hits": sum(bool((size.get(p["id"]) or {}).get("hit")) for p in v)}
                       for m, v in sorted(months.items(), reverse=True)],
            "hits": len(hits), "ranked": len(ranked),
            "follows_per_1000": round(statistics.median(rates), 2) if rates else None,
            "top": [{"id": p["id"], "about": p["about"], "posted": p["posted"], "reach": p["results"].get("reach") or p["results"].get("views"),
                     "follows": p["results"].get("follows"), "size": size[p["id"]]["pct"], "pull": (pull.get(p["id"]) or {}).get("pct")}
                    for p in ranked[:10]]})
    tiers: dict[str, int] = {}
    for r in rec.load_all(base):
        t = (r.get("score") or {}).get("tier")
        if t:
            tiers[t] = tiers.get(t, 0) + 1
    goal = kb.param("goal-300k", "followers")
    return {"today": today.isoformat(), "platforms": platforms, "tiers": dict(sorted(tiers.items())), "goal": goal}


# Trend reports: going viral and sounds -----------------------------------------------------------

def trends_root(base: str | Path = ".") -> Path:
    """Where the burner account's trend reports are read from (`docs/trend-scout.md`). Not committed."""
    return Path(base) / "library" / "trends"


def read_report(text: str, name: str = "") -> dict:
    """One trend report in parts: its title, each `## ` section's bullets, and the reels it noted."""
    title, sections, table, here = name, {}, [], None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# ") and title == name:
            title = line[2:].strip()
        elif line.startswith("## "):
            here = line[3:].split("(")[0].strip().lower()
            sections[here] = []
        elif line.startswith("|") and here is not None:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                table.append(cells)
        elif here is not None and line:
            if re.match(r"(-|\*|\d+\.)\s+", line):
                sections[here].append(re.sub(r"^(-|\*|\d+\.)\s+", "", line))
            elif sections[here]:
                sections[here][-1] += " " + line       # a bullet carried over a line break
            else:
                sections[here].append(line)
    reels = []
    if table:
        head = [h.lower() for h in table[0]]
        for row in table[1:]:
            cell = dict(zip(head, row))
            numbers = next((v for k, v in cell.items() if "views" in k or "likes" in k), "")
            reels.append({"link": cell.get("link", ""), "creator": cell.get("creator", ""), "numbers": numbers,
                          "hook": cell.get("hook", ""), "format": cell.get("format", ""), "audio": cell.get("audio", ""),
                          "why": cell.get("why", "")})
    m = re.search(r"\d{4}-\d{2}-\d{2}", name) or re.search(r"\d{4}-\d{2}-\d{2}", title)
    return {"name": name, "title": title, "date": m.group(0) if m else None, "sections": sections, "reels": reels}


def reports(base: str | Path = ".", limit: int = REPORTS_SHOWN) -> list[dict]:
    files = sorted(trends_root(base).glob("*.md"), key=lambda p: p.name, reverse=True)[:limit]
    return [read_report(p.read_text(encoding="utf-8"), p.stem) for p in files]


def _reach_number(text: str) -> float:
    """"11.7M views" or "141K / 267 / 5K" as a number to sort by (the first one in the cell)."""
    m = re.search(r"([\d.,]+)\s*([KkMm])?", text or "")
    if not m or not re.search(r"\d", m.group(1)):
        return 0.0
    return float(m.group(1).replace(",", "")) * {"k": 1e3, "m": 1e6}.get((m.group(2) or "").lower(), 1.0)


def viral(base: str | Path = ".") -> dict:
    """What is moving with creators near his niche: the latest reports and every reel they noted, biggest first."""
    reps = reports(base)
    reels = [{**r, "seen": rep["date"]} for rep in reps for r in rep["reels"]]
    return {"reports": [{"title": r["title"], "date": r["date"],
                         "parts": [(k, r["sections"][k]) for k in ("what's moving", "hooks worth stealing", "jokes and formats")
                                   if r["sections"].get(k)]} for r in reps],
            "reels": sorted(reels, key=lambda r: -_reach_number(r["numbers"]))}


def sounds(base: str | Path = ".") -> dict:
    """Sounds heard on reels that are moving, and the songs already in his library."""
    from . import songs
    reps = reports(base)
    heard = [{"date": r["date"], "notes": r["sections"]["audio"]} for r in reps if r["sections"].get("audio")]
    on_reels = [{"audio": x["audio"], "creator": x["creator"], "numbers": x["numbers"], "link": x["link"], "hook": x["hook"], "seen": r["date"]}
                for r in reps for x in r["reels"] if x["audio"] and "not noted" not in x["audio"].lower()]
    library = [{"id": s["id"], "title": s.get("title") or s["id"], "artist": s.get("artist") or "", "tags": s.get("tags") or [],
                "energy": s.get("energy"), "used": len(s.get("used") or [])} for s in songs.load(base)]
    return {"heard": heard, "on_reels": sorted(on_reels, key=lambda r: -_reach_number(r["numbers"])), "library": library}


# Sprite styles -------------------------------------------------------------------------------

STORY_STYLES = {
    "overworld": ("Overworld (2D, DS-era)", "Top-down tile maps, small four-direction people, a typing dialogue box, area signs and pop-ups."),
    "pocket": ("Pocket (3D, 3DS-era)", "Smooth big-headed models, two-tone light and small painted textures."),
    "ps2": ("PS2 cutscene (low-poly 3D)", "Low-poly models with wobble, scanlines and a vignette, like a 2001 console cutscene."),
}


def story_style(scene: dict) -> str:
    return "overworld" if scene.get("engine") == "overworld" else "pocket" if scene.get("look") == "pocket" else "ps2"


def previews(base: str | Path = ".") -> list[str]:
    folder = home(base) / "previews"
    return sorted(p.name for p in folder.glob("*") if p.suffix.lower() in PREVIEW_TYPES) if folder.is_dir() else []


def styles(base: str | Path = ".", repo: str | Path | None = None) -> dict:
    """The looks the AI story videos are drawn in, the stories made in each, and the pixel palettes.

    Scenes are committed files, so they are read from the repository this code is in as well as the
    working folder: the dashboard can run from a newer checkout than the folder it is started in."""
    from .pixel import PALETTES
    scenes: dict[str, list[dict]] = {k: [] for k in STORY_STYLES}
    found: dict[str, Path] = {}
    for folder in (Path(repo or REPO) / "library" / "ps2", Path(base) / "library" / "ps2"):
        for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            found.setdefault(p.stem, p)
    for _, p in sorted(found.items()):
        try:
            scene = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        scenes[story_style(scene)].append({"file": p.stem, "title": scene.get("title") or p.stem, "seconds": scene.get("duration"),
                                           "accent": scene.get("accent")})
    pics = previews(base)
    return {"story": [{"key": k, "name": n, "about": about, "scenes": scenes[k], "previews": [x for x in pics if x.lower().startswith(k)]}
                      for k, (n, about) in STORY_STYLES.items()],
            "palettes": [{"name": n, "colours": [c[k] for k in ("frame", "frame2", "fill", "text", "accent", "dark")]} for n, c in PALETTES.items()],
            "other_previews": [x for x in pics if not any(x.lower().startswith(k) for k in STORY_STYLES)]}


# Pages --------------------------------------------------------------------------------------

e = html.escape

# Upload everywhere ---------------------------------------------------------------------------

def posted_path(base: str | Path = ".") -> Path:
    return home(base) / "posted.json"


def posted_log(base: str | Path = ".") -> list[dict]:
    """Every upload made from this page: post, platform, link, when.

    The plan on this computer can be a copy that a refresh replaces, so the plan alone cannot be
    trusted to remember what went out. This list is, and nothing in it is ever posted twice."""
    p = posted_path(base)
    return json.loads(p.read_text()) if p.exists() else []


def _sent(base: str | Path, post: dict) -> dict:
    sent = {x["platform"]: x.get("url") for x in posted_log(base) if x["post"] == post["id"]}
    return sent | dict(post.get("urls") or {})


def uploads(base: str | Path = ".", today: dt.date | None = None) -> list[dict]:
    """Reels on the calendar with somewhere still to go, and where each one stands per platform."""
    from . import publish as pub
    today = today or dt.date.today()
    plan = content.Plan(base)
    rows = []
    for post in sorted(plan.posts, key=lambda p: (p["date"], p["id"])):
        if post["format"] != "reel" or post["status"] == "dropped" or post["date"] < (today - dt.timedelta(days=UPLOAD_BACK)).isoformat():
            continue
        sent = _sent(base, post)
        folder = post.get("crosspost")
        prepared = bool(folder) and Path(folder, "crosspost.json").exists()
        states, video = {}, None
        for p in [x for x in post["platforms"] if x in pub.SHORT_FORM]:
            if p in sent:
                states[p] = {"state": "posted", "url": sent[p]}
                continue
            if post["status"] == "proposed":
                states[p] = {"state": "not approved"}
                continue
            paste = Path(folder, f"{p}.txt") if prepared else None
            if not paste or not paste.exists():
                states[p] = {"state": "not prepared"}
                continue
            text = pub.read_paste(paste)
            video = video or text.get("video")
            try:
                pub.load_account(p, base)
            except EditError:
                states[p] = {"state": "not connected"}
                continue
            problems = pub.recheck(p, text, text.get("video"))
            states[p] = {"state": "needs fixes", "problems": problems} if problems else {"state": "ready"}
        if not states or all(x["state"] == "posted" for x in states.values()) and post["date"] < today.isoformat():
            continue
        rows.append({"post": post["id"], "date": post["date"], "title": plan.idea(post["idea"])["title"], "video": video,
                     "platforms": states, "ready": [p for p, x in states.items() if x["state"] == "ready"]})
    return rows


def upload(base: str | Path, post_id: str, *, dry_run: bool = False) -> dict:
    """Post one prepared reel to every platform it has not gone to yet. Only ever called from his click.

    Returns the poster's report with its lines. Each platform that takes the video is written to the
    posted list at once, so a second press, or a refreshed plan, cannot send it again."""
    from . import publish as pub
    plan = content.Plan(base)
    post = plan.post(post_id)
    sent = _sent(base, post)
    targets = [p for p in post["platforms"] if p in pub.SHORT_FORM and p not in sent]
    if not targets:
        raise EditError(f"{post_id} has already gone everywhere it was planned for")
    lines: list[str] = []

    def log(line: str) -> None:
        lines.append(line.strip())

    report = pub.publish(plan, post_id, only=targets, dry_run=dry_run, base=base, log=log)
    if not dry_run:
        made = [{"post": post_id, "platform": p, "url": x.get("url"), "when": report["when"]}
                for p, x in report["results"].items() if "id" in x]
        if made:
            posted_path(base).parent.mkdir(parents=True, exist_ok=True)
            posted_path(base).write_text(json.dumps(posted_log(base) + made, indent=1) + "\n")
    return report | {"lines": lines}


# Resolve view --------------------------------------------------------------------------------

def _clock(frames: int, fps: float) -> str:
    sec = frames / fps if fps else 0
    return f"{int(sec // 60)}:{sec % 60:04.1f}"


def resolve_view(base: str | Path = ".", connect=None) -> dict:
    """What is open in Resolve right now (when it runs on this computer) and the edits the editor holds."""
    from . import store as st
    live: dict = {}
    try:
        if connect is None:
            from .resolve_builder import connect as _connect
            connect = lambda: _connect(lock=False)   # the dashboard only looks, so it needs no edit lock  # noqa: E731
        resolve = connect()
        project = resolve.GetProjectManager().GetCurrentProject()
        if project is None:
            live = {"problem": "Resolve is running with no project open."}
        else:
            t = project.GetCurrentTimeline()
            names = [project.GetTimelineByIndex(i).GetName() for i in range(1, int(project.GetTimelineCount() or 0) + 1)]
            live = {"project": project.GetName(), "timeline": t.GetName() if t else None, "page": resolve.GetCurrentPage(),
                    "timelines": names, "markers": len(t.GetMarkers() or {}) if t else 0}
    except EditError as err:
        live = {"problem": "Resolve is not installed on this computer, so there is nothing open to show. The edits below are still read."
                if "not found" in str(err) else str(err)}
    except Exception as err:                # Resolve closing mid-read must not take the page down
        live = {"problem": f"Resolve did not answer ({type(err).__name__})"}
    root = Path(base) / st.ROOT
    now = st.current_project(root)
    edits = []
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        s = st.Store(d.name, root)
        if not s.exists():
            continue
        edit, log = s.load(), s.log()
        head = next(v for v in log if v["head"])
        edits.append({"project": d.name, "current": d.name == now, "version": head["version"], "versions": len(log),
                      "changed": head["time"], "last": head["message"], "length": _clock(edit.duration, edit.fps),
                      "pieces": len(edit.segments), "clips": len(edit.sources()), "overlays": len(edit.overlays),
                      "sounds": len(edit.sounds), "music": bool(edit.music), "look": Path(edit.look).stem if edit.look else edit.finish,
                      "history": [v for v in reversed(log)][:5]})
    edits = [x for x in edits if x["current"]] + sorted([x for x in edits if not x["current"]], key=lambda x: x["changed"], reverse=True)
    return {"live": live, "edits": edits}


# Notes to Claude -----------------------------------------------------------------------------

def notes_path(base: str | Path = ".") -> Path:
    return home(base) / "notes.json"


def replies_path(base: str | Path = ".") -> Path:
    return home(base) / "replies.json"


def notes(base: str | Path = ".") -> list[dict]:
    """His notes, oldest first, each with Claude's answer when there is one.

    Two files so neither side overwrites the other: the page writes only `notes.json`, Claude writes
    only `replies.json` (`stylebrain note-reply`)."""
    p, r = notes_path(base), replies_path(base)
    replies = json.loads(r.read_text()) if r.exists() else {}
    return [n | {"reply": replies.get(n["id"])} for n in (json.loads(p.read_text()) if p.exists() else [])]


def add_note(base: str | Path, text: str, now: dt.datetime | None = None) -> dict:
    text = text.strip()
    if not text:
        raise EditError("the note is empty")
    now = now or dt.datetime.now()
    p = notes_path(base)
    items = json.loads(p.read_text()) if p.exists() else []
    note = {"id": f"n{max([int(x['id'][1:]) for x in items], default=0) + 1}", "at": now.isoformat(timespec="minutes"), "text": text}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(items + [note], indent=1, ensure_ascii=False) + "\n")
    return note


def reply_note(base: str | Path, note_id: str, text: str, now: dt.datetime | None = None) -> dict:
    if note_id not in {n["id"] for n in notes(base)}:
        raise EditError(f"no note {note_id!r}")
    r = replies_path(base)
    replies = json.loads(r.read_text()) if r.exists() else {}
    replies[note_id] = {"text": text.strip(), "at": (now or dt.datetime.now()).isoformat(timespec="minutes")}
    r.parent.mkdir(parents=True, exist_ok=True)
    r.write_text(json.dumps(replies, indent=1, ensure_ascii=False) + "\n")
    return replies[note_id]

# The effects library ---------------------------------------------------------------------------

EFFECT_KINDS = {"text": "Text entrances", "caption": "Caption styles", "graphic": "Graphics", "transition": "Transitions",
                "cut": "Cuts", "pairing": "Sound pairings", "light": "Light, lens and film", "look": "Colour grades", "move": "Keyframed moves", "vfx": "VFX", "audio": "Sound tools",
                "saved": "Saved effects"}


def _arsenal(repo: str | Path | None = None, base: str | Path = ".") -> list[dict]:
    """Every arsenal entry and saved effect, read from the repository this code is in and the working folder."""
    from . import arsenal
    entries, seen = [], set()
    for folder in (Path(repo or REPO) / "library" / "arsenal", Path(base) / "library" / "arsenal"):
        try:
            found = arsenal.load(folder) if folder.is_dir() else []
        except (EditError, ValueError):
            found = []
        for x in found:
            if x["id"] not in seen:
                seen.add(x["id"])
                entries.append(x)
    for folder in (Path(repo or REPO) / "library" / "effects", Path(base) / "library" / "effects"):
        for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            try:
                x = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if p.stem not in seen:
                seen.add(p.stem)
                entries.append({"id": p.stem, "kind": "saved", "name": p.stem.replace("-", " "), "about": x.get("about", ""), "beats": [],
                                "energy": None, "creators": [], "template": x.get("template"), "how": [f"stylebrain effect-place {p.stem} --at TIME"],
                                "reference": x.get("reference", "")})
    return entries


def effect_uses(base: str | Path = ".", entries: list[dict] | None = None) -> dict[str, list[dict]]:
    """Which videos used each effect: the use log (`asset-use`), and what the video records' recipes placed."""
    entries = entries if entries is not None else _arsenal(base=base)
    by_kind = {}
    for x in entries:         # "transition --kind slice" in a recipe's steps is the arsenal entry that says so in its `how`
        for how in x.get("how") or []:
            m = re.search(r"transition\b.*--kind\s+([\w-]+)", how)
            if m:
                by_kind.setdefault(m.group(1), x["id"])
    out: dict[str, list[dict]] = {}
    merged = {v["id"]: x["id"] for x in entries for v in x.get("variants") or []}   # old ids of merged entries

    def note(fx: str, video: str, date: str | None, how: str, at=None) -> None:
        fx = merged.get(fx, fx)
        rows = out.setdefault(fx, [])
        if not any(r["video"] == video and r["how"] == how and r["at"] == at for r in rows):
            rows.append({"video": video, "date": date or "", "how": how, "at": at})

    for u in assets.uses(base):
        if u.get("kind") == "effect":
            note(u["id"], u["video"], u["date"], u.get("how", ""), u.get("at"))
    for r in rec.load_all(base):
        recipe = r.get("recipe") or {}
        video, made = assets.slug(str(recipe.get("project") or r["id"])), r.get("made")
        for fx in recipe.get("effects") or []:
            note(str(fx.get("id") or "").split("@")[0], video, made, "placed on the timeline", fx.get("at"))
        for step in recipe.get("steps") or []:
            words = [str(w) for w in step]
            if len(words) > 1 and words[0] == "effect-place":
                note(words[1], video, made, "placed on the timeline")
            elif words and words[0] == "transition" and "--kind" in words[:-1]:
                kind = words[words.index("--kind") + 1]
                note(by_kind.get(kind, f"fx:{kind}-transition"), video, made, "over a cut")
    return {k: sorted(v, key=lambda r: r["date"], reverse=True) for k, v in out.items() if k}


def effects_view(base: str | Path = ".", repo: str | Path | None = None, kind: str = "", q: str = "", used: bool = False) -> dict:
    """The effects library: what exists, by kind, and what past videos used."""
    entries = _arsenal(repo, base)
    uses = effect_uses(base, entries)
    known = {x["id"] for x in entries}
    pics, clips = effect_pictures(base), effect_clips(base)
    words = [w for w in q.lower().split() if w]
    rows = []
    for x in entries:
        hay = " ".join([x["id"], x["name"], x.get("about", ""), x.get("style") or "", " ".join(x.get("beats") or []),
                        " ".join(x.get("creators") or []), " ".join(x.get("looks") or []), str(x.get("template") or "")]).lower()
        mine = uses.get(x["id"], [])
        if (kind and x["kind"] != kind) or (used and not mine) or not all(w in hay for w in words):
            continue
        rows.append({"id": x["id"], "kind": x["kind"], "name": x["name"], "about": x.get("about", ""), "beats": x.get("beats") or [],
                     "energy": x.get("energy"), "creators": x.get("creators") or [], "looks": x.get("looks") or [], "style": x.get("style"),
                     "template": x.get("template"), "how": x.get("how") or ([f"stylebrain effect-place {x['id']} --at TIME"] if x.get("template") else []),
                     "sfx": [s.get("tag") for s in x.get("sfx") or [] if s.get("tag")], "uses": mine, "picture": x["id"] in pics, "clip": _clip_for(x, clips)})
    rows.sort(key=lambda r: (not r["uses"], -(len(r["uses"])), list(EFFECT_KINDS).index(r["kind"]) if r["kind"] in EFFECT_KINDS else 99, r["name"].lower()))
    counts: dict[str, int] = {}
    for x in entries:
        counts[x["kind"]] = counts.get(x["kind"], 0) + 1
    videos: dict[str, dict] = {}
    names = {x["id"]: x["name"] for x in entries}
    for fx, us in uses.items():
        for u in us:
            v = videos.setdefault(u["video"], {"video": u["video"], "date": u["date"], "used": []})
            v["date"] = max(v["date"], u["date"])
            v["used"].append({"id": fx, "name": names.get(fx, fx.removeprefix("fx:").replace("-", " ")), "how": u["how"], "at": u["at"],
                              "in_library": fx in known})
    for v in videos.values():
        v["used"].sort(key=lambda u: (u["at"] is None, u["at"] or 0.0, u["name"]))
    return {"total": len(entries), "counts": counts, "used": sum(1 for x in entries if uses.get(x["id"])), "rows": rows,
            "videos": sorted(videos.values(), key=lambda v: v["date"], reverse=True), "kind": kind, "q": q, "only_used": used}


def _clip_for(x: dict, clips: set[str]) -> str | None:
    """The moving preview an effect plays: its own, or for a sound pairing the clip of the effect it places."""
    if x["id"] in clips:
        return x["id"]
    for how in x.get("how") or []:
        m = re.search(r"effect-place\s+([\w-]+)", how)
        if m and m.group(1) in clips:
            return m.group(1)
    return None


def effect_pictures(base: str | Path = ".") -> set[str]:
    """Effects that have a preview picture on this computer (`stylebrain effect-previews` draws them)."""
    folder = home(base) / "effects"
    return {p.stem for p in folder.glob("*.jpg")} if folder.is_dir() else set()


def draw_effect_previews(base: str | Path = ".", repo: str | Path | None = None, only_missing: bool = True,
                         width: int = 270, height: int = 480, log=print) -> int:
    """A small picture of every arsenal graphic at the moment it is fullest, for the effects page. Needs playwright."""
    from .render import _SEEK, _browser
    from .templates import build
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise EditError("drawing previews needs playwright; run `uv sync --all-extras`") from None
    folder = home(base) / "effects"
    folder.mkdir(parents=True, exist_ok=True)
    todo = [x for x in _arsenal(repo, base) if x.get("template") and x["kind"] != "saved" and not (only_missing and (folder / f"{x['id']}.jpg").exists())]
    made = 0
    with sync_playwright() as p:
        browser = _browser(p)
        page_ = browser.new_page(viewport={"width": 540, "height": 960})
        for x in todo:
            try:
                params = {**x.get("params", {})}
                if x["template"] != "html":
                    params.update(width=540, height=960)
                doc, duration = build(x["template"], params)
                page_.set_content(doc, wait_until="load")
                page_.evaluate("document.fonts.ready")
                peak = duration * (0.3 if x["kind"] == "transition" else 0.62) * 1000.0
                for k in range(1, 11):         # walked there in steps: typed text and counters build on the frames before
                    page_.evaluate(_SEEK, peak * k / 10)
                page_.add_style_tag(content="html{background:linear-gradient(160deg,#3a4658,#1c2230)!important}")
                page_.screenshot(path=str(folder / f"{x['id']}.jpg"), type="jpeg", quality=70, scale="css",
                                 clip={"x": 0, "y": 0, "width": 540, "height": 960})
                made += 1
            except Exception as err:      # one entry that will not draw must not stop the rest
                log(f"  {x['id']}: {type(err).__name__}: {str(err)[:120]}")
        browser.close()
    return made


# Moving previews: each effect as a small looping clip over example footage ---------------------------

CLIP_SIZE = (270, 480)
CLIP_FPS = 12
CLIP_MAX = 4.0        # seconds of an effect a preview shows at most
def _blank_png() -> bytes:
    """A see-through 1 by 1 picture: the frames of a preview where the effect is not on screen."""
    import struct
    import zlib
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00")) + chunk(b"IEND", b""))


_BLANK_PNG = _blank_png()


def effect_clips(base: str | Path = ".") -> set[str]:
    """Effects that have a moving preview on this computer (`stylebrain effect-previews --clips` renders them)."""
    folder = home(base) / "effects"
    return {p.stem for p in folder.glob("*.mp4")} if folder.is_dir() else set()


def example_footage(base: str | Path = ".") -> tuple[Path, Path]:
    """The two example clips the previews play over (`library/dashboard/example-a.mp4`, `example-b.mp4`: any two
    vertical clips of a few seconds). Where one is missing a plain moving test picture stands in, so previews still render."""
    from .media import run
    out = []
    for name, src in (("example-a.mp4", "testsrc2=s=540x960:r=24:d=6"), ("example-b.mp4", "smptehdbars=s=540x960:r=24:d=6")):
        p = home(base) / name
        if not p.exists():
            p = home(base) / "effects" / f"_stand-in-{name}"
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)])
        out.append(p.resolve())
    return out[0], out[1]


def _small(src: Path, out: Path, start: float = 0.0, length: float = CLIP_MAX) -> None:
    """Any clip as a small silent preview file, and a still of its middle beside it when none is there."""
    from .media import run
    w, h = CLIP_SIZE
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(src), "-an", "-vf",
         f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={CLIP_FPS}", "-c:v", "libx264", "-crf", "29", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)])
    still = out.with_suffix(".jpg")
    if not still.exists():
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{length * 0.5:.3f}", "-i", str(out), "-frames:v", "1", "-q:v", "5", str(still)])


def _overlay_clip(x: dict, page_, a: Path, b: Path, out: Path) -> None:
    """A template's graphic drawn frame by frame over the example footage; one with a cut point changes shot on it."""
    import subprocess
    from .render import _SEEK
    from .templates import build
    params = {**x.get("params", {})}
    if x["template"] != "html":
        params.update(width=540, height=960)
    doc, duration = build(x["template"], params)
    shown = min(float(duration), CLIP_MAX)
    cut = x.get("cut_at", 0.5 if x["kind"] == "transition" else None)
    lead, tail = (0.6, 0.9) if cut is not None else (0.0, 0.5)       # a transition gets a moment of each shot around it
    w, h = CLIP_SIZE
    inputs = ["-stream_loop", "-1", "-i", str(a)]
    back = f"[0:v]scale={w}:{h},fps={CLIP_FPS}[bg]"
    if cut is not None:
        inputs += ["-stream_loop", "-1", "-i", str(b)]
        back = (f"[0:v]scale={w}:{h},fps={CLIP_FPS}[a];[1:v]scale={w}:{h},fps={CLIP_FPS}[b];"
                f"[a][b]overlay=enable='gte(t,{lead + float(cut) * duration:.3f})'[bg]")
    n_in = 2 if cut is not None else 1
    total = round((lead + shown + tail) * CLIP_FPS) / CLIP_FPS       # looped footage never ends by itself, so the length is set here
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *inputs, "-f", "image2pipe", "-framerate", str(CLIP_FPS), "-c:v", "png", "-i", "-",
                           "-filter_complex", f"{back};[{n_in}:v]scale={w}:{h}[fx];[bg][fx]overlay=format=auto:eof_action=pass", "-an", "-t", f"{total:.3f}",
                           "-c:v", "libx264", "-crf", "29", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
                          stdin=subprocess.PIPE, stderr=open(out.with_suffix(".log"), "wb"))
    try:
        page_.set_content(doc, wait_until="load")
        page_.evaluate("document.fonts.ready")
        for k in range(round((lead + shown + tail) * CLIP_FPS)):
            t = k / CLIP_FPS - lead
            if t < 0 or (cut is not None and t > shown):
                ff.stdin.write(_BLANK_PNG)
                continue
            page_.evaluate(_SEEK, min(t, shown) * 1000.0)
            ff.stdin.write(page_.screenshot(omit_background=True, type="png"))
        ff.stdin.close()
    except BrokenPipeError:
        pass
    try:
        code = ff.wait(timeout=60)
    except subprocess.TimeoutExpired:
        ff.kill()
        raise EditError("ffmpeg did not finish the preview")
    if code != 0 or not out.exists():
        said = out.with_suffix(".log").read_text(errors="replace").strip()[-200:]
        out.with_suffix(".log").unlink(missing_ok=True)
        raise EditError(f"ffmpeg could not make the preview: {said}")
    out.with_suffix(".log").unlink(missing_ok=True)


def _transition_clip(how: str, a: Path, b: Path, out: Path, tmp: Path) -> None:
    """A baked transition (`transition --kind K`) made for real on a cut from one example shot to the other."""
    from . import transitions
    from .media import run
    words = how.split()
    kind = words[words.index("--kind") + 1]
    frames = int(words[words.index("--frames") + 1]) if "--frames" in words else 6
    direction = -1 if "--direction" in words and words[words.index("--direction") + 1] in ("left", "up", "-1") else 1
    whip = {}
    if "--direction" in words and words[words.index("--direction") + 1] in ("up", "down"):
        whip["axis"] = "y"
    for flag in ("distance", "smear"):
        if f"--{flag}" in words:
            whip[flag] = float(words[words.index(f"--{flag}") + 1])
    fps, lead = 24.0, 1.0
    parts = [tmp / "pre.mp4", tmp / "out.mp4", tmp / "in.mp4", tmp / "post.mp4"]
    cut = ["-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-an", "-r", "24"]
    run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-t", f"{lead}", "-i", str(a), *cut, str(parts[0])])
    transitions.bake(str(a), 0.5 + lead, frames, parts[1], fps, kind, True, direction, whip=whip or None)
    transitions.bake(str(b), 1.0, frames, parts[2], fps, kind, False, direction, whip=whip or None)
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{1.0 + frames / fps:.3f}", "-t", "1.2", "-i", str(b), *cut, str(parts[3])])
    joined = tmp / "joined.mp4"
    run(["ffmpeg", "-v", "error", "-y", *[v for p in parts for v in ("-i", str(p))], "-filter_complex",
         "".join(f"[{k}:v]scale=540:960,setsar=1,fps=24[v{k}];" for k in range(4)) + "[v0][v1][v2][v3]concat=n=4:v=1[v]", "-map", "[v]", *cut, str(joined)])
    _small(joined, out, 0.0, lead + 2 * frames / fps + 1.2)


_ON_A_CLIP = re.compile(r"^(?:uv run )?stylebrain ([\w-]+) (?:\S+ )*?(?:CLIP|PHOTO)\b.*--out \S+|"
                        r"^(?:uv run )?stylebrain ([\w-]+) .*--out \S+.*\b(?:CLIP|PHOTO)\b")
_STANDS_FOR = {"{at}": "1.0", "A": "1.0", "S": "1.0", "{end}": "2.8", "B": "2.8", "E": "2.8", "T": "1.6", "{beats}": "1.0,1.8,2.6"}


def _command_clip(how: str, a: Path, out: Path, tmp: Path, b: Path | None = None) -> None:
    """An effect that is one command on a clip (`stylebrain dream CLIP --out OUT ...`), run for real on the example shot."""
    import shlex
    from .cli import main
    from .media import run
    how = re.sub(r"\{(beat|impact) times\}", "1.0,1.8,2.6", how.split("  (")[0].split(" (")[0])
    words = shlex.split(how)
    words = words[words.index("stylebrain") + 1:]
    made = tmp / "made.mp4"
    photo = tmp / "photo.png"
    args, k = [], 0
    while k < len(words):
        w = words[k]
        if w == "--out":
            args += ["--out", str(made)]
            k += 2
            continue
        if w == "PHOTO":
            run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(a), "-frames:v", "1", str(photo)])
        args.append(str(a) if w == "CLIP" else str(photo) if w == "PHOTO" else str(b or a) if w == "NEXT"
                    else _STANDS_FOR.get(w, w))
        k += 1
    import contextlib
    import io
    import os
    here = os.getcwd()
    os.chdir(tmp)                         # anything the command writes beside itself stays in the scratch folder
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            main(args)
    except SystemExit as stop:
        raise EditError(f"the command stopped ({stop.code})") from None
    finally:
        os.chdir(here)
    if not made.exists():
        raise EditError("the command wrote no file")
    _small(made, out, 0.3, 3.4)


def draw_effect_clips(base: str | Path = ".", repo: str | Path | None = None, only_missing: bool = True, only: set[str] | None = None,
                      log=print) -> dict:
    """A small looping clip of every effect over the example footage, for the Effects page to play on hover.

    Graphics are drawn from their templates, baked transitions and one-command effects are made for real on the
    example shots. Each is rendered once and kept (`library/dashboard/effects/ID.mp4`); `only_missing=False` redraws."""
    import tempfile
    folder = (home(base) / "effects").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    a, b = example_footage(base)
    todo = [x for x in _arsenal(repo, base) if x["kind"] != "saved" and (only is None or x["id"] in only)
            and not (only_missing and (folder / f"{x['id']}.mp4").exists())]
    drawn = [x for x in todo if x.get("template")]
    baked = [x for x in todo if not x.get("template") and re.search(r"stylebrain transition\b.*--kind\s+\w+", (x.get("how") or [""])[0])]
    commands = [x for x in todo if not x.get("template") and _ON_A_CLIP.match((x.get("how") or [""])[0])]
    made, failed = 0, []

    def attempt(x: dict, job) -> None:
        nonlocal made
        out = folder / f"{x['id']}.mp4"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                job(out, Path(tmp))
            if not out.with_suffix(".jpg").exists():
                from .media import run
                run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", str(out), "-frames:v", "1", str(out.with_suffix(".jpg"))])
            made += 1
        except Exception as err:      # one effect that will not render must not stop the rest
            out.unlink(missing_ok=True)
            failed.append(x["id"])
            log(f"  {x['id']}: {type(err).__name__}: {str(err)[:160]}")

    if drawn:
        from .render import _browser
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise EditError("drawing previews needs playwright; run `uv sync --all-extras`") from None
        with sync_playwright() as p:
            browser = _browser(p)
            page_ = browser.new_page(viewport={"width": 540, "height": 960}, device_scale_factor=0.5)
            for x in drawn:
                attempt(x, lambda out, tmp, x=x: _overlay_clip(x, page_, a, b, out))
            browser.close()
    for x in baked:
        attempt(x, lambda out, tmp, x=x: _transition_clip(x["how"][0], a, b, out, tmp))
    for x in commands:
        attempt(x, lambda out, tmp, x=x: _command_clip(x["how"][0], a, out, tmp, b))
    return {"made": made, "failed": failed, "skipped": len(todo) - len(drawn) - len(baked) - len(commands)}


# The media library ----------------------------------------------------------------------------

ASSET_KINDS = {"still": "Stills", "broll": "B-roll", "background": "Backgrounds", "sound": "Sounds", "song": "Songs"}


def assets_view(base: str | Path = ".", kind: str = "", type_: str = "", q: str = "", unused: bool = False) -> dict:
    """The media asset library as the page shows it: counts, the assets that fit, songs, and what each video used."""
    from . import songs
    log = assets.uses(base)
    song_rows = []
    for s in songs.load(base):
        mine = sorted((u for u in log if u["id"] == s["id"]), key=lambda u: u["date"], reverse=True)
        last = mine[0]["date"] if mine else (s.get("last_used") or "")[:10] or None
        song_rows.append({"id": s["id"], "kind": "song", "type": s.get("source") or "link", "title": s.get("title") or s["id"],
                          "artist": s.get("artist") or "", "tags": s.get("tags") or [], "people": [], "url": s.get("url") or "",
                          "energy": s.get("energy"), "uses": mine, "count": max(len(mine), s.get("uses") or 0), "last_used": last,
                          "seconds": s.get("seconds"), "file": None, "thumb": False, "on": [], "note": s.get("found") or ""})
    words = [w for w in q.lower().split() if w]
    if words or unused:
        song_rows = [s for s in song_rows if all(w in f'{s["id"]} {s["title"]} {s["artist"]} {" ".join(s["tags"])}'.lower() for w in words)
                     and not (unused and s["count"])]
    everything = assets.load(base)
    counts = {k: sum(1 for a in everything if a["kind"] == k) for k in assets.KINDS}
    counts["song"] = len(songs.load(base))
    rows = [] if kind == "song" else assets.find(q, kind=kind or None, type=type_ or None, unused=unused, base=base)
    for a in rows:
        a["thumb"] = assets.thumb_of(a, base) is not None
        a["here"] = assets.file_of(a, base) is not None
        a["clip"] = assets.clip_of(a, base) is not None
        a["count"] = len(a["uses"])
    rows.sort(key=lambda a: (list(ASSET_KINDS).index(a["kind"]), a["type"], a["title"].lower()))
    return {"counts": counts, "total": len(everything), "types": assets.types(base), "rows": rows,
            "songs": song_rows if kind in ("", "song") else [], "videos": assets.videos(base), "kind": kind, "type": type_, "q": q,
            "unused": unused, "problems": assets.check(base), "computer": assets.computer()}


def asset_file(base: str | Path, asset_id: str, thumb: bool) -> Path | None:
    """The picture or the file of an asset by id: only something the index names, inside the library folder."""
    try:
        a = assets.get(urllib.parse.unquote(asset_id), base)
    except EditError:
        return None
    return assets.thumb_of(a, base) if thumb else assets.file_of(a, base)


def asset_clip(base: str | Path, asset_id: str) -> Path | None:
    try:
        return assets.clip_of(assets.get(urllib.parse.unquote(asset_id), base), base)
    except EditError:
        return None


# Research ------------------------------------------------------------------------------------

def research_view(base: str | Path = ".", repo: str | Path | None = None, today: dt.date | None = None) -> dict:
    """When each research stream last ran, its latest runs, and what research says about each video."""
    return {"streams": research.streams(base, repo), "videos": research.by_video(content.Plan(base), base, repo, today),
            "scout": next((r for r in research.runs(base, repo) if r["stream"] == "burner"), None)}


# The game look: sprites and fonts ---------------------------------------------------------------

SPRITE_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/firered-leafgreen/{n}.png"
ITEM_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/{name}.png"
MASCOTS = {"/": 25, "/ideas": 54, "/work": 66, "/calendar": 251, "/stats": 68, "/viral": 78, "/sounds": 39, "/styles": 235,
           "/upload": 18, "/resolve": 137, "/chat": 52, "/effects": 132, "/assets": 115, "/research": 164, "/analytics": 65, "/outliers": 63, "/inspiration": 196}
PARTY = (68, 78, 9, 94, 142, 149, 6, 130)          # one partner beside each line of the stat sheet, in order
ITEMS = ("poke-ball", "great-ball", "ultra-ball", "master-ball", "tm-normal", "town-map", "vs-seeker", "fame-checker", "pokedex")
FONTS = {"PixelifySans.ttf", "PressStart2P.ttf"}


def sprites_dir(base: str | Path = ".") -> Path:
    """Where the game's sprites are kept on this computer. Not committed: they are downloaded for his own use."""
    return home(base) / "sprites"


def fetch_sprites(base: str | Path = ".", get=None) -> int:
    """Download any sprite the pages use that is not here yet. Quiet when offline: the pages work without them."""
    import urllib.request
    folder = sprites_dir(base)
    wanted = {f"{n}.png": SPRITE_URL.format(n=n) for n in {*MASCOTS.values(), *PARTY}}
    wanted.update({f"{name}.png": ITEM_URL.format(name=name) for name in ITEMS})
    made = 0
    for name, url in sorted(wanted.items()):
        if (folder / name).exists():
            continue
        try:
            data = get(url) if get else urllib.request.urlopen(url, timeout=15).read()      # noqa: S310
        except Exception:
            continue
        if data[:4] == b"\x89PNG":
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
            made += 1
    return made


def byte_range(header: str | None, size: int) -> tuple[int, int]:
    """The first and last byte a request asks for ("bytes=100-", "bytes=0-499"); the whole file when it asks for none."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or size <= 0 or not (m.group(1) or m.group(2)):
        return 0, max(size - 1, 0)
    if not m.group(1):                       # the last N bytes
        return max(size - int(m.group(2)), 0), size - 1
    first = min(int(m.group(1)), size - 1)
    return first, min(int(m.group(2)), size - 1) if m.group(2) else size - 1


def static_file(base: str | Path, path: str) -> tuple[str, Path] | None:
    """A picture, sprite, font or asset a page asks for: (content type, file), or None. Nothing outside the named folders."""
    path = path.split("?")[0]
    kind, _, name = path.strip("/").partition("/")
    name = urllib.parse.unquote(name)
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    if kind == "sprite" and re.fullmatch(r"[a-z0-9-]+\.png", name):
        p = sprites_dir(base) / name
    elif kind == "font" and name in FONTS:
        p = Path(__file__).parent / "fonts" / name
    elif kind == "fx" and re.fullmatch(r"[\w:.-]+\.(jpg|mp4)", name) and not name.startswith("_"):
        p = home(base) / "effects" / name
    elif kind == "clip":
        p = asset_clip(base, name)
        if p is None:
            return None
    elif kind in ("thumb", "file"):
        p = asset_file(base, name, kind == "thumb")
        if p is None:
            return None
    else:
        return None
    if not p.is_file():
        return None
    ext = p.suffix.lower()
    ctype = {**PREVIEW_TYPES, ".gif": "image/gif", ".ttf": "font/ttf", ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
             ".m4v": "video/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}.get(ext, "application/octet-stream")
    return ctype, p


CSS = """
@font-face{font-family:Pixelify;src:url(/font/PixelifySans.ttf)}@font-face{font-family:Press;src:url(/font/PressStart2P.ttf)}
:root{--bg:#f8f8f0;--card:#fff;--line:#d0d8e0;--ink:#404850;--dim:#78808c;--hi:#d03830;--warn:#c87800;--frame:#506880;--frame2:#a8d0e8;
--sky:#b8dce8;--grass:#88c070;--hp:#48c868;--blue:#3068b0}
*{box-sizing:border-box}img.px{image-rendering:pixelated}
body{margin:0;font:17px/1.4 Pixelify,system-ui,Segoe UI,sans-serif;color:var(--ink);background:var(--sky);
background-image:linear-gradient(rgba(255,255,255,.35) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.35) 2px,transparent 2px);background-size:32px 32px}
nav{display:flex;flex-wrap:wrap;align-items:center;gap:2px;padding:8px 18px;position:sticky;top:0;z-index:5;
background:linear-gradient(#e85040,#c02820);border-bottom:4px solid #701810;box-shadow:0 4px 0 rgba(64,72,80,.25)}
nav a{color:#fff;text-decoration:none;padding:4px 10px;border-radius:6px;border:2px solid transparent;text-shadow:1px 1px 0 #701810;white-space:nowrap}
nav a:hover{border-color:#f8b0a0}nav a.on{color:var(--ink);background:#fff;border-color:#701810;text-shadow:none;font-weight:700}
nav a.on::before{content:"\\25B6";font-size:11px;margin-right:6px;color:var(--hi)}
nav b{display:flex;align-items:center;gap:8px;margin-right:12px;font:11px Press,monospace;color:#fff;text-shadow:2px 2px 0 #701810;letter-spacing:.04em}
nav b img{width:30px;height:30px}
main{padding:20px;max-width:1320px;margin:auto}
.top{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin-bottom:6px}.top img{width:96px;height:96px;margin:-18px 0 -10px;animation:hop 1.6s steps(2) infinite}
@keyframes hop{50%{transform:translateY(-4px)}}
h1{font:18px/1.5 Press,monospace;margin:0 0 6px;color:var(--ink);text-shadow:2px 2px 0 #fff}
h2{font:10px/1.6 Press,monospace;letter-spacing:.04em;text-transform:uppercase;color:var(--blue);margin:0 0 10px}
p.dim{margin:0 0 14px;color:#506070}
.grid{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}@media(max-width:900px){.grid{grid-template-columns:1fr}}
button.ghost{background:#fff;color:var(--ink);border:2px solid var(--frame)}
.feed{height:calc(100vh - 150px);min-height:560px;overflow-y:auto;scroll-snap-type:y mandatory;border-radius:10px;scroll-behavior:smooth}
.reel{scroll-snap-align:start;min-height:100%;display:grid;grid-template-columns:minmax(240px,340px) 1fr;gap:18px;align-items:start;margin-bottom:16px}
.reel .phone{position:sticky;top:0;aspect-ratio:9/16;max-height:calc(100vh - 190px);background:#202838;border-radius:18px;overflow:hidden;border:3px solid var(--frame);cursor:pointer}
.reel .phone img,.reel .phone iframe{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border:0}
.reel .phone .go{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font:10px Press,monospace;color:#fff;background:rgba(32,40,56,.8);padding:10px 12px;border-radius:8px}
.reel .phone .mult{position:absolute;left:10px;top:10px;font:14px Press,monospace;color:#fff;background:var(--hi);padding:7px 9px;border-radius:8px;z-index:2}
.reel .facts{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px;margin:10px 0}
.reel .facts div{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:6px 8px}.reel .facts b{display:block;font-size:17px}
.beat{border-left:4px solid var(--frame2);padding:2px 0 2px 10px;margin:8px 0}.beat h3{margin:0 0 2px;font-size:13px}
.beat .ln{display:grid;grid-template-columns:44px 1fr;gap:6px;font-size:14px}.beat .ln span{color:var(--dim);font-variant-numeric:tabular-nums}
.reel textarea{width:100%;min-height:74px;font:inherit;padding:8px;border:2px solid var(--frame2);border-radius:8px;box-sizing:border-box}
@media (max-width:760px){.reel{grid-template-columns:1fr}.reel .phone{position:relative;max-height:70vh}}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin:4px 0 10px;font-size:13px}
.legend i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px;vertical-align:-1px}
.chart text{font-family:inherit}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
.tiles .card{margin:0}.tiles b{display:block;font-size:26px;line-height:1.2}
.card{background:var(--card);border:3px solid var(--frame);border-radius:10px;box-shadow:inset 0 0 0 3px var(--frame2),4px 4px 0 rgba(64,72,80,.22);padding:16px 18px;margin-bottom:16px;overflow-wrap:anywhere}
.n{float:right;color:#fff;background:var(--hi);border-radius:4px;padding:1px 8px;font:10px/1.8 Press,monospace}.n::before{content:"Lv"}.n.z{background:var(--line);color:var(--dim)}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:6px 8px;border-top:2px dotted var(--line);vertical-align:top}th{color:var(--dim);font-weight:500;font-size:13px;border-top:0}
.dim{color:var(--dim)}.small{font-size:14px}.empty{color:var(--dim);font-style:italic}
.tag{display:inline-block;font-size:12px;border:2px solid var(--line);border-radius:4px;padding:0 6px;color:var(--dim);white-space:nowrap;background:#fff}
.tag.his{color:#fff;background:var(--hp);border-color:#288848}.warn{color:var(--warn)}.tag.bad{color:#fff;background:var(--warn);border-color:#905800}
.bar{height:12px;background:#506058;border:2px solid #404850;border-radius:6px;overflow:hidden;margin:3px 0 10px}.bar i{display:block;height:100%;background:var(--hp);box-shadow:inset 0 -3px 0 rgba(0,0,0,.18)}
.bar i.mid{background:#f0c830}.bar i.low{background:#e85038}
.sk{display:flex;justify-content:space-between;align-items:center;font-size:14px;letter-spacing:.04em}.lock{opacity:.45}
.mon{display:flex;gap:8px;align-items:center}.mon>img{width:48px;height:48px;flex:none;margin:-6px 0}.mon>div{flex:1;min-width:0}
form.f{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}input,select,button,textarea{font:inherit;background:#fff;color:var(--ink);border:2px solid var(--frame);border-radius:6px;padding:5px 10px}
input[type=text],input[type=search]{flex:1;min-width:200px}button{background:var(--hi);color:#fff;border-color:#701810;font-weight:700;cursor:pointer;box-shadow:0 3px 0 #701810}
button:active{transform:translateY(2px);box-shadow:0 1px 0 #701810}button.quiet{background:#e8eef2;color:var(--ink);border-color:var(--frame);box-shadow:0 3px 0 var(--frame)}
code{background:#eef2f4;padding:1px 4px;border-radius:3px;font-size:13px;font-family:ui-monospace,Consolas,monospace}
.btns form{display:inline-block;margin:0 4px 4px 0}td a,p a,.card a{color:var(--blue)}a.tag{color:var(--dim);text-decoration:none}
.card.go{border-color:var(--hi)}.note{border-top:2px dotted var(--line);padding:10px 0}.reply{margin:8px 0 0 18px;padding-left:10px;border-left:3px solid var(--hp)}
.msg{padding:10px 14px;border-radius:8px;margin-bottom:12px;background:#fff;border:3px solid var(--warn)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.chip{text-decoration:none;color:var(--ink)!important;background:#fff;border:2px solid var(--frame);border-radius:14px;padding:1px 12px;font-size:15px}
.chip.on{background:var(--blue);color:#fff!important;border-color:#184078}.chip small{opacity:.7}
.tiles{margin-bottom:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.tile{background:#fff;border:2px solid var(--frame);border-radius:8px;padding:10px 12px;box-shadow:3px 3px 0 rgba(64,72,80,.18);overflow-wrap:anywhere}
.tile.used{border-color:#288848;box-shadow:inset 0 0 0 2px #b8e8c0,3px 3px 0 rgba(64,72,80,.18)}
.tile h3{margin:0 0 2px;font-size:17px}.tile .pic{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:5px;border:2px solid var(--line);background:#283040;margin-bottom:8px}
.tile .pic.tall{aspect-ratio:9/16;max-height:320px;object-fit:contain;background:#2a3344}.tile .pic.none{display:flex;align-items:center;justify-content:center;color:#a8b8c8;font:10px Press,monospace;text-align:center}
.pv{position:relative;cursor:pointer}.pv video{position:absolute;inset:0;width:100%;height:100%;margin:0}.pv.on img{visibility:hidden}
.pv span{position:absolute;left:8px;bottom:16px;font:8px Press,monospace;color:#fff;background:rgba(32,40,56,.75);padding:4px 6px;border-radius:4px}.pv.on span{display:none}
.tile ul{margin:6px 0 0;padding-left:16px;font-size:14px}.pips{color:var(--hi);letter-spacing:2px;font-size:11px}
.cal{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}
.cal .day{background:var(--card);border:3px solid var(--frame);border-radius:10px;box-shadow:inset 0 0 0 3px var(--frame2);padding:8px;min-height:120px;overflow-wrap:anywhere}
.cal .day.past{opacity:.55}.cal .day.now{border-color:var(--hi)}.cal .d{font:9px/1.8 Press,monospace;color:var(--dim);margin-bottom:6px}
.cal .post{display:block;text-decoration:none;color:var(--ink)!important;background:var(--bg);border:2px solid var(--line);border-radius:8px;padding:6px 8px;margin-bottom:6px}
.cal .post:hover{border-color:var(--hi)}.cal .post b{display:block;font-size:14px;line-height:1.25;margin:4px 0 2px}.cal .post .small{font-size:12px}
.cal .story{border-top:2px dotted var(--line);padding-top:4px;font-size:12px}
@media (max-width:900px){.cal{grid-template-columns:1fr 1fr}}
.ty{display:inline-block;font:9px/1.9 Press,monospace;color:#fff;border-radius:4px;padding:0 6px;text-transform:uppercase;text-shadow:1px 1px 0 rgba(0,0,0,.3);white-space:nowrap}
.ty.text,.ty.still{background:#f08030}.ty.caption,.ty.sound{background:#f85888}.ty.graphic,.ty.broll{background:#78c850}.ty.transition,.ty.background{background:#6890f0}
.ty.none{background:#98a0a8}.ty.cut{background:#c03028}.ty.pairing,.ty.song{background:#a040a0}.ty.saved{background:#b8a038}.ty.burner{background:#f85888}.ty.growth{background:#78c850}.ty.technique{background:#6890f0}.ty.effects{background:#f08030}
"""


def _sprite(name, cls: str = "px", alt: str = "") -> str:
    """A sprite by dex number or item name. It takes itself off the page when the picture is not on this computer."""
    return f'<img class="{cls}" src="/sprite/{name}.png" alt="{e(alt)}" onerror="this.remove()">'


def page(title: str, here: str, body: str) -> str:
    nav = "".join(f'<a href="{u}"{" class=on" if u == here else ""}>{e(n)}</a>' for u, n in PAGES)
    mascot = _sprite(MASCOTS[here]) if here in MASCOTS else ""
    if mascot and "<h1>" in body:        # the page's partner sits beside its heading
        head, _, rest = body.partition("</h1>")
        more = ""
        if rest.startswith("<p"):
            more, _, rest = rest.partition("</p>")
            more += "</p>"
        body = f'<div class="top"><div>{head}</h1>{more}</div>{mascot}</div>{rest}'
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(title)} · Style Brain</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{CSS}</style></head>'
            f'<body><nav><b>{_sprite("poke-ball")}STAT MAXING</b>{nav}</nav><main>{body}</main></body></html>')


def _count(n: int) -> str:
    return f'<span class="n{"" if n else " z"}">{n}</span>'


def _section(title: str, rows: list[str], empty: str, head: str = "", total: int | None = None,
             limit: int | None = SHOWN, foot: str = "") -> str:
    total = len(rows) if total is None else total
    shown = rows if limit is None else rows[:limit]
    more = f'<div class="dim small">and {len(rows) - len(shown)} more</div>' if len(rows) > len(shown) else ""
    inner = f'<table>{head}{"".join(shown)}</table>{more}' if rows else f'<div class="empty">{empty}</div>'
    return f'<div class="card">{_count(total)}<h2>{e(title)}</h2>{inner}{foot}</div>'


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{round(v * 100)}"


def _day(iso: str | None) -> str:
    return dt.date.fromisoformat(iso).strftime("%a %d %b") if iso else "-"


def home_page(d: dict) -> str:
    film = [f'<tr><td class="dim small">film by {_day(i["film_by"])}</td><td><a href="/idea?id={e(i["idea"])}">{e(i["title"])}</a>{" " + _viral(i["viral"]) if (i.get("viral") or {}).get("times") is not None else ""}</td>'
            f'<td class="dim small">{e(i["location"])}<br>posts {_day(i["post_on"])}</td></tr>' for i in d["film"]]
    edit = [f'<tr><td>{e(i["title"])}</td><td class="dim small">posts {_day(i["post_on"])}</td></tr>' for i in d["edit"]]
    post = [f'<tr><td>{e(i["title"])}</td><td class="dim small">{e(i["status"])}</td></tr>' for i in d["post"]]
    read = [f'<tr><td>{e(r["id"])}</td><td class="dim small">{e(r["platform"])} at {e(r["age"])}</td></tr>' for r in d["read"]]
    repost = [f'<tr><td>{e(r["about"]) or e(r["id"])}<div class="dim small">{e(r["id"])} · posted {_day(r["posted"])}'
              f'{" · reposted " + str(r["reposts"]) + "x" if r["reposts"] else ""}</div></td>'
              f'<td>{r["reach"]:,.0f}</td><td>{_pct(r["size"])}</td><td class="dim">{_pct(r["pull"])}</td></tr>' for r in d["repost"]]
    clips = (f'<div class="dim small" style="margin-top:8px">{d["unused_clips"]} clips no video has used yet, see '
             f'<a href="/work" style="color:var(--hi)">work in progress</a>.</div>') if d["unused_clips"] else ""
    stats = "".join(
        f'<div class="mon lock">{_sprite(PARTY[k % len(PARTY)])}<div><div class="sk"><span>{e(s["label"])}</span><span>LOCKED</span></div><div class="bar"></div></div></div>'
        if s.get("locked") else
        f'<div class="mon">{_sprite(PARTY[k % len(PARTY)])}<div><div class="sk"><span>{e(s["label"])}</span><span>{e(s["level"])}</span></div>'
        f'<div class="dim small">{e(s["text"])}</div>'
        f'<div class="bar"><i class="{"low" if s["share"] < 0.2 else "mid" if s["share"] < 0.5 else ""}" style="width:{s["share"] * 100:.0f}%"></i></div></div></div>'
        for k, s in enumerate(d["stats"]))
    left = (_section("Film", film, "Nothing to film in this week's or next week's plan. `stylebrain plan-week` proposes one.")
            + _section("Edit", edit, "No filmed idea is waiting for a cut. Mark one filmed with `stylebrain idea-set ID --status recorded`.", foot=clips)
            + _section("Post", post, "No finished video is waiting. After an export, `stylebrain record-add RECIPE` puts it here.")
            + _section("Read", read, "No readings owed. A posted video shows here at 24 hours, 72 hours and 7 days.")
            + _section("Repost", repost, "No old hit has rested long enough, or no results are imported yet (`stylebrain ledger-import EXPORT.csv`).",
                       head='<tr><th>Reel</th><th>Reach</th><th>Size</th><th>Pull</th></tr>', limit=None))
    ran = "".join(f'<tr><td class="small">{e(r["name"])}</td><td class="small" style="text-align:right">{e(r["ago"] or "no run yet")}</td></tr>'
                  for r in d.get("research") or [])
    lib = d.get("library") or {}
    bag = "".join(f'<tr><td class="small"><a href="{u}">{e(n)}</a></td><td class="small" style="text-align:right">{c}</td></tr>' for u, n, c in (
        ("/effects", "Effects to work with", lib.get("effects", 0)), ("/assets?kind=still", "Stills", lib.get("still", 0)),
        ("/assets?kind=broll", "B-roll clips", lib.get("broll", 0)), ("/assets?kind=background", "Background videos", lib.get("background", 0)),
        ("/assets?kind=sound", "Sounds", lib.get("sound", 0)), ("/assets?kind=song", "Songs", lib.get("song", 0))))
    right = (f'<div class="card"><h2>Stat sheet</h2>{stats}</div>'
             f'<div class="card"><h2>Research last ran</h2><table>{ran}</table><div class="small" style="margin-top:6px"><a href="/research">What it found</a></div></div>'
             f'<div class="card"><h2>Bag</h2><table>{bag}</table></div>')
    return page("Next up", "/", f'<h1>Next up</h1><p class="dim">{_day(d["today"])}. Top to bottom is the order to work in.</p>'
                                f'<div class="grid"><div>{left}</div><div>{right}</div></div>')


def ideas_page(plan: content.Plan, q: dict, message: str = "") -> str:
    pick = {k: (q.get(k) or [""])[0] for k in ("who", "pillar", "series", "intent", "held")}
    rows = idea_rows(plan, pick["who"] or None, pick["pillar"] or None, pick["series"] or None, pick["intent"] or None, bool(pick["held"]))
    all_rows = idea_rows(plan) + idea_rows(plan, held=True)

    def options(key: str, values, labels: dict | None = None) -> str:
        opts = "".join(f'<option value="{e(v)}"{" selected" if pick[key] == v else ""}>{e((labels or {}).get(v, v))}</option>' for v in values)
        return f'<select name="{key}" onchange="this.form.submit()"><option value="">{key}: all</option>{opts}</select>'

    filters = (f'<form class="f" method="get">{options("who", ("his", "claude"), {"his": "yours", "claude": "Claude’s"})}'
               f'{options("pillar", sorted({r["pillar"] for r in all_rows}))}'
               f'{options("series", sorted({r["series"] for r in all_rows if r["series"]}))}'
               f'{options("intent", sorted({r["intent"] for r in all_rows if r["intent"]}))}'
               f'{options("held", ("1",), {"1": "on hold"})}</form>')
    pillars = "".join(f'<option value="{e(p)}">{e(p)}</option>' for p in plan.settings.get("pillars") or content.PILLARS)
    adder = (f'<form class="f" method="post" action="/ideas"><input type="text" name="title" placeholder="New idea" required>'
             f'<input type="text" name="hook" placeholder="Hook or first line (optional)"><select name="pillar">{pillars}</select>'
             f'<button>Add idea</button></form>')
    body = "".join(
        f'<tr><td><span class="tag{" his" if r["his"] else ""}">{"yours" if r["his"] else "Claude · " + e(r["source"] or "")}</span></td>'
        f'<td><a href="/idea?id={e(r["id"])}">{e(r["title"])}</a>'
        + (f'<div class="warn small">on hold: {e(r["hold"])}</div>' if r["hold"] else "") + "</td>"
        f'<td class="small">{e(r["pillar"])}<br><span class="dim">{e(r["series"] or "")}</span></td>'
        f'<td class="small">{e(r["intent"] or "-")}<br><span class="dim">{e(r["hook_type"] or "")}</span></td>'
        f'<td class="small dim">{_day(r["post_on"]) if r["post_on"] else "not dated"}<br>{e(r["id"])}</td></tr>' for r in rows)
    table = (f'<table><tr><th>From</th><th>Idea</th><th>Pillar · series</th><th>Intent · hook</th><th>On calendar</th></tr>{body}</table>'
             if rows else '<div class="empty">No ideas match. `stylebrain idea-import FILE` loads a batch.</div>')
    msg = f'<div class="msg">{e(message)}</div>' if message else ""
    new = "".join(f'<tr><td><span class="tag his">yours · new</span></td><td>{e(i["title"])}<div class="dim small">{e(i.get("hook") or "")}</div></td>'
                  f'<td class="small">{e(i["pillar"])}</td><td class="small dim">added {_day(i.get("added"))}</td></tr>' for i in reversed(inbox(plan.path.parents[2])))
    if new:
        msg += f'<div class="card"><h2>Just added by you</h2><table>{new}</table></div>'
    return page("Idea board", "/ideas", f'<h1>Idea board</h1><p class="dim">{len(rows)} ideas shown. Yours come first.</p>'
                                        f'{msg}<div class="card"><h2>Add one</h2>{adder}</div><div class="card">{filters}{table}</div>')


def work_page(d: dict) -> str:
    ideas = [f'<tr><td>{e(i["title"])}</td><td class="small">{e(i["status"])}</td><td class="dim small">posts {_day(i["post_on"])}</td></tr>' for i in d["ideas"]]
    videos = [f'<tr><td>{e(v["id"])}<div class="dim small">made {e(v["made"] or "-")}</div></td><td class="small">{e(v["stage"])}</td>'
              f'<td class="small">{e(v["intent"] or "-")}</td><td>{e(v["tier"] or "-")}<span class="dim small"> / his {e(v["his"] or "-")}</span></td>'
              f'<td class="small warn">{e("; ".join(v["needs"] + ["owes " + o for o in v["owed"]]))}</td></tr>' for v in d["videos"]]
    footage = [f'<tr><td>{e(f["shoot"])}</td><td>{f["clips"]}</td><td class="small">{f["seconds"] // 60} min {f["seconds"] % 60} s</td>'
               f'<td class="small">{e(", ".join(f["lifts"]) or "-")}</td><td class="small">{f["talking"]}</td></tr>' for f in d["footage"]]
    body = (_section("Filmed or cut, not posted", ideas, "No idea is marked filmed or cut yet (`stylebrain idea-set ID --status recorded`).",
                     head="<tr><th>Idea</th><th>Stage</th><th>Calendar</th></tr>", limit=None)
            + _section("Videos", videos, "No video records yet. After an export, `stylebrain record-add RECIPE` starts one.",
                       head="<tr><th>Video</th><th>Stage</th><th>Intent</th><th>Tier</th><th>Still needs</th></tr>", limit=None)
            + _section("Footage waiting", footage,
                       "No unused clips." if d["indexed"] else "The footage index is empty on this computer. `stylebrain footage-index --shoot NAME` fills it.",
                       head="<tr><th>Shoot</th><th>Unused clips</th><th>Length</th><th>Lifts</th><th>Talking clips</th></tr>",
                       total=sum(f["clips"] for f in d["footage"]), limit=None))
    return page("Work in progress", "/work", f"<h1>Work in progress</h1><p class=\"dim\">Every video on its way, and footage no video has used.</p>{body}")


PILLAR_TYPE = {"strength": "cut", "run": "transition", "humour": "saved", "life": "graphic"}      # the type-badge colour each pillar wears


def _viral(v: dict | None) -> str:
    """An idea's virality read as a small badge: green above the usual rate, red below, grey when there is no number."""
    if not v:
        return ""
    cls = {"above": "graphic", "below": "cut", "even": "saved"}.get(v["lean"], "none")
    return f'<span class="ty {cls}" title="odds of beating a creator’s usual, against the usual rate ({e(v["from"] or "no number")})">viral {e(v["text"])}</span>'


def calendar_rows(plan: content.Plan, today: dt.date, weeks: int = 4, base: str | Path | None = None) -> dict:
    """Four weeks from this week's Monday: each day's posts and story theme. No hook lines, shots or scripts."""
    from . import ideascore
    start = content.monday_of(today)
    by_day: dict[str, list[dict]] = {}
    found = plan.rows(start, weeks * 7)
    reads = ideascore.board(base, [r["idea"] for r in found]) if base is not None and found else {}
    for r in found:
        r["viral"] = reads.get(r["idea"])
        by_day.setdefault(r["date"], []).append(r)
    days = []
    for n in range(weeks * 7):
        day = start + dt.timedelta(days=n)
        st = plan.data.get("stories", {}).get(day.isoformat()) or {}
        days.append({"date": day.isoformat(), "posts": by_day.get(day.isoformat(), []),
                     "stories": {"theme": st.get("theme") or "", "frames": len(st.get("frames") or [])} if st.get("frames") else None})
    return {"start": start.isoformat(), "today": today.isoformat(), "days": days, "posts": sum(len(d["posts"]) for d in days)}


def calendar_page(d: dict) -> str:
    """The calendar in the dashboard's own look. A post opens its idea view."""
    cells = []
    for day in d["days"]:
        cards = "".join(
            f'<a class="post" href="/idea?id={e(r["idea"])}"><span class="ty {PILLAR_TYPE.get(r["pillar"], "text")}">{e(r["pillar"])}</span>'
            f'{" " + _viral(r["viral"]) if (r.get("viral") or {}).get("times") is not None else ""}<b>{e(r["title"])}</b><span class="dim small">{e(r["format"])}{" · " + e(r["series"]) if r["series"] else ""}'
            f' · {e(r["status"])}{" · proposed" if r["post_status"] == "proposed" else ""}</span></a>' for r in day["posts"])
        if day["stories"]:
            cards += f'<div class="story dim small">Stories · {e(day["stories"]["theme"])} · {day["stories"]["frames"]}</div>'
        cls = "day" + (" now" if day["date"] == d["today"] else " past" if day["date"] < d["today"] else "")
        cells.append(f'<div class="{cls}"><div class="d">{_day(day["date"])}</div>{cards}</div>')
    empty = ('<div class="msg">The content plan is not on this computer yet, so the calendar is empty. '
             '<code>stylebrain plan-sync pull --shared FOLDER</code> installs it.</div>') if not d["posts"] else ""
    return page("Calendar", "/calendar", f'<h1>Calendar</h1><p class="dim">Four weeks from {_day(d["start"])}, {d["posts"]} posts. '
                                         f'Click a post for the idea, reels like it and hooks the research backs. Nothing posts automatically.</p>'
                                         f'{empty}<div class="cal">{"".join(cells)}</div>')


def idea_page(v: dict) -> str:
    """One idea to plan from: what it is, similar reels with links, and hooks backed by the hook test.
    It shows no shot list, no written hook line and no script (Michael, 21 Dec 2026)."""
    i = v["idea"]
    tags = "".join(f'<span class="tag">{e(t)}</span> ' for t in (
        i["pillar"], i["series"] and f'series {i["series"]}' + (f' #{i["episode"]}' if i["episode"] else ""), i["goal"] and f'goal: {i["goal"]}',
        i["post_on"] and f'posts {_day(i["post_on"])}', i["status"]) if t)
    hold = f'<div class="warn small">on hold: {e(i["hold"])}</div>' if i["hold"] else ""
    what = (f'<div class="card"><h2>What it is</h2><p style="font-size:18px;margin:4px 0 8px">{e(i["premise"] or i["title"])}</p>{tags}{hold}</div>')
    vr = v.get("virality") or {}
    bt, md = vr.get("backtest") or {}, vr.get("model") or {}
    bits = []
    kept = vr.get("kept") or {}
    if kept:
        line = kept.get("reading") or (f'{kept.get("outliers", "?")} of {kept.get("videos", "?")} videos of this kind beat their creator’s usual, '
                                       f'{kept["lift"]:g}x the usual rate.')
        bits.append(f'<p style="margin:6px 0"><b>Backtest of this kind of video:</b> {e(line)}'
                    + ("" if kept.get("solid") else ' <span class="dim">Thin so far: a hint, not a result.</span>') + "</p>")
    if kept:
        pass
    elif bt.get("state") == "tested":
        bits.append(f'<p style="margin:6px 0"><b>Backtest:</b> {bt["outliers"]} of the {bt["videos"]} closest videos beat their creator’s usual. '
                    f'That is {bt["times"]:g}x the usual rate of {bt["base"]:.0%} (range {bt["low"]:g} to {bt["high"]:g}, {bt["creators"]} creators).</p>')
        bits.append("<table>" + "".join(f'<tr><td><b>{t["x"]:.1f}x</b></td><td>{_link(t["url"], t["title"])}<div class="dim small">{e(t["channel"])} · {_n(t["views"])} views</div></td></tr>'
                                        for t in bt["top"]) + "</table>")
    elif bt:
        bits.append(f'<p class="dim" style="margin:6px 0">Backtest: only {bt["videos"]} scanned videos are close to this idea, so there is no number yet.</p>')
    else:
        bits.append('<p class="dim" style="margin:6px 0">Backtest: the creator database is not on this computer.</p>')
    if md.get("state") == "scored":
        bits.append(f'<p style="margin:6px 0"><b>Model:</b> {md["times"]:g}x. Test videos that scored like this were outliers {md["rate"]:.0%} of the time against {md["base"]:.0%}.</p>')
    elif md.get("state") == "no skill":
        bits.append('<p class="dim small" style="margin:6px 0">Model: no number. On creators it had not seen it did not beat a coin by enough, so it is not used yet.</p>')
    elif md.get("state") == "no model":
        bits.append('<p class="dim small" style="margin:6px 0">Model: not trained on this computer yet (<code>stylebrain idea-model</code>).</p>')
    if md.get("known"):
        bits.append('<p class="dim small" style="margin:6px 0">Words in it the model knows: ' + ", ".join(f'{e(k)} ({w:+.2f})' for k, w in md["known"]) + "</p>")
    viral = f'<div class="card">{_viral(vr.get("verdict"))}<h2>Virality of the idea</h2>{"".join(bits)}</div>' if vr else ""
    near = [f'<tr><td><b>{r["x"]:.1f}x</b><div class="dim small">{_n(r["views"])} views</div></td>'
            f'<td>{_link(r["url"], r["title"] or r["url"])}<div class="dim small">{e(r["channel"])}'
            f'{" · " + format(r["seconds"], ".0f") + " s" if r.get("seconds") else ""}'
            + (f'{" · shares: " + e(", ".join(r["shared"])) if r["shared"] else ""}</div></td>'
               f'<td class="small">' + (f'<a href="/inspiration?q={urllib.parse.quote(r["id"])}">in the feed</a>' if r["id"] else "") + '</td></tr>') for r in v["similar"]]
    more = f'<div class="small" style="margin-top:8px"><a href="/inspiration?q={urllib.parse.quote(i["topic"] or "")}">More in the Inspiration feed</a></div>'
    similar = _section("Reels like this that worked", near,
                       f'No reel among the {v["reels"]} outliers on this computer shares this idea’s words yet.',
                       head="<tr><th>Vs their usual</th><th>Reel</th><th></th></tr>", limit=None, foot=more)
    opens = [f'<tr><td><b>{o["x"]:.1f}x</b><div class="dim small">{_n(o["views"])} views</div></td><td>'
             + (f'<div>Said: “{e(o["said"])}”</div>' if o["said"] else '<div class="dim">Nothing said in the first 3 s</div>')
             + (f'<div class="small">On screen: {e(o["shown"])}</div>' if o["shown"] else "")
             + f'<div class="dim small">{e(o["channel"])} · {_link(o["url"], "watch")} · {e(o["why"])}</div></td></tr>' for o in v["openers"]]
    openers = _section("First 3 seconds of reels that worked", opens,
                       "No studied reel is close to this idea yet. More hook studies fill this in.",
                       head="<tr><th>Vs their usual</th><th>How it opened</th></tr>", limit=None)
    r = v["rules"]
    lines = [f'<tr><td><span class="ty graphic">backed</span></td><td>{e(x["do"])}<div class="dim small">{e(x["basis"])}</div></td></tr>' for x in r["clear"]]
    lines += [f'<tr><td><span class="ty saved">leaning</span></td><td>{e(x["do"])}<div class="dim small">{e(x["basis"])} · not settled yet</div></td></tr>' for x in r["leans"]]
    flat = (f'<div class="dim small" style="margin-top:8px">No lean either way, so free choice: {e(", ".join(r["flat"]))}.</div>') if r["flat"] else ""
    basis = f'{r["videos"]} hooks from {r["creators"]} creators, outliers against ordinary videos of the same creator' if r["videos"] else ""
    test = _section("What the hook test backs", lines,
                    "No hook trait is clear yet on this computer." if r["videos"] else "No hooks have been studied on this computer yet (`stylebrain hook-study`).",
                    limit=None, foot=flat + (f'<div class="dim small">{e(basis)}.</div>' if basis else ""))
    kinds = [f'<tr><td>{e(t["type"])}{" <span class=\"tag his\">this idea</span>" if t["mine"] else ""}</td><td>{t["reels"]}</td><td>{t["median_x"]}x</td>'
             f'<td>{t["best_x"]}x</td><td class="small">{(format(t["odds"], ".2f") + "x") if t["odds"] else "too few yet"}</td></tr>' for t in v["types"]]
    types = _section("Hook types among studied outliers", kinds, "No studied outlier has a hook type yet.",
                     head="<tr><th>Type</th><th>Reels</th><th>Middle</th><th>Best</th><th>Odds in the hook test</th></tr>", limit=None)
    opts = [f'<tr><td>{(format(h["odds"], "g") + "x") if isinstance(h.get("odds"), (int, float)) else "-"}</td><td>{e(h.get("text") or "")}'
            f'<div class="dim small">{e(" · ".join(x for x in (h.get("type") or "", h.get("basis") or "") if x))}</div></td></tr>' for h in v.get("options") or []]
    options = _section("Possible hooks", opts, "", head="<tr><th>Odds</th><th>Hook</th></tr>", limit=None) if opts else ""
    test = options + test
    return page(i["title"], "/calendar", f'<h1>{e(i["title"])}</h1><p class="dim"><a href="/calendar">Calendar</a> · {e(i["id"])} · '
                                         f'The story and the words are yours. These are the numbers.</p>'
                                         f'{what}{viral}<div class="grid"><div>{similar}{openers}</div><div>{test}{types}</div></div>')


def _n(v) -> str:
    return "-" if v is None else f"{v:,.0f}"


def _md(text: str) -> str:
    """A report line as HTML: bold, code and links, everything else escaped."""
    out = e(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`(.+?)`", r"<code>\1</code>", out)
    return re.sub(r"(https?://[^\s)<,]+)", r'<a href="\1" target="_blank" rel="noopener" style="color:var(--hi)">link</a>', out)


def _link(url: str, text: str) -> str:
    return f'<a href="{e(url)}" target="_blank" rel="noopener" style="color:var(--hi)">{e(text)}</a>' if url.startswith("http") else e(text or url)


def _change(now: float, before: float) -> str:
    if not before:
        return ""
    pct = round(100 * (now - before) / before)
    return f' <span class="small {"dim" if pct >= 0 else "warn"}">{pct:+d}% on the 30 days before</span>'


def stats_page(d: dict) -> str:
    body = ""
    for p in d["platforms"]:
        name = {"youtube": "YouTube", "tiktok": "TikTok"}.get(p["name"], p["name"].capitalize())
        fol = p["followers"]
        follow = ""
        if fol:
            last = fol[-1]
            moved = f' <span class="dim small">{last["followers"] - fol[0]["followers"]:+,} since {_day(fol[0]["date"])}</span>' if len(fol) > 1 else ""
            follow = f'<div style="font-size:26px;font-weight:700">{last["followers"]:,}<span class="dim small"> followers on {_day(last["date"])}</span>{moved}</div>'
            if d["goal"] and p["name"] == "instagram":
                follow += (f'<div class="sk"><span>toward {d["goal"]:,}</span><span>{100 * last["followers"] / d["goal"]:.1f}%</span></div>'
                           f'<div class="bar"><i style="width:{min(100, 100 * last["followers"] / d["goal"]):.1f}%"></i></div>')
        else:
            follow = f'<div class="empty">No follower count yet. `stylebrain stats-set {p["name"]} --followers N` adds one.</div>'
        if not p["posts"]:
            body += (f'<div class="card"><h2>{name}</h2>{follow}<div class="empty" style="margin-top:8px">No post results imported for {name} yet. '
                     f'Export them from the app and run `stylebrain ledger-import FILE.csv`, or store a post\'s numbers with `stylebrain record-result`.</div></div>')
            continue
        t, a, b = p["totals"], p["last30"], p["prev30"]
        official = (f'<table><tr><th></th><th>Posts</th><th>Reach</th><th>Views</th><th>Likes</th><th>Comments</th><th>Shares</th><th>Saves</th><th>Follows</th></tr>'
                    + "".join(f'<tr><td class="small dim">{label}</td><td>{row["posts"] if "posts" in row else p["posts"]}</td>'
                              + "".join(f"<td>{_n(row[k])}</td>" for k in COUNTS) + "</tr>"
                              for label, row in (("All imported", t), ("Last 30 days", a), ("30 days before", b))) + "</table>"
                    + f'<div class="small" style="margin-top:6px">Reach, last 30 days: {_n(a["reach"])}{_change(a["reach"], b["reach"])}</div>')
        peak = max((m["reach"] for m in p["months"]), default=0) or 1
        months = ('<table><tr><th>Month</th><th>Posts</th><th>Hits</th><th>Reach</th><th></th><th>Follows</th></tr>'
                  + "".join(f'<tr><td>{dt.date.fromisoformat(m["month"] + "-01"):%b %Y}</td><td>{m["posts"]}</td><td>{m["hits"]}</td><td>{_n(m["reach"])}</td>'
                            f'<td style="width:35%"><div class="bar" style="margin:6px 0"><i style="width:{100 * m["reach"] / peak:.0f}%"></i></div></td>'
                            f'<td>{_n(m["follows"])}</td></tr>' for m in p["months"]) + "</table>")
        ours = (f'<div class="small">Hits (top fifth of the posts around them, on Size): <b>{p["hits"]}</b> of {p["ranked"]} ranked'
                + (f' · follows per 1,000 reached, middle post: <b>{p["follows_per_1000"]}</b>' if p["follows_per_1000"] is not None else "") + "</div>"
                + '<table><tr><th>Top by Size</th><th>Reach</th><th>Follows</th><th>Size</th><th>Pull</th></tr>'
                + "".join(f'<tr><td>{e(r["about"]) or e(r["id"])}<div class="dim small">{e(r["id"])} · {_day(r["posted"])}</div></td>'
                          f'<td>{_n(r["reach"])}</td><td>{_n(r["follows"])}</td><td>{_pct(r["size"])}</td><td class="dim">{_pct(r["pull"])}</td></tr>'
                          for r in p["top"]) + "</table>")
        body += (f'<div class="card"><h2>{name} · official numbers</h2>{follow}{official}</div>'
                 f'<div class="card"><h2>{name} · by month</h2>{months}</div>'
                 f'<div class="card"><h2>{name} · our measures</h2>{ours}</div>')
    tiers = " · ".join(f"{t}: {n}" for t, n in d["tiers"].items())
    body += (f'<div class="card"><h2>Tiers of the videos made here</h2>'
             + (f"<div>{e(tiers)}</div>" if tiers else '<div class="empty">No video made here has a tier yet. `stylebrain record-add RECIPE` after an export scores one.</div>')
             + "</div>")
    return page("Stats", "/stats", f'<h1>Stats</h1><p class="dim">The apps\' own numbers, with our measures beside them. Size is how big a post got among the posts around it; Pull is the same per 1,000 reached.</p>{body}')


def viral_page(d: dict) -> str:
    if not d["reports"]:
        return page("Going viral", "/viral", '<h1>Going viral</h1><div class="card"><div class="empty">No trend reports on this computer yet. '
                    'They are written by the trend-scouting sessions and copied into library/trends by the daily refresh.</div></div>')
    reels = "".join(f'<tr><td>{_link(r["link"], r["creator"] or "reel")}<div class="dim small">seen {_day(r["seen"])}</div></td><td>{e(r["numbers"])}</td>'
                    f'<td>{e(r["hook"])}</td><td class="small">{e(r["format"])}</td><td class="small dim">{e(r["why"])}</td></tr>' for r in d["reels"])
    body = (f'<div class="card"><span class="n">{len(d["reels"])}</span><h2>Reels that are moving, biggest first</h2>'
            f'<table><tr><th>Creator</th><th>Numbers</th><th>Hook</th><th>Format</th><th>Why it works</th></tr>{reels}</table></div>') if d["reels"] else ""
    for r in d["reports"]:
        parts = "".join(f'<h2 style="margin-top:12px">{e(k)}</h2><ul style="margin:0;padding-left:18px">'
                        + "".join(f'<li style="margin-bottom:6px">{_md(x)}</li>' for x in items) + "</ul>" for k, items in r["parts"])
        if parts:
            body += f'<div class="card"><div class="dim small">{e(r["title"])}</div>{parts}</div>'
    return page("Going viral", "/viral", f'<h1>Going viral</h1><p class="dim">What is moving with creators near your niche, from the last {len(d["reports"])} trend reports.</p>{body}')


def sounds_page(d: dict) -> str:
    on = "".join(f'<tr><td>{e(r["audio"])}</td><td>{_link(r["link"], r["creator"] or "reel")}<div class="dim small">seen {_day(r["seen"])}</div></td>'
                 f'<td>{e(r["numbers"])}</td><td class="small dim">{e(r["hook"])}</td></tr>' for r in d["on_reels"])
    heard = "".join(f'<div class="dim small" style="margin-top:8px">{_day(h["date"])}</div><ul style="margin:0;padding-left:18px">'
                    + "".join(f"<li>{_md(x)}</li>" for x in h["notes"]) + "</ul>" for h in d["heard"])
    lib = "".join(f'<tr><td>{e(s["title"])}<div class="dim small">{e(s["id"])}</div></td><td>{e(s["artist"])}</td><td class="small">{e(", ".join(s["tags"]))}</td>'
                  f'<td>{e(str(s["energy"]) if s["energy"] is not None else "-")}</td><td>{s["used"]}</td></tr>' for s in d["library"])
    body = (_card("Sounds on reels that are moving", f'<table><tr><th>Sound</th><th>Reel</th><th>Numbers</th><th>Hook</th></tr>{on}</table>' if on else "",
                  "No sound has been noted on a reel yet. The trend-scouting sessions fill this in.", len(d["on_reels"]))
            + _card("Notes from the trend sessions", heard, "No audio notes yet.")
            + _card("Songs in your library", f'<table><tr><th>Song</th><th>Artist</th><th>Tags</th><th>Energy</th><th>Used</th></tr>{lib}</table>' if lib else "",
                    "No songs in the library on this computer. `stylebrain song-add LINK` adds one.", len(d["library"])))
    return page("Sounds", "/sounds", '<h1>Sounds</h1><p class="dim">Sounds heard on reels that are moving, and the songs you already have. '
                                     'The burner sessions name a sound only when the reel shows it, so some are a creator\'s own audio.</p>' + body)


def _card(title: str, inner: str, empty: str, count: int | None = None) -> str:
    badge = _count(count) if count is not None else ""
    return f'<div class="card">{badge}<h2>{e(title)}</h2>{inner or f"<div class=empty>{e(empty)}</div>"}</div>'


def _pics(names: list[str]) -> str:
    return "".join(f'<a href="/preview/{urllib.parse.quote(n)}" target="_blank"><img src="/preview/{urllib.parse.quote(n)}" alt="{e(n)}" '
                   f'style="max-width:100%;border-radius:8px;border:1px solid var(--line);margin-top:10px"></a>' for n in names)


def styles_page(d: dict) -> str:
    body = ""
    for st in d["story"]:
        scenes = "".join(f'<tr><td>{e(sc["title"])}<div class="dim small">{e(sc["file"])}</div></td><td>{e(f'{sc["seconds"]:.0f} s' if sc["seconds"] else "-")}</td>'
                         + (f'<td><span style="display:inline-block;width:14px;height:14px;border-radius:3px;background:{e(sc["accent"])};vertical-align:middle"></span> '
                            f'<span class="small dim">{e(sc["accent"])}</span></td>' if isinstance(sc["accent"], str) else "<td>-</td>") + "</tr>" for sc in st["scenes"])
        table = f'<table><tr><th>Story</th><th>Length</th><th>Accent</th></tr>{scenes}</table>' if scenes else '<div class="empty">No story made in this style yet.</div>'
        pics = _pics(st["previews"]) or f'<div class="dim small" style="margin-top:8px">No preview picture. Put one named {e(st["key"])}-anything.png in library/dashboard/previews.</div>'
        body += f'<div class="card">{_count(len(st["scenes"]))}<h2>{e(st["name"])}</h2><div class="dim">{e(st["about"])}</div>{table}{pics}</div>'
    swatches = "".join(f'<tr><td>{e(p["name"])}</td><td>' + "".join(
        f'<span title="{e(c)}" style="display:inline-block;width:34px;height:22px;background:{e(c)};border:1px solid var(--line)"></span>' for c in p["colours"]) + "</td></tr>"
        for p in d["palettes"])
    body += f'<div class="card"><h2>Pixel palettes (text boxes, bars, menus)</h2><table>{swatches}</table></div>'
    if d["other_previews"]:
        body += f'<div class="card"><h2>Other previews</h2>{_pics(d["other_previews"])}</div>'
    return page("Sprite styles", "/styles", f'<h1>Sprite styles</h1><p class="dim">The looks the AI story videos are drawn in, and the stories made in each.</p>{body}')


def preview(base: str | Path, name: str) -> tuple[str, bytes] | None:
    """A preview picture by file name: only from the previews folder, only picture types."""
    name = urllib.parse.unquote(name)
    if name not in previews(base):
        return None
    p = home(base) / "previews" / name
    return PREVIEW_TYPES[p.suffix.lower()], p.read_bytes()


def _chips(path: str, key: str, now: str, options: list[tuple[str, str, int | None]], keep: dict | None = None) -> str:
    """A row of filter links: (value, label, count)."""
    keep = {k: v for k, v in (keep or {}).items() if v and k != key}
    out = ""
    for value, label, count in options:
        q = urllib.parse.urlencode({**keep, **({key: value} if value else {})})
        out += (f'<a class="chip{" on" if value == now else ""}" href="{path}{"?" + q if q else ""}">{e(label)}'
                + (f' <small>{count}</small>' if count is not None else "") + "</a>")
    return f'<div class="chips">{out}</div>'


def _at(seconds) -> str:
    return "" if seconds is None else f" at {int(seconds // 60)}:{seconds % 60:04.1f}"


def _uses(uses: list[dict], limit: int = 4) -> str:
    if not uses:
        return '<div class="dim small">Never used.</div>'
    items = "".join(f'<li><b>{e(u["video"])}</b>{e(_at(u.get("at")))}, {_day(u["date"][:10]) if u["date"] else "-"}'
                    + (f': {e(u["how"])}' if u.get("how") else "") + "</li>" for u in uses[:limit])
    more = f'<li class="dim">and {len(uses) - limit} more</li>' if len(uses) > limit else ""
    return f'<div class="small" style="margin-top:6px">Used {len(uses)}x, last {_day(uses[0]["date"][:10]) if uses[0]["date"] else "-"}</div><ul>{items}{more}</ul>'


HOVER_JS = """<script>
document.querySelectorAll('.pv').forEach(function (box) {
  function play() {
    if (box.querySelector('video')) return;
    var v = document.createElement('video');
    v.src = box.dataset.clip; v.muted = true; v.loop = true; v.playsInline = true; v.autoplay = true; v.className = 'pic tall';
    box.appendChild(v); box.classList.add('on'); v.play().catch(function () {});
  }
  function stop() { var v = box.querySelector('video'); if (v) { v.pause(); v.remove(); } box.classList.remove('on'); }
  box.addEventListener('mouseenter', play); box.addEventListener('mouseleave', stop);
  box.addEventListener('click', function () { box.querySelector('video') ? stop() : play(); });
});
</script>"""


def effects_page(d: dict) -> str:
    keep = {"kind": d["kind"], "q": d["q"], "used": "1" if d["only_used"] else ""}
    kinds = [("", "All", d["total"])] + [(k, n, d["counts"].get(k, 0)) for k, n in EFFECT_KINDS.items() if d["counts"].get(k)]
    search = (f'<form class="f" method="get"><input type="search" name="q" value="{e(d["q"])}" placeholder="Search: a word, a beat (hook, payoff), a creator, a look">'
              + "".join(f'<input type="hidden" name="{k}" value="{e(v)}">' for k, v in keep.items() if v and k != "q") + "<button>Search</button></form>")
    used_chip = _chips("/effects", "used", "1" if d["only_used"] else "", [("", "Everything", None), ("1", "Only what I have used", d["used"])], keep)
    tiles = ""
    for r in d["rows"]:
        still = r["id"] if r["picture"] else r["clip"]
        pic = ""
        if r["clip"]:
            pic = (f'<div class="pv" data-clip="/fx/{urllib.parse.quote(r["clip"])}.mp4"><img class="pic tall" loading="lazy" '
                   f'src="/fx/{urllib.parse.quote(still)}.jpg" alt=""><span>&#9654; hover to play</span></div>')
        elif r["picture"]:
            pic = f'<img class="pic tall" loading="lazy" src="/fx/{urllib.parse.quote(r["id"])}.jpg" alt="">'
        pips = "" if r["energy"] is None else f'<span class="pips" title="energy {r["energy"]} of 5">{"&#9679;" * int(r["energy"])}{"&#9675;" * (5 - int(r["energy"]))}</span>'
        tags = "".join(f'<span class="tag">{e(b)}</span> ' for b in r["beats"])
        looks = f'<div class="dim small">Looks: {e(", ".join(r["looks"]))}</div>' if r["looks"] else ""
        seen = f'<div class="dim small">Seen on: {e(", ".join(r["creators"]))}</div>' if r["creators"] else ""
        sfx = f'<div class="dim small">Sound: {e(", ".join(r["sfx"]))}</div>' if r["sfx"] else ""
        how = f'<div class="small" style="margin-top:6px"><code>{e(r["how"][0])}</code></div>' if r["how"] else ""
        tiles += (f'<div class="tile{" used" if r["uses"] else ""}">{pic}<span class="ty {e(r["kind"])}">{e(r["kind"])}</span> {pips}'
                  f'<h3>{e(r["name"])}</h3><div class="dim small">{e(r["id"])}</div><div class="small" style="margin:6px 0">{e(r["about"])}</div>'
                  f'{tags}{looks}{seen}{sfx}{how}{_uses(r["uses"])}</div>')
    vids = ""
    for v in d["videos"]:
        items = "".join(f'<li><b>{e(u["name"])}</b>{e(_at(u["at"]))}' + (f': {e(u["how"])}' if u["how"] else "")
                        + ("" if u["in_library"] else ' <span class="tag">made for this video</span>') + "</li>" for u in v["used"])
        vids += f'<tr><td><b>{e(v["video"])}</b><div class="dim small">{_day(v["date"][:10]) if v["date"] else "-"}</div></td><td><ul style="margin:0;padding-left:16px">{items}</ul></td></tr>'
    past = _card("What past videos used", f"<table><tr><th>Video</th><th>Effects, in order</th></tr>{vids}</table>" if vids else "",
                 "No video has its effects written down yet. `stylebrain asset-use EFFECT_ID VIDEO --how \"...\"` logs one; exports made by the editor are read from their recipes.",
                 len(d["videos"]))
    grid = f'<div class="tiles">{tiles}</div>' if tiles else '<div class="card"><div class="empty">Nothing fits that search.</div></div>'
    return page("Effects", "/effects", f'<h1>Effects library</h1><p class="dim">{d["total"]} effects to work with, {d["used"]} used so far. '
                'The ones you have used come first, with a green frame.</p>'
                f'{past}{_chips("/effects", "kind", d["kind"], kinds, keep)}{used_chip}{search}'
                f'<p class="dim">{len(d["rows"])} shown. Hold the pointer over a picture to play the effect on example footage.</p>{grid}{HOVER_JS}')


def _where(a: dict, computer: str) -> str:
    if a.get("here"):
        return ""
    if a["kind"] == "song" or not a.get("on"):
        return '<span class="tag">link</span>'
    return f'<span class="tag bad">file on the {e(", ".join(a["on"]))}</span>'


def _asset_tile(a: dict, computer: str) -> str:
    aid = urllib.parse.quote(a["id"])
    if a.get("thumb"):
        tall = a.get("height") and a.get("width") and a["height"] > a["width"]
        img = f'<img class="pic{" tall" if tall else ""}" loading="lazy" src="/thumb/{aid}" alt="">'
        pic = f'<a href="/file/{aid}" target="_blank">{img}</a>' if a.get("here") else img
    elif a["kind"] in ("song", "sound"):
        img = pic = ""
    else:
        img = pic = '<div class="pic none">NO PICTURE<br>ON THIS COMPUTER</div>'
    if a.get("clip"):               # a clip plays on hover, like an effect
        pic = f'<div class="pv" data-clip="/clip/{aid}">{img or '<div class="pic none"></div>'}<span>&#9654; hover to play</span></div>'
    size = " · ".join(x for x in (f'{a["width"]}x{a["height"]}' if a.get("width") else "", f'{a["seconds"]:.0f} s' if a.get("seconds") else "",
                                  f'energy {a["energy"]}' if a.get("energy") else "") if x)
    tags = "".join(f'<span class="tag">{e(t)}</span> ' for t in a.get("tags") or [])
    people = f'<div class="small">Shows: {e(", ".join(a["people"]))}</div>' if a.get("people") else ""
    source = f'<div class="small">{_link(a["url"], "source")}</div>' if a.get("url", "").startswith("http") else ""
    note = f'<div class="dim small">{e(a["note"])}</div>' if a.get("note") else ""
    artist = f'<div class="small">{e(a["artist"])}</div>' if a.get("artist") else ""
    return (f'<div class="tile{" used" if a["uses"] else ""}">{pic}<span class="ty {e(a["kind"])}">{e(ASSET_KINDS.get(a["kind"], a["kind"]))}</span> '
            f'<span class="tag">{e(a["type"])}</span> {_where(a, computer)}<h3>{e(a["title"])}</h3>{artist}<div class="dim small">{e(a["id"])}'
            f'{" · " + e(size) if size else ""}</div>{people}{tags}{note}{source}{_uses(a["uses"])}</div>')


def assets_page(d: dict) -> str:
    keep = {"kind": d["kind"], "type": d["type"], "q": d["q"], "unused": "1" if d["unused"] else ""}
    kinds = [("", "Everything", d["total"] + d["counts"]["song"])] + [(k, n, d["counts"].get(k, 0)) for k, n in ASSET_KINDS.items()]
    chips = _chips("/assets", "kind", d["kind"], kinds, {**keep, "type": ""})
    if d["kind"] and d["types"].get(d["kind"]):
        chips += _chips("/assets", "type", d["type"], [("", "all types", None)] + [(t, t, n) for t, n in d["types"][d["kind"]].items()], keep)
    chips += _chips("/assets", "unused", "1" if d["unused"] else "", [("", "Used or not", None), ("1", "Never used", None)], keep)
    search = (f'<form class="f" method="get"><input type="search" name="q" value="{e(d["q"])}" placeholder="Search: a name, a tag, a person, a video">'
              + "".join(f'<input type="hidden" name="{k}" value="{e(v)}">' for k, v in keep.items() if v and k != "q") + "<button>Search</button></form>")
    tiles = "".join(_asset_tile(a, d["computer"]) for a in d["rows"]) + "".join(_asset_tile(s, d["computer"]) for s in d["songs"])
    empty = ("Nothing fits that search." if d["total"] or d["counts"]["song"] else
             "The library is empty on this computer. `stylebrain asset-add FILE --kind still --type lifter --title \"...\"` files one; "
             "`stylebrain asset-import MANIFEST.json` files everything a finished video gathered.")
    grid = f'<div class="tiles">{tiles}</div>' if tiles else f'<div class="card"><div class="empty">{e(empty)}</div></div>'
    vids = ""
    for v in d["videos"]:
        items = "".join(f'<li><span class="ty {e(u["kind"])}">{e(u["kind"])}</span> <b>{e(u["title"])}</b>{e(_at(u.get("at")))}'
                        + (f': {e(u["how"])}' if u.get("how") else "") + "</li>" for u in v["used"])
        vids += (f'<tr><td><b>{e(v["video"])}</b><div class="dim small">{_day(v["date"][:10])}</div><div class="small">'
                 f'<a href="/assets?q={urllib.parse.quote(v["video"])}">show its files</a></div></td>'
                 f'<td><ul style="margin:0;padding-left:16px;list-style:none">{items}</ul></td></tr>')
    by_video = _card("What each video used", f"<table><tr><th>Video</th><th>Assets, songs and effects, in order</th></tr>{vids}</table>" if vids else "",
                     "No use is written down yet. `stylebrain asset-use ID VIDEO --how \"...\"` logs one.", len(d["videos"]))
    wrong = ""
    if d["problems"]:
        wrong = '<div class="msg">' + "<br>".join(e((p["id"] + ": " if p["id"] else "") + p["problem"]) for p in d["problems"][:8]) + "</div>"
    return page("Media library", "/assets", '<h1>Media library</h1><p class="dim">Every still, B-roll clip, background video, sound and song gathered so far, '
                'so nothing is scraped twice. Each one shows when it was last used, in which video and how.</p>'
                f'{wrong}{chips}{search}<p class="dim">{len(d["rows"]) + len(d["songs"])} shown.</p>{grid}{by_video}{HOVER_JS}')


def _local(at: str) -> str:
    """A run's time on this computer's clock: "Sat 05 Dec, 11:07 AM"."""
    if len(at) <= 10:
        return _day(at)
    try:
        return dt.datetime.fromisoformat(at).astimezone().strftime("%a %d %b, %I:%M %p")
    except ValueError:
        return at


def analytics_page(d: dict) -> str:
    """His reels against creators in his niche and near it: tiles, charts and what is still missing."""
    a, me, rows = analytics, d["mine"], d["creators"]
    if not me and not d["theirs"]:
        return page("Analytics", "/analytics", '<h1>Analytics</h1><div class="card"><div class="empty">Nothing to chart on this computer yet: no reel results '
                    'in the ledger and no creator study.</div></div>')
    you = next((r for r in rows if r["group"] == "you"), None)
    niche = [r for r in rows if r["group"] == "niche"]
    tiles = ""
    if you:
        ahead = sum(r["median"] < you["median"] for r in rows if r["group"] != "you")
        tiles += (f'<div class="card"><span class="dim small">Your middle reel</span><b>{a.short(you["median"])}</b><span class="dim small">views, over {you["n"]} reels</span></div>'
                  f'<div class="card"><span class="dim small">Your best reel</span><b>{a.short(you["best"])}</b><span class="dim small">views</span></div>')
        if d["niche_median"]:
            gap = d["niche_median"] / you["median"]
            tiles += (f'<div class="card"><span class="dim small">Niche middle Short</span><b>{a.short(d["niche_median"])}</b>'
                      f'<span class="dim small">{gap:.0f} times yours</span></div>' if gap >= 1.5 else
                      f'<div class="card"><span class="dim small">Niche middle Short</span><b>{a.short(d["niche_median"])}</b><span class="dim small">views</span></div>')
        tiles += (f'<div class="card"><span class="dim small">Creators your middle reel beats</span><b>{ahead} of {len(rows) - 1}</b>'
                  f'<span class="dim small">in and near your niche</span></div>')
    body = f'<div class="tiles">{tiles}</div>' if tiles else ""
    groups = tuple(g for g in ("you", "niche", "near") if any(r["group"] == g for r in rows))
    table = "".join(f'<tr><td>{e(r["name"])}</td><td>{e(a.GROUPS[r["group"]][0])}</td><td>{r["n"]}</td><td>{a.short(r["p25"])}</td><td>{a.short(r["median"])}</td>'
                    f'<td>{a.short(r["p75"])}</td><td>{a.short(r["best"])}</td></tr>' for r in rows)
    body += (f'<div class="card"><h2>Views per video: you against each creator</h2>'
             f'<p class="dim small">The dot is the middle video, the bar covers the middle half of them. Each step on the scale is ten times the last.</p>'
             f'{a.legend(groups)}{a.range_chart(rows)}'
             f'<details><summary class="dim small">The same as a table</summary><table><tr><th>Creator</th><th>Group</th><th>Videos</th><th>Lower quarter</th>'
             f'<th>Middle</th><th>Upper quarter</th><th>Best</th></tr>{table}</table></details></div>')
    if d.get("moving"):
        mine_now = (f' Your reels from the last 60 days sit at about {a.short(d["my_recent_per_day"])} views a day since posting.') if d.get("my_recent_per_day") else ""
        body += (f'<div class="card"><h2>Moving now: views gained a day</h2><p class="dim small">How fast each video is still gaining views, from two readings of its '
                 f'public count (last read {_day(d["moving"][0]["read"])}). {len(d["moving"])} videos read twice so far.{mine_now}</p>'
                 f'{a.legend(tuple(g for g in ("niche", "near") if any(r["group"] == g for r in d["moving"])))}{a.bar_rows(d["moving"], "per_day", "views a day")}</div>')
    per = [r for r in rows if r.get("per_follower")]
    if per:
        note = "" if any(r["group"] == "you" for r in per) else ' Your row appears once your follower count is set.'
        body += (f'<div class="card"><h2>Views per follower: who gets seen beyond their own audience</h2>'
                 f'<p class="dim small">The middle video\'s views divided by followers (subscribers on YouTube). Above 1, the usual video reaches more people than follow the account.{note}</p>'
                 f'{a.legend(tuple(g for g in groups if any(r["group"] == g for r in per)))}{a.range_chart(per, "per_follower", None, None, "views per follower")}</div>')
    chart = a.scatter_chart(me, d["theirs"])
    if chart:
        body += (f'<div class="card"><h2>Length against views, every video</h2><p class="dim small">Each dot is one video. Hover a dot for its title.</p>'
                 f'{a.legend(groups)}{chart}</div>')
    chart = a.bucket_chart(d["buckets"])
    if chart:
        body += (f'<div class="card"><h2>How long the videos are: your reels against niche Shorts</h2>'
                 f'<p class="dim small">Bar height is the share of videos at that length. The number on a bar is the middle video\'s views at that length.</p>'
                 f'{a.legend(("you", "niche"))}{chart}</div>')
    chart = a.timeline_chart(me, d["niche_median"])
    if chart:
        body += (f'<div class="card"><h2>Your reels over the year</h2><p class="dim small">Each dot is a reel; the line follows the middle of each run of nine.</p>{chart}</div>')
    chart = a.month_chart(d["months"])
    if chart:
        body += f'<div class="card"><h2>Your middle reel, month by month</h2>{chart}</div>'
    if d["hits"]:
        num = lambda v, u: "-" if v is None else f"{v:.1f}".rstrip("0").rstrip(".") + (f" {u}" if u else "")      # noqa: E731
        trs = "".join(f'<tr><td>{e(t["what"])}</td><td>{num(t["hits"], t["unit"])}</td><td>{num(t["rest"], t["unit"])}</td>'
                      f'<td>{num(t["you"], t["unit"]) if t["you"] is not None else '<span class="dim">not measured yet</span>'}</td></tr>' for t in d["traits"])
        body += (f'<div class="card"><h2>What niche hits have in common</h2><p class="dim small">A hit is a Short in the top quarter against its own creator\'s usual views '
                 f'({d["hits"]} hits, {d["rest"]} others). Middle values.</p><table><tr><th></th><th>Niche hits</th><th>Other niche Shorts</th><th>Your reels</th></tr>{trs}</table></div>')
    if d["trending"]:
        best = max((m for m in me), key=lambda m: m["day"], default=None)
        trs = "".join(f'<tr><td>{_link(r["link"], r["creator"] or "reel")}<div class="dim small">seen {_day(r["seen"])}</div></td><td>{e(r["numbers"])}</td>'
                      f'<td>{e(r["hook"])}</td></tr>' for r in d["trending"][:12])
        last = (f'<p class="dim small">Your newest reel here: {e(best["title"])}, {a.short(best["views"])} views, {a.short(best["likes"])} likes, '
                f'{a.short(best["shares"])} shares.</p>') if best else ""
        body += (f'<div class="card"><h2>Trending on Instagram now, from the scouting sessions</h2>{last}<table><tr><th>Creator</th><th>Numbers</th><th>Hook</th></tr>{trs}</table>'
                 f'<p class="dim small">More on the <a href="/viral" style="color:var(--hi)">Going viral</a> page.</p></div>')
    if d["missing"]:
        body += ('<div class="card"><h2>What these charts cannot show yet</h2><ul style="margin:0;padding-left:18px">'
                 + "".join(f'<li style="margin-bottom:6px">{e(x)}</li>' for x in d["missing"]) + "</ul></div>")
    return page("Analytics", "/analytics", '<h1>Analytics</h1><p class="dim">Your reels beside videos from creators in your niche and near it.</p>' + body)


def research_page(d: dict) -> str:
    cards = ""
    for s in d["streams"]:
        runs = "".join(f'<tr><td class="small dim" style="white-space:nowrap">{e(_local(r["at"]))}</td><td class="small">'
                       + (f'<b>Round {r["round"]}.</b> ' if r.get("round") else "") + _md(r["summary"])
                       + "".join(f'<div class="dim">{_md(f)}</div>' for f in r.get("findings") or [])
                       + (f'<div class="dim">About: {e(", ".join(r["videos"]))}</div>' if r.get("videos") and not r.get("derived") else "") + "</td></tr>" for r in s["latest"])
        last = (f'<div style="font-size:20px"><b>{e(s["ago"])}</b></div><div class="dim small">{e(_local(s["last"]))} · {s["runs"]} runs known</div>'
                if s["last"] else '<div class="empty">No run is recorded on this computer yet.</div>')
        cards += (f'<div class="card"><span class="ty {e(s["stream"])}">{e(s["stream"])}</span><h2 style="margin-top:8px">{e(s["name"])}</h2>'
                  f'<div class="dim small">{e(s["about"])}</div><div class="dim small" style="margin-top:8px">LAST RAN</div>{last}'
                  + (f'<table style="margin-top:8px">{runs}</table>' if runs else "") + "</div>")
    scout = ""
    if d["scout"]:
        r = d["scout"]
        ideas = "".join(f"<li>{_md(x)}</li>" for x in r.get("ideas") or [])
        scout = (f'<div class="card go"><h2>The auto-scroller\'s last run</h2><div><b>{e(_local(r["at"]))}</b>'
                 + (f' · {r["reels"]} reels noted' if r.get("reels") else "") + f'</div><div style="margin:6px 0">{_md(r["summary"])}</div>'
                 + "".join(f'<div class="small dim">{_md(f)}</div>' for f in r.get("findings") or [])
                 + (f'<div class="small" style="margin-top:8px">Ideas it gave:</div><ol class="small" style="margin:0;padding-left:20px">{ideas}</ol>' if ideas else "")
                 + '<div class="small" style="margin-top:8px"><a href="/viral">The reels it noted</a> · <a href="/sounds">the sounds</a></div></div>')
    rows = ""
    for v in d["videos"]:
        said = "".join(f'<div class="small"><span class="ty {e(r["stream"])}">{e(r["stream"])}</span> {e(_local(r["at"]))}: {_md(r["summary"])}</div>' for r in v["runs"])
        rows += (f'<tr><td><b>{e(v["title"])}</b><div class="dim small">{e(v["hook"] or "")}</div><div class="dim small">{e(v["id"])} · {e(v["status"] or "")}'
                 f'{" · one-off" if v["one_off"] else ""}</div></td>'
                 f'<td class="small" style="white-space:nowrap">{("posts " + _day(v["post_on"])) if v["post_on"] else "not dated"}<div class="dim">from {e(v["source"] or "-")}, {_day(v["added"])}</div></td>'
                 f'<td class="small">{_md(v["note"])}{said}</td></tr>')
    per_video = _card("What research says about each video",
                      f'<table><tr><th>Video</th><th>When</th><th>What the research found</th></tr>{rows}</table>' if rows else "",
                      "No idea in the plan carries research notes yet.", len(d["videos"]))
    return page("Research", "/research", '<h1>Research</h1><p class="dim">When the Instagram auto-scroller and each research stream last ran, '
                'what the last runs found, and what they say about each video. Scheduled videos come first.</p>'
                f'{scout}<div class="tiles" style="grid-template-columns:repeat(auto-fill,minmax(360px,1fr));align-items:start">{cards}</div>{per_video}')


def outliers_view(base: str | Path = ".", days: int = 60, today: dt.date | None = None) -> dict:
    """The outlier store as the Outliers page reads it: current outliers, biggest first, and the channels' baselines."""
    from . import outliers
    data = outliers.load(outliers.root(base))
    rows = outliers.ranked(data, days=days, today=today or dt.date.today(), top=40)
    chans = sorted(data["channels"].values(), key=lambda c: c.get("title", "").lower())
    return {"rows": rows, "channels": chans, "days": days, "watched": len(outliers.watchlist(base))}


def outliers_page(d: dict) -> str:
    from .outliers import BREAK_FIELDS, _n
    rows = ""
    for r in d["rows"]:
        bd = r.get("breakdown") or {}
        said = "".join(f'<div class="small"><b>{e(k.replace("_", " "))}:</b> {e(bd[k])}</div>' for k in BREAK_FIELDS if bd.get(k))
        rows += (f'<tr><td style="white-space:nowrap"><div style="font-size:20px"><b>{r["x"]:g}x</b></div>'
                 f'<div class="dim small">{_n(r["views"])} vs {_n(r["baseline"])}</div></td>'
                 f'<td><a href="{e(r["url"])}" target="_blank" rel="noopener"><b>{e(r["title"])}</b></a>'
                 f'<div class="dim small">{e(r["channel"])} · {e(r.get("kind") or "")}'
                 + (f' · {r["age"]} days ago' if r.get("age") is not None else "")
                 + (f' · {r["seconds"]} s' if r.get("seconds") else "") + f' · {e(r["key"])}</div>'
                 + (said or '<div class="dim small">Not broken down yet.</div>') + "</td></tr>")
    table = _card(f"Beating their own usual, last {d['days']} days",
                  f'<table><tr><th>x usual</th><th>Video and why it worked</th></tr>{rows}</table>' if rows else "",
                  "No outliers stored yet. Run outlier-scan --watch.", len(d["rows"]))
    chans = "".join(f'<tr><td>{e(c.get("title") or c["handle"])}</td><td class="small dim">{e(c["handle"])} · {e(c.get("kind") or "")}</td>'
                    f'<td class="small">{_n(c.get("baseline")) if c.get("baseline") else "too few videos"}</td>'
                    f'<td class="small dim">{e(c.get("scanned") or "")}</td></tr>' for c in d["channels"])
    base = _card("The usual video per channel (median, newest 3 left out)",
                 f'<table><tr><th>Channel</th><th></th><th>Usual</th><th>Scanned</th></tr>{chans}</table>' if chans else "",
                 "No channel scanned yet.", len(d["channels"]))
    return page("Outliers", "/outliers", '<h1>Outliers</h1><p class="dim">Videos from the creators he watches '
                f'({d["watched"]} on the watch list) that did many times their own usual. Remix one with '
                '<code>stylebrain outlier-remix ID</code>.</p>' + table + base)


INSPIRE_JS = """<script>
(function () {
  var feed = document.querySelector('.feed');
  if (!feed) return;
  function stopAll(but) {
    feed.querySelectorAll('.phone iframe').forEach(function (f) { if (f.parentNode !== but) { f.parentNode.classList.remove('on'); f.remove(); } });
  }
  feed.querySelectorAll('.phone[data-embed]').forEach(function (ph) {
    ph.addEventListener('click', function () {
      if (ph.querySelector('iframe')) { stopAll(null); return; }
      stopAll(ph);
      var f = document.createElement('iframe');
      f.src = ph.dataset.embed; f.allow = 'autoplay; encrypted-media; picture-in-picture'; f.allowFullscreen = true;
      ph.appendChild(f); ph.classList.add('on');
    });
  });
  var reels = Array.prototype.slice.call(feed.querySelectorAll('.reel'));
  document.addEventListener('keydown', function (ev) {
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName)) return;
    var step = ev.key === 'j' || ev.key === 'ArrowDown' ? 1 : ev.key === 'k' || ev.key === 'ArrowUp' ? -1 : 0;
    if (!step) return;
    ev.preventDefault();
    var at = 0;
    reels.forEach(function (r, i) { if (r.offsetTop - feed.offsetTop <= feed.scrollTop + 10) at = i; });
    var next = reels[Math.max(0, Math.min(reels.length - 1, at + step))];
    stopAll(null);
    feed.scrollTo({top: next.offsetTop - feed.offsetTop});
  });
  var back = feed.dataset.at && document.getElementById(feed.dataset.at);
  if (back) feed.scrollTop = back.offsetTop - feed.offsetTop;
})();
</script>"""


def _reel_card(r: dict, keep: dict) -> str:
    from . import inspiration
    auto = r.get("auto") or {}
    anchor = "r-" + re.sub(r"[^\w-]", "-", r["key"])
    go = "/inspiration?" + urllib.parse.urlencode({k: v for k, v in keep.items() if v})
    if r["platform"] == "youtube":
        vid = urllib.parse.quote(r["id"])
        phone = (f'<div class="phone" data-embed="https://www.youtube.com/embed/{vid}?autoplay=1&amp;loop=1&amp;playlist={vid}&amp;playsinline=1">'
                 f'<img loading="lazy" src="https://i.ytimg.com/vi/{vid}/oar2.jpg" onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{vid}/hqdefault.jpg\'" alt="">'
                 f'<span class="mult">{r["x"]:g}x</span><span class="go">&#9654; play</span></div>')
    else:
        phone = (f'<a class="phone" href="{e(r["url"])}" target="_blank" rel="noopener"><span class="mult">{r["x"]:g}x</span>'
                 f'<span class="go">open on {e(r["platform"])}</span></a>')
    facts = "".join(f'<div><span class="dim small">{e(k)}</span><b>{e(v)}</b></div>' for k, v in inspiration.facts(r))
    chips = "".join(f'<span class="tag">{e(t)}</span> ' for t in ([r["format"]] if r["format"] else []) + r["hook_types"])
    opening = ""
    if auto.get("hook_shown"):
        opening += f'<div class="small"><b>On screen in the first 3 s:</b> {e(" / ".join(auto["hook_shown"]))}</div>'
    if r.get("traits"):
        opening += f'<div class="small dim">Hook study: {e(", ".join(r["traits"]))}</div>'
    if r["skeleton"]:
        built = "".join(
            f'<div class="beat"><h3>{e(b["beat"])} <span class="dim small">{b["from"]:g} to {b["to"]:g} s</span></h3>'
            + "".join(f'<div class="ln"><span>{ln["at"]:g} s</span><div>{e(ln["text"])}</div></div>' for ln in b["lines"]) + "</div>" for b in r["skeleton"])
        built = f'<h2 style="margin-top:12px">What is said, by the clock</h2>{built}'
    elif auto.get("hook_said") or auto.get("opening"):
        built = (f'<h2 style="margin-top:12px">How it opens</h2><div class="beat"><h3>Hook <span class="dim small">first 3 s</span></h3>'
                 f'<div>{e(auto.get("hook_said") or "nothing said")}</div></div>'
                 + (f'<div class="beat"><h3>Opening lines</h3><div>{e(auto["opening"])}</div></div>' if auto.get("opening") else "")
                 + '<p class="dim small">The full transcript is not on this computer.</p>')
    elif r.get("said"):
        built = f'<h2 style="margin-top:12px">What is said</h2><div class="beat"><div>{e(r["said"][:1200])}</div></div>'
    else:
        built = '<p class="dim small">Not studied yet: only its numbers are known. <code>stylebrain outlier-study ' + e(r["key"]) + '</code> reads what is said and where the cuts are.</p>'
    save = (f'<form method="post" action="{e(go)}#{anchor}" style="display:inline">{_hidden(key=r["key"], do="unsave" if r["saved"] else "save")}'
            f'<button class="{"" if r["saved"] else "ghost"}">{"&#9733; Saved" if r["saved"] else "&#9734; Save"}</button></form>')
    note = (f'<form method="post" action="{e(go)}#{anchor}">{_hidden(key=r["key"], do="note")}<h2 style="margin-top:12px">Your read of its structure</h2>'
            f'<textarea name="note" placeholder="How the story is built, in your words. Kept with the reel, and the planning threads read it.">{e(r["note"])}</textarea>'
            f'<button style="margin-top:6px">Keep note</button></form>')
    return (f'<div class="reel" id="{anchor}">{phone}<div class="card" style="margin:0"><div style="float:right">{save}</div>'
            f'<h2 style="text-transform:none;letter-spacing:0;font-size:19px"><a href="{e(r["url"])}" target="_blank" rel="noopener" style="color:inherit">{e(r["title"] or r["key"])}</a></h2>'
            f'<div class="dim">{e(r["channel"])}{" · " + e(r["handle"]) if r.get("handle") and r["handle"] != r["channel"] else ""}</div>'
            f'<div style="margin-top:6px">{chips}</div><div class="facts">{facts}</div>{opening}{built}{note}</div></div>')


def inspiration_page(d: dict, message: str = "", at: str = "") -> str:
    """Viral reels from his niche, one screen each, with the numbers and what is said when; his read goes in the note."""
    from . import inspiration
    keep = {"q": d["q"], "fmt": d["fmt"], "hook": d["hook"], "length": d["length"], "creator": d["creator"], "days": str(d["days"] or ""),
            "sort": d["sort"] if d["sort"] != "x" else "", "saved": "1" if d["saved"] else "", "studied": "1" if d["studied"] else ""}
    head = '<h1>Inspiration</h1><p class="dim">Reels from creators in your niche that beat their own usual. The numbers and the clock are here; the read of the story is yours.</p>'
    if not d["counts"]["all"]:
        return page("Inspiration", "/inspiration", head + '<div class="card"><div class="empty">No reels on this computer yet. The outlier scripts fill the feed: '
                    '<code>stylebrain creator-round</code> finds them, <code>outlier-study</code> and <code>hook-study</code> read what is said and where the cuts are.</div></div>')
    top = _chips("/inspiration", "sort", keep["sort"], [("" if k == "x" else k, n, None) for k, n in inspiration.SORTS.items()], keep)
    chips = _chips("/inspiration", "saved", keep["saved"], [("", "All reels", d["counts"]["all"]), ("1", "Saved", d["counts"]["saved"])], keep)
    chips += _chips("/inspiration", "studied", keep["studied"], [("", "Studied or not", None), ("1", "With what is said", d["counts"]["studied"])], keep)
    chips += _chips("/inspiration", "length", keep["length"], [("", "Any length", None)] + [(n, n, None) for n, _, _ in inspiration.LENGTHS], keep)
    chips += _chips("/inspiration", "days", keep["days"], [("", "Any time", None), ("30", "Last 30 days", None), ("90", "Last 90 days", None)], keep)
    if d["formats"]:
        chips += _chips("/inspiration", "fmt", keep["fmt"], [("", "Any format", None)] + [(n, n, c) for n, c in d["formats"][:8]], keep)
    if d["hooks"]:
        chips += _chips("/inspiration", "hook", keep["hook"], [("", "Any hook type", None)] + [(n, n, c) for n, c in d["hooks"][:10]], keep)
    makers = "".join(f'<option value="{e(n)}"{" selected" if n == d["creator"] else ""}>{e(n)} ({c})</option>' for n, c in d["creators"])
    search = (f'<form class="f" method="get"><input type="search" name="q" value="{e(d["q"])}" placeholder="Search titles, creators, what is said, your notes">'
              f'<select name="creator"><option value="">Every creator</option>{makers}</select>'
              + "".join(f'<input type="hidden" name="{k}" value="{e(v)}">' for k, v in keep.items() if v and k not in ("q", "creator")) + "<button>Search</button></form>")
    narrowed = any(keep[k] for k in ("studied", "length", "days", "fmt", "hook"))
    saved_row, _, rest = chips.partition("</div>")
    chips = top + saved_row + f'</div><details{" open" if narrowed else ""} style="margin-bottom:10px"><summary class="dim">Filters: length, age, format, hook type</summary>{rest}</details>'
    msg = f'<div class="msg">{e(message)}</div>' if message else ""
    cards = "".join(_reel_card(r, keep) for r in d["rows"])
    anchor = "r-" + re.sub(r"[^\w-]", "-", at) if at else ""
    feed = (f'<div class="feed" data-at="{e(anchor)}">{cards}</div>' if cards else '<div class="card"><div class="empty">No reel fits those filters.</div></div>')
    shown = f'<p class="dim">{len(d["rows"])} of {d["found"]} shown. Scroll, or press J and K, to move one reel at a time. Click a reel to play it.</p>'
    return page("Inspiration", "/inspiration", head + msg + chips + search + shown + feed + INSPIRE_JS)


# The server ---------------------------------------------------------------------------------

STATE_CLASS = {"ready": "tag his", "posted": "tag", "needs fixes": "tag bad", "not connected": "tag bad"}


def _hidden(**fields) -> str:
    return "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in ({"token": TOKEN} | fields).items())


def upload_page(rows: list[dict], message: str = "", confirm: dict | None = None, report: dict | None = None,
                quick: str = "") -> str:
    out = (f'<div class="msg">{e(message)}</div>' if message else "") + quick
    if report:
        head = "Checked, nothing was sent" if report["dry_run"] else "Posted"
        out += (f'<div class="card"><h2>{head}: {e(report["post"])}</h2>'
                + "".join(f'<div class="small">{_md(line)}</div>' for line in report["lines"]) + "</div>")
    if confirm:
        where = ", ".join(confirm["ready"])
        out += (f'<div class="card go"><h2>Post this now?</h2><p><b>{e(confirm["title"])}</b> ({e(confirm["post"])}) goes to <b>{e(where)}</b>.'
                f'<br><span class="dim small">{e(confirm["video"] or "")}</span></p>'
                f'<form class="f" method="post" action="/upload">{_hidden(post=confirm["post"], step="post")}'
                f'<button>Yes, post it now</button><a class="tag" href="/upload">Cancel</a></form></div>')
    body = []
    for r in rows:
        cells = "".join(
            f'<div><span class="{STATE_CLASS.get(x["state"], "tag")}">{e(p)}: {e(x["state"])}</span>'
            + (f' <a class="small" href="{e(x["url"])}">link</a>' if x.get("url") else "")
            + "".join(f'<div class="warn small">{e(q)}</div>' for q in x.get("problems", [])) + "</div>" for p, x in r["platforms"].items())
        buttons = ""
        if any(x["state"] in ("ready", "needs fixes") for x in r["platforms"].values()):
            buttons += f'<form method="post" action="/upload">{_hidden(post=r["post"], step="check")}<button class="quiet">Check</button></form>'
        if r["ready"]:
            buttons += f'<form method="post" action="/upload">{_hidden(post=r["post"], step="confirm")}<button>Post everywhere</button></form>'
        body.append(f'<tr><td class="dim small">{_day(r["date"])}<br>{e(r["post"])}</td><td>{e(r["title"])}<div class="dim small">{e(r["video"] or "")}</div></td>'
                    f'<td>{cells}</td><td class="btns">{buttons}</td></tr>')
    table = _section("Reels on the calendar", body,
                     "No reel on the calendar has anywhere left to go. A reel shows here once it is on the calendar; "
                     "`stylebrain crosspost POST` prepares it and `stylebrain connect PLATFORM` signs an account in.",
                     head="<tr><th>Day</th><th>Reel</th><th>Where it stands</th><th></th></tr>", limit=None)
    return page("Upload", "/upload", '<h1>Upload</h1><p class="dim">One finished reel to Instagram, TikTok, YouTube Shorts and Facebook. '
                                     'Nothing is sent until you press Post everywhere and then confirm. A platform that already has the video is skipped.</p>'
                                     + out + table)


def resolve_page(d: dict) -> str:
    live = d["live"]
    if live.get("problem"):
        now = f'<div class="empty">{e(live["problem"])}</div>'
    else:
        now = (f'<table><tr><th>Project</th><th>Timeline open</th><th>Page</th><th>Markers</th></tr><tr><td>{e(live["project"])}</td>'
               f'<td>{e(live["timeline"] or "none")}</td><td>{e(live["page"] or "-")}</td><td>{live["markers"]}</td></tr></table>'
               f'<div class="dim small">{len(live["timelines"])} timelines: {e(", ".join(live["timelines"][-12:]))}</div>')
    cards = ""
    for x in d["edits"]:
        parts = [f'{x["pieces"]} piece{"s" * (x["pieces"] != 1)} from {x["clips"]} clip{"s" * (x["clips"] != 1)}', f'{x["overlays"]} overlays', f'{x["sounds"]} sounds',
                 "music" if x["music"] else "no music", f'look: {x["look"] or "none"}']
        hist = "".join(f'<tr><td class="dim small">v{v["version"]}{" (now)" if v["head"] else ""}</td><td class="small">{e(v["message"])}</td>'
                       f'<td class="dim small">{e(v["time"])}</td></tr>' for v in x["history"])
        cards += (f'<div class="card"><h2>{e(x["project"])}{" · current" if x["current"] else ""}</h2>'
                  f'<p><b>{x["length"]}</b> <span class="dim">· version {x["version"]} of {x["versions"]} · {e(" · ".join(parts))}</span></p><table>{hist}</table></div>')
    if not cards:
        cards = '<div class="card"><div class="empty">No edit has been started in this folder yet (`stylebrain new`).</div></div>'
    return page("Resolve", "/resolve", '<h1>Resolve</h1><p class="dim">What is open in DaVinci Resolve on this computer, and the edits the editor holds. '
                                       f'Read only.</p><div class="card"><h2>Open in Resolve now</h2>{now}</div>{cards}')


def chat_page(items: list[dict], message: str = "") -> str:
    msg = f'<div class="msg">{e(message)}</div>' if message else ""
    rows = "".join(
        f'<div class="note"><div class="dim small">You · {e(n["at"].replace("T", " "))}</div><div>{_md(n["text"])}</div>'
        + (f'<div class="reply"><div class="dim small">Claude · {e(n["reply"]["at"].replace("T", " "))}</div>{_md(n["reply"]["text"])}</div>'
           if n.get("reply") else '<div class="dim small">not read yet</div>') + "</div>" for n in reversed(items))
    box = (f'<form class="f" method="post" action="/chat">{_hidden()}<input type="text" name="text" placeholder="A thought, a fix, a question" required>'
           f'<button>Leave note</button></form>')
    return page("Notes to Claude", "/chat", '<h1>Notes to Claude</h1><p class="dim">Leave a note while you work. Claude reads them at the morning refresh '
                                            'and answers here. For an answer right away, use the Claude app.</p>'
                                            f'{msg}<div class="card">{box}{rows or "<div class=empty>No notes yet.</div>"}</div>')



def respond(base: str | Path, method: str, path: str, form: dict | None = None, today: dt.date | None = None) -> tuple[int, str]:
    """(status, html) for one request: the whole site as a function, so tests need no socket."""
    today = today or dt.date.today()
    url = urllib.parse.urlparse(path)
    q = urllib.parse.parse_qs(url.query)
    if url.path == "/":
        return 200, home_page(next_up(base, today))
    if url.path == "/ideas":
        message = ""
        if method == "POST":
            try:
                idea = add_idea(base, (form.get("title") or [""])[0], (form.get("pillar") or ["strength"])[0], (form.get("hook") or [""])[0])
                message = f"Added: {idea['title']}. It joins the calendar's ideas at the next refresh."
            except EditError as err:
                message = str(err)
        return 200, ideas_page(content.Plan(base), q, message)
    if url.path == "/work":
        return 200, work_page(work(base, today))
    if url.path == "/calendar":
        return 200, calendar_page(calendar_rows(content.Plan(base), today, base=base))
    if url.path == "/idea":
        from . import ideaview
        try:
            return 200, idea_page(ideaview.view(base, (q.get("id") or [""])[0], today))
        except EditError as err:
            return 404, page("Idea", "/calendar", f'<h1>Idea</h1><div class="msg">{e(str(err))}</div>')
    if url.path == "/stats":
        return 200, stats_page(stats(base, today))
    if url.path == "/viral":
        return 200, viral_page(viral(base))
    if url.path == "/sounds":
        return 200, sounds_page(sounds(base))
    if url.path == "/styles":
        return 200, styles_page(styles(base))
    one = lambda k: (q.get(k) or [""])[0].strip()      # noqa: E731
    if url.path == "/effects":
        return 200, effects_page(effects_view(base, kind=one("kind"), q=one("q"), used=bool(one("used"))))
    if url.path == "/assets":
        return 200, assets_page(assets_view(base, one("kind"), one("type"), one("q"), bool(one("unused"))))
    if url.path == "/research":
        return 200, research_page(research_view(base, today=today))
    if url.path == "/outliers":
        return 200, outliers_page(outliers_view(base, int(one("days") or 60), today))
    if url.path == "/analytics":
        return 200, analytics_page(analytics.view(base, trending=viral(base)["reels"], today=today))
    form = form or {}
    field = lambda k: (form.get(k) or [""])[0]      # noqa: E731
    if method == "POST" and url.path in ("/upload", "/chat", "/inspiration") and field("token") != TOKEN:
        return 403, page("Not allowed", url.path, '<div class="msg">That button did not come from this dashboard. Reload the page and press it again.</div>')
    if url.path == "/upload":
        from . import quickpost
        message, confirm, report, shown = "", None, None, {}
        if method == "POST":
            try:
                if field("step").startswith("q-"):
                    shown = quickpost.handle(field, base)
                elif field("step") == "confirm":
                    confirm = next((r for r in uploads(base, today) if r["post"] == field("post") and r["ready"]), None)
                    message = "" if confirm else "Nothing about that reel is ready to post."
                elif field("step") in ("check", "post"):
                    report = upload(base, field("post"), dry_run=field("step") == "check")
            except EditError as err:
                message = str(err)
        kept = {"video": field("video_pick"), "video_path": field("video_path"), "caption": field("caption"),
                "title": field("title")} if field("step") == "q-check" else {}
        return 200, upload_page(uploads(base, today), message, confirm, report,
                                quickpost.section(base, _hidden, shown, form=kept))
    if url.path == "/inspiration":
        from . import inspiration
        message = ""
        if method == "POST":
            try:
                if field("do") in ("save", "unsave"):
                    inspiration.save(base, field("key"), field("do") == "save", today)
                    message = "Saved." if field("do") == "save" else "Taken out of your saved reels."
                elif field("do") == "note":
                    inspiration.note(base, field("key"), field("note"), today)
                    message = "Note kept with the reel."
            except EditError as err:
                message = str(err)
        days = one("days")
        d = inspiration.feed(base, q=one("q"), fmt=one("fmt"), hook=one("hook"), length=one("length"), creator=one("creator"),
                             days=int(days) if days.isdigit() else None, sort=one("sort") or "x", saved=bool(one("saved")), studied=bool(one("studied")), today=today)
        return 200, inspiration_page(d, message, field("key") if method == "POST" else "")
    if url.path == "/resolve":
        return 200, resolve_page(resolve_view(base))
    if url.path == "/chat":
        message = ""
        if method == "POST":
            try:
                add_note(base, field("text"))
                message = "Note left. Claude reads it at the next refresh."
            except EditError as err:
                message = str(err)
        return 200, chat_page(notes(base), message)
    return 404, page("Not found", "", '<p class="empty">No such page.</p>')


def serve(base: str | Path = ".", port: int = 8760, open_browser: bool = True) -> None:
    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, method: str) -> None:
            if method == "GET" and self.path.startswith("/preview/"):
                got = preview(base, self.path[len("/preview/"):].split("?")[0])
                self.send_response(200 if got else 404)
                self.send_header("Content-Type", got[0] if got else "text/plain")
                self.send_header("Content-Length", str(len(got[1]) if got else 0))
                self.end_headers()
                self.wfile.write(got[1] if got else b"")
                return
            if method == "GET" and self.path.split("/")[1] in ("sprite", "font", "fx", "thumb", "file"):
                found = static_file(base, self.path)
                size = found[1].stat().st_size if found else 0
                first, last = byte_range(self.headers.get("Range"), size)
                self.send_response(404 if not found else 206 if (first, last) != (0, size - 1) else 200)
                self.send_header("Content-Type", found[0] if found else "text/plain")
                self.send_header("Content-Length", str(last - first + 1 if found else 0))
                if found:
                    self.send_header("Accept-Ranges", "bytes")           # a video seeks and loops by asking for parts
                    if (first, last) != (0, size - 1):
                        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
                if found and self.path.split("/")[1] in ("sprite", "font"):
                    self.send_header("Cache-Control", "max-age=86400")
                self.end_headers()
                if found:
                    with open(found[1], "rb") as f:
                        f.seek(first)
                        try:
                            self.wfile.write(f.read(last - first + 1)) if last - first < (64 << 20) else shutil.copyfileobj(f, self.wfile)
                        except (BrokenPipeError, ConnectionError):
                            pass
                return
            form = None
            if method == "POST":
                form = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8"))
            try:
                status, body = respond(base, method, self.path, form)
            except Exception as err:       # a broken library file should show on the page, not kill the server
                status, body = 500, page("Problem", "", f'<div class="msg">{e(type(err).__name__)}: {e(str(err))}</div>')
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # noqa: N802
            self._send("GET")

        def do_POST(self):  # noqa: N802
            self._send("POST")

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)      # this computer only
    url = f"http://127.0.0.1:{port}/"
    print(f"Dashboard at {url} (Ctrl+C stops it). It reads the library each time a page loads.")
    threading.Thread(target=fetch_sprites, args=(base,), daemon=True).start()      # the game sprites, once, for his own use
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

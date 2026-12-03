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
import statistics
import http.server
import json
import urllib.parse
from pathlib import Path

from . import clipindex, content, knowledge as kb, ledger, record as rec
from .edl import EditError

PAGES = (("/", "Next up"), ("/ideas", "Idea board"), ("/work", "Work in progress"), ("/calendar", "Calendar"),
         ("/stats", "Stats"), ("/viral", "Going viral"), ("/sounds", "Sounds"), ("/styles", "Sprite styles"),
         ("/upload", "Upload"), ("/resolve", "Resolve"), ("/chat", "Notes to Claude"))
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


def next_up(base: str | Path = ".", today: dt.date | None = None) -> dict:
    """Everything the home page shows: what to film, edit, post, read and repost."""
    today = today or dt.date.today()
    plan, records = content.Plan(base), rec.load_all(base)
    index = clipindex.load(base)
    unposted = [{"idea": r["id"], "title": r["id"], "status": (r.get("score") or {}).get("tier") or "no tier", "post_on": None}
                for r in records if not r["posts"]]
    return {"today": today.isoformat(),
            "film": to_film(plan, today),
            "edit": by_status(plan, WAITING),
            "unused_clips": len(clipindex.find(index, unused=True)),
            "post": by_status(plan, READY) + unposted,
            "read": [d for r in records for d in rec.due(r, dt.datetime.combine(today, dt.time(23, 59)))],
            "repost": repost_due(ledger.load(base), today),
            "stats": stat_sheet()}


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
            from .resolve_builder import connect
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



CSS = """
:root{--bg:#12141a;--card:#1b1e27;--line:#2a2f3c;--ink:#e8eaf0;--dim:#8a91a3;--hi:#7bd88f;--warn:#f0b35a}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
nav{display:flex;flex-wrap:wrap;gap:4px;padding:10px 20px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
nav a{color:var(--dim);text-decoration:none;padding:6px 12px;border-radius:6px}nav a.on{color:var(--bg);background:var(--hi);font-weight:600}
nav b{margin-right:14px;padding:6px 0;letter-spacing:.08em}
main{padding:20px;max-width:1280px;margin:auto}h1{font-size:20px;margin:0 0 4px}h2{font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);margin:0 0 10px}
.grid{display:grid;grid-template-columns:2fr 1fr;gap:16px;align-items:start}@media(max-width:900px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:16px}
.n{float:right;color:var(--bg);background:var(--hi);border-radius:10px;padding:0 8px;font-size:12px;font-weight:700}.n.z{background:var(--line);color:var(--dim)}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:6px 8px;border-top:1px solid var(--line);vertical-align:top}th{color:var(--dim);font-weight:500;font-size:12px;border-top:0}
.dim{color:var(--dim)}.small{font-size:12px}.empty{color:var(--dim);font-style:italic}.tag{font-size:11px;border:1px solid var(--line);border-radius:4px;padding:1px 6px;color:var(--dim);white-space:nowrap}
.tag.his{color:var(--hi);border-color:var(--hi)}.warn{color:var(--warn)}
.bar{height:10px;background:var(--line);border-radius:2px;overflow:hidden;margin:3px 0 10px}.bar i{display:block;height:100%;background:var(--hi)}
.sk{display:flex;justify-content:space-between;font-size:12px;letter-spacing:.06em}.lock{opacity:.45}
form.f{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}input,select,button{font:inherit;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
input[type=text]{flex:1;min-width:200px}button{background:var(--hi);color:var(--bg);border:0;font-weight:600;cursor:pointer}
code{background:var(--bg);padding:1px 4px;border-radius:3px;font-size:12px}
.tag.bad{color:var(--warn);border-color:var(--warn)}.btns form{display:inline-block;margin:0 4px 4px 0}button.quiet{background:var(--line);color:var(--ink)}
td a{color:var(--hi)}a.tag{color:var(--dim)}a.tag{text-decoration:none}.card.go{border-color:var(--hi)}.note{border-top:1px solid var(--line);padding:10px 0}.reply{margin:8px 0 0 18px;padding-left:10px;border-left:2px solid var(--hi)}
.msg{padding:8px 12px;border-radius:6px;margin-bottom:12px;background:var(--card);border:1px solid var(--warn)}
"""


def page(title: str, here: str, body: str) -> str:
    nav = "".join(f'<a href="{u}"{" class=on" if u == here else ""}>{e(n)}</a>' for u, n in PAGES)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(title)} · Style Brain</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{CSS}</style></head>'
            f'<body><nav><b>STAT MAXING</b>{nav}</nav><main>{body}</main></body></html>')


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
    film = [f'<tr><td class="dim small">film by {_day(i["film_by"])}</td><td>{e(i["title"])}<div class="dim small">{e(i["hook"] or "")}</div></td>'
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
        f'<div class="sk lock"><span>{e(s["label"])}</span><span>LOCKED</span></div><div class="bar"></div>' if s.get("locked") else
        f'<div class="sk"><span>{e(s["label"])}</span><span>{e(s["level"])}</span></div><div class="dim small">{e(s["text"])}</div>'
        f'<div class="bar"><i style="width:{s["share"] * 100:.0f}%"></i></div>' for s in d["stats"])
    left = (_section("Film", film, "Nothing to film in this week's or next week's plan. `stylebrain plan-week` proposes one.")
            + _section("Edit", edit, "No filmed idea is waiting for a cut. Mark one filmed with `stylebrain idea-set ID --status recorded`.", foot=clips)
            + _section("Post", post, "No finished video is waiting. After an export, `stylebrain record-add RECIPE` puts it here.")
            + _section("Read", read, "No readings owed. A posted video shows here at 24 hours, 72 hours and 7 days.")
            + _section("Repost", repost, "No old hit has rested long enough, or no results are imported yet (`stylebrain ledger-import EXPORT.csv`).",
                       head='<tr><th>Reel</th><th>Reach</th><th>Size</th><th>Pull</th></tr>', limit=None))
    right = f'<div class="card"><h2>Stat sheet</h2>{stats}</div>'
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
        f'<td>{e(r["title"])}<div class="dim small">{e(r["hook"] or "")}</div>'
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


def calendar_page(plan: content.Plan, today: dt.date) -> str:
    """The existing calendar page, with the dashboard's menu on top."""
    nav = "".join(f'<a href="{u}" style="margin-right:14px;color:{"#1d1d1f;font-weight:700" if u == "/calendar" else "#666"}">{e(n)}</a>' for u, n in PAGES)
    return content.to_html(plan, today, 28).replace("<body>", f'<body><div style="margin-bottom:12px">{nav}</div>', 1)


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
        name = p["name"].capitalize()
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


# The server ---------------------------------------------------------------------------------

STATE_CLASS = {"ready": "tag his", "posted": "tag", "needs fixes": "tag bad", "not connected": "tag bad"}


def _hidden(**fields) -> str:
    return "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in ({"token": TOKEN} | fields).items())


def upload_page(rows: list[dict], message: str = "", confirm: dict | None = None, report: dict | None = None) -> str:
    out = f'<div class="msg">{e(message)}</div>' if message else ""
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
        return 200, calendar_page(content.Plan(base), today)
    if url.path == "/stats":
        return 200, stats_page(stats(base, today))
    if url.path == "/viral":
        return 200, viral_page(viral(base))
    if url.path == "/sounds":
        return 200, sounds_page(sounds(base))
    if url.path == "/styles":
        return 200, styles_page(styles(base))
    form = form or {}
    field = lambda k: (form.get(k) or [""])[0]      # noqa: E731
    if method == "POST" and url.path in ("/upload", "/chat") and field("token") != TOKEN:
        return 403, page("Not allowed", url.path, '<div class="msg">That button did not come from this dashboard. Reload the page and press it again.</div>')
    if url.path == "/upload":
        message, confirm, report = "", None, None
        if method == "POST":
            try:
                if field("step") == "confirm":
                    confirm = next((r for r in uploads(base, today) if r["post"] == field("post") and r["ready"]), None)
                    message = "" if confirm else "Nothing about that reel is ready to post."
                elif field("step") in ("check", "post"):
                    report = upload(base, field("post"), dry_run=field("step") == "check")
            except EditError as err:
                message = str(err)
        return 200, upload_page(uploads(base, today), message, confirm, report)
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
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

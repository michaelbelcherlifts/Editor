"""The dashboard: one local page that says what to work on next.

Michael, 29 Nov 2026: "start building the dashboard ... so that I can start seeing what videos I
should start working on." It shows what the editor already knows and keeps no copy of anything:
the content plan, the video records, the footage index and the ledger are read each time a page
loads. Design and order of later pages: `docs/dashboard.md`. His requirements:
`stylebrain know --scope dashboard`.

Pages (first version): Next up (home, with his stat sheet and the repost-due list), the idea
board, work in progress and the calendar. The page data comes from plain functions that tests
call without a server; `serve` puts a small `http.server` on 127.0.0.1 around them. The only
thing a page can change is the idea backlog (adding an idea). Nothing here posts anything.
"""

from __future__ import annotations

import datetime as dt
import html
import http.server
import json
import urllib.parse
from pathlib import Path

from . import clipindex, content, knowledge as kb, ledger, record as rec
from .edl import EditError

PAGES = (("/", "Next up"), ("/ideas", "Idea board"), ("/work", "Work in progress"), ("/calendar", "Calendar"))
REST_DAYS = 180       # a video is due a repost when it was posted, and last reposted, longer ago than this
REPOST_TOP = 10       # rows the repost list shows
SHOWN = 8             # rows each Next up section shows before "and N more"
HIS = "michael"       # the `source` of an idea he typed in himself; every other source is Claude's
WAITING = ("recorded",)                 # filmed, no cut yet
READY = ("edited", "approved")          # cut, not posted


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


# Pages --------------------------------------------------------------------------------------

e = html.escape

CSS = """
:root{--bg:#12141a;--card:#1b1e27;--line:#2a2f3c;--ink:#e8eaf0;--dim:#8a91a3;--hi:#7bd88f;--warn:#f0b35a}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
nav{display:flex;gap:4px;padding:10px 20px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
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


# The server ---------------------------------------------------------------------------------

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
    return 404, page("Not found", "", '<p class="empty">No such page.</p>')


def serve(base: str | Path = ".", port: int = 8760, open_browser: bool = True) -> None:
    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, method: str) -> None:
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

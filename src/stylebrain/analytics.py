"""Analytics: his reels beside videos from creators in his niche and near it, as charts for the dashboard.

"when am I going to be able to see analytics, all those graphs of other people's trending videos versus
mine? I'm talking about solely in my niche or tangential to my niche. On my dashboard." (Michael, 7 Dec 2026)

Nothing here fetches anything. His side is the hook ledger (his Instagram insights export); the other side is the
creator study (`data/creator-study/clips.csv`, YouTube Shorts with their view counts) and the reels the trend
reports noted. `view` puts them together and says what is missing; the `*_chart` functions draw plain SVG.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import math
import statistics
from pathlib import Path

from . import ledger

REPO = Path(__file__).resolve().parents[2]

# Who counts as his niche and who is only near it. `library/dashboard/niche.json` ({"slug": ["Name", "niche"|"near"]}) adds or moves creators.
CREATORS = {
    "vince": ("Vince Wilkinson", "niche"), "solidheaston": ("Solid Heaston", "niche"), "sam": ("Sam Sulek", "niche"),
    "tren": ("Tren Twins", "niche"), "cbum": ("Chris Bumstead", "niche"), "alex": ("Alex Eubank", "niche"),
    "mekluvin": ("MekLuvin", "niche"), "luka": ("Luka Hocevar", "niche"), "youngdalt": ("Young Dalt", "niche"),
    "noah": ("Noah Anderson", "near"), "jun": ("Jun Yuh", "near"), "togi": ("TOGI", "near"),
    "goodgood": ("Good Good", "near"), "japes": ("Japes", "near"),
}
GROUPS = {"you": ("You", "#d03830"), "niche": ("Your niche", "#3068b0"), "near": ("Near your niche", "#b88a00")}
BUCKETS = (("under 15 s", 0, 15), ("15 to 30 s", 15, 30), ("30 to 60 s", 30, 60), ("over 60 s", 60, 10 ** 6))
# A reel from the trend reports counts as his niche or near it when its creator, hook or format says one of these.
NICHE_WORDS = ("lift", "gym", "power", "bench", "squat", "deadlift", "strength", "strong", "physique", "bodybuild", "muscle", "bulk", "shred", "natty",
               "run", "mile", "marathon", "hyrox", "hybrid", "athlete", "workout", "training", "pr ", "kg", "lbs", "protein", "soldier", "ruck",
               "kyu", "hoplife", "bongiovanni", "hocevar", "sulek", "tren", "wilkinson", "heaston", "eubank", "laid", "divinity", "barbell", "sbd")
INK, DIM, LINE = "#404850", "#78808c", "#d0d8e0"

e = html.escape


def creators(base: str | Path = ".") -> dict:
    p = Path(base) / "library" / "dashboard" / "niche.json"
    extra = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {**CREATORS, **{k: (v[0], v[1]) for k, v in extra.items() if len(v) == 2 and v[1] in ("niche", "near")}}


def _f(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def mine(base: str | Path = ".") -> list[dict]:
    """His posted reels that have results, oldest first."""
    out, measured = [], measures(base)
    for pid, p in ledger.load(base)["posts"].items():
        r = p.get("results") or {}
        if not r.get("views") or not p.get("posted"):
            continue
        about = (p.get("about") or "").strip().splitlines()
        m = measured.get(pid) or {}
        out.append({"id": pid, "title": (about[0] if about else pid)[:80], "day": p["posted"][:10], "seconds": _f(p.get("seconds")) or m.get("seconds"),
                    "cuts": m.get("cuts_per_minute"), "first_cut": m.get("first_cut_at"),
                    "link": f"https://www.instagram.com/reel/{pid}/", **{k: r.get(k) or 0 for k in ("views", "reach", "likes", "shares", "saves", "follows")}})
    return sorted(out, key=lambda x: x["day"])


def theirs(base: str | Path = ".", repo: str | Path | None = None) -> list[dict]:
    """Every clip of the creator study that belongs to his niche or near it."""
    who = creators(base)
    p = Path(repo or REPO) / "data" / "creator-study" / "clips.csv"
    if not p.exists():
        return []
    out = []
    with p.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            views = _f(r.get("views"))
            if r.get("creator") not in who or not views:
                continue
            name, group = who[r["creator"]]
            out.append({"creator": r["creator"], "name": name, "group": group, "title": (r.get("title") or "")[:80], "views": views,
                        "subs": _f(r.get("subscribers")), "day": (r.get("published") or "")[:10], "seconds": _f(r.get("seconds")),
                        "short": r.get("format") == "short", "link": f"https://www.youtube.com/shorts/{r['id']}" if r.get("format") == "short"
                        else f"https://www.youtube.com/watch?v={r['id']}", "cuts": _f(r.get("cuts_per_minute")), "words": _f(r.get("words_per_minute")),
                        "text1": _f(r.get("text_on_frame_1")), "first_cut": _f(r.get("first_cut_at")), "vs_median": _f(r.get("reach_vs_creator_median"))})
    return out


def in_niche(reel: dict) -> bool:
    text = " ".join(str(reel.get(k) or "") for k in ("creator", "hook", "format", "why")).lower()
    return any(w in text for w in NICHE_WORDS)


# View counts read again later: which videos are moving now ---------------------------------------------

FIRST_READ = "2026-11-26"       # about when the creator study's view counts were read


def views_path(repo: str | Path | None = None) -> Path:
    return Path(repo or REPO) / "data" / "creator-study" / "views.json"


def readings(repo: str | Path | None = None) -> dict:
    """Later readings of the study's videos: {video id: [{"day", "views"}, ...]}, oldest first. Committed."""
    p = views_path(repo)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def add_readings(rows: list[dict], day: str | None = None, repo: str | Path | None = None) -> int:
    """Keep view counts read today (or on `day`). One reading a day per video; a later one that day replaces it."""
    day = day or dt.date.today().isoformat()
    have, n = readings(repo), 0
    for r in rows:
        vid, views = r.get("id"), _f(r.get("views") if r.get("views") is not None else r.get("view_count_int"))
        if not vid or not views:
            continue
        mine = [x for x in have.get(vid, []) if x["day"] != (r.get("day") or day)]
        have[vid] = sorted(mine + [{"day": r.get("day") or day, "views": int(views)}], key=lambda x: x["day"])
        n += 1
    if n:
        p = views_path(repo)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(have, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    return n


def _page(url: str) -> str:
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.8", "Cookie": "CONSENT=YES+1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def fetch_views(ids: list[str], get=None, pause: float = 1.0, log=None) -> tuple[list[dict], list[str]]:
    """Today's public view count of each video, read from its watch page by script. Returns (readings, ids that failed)."""
    import re
    import time
    get, out, failed = get or _page, [], []
    for k, vid in enumerate(ids):
        try:
            m = re.search(r'"viewCount":"(\d+)"', get(f"https://www.youtube.com/watch?v={vid}"))
            if not m:
                raise ValueError("no view count on the page")
            out.append({"id": vid, "views": int(m.group(1))})
        except Exception as err:      # a video taken down or a blocked request must not stop the rest
            failed.append(vid)
            if log:
                log(f"  {vid}: {type(err).__name__}: {err}")
            if len(failed) >= 5 and not out:
                failed += ids[k + 1:]          # nothing is getting through (no network to YouTube here): stop asking
                break
        if pause and k + 1 < len(ids):
            time.sleep(pause)
    return out, failed


def moving(base: str | Path = ".", repo: str | Path | None = None) -> list[dict]:
    """Niche and near-niche videos by views gained a day between the study's reading and the latest one, fastest first."""
    later, out = readings(repo), []
    for t in theirs(base, repo):
        got = later.get(t["link"].rsplit("/", 1)[-1].replace("watch?v=", ""))
        if not got:
            continue
        last = got[-1]
        first = got[0] if len(got) > 1 else {"day": max(FIRST_READ, t["day"] or FIRST_READ), "views": t["views"]}
        days = (dt.date.fromisoformat(last["day"]) - dt.date.fromisoformat(first["day"])).days
        if days <= 0:
            continue
        gained = last["views"] - first["views"]
        out.append({**t, "views": last["views"], "gained": gained, "days": days, "per_day": gained / days, "read": last["day"]})
    return sorted(out, key=lambda r: -r["per_day"])


# His own reels measured the way the creators' Shorts were -------------------------------------------

def measures_path(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "dashboard" / "reel-measures.json"


def measures(base: str | Path = ".") -> dict:
    p = measures_path(base)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def cut_times(text: str) -> list[float]:
    """The cut times in what ffmpeg's `select=gt(scene,..),showinfo` prints."""
    import re
    return [float(m) for m in re.findall(r"pts_time:([\d.]+)", text)]


def measure(file: str | Path, sense: float = 0.3, run=None) -> dict:
    """Length, cuts a minute and the first cut of one video, by ffmpeg alone (no looking)."""
    import subprocess
    file = Path(file)
    if run is None:
        def run(cmd):
            return subprocess.run(cmd, capture_output=True, text=True, check=False)
    probe = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(file)])
    seconds = _f((probe.stdout or "").strip())
    if not seconds:
        raise ValueError(f"cannot read the length of {file.name}")
    found = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(file), "-an", "-vf", f"scale=160:-2,select='gt(scene,{sense})',showinfo", "-f", "null", "-"])
    cuts = [t for t in cut_times(found.stderr or "") if 0.2 < t < seconds - 0.2]
    return {"seconds": round(seconds, 2), "cuts": len(cuts), "cuts_per_minute": round(60.0 * len(cuts) / seconds, 2),
            "first_cut_at": round(cuts[0], 2) if cuts else None, "file": file.name}


def post_for(name: str, ids) -> str | None:
    """Which of his posts a file is, when its name carries the post's id (the way the reel downloads are named)."""
    hits = [i for i in ids if i and i in name]
    return max(hits, key=len) if hits else None


def measure_all(files: list[str | Path], base: str | Path = ".", post: str | None = None, again: bool = False, run=None) -> dict:
    """Measure reel files and keep the numbers by post id. A file whose post cannot be told is named, not guessed."""
    have, ids = measures(base), list(ledger.load(base)["posts"])
    made, unknown, failed = [], [], []
    for f in files:
        pid = post or post_for(Path(f).name, ids)
        if not pid:
            unknown.append(Path(f).name)
            continue
        if pid in have and not again:
            continue
        try:
            have[pid] = {**measure(f, run=run), "measured": dt.date.today().isoformat()}
            made.append(pid)
        except Exception as err:      # one unreadable file must not stop the rest
            failed.append(f"{Path(f).name}: {err}")
    if made:
        p = measures_path(base)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(have, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"made": made, "unknown": unknown, "failed": failed, "total": len(have)}


def _quart(vals: list[float]) -> tuple[float, float, float]:
    vals = sorted(vals)
    if len(vals) < 4:
        return vals[0], statistics.median(vals), vals[-1]
    q = statistics.quantiles(vals, n=4)
    return q[0], q[1], q[2]


def followers(base: str | Path = ".") -> float | None:
    """His Instagram follower count where `stats-set instagram --followers N` has been run."""
    p = Path(base) / "library" / "dashboard" / "accounts.json"
    if not p.exists():
        return None
    rows = json.loads(p.read_text()).get("instagram") or []
    last = rows[-1] if isinstance(rows, list) and rows else rows if isinstance(rows, dict) else None
    return _f((last or {}).get("followers")) if last else None


def view(base: str | Path = ".", repo: str | Path | None = None, trending: list[dict] | None = None, today: dt.date | None = None) -> dict:
    """Everything the Analytics page shows, and the list of what it cannot show yet."""
    today = today or dt.date.today()
    me, them, fol = mine(base), theirs(base, repo), followers(base)
    rows = []
    if me:
        lo, mid, hi = _quart([m["views"] for m in me])
        rows.append({"slug": "you", "name": "You (Instagram)", "group": "you", "n": len(me), "p25": lo, "median": mid, "p75": hi,
                     "best": max(m["views"] for m in me), "per_follower": mid / fol if fol else None})
    by: dict[str, list[dict]] = {}
    for t in them:
        by.setdefault(t["creator"], []).append(t)
    for slug, clips in by.items():
        lo, mid, hi = _quart([c["views"] for c in clips])
        subs = next((c["subs"] for c in clips if c["subs"]), None)
        rows.append({"slug": slug, "name": clips[0]["name"], "group": clips[0]["group"], "n": len(clips), "p25": lo, "median": mid, "p75": hi,
                     "best": max(c["views"] for c in clips), "per_follower": mid / subs if subs else None})
    rows.sort(key=lambda r: -r["median"])
    niche = [t for t in them if t["group"] == "niche" and t["short"]]
    buckets = []
    for label, a, b in BUCKETS:
        mine_in = [m for m in me if m["seconds"] is not None and a <= m["seconds"] < b]
        niche_in = [t for t in niche if t["seconds"] is not None and a <= t["seconds"] < b]
        buckets.append({"label": label, "you": len(mine_in), "niche": len(niche_in),
                        "you_share": len(mine_in) / len(me) if me else 0.0, "niche_share": len(niche_in) / len(niche) if niche else 0.0,
                        "you_median": statistics.median(m["views"] for m in mine_in) if mine_in else None,
                        "niche_median": statistics.median(t["views"] for t in niche_in) if niche_in else None})
    ranked = sorted((t for t in niche if t["vs_median"] is not None), key=lambda t: -t["vs_median"])
    hits, rest = ranked[:len(ranked) // 4], ranked[len(ranked) // 4:]          # the top quarter against each creator's own usual video

    def mid_of(clips: list[dict], key: str):
        vals = [c[key] for c in clips if c.get(key) is not None]
        return statistics.median(vals) if vals else None

    traits = [{"what": label, "hits": mid_of(hits, key), "rest": mid_of(rest, key), "you": mid_of(me, key), "unit": unit}
              for label, key, unit in (("Length", "seconds", "s"), ("Cuts a minute", "cuts", ""), ("Words a minute", "words", ""), ("First cut at", "first_cut", "s"))]
    months: dict[str, list[float]] = {}
    for m in me:
        months.setdefault(m["day"][:7], []).append(m["views"])
    missing = []
    if not me:
        missing.append("Your reels: no insights are in the ledger on this computer (ledger-import with your Instagram export).")
    else:
        last = dt.date.fromisoformat(me[-1]["day"])
        if (today - last).days > 14:
            missing.append(f"Your newest reel here is from {last.strftime('%d %b %Y')}. A fresh Instagram insights export brings the charts up to date.")
    if not them:
        missing.append("The creator study (data/creator-study/clips.csv) is not on this computer.")
    else:
        newest = max(t["day"] for t in them if t["day"])
        missing.append(f"The other creators' numbers are YouTube Shorts views, last read around {dt.date.fromisoformat(newest).strftime('%d %b %Y')}; "
                       "yours are Instagram views. Instagram shows the public only likes and shares, so their reels cannot be read the same way.")
    if fol is None:
        missing.append("Your follower count (stats-set instagram --followers N), which the views-per-follower chart needs for your row.")
    missing.append("Your YouTube, TikTok and Facebook numbers: no exports from those apps yet.")
    cut_n = sum(1 for m in me if m.get("cuts") is not None)
    if cut_n < len(me):
        missing.append(f"Cuts a minute and first cut are measured for {cut_n} of your {len(me)} reels (reel-measure FILES reads the rest from the reel files). "
                       "Words a minute for your reels are not measured yet.")
    else:
        missing.append("Words a minute for your own reels are not measured yet.")
    now = moving(base, repo)
    if not now:
        missing.append("Which niche videos are gaining views right now: the view counts have been read once only (creator-views reads them again, on a computer that can reach YouTube).")
    elif len(now) < len(them):
        missing.append(f"Views gained a day is known for {len(now)} of the {len(them)} videos so far (creator-views reads the rest, on a computer that can reach YouTube).")
    recent = [m for m in me if (today - dt.date.fromisoformat(m["day"])).days <= 60]
    return {"moving": now, "my_recent_per_day": statistics.median(m["views"] / max((today - dt.date.fromisoformat(m["day"])).days, 1) for m in recent) if recent else None,
            "mine": me, "theirs": them, "creators": rows, "buckets": buckets, "traits": traits, "hits": len(hits), "rest": len(rest),
            "months": [{"month": k, "n": len(v), "median": statistics.median(v)} for k, v in sorted(months.items())],
            "niche_median": statistics.median(t["views"] for t in niche) if niche else None,
            "trending": [r for r in trending or [] if in_niche(r)], "followers": fol, "missing": missing}


# Drawing ---------------------------------------------------------------------------------------------

def short(v: float | None) -> str:
    """12,400 as 12.4K."""
    if v is None:
        return "-"
    for cut, mark in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= cut:
            n = v / cut
            return f"{n:.0f}{mark}" if n >= 100 else f"{n:.1f}".rstrip("0").rstrip(".") + mark
    return f"{v:.0f}" if v >= 10 or v == int(v) else f"{v:.2g}" if v < 0.1 else f"{v:.2f}".rstrip("0").rstrip(".")


def _log(v: float, lo: float, hi: float) -> float:
    v = min(max(v, lo), hi)
    return (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))


def _decades(lo: float, hi: float) -> list[float]:
    out, v = [], 10 ** math.ceil(math.log10(lo) - 1e-9)
    while v <= hi * 1.0001:
        out.append(v)
        v *= 10
    return out


def _bounds(vals: list[float]) -> tuple[float, float]:
    vals = [v for v in vals if v and v > 0] or [1.0, 10.0]
    return 10 ** math.floor(math.log10(min(vals))), 10 ** math.ceil(math.log10(max(vals)) + 1e-9)


def _svg(w: int, h: int, inner: str, label: str) -> str:
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}" style="width:100%;max-width:{round(w * 1.3)}px;height:auto;display:block" '
            f'font-family="inherit" font-size="11">{inner}</svg>')


def legend(groups: tuple[str, ...]) -> str:
    return '<div class="legend">' + "".join(f'<span><i style="background:{GROUPS[g][1]}"></i>{e(GROUPS[g][0])}</span>' for g in groups) + "</div>"


def range_chart(rows: list[dict], key: str = "median", lo_key: str | None = "p25", hi_key: str | None = "p75", unit: str = "views") -> str:
    """One row per creator: a dot at the middle video and a bar over the middle half, on a scale where each step is ten times the last."""
    rows = [r for r in rows if r.get(key)]
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: -r[key])
    lo, hi = _bounds([r[k] for r in rows for k in (key, lo_key, hi_key) if k and r.get(k)])
    left, right, top, step, w = 150, 64, 22, 24, 760
    plot = w - left - right
    h = top + step * len(rows) + 8
    out = []
    for v in _decades(lo, hi):
        x = left + plot * _log(v, lo, hi)
        out.append(f'<line x1="{x:.1f}" y1="{top - 4}" x2="{x:.1f}" y2="{h - 6}" stroke="{LINE}"/>'
                   f'<text x="{x:.1f}" y="12" text-anchor="middle" fill="{DIM}">{short(v)}</text>')
    for k, r in enumerate(rows):
        y = top + step * k + step / 2
        colour = GROUPS[r["group"]][1]
        x = left + plot * _log(r[key], lo, hi)
        tip = f'{r["name"]}: middle video {short(r[key])} {unit}'
        if lo_key and r.get(lo_key) and r.get(hi_key):
            a, b = left + plot * _log(r[lo_key], lo, hi), left + plot * _log(r[hi_key], lo, hi)
            out.append(f'<rect x="{a:.1f}" y="{y - 3:.1f}" width="{max(b - a, 2):.1f}" height="6" rx="3" fill="{colour}" opacity=".35"/>')
            tip += f', middle half {short(r[lo_key])} to {short(r[hi_key])}'
        tip += f', {r["n"]} videos'
        bold = ' font-weight="700"' if r["group"] == "you" else ""
        out.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" fill="{INK}"{bold}>{e(r["name"])}</text>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{colour}" stroke="#fff" stroke-width="2"/>'
                   f'<text x="{w - right + 8}" y="{y + 4:.1f}" fill="{INK}"{bold}>{short(r[key])}</text>'
                   f'<rect x="0" y="{y - step / 2:.1f}" width="{w}" height="{step}" fill="transparent"><title>{e(tip)}</title></rect>')
    return _svg(w, h, "".join(out), f"{unit} per video by creator")


def scatter_chart(me: list[dict], them: list[dict], max_seconds: float = 90.0) -> str:
    """Every video as a dot: how long it is against how many views it got."""
    pts = [(t["seconds"], t["views"], t["group"], f'{t["name"]}: {t["title"]}') for t in them if t["seconds"] and t["short"]]
    pts += [(m["seconds"], m["views"], "you", f'You: {m["title"]}') for m in me if m["seconds"]]      # his dots are drawn last, on top
    if not pts:
        return ""
    lo, hi = _bounds([p[1] for p in pts])
    left, right, top, bottom, w, h = 52, 16, 12, 34, 760, 340
    pw, ph = w - left - right, h - top - bottom
    out = []
    for v in _decades(lo, hi):
        y = top + ph * (1 - _log(v, lo, hi))
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{w - right}" y2="{y:.1f}" stroke="{LINE}"/><text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" fill="{DIM}">{short(v)}</text>')
    for s in range(0, int(max_seconds) + 1, 15):
        x = left + pw * s / max_seconds
        out.append(f'<text x="{x:.1f}" y="{h - bottom + 16}" text-anchor="middle" fill="{DIM}">{s if s < max_seconds else f"{s}+"} s</text>')
    out.append(f'<text x="{left + pw / 2:.1f}" y="{h - 4}" text-anchor="middle" fill="{DIM}">length of the video</text>')
    for sec, views, group, tip in pts:
        x, y = left + pw * min(sec, max_seconds) / max_seconds, top + ph * (1 - _log(views, lo, hi))
        r, op = (4.5, ".9") if group == "you" else (4, ".55")
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{GROUPS[group][1]}" fill-opacity="{op}" stroke="#fff" stroke-width="1">'
                   f'<title>{e(tip)} ({short(views)} views, {sec:.0f} s)</title></circle>')
    return _svg(w, h, "".join(out), "views against length")


def timeline_chart(me: list[dict], reference: float | None = None, window: int = 9) -> str:
    """His reels over time, a line through the middle of each run of them, and the niche's middle Short as a dashed line."""
    if len(me) < 2:
        return ""
    days = [dt.date.fromisoformat(m["day"]).toordinal() for m in me]
    d0, d1 = min(days), max(days) + 1
    lo, hi = _bounds([m["views"] for m in me] + ([reference] if reference else []))
    left, right, top, bottom, w, h = 52, 110, 12, 26, 760, 300
    pw, ph = w - left - right, h - top - bottom
    X = lambda d: left + pw * (d - d0) / max(d1 - d0, 1)
    Y = lambda v: top + ph * (1 - _log(v, lo, hi))
    out = []
    for v in _decades(lo, hi):
        out.append(f'<line x1="{left}" y1="{Y(v):.1f}" x2="{w - right}" y2="{Y(v):.1f}" stroke="{LINE}"/>'
                   f'<text x="{left - 8}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="{DIM}">{short(v)}</text>')
    day = dt.date.fromordinal(d0).replace(day=1)
    while day.toordinal() <= d1:
        if day.toordinal() >= d0:
            out.append(f'<text x="{X(day.toordinal()):.1f}" y="{h - 8}" text-anchor="middle" fill="{DIM}">{day.strftime("%b")}</text>')
        day = (day.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    if reference:
        out.append(f'<line x1="{left}" y1="{Y(reference):.1f}" x2="{w - right}" y2="{Y(reference):.1f}" stroke="{GROUPS["niche"][1]}" stroke-width="2" stroke-dasharray="6 4"/>'
                   f'<text x="{w - right + 6}" y="{Y(reference) - 2:.1f}" fill="{INK}">niche middle</text>'
                   f'<text x="{w - right + 6}" y="{Y(reference) + 11:.1f}" fill="{DIM}">Short, {short(reference)}</text>')
    for m, d in zip(me, days):
        out.append(f'<circle cx="{X(d):.1f}" cy="{Y(m["views"]):.1f}" r="3.5" fill="{GROUPS["you"][1]}" fill-opacity=".45">'
                   f'<title>{e(m["day"])}: {e(m["title"])} ({short(m["views"])} views)</title></circle>')
    half = window // 2
    line = [(X(days[k]), Y(statistics.median(m["views"] for m in me[max(0, k - half):k + half + 1]))) for k in range(len(me))]
    out.append('<polyline fill="none" stroke="{}" stroke-width="2" stroke-linejoin="round" points="{}"/>'.format(
        GROUPS["you"][1], " ".join(f"{x:.1f},{y:.1f}" for x, y in line)))
    lx, ly = line[-1]
    out.append(f'<text x="{lx + 8:.1f}" y="{ly + 4:.1f}" fill="{INK}" font-weight="700">your middle reel</text>')
    return _svg(w, h, "".join(out), "your views over time")


def bucket_chart(buckets: list[dict]) -> str:
    """Share of videos at each length, his beside the niche's, with the middle video's views written on each bar."""
    if not any(b["you"] or b["niche"] for b in buckets):
        return ""
    left, top, bottom, w, h = 40, 22, 30, 760, 260
    pw, ph = w - left - 10, h - top - bottom
    top_share = max(max(b["you_share"], b["niche_share"]) for b in buckets) or 1.0
    ceil = math.ceil(top_share * 10) / 10
    out = []
    for k in range(0, int(ceil * 10) + 1, 2 if ceil > 0.5 else 1):
        y = top + ph * (1 - k / 10 / ceil)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{w - 10}" y2="{y:.1f}" stroke="{LINE}"/><text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" fill="{DIM}">{k * 10}%</text>')
    slot = pw / len(buckets)
    bw = min(70.0, slot / 2 - 14)
    for k, b in enumerate(buckets):
        cx = left + slot * (k + 0.5)
        for side, who in ((-1, "you"), (1, "niche")):
            share, mid, n = b[f"{who}_share"], b[f"{who}_median"], b[who]
            bh = ph * share / ceil
            x = cx + (side * (bw / 2 + 1)) - bw / 2
            y = top + ph - bh
            tip = f'{GROUPS[who][0]}, {b["label"]}: {n} videos ({share:.0%}), middle video {short(mid)} views'
            if bh >= 1:
                out.append(f'<path d="M{x:.1f},{top + ph:.1f} V{y + min(4, bh):.1f} q0,-{min(4, bh):.1f} {min(4, bh):.1f},-{min(4, bh):.1f} H{x + bw - min(4, bh):.1f} '
                           f'q{min(4, bh):.1f},0 {min(4, bh):.1f},{min(4, bh):.1f} V{top + ph:.1f} Z" fill="{GROUPS[who][1]}"><title>{e(tip)}</title></path>')
            if n:
                out.append(f'<text x="{x + bw / 2:.1f}" y="{y - 5:.1f}" text-anchor="middle" fill="{INK}">{short(mid)}</text>')
        out.append(f'<text x="{cx:.1f}" y="{h - 10}" text-anchor="middle" fill="{INK}">{e(b["label"])}</text>')
    return _svg(w, h, "".join(out), "share of videos by length")


def bar_rows(rows: list[dict], key: str, unit: str, top: int = 12) -> str:
    """Horizontal bars from zero, biggest first: one row per video."""
    rows = [r for r in rows if r.get(key) and r[key] > 0][:top]
    if not rows:
        return ""
    left, right, step, w = 300, 70, 26, 760
    plot, peak = w - left - right, max(r[key] for r in rows)
    out = []
    for k, r in enumerate(rows):
        y = 6 + step * k
        bw = max(plot * r[key] / peak, 2)
        rad = min(4.0, bw / 2)
        label = f'{r["name"]}: {r["title"]}'
        short_label = label if len(label) <= 44 else label[:43] + "…"
        tip = f'{label} ({short(r[key])} {unit}; {short(r["views"])} views now, {short(r["gained"])} gained in {r["days"]} days)'
        out.append(f'<text x="{left - 10}" y="{y + 14}" text-anchor="end" fill="{INK}">{e(short_label)}</text>'
                   f'<path d="M{left},{y + 3} H{left + bw - rad:.1f} q{rad:.1f},0 {rad:.1f},{rad:.1f} V{y + 17 - rad:.1f} q0,{rad:.1f} -{rad:.1f},{rad:.1f} H{left} Z" '
                   f'fill="{GROUPS[r["group"]][1]}"><title>{e(tip)}</title></path>'
                   f'<text x="{left + bw + 8:.1f}" y="{y + 14}" fill="{INK}">{short(r[key])}</text>')
    return _svg(w, 12 + step * len(rows), "".join(out), f"{unit} by video")


def month_chart(months: list[dict]) -> str:
    """The middle reel's views in each month he posted."""
    if not months:
        return ""
    left, top, bottom, w, h = 52, 20, 26, 760, 220
    pw, ph = w - left - 10, h - top - bottom
    peak = max(m["median"] for m in months)
    mag = 10 ** math.floor(math.log10(peak))
    ceil = next(k * mag for k in (1, 2, 4, 8, 10) if k * mag >= peak)
    out = []
    for k in range(5):
        v = ceil * k / 4
        y = top + ph * (1 - k / 4)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{w - 10}" y2="{y:.1f}" stroke="{LINE}"/><text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" fill="{DIM}">{short(v)}</text>')
    slot = pw / len(months)
    bw = min(44.0, slot - 8)
    for k, m in enumerate(months):
        x, bh = left + slot * (k + 0.5) - bw / 2, ph * m["median"] / ceil
        r = min(4.0, bh)
        name = dt.date.fromisoformat(m["month"] + "-01").strftime("%b")
        out.append(f'<path d="M{x:.1f},{top + ph:.1f} V{top + ph - bh + r:.1f} q0,-{r:.1f} {r:.1f},-{r:.1f} H{x + bw - r:.1f} q{r:.1f},0 {r:.1f},{r:.1f} V{top + ph:.1f} Z" '
                   f'fill="{GROUPS["you"][1]}"><title>{name}: middle reel {short(m["median"])} views, {m["n"]} reels</title></path>'
                   f'<text x="{x + bw / 2:.1f}" y="{h - 9}" text-anchor="middle" fill="{DIM}">{name}</text>'
                   f'<text x="{x + bw / 2:.1f}" y="{top + ph - bh - 5:.1f}" text-anchor="middle" fill="{INK}">{short(m["median"])}</text>')
    return _svg(w, h, "".join(out), "your middle reel each month")

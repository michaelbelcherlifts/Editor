"""The research log: when each research stream last ran and what it found, per video.

Michael, 7 Dec 2026: "I also want to be able to see the last time that the auto scroller / research
has been ran and what it's telling me about a video."

Several things research for him on a schedule: the burner Instagram auto-scroller (trend reports),
the growth research rounds, the editing-technique rounds and the effects rounds. Each writes one
line here when a run ends (`stylebrain research-log STREAM "what it found" --video IDEA ...`), in
`library/research/runs.json` (not committed). Runs made before the log existed are read from what
they left behind: the trend reports in `library/trends/`, the round commits in this repository, and
the days ideas from research were added to the plan.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import time
from pathlib import Path

from .edl import EditError

STREAMS = {       # stream: (name on the dashboard, what it does)
    "burner": ("Instagram auto-scroller", "Scrolls the Reels tab on the burner account and writes a trend report."),
    "growth": ("Growth research", "Studies creators and trends for the road to 300K and feeds ideas to the calendar."),
    "technique": ("Editing technique research", "Measures how good edits are timed and writes the how-to notes."),
    "effects": ("Effects library rounds", "Studies creators' effects and builds new ones into the arsenal."),
}
REPO = Path(__file__).resolve().parents[2]
_git: dict = {"at": 0.0, "rows": []}


def path(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "research" / "runs.json"


def load(base: str | Path = ".") -> list[dict]:
    p = path(base)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def log(stream: str, summary: str, *, findings=(), videos=(), report: str = "", at: str | None = None,
        base: str | Path = ".") -> dict:
    """Write down one finished run: what it found, and which ideas or videos it speaks to."""
    stream, summary = stream.strip().lower(), " ".join(summary.split())
    if not re.fullmatch(r"[a-z][a-z0-9-]*", stream):
        raise EditError(f"a stream is one word, such as: {', '.join(STREAMS)}")
    if not summary:
        raise EditError("say in one line what the run found (or that it found nothing new)")
    row = {"stream": stream, "at": at or dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "summary": summary,
           "findings": [" ".join(f.split()) for f in findings if f.strip()], "videos": [v.strip() for v in videos if v.strip()],
           "report": report.strip()}
    rows = load(base) + [row]
    p = path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return row


def _report_time(title: str, day: str) -> str:
    """"... session 2 (15:47 to 16:07 UTC, daily run)" as the time the session ended."""
    m = re.search(r"(\d{1,2}):(\d{2})\s*(?:to|-|–)\s*(\d{1,2}):(\d{2})\s*UTC", title) or re.search(r"()()(\d{1,2}):(\d{2})\s*UTC", title)
    return f"{day}T{int(m.group(3)):02d}:{m.group(4)}+00:00" if m else day


def from_reports(base: str | Path = ".") -> list[dict]:
    """Every trend report on this computer as a run of the auto-scroller."""
    from . import dashboard
    out = []
    for rep in dashboard.reports(base, limit=1000):
        if not rep["date"]:
            continue
        moving = rep["sections"].get("what's moving") or []
        first = re.sub(r"\*\*|_", "", moving[0]) if moving else ""
        ideas = rep["sections"].get("ideas") or []
        out.append({"stream": "burner", "at": _report_time(rep["title"], rep["date"]),
                    "summary": first or f"{len(rep['reels'])} reels noted", "findings": [re.sub(r"\*\*", "", x) for x in moving[1:4]],
                    "videos": [], "ideas": [re.sub(r"\*\*", "", x) for x in ideas], "report": rep["name"], "reels": len(rep["reels"]),
                    "derived": True})
    return out


def from_git(repo: str | Path | None = None, limit: int = 400) -> list[dict]:
    """The research rounds merged into this repository: "Round 96: ..." (technique) and "... (round 84)" (effects)."""
    if time.time() - _git["at"] < 300 and _git.get("repo") == str(repo or REPO):
        return _git["rows"]
    rows = []
    try:
        out = subprocess.run(["git", "-C", str(repo or REPO), "log", f"-{limit}", "--format=%cI\t%s"], capture_output=True, text=True, timeout=10)
        lines = out.stdout.splitlines() if out.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        lines = []
    for raw in lines:
        when, _, subject = raw.partition("\t")
        subject = re.sub(r"\s*\(#\d+\)\s*$", "", subject)
        m = re.match(r"(?i)round\s+(\d+):\s*(.+)", subject)
        fx = re.match(r"(?i)(.+?)\s*\(round\s+(\d+)\)$", subject)
        if m:
            rows.append({"stream": "technique", "at": when, "summary": m.group(2), "round": int(m.group(1)), "findings": [], "videos": [],
                         "report": "", "derived": True})
        elif fx:
            rows.append({"stream": "effects", "at": when, "summary": fx.group(1), "round": int(fx.group(2)), "findings": [], "videos": [],
                         "report": "", "derived": True})
    _git.update(at=time.time(), rows=rows, repo=str(repo or REPO))
    return rows


def from_plan(base: str | Path = ".") -> list[dict]:
    """Days on which research put ideas in the plan, as growth research runs (a day, not a time)."""
    from . import content
    try:
        ideas = content.Plan(base).ideas
    except (EditError, ValueError, OSError):
        return []
    days: dict[str, list[dict]] = {}
    for i in ideas:
        if i.get("added") and i.get("source") not in (None, "", "own", "michael"):
            days.setdefault(i["added"], []).append(i)
    return [{"stream": "growth", "at": day, "summary": f"{len(got)} idea{'s' if len(got) != 1 else ''} added to the plan",
             "findings": [f"{i['title']} ({i['id']})" for i in got[:6]] + ([f"and {len(got) - 6} more"] if len(got) > 6 else []),
             "videos": [i["id"] for i in got], "report": "", "derived": True} for day, got in days.items()]


def runs(base: str | Path = ".", repo: str | Path | None = None) -> list[dict]:
    """Every run known, logged or read from what it left, newest first. A logged run replaces the one read for the same report."""
    logged = load(base)
    named = {r["report"] for r in logged if r.get("report")}
    days = {(r["stream"], r["at"][:10]) for r in logged}
    rows = (logged + [r for r in from_reports(base) if r["report"] not in named] + from_git(repo)
            + [r for r in from_plan(base) if (r["stream"], r["at"]) not in days])
    return sorted(rows, key=lambda r: _when(r["at"]), reverse=True)


def _when(text: str) -> dt.datetime:
    try:
        d = dt.datetime.fromisoformat(text)
    except ValueError:
        return dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def ago(text: str, now: dt.datetime | None = None) -> str:
    """"3 hours ago", "2 days ago": how long since a run, in words."""
    now = now or dt.datetime.now(dt.timezone.utc)
    secs = (now - _when(text)).total_seconds()
    if len(text) <= 10:      # a day with no time
        days = (now.date() - _when(text).date()).days
        return "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
    if secs < 90 * 60:
        return f"{max(1, round(secs / 60))} min ago"
    if secs < 36 * 3600:
        return f"{round(secs / 3600)} hours ago"
    return f"{round(secs / 86400)} days ago"


def streams(base: str | Path = ".", repo: str | Path | None = None, now: dt.datetime | None = None) -> list[dict]:
    """Each stream: when it last ran, how many runs are known, and its latest runs."""
    all_runs = runs(base, repo)
    out = []
    for key in list(STREAMS) + sorted({r["stream"] for r in all_runs} - set(STREAMS)):
        mine = [r for r in all_runs if r["stream"] == key]
        name, about = STREAMS.get(key, (key.replace("-", " ").capitalize(), ""))
        out.append({"stream": key, "name": name, "about": about, "runs": len(mine), "last": mine[0]["at"] if mine else None,
                    "ago": ago(mine[0]["at"], now) if mine else None, "latest": mine[:5]})
    return out


def by_video(plan, base: str | Path = ".", repo: str | Path | None = None, today: dt.date | None = None) -> list[dict]:
    """What research says about each video: every idea research put in the plan or a run named, with its evidence.

    Scheduled videos come first, soonest first, then the newest ideas."""
    today = today or dt.date.today()
    named: dict[str, list[dict]] = {}
    for r in runs(base, repo):
        if r.get("derived"):
            continue
        for v in r.get("videos") or []:
            named.setdefault(v, []).append(r)
    out = []
    for i in plan.ideas:
        from_research = i.get("source") not in (None, "", "own", "michael")
        said = named.get(i["id"], [])
        if not said and not (from_research and (i.get("note") or "").strip()):
            continue
        if i.get("status") in ("posted", "dropped"):
            continue
        post_on = plan._first_date(i["id"])
        out.append({"id": i["id"], "title": i["title"], "hook": i.get("hook"), "source": i.get("source"), "added": i.get("added"),
                    "status": i.get("status"), "post_on": post_on, "note": (i.get("note") or "").strip(), "one_off": bool(i.get("one_off")),
                    "runs": said})
    soon = lambda r: r["post_on"] and r["post_on"] >= today.isoformat()      # noqa: E731
    return sorted(out, key=lambda r: (not soon(r), r["post_on"] if soon(r) else "", "" if soon(r) else _neg(r["added"]), r["id"]))


def _neg(day: str | None) -> str:
    """A sort key that puts the newest day first among strings."""
    return "".join(chr(255 - ord(c)) for c in (day or "0000-00-00"))

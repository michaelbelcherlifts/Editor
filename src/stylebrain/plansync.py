"""The content plan without reading or rewriting the whole file.

The plan (`library/content/plan.json`) passed 300 KB, and every research round read it, copied it to a
`plan.before-NAME.json` backup in the shared project folder and wrote it back: over a hundred backups, 21 MB,
each one a line in every thread's file list. These commands replace that by hand work:

- `plan-brief`: the plan in about thirty lines (counts, the next two weeks, the newest ideas).
- `idea-find WORDS`: the ideas most like some words, so a round checks for a duplicate without listing all.
- `plan-sync pull` / `plan-sync push`: the shared copy fetched and sent back. A push first checks that
  nobody else changed the shared copy since the pull (two rounds used to overwrite each other), and files
  the copy it replaces in ONE zip of backups (`plan-backups.zip`), keeping the newest 200.
- `plan-sync pack`: the old loose `plan.before-*.json` files moved into that zip.
- `trend-stale`: trend ideas still waiting to be posted whose newest dated evidence is old, so a round
  re-checks them (or drops them) without reading every note.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import zipfile
from pathlib import Path

from .edl import EditError

SHARED = Path("/mnt/project-files/content-calendar")
ZIP = "plan-backups.zip"
KEEP = 200          # copies kept in the zip (about 40 KB each once packed)
STATE = Path(".stylebrain") / "plan-sync.json"


def _sha(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9']+", (text or "").lower()) if len(t) > 2}


def find(plan, words: str, limit: int = 8) -> list[tuple[float, dict]]:
    """Ideas most like `words`: the share of the words found in an idea's title, hook and note."""
    want = _tokens(words)
    if not want:
        raise EditError("give some words to look for")
    out = []
    for i in plan.ideas:
        title = _tokens(i.get("title", "") + " " + (i.get("hook") or ""))
        rest = _tokens(i.get("note") or "")
        score = (len(want & title) + 0.4 * len((want & rest) - title)) / len(want)
        if score >= 0.34:
            out.append((round(score, 2), i))
    return sorted(out, key=lambda p: -p[0])[:limit]


def find_text(plan, words: str, limit: int = 8) -> str:
    hits = find(plan, words, limit)
    if not hits:
        return f"Nothing in the {len(plan.ideas)} ideas is like \"{words}\"."
    lines = [f"{len(hits)} idea(s) like \"{words}\" (1.00 = every word is in the title or hook):"]
    lines += [f"  {s:.2f}  {i['id']:<5}{i['status']:<10}{i['pillar']:<9}{i['title'][:90]}" for s, i in hits]
    if hits[0][0] >= 0.75:
        lines.append(f"  {hits[0][1]['id']} is close: change it with `idea-set {hits[0][1]['id']}` in place of adding a new one.")
    return "\n".join(lines)


def brief(plan, today: dt.date | None = None, newest: int = 6) -> str:
    """The plan in a screenful: what a round needs before it adds or moves anything."""
    today = today or dt.date.today()
    ideas, posts = plan.ideas, plan.posts

    def tally(key):
        out: dict = {}
        for i in ideas:
            out[i.get(key) or "none"] = out.get(i.get(key) or "none", 0) + 1
        return ", ".join(f"{k} {n}" for k, n in sorted(out.items(), key=lambda p: -p[1]))

    lines = [f"{len(ideas)} ideas (last id {ideas[-1]['id'] if ideas else 'none'}), {len(posts)} posts on the calendar.",
             f"  by status: {tally('status')}", f"  by pillar: {tally('pillar')}", f"  by source: {tally('source')}"]
    soon = sorted((p for p in posts if today.isoformat() <= str(p.get("date", "")) <= (today + dt.timedelta(days=14)).isoformat()),
                  key=lambda p: (p["date"], p.get("time") or ""))
    lines.append(f"Next 14 days: {len(soon)} posts.")
    by_id = {i["id"]: i for i in ideas}
    for p in soon:
        idea = by_id.get(p.get("idea"), {})
        lines.append(f"  {p['date']}  {p['id']:<5}{p.get('format', idea.get('format', '')):<9}{(idea.get('title') or p.get('title') or '')[:70]}"
                     + (f"  [{p.get('status')}]" if p.get("status") else ""))
    held = [i for i in ideas if i.get("hold")]
    if held:
        lines.append(f"On hold: {len(held)} (" + ", ".join(i["id"] for i in held[:12]) + (" ..." if len(held) > 12 else "") + ")")
    lines.append(f"Newest {min(newest, len(ideas))} ideas:")
    lines += [f"  {i['id']:<5}{i.get('added', ''):<11}{i['pillar']:<9}{i['title'][:80]}" for i in ideas[-newest:]]
    lines.append("Look for a duplicate with `idea-find WORDS`; add with `idea-add`, change with `idea-set ID`. Do not open plan.json.")
    return "\n".join(lines)


# ---------------------------------------------------------------- trend ideas whose evidence is old

_MONTHS = {m: n for n, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DMY = re.compile(r"\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(20\d\d)\b", re.I)
_MY = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(20\d\d)\b", re.I)
_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")


def note_dates(text: str) -> list[dt.date]:
    """Every date written in a note: '7 Dec 2026', '2026-12-07', or 'Nov 2026' (read as the month's last day)."""
    out = []
    for d, m, y in _DMY.findall(text or ""):
        try:
            out.append(dt.date(int(y), _MONTHS[m[:3].lower()], int(d)))
        except ValueError:
            pass
    for y, m, d in _ISO.findall(text or ""):
        try:
            out.append(dt.date(int(y), int(m), int(d)))
        except ValueError:
            pass
    stripped = _DMY.sub(" ", text or "")
    for m, y in _MY.findall(stripped):
        month = _MONTHS[m[:3].lower()]
        nxt = dt.date(int(y) + (month == 12), month % 12 + 1, 1)
        out.append(nxt - dt.timedelta(days=1))
    return out


def stale(plan, days: int = 14, today: dt.date | None = None) -> list[dict]:
    """Trend ideas (source trend, or marked one_off) not yet posted or dropped, whose newest dated evidence (a
    date in the note, hook or title, or the day it was added) is older than `days`. Ideas whose note calls
    them evergreen are left out unless they are one-offs."""
    today = today or dt.date.today()
    live = {}
    for p in plan.posts:
        if p.get("status") != "dropped" and p.get("idea"):
            live.setdefault(p["idea"], []).append(p)
    out = []
    for i in plan.ideas:
        if not (i.get("source") == "trend" or i.get("one_off")):
            continue
        if i.get("status") in ("posted", "dropped", "done") or i.get("hold"):
            continue
        if re.search(r"\bevergreen\b", str(i.get("note") or ""), re.I) and not i.get("one_off"):
            continue       # a format that does not age; nothing to re-check
        dates = [d for d in note_dates(" ".join(str(i.get(k) or "") for k in ("note", "hook", "title", "added"))) if d <= today]
        newest = max(dates) if dates else None
        age = (today - newest).days if newest else None
        if newest is None or age > days:
            dates_on = sorted(p.get("date", "") for p in live.get(i["id"], []))
            ahead = [d for d in dates_on if d >= today.isoformat()]
            out.append({"id": i["id"], "title": i["title"], "newest": newest.isoformat() if newest else None, "age": age,
                        "post": ahead[0] if ahead else None, "was_due": dates_on[-1] if dates_on and not ahead else None,
                        "one_off": bool(i.get("one_off"))})
    return sorted(out, key=lambda r: (r["post"] is None, r["was_due"] is None, r["post"] or r["was_due"] or "",
                                      -(r["age"] if r["age"] is not None else 10**6)))


def stale_text(plan, days: int = 14, today: dt.date | None = None) -> str:
    rows = stale(plan, days, today)
    if not rows:
        return f"No trend idea waits on evidence older than {days} days."
    lines = [f"{len(rows)} trend idea(s) whose newest dated evidence is over {days} days old (coming posts first, then past"
             " posts never marked posted, then backlog):"]
    for r in rows:
        when = f"{r['age']} days old ({r['newest']})" if r["newest"] else "no date in the note"
        slot = f"post {r['post']}" if r["post"] else (f"was due {r['was_due']}" if r["was_due"] else "backlog")
        lines.append(f"  {r['id']:<5}{slot:<20}{when:<27}{r['title'][:70]}")
    lines.append("Re-check the ones with a post first: `idea-set ID --add-note \"Re-check DATE: ...\"`, or move or drop the post if it faded.")
    return "\n".join(lines)


# ---------------------------------------------------------------- the shared copy

def _state(base: Path) -> dict:
    p = base / STATE
    return json.loads(p.read_text()) if p.exists() else {}


def pull(local: Path, shared: Path = SHARED, base: Path = Path(".")) -> str:
    src = shared / "plan.json"
    if not src.exists():
        raise EditError(f"there is no shared plan at {src}")
    data = src.read_bytes()
    json.loads(data)
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(data)
    (base / STATE).parent.mkdir(parents=True, exist_ok=True)
    (base / STATE).write_text(json.dumps({"pulled": _sha(data), "at": dt.datetime.now().isoformat(timespec="seconds")}))
    return f"pulled the shared plan ({len(data) // 1024} KB) into {local}"


def backup(shared: Path, data: bytes, label: str, keep: int = KEEP, name: str | None = None) -> str:
    """File one copy of the plan in the zip of backups, and keep only the newest `keep`."""
    z = shared / ZIP
    name = name or f"plan.{dt.datetime.now().strftime('%Y%m%dT%H%M%S')}.{re.sub(r'[^a-zA-Z0-9-]+', '-', label)[:40] or 'push'}.json"
    with zipfile.ZipFile(z, "a", zipfile.ZIP_DEFLATED) as f:
        if name not in f.namelist():
            f.writestr(name, data)
    prune(shared, keep)
    return name


def prune(shared: Path, keep: int = KEEP) -> int:
    z = shared / ZIP
    with zipfile.ZipFile(z) as f:
        infos = sorted(f.infolist(), key=lambda i: i.date_time)
        if len(infos) <= keep:
            return 0
        kept = [(i, f.read(i.filename)) for i in infos[-keep:]]
    tmp = z.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as f:
        for i, data in kept:
            f.writestr(i, data)
    tmp.replace(z)
    return len(infos) - keep


def push(local: Path, shared: Path = SHARED, base: Path = Path("."), label: str = "", force: bool = False) -> str:
    if not local.exists():
        raise EditError(f"there is no plan at {local} to push")
    data = local.read_bytes()
    json.loads(data)
    dst = shared / "plan.json"
    if dst.exists():
        now = dst.read_bytes()
        if _sha(now) == _sha(data):
            return "the shared plan already matches; nothing to push"
        pulled = _state(base).get("pulled")
        if not force and pulled != _sha(now):
            raise EditError("the shared plan changed since this copy was pulled (another round wrote to it). Run "
                            "`plan-sync pull`, make the change again with idea-add or idea-set, then push. "
                            "Nothing was written.")
        name = backup(shared, now, label or "push")
    else:
        shared.mkdir(parents=True, exist_ok=True)
        name = None
    dst.write_bytes(data)
    (base / STATE).parent.mkdir(parents=True, exist_ok=True)
    (base / STATE).write_text(json.dumps({"pulled": _sha(data), "at": dt.datetime.now().isoformat(timespec="seconds")}))
    return f"pushed the plan ({len(data) // 1024} KB)" + (f"; the copy it replaced is in {ZIP} as {name}" if name else "")


def pack(shared: Path = SHARED, keep: int = KEEP, remove: bool = True) -> str:
    """Move every loose plan.before-*.json into the zip. A file is removed only after its copy in the zip has
    been read back and matches byte for byte. With more than `keep`, the oldest are dropped from the zip."""
    loose = sorted(shared.glob("plan.before-*.json"), key=lambda p: p.stat().st_mtime)
    if not loose:
        return "no loose plan.before files to pack"
    z = shared / ZIP
    size = sum(p.stat().st_size for p in loose)
    with zipfile.ZipFile(z, "a", zipfile.ZIP_DEFLATED) as f:
        have = set(f.namelist())
        for p in loose:
            if p.name not in have:
                t = dt.datetime.fromtimestamp(p.stat().st_mtime)
                f.writestr(zipfile.ZipInfo(p.name, (t.year, t.month, t.day, t.hour, t.minute, t.second)), p.read_bytes(),
                           zipfile.ZIP_DEFLATED)
    removed = 0
    with zipfile.ZipFile(z) as f:
        for p in loose:
            if f.read(p.name) != p.read_bytes():
                raise EditError(f"{p.name} did not read back the same from {ZIP}; nothing was removed")
        if remove:
            for p in loose:
                p.unlink()
                removed += 1
    dropped = prune(shared, keep)
    return (f"packed {len(loose)} loose backups ({size / 1e6:.1f} MB) into {ZIP} ({z.stat().st_size / 1e6:.1f} MB)"
            + (f", removed {removed} loose files" if removed else "") + (f", kept the newest {keep} (dropped {dropped})" if dropped else ""))

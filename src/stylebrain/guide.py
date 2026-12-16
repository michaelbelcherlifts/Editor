"""What a thread reads before a job, printed by a command instead of loaded into every thread.

CLAUDE.md used to carry a line for every module (about 7,000 tokens, read by every thread whatever
its job). The list now lives in `docs/layout.md` and three commands print only what is needed:

- `where KEYWORD` searches the layout list, the commands, the documents, the skills and the jobs.
- `brief JOB` prints one job's reading list, first commands, his rules for it (from the knowledge
  base, by scope) and what is owed afterwards. Jobs are data in `library/knowledge/jobs.json`.
- `finish` (in cli.py) runs the chores after an edit is done; `preview` here makes the small copy.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import knowledge as kb
from .edl import EditError

REPO = Path(__file__).resolve().parents[2]
LAYOUT = "docs/layout.md"
JOBS = "library/knowledge/jobs.json"
CLAUDE_MD_MAX = 10_000        # bytes; every thread reads this file, so it stays rules and an index
LINE_MAX = 420                # a layout line is cut to this many characters around the match
RECIPE_NEEDS = ("intent", "hook_line", "hook_type", "look")   # what `finish` wants said before an export
PREVIEW_MB = 20.0             # project files show a video inline under this size
PROJECT_FILES = Path("/mnt/project-files")


# where --------------------------------------------------------------------------------------

def _hit(text: str, words: list[str]) -> bool:
    low = text.lower()
    return all(w in low for w in words)


def _clip(line: str, words: list[str], limit: int = LINE_MAX) -> str:
    if len(line) <= limit:
        return line
    at = min((line.lower().find(w) for w in words if w in line.lower()), default=0)
    start = max(0, min(at - limit // 3, len(line) - limit))
    return ("... " if start else "") + line[start:start + limit].strip() + (" ..." if start + limit < len(line) else "")


def layout_lines(repo: Path = REPO) -> list[str]:
    return [ln[2:].strip() for ln in (repo / LAYOUT).read_text().splitlines() if ln.startswith("- ")]


def commands(repo: Path = REPO) -> list[tuple[str, str]]:
    """Every command and its one-line help, read from cli.py without building the parser."""
    text = (repo / "src/stylebrain/cli.py").read_text()
    return re.findall(r'add\("([a-z0-9-]+)",\s*\w+,\s*"((?:[^"\\]|\\.)*)"', text)


def _docs(repo: Path) -> list[tuple[str, str, str]]:
    out = []
    for p in sorted([*(repo / "docs").glob("*.md"), *(repo / "docs/techniques").glob("*.md")]):
        text = p.read_text()
        title = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("#")), p.stem)
        out.append((str(p.relative_to(repo)), title, text))
    return out


def _skills(repo: Path) -> list[tuple[str, str]]:
    out = []
    for p in sorted((repo / ".claude/skills").glob("*/SKILL.md")):
        m = re.search(r"^description:\s*(.+)$", p.read_text(), re.MULTILINE)
        out.append((str(p.relative_to(repo)), m.group(1).strip() if m else ""))
    return out


def where(keyword: str, repo: Path = REPO, limit: int = 8) -> str:
    """The modules, commands, documents, skills and jobs that match every word of `keyword`."""
    words = [w for w in keyword.lower().split() if w]
    if not words:
        raise EditError("give a word to look for, such as `where captions`")
    parts: list[tuple[str, list[str]]] = []
    parts.append(("Modules", [_clip(ln, words) for ln in layout_lines(repo) if _hit(ln, words)]))
    parts.append(("Commands", [f"{name}: {help}" for name, help in commands(repo) if _hit(name + " " + help, words)]))
    docs = []
    for path, title, text in _docs(repo):
        if path == LAYOUT:
            continue
        n = min(text.lower().count(w) for w in words)
        if _hit(path + " " + title, words) or n >= 3:
            docs.append((0 if _hit(path + " " + title, words) else 1, -n, f"{path}: {title}"))
    parts.append(("Documents", [d[2] for d in sorted(docs)]))
    parts.append(("Skills", [f"{p}: {_clip(d, words, 200)}" for p, d in _skills(repo) if _hit(p + " " + d, words)]))
    parts.append(("Jobs (`stylebrain brief JOB`)", [f"{n}: {j['about']}" for n, j in jobs(repo).items()
                                                    if _hit(n + " " + j["about"], words)]))
    lines = []
    for head, rows in parts:
        if rows:
            lines.append(f"{head}:")
            lines += [f"  {r}" for r in rows[:limit]]
            if len(rows) > limit:
                lines.append(f"  ... and {len(rows) - limit} more; add a word to narrow it")
    return "\n".join(lines) or f"Nothing matches {keyword!r}. Try one plain word, or read {LAYOUT}."


# brief --------------------------------------------------------------------------------------

def jobs(repo: Path = REPO) -> dict[str, dict]:
    return json.loads((repo / JOBS).read_text())["jobs"]


def job_list(repo: Path = REPO) -> str:
    js = jobs(repo)
    width = max(map(len, js))
    return "\n".join([f"{n:<{width}}  {j['about']}" for n, j in js.items()]
                     + ["Run `stylebrain brief JOB` for one of them."])


def job_problems(repo: Path = REPO) -> list[str]:
    """What is wrong with the job table: a file that is gone, an unknown scope, a command that does not exist."""
    known = {name for name, _ in commands(repo)}
    out = []
    for name, j in jobs(repo).items():
        out += [f"{name}: unknown scope {s!r}" for s in j.get("scopes", []) if s not in kb.SCOPES]
        out += [f"{name}: {p} is missing" for p in j.get("read", []) if not (repo / p).exists()]
        for step in [*j.get("first", []), *j.get("after", [])]:
            for cmd in re.findall(r"stylebrain ([a-z0-9-]+)", step):
                if cmd not in known:
                    out.append(f"{name}: no command named {cmd}")
    return out


def brief(job: str, repo: Path = REPO, directives: list[dict] | None = None, intent: str | None = None) -> str:
    """Everything one job needs and nothing else: reading, first commands, his rules, what is owed after."""
    js = jobs(repo)
    if job not in js:
        near = [n for n in js if job in n or n in job]
        raise EditError(f"no job named {job!r}" + (f"; did you mean {', '.join(near)}?" if near else "")
                        + ". `stylebrain brief` lists them.")
    j = js[job]
    rows, seen = [], set()
    for scope in j.get("scopes", []):
        for d in kb.select(directives, scope=scope, intent=intent):
            if d["id"] not in seen:
                seen.add(d["id"])
                rows.append(d)
    rows.sort(key=lambda d: d["said"], reverse=True)
    mark = {"built": " ", "partial": "~", "recorded": "-", "gap": "!", "backlog": "!"}
    lines = [f"{job}: {j['about']}"]
    if j.get("read"):
        lines += ["Read first (only these):"] + [f"  {p}" for p in j["read"]]
    if j.get("first"):
        lines += ["Start with:"] + [f"  {c}" for c in j["first"]]
    if rows:
        lines += [f"His rules for this ({', '.join(j['scopes'])}):"]
        lines += [f"  {mark[d['state']]} {d['rule']}  [{d['id']}]" for d in rows]
        lines.append("  Marks: blank = the software holds it, ~ partly, - written down only, ! not held yet.")
    if j.get("after"):
        lines += ["Afterwards:"] + [f"  {c}" for c in j["after"]]
    lines.append("Looking for a module or command: `stylebrain where KEYWORD`.")
    return "\n".join(lines)


# finish -------------------------------------------------------------------------------------

def recipe_lacks(meta: dict) -> list[str]:
    """The recipe fields nobody has set yet, as `recipe-set` flags."""
    return ["--" + k.replace("_", "-") for k in RECIPE_NEEDS if not meta.get(k)]


def preview_dir(asked: str | Path | None = None) -> Path:
    if asked:
        return Path(asked)
    return PROJECT_FILES / "previews" if PROJECT_FILES.is_dir() else Path("exports") / "previews"


def preview(video: str | Path, out_dir: str | Path | None = None, limit_mb: float = PREVIEW_MB,
            seconds: float | None = None) -> Path:
    """A copy small enough to watch inline: the file itself when it is already under the limit,
    else 720 wide at the bitrate that lands just under it."""
    from . import media
    video = Path(video)
    out = preview_dir(out_dir) / f"{video.stem}-preview.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    if video.stat().st_size < limit_mb * 1e6:
        shutil.copyfile(video, out)
        return out
    if seconds is None:
        i = media.info(str(video))
        seconds = i.frames / i.fps
    audio = 96
    rate = int(min(2500, max(150, limit_mb * 0.92 * 8000 / max(seconds, 1) - audio)))
    media.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", "scale=720:-2", "-c:v", "libx264", "-preset", "fast",
               "-b:v", f"{rate}k", "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", f"{audio}k", "-movflags", "+faststart", str(out)])
    return out

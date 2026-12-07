"""The research kit: a round of browser measurements in a few calls, and its digest in one.

The hourly research threads measure reference videos in the browser pane with the scripts in
`data/technique-research/`. Done by hand, each video costs a paste, a start, several polls and a
long answer per tool, and the numbers are then compared in the conversation. Here:

- `bundle` / `loader` (`stylebrain research-kit`): one line that loads the kit and the named tools
  on a YouTube page from a fixed commit, or one file holding everything for pages that block that.
- `digest` (`stylebrain research-digest`): the JSON `kit.dump()` returns, as one short table: a
  row per number, a column per video, the median at the end. That table goes in the note and the
  pull request; raw rows never need to pass through the conversation.
"""

from __future__ import annotations

import json
import re
import statistics
import subprocess
from pathlib import Path

from .edl import EditError

REPO = Path(__file__).resolve().parents[2]
DIR = REPO / "data" / "technique-research"
RAW = "https://raw.githubusercontent.com/michaelbelcherlifts/Editor/"
KIT = "kit.js"
SKIP = {"url", "id", "error", "first", "min", "max", "seq", "latencyMs"}   # leaves that are not a measurement
ROWS_MAX = 40


def tools() -> list[str]:
    """The tools the kit knows, read from its table so the two cannot drift."""
    table = re.search(r"K\.tools = \{(.*?)\n\};", (DIR / KIT).read_text(), re.DOTALL).group(1)
    return re.findall(r"^\s*(\w+): \[", table, re.MULTILINE)


def files(names: list[str]) -> list[Path]:
    extra = {"avsync": ["cutmotion"]}      # cutmotion reads avsync's recording
    out = []
    for n in names:
        if n not in tools():
            raise EditError(f"no tool named {n!r}; there are: {', '.join(tools())}")
        for f in [n, *extra.get(n, [])]:
            if DIR / f"{f}.js" not in out:
                out.append(DIR / f"{f}.js")
    return out


def bundle(names: list[str]) -> str:
    """The kit and the named tools as one script, for a page that cannot fetch from the repository."""
    parts = [p.read_text().rstrip() for p in [*files(names), DIR / KIT]]
    return "\n;\n".join(parts) + "\n"


def commit(repo: Path = REPO) -> str:
    """The newest commit the public repository is known to hold (so the fetch cannot be stale or missing)."""
    for ref in ("origin/main", "HEAD"):
        r = subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip()
    raise EditError("not a git checkout: pass --sha")


def loader(names: list[str], sha: str) -> str:
    """One line to run on a YouTube page: fetches the kit at that commit, then the tools."""
    wanted = [p.stem for p in files(names)]
    return ("(async()=>{const s=await(await fetch('" + RAW + sha + "/data/technique-research/" + KIT + "')).text();"
            "const e=document.createElement('script');"
            "e.text=window.trustedTypes?trustedTypes.createPolicy('kl'+Date.now(),{createScript:x=>x}).createScript(s):s;"
            "document.head.appendChild(e);return await kit.load('" + sha + "'," + json.dumps(wanted) + ")})()")


# The digest ---------------------------------------------------------------------------------

def flatten(value, prefix: str = "") -> dict[str, float]:
    """Every number in a result, named by its path. A folded list counts as its size and median."""
    out: dict[str, float] = {}
    if isinstance(value, bool):
        out[prefix] = float(value)
    elif isinstance(value, (int, float)):
        out[prefix] = float(value)
    elif isinstance(value, dict):
        for k, v in value.items():
            if k in SKIP:
                continue
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    return out


def _fmt(x: float | None) -> str:
    if x is None:
        return ""
    return f"{x:.0f}" if abs(x) >= 100 or float(x).is_integer() else f"{x:.2f}".rstrip("0").rstrip(".")


def table(videos: dict[str, dict], only: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(lines of a markdown table, problems). Rows: each number at least two videos have (or the one video's)."""
    ids = list(videos)
    flat = {i: flatten({k: v for k, v in videos[i].items() if k not in ("url", "seconds")}) for i in ids}
    problems = [f"{i} {tool}: {r['error']}" for i in ids for tool, r in videos[i].items()
                if isinstance(r, dict) and r.get("error")]
    keys: list[str] = []
    for i in ids:
        keys += [k for k in flat[i] if k not in keys]
    if only:
        keys = [k for k in keys if any(o in k for o in only)]
    need = 2 if len(ids) > 1 else 1
    keys = [k for k in keys if sum(k in flat[i] for i in ids) >= need]
    lines = ["| measure | " + " | ".join(i[:11] for i in ids) + " | median |", "|---|" + "---|" * (len(ids) + 1)]
    lines.append("| seconds | " + " | ".join(_fmt(videos[i].get("seconds")) for i in ids) + " | |")
    for k in keys[:ROWS_MAX]:
        vals = [flat[i].get(k) for i in ids]
        have = [v for v in vals if v is not None]
        lines.append(f"| {k} | " + " | ".join(_fmt(v) for v in vals) + f" | {_fmt(statistics.median(have))} |")
    if len(keys) > ROWS_MAX:
        lines.append(f"\n{len(keys) - ROWS_MAX} more rows left out; name the ones you want with --only.")
    return lines, problems


def scout_lines(scout: dict[str, dict]) -> list[str]:
    lines = []
    for q, r in scout.items():
        if r.get("error"):
            lines.append(f"- {q}: failed ({r['error']})")
            continue
        lines.append(f"- {q} ({r.get('when', 'week')}, {r.get('found', 0)} found)")
        for x in r.get("top", []):
            who = f", {x['channel']}" if x.get("channel") else ""
            age = f", {x['age']}" if x.get("age") else ""
            lines.append(f"  - {_views(x.get('views', 0))}  {x.get('title', '')}{who}{age}  [{x['id']}]")
    return lines


def _views(n: float) -> str:
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}K" if n >= 1e3 else f"{n:.0f}"


def digest(data: dict | str, only: list[str] | None = None, title: str = "") -> str:
    """A round's results as one short piece of markdown."""
    if isinstance(data, str):
        data = json.loads(data)
        if isinstance(data, str):          # the pane returns kit.dump() as a quoted string
            data = json.loads(data)
    videos, scout = data.get("videos") or {}, data.get("scout") or {}
    if not videos and not scout:
        raise EditError("no results in that file: it should hold what `kit.dump()` returned")
    out = [f"## {title}"] if title else []
    if videos:
        lines, problems = table(videos, only)
        out += [f"{len(videos)} video(s) measured.", "", *lines]
        if problems:
            out += ["", "Did not measure:"] + [f"- {p}" for p in problems]
    if scout:
        out += ["", "Searches (most viewed first):", *scout_lines(scout)]
    return "\n".join(out).strip() + "\n"

"""`stylebrain doctor`: is this Mac ready to be the only machine? One command instead of a dozen checks.

Michael, 15 Dec 2026: operations move to the Mac, and everything lives on the Mac or on GitHub. The doctor checks
the tools, the drives, the workspace folders, the GitHub push, the garbage man and the free space, and says what to
do for each one that fails. It changes nothing.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from . import gc, machine

TOOLS = ("uv", "ffmpeg", "ffprobe", "git")
FOLDERS = {
    "Editor": "the live checkout (main); code changes go through worktrees and pull requests",
    "my-reels": "one folder per reel: plans, words, layers, export/",
    "project-library": "the cloud project files, mirrored (trend reports, DM study, hook ledger, research)",
    "music": "his songs",
}


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def workspace(start: Path | None = None) -> Path:
    here = (start or Path(__file__)).resolve()
    repo = next((p for p in here.parents if (p / "pyproject.toml").is_file()), here.parent)
    return repo.parent


def checks(ws: Path | None = None) -> list[tuple[bool, str, str]]:
    """(ok, what, what to do) for each check."""
    ws = ws or workspace()
    out: list[tuple[bool, str, str]] = []
    for t in TOOLS:
        out.append((bool(shutil.which(t)), f"tool {t}", f"install {t} into ~/.local/bin"))
    for name, what in FOLDERS.items():
        out.append(((ws / name).is_dir(), f"folder {name}/ ({what})", f"create {ws / name}"))
    ssd = Path("/Volumes/Extreme SSD")
    out.append((ssd.is_dir(), "Extreme SSD mounted (his footage and finals)", "plug in the Extreme SSD"))
    free = shutil.disk_usage("/").free / 1e9
    out.append((free > 100, f"{free:.0f} GB free on the Mac", "run `stylebrain gc` and delete what it lists"))
    repo = ws / "Editor"
    code, said = _run(["git", "ls-remote", "--exit-code", "origin", "HEAD"], repo)
    out.append((code == 0, "GitHub reachable from the Mac", "check the network"))
    code, said = _run(["git", "push", "--dry-run", "origin", "HEAD:refs/heads/doctor-push-check"], repo)
    out.append((code == 0, "the Mac can push to GitHub",
                "sign the Mac into GitHub once (GitHub CLI `gh auth login`, or a token in the keychain)"))
    m = machine.memory()
    out.append((m.get("free_mb", 0) > 8000, f"{m.get('free_mb', 0) / 1000:.0f} GB memory free", "close apps"))
    s = gc.load()
    out.append((s.auto, "garbage man on after every edit", "after he OKs `gc --rules`: `stylebrain gc --auto on`"))
    lock = machine.read_lock()
    out.append((True, f"edit lock: {machine.held_text(lock) if lock else 'free'}", ""))
    return out


def report(ws: Path | None = None) -> str:
    lines = []
    for ok, what, todo in checks(ws):
        lines.append(f"{'ok ' if ok else 'NO '} {what}" + ("" if ok or not todo else f"  ->  {todo}"))
    return "\n".join(lines)

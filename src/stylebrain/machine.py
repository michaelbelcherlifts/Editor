"""His machine comes first: one edit at a time, and no job that can eat its memory.

Written after 14 Dec 2026. Two threads drove one Resolve and loaded their projects over each other, so
timelines landed in the wrong project and markers he had placed were lost; and a render with no limit
took the Mac's memory until he had to force a restart ("You just blew up my computer").

Two things live here, both plain files and system tools, nothing to install:

- THE EDIT LOCK. One file in `~/.stylebrain/` names the one edit that owns the machine: Resolve, the
  heavy renders, the checkout. `take()` refuses while another edit holds it, `require()` is what
  `connect()` and `run-capped` ask first, and `check_resolve()` refuses to build into a Resolve project
  that is not the lock's own. A lock nobody has touched for 12 hours can be taken over, and that is said.
- THE MEMORY WATCH. `memory()` reads the machine, `workers()` says how many may run at once (never all
  cores), and `watched()` runs a command in its own process group and stops the whole group when it
  passes its limit, when free memory runs low, or when swap starts growing. `media.run` goes through it,
  so every ffmpeg call the editor makes is watched; `stylebrain run-capped -- CMD` is for anything else.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .edl import EditError

HOME_ENV = "STYLEBRAIN_HOME"       # where the lock and the saved markers live (default ~/.stylebrain)
SKIP_ENV = "STYLEBRAIN_NO_LOCK"    # set in tests, where Resolve is a stand-in
CAP_ENV = "STYLEBRAIN_MAX_GB"      # his own limit for one job, if he ever sets one

STALE_HOURS = 12        # a lock untouched this long may be taken over (and that is reported)
MAX_WORKERS = 8         # never more than this many at once, whatever the machine has
SPARE_CORES = 2         # cores always left for him and for Resolve
CAP_SHARE = 0.25        # one job may use a quarter of the machine's memory ...
CAP_MAX_MB = 24 * 1024  # ... and never more than 24 GB
FLOOR_SHARE = 0.10      # stop when less than a tenth of memory is free
FLOOR_MIN_MB = 1024
SWAP_GROWTH_MB = 4096   # stop when a job has pushed this much more into swap
SMALL_MB = 512          # a job under this is never blamed for the machine being full
POLL = 1.0              # seconds between looks


class MemoryStop(EditError):
    """A job was stopped (or not started) to protect the machine's memory."""


# ------------------------------------------------------------------ reading the machine

def _size_mb(number: str, unit: str) -> float:
    return float(number) * {"K": 1 / 1024, "M": 1.0, "G": 1024.0, "T": 1024.0 * 1024}[unit.upper()]


def parse_vm_stat(text: str) -> float:
    """Free memory in MB from macOS `vm_stat`: free, inactive, speculative and purgeable pages."""
    page = int((re.search(r"page size of (\d+) bytes", text) or [0, 16384])[1])
    pages = 0
    for key in ("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable"):
        m = re.search(rf"{key}:\s+(\d+)", text)
        pages += int(m.group(1)) if m else 0
    return pages * page / 1048576


def parse_swapusage(text: str) -> float:
    """Swap in use in MB from macOS `sysctl -n vm.swapusage`."""
    m = re.search(r"used = ([\d.]+)([KMGT])", text)
    return _size_mb(m.group(1), m.group(2)) if m else 0.0


def parse_meminfo(text: str) -> dict:
    kb = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\w+):\s+(\d+) kB", text, re.M)}
    return {"total_mb": kb.get("MemTotal", 0) / 1024, "free_mb": kb.get("MemAvailable", kb.get("MemFree", 0)) / 1024,
            "swap_mb": (kb.get("SwapTotal", 0) - kb.get("SwapFree", 0)) / 1024}


def _out(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def memory() -> dict:
    """The machine now: total, free and swap in MB. Unknown numbers come back as 0 and limit nothing."""
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        return parse_meminfo(meminfo.read_text())
    total = _out(["sysctl", "-n", "hw.memsize"]).strip()
    return {"total_mb": int(total) / 1048576 if total.isdigit() else 0.0,
            "free_mb": parse_vm_stat(_out(["vm_stat"])),
            "swap_mb": parse_swapusage(_out(["sysctl", "-n", "vm.swapusage"]))}


def limits(m: dict | None = None) -> dict:
    """What one job may use (`cap_mb`) and how much must stay free (`floor_mb`), for this machine."""
    m = m or memory()
    total = m.get("total_mb") or 0
    cap = min(CAP_MAX_MB, total * CAP_SHARE) if total else CAP_MAX_MB
    own = os.environ.get(CAP_ENV)
    if own:
        try:
            cap = min(cap, float(own) * 1024)     # he may lower the limit, never raise it past the machine's
        except ValueError:
            pass
    return {"cap_mb": cap, "floor_mb": max(FLOOR_MIN_MB, total * FLOOR_SHARE)}


def workers(per_worker_mb: float = 1500, ask: int | None = None, m: dict | None = None) -> int:
    """How many may run at once: bounded by cores left over, by free memory, and by MAX_WORKERS. Never 0."""
    m = m or memory()
    lim = limits(m)
    by_cpu = max(1, (os.cpu_count() or 2) - SPARE_CORES)
    room = min(lim["cap_mb"], max(0.0, (m.get("free_mb") or 0) - lim["floor_mb"]) * 0.6)
    by_ram = int(room // max(1.0, per_worker_mb))
    return max(1, min(by_cpu, by_ram, MAX_WORKERS, ask or MAX_WORKERS))


def tree_rss_mb(pid: int, table: str | None = None) -> float:
    """Memory in use by a process and everything it started, in MB (from `ps`)."""
    table = _out(["ps", "-axo", "pid=,ppid=,rss="]) if table is None else table
    kids: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in table.splitlines():
        parts = line.split()
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            p, parent, kb = map(int, parts)
            kids.setdefault(parent, []).append(p)
            rss[p] = kb
    total, todo, seen = 0, [pid], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        total += rss.get(p, 0)
        todo += kids.get(p, [])
    return total / 1024


def over(rss_mb: float, m: dict, lim: dict, swap_at_start: float) -> str:
    """Why a job must stop now, or '' when it may go on."""
    gb = lambda mb: f"{mb / 1024:.1f} GB"  # noqa: E731
    if rss_mb > lim["cap_mb"]:
        return f"it was using {gb(rss_mb)} of memory (the limit for one job is {gb(lim['cap_mb'])})"
    if rss_mb < SMALL_MB:
        return ""
    if (m.get("swap_mb") or 0) - swap_at_start > SWAP_GROWTH_MB:
        return (f"the machine started swapping ({gb(m['swap_mb'] - swap_at_start)} more swap since it began) "
                f"while it held {gb(rss_mb)}")
    if m.get("total_mb") and (m.get("free_mb") or 0) < lim["floor_mb"]:
        return f"only {gb(m['free_mb'])} of memory was left free (it held {gb(rss_mb)})"
    return ""


ADVICE = ("Nothing else was touched. Do not run it again as it is: stream frames instead of holding them, work "
          "at a smaller size or in shorter pieces, and ask `stylebrain workers` how many may run at once.")


def _kill(proc: subprocess.Popen) -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError, OSError):
            return
        try:
            proc.wait(3)
            return
        except subprocess.TimeoutExpired:
            continue


def watched(cmd: list[str], *, capture: bool = True, check: bool = False, max_mb: float | None = None,
            poll: float = POLL, timeout: float | None = None, input=None, read=None, **kw) -> subprocess.CompletedProcess:
    """`subprocess.run`, with the memory watch: the command and all it starts are stopped at the limit.

    Raises MemoryStop when it had to stop the job. `read` is for tests: a function giving (rss_mb, memory()).
    """
    start = memory() if read is None else read(None)[1]
    lim = limits(start)
    if max_mb:
        lim["cap_mb"] = min(lim["cap_mb"], max_mb)
    pipe = subprocess.PIPE if capture else None
    proc = subprocess.Popen(cmd, stdout=pipe, stderr=pipe, stdin=subprocess.PIPE if input is not None else None,
                            start_new_session=True, **kw)
    why: list[str] = []
    done = threading.Event()

    def watch() -> None:
        while not done.wait(poll):
            rss, m = read(proc.pid) if read else (tree_rss_mb(proc.pid), memory())
            reason = over(rss, m, lim, start.get("swap_mb") or 0)
            if reason:
                why.append(reason)
                _kill(proc)
                return

    threading.Thread(target=watch, daemon=True).start()
    try:
        out, err = proc.communicate(input=input, timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill(proc)
        raise
    except BaseException:
        _kill(proc)        # Ctrl-C or a crash here must not leave the render running behind us
        raise
    finally:
        done.set()
    if why:
        raise MemoryStop(f"stopped {Path(str(cmd[0])).name}: {why[0]}. {ADVICE}")
    if check and proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, cmd, out, err)
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def ready(need_mb: float = 0, m: dict | None = None) -> None:
    """Refuse to start a heavy job on a machine that is already short of memory."""
    m = m or memory()
    lim = limits(m)
    if m.get("total_mb") and (m.get("free_mb") or 0) - need_mb < lim["floor_mb"]:
        raise MemoryStop(f"not started: only {m['free_mb'] / 1024:.1f} GB of memory is free and "
                         f"{lim['floor_mb'] / 1024:.1f} GB must stay free. Close what is using it, or wait.")


def memory_text(m: dict | None = None) -> str:
    m = m or memory()
    lim = limits(m)
    gb = lambda mb: f"{(mb or 0) / 1024:.1f} GB"  # noqa: E731
    return (f"memory: {gb(m.get('total_mb'))} in the machine, {gb(m.get('free_mb'))} free, {gb(m.get('swap_mb'))} swap in use\n"
            f"one job may use {gb(lim['cap_mb'])}; jobs stop when less than {gb(lim['floor_mb'])} is free\n"
            f"workers: {workers(m=m)} at once for a 1.5 GB-a-frame-worker job (of {os.cpu_count()} cores, never more than {MAX_WORKERS})")


# ------------------------------------------------------------------ the edit lock

def home() -> Path:
    return Path(os.environ.get(HOME_ENV) or Path.home() / ".stylebrain")


def lock_path() -> Path:
    return home() / "edit-lock.json"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _age_hours(stamp: str) -> float:
    try:
        then = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return 1e9
    return (datetime.now(timezone.utc) - then).total_seconds() / 3600


def branch(start: str | Path = ".") -> str:
    """The checked-out branch of the repository the commands run from ('' when there is none)."""
    here = Path(start).resolve()
    for folder in (here, *here.parents):
        head = folder / ".git" / "HEAD"
        if head.is_file():
            text = head.read_text().strip()
            return text.rsplit("/", 1)[-1] if text.startswith("ref:") else text[:12]
    return ""


def read_lock() -> dict | None:
    try:
        found = json.loads(lock_path().read_text())
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) and found.get("edit") else None


def _write(lock: dict) -> None:
    home().mkdir(parents=True, exist_ok=True)
    tmp = lock_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(lock, indent=2))
    os.replace(tmp, lock_path())


def _log(event: str, **what) -> None:
    home().mkdir(parents=True, exist_ok=True)
    with (home() / "edit-lock.log").open("a") as f:
        f.write(json.dumps({"at": _now(), "event": event, **what}) + "\n")


def held_text(lock: dict) -> str:
    return (f"{lock['edit']!r} has held the machine since {lock.get('since', '?')}"
            + (f", Resolve project {lock['resolve_project']!r}" if lock.get("resolve_project") else "")
            + (f" ({lock['note']})" if lock.get("note") else ""))


def take(edit: str, resolve_project: str = "", note: str = "") -> tuple[dict, str]:
    """Make `edit` the one edit on this machine. Refuses while another edit holds it."""
    edit = edit.strip()
    if not edit:
        raise EditError("name the edit that takes the machine")
    home().mkdir(parents=True, exist_ok=True)
    fresh = {"edit": edit, "resolve_project": resolve_project, "note": note, "since": _now(), "seen": _now(),
             "branch": branch(), "pid": os.getpid()}
    try:                       # O_EXCL: of two threads asking in the same instant, exactly one wins
        fd = os.open(lock_path(), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w") as f:
            json.dump(fresh, f, indent=2)
        _log("take", edit=edit, resolve_project=resolve_project)
        return fresh, f"{edit!r} now holds the machine"
    except FileExistsError:
        pass
    old = read_lock()
    if old is None:            # an unreadable or half-written file: nobody holds it
        _write(fresh)
        _log("take", edit=edit, resolve_project=resolve_project, over="unreadable lock")
        return fresh, f"{edit!r} now holds the machine"
    if old["edit"] == edit:
        old.update(seen=_now(), resolve_project=resolve_project or old.get("resolve_project", ""),
                   note=note or old.get("note", ""))
        _write(old)
        return old, f"{edit!r} already holds the machine"
    if _age_hours(old.get("seen", "")) < STALE_HOURS:
        raise EditError(f"one edit at a time: {held_text(old)}. Wait until that edit runs `stylebrain edit-lock "
                        f"release {old['edit']}`. Do not work around this, and do not touch Resolve or start a render.")
    _write(fresh)
    _log("take", edit=edit, resolve_project=resolve_project, over=old)
    return fresh, (f"{edit!r} now holds the machine. It took over from {old['edit']!r}, untouched for over "
                   f"{STALE_HOURS} hours: tell Michael that edit was left unreleased")


def release(edit: str, his_ok: str = "") -> str:
    """Let go of the machine. Another edit's lock is only removed with Michael's own words (`his_ok`)."""
    old = read_lock()
    if old is None:
        return "nothing holds the machine"
    if old["edit"] != edit and not his_ok.strip():
        raise EditError(f"{held_text(old)}; only that edit releases it. If Michael said to move on, pass his "
                        "words with --his-ok.")
    lock_path().unlink(missing_ok=True)
    _log("release", edit=old["edit"], by=edit, his_ok=his_ok)
    return f"{old['edit']!r} released the machine"


def require(edit: str | None = None) -> dict:
    """The lock, or a plain refusal. Asked before any call to Resolve and before any heavy job."""
    if os.environ.get(SKIP_ENV):
        return {}
    lock = read_lock()
    if lock is None:
        raise EditError("no edit holds the machine. Take it first: `stylebrain edit-lock take NAME --resolve "
                        "\"Resolve project name\"` (it refuses while another edit is running; one edit at a time).")
    if edit and lock["edit"] != edit:
        raise EditError(f"one edit at a time: {held_text(lock)}, and this command is for {edit!r}. Stop here; "
                        "do not touch Resolve or start a render until that edit releases the machine.")
    now = branch()
    if lock.get("branch") and now and now != lock["branch"]:
        raise EditError(f"the checkout moved from branch {lock['branch']!r} to {now!r} while {lock['edit']!r} holds "
                        "the machine. Code is never changed under a running edit: put it back, and do code work "
                        "in a separate clone or worktree.")
    lock["seen"] = _now()
    _write(lock)
    return lock


def check_resolve(resolve, lock: dict | None = None) -> None:
    """Refuse to work in a Resolve project that is not this edit's own. Binds the lock to it the first time."""
    if os.environ.get(SKIP_ENV):
        return
    lock = lock if lock is not None else require()
    project = resolve.GetProjectManager().GetCurrentProject()
    name = project.GetName() if project is not None else ""
    want = lock.get("resolve_project") or ""
    if not want:
        if name:
            lock["resolve_project"] = name
            _write(lock)
        return
    if name != want:
        raise EditError(f"Resolve has {name or 'no project'!r} open, but {lock['edit']!r} works in {want!r}. Nothing "
                        f"was built. Never build into another edit's project: run `stylebrain resolve-open "
                        f"\"{want}\"`, which saves the open project and his markers first.")


def bind_project(name: str) -> None:
    lock = read_lock()
    if lock is not None:
        lock.update(resolve_project=name, seen=_now())
        _write(lock)


def lock_text() -> str:
    lock = read_lock()
    if lock is None:
        return "nothing holds the machine: an edit may take it with `stylebrain edit-lock take NAME --resolve PROJECT`"
    idle = _age_hours(lock.get("seen", ""))
    return held_text(lock) + f"; last used {idle:.1f} h ago" + (
        f" (over {STALE_HOURS} h: another edit may take it over)" if idle >= STALE_HOURS else "")


def run_capped(cmd: list[str], edit: str | None = None, max_gb: float | None = None, poll: float = POLL) -> int:
    """Run any heavy command for the edit that holds the machine, output passed straight through."""
    require(edit)
    ready()
    began = time.time()
    done = watched(cmd, capture=False, max_mb=max_gb * 1024 if max_gb else None, poll=poll)
    print(f"finished in {time.time() - began:.0f} s, exit {done.returncode}")
    return done.returncode

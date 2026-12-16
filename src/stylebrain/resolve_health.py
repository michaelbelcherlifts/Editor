"""Is Resolve answering? Asked with a time limit, so a stuck Resolve costs seconds, not 20 minutes.

Resolve's scripting calls block: when Resolve is busy, showing a dialog, or sitting on the Deliver
page, a call can simply never come back (on the height boosters reel one hung for 20 minutes, and
went through the moment Michael clicked off the Deliver page). Nothing inside the same process can
interrupt such a call, so the questions are asked from a child process that is killed at the limit.

- `check()` asks from a child process and always returns within the time limit.
- `guard()` is what every stage command runs first: it raises a plain-worded error instead of hanging,
  and moves Resolve off the Deliver page (never while a render is running).
- `watchdog()` ends the whole command if the work after the check stalls anyway.

`python -m stylebrain.resolve_health` is the child: it prints one JSON object.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from contextlib import contextmanager

from .edl import EditError

TIMEOUT = 8.0          # seconds for the health questions; a healthy Resolve answers in well under one
WORK_TIMEOUT = 120.0   # seconds a stage build may take before the watchdog ends it
SKIP_ENV = "STYLEBRAIN_NO_HEALTH"   # set in tests, where Resolve is a stand-in

ADVICE = {
    "hung": "Resolve did not answer. It is busy, showing a dialog, or stuck on the Deliver page: click the "
            "Edit page in Resolve, close any dialog, and run this again. Nothing was changed.",
    "unreachable": "Resolve could not be reached. Open DaVinci Resolve Studio and a project, and set "
                   "Preferences > System > General > External scripting to Local.",
    "no-project": "Resolve is open but no project is. Open the project and run this again.",
    "rendering": "Resolve is rendering. Wait for the render to finish (or stop it) before building; "
                 "nothing was changed.",
    "deliver": "Resolve is on the Deliver page, where scripted calls have hung. Run `stylebrain resolve-health "
               "--fix` or click the Edit page.",
}


def _call(obj, name, *args, default=None):
    fn = getattr(obj, name, None)
    if not callable(fn):
        return default
    try:
        return fn(*args)
    except Exception:
        return default


def probe(resolve, fix: bool = False) -> dict:
    """Ask a connected Resolve how it is. Changes nothing unless `fix`, which opens the Edit page."""
    out = {"state": "ok", "version": str(_call(resolve, "GetVersionString", default="") or ""),
           "page": _call(resolve, "GetCurrentPage"), "project": None, "timeline": None, "rendering": False,
           "fixed": []}
    project = _call(_call(resolve, "GetProjectManager"), "GetCurrentProject")
    if project is None:
        out["state"] = "no-project"
        return out
    out["project"] = _call(project, "GetName")
    timeline = _call(project, "GetCurrentTimeline")
    out["timeline"] = _call(timeline, "GetName") if timeline is not None else None
    out["rendering"] = bool(_call(project, "IsRenderingInProgress", default=False))
    if out["rendering"]:
        out["state"] = "rendering"
    elif out["page"] == "deliver":
        if fix and _call(resolve, "OpenPage", "edit"):
            out["page"] = _call(resolve, "GetCurrentPage") or "edit"
            out["fixed"].append("moved Resolve from the Deliver page to the Edit page")
        if out["page"] == "deliver":
            out["state"] = "deliver"
    return out


def check(timeout: float = TIMEOUT, fix: bool = False, cmd: list[str] | None = None) -> dict:
    """The health of Resolve, asked from a child process. Never takes longer than `timeout` seconds."""
    cmd = cmd or [sys.executable, "-m", "stylebrain.resolve_health"] + (["--fix"] if fix else [])
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"state": "hung", "seconds": timeout}
    for line in reversed(done.stdout.strip().splitlines()):
        try:
            found = json.loads(line)
        except ValueError:
            continue
        if isinstance(found, dict) and "state" in found:
            return found
    return {"state": "unreachable", "detail": (done.stderr or done.stdout).strip()[-300:]}


def text(found: dict) -> str:
    state = found.get("state")
    if state == "hung":
        return f"no answer in {found.get('seconds', TIMEOUT):g} s. " + ADVICE["hung"]
    if state == "unreachable":
        return ADVICE["unreachable"] + (f"\n  ({found['detail']})" if found.get("detail") else "")
    head = (f"Resolve {found.get('version') or '(version unknown)'}, {found.get('page') or 'unknown'} page, "
            f"project {found.get('project') or 'none'}, timeline {found.get('timeline') or 'none'}")
    lines = [head] + [f"  {f}" for f in found.get("fixed", [])]
    lines.append("  healthy" if state == "ok" else "  " + ADVICE.get(state, str(state)))
    return "\n".join(lines)


def guard(timeout: float = TIMEOUT) -> dict:
    """Run before any command that talks to Resolve. Returns the health, or raises a plain error.

    A Resolve left on the Deliver page is moved to the Edit page (and that is reported); a Resolve
    that is rendering is left alone and the command refused.
    """
    if os.environ.get(SKIP_ENV):
        return {"state": "ok", "skipped": True, "fixed": []}
    found = check(timeout, fix=True)
    if found.get("state") != "ok":
        raise EditError(text(found))
    return found


@contextmanager
def watchdog(seconds: float = WORK_TIMEOUT, what: str = "the Resolve build"):
    """End the command if the work inside takes longer than `seconds`: a hung call cannot be interrupted."""
    def stop() -> None:
        print(f"error: {what} did not finish in {seconds:g} s, so it was stopped. " + ADVICE["hung"]
              + " The timeline may be half built: check it in Resolve and run the command again.",
              file=sys.stderr, flush=True)
        os._exit(3)

    timer = threading.Timer(seconds, stop)
    timer.daemon = True
    if seconds > 0 and not os.environ.get(SKIP_ENV):
        timer.start()
    try:
        yield
    finally:
        timer.cancel()


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    try:
        from .resolve_builder import connect
        found = probe(connect(lock=False), fix="--fix" in argv)
    except EditError as e:
        found = {"state": "unreachable", "detail": str(e)}
    print(json.dumps(found))


if __name__ == "__main__":
    main()

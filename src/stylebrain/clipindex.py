"""The clip index: what each clip of his other shoots shows, so the remix engine can draw on them.

One row per clip: its length, the lift his body is doing (bench, squat, deadlift) and every rep's start and
end (lifts.py, from the body; the bar's movement when the body cannot be read), whether the rep reading is
sure, and its main colours. A blank such as "a bench clip with a whole rep, no talking" is then a lookup.
Saved as JSON (default `library/footage-index.json`, not committed: it names his private files).
"""

from __future__ import annotations

import json
from pathlib import Path

from .edl import EditError
from .media import info

VIDEO = {".mp4", ".mov", ".m4v"}


def read_clip(path: str | Path, max_seconds: float = 120.0) -> dict:
    """One clip's row. Clips longer than `max_seconds` are listed but not read for reps."""
    from .reference import palette
    meta = info(str(path))
    row = {"file": str(path), "duration": round(meta.duration, 2), "width": meta.width, "height": meta.height,
           "lift": None, "reps": [], "sure": False}
    try:
        row["colours"] = palette(str(path), meta.duration / 2, colours=4)
    except EditError:
        row["colours"] = []
    if meta.duration > max_seconds:
        row["note"] = "too long to read for reps"
        return row
    try:
        from . import lifts
        r = lifts.measure(str(path))
        row.update(lift=r.get("lift"), reps=[{"start": x["start"], "end": x["end"]} for x in r["reps"]],
                   sure=not r.get("unsure"))
    except Exception:                          # no MediaPipe, or no body found: try the bar's movement
        try:
            from . import reps
            r = reps.measure(str(path))
            row.update(reps=[{"start": x["start"], "end": x["end"]} for x in r["reps"]], sure=not r.get("unsure"))
        except EditError:
            pass
    return row


def index(folder: str | Path, out: str | Path = "library/footage-index.json", only: list[str] | None = None,
          log=print) -> list[dict]:
    """Read every clip in a folder (or only the names given) and save the index, keeping rows already read."""
    out = Path(out)
    rows = {r["file"]: r for r in (json.loads(out.read_text()) if out.exists() else [])}
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() not in VIDEO or (only and p.name not in only) or str(p) in rows:
            continue
        rows[str(p)] = read_clip(p)
        r = rows[str(p)]
        log(f"  {p.name}: {r['duration']:.0f}s, {r['lift'] or 'no lift read'}, {len(r['reps'])} rep(s)"
            + ("" if r["sure"] else " (unsure)"))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(list(rows.values()), indent=1) + "\n")
    return list(rows.values())


def whole_reps(rows: list[dict], lift: str | None = None, sure_only: bool = True, pad: float = 0.2) -> list[dict]:
    """Every whole rep in the index (optionally of one lift), with a little air, as {file, from, to, lift}."""
    out = []
    for r in rows:
        if lift and r.get("lift") != lift:
            continue
        if sure_only and not r.get("sure"):
            continue
        for rep in r.get("reps") or []:
            a, b = max(0.0, rep["start"] - pad), min(r["duration"], rep["end"] + pad)
            if 0.6 <= b - a <= 4.0:
                out.append({"file": r["file"], "from": round(a, 3), "to": round(b, 3), "lift": r.get("lift")})
    return out

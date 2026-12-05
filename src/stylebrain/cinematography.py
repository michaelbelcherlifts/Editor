"""Cinematography for shoot days (Michael, 3 Dec: "cinematic effects, as in cinematography"): camera angles
and in-camera transitions as data (`data/cinematography.json`, from the burner's 3 Dec tricks report), the
check that a batch's shots cover enough angles, and the lines printed into the shoot list.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .edl import EditError

MIN_ANGLES = 4          # a batch day should cover at least this many angles


@lru_cache(maxsize=1)
def library() -> dict:
    return json.loads((Path(__file__).parent / "data" / "cinematography.json").read_text())


def angles() -> list[dict]:
    return library()["angles"]


def in_camera() -> list[dict]:
    return library()["in_camera"]


def angle(aid: str) -> dict:
    for a in angles():
        if a["id"] == aid:
            return a
    raise EditError(f"no angle {aid}; angles: {', '.join(a['id'] for a in angles())}")


def covered(shots: list[str]) -> list[str]:
    """The angle ids that a list of shot lines names (by the angle's keywords, case ignored)."""
    text = " | ".join(shots).lower()
    return [a["id"] for a in angles() if any(k in text for k in a["keys"])]


def coverage(shots: list[str], need: int = MIN_ANGLES) -> dict:
    """How many angles the shots cover, whether that is enough, and angles to add (in library order)."""
    got = covered(shots)
    missing = [a["id"] for a in angles() if a["id"] not in got]
    return {"angles": got, "count": len(got), "need": need, "ok": len(got) >= need,
            "add": missing[:max(0, need - len(got))]}


def shot_lines(ids: list[str] | None = None, transitions: bool = True) -> list[str]:
    """Shoot-list lines: each angle as 'Name: how', then each in-camera transition as end A / start B / cut."""
    out = [f"{a['name']}: {a['how']}" for a in (angles() if ids is None else [angle(i) for i in ids])]
    if transitions:
        out += [f"In-camera: {t['name']}: end A: {t['end_a']} Start B: {t['start_b']} Cut {t['cut']}."
                for t in in_camera()]
    return out


def format_library() -> str:
    lines = ["Camera angles"]
    lines += [f"  {a['id']:<16} {a['name']}: {a['how']}" for a in angles()]
    lines.append("\nIn-camera transitions (filmed, cut in the edit)")
    for t in in_camera():
        lines += [f"  {t['id']:<16} {t['name']}", f"      end A: {t['end_a']}", f"      start B: {t['start_b']}",
                  f"      cut: {t['cut']}"]
    return "\n".join(lines)

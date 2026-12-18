"""Script frames: proven creators' scripts kept as line-by-line frames with [SLOTS] for Michael's words.

Michael, 16 Dec 2026: "look at Vince Wilkinson's scripts and then take those structures and almost copy them,
but apply them to stat maxing... almost word for word, but obviously placeholders for what I'm saying. That way
the pacing makes sense and we have a proven concept. But obviously not strongman stuff."

A frame (`library/frames/<creator>.json`) is one proven Short: its source and views, why it holds, its pace, the
loop it opens first, how it fits the stat maxing box, and its lines. Each line is what was said with the
creator's own content swapped for a `[SLOT]`, and the question the line leaves the viewer with (`opens`), so a
filled frame is already in the loop-on-every-line shape `voice-check --loops` reads. `fill` writes a script
from a frame and the values given; a slot with no value stays in brackets for Michael to say in his own words.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

LIB = Path(__file__).resolve().parents[2] / "library" / "frames"
SLOT = re.compile(r"\[([A-Z][A-Z0-9_]*)\]")
# What a frame must never carry over from the creator (Michael's limits, 16 Dec 2026).
BANNED = (
    (r"life'?s short", "the creator's sign-off; use [SIGN_OFF]"),
    (r"\bday \d+\s*/\s*100\b|\bcheck[- ]?in\b", "the Day N/100 check-in format"),
    (r"\b(atlas )?stones?\b|\byoke\b|\blog press\b|\bstrongman\b", "strongman content"),
)


def load(creator: str | None = None, lib: Path = LIB) -> list[dict]:
    """Every frame, each with its creator's name added; one creator's when named (file stem, such as vince)."""
    out = []
    for f in sorted(lib.glob("*.json")):
        if creator and f.stem != creator:
            continue
        data = json.loads(f.read_text())
        for fr in data["frames"]:
            out.append({**fr, "creator": data["creator"], "file": f.stem})
    return out


def get(frame_id: str, lib: Path = LIB) -> dict:
    for fr in load(lib=lib):
        if fr["id"] == frame_id:
            return fr
    raise KeyError(f"no frame {frame_id!r}; `stylebrain frames` lists them")


def slots(frame: dict) -> list[str]:
    """The slots its lines use, in the order they are first said."""
    seen: list[str] = []
    for ln in frame["lines"]:
        for s in SLOT.findall(ln["say"]):
            if s not in seen:
                seen.append(s)
    return seen


def fill(frame: dict, values: dict | None = None, example: bool = False) -> str:
    """The frame as a script file: one spoken line per line, `# opens:` under each. Slots with no value stay."""
    vals = dict(frame.get("example", {})) if example else {}
    vals.update(values or {})
    out = []
    for ln in frame["lines"]:
        out.append(SLOT.sub(lambda m: str(vals.get(m.group(1), m.group(0))), ln["say"]))
        if ln.get("opens"):
            out.append(f"# opens: {ln['opens']}")
    return "\n".join(out) + "\n"


def problems(frame: dict) -> list[str]:
    """What is wrong with a frame as data: missing source or views, a line with no question, or a carried-over ban."""
    bad = []
    src = frame.get("source", {})
    if not (src.get("id") and src.get("views")):
        bad.append("no source video or views")
    for key in ("why", "pace", "loop1", "box", "lines"):
        if not frame.get(key):
            bad.append(f"no {key}")
    lines = frame.get("lines", [])
    for i, ln in enumerate(lines[:-1], 1):
        if not str(ln.get("opens", "")).rstrip().endswith("?"):
            bad.append(f"line {i} opens no question")
    asked = [ln["opens"].lower() for ln in lines if ln.get("opens")]
    if len(asked) != len(set(asked)):
        bad.append("the same question is opened twice")
    text = " ".join([ln["say"] for ln in lines] + [str(v) for v in frame.get("example", {}).values()])
    for pat, why in BANNED:
        if re.search(pat, text, re.IGNORECASE):
            bad.append(f"carries over {why}")
    return bad


def format_list(frames: list[dict]) -> str:
    rows = [f"{'id':<18}{'views':>11}{'s':>5}  name  (source)"]
    for fr in sorted(frames, key=lambda f: -f["source"]["views"]):
        s = fr["source"]
        rows.append(f"{fr['id']:<18}{s['views']:>11,}{s['seconds']:>5}  {fr['name']}  ({fr['creator']}: {s['title']})")
    rows.append("`stylebrain frames ID` shows one; add --example or --fill SLOT=TEXT ... --out FILE to write a script.")
    return "\n".join(rows)


def format_frame(fr: dict) -> str:
    s = fr["source"]
    out = [f"{fr['name']}  [{fr['id']}]",
           f"Source: {fr['creator']}, \"{s['title']}\", {s['views']:,} views, {s['seconds']} s, https://youtube.com/shorts/{s['id']}"]
    for a in fr.get("also", []):
        out.append(f"  also: \"{a['title']}\", {a['views']:,} views, {a['seconds']} s, https://youtube.com/shorts/{a['id']}")
    out += [f"Why it works: {fr['why']}", f"Pace: {fr['pace']}", f"Length: {fr.get('length', '')}",
            f"Loop 1: {fr['loop1']}", f"Box: {fr['box']}"]
    for key, label in (("box_hook", "Box hook line"), ("short_hook", "Short version hook")):
        if fr.get(key):
            out.append(f"{label}: {fr[key]}")
    out.append("Slots:")
    hints = fr.get("slots", {})
    for sl in slots(fr):
        ex = fr.get("example", {}).get(sl)
        out.append(f"  [{sl}] {hints.get(sl, '')}" + (f"  (example: {ex})" if ex else ""))
    return "\n".join(out)

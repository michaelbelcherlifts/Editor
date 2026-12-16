"""Unslop: the signs that make an edit look machine-made, checked on its text and plan.

hugomxnning's "unslop" list (DM reel #13, docs/techniques/saved-reels-nov-2026.md): every word
over-animated, the same italic font everywhere, emojis and icons, dead space over 100 ms,
everything popping in, rounded corners on every box.

`lint(path)` reads captions or on-screen text (a .txt with one line per text, or an .srt) or a
plan (.json: any object with a "text" key is read as one on-screen text, with its `entry`,
`unit`, `family`/`font`, `look`, `radius` and `icon` when given). It flags only what the words
and the plan show. Not checked here, because they need the picture or the cut:

- dead space over 100 ms: run `stylebrain preshow VIDEO` (pauses, black frames) on the render;
- anything about how the motion looks on screen beyond the entry names in the plan.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .edl import EditError

NOT_CHECKED = [
    "dead space over 100 ms: needs the cut, run `stylebrain preshow VIDEO` on the render",
    "how the motion actually looks: only the plan's entry names are read",
]

# Emoji and pictograph ranges, plus the variation selector that turns a symbol into an emoji.
EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002B50\U00002B55️]")
POP_ENTRIES = {"pop", "slam", "step_pop", "stamp", "shrink_in", "step_grow", "spin", "bounce"}
MOST = 0.8      # share of texts that makes a sign "everywhere"
AT_LEAST = 3    # fewer texts than this are too few to call a habit


def _texts_from_json(data) -> list[dict]:
    out = []
    if isinstance(data, dict):
        if isinstance(data.get("text"), str):
            out.append(data)
        for v in data.values():
            if isinstance(v, (dict, list)):
                out += _texts_from_json(v)
    elif isinstance(data, list):
        for v in data:
            out += _texts_from_json(v)
    return out


def read(path: str | Path) -> list[dict]:
    """The on-screen texts in a file, each a dict with at least "text"."""
    p = Path(path)
    if not p.exists():
        raise EditError(f"no file {p}")
    raw = p.read_text()
    if p.suffix.lower() == ".json":
        return _texts_from_json(json.loads(raw))
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if p.suffix.lower() == ".srt":
        lines = [ln for ln in lines if not ln.isdigit() and "-->" not in ln]
    return [{"text": ln} for ln in lines]


def _unit(item: dict) -> str | None:
    if item.get("unit"):
        return str(item["unit"])
    if item.get("per_word"):
        return "word"
    entry = item.get("entry")
    if entry:
        from .textfx import ENTRIES
        return ENTRIES.get(entry, (None,))[0]
    return None


def _italic(item: dict) -> bool:
    font = f"{item.get('family', '')} {item.get('font', '')}".lower()
    return ("italic" in font or item.get("italic") is True or str(item.get("style", "")).lower() == "italic"
            or re.search(r"\*[^*\s][^*]*\*", item["text"]) is not None)


def _boxed(item: dict) -> bool:
    return item.get("look") in ("box", "pill", "pixelbox") or "radius" in item or "corner_radius" in item


def _rounded(item: dict) -> bool:
    r = item.get("radius", item.get("corner_radius", 0)) or 0
    return item.get("look") == "pill" or item.get("rounded") is True or (isinstance(r, (int, float)) and r > 0)


def lint(path: str | Path) -> dict:
    """Flags for the machine-made signs found in a text or plan file, with a fix for each."""
    items = read(path)
    flags = []

    def flag(sign: str, found: str, fix: str) -> None:
        flags.append({"sign": sign, "found": found, "fix": fix})

    emoji = [i["text"] for i in items if EMOJI.search(i["text"])]
    icons = [i["text"] for i in items if i.get("icon") or i.get("emoji")]
    if emoji or icons:
        flag("emojis and icons", f"{len(emoji) + len(icons)} text(s), e.g. \"{(emoji + icons)[0]}\"",
             "take the emojis and icons out; let the words and the picture carry it")

    units = [_unit(i) for i in items if _unit(i)]
    per_word = [u for u in units if u in ("word", "letter")]
    if len(units) >= AT_LEAST and len(per_word) / len(units) >= MOST:
        flag("every word animated", f"{len(per_word)} of {len(units)} animated texts come in word by word or letter by letter",
             "animate the one word that matters; let the rest of the line come in whole or cut on")

    if len(items) >= AT_LEAST and all(_italic(i) for i in items):
        flag("one italic font everywhere", f"all {len(items)} texts are italic",
             "keep italic for the one accent word; set the rest upright")

    entries = [i["entry"] for i in items if i.get("entry")]
    pops = [e for e in entries if e in POP_ENTRIES]
    if len(entries) >= AT_LEAST and len(pops) / len(entries) >= MOST:
        flag("everything popping in", f"{len(pops)} of {len(entries)} texts scale in ({', '.join(sorted(set(pops)))})",
             "cut most texts on with no entry; save the pop for one moment")

    boxed = [i for i in items if _boxed(i)]
    if len(boxed) >= 2 and all(_rounded(i) for i in boxed):
        flag("rounded corners on every box", f"all {len(boxed)} boxes are rounded",
             "square the boxes, or drop the box and use a shadow or outline")

    return {"texts": len(items), "flags": flags, "not_checked": NOT_CHECKED}


def format_report(r: dict) -> str:
    lines = [f"{r['texts']} texts read; " + (f"{len(r['flags'])} machine-made sign(s)" if r["flags"] else "no machine-made signs found")]
    for f in r["flags"]:
        lines.append(f"  {f['sign']}: {f['found']}. Fix: {f['fix']}")
    lines.append("not checked from text: " + "; ".join(r["not_checked"]))
    return "\n".join(lines)

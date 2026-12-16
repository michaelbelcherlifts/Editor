"""The footage index: one row per clip of his own footage, so picking footage is a lookup.

Until now choosing a clip meant opening it. The index (`library/footage-index.json`, not committed)
keeps what the local readers already know about each clip: its shoot, length, frame and sound, whether
he talks in it and how it starts (from `<clip>.words.json`), the lift and rep count (from `reps`),
tags added by hand, and which finished videos have used it (from the video records). `footage-index`
fills it; `footage-find` answers "an unused vertical squat clip with at least three reps".

Nothing here opens a picture for judgement: every field is measured by a script or typed by hand.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .edl import EditError

FILE = Path("library") / "footage-index.json"
LIFTS = ("bench", "squat", "deadlift", "sumo")
TALKS_FROM = 5          # words in a clip before it counts as one he talks in
# the words that name a lift when he says them; a clip is named from speech only when one lift is said
SAID = {"squat": ("squat", "squats", "squatting", "squatted"), "bench": ("bench", "benching", "benched"),
        "deadlift": ("deadlift", "deadlifts", "deadlifting", "deadlifted"), "sumo": ("sumo",)}


def path(base: str | Path = ".") -> Path:
    return Path(base) / FILE


def load(base: str | Path = ".") -> dict:
    p = path(base)
    return json.loads(p.read_text()) if p.exists() else {"clips": {}}


def save(index: dict, base: str | Path = ".") -> Path:
    p = path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n")
    return p


def key(clip: str | Path) -> str:
    return str(Path(clip).expanduser().resolve())


def _shoot(clip: Path) -> str | None:
    """The shoot a clip belongs to: the nearest folder above it that holds a `shoot.json`."""
    for parent in list(clip.parents)[:3]:
        if (parent / "shoot.json").exists():
            return parent.name
    return None


def _speech(clip: Path, transcripts: str | Path | None = None) -> dict | None:
    """Whether he talks, from a saved transcript. None when the clip has not been transcribed."""
    from . import transcript
    spots = [clip.with_suffix(".words.json")]
    if transcripts:
        spots = [Path(transcripts) / (clip.stem + ".words.json"), Path(transcripts) / (clip.stem + ".json")] + spots
    for p in spots:
        if p.exists():
            words = transcript.load_words(p)
            said = {w.text.strip().lower().strip(".,!?'\"") for w in words}
            named = [lift for lift, forms in SAID.items() if said & set(forms)]
            if "sumo" in named:
                named = ["sumo"] if set(named) <= {"sumo", "deadlift"} else named
            return {"words": len(words), "talks": len(words) >= TALKS_FROM, "lifts_said": named,
                    "starts": " ".join(w.text.strip() for w in words[:10]),
                    "from": round(words[0].start, 2) if words else None}
    return None


def _reps(clip: Path, base: str | Path, measure: bool) -> dict | None:
    """Rep count and lift from the saved `reps` reading; measured now when asked."""
    from . import reps
    p = reps.path_for(str(clip), base)
    if not p.exists() and measure:
        try:
            reps.save(reps.measure(str(clip)), base)
        except EditError:      # too short to hold a rep, or unreadable: indexed without reps
            return None
    if not p.exists():
        return None
    data = json.loads(p.read_text())
    found = data.get("reps", [])
    return {"count": len(found), "unsure": bool(data.get("unsure")), "lift": data.get("lift"),
            "set": [round(found[0]["start"], 2), round(found[-1]["end"], 2)] if found else None}


def _body(clip: Path, base: str | Path) -> dict | None:
    """The lift read from the body (`lifts`, needs MediaPipe). A reading the reader is not sure of is
    kept as a guess: handheld clips are often marked unsure because camera shake reads as cuts."""
    try:
        from . import lifts
        r = lifts.measure(str(clip), base=str(base))
    except (ImportError, EditError, OSError):
        return None
    if not r.get("lift"):
        return {"lift": None, "sure": False, "reps": 0}
    return {"lift": r["lift"], "sure": not r.get("unsure"), "reps": len(r.get("reps") or []),
            "why": " ".join(str(r.get("note") or "").split())[:200] or None}


def describe_clip(clip: str | Path, base: str | Path = ".", transcripts: str | Path | None = None,
                  measure_reps: bool = False, read_lift: bool = False, old: dict | None = None, today: str | None = None) -> dict:
    """One clip's row. Hand-set fields (`lift` typed by hand, `tags`, `note`) are kept from `old`."""
    from . import media
    clip = Path(clip).expanduser()
    if not clip.exists():
        raise EditError(f"no file at {clip}")
    old = old or {}
    info = media.info(str(clip))
    stat = clip.stat()
    row = {"path": key(clip), "name": clip.name, "shoot": _shoot(clip.resolve()),
           "seconds": round(info.frames / info.fps, 2) if info.fps else None,
           "width": info.width, "height": info.height, "fps": round(info.fps, 3),
           "vertical": info.height > info.width, "audio": media.has_audio(str(clip)),
           "size": stat.st_size, "speech": _speech(clip, transcripts), "reps": _reps(clip, base, measure_reps),
           "lift": old.get("lift"), "lift_by": old.get("lift_by"), "body": old.get("body"), "tags": old.get("tags", []), "note": old.get("note"),
           "used_in": old.get("used_in", []), "indexed": today or dt.date.today().isoformat()}
    if row["lift_by"] != "hand" and row["reps"] and row["reps"].get("lift"):
        row["lift"], row["lift_by"] = row["reps"]["lift"], "pose"
    if read_lift and row["lift_by"] != "hand":
        row["body"] = _body(clip, base) or row["body"]
    body = row["body"] or {}
    if row["lift_by"] in (None, "pose", "speech") and body.get("lift") and body.get("sure"):
        row["lift"], row["lift_by"] = body["lift"], "pose"
    said = (row["speech"] or {}).get("lifts_said") or []
    if row["lift_by"] in (None, "speech"):
        row["lift"], row["lift_by"] = (said[0], "speech") if len(said) == 1 else (None, None)
    row["lift_guess"] = body.get("lift") if not row["lift"] and not body.get("sure") else None
    return row


def add(clips: list[str | Path], base: str | Path = ".", transcripts: str | Path | None = None,
        measure_reps: bool = False, read_lift: bool = False, lift: str | None = None, tags: list[str] | None = None,
        note: str | None = None, today: str | None = None) -> list[dict]:
    """Index clips (again): measured fields are refreshed, hand-set ones kept unless given here."""
    if lift and lift not in LIFTS:
        raise EditError(f"a lift is one of {', '.join(LIFTS)}")
    index, out = load(base), []
    for clip in clips:
        row = describe_clip(clip, base, transcripts, measure_reps, read_lift, index["clips"].get(key(clip)), today)
        if lift:
            row["lift"], row["lift_by"], row["lift_guess"] = lift, "hand", None
        if tags:
            row["tags"] = sorted(set(row["tags"]) | set(tags))
        if note:
            row["note"] = note
        index["clips"][row["path"]] = row
        out.append(row)
    mark_used(index, base)
    save(index, base)
    return out


def mark_used(index: dict, base: str | Path = ".") -> int:
    """Fill each clip's `used_in` from the video records: a recipe's source files, by path or file name."""
    from . import record
    by_path: dict[str, set] = {}
    by_name: dict[str, set] = {}
    for rec in record.load_all(base):
        recipe = rec.get("recipe") or {}
        files = list((recipe.get("source") or {}).get("files") or [])
        files += [s.get("source") for s in recipe.get("structure") or [] if isinstance(s, dict) and s.get("source")]
        for f in files:
            by_path.setdefault(key(f), set()).add(rec["id"])
            by_name.setdefault(Path(f).name, set()).add(rec["id"])
    n = 0
    for k, row in index["clips"].items():
        used = sorted(by_path.get(k, set()) | by_name.get(row["name"], set()))
        n += used != row.get("used_in")
        row["used_in"] = used
    return n


def find(index: dict, lift: str | None = None, min_reps: int | None = None, speech: bool | None = None,
         unused: bool = False, vertical: bool | None = None, shoot: str | None = None, tag: str | None = None,
         min_seconds: float | None = None, max_seconds: float | None = None, words: str | None = None,
         guesses: bool = False) -> list[dict]:
    """Clips that fit, least used first, then newest shoot."""
    out = []
    for row in index["clips"].values():
        reps = (row.get("reps") or {}).get("count")
        talks = (row.get("speech") or {}).get("talks")
        if lift and row.get("lift") != lift and not (guesses and row.get("lift_guess") == lift):
            continue
        if min_reps is not None and (reps is None or reps < min_reps):
            continue
        if speech is not None and talks is not speech:
            continue
        if unused and row.get("used_in"):
            continue
        if vertical is not None and row.get("vertical") is not vertical:
            continue
        if shoot and shoot.lower() not in (row.get("shoot") or "").lower():
            continue
        if tag and tag not in row.get("tags", []):
            continue
        if min_seconds is not None and (row.get("seconds") or 0) < min_seconds:
            continue
        if max_seconds is not None and (row.get("seconds") or 0) > max_seconds:
            continue
        if words and words.lower() not in ((row.get("speech") or {}).get("starts") or "").lower():
            continue
        out.append(row)
    return sorted(out, key=lambda r: (bool(lift) and r.get("lift") != lift, len(r.get("used_in", [])), -(_day(r.get("shoot")) or 0), r["name"]))


def _day(shoot: str | None) -> int | None:
    digits = "".join(c for c in (shoot or "")[:10] if c.isdigit())
    return int(digits) if len(digits) == 8 else None


def gaps(index: dict) -> dict:
    """What the index does not know yet, so the readers can be run on those clips."""
    rows = list(index["clips"].values())
    return {"clips": len(rows),
            "no_transcript": [r["name"] for r in rows if r.get("audio") and r.get("speech") is None],
            "no_reps": [r["name"] for r in rows if r.get("reps") is None],
            "no_lift": [r["name"] for r in rows if (r.get("reps") or {}).get("count") and not r.get("lift")],
            "missing": [r["name"] for r in rows if not Path(r["path"]).exists()]}


def format_rows(rows: list[dict]) -> str:
    if not rows:
        return "no clip fits"
    lines = []
    for r in rows:
        reps = r.get("reps")
        speech = r.get("speech")
        bits = [f"{r['seconds']:g} s" if r.get("seconds") else "", "vertical" if r.get("vertical") else "wide",
                (r["lift"] + (" (from what he says)" if r.get("lift_by") == "speech" else "")) if r.get("lift")
                else (r["lift_guess"] + "? (the body reader's guess, not sure)") if r.get("lift_guess") else "",
                (f"{reps['count']} reps" + (" (unsure)" if reps["unsure"] else "")) if reps else "reps not read",
                ("talks: \"" + speech["starts"] + "\"" if speech["talks"] else "no talking") if speech else "not transcribed",
                ", ".join(r.get("tags", [])),
                ("used in " + ", ".join(r["used_in"])) if r.get("used_in") else "unused"]
        lines.append(f"{r['name']}  [{r.get('shoot') or 'no shoot'}]\n    " + "; ".join(b for b in bits if b) + f"\n    {r['path']}")
    return "\n".join(lines)


def format_gaps(g: dict) -> str:
    lines = [f"{g['clips']} clips indexed."]
    for k, label, fix in (("no_transcript", "not transcribed", "`transcribe CLIP`"), ("no_reps", "reps not read", "`reps CLIP` or `footage-index --reps`"),
                          ("no_lift", "have reps but no lift named", "`footage-index CLIP --lift NAME`"),
                          ("missing", "no longer at their path", "index them again from where they are")):
        if g[k]:
            lines.append(f"  {len(g[k])} {label} ({fix}): " + ", ".join(g[k][:8]) + (" ..." if len(g[k]) > 8 else ""))
    return "\n".join(lines)


def whole_reps(index: dict, lift: str | None = None, sure_only: bool = True, pad: float = 0.2,
               base: str | Path = ".") -> list[dict]:
    """Every whole rep in the index (optionally of one lift), with a little air, as {file, from, to, lift}: the
    cutaways the remix engine may use. Rep times come from the saved `reps` reading of each clip; a reading
    marked unsure is left out (unsure reps are checked by eye first)."""
    from . import reps as rp
    out = []
    for row in (index.get("clips") or {}).values():
        if lift and row.get("lift") != lift:
            continue
        if not row.get("reps") or (sure_only and row["reps"].get("unsure")):
            continue
        p = rp.path_for(row["path"], base)
        if not p.exists():
            continue
        found = json.loads(p.read_text()).get("reps", [])
        for rep in found:
            a, b = max(0.0, rep["start"] - pad), min(row.get("seconds") or rep["end"] + pad, rep["end"] + pad)
            if 0.6 <= b - a <= 4.0:
                out.append({"file": row["path"], "from": round(a, 3), "to": round(b, 3), "lift": row.get("lift")})
    return out

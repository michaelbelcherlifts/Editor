"""The story bank (DM reel #17, bennettlooper: "experiences + lessons = unlimited stories"): things that
happened to Michael, and lessons, kept apart so any experience can carry any lesson. `ideas` pairs the
unused experiences with lessons (its own lesson first, then the others) into reel ideas in the
`idea-import` JSON format (docs/trend-scout.md, "Trend report").

His experiences are private: the bank lives outside the public repo, in ~/.stylebrain/story-bank.json
(STYLEBRAIN_STORY_BANK overrides the path).
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from .edl import EditError


def path() -> Path:
    return Path(os.environ.get("STYLEBRAIN_STORY_BANK") or Path.home() / ".stylebrain" / "story-bank.json")


def load(p: str | Path | None = None) -> dict:
    p = Path(p) if p else path()
    if not p.exists():
        return {"experiences": [], "lessons": []}
    d = json.loads(p.read_text())
    d.setdefault("experiences", [])
    d.setdefault("lessons", [])
    return d


def save(bank: dict, p: str | Path | None = None) -> Path:
    p = Path(p) if p else path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(bank, indent=1, ensure_ascii=False) + "\n")
    return p


def _next(items: list, prefix: str) -> str:
    return f"{prefix}{max([int(i['id'][1:]) for i in items] or [0]) + 1}"


def add_lesson(bank: dict, text: str) -> dict:
    text = text.strip()
    if not text:
        raise EditError("a lesson needs words")
    for les in bank["lessons"]:
        if les["text"].lower() == text.lower():
            return les
    les = {"id": _next(bank["lessons"], "l"), "text": text, "added": date.today().isoformat()}
    bank["lessons"].append(les)
    return les


def add(bank: dict, experience: str, lesson: str | None = None, pillar: str = "life") -> dict:
    """An experience (what happened), with the lesson it taught if he has one."""
    from .content import PILLARS
    experience = experience.strip()
    if not experience:
        raise EditError("an experience needs words")
    if pillar not in PILLARS:
        raise EditError(f"pillar is one of {', '.join(PILLARS)}")
    e = {"id": _next(bank["experiences"], "e"), "text": experience, "pillar": pillar, "lessons": [],
         "used": False, "added": date.today().isoformat()}
    if lesson:
        e["lessons"].append(add_lesson(bank, lesson)["id"])
    bank["experiences"].append(e)
    return e


def mark_used(bank: dict, ids: list[str]) -> None:
    known = {e["id"]: e for e in bank["experiences"]}
    for i in ids:
        if i not in known:
            raise EditError(f"no experience {i!r}; `story-bank list` lists them")
        known[i]["used"] = True


def ideas(bank: dict, count: int = 5) -> list[dict]:
    """Up to `count` reel ideas: each unused experience with a lesson, its own first, then the others in turn,
    so no two ideas share a pair. Ready for `stylebrain idea-import FILE --source story-bank`."""
    lessons = {les["id"]: les for les in bank["lessons"]}
    free = [e for e in bank["experiences"] if not e.get("used")]
    if not free or not lessons:
        return []
    order = list(lessons)
    seqs = []
    for n, e in enumerate(free):
        own = [i for i in e.get("lessons", []) if i in lessons]
        rest = [i for i in order if i not in own]
        rest = rest[n % len(rest):] + rest[:n % len(rest)] if rest else []
        seqs.append((e, own + rest))
    pairs = [(e, lessons[seq[r]]) for r in range(len(order)) for e, seq in seqs if r < len(seq)]
    out = []
    for e, les in pairs:
        out.append({
            "title": f"{e['text']} (lesson: {les['text']})",
            "pillar": e.get("pillar", "life"),
            "format": "reel",
            "hook": e["text"],
            "note": f"story bank {e['id']} + {les['id']}: tell what happened, then land the lesson "
                    f"\"{les['text']}\" (DM reel #17, experiences + lessons).",
            "topic": "story",
            "pace": "steady",
            "goal": "follows",
        })
        if len(out) >= count:
            break
    return out


def list_text(bank: dict) -> str:
    lessons = {les["id"]: les["text"] for les in bank["lessons"]}
    lines = [f"Experiences ({sum(not e.get('used') for e in bank['experiences'])} unused):"]
    for e in bank["experiences"]:
        tag = "used" if e.get("used") else e.get("pillar", "life")
        own = "; ".join(lessons.get(i, i) for i in e.get("lessons", []))
        lines.append(f"  {e['id']:<5}{tag:<9}{e['text']}" + (f"  -> {own}" if own else ""))
    lines.append(f"Lessons ({len(bank['lessons'])}):")
    lines += [f"  {les['id']:<5}{les['text']}" for les in bank["lessons"]]
    return "\n".join(lines)

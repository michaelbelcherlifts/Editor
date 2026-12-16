"""The reels Michael DMs to the burner account: one catalog, so each is studied once and nothing is missed.

Michael, 15 Dec 2026: "I've been periodically sending you reels, and everything within them has value that you
should learn from and implement." `data/trend-scout/dm_scout.js` lists the shared posts in a burner message
thread; `stylebrain dm-log FILE` merges that list into the catalog and prints which reels are new. The catalog is
private (it names his accounts), so it lives beside the study notes in the project library, not in this public
repository: `<workspace>/project-library/trend-reports/dm-study/dm-reels.json`. The study notes (`reels.md`,
`*-batch*.md`) are read too, so a reel studied before is never counted as new.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

CODE = re.compile(r"instagram\.com/(?:p|reel|reels|tv)/([A-Za-z0-9_-]{6,})")


def study_dir(start: Path | None = None) -> Path:
    here = (start or Path(__file__)).resolve()
    repo = next((p for p in here.parents if (p / "pyproject.toml").is_file()), here.parent)
    return repo.parent / "project-library" / "trend-reports" / "dm-study"


def catalog_path(folder: Path | None = None) -> Path:
    return (folder or study_dir()) / "dm-reels.json"


def studied_codes(folder: Path) -> dict[str, str]:
    """Shortcode -> the note that studied it, from every markdown note in the study folder."""
    found: dict[str, str] = {}
    for md in sorted(folder.glob("*.md")):
        for code in CODE.findall(md.read_text(errors="ignore")):
            found.setdefault(code, md.name)
    return found


def load(folder: Path | None = None) -> dict:
    p = catalog_path(folder)
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {"about": __doc__.splitlines()[0], "reels": []}


def merge(scouted: list[dict], sender: str = "", folder: Path | None = None) -> tuple[list[dict], int]:
    """Add scouted posts to the catalog; returns the posts not yet studied and how many were new to the catalog."""
    folder = folder or study_dir()
    cat = load(folder)
    have = {r["code"]: r for r in cat["reels"]}
    studied = studied_codes(folder)
    added = 0
    for item in scouted:
        code = item.get("code") or (CODE.findall(item.get("href", "")) or [""])[0]
        if not code:
            continue
        if code not in have:
            have[code] = {"code": code, "href": item.get("href") or f"https://www.instagram.com/p/{code}/",
                          "creator": item.get("creator", ""), "text": item.get("text", ""), "sender": sender,
                          "found": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "studied": "", "built": []}
            added += 1
        if code in studied and not have[code].get("studied"):
            have[code]["studied"] = studied[code]
    cat["reels"] = sorted(have.values(), key=lambda r: (r.get("found", ""), r["code"]))
    folder.mkdir(parents=True, exist_ok=True)
    catalog_path(folder).write_text(json.dumps(cat, indent=1, ensure_ascii=False) + "\n")
    return [r for r in cat["reels"] if not r.get("studied")], added


def mark(code: str, note: str, built: list[str] | None = None, folder: Path | None = None) -> dict:
    """Record that a reel was studied (and what it became), so it never comes up as new again."""
    folder = folder or study_dir()
    cat = load(folder)
    for r in cat["reels"]:
        if r["code"] == code:
            r["studied"] = note
            r["built"] = sorted(set(r.get("built", [])) | set(built or []))
            catalog_path(folder).write_text(json.dumps(cat, indent=1, ensure_ascii=False) + "\n")
            return r
    raise KeyError(code)

"""Everything the dashboard reads that is not committed, carried between a computer and one shared folder.

"There shouldn't be any PC-only items. I want everything to live either here or on the GitHub." (Michael, 16 Dec 2026)

The code and the committed libraries live on GitHub. The rest (follower counts, what was posted, his notes, the
effect clips, the asset index and its small pictures, the research log, trend reports, the ledger, video records and
his private rules) lives in a shared folder: project files `dashboard/data/` in the cloud, any folder on a computer.
`push` writes what this computer has into it, `pull` takes it in, `status` says what differs, and `pack` / `unpack`
turn the folder into zips small enough to hand between computers. The originals of photos and clips are not carried
(they stay where `asset-add` filed them); the content plan has its own `plan-sync`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path

from .edl import EditError

MANIFEST = "manifest.json"
BUNDLE = "library/assets/bundle.json"          # the asset index and use log travel as a bundle, so two computers' rows merge
# (pattern under the working folder, how a pull treats a file both sides have)
CARRIED = (
    ("library/dashboard/*.json", "newer"), ("library/dashboard/example-*.mp4", "newer"), ("library/dashboard/previews/*", "newer"),
    ("library/dashboard/effects/*.mp4", "newer"), ("library/dashboard/effects/*.jpg", "newer"),
    ("library/assets/thumbs/*", "newer"), ("library/research/runs.json", "rows"),
    ("library/trends/*.md", "newer"), ("library/trends/*.json", "newer"), ("library/ledger/ledger.json", "newer"),
    ("library/records/*.json", "newer"), ("library/knowledge/private/*.json", "newer"),
)


def sha1(p: Path) -> str:
    h = hashlib.sha1()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def carried(base: str | Path = ".") -> dict[str, str]:
    """Every file here that travels, by its path under the working folder, with how a pull treats it."""
    base, out = Path(base), {}
    for pattern, how in CARRIED:
        for p in sorted(base.glob(pattern)):
            if p.is_file() and not p.name.startswith(("_", ".")):
                out[p.relative_to(base).as_posix()] = how
    return out


def _how(rel: str) -> str:
    from fnmatch import fnmatch
    return next((how for pattern, how in CARRIED if fnmatch(rel, pattern)), "newer")


def _is_carried(rel: str) -> bool:
    from fnmatch import fnmatch
    return ".." not in Path(rel).parts and not Path(rel).is_absolute() and any(fnmatch(rel, pattern) for pattern, _ in CARRIED)


def _manifest(shared: Path) -> dict:
    p = shared / MANIFEST
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"files": {}}


def _stamp(p: Path) -> str:
    return dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")


def push(shared: str | Path, base: str | Path = ".") -> dict:
    """Write what this computer has into the shared folder. A file the shared folder holds newer is left alone and named."""
    from . import assets
    base, shared = Path(base), Path(shared)
    man = _manifest(shared)
    sent, same, kept = [], 0, []
    for rel, how in carried(base).items():
        src, dst, was = base / rel, shared / rel, man["files"].get(rel)
        digest = sha1(src)
        if was and was["sha1"] == digest and dst.exists():
            same += 1
            continue
        if how == "rows" and dst.exists():
            rows = _rows(json.loads(dst.read_text(encoding="utf-8")), json.loads(src.read_text(encoding="utf-8")))
            dst.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        elif was and dst.exists() and was["at"] > _stamp(src):
            kept.append(rel)                     # someone pushed a newer one since; pull first
            continue
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        man["files"][rel] = {"sha1": sha1(dst), "at": _stamp(src), "size": dst.stat().st_size, "from": assets.computer()}
        sent.append(rel)
    if assets.load(base) or assets.uses(base):
        there = shared / BUNDLE
        bundle = assets.export(base)
        if there.exists():                       # rows another computer pushed stay in the bundle
            old = json.loads(there.read_text(encoding="utf-8"))
            mine = {a["id"] for a in bundle["assets"]} | {a.get("sha1") for a in bundle["assets"] if a.get("sha1")}
            bundle["assets"] += [a for a in old.get("assets", []) if a["id"] not in mine and a.get("sha1") not in mine]
            seen = {json.dumps(u, sort_keys=True) for u in bundle["uses"]}
            bundle["uses"] += [u for u in old.get("uses", []) if json.dumps(u, sort_keys=True) not in seen]
            have = {s["id"] for s in bundle["songs"]}
            bundle["songs"] += [s for s in old.get("songs", []) if s["id"] not in have]
        body = {k: v for k, v in bundle.items() if k != "made"}
        if not there.exists() or {k: v for k, v in json.loads(there.read_text(encoding="utf-8")).items() if k != "made"} != body:
            there.parent.mkdir(parents=True, exist_ok=True)
            there.write_text(json.dumps(bundle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            sent.append(BUNDLE)
    shared.mkdir(parents=True, exist_ok=True)
    man["pushed"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    (shared / MANIFEST).write_text(json.dumps(man, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"sent": sent, "same": same, "kept": kept}


def _rows(a: list, b: list) -> list:
    """Two logs as one: every row of either, once, in time order."""
    seen, out = set(), []
    for row in [*a, *b]:
        key = json.dumps(row, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(row)
    return sorted(out, key=lambda r: str(r.get("at", "")) if isinstance(r, dict) else "")


def pull(shared: str | Path, base: str | Path = ".", dry: bool = False) -> dict:
    """Take the shared folder in. A file only there is copied; one both have keeps the newer; a replaced file is kept
    under `library/dashboard/replaced/`; logs are joined; the asset bundle is merged row by row."""
    from . import assets
    base, shared = Path(base), Path(shared)
    if not (shared / MANIFEST).exists():
        raise EditError(f"{shared} has no {MANIFEST}: `dashboard-data push {shared}` on a computer that has the data makes it (or `unpack` the zips first)")
    man = _manifest(shared)
    new, replaced, same, mine_newer = [], [], 0, []
    aside = base / "library" / "dashboard" / "replaced" / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    for rel, row in sorted(man["files"].items()):
        src, dst = shared / rel, base / rel
        if not src.exists() or not _is_carried(rel):
            continue
        if not dst.exists():
            new.append(rel)
            if not dry:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                _set_time(dst, row["at"])
            continue
        if sha1(dst) == row["sha1"]:
            same += 1
            continue
        if _how(rel) == "rows":
            replaced.append(rel)
            if not dry:
                rows = _rows(json.loads(dst.read_text(encoding="utf-8")), json.loads(src.read_text(encoding="utf-8")))
                dst.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            continue
        if _stamp(dst) >= row["at"]:
            mine_newer.append(rel)
            continue
        replaced.append(rel)
        if not dry:
            (aside / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, aside / rel)
            shutil.copy2(src, dst)
            _set_time(dst, row["at"])
    merged = None
    if (shared / BUNDLE).exists() and not dry:
        merged = assets.merge(json.loads((shared / BUNDLE).read_text(encoding="utf-8")), base)
    return {"new": new, "replaced": replaced, "same": same, "mine_newer": mine_newer, "assets": merged,
            "aside": str(aside) if replaced and aside.exists() else None, "pushed": man.get("pushed")}


def _set_time(p: Path, iso: str) -> None:
    t = dt.datetime.fromisoformat(iso).timestamp()
    os.utime(p, (t, t))


def status(shared: str | Path, base: str | Path = ".") -> dict:
    """What a push and a pull would each move, without moving anything."""
    base, shared = Path(base), Path(shared)
    man = _manifest(shared)["files"]
    here = carried(base)
    only_here = [r for r in here if r not in man]
    only_there = [r for r in man if not (base / r).exists()]
    differ = [r for r in here if r in man and sha1(base / r) != man[r]["sha1"]]
    return {"only_here": only_here, "only_there": only_there, "differ": differ, "same": len(here) - len(only_here) - len(differ),
            "bytes": sum(v["size"] for v in man.values())}


def pack(shared: str | Path, out: str | Path, max_mb: float = 20.0) -> list[Path]:
    """The shared folder as zips no bigger than `max_mb`, for a hand-over that takes one file at a time."""
    shared, out = Path(shared), Path(out)
    if not (shared / MANIFEST).exists():
        raise EditError(f"{shared} has no {MANIFEST} to pack")
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in shared.rglob("*") if p.is_file() and p.suffix != ".zip")
    parts, size, limit = [[]], 0, max_mb * 1e6
    for p in files:
        n = p.stat().st_size
        if parts[-1] and size + n > limit:
            parts.append([])
            size = 0
        parts[-1].append(p)
        size += n
    made = []
    for k, part in enumerate(parts, 1):
        z = out / f"dashboard-data-{k}of{len(parts)}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as f:
            for p in part:
                f.write(p, p.relative_to(shared).as_posix())
        made.append(z)
    return made


def unpack(zips: list[str | Path], shared: str | Path) -> int:
    """Zips from `pack` back into a shared folder (then `pull` it). Nothing is written outside that folder."""
    shared = Path(shared).resolve()
    n = 0
    for z in zips:
        with zipfile.ZipFile(z) as f:
            for info in f.infolist():
                target = (shared / info.filename).resolve()
                if info.is_dir() or shared not in target.parents:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with f.open(info) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                n += 1
    return n

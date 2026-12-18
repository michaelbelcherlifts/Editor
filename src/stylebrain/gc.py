"""The garbage man: deletes one-use files a job leaves behind, keeps everything that will be used again.

Michael, 15 Dec 2026: "keep stuff that you will use again, but also set up scripts to automatically delete stuff
after you use them that will not be used again, almost like an automatic garbage man."

A sweep looks at the reel folders (`my-reels/<reel>`) and the editor's own `.stylebrain` folders in every
checkout beside this one, sorts every file by the rules below, and deletes only what a rule names as garbage.
It is a dry run unless `--yes`, and `--yes` is run only after he has seen the list and said yes (Michael,
18 Dec 2026: "it can ask before deleting", after a lock release deleted 48.5 GB on its own). Nothing deletes by
itself: `auto` in `~/.stylebrain/gc.json` only makes `edit-lock release` say what could go. Every deletion is written to `~/.stylebrain/gc-log.jsonl` (path, size, rule, time).

Never touched, whatever else matches (the keep rules run first):
  - anything on an external drive (`/Volumes/...`) and anything outside the swept folders
  - camera originals (C0001.MP4, IMG_1234.MOV, DSC..., PXL_..., GX...), and his Gym folder
  - finished exports: anything in an `export`/`exports`/`finals` folder, any video named final, 4K or Instagram
  - footage downloaded for a reel (bgsrc/, broll/, dl/, yt/, web/ ..., or named by a YouTube id): it may be
    used again, so it stays until it is filed in the asset library with `asset-add`
  - the asset library and songs (`library/`, `music/`), his markers, edit-lock files, pre-show receipts
  - words, transcripts, plans, edit lists, scripts and notes: every text file (.json .txt .md .py .drt .srt ...)
  - the edit history (`.stylebrain/<project>/v0001.json`, `HEAD`, `commands.jsonl`)
  - any file a saved Resolve timeline (.drt) in the reel points at
  - the reel the edit lock names, while it is held; and any reel he put on hold (`gc --hold REEL`)

Garbage, in any reel (only files untouched for `grace_days`, 3 by default):
  - check stills and frame dumps: everything in chk/, check/, focus/, review/, glance/, frames/, f/, and
    loose comp_*.jpg, f_*.jpg, chk*.jpg, *_grid.jpg, *.npy matte arrays
  - an older version of a render when a newer one sits beside it (bg_v1.mov when bg_v2.mov exists)
  - logs over 1 MB

Garbage once a reel is finished (it has a final export, nothing but the export changed for `finished_days`,
7 by default, or he said so with `gc --finish REEL`):
  - every remaining picture, video, sound or array file that is not kept above: layers, cut-outs and mattes
    (him.mp4, matte.mp4), wav extracts, review renders
    Old Resolve review timelines of that reel lose those clips (they show offline); the final export stays.

Caches (in `.stylebrain/renders`, older than `cache_days`, 14 by default): hash-named caption and preset
renders, which are made again on the next build that needs them. Staged layers (`.stylebrain/<p>/stages/vN`) of
a project untouched for `finished_days`, except its two newest versions.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import machine

DAY = 86400.0
MEDIA = {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi", ".mxf", ".wav", ".mp3", ".m4a", ".aac", ".flac",
         ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".exr", ".dpx", ".npy", ".npz", ".gif"}
TEXT = {".json", ".jsonl", ".txt", ".md", ".py", ".js", ".html", ".css", ".drt", ".drp", ".drb", ".srt", ".lrc",
        ".csv", ".cube", ".yml", ".yaml", ".toml", ".xml", ".fcpxml", ".edl", ".cmd", ".sh", ".setting", ".comp"}
CAMERA = re.compile(r"^(C\d{4}|IMG_\d+|DSC\w*\d+|PXL_.*|GX\d+|GOPR\d+|MVI_\d+|A\d{3}C\d+.*)\.\w+$", re.I)
EXPORT_DIRS = {"export", "exports", "finals", "final", "completed vids"}
DOWNLOAD_DIRS = {"bgsrc", "broll", "b-roll", "dl", "dl_hd", "yt", "web", "downloads", "xb", "mc", "pika", "sfxweb"}
YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
KEEP_DIRS = {"library", "music", "markers", "songs", "sfx", "sounds", "assets", "gym"}
EXPORT_NAME = re.compile(r"final|(?<![a-z])4k|instagram|\bIG\b", re.I)
CHECK_DIRS = {"chk", "check", "checks", "focus", "review", "glance", "frames", "f", "sheets_tmp"}
CHECK_NAME = re.compile(r"^(comp_|f_|chk|cmp\d)|_grid\.jpe?g$|\.npy$|\.npz$", re.I)
VERSION = re.compile(r"^(?P<stem>.*?)[_-]?(?P<tag>v|r)(?P<n>\d+)(?P<rest>[a-z]?)$", re.I)
STORE_KEEP = re.compile(r"^(v\d{4}\.json|HEAD|commands\.jsonl|CURRENT|plan-sync\.json|layers\.json|built.*)$")


@dataclass
class Settings:
    roots: list[str] = field(default_factory=list)
    grace_days: float = 3
    finished_days: float = 7
    cache_days: float = 14
    auto: bool = False
    hold: list[str] = field(default_factory=list)
    finished: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    path: str
    size: int
    rule: str
    delete: bool


def settings_path() -> Path:
    return machine.home() / "gc.json"


def log_path() -> Path:
    return machine.home() / "gc-log.jsonl"


def default_roots(start: Path | None = None) -> list[str]:
    """The reel folders and every checkout's .stylebrain beside the repository this runs from."""
    here = (start or Path(__file__)).resolve()
    repo = next((p for p in here.parents if (p / "pyproject.toml").is_file()), here.parent)
    work = repo.parent
    roots = [work / "my-reels"] + [c / ".stylebrain" for c in sorted(work.iterdir()) if (c / ".stylebrain").is_dir()]
    return [str(r) for r in roots if r.is_dir()]


def load() -> Settings:
    try:
        raw = json.loads(settings_path().read_text())
    except (OSError, ValueError):
        raw = {}
    s = Settings(**{k: v for k, v in raw.items() if k in Settings.__dataclass_fields__})
    if not s.roots:
        s.roots = default_roots()
    return s


def save(s: Settings) -> None:
    machine.home().mkdir(parents=True, exist_ok=True)
    settings_path().write_text(json.dumps(asdict(s), indent=2) + "\n")


def _newest(folder: Path, skip_exports: bool = False) -> float:
    newest = 0.0
    for dirpath, dirs, files in os.walk(folder):
        if skip_exports:
            dirs[:] = [d for d in dirs if d.lower() not in EXPORT_DIRS]
        for f in files:
            try:
                st = os.lstat(os.path.join(dirpath, f))
            except OSError:
                continue
            if skip_exports and Path(f).suffix.lower() in MEDIA and EXPORT_NAME.search(f):
                continue
            newest = max(newest, st.st_mtime)
    return newest


def has_export(reel: Path) -> bool:
    for dirpath, dirs, files in os.walk(reel):
        here = Path(dirpath)
        for f in files:
            if Path(f).suffix.lower() in {".mp4", ".mov", ".m4v"} and (
                    here.name.lower() in EXPORT_DIRS or EXPORT_NAME.search(f)):
                return True
    return False


def drt_refs(reel: Path) -> set[str]:
    """Every media path that a saved Resolve timeline in the reel points at (as resolved paths and bare names)."""
    refs: set[str] = set()
    for drt in reel.rglob("*.drt"):
        try:
            text = drt.read_bytes().decode("utf-8", "ignore")
        except OSError:
            continue
        for m in re.finditer(r"(/[^<>\"'\n]+?\.(?:mov|mp4|wav|png|jpg|mxf))", text, re.I):
            refs.add(str(Path(m.group(1))))
            refs.add(Path(m.group(1)).name)
    return refs


def _version_key(stem: str) -> tuple[str, int] | None:
    m = VERSION.match(stem)
    if not m or m.group("rest"):
        return None
    return m.group("stem").lower(), int(m.group("n"))


def superseded(files: list[Path]) -> set[Path]:
    """Older versions of a file when a newer one of the same name and kind sits in the same folder."""
    best: dict[tuple[str, str, str], int] = {}
    keyed = []
    for f in files:
        k = _version_key(f.stem)
        if k is None:
            continue
        key = (str(f.parent), k[0], f.suffix.lower())
        best[key] = max(best.get(key, -1), k[1])
        keyed.append((f, key, k[1]))
    return {f for f, key, n in keyed if n < best[key]}


def _keep_reason(path: Path, root: Path, refs: set[str]) -> str:
    rel = path.relative_to(root)
    parts = [p.lower() for p in rel.parts[:-1]]
    ext = path.suffix.lower()
    if str(path).startswith("/Volumes/"):
        return "on an external drive"
    if CAMERA.match(path.name):
        return "camera original"
    if any(p in EXPORT_DIRS for p in parts) or (ext in MEDIA and EXPORT_NAME.search(path.name)):
        return "finished export"
    if any(p in KEEP_DIRS for p in parts):
        return "asset library, music or markers"
    if any(p in DOWNLOAD_DIRS for p in parts) or (ext in MEDIA and YOUTUBE_ID.match(path.stem)):
        return "downloaded footage: kept to use again (file it with asset-add)"
    if ext in TEXT or ext == "" or path.name.endswith(".preshow.json"):
        return "words, plans, scripts and notes"
    if str(path.resolve()) in refs or path.name in refs:
        return "used by a saved Resolve timeline"
    if ext not in MEDIA and ext != ".log":
        return "not a picture, video or sound"
    return ""


def judge_reel(reel: Path, s: Settings, now: float, finished: bool) -> list[Verdict]:
    refs = drt_refs(reel)
    out: list[Verdict] = []
    files = [Path(d) / f for d, _, fs in os.walk(reel) for f in fs]
    old_versions = superseded([f for f in files if f.suffix.lower() in MEDIA])
    for f in files:
        try:
            st = f.lstat()
        except OSError:
            continue
        if f.is_symlink():
            continue
        keep = _keep_reason(f, reel, refs)
        if keep:
            out.append(Verdict(str(f), st.st_size, keep, False))
            continue
        age = (now - st.st_mtime) / DAY
        parts = {p.lower() for p in f.relative_to(reel).parts[:-1]}
        rule = ""
        if age >= s.grace_days:
            if parts & CHECK_DIRS or CHECK_NAME.search(f.name):
                rule = "check still or frame dump"
            elif f in old_versions:
                rule = "older version, a newer one sits beside it"
            elif f.suffix.lower() == ".log" and st.st_size > 1_000_000:
                rule = "big log"
        if not rule and finished and f.suffix.lower() in MEDIA:
            rule = "working file of a finished reel"
        out.append(Verdict(str(f), st.st_size, rule or ("too new" if age < s.grace_days else "kept while the "
                                                        "reel is in progress"), bool(rule)))
    return out


def judge_store(store: Path, s: Settings, now: float) -> list[Verdict]:
    """A checkout's .stylebrain: caches in renders/, old staged layers; never the edit history or markers."""
    out: list[Verdict] = []
    renders = store / "renders"
    if renders.is_dir():
        for f in renders.iterdir():
            if f.is_file() and f.suffix.lower() in MEDIA and re.search(r"[0-9a-f]{8,}", f.stem):
                st = f.stat()
                old = (now - st.st_mtime) / DAY >= s.cache_days
                out.append(Verdict(str(f), st.st_size, "cached render, made again when needed" if old else "too new",
                                   old))
    for project in (p for p in store.iterdir() if p.is_dir() and (p / "stages").is_dir()):
        if (now - _newest(project)) / DAY < s.finished_days:
            continue
        versions = sorted((v for v in (project / "stages").iterdir() if v.is_dir() and re.fullmatch(r"v\d+", v.name)),
                          key=lambda v: int(v.name[1:]))
        for v in versions[:-2]:
            for f in v.rglob("*"):
                if f.is_file() and f.suffix.lower() in MEDIA:
                    out.append(Verdict(str(f), f.stat().st_size, "staged layer of an old version", True))
    return out


def reels(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))


def sweep(s: Settings | None = None, *, only: str | None = None, now: float | None = None) -> dict:
    """Sort every file into kept and garbage. Deletes nothing."""
    s = s or load()
    now = now or time.time()
    lock = machine.read_lock() or {}
    busy = (lock.get("edit") or "").lower()
    report: dict = {"reels": {}, "stores": {}, "skipped": {}}
    for root in map(Path, s.roots):
        if not root.is_dir() or str(root).startswith("/Volumes/"):
            continue
        if root.name == ".stylebrain":
            if only is None:
                report["stores"][str(root)] = judge_store(root, s, now)
            continue
        for reel in reels(root):
            if only and reel.name != only:
                continue
            if reel.name in s.hold:
                report["skipped"][reel.name] = "on hold"
                continue
            if busy and (busy == reel.name.lower() or busy.startswith(reel.name.lower())
                         or reel.name.lower().startswith(busy)):
                report["skipped"][reel.name] = f"the edit lock holds {lock['edit']!r}"
                continue
            done = reel.name in s.finished or (
                has_export(reel) and (now - _newest(reel, skip_exports=True)) / DAY >= s.finished_days)
            report["reels"][reel.name] = {"finished": done, "files": judge_reel(reel, s, now, done)}
    return report


def garbage(report: dict) -> list[Verdict]:
    found = [v for r in report["reels"].values() for v in r["files"] if v.delete]
    found += [v for vs in report["stores"].values() for v in vs if v.delete]
    return found


def delete(found: list[Verdict], roots: list[str]) -> int:
    """Remove the files, inside the swept folders only, and log each one. Empty folders left behind go too."""
    allowed = [Path(r).resolve() for r in roots if not r.startswith("/Volumes/")]
    freed = 0
    machine.home().mkdir(parents=True, exist_ok=True)
    with log_path().open("a") as log:
        for v in found:
            p = Path(v.path)
            rp = p.resolve()
            if not any(rp.is_relative_to(a) for a in allowed) or str(rp).startswith("/Volumes/"):
                continue
            try:
                p.unlink()
            except OSError:
                continue
            freed += v.size
            log.write(json.dumps({"at": machine._now(), "path": v.path, "bytes": v.size, "rule": v.rule}) + "\n")
            parent = p.parent
            while parent.resolve() not in allowed and parent.parent.resolve() not in allowed and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
    return freed


def after_release(edit: str) -> str:
    """Run by `edit-lock release`. It never deletes: with `auto` on it says what could go, for him to say yes to."""
    s = load()
    if not s.auto:
        return ""
    found = garbage(sweep(s))
    if not found:
        return ""
    size = sum(v.size for v in found)
    return (f"garbage man: {len(found)} one-use files, {size / 1e9:.1f} GB could go. Nothing was deleted. "
            "Show him the list (`stylebrain gc`) and run `stylebrain gc --yes` only on his yes.")


def free_disk(path: str = "/") -> float:
    return shutil.disk_usage(path).free / 1e9

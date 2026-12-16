"""The media asset library: stills, B-roll, background videos, trending sounds and songs, kept once.

Michael, 7 Dec 2026: "I also want a way to organize all of the stills that we accumulate over time
... So that way we're not continuously scraping the internet for these photos and videos. We should
also have something for B-roll, different types of B-roll ... This also goes for trending sounds and
then also songs ... these should have like a last used along with what videos used them and how they
were used in the video. This goes for background videos as well."

Everything gathered for a video is filed here and looked up here (`find`) before anything is
downloaded again. The library is a folder (`library/assets/`, not committed):

    index.json                 one row per asset
    uses.json                  the use log: which video used what, when and how
    stills/<type>/             photos, stickers, screenshots (type: lifter, shoe, sticker, ...)
    broll/<type>/              B-roll clips by type (gym, food, city, ...)
    backgrounds/<type>/        background videos (minecraft, scenery, ...)
    sounds/<type>/             trending sounds and sound clips (often only a link)
    thumbs/                    a small picture of each still and clip, for the dashboard

Songs stay in the song library (`songs.py`, links downloaded on use); the use log covers them, and
the effects arsenal, under the same ids, so one log answers "what did this video use" and "where
was this used". The original files stay on the computer that added them (`on`); the index, the use
log and the thumbnails are small and travel between the Mac and the PC with `export` and `merge`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from .edl import EditError

KINDS = {            # kind: (id prefix, folder, what it is)
    "still": ("st", "stills", "photos, stickers and screenshots"),
    "broll": ("br", "broll", "B-roll clips"),
    "background": ("bg", "backgrounds", "background videos"),
    "sound": ("snd", "sounds", "trending sounds and sound clips"),
}
SONG = "song"        # songs live in the song library; the use log and the views here include them
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff"}
VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus"}
NOT_USED = "downloaded, not used"     # a manifest's `how` for a file gathered for a video but left out of the cut
THUMB_WIDTH = 480


def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "assets"


def _read(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def load(base: str | Path = ".") -> list[dict]:
    return _read(root(base) / "index.json")


def _save(items: list[dict], base: str | Path = ".") -> None:
    _write(root(base) / "index.json", items)


def uses(base: str | Path = ".") -> list[dict]:
    return _read(root(base) / "uses.json")


def computer() -> str:
    """This computer's short name in an asset's `on` list."""
    return {"darwin": "mac", "win32": "pc"}.get(sys.platform, "cloud")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "untitled"


def _words(values) -> list[str]:
    if isinstance(values, str):
        values = values.split(",")
    return list(dict.fromkeys(w.strip().lower() for w in (values or []) if w and w.strip()))


def _names(values) -> list[str]:
    if isinstance(values, str):
        values = values.split(",")
    return list(dict.fromkeys(w.strip() for w in (values or []) if w and w.strip()))


def sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def guess_kind(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    return "still" if ext in PICTURES else "sound" if ext in AUDIO else "broll"


def get(asset_id: str, base: str | Path = ".") -> dict:
    for a in load(base):
        if a["id"] == asset_id:
            return a
    raise EditError(f"no asset {asset_id!r} in the library; `stylebrain asset-find WORDS` searches it")


def file_of(asset: dict, base: str | Path = ".") -> Path | None:
    """The asset's file on this computer, or None when it is a link or held on another computer."""
    if not asset.get("file"):
        return None
    p = root(base) / asset["file"]
    return p if p.exists() else None


def clip_of(asset: dict, base: str | Path = ".") -> Path | None:
    """The small moving preview of a clip (`asset-previews` makes it), if this computer has one."""
    p = root(base) / "thumbs" / f"{asset['id']}.mp4"
    return p if p.exists() else None


def make_previews(base: str | Path = ".", only_missing: bool = True, seconds: float = 4.0, run=None) -> dict:
    """A small silent clip of every B-roll and background video whose file is on this computer, for the dashboard to
    play on hover. They sit in `thumbs/` beside the pictures, so `dashboard-data` carries them to other computers."""
    if run is None:
        from .media import run
    made, skipped, failed = [], 0, []
    (root(base) / "thumbs").mkdir(parents=True, exist_ok=True)
    for a in load(base):
        f = file_of(a, base)
        if not f or f.suffix.lower() not in VIDEOS:
            continue
        out = root(base) / "thumbs" / f"{a['id']}.mp4"
        if only_missing and out.exists():
            skipped += 1
            continue
        start = max(0.0, min(float(a.get("seconds") or 0) * 0.2, float(a.get("seconds") or 0) - seconds))
        try:
            run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}", "-t", f"{seconds:.2f}", "-i", str(f), "-an", "-vf",
                 "scale=320:320:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=12", "-c:v", "libx264", "-crf", "30", "-preset", "veryfast",
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)])
            made.append(a["id"])
        except Exception as err:      # one clip that will not read must not stop the rest
            out.unlink(missing_ok=True)
            failed.append(f"{a['id']}: {type(err).__name__}")
    return {"made": made, "skipped": skipped, "failed": failed}


def thumb_of(asset: dict, base: str | Path = ".") -> Path | None:
    if asset.get("thumb"):
        p = root(base) / asset["thumb"]
        if p.exists():
            return p
    f = file_of(asset, base)
    return f if f and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"} else None


def _measure(path: Path) -> dict:
    """Width, height and length, when ffprobe is there to say."""
    from .media import run
    try:
        out = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", str(path)])
        data = json.loads(out.stdout)
    except (EditError, ValueError):
        return {}
    got: dict = {}
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and s.get("width"):
            got.update(width=int(s["width"]), height=int(s["height"]))
            break
    try:
        seconds = float((data.get("format") or {}).get("duration") or 0)
    except ValueError:
        seconds = 0.0
    if seconds > 0.2 and path.suffix.lower() not in PICTURES:
        got["seconds"] = round(seconds, 2)
    return got


def make_thumb(path: Path, out: Path, seconds: float | None = None) -> bool:
    """A small picture of a still or of a clip a little way in. False when ffmpeg is missing or cannot read it."""
    from .media import run
    if path.suffix.lower() in AUDIO:
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    seek = ["-ss", f"{min(1.0, (seconds or 0) / 3):.2f}"] if path.suffix.lower() in VIDEOS else []
    try:
        run(["ffmpeg", "-v", "error", "-y", *seek, "-i", str(path), "-frames:v", "1", "-vf",
             f"scale='min({THUMB_WIDTH},iw)':-2", "-q:v", "5", str(out)])
    except EditError:
        return False
    return out.exists()


def add(file: str | Path | None, kind: str | None = None, title: str | None = None, *, type: str = "", tags=(), people=(),
        url: str = "", credit: str = "", note: str = "", found_for: str = "", origin: str = "", on: str | None = None,
        move: bool = False, base: str | Path = ".", today: str | None = None) -> dict:
    """File one asset. A file is copied in (the same file twice is one asset); with no file it is a link.

    Returns the asset with `already: True` when the same file or link was in the library before; what
    was known about it is kept and any new tags and people are added."""
    src = Path(file) if file else None
    if src is not None and not src.is_file():
        raise EditError(f"no file at {src}")
    if src is None and not url and not origin:
        raise EditError("give a file, or --url for something kept only as a link")
    kind = kind or (guess_kind(src) if src else "sound")
    if kind == SONG:
        raise EditError("songs go in the song library: `stylebrain song-add LINK`; `asset-use` logs their uses")
    if kind not in KINDS:
        raise EditError(f"kind is one of: {', '.join(KINDS)} (songs: song-add)")
    items = load(base)
    digest = sha1(src) if src else None
    same = next((a for a in items if (digest and a.get("sha1") == digest) or (not digest and url and a.get("url") == url and not a.get("sha1"))
                 or (not digest and not url and origin and a.get("origin") == origin)), None)
    here = on or computer()
    if same:
        same["tags"] = _words(same.get("tags", []) + _words(tags))
        same["people"] = _names(same.get("people", []) + _names(people))
        for k, v in (("url", url), ("credit", credit), ("note", note), ("found_for", found_for)):
            if v and not same.get(k):
                same[k] = v
        if src and not file_of(same, base):          # known from another computer's index: this computer now holds it too
            rel = Path(KINDS[same["kind"]][1]) / same["type"] / f"{same['id']}{src.suffix.lower()}"
            (root(base) / rel).parent.mkdir(parents=True, exist_ok=True)
            (shutil.move if move else shutil.copy2)(str(src), str(root(base) / rel))
            same.update(file=rel.as_posix(), bytes=(root(base) / rel).stat().st_size, **_measure(root(base) / rel))
            thumb = Path("thumbs") / f"{same['id']}.jpg"
            if make_thumb(root(base) / rel, root(base) / thumb, same.get("seconds")):
                same["thumb"] = thumb.as_posix()
        if src and here not in same.get("on", []):
            same.setdefault("on", []).append(here)
        _save(items, base)
        return {**same, "already": True}
    title = (title or "").strip() or (src.stem.replace("_", " ").replace("-", " ") if src else url or origin)
    prefix, folder, _ = KINDS[kind]
    kind_type = slug(type) if type else "general"
    aid, n = f"{prefix}-{slug(title)}", 2
    while any(a["id"] == aid for a in items):
        aid, n = f"{prefix}-{slug(title)}-{n}", n + 1
    asset = {"id": aid, "kind": kind, "type": kind_type, "title": title, "tags": _words(tags), "people": _names(people),
             "file": None, "thumb": None, "url": url.strip(), "credit": credit.strip(), "note": note.strip(),
             "found_for": found_for.strip(), "origin": origin or (str(src.resolve()) if src else ""),
             "added": today or dt.date.today().isoformat(), "on": [here] if (src or origin) else [], "sha1": digest}
    if src:
        rel = Path(folder) / kind_type / f"{aid}{src.suffix.lower()}"
        dest = root(base) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        (shutil.move if move else shutil.copy2)(str(src), str(dest))
        asset.update(file=rel.as_posix(), bytes=dest.stat().st_size, **_measure(dest))
        thumb = Path("thumbs") / f"{aid}.jpg"
        if make_thumb(dest, root(base) / thumb, asset.get("seconds")):
            asset["thumb"] = thumb.as_posix()
    _save(items + [asset], base)
    return asset


def set_fields(asset_id: str, base: str | Path = ".", **fields) -> dict:
    """Change what is written about an asset: title, type (the file moves folder), tags, people, url, credit, note."""
    items = load(base)
    a = next((x for x in items if x["id"] == asset_id), None)
    if a is None:
        raise EditError(f"no asset {asset_id!r} in the library")
    for k in ("title", "url", "credit", "note"):
        if fields.get(k) is not None:
            a[k] = str(fields[k]).strip()
    if fields.get("tags") is not None:
        a["tags"] = _words(fields["tags"])
    if fields.get("people") is not None:
        a["people"] = _names(fields["people"])
    if fields.get("type"):
        new = slug(fields["type"])
        old = file_of(a, base)
        if old and new != a["type"]:
            rel = Path(KINDS[a["kind"]][1]) / new / old.name
            (root(base) / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(root(base) / rel))
            a["file"] = rel.as_posix()
        a["type"] = new
    _save(items, base)
    return a


def _known(asset_id: str, base: str | Path) -> str | None:
    """What kind of thing an id names: an asset kind, 'song', 'effect', or None."""
    if any(a["id"] == asset_id for a in load(base)):
        return next(a["kind"] for a in load(base) if a["id"] == asset_id)
    if asset_id.startswith("s-"):
        from . import songs
        return SONG if any(s["id"] == asset_id for s in songs.load(base)) else None
    if asset_id.startswith("fx:"):
        return "effect"
    return "effect" if asset_id in effect_ids() else None


def effect_ids(repo: str | Path | None = None) -> set[str]:
    """Every id the effects arsenal and the saved effects answer to."""
    from . import arsenal
    repo = Path(repo) if repo else Path(__file__).resolve().parents[2]
    ids: set[str] = set()
    for folder in (repo / "library" / "arsenal", Path("library/arsenal")):
        if folder.is_dir():
            try:
                ids |= {e["id"] for e in arsenal.load(folder)}
            except (EditError, ValueError):
                pass
    for folder in (repo / "library" / "effects", Path("library/effects")):
        if folder.is_dir():
            ids |= {p.stem for p in folder.glob("*.json")}
    return ids


def use(asset_id: str, video: str, how: str = "", *, at: float | None = None, when: str | None = None,
        base: str | Path = ".") -> dict:
    """Write down that a video used an asset, a song or an effect, and how. The same use twice is kept once.

    An effect is named by its arsenal or saved-effect id; one made by hand for the video is `fx:its-name`."""
    video, how = slug(video), " ".join(how.split())
    kind = _known(asset_id, base)
    if kind is None:
        raise EditError(f"nothing is called {asset_id!r}: not an asset (asset-find), a song (song-list) or an effect (arsenal); "
                        "a one-off effect is written fx:NAME")
    log = uses(base)
    for u in log:
        if u["id"] == asset_id and u["video"] == video and u.get("how", "") == how and u.get("at") == at:
            return u
    row = {"id": asset_id, "kind": kind, "video": video, "date": when or dt.date.today().isoformat(), "how": how, "at": at}
    _write(root(base) / "uses.json", log + [row])
    if kind == SONG and not any(u["id"] == asset_id and u["video"] == video for u in log):
        from . import songs
        songs.used(asset_id, base, row["date"])        # the song library's own count, so `song-list` offers other songs first
    return row


def uses_of(asset_id: str, base: str | Path = ".") -> list[dict]:
    return sorted((u for u in uses(base) if u["id"] == asset_id), key=lambda u: u["date"], reverse=True)


def _usage(log: list[dict]) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    for u in sorted(log, key=lambda u: u["date"], reverse=True):
        by.setdefault(u["id"], []).append(u)
    return by


def find(query: str = "", *, kind: str | None = None, type: str | None = None, tag: str | None = None,
         person: str | None = None, unused: bool = False, video: str | None = None, base: str | Path = ".") -> list[dict]:
    """Assets that fit, each with its uses, the least recently used first (never used before anything)."""
    by = _usage(uses(base))
    words = [w for w in re.split(r"[\s,]+", query.lower()) if w]
    out = []
    for a in load(base):
        hay = " ".join([a["id"], a["title"], a["type"], a["kind"], a.get("note", ""), a.get("url", ""), a.get("credit", ""),
                        a.get("found_for", ""), *a.get("tags", []), *a.get("people", [])]).lower()
        mine = by.get(a["id"], [])
        if (kind and a["kind"] != kind) or (type and a["type"] != slug(type)) or (tag and tag.lower() not in a.get("tags", [])) \
                or (person and person.lower() not in " ".join(a.get("people", [])).lower()) or (unused and mine) \
                or (video and not any(u["video"] == slug(video) for u in mine)) or not all(w in hay for w in words):
            continue
        out.append({**a, "uses": mine, "last_used": mine[0]["date"] if mine else None})
    return sorted(out, key=lambda a: (a["last_used"] or "", a["kind"], a["type"], a["id"]))


def types(base: str | Path = ".") -> dict[str, dict[str, int]]:
    """How many assets each kind holds, by type: the shape of the folders."""
    out: dict[str, dict[str, int]] = {k: {} for k in KINDS}
    for a in load(base):
        out.setdefault(a["kind"], {})[a["type"]] = out.setdefault(a["kind"], {}).get(a["type"], 0) + 1
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def videos(base: str | Path = ".") -> list[dict]:
    """Each video in the use log and everything it used, the newest video first."""
    titles = {a["id"]: a["title"] for a in load(base)}
    try:
        from . import songs
        titles.update({s["id"]: s.get("title") or s["id"] for s in songs.load(base)})
    except (EditError, ValueError):
        pass
    by: dict[str, list[dict]] = {}
    for u in uses(base):
        by.setdefault(u["video"], []).append({**u, "title": titles.get(u["id"], u["id"].removeprefix("fx:").replace("-", " "))})
    rows = [{"video": v, "date": max(u["date"] for u in us),
             "used": sorted(us, key=lambda u: (u["at"] is None, u["at"] or 0.0, u["kind"], u["id"]))} for v, us in by.items()]
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def check(base: str | Path = ".") -> list[dict]:
    """What is wrong on this computer: a file the index names that is gone, or a file in the folders the index lacks."""
    here, out, named = computer(), [], set()
    for a in load(base):
        if a.get("file"):
            named.add(a["file"])
            if not (root(base) / a["file"]).exists() and here in a.get("on", []):
                out.append({"id": a["id"], "problem": f"its file {a['file']} is missing"})
    for _, folder, _ in KINDS.values():
        for p in sorted((root(base) / folder).rglob("*")) if (root(base) / folder).is_dir() else []:
            rel = p.relative_to(root(base)).as_posix()
            if p.is_file() and not p.name.startswith(".") and rel not in named:
                out.append({"id": None, "problem": f"{rel} is in the library folder but not in the index (asset-add it)"})
    return out


def _picture_link(asset: dict) -> str:
    """A link that gives a picture of the asset: a still's own source file, or a YouTube video's cover."""
    url = asset.get("url") or ""
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{6,})", url)
    if m:
        return f"https://i.ytimg.com/vi/{m.group(1)}/hqdefault.jpg"
    return url if asset["kind"] == "still" and re.search(r"\.(jpe?g|png|webp)(\?|$)", url, re.I) else ""


def fetch_thumbs(base: str | Path = ".", get=None) -> list[str]:
    """Pictures for assets whose file is on another computer, fetched from their source links. Returns the ids filled."""
    import tempfile
    import urllib.request
    items, made = load(base), []
    for a in items:
        link = _picture_link(a)
        if thumb_of(a, base) or not link:
            continue
        try:
            req = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"})
            data = get(link) if get else urllib.request.urlopen(req, timeout=20).read()      # noqa: S310
        except Exception:
            continue
        ext = ".png" if data[:4] == b"\x89PNG" else ".webp" if data[8:12] == b"WEBP" else ".jpg"
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / f"picture{ext}"
            src.write_bytes(data)
            thumb = Path("thumbs") / f"{a['id']}.jpg"
            if make_thumb(src, root(base) / thumb):
                a["thumb"] = thumb.as_posix()
                made.append(a["id"])
    if made:
        _save(items, base)
    return made


def import_manifest(manifest: dict, base: str | Path = ".") -> dict:
    """File everything one video gathered and log how it used each: the backfill for a finished video.

    `{"video", "date", "computer", "assets": [{kind, type, title, file, url, tags, people, how, at}],
    "effects": [{id, how, at}]}`. A file that is on this computer is copied in; one that is not is kept
    as a row that says where it is. `how: "downloaded, not used"` files the asset without a use."""
    video = manifest.get("video") or ""
    if not video:
        raise EditError("the manifest names no video")
    day, where = manifest.get("date"), manifest.get("computer")
    added = already = used = 0
    problems: list[str] = []
    for m in manifest.get("assets") or []:
        try:
            if m.get("kind") == SONG:
                aid = _song(m, base)
            else:
                path = Path(m["file"]) if m.get("file") else None
                local = path if path and path.is_file() else None
                a = add(local, m.get("kind"), m.get("title"), type=m.get("type") or "", tags=m.get("tags") or (), people=m.get("people") or (),
                        url=m.get("url") or "", credit=m.get("credit") or "", note=m.get("note") or "", found_for=slug(video),
                        origin="" if local else (m.get("file") or ""), on=None if local else where, base=base, today=day)
                aid = a["id"]
                added, already = added + (not a.get("already")), already + bool(a.get("already"))
            how = (m.get("how") or "").strip()
            if how.lower() != NOT_USED:
                use(aid, video, how, at=m.get("at"), when=day, base=base)
                used += 1
        except EditError as err:
            problems.append(f"{m.get('title') or m.get('file') or m.get('url')}: {err}")
    known = effect_ids()
    for fx in manifest.get("effects") or []:
        name = str(fx.get("id") or "").strip()
        if not name:
            continue
        use(name if name in known or name.startswith("fx:") else f"fx:{slug(name)}", video, fx.get("how") or "", at=fx.get("at"), when=day, base=base)
        used += 1
    return {"video": slug(video), "added": added, "already": already, "uses": used, "problems": problems}


def _song(m: dict, base: str | Path) -> str:
    """A manifest's song as a song-library id, adding the link when it is new."""
    from . import songs
    url = (m.get("url") or m.get("file") or "").strip()
    if not url:
        raise EditError("a song needs its link (a YouTube link is fine)")
    for s in songs.load(base):
        if s["url"] == url:
            return s["id"]
    return songs.add(url, m.get("title") or "untitled", artist=m.get("artist") or "", tags=m.get("tags") or (), base=base,
                     lookup=lambda _url: "")["id"]


def export(base: str | Path = ".") -> dict:
    """The index and the use log as one bundle for another computer (`merge`). The media itself is not in it."""
    from . import songs
    used = {u["id"] for u in uses(base)}
    return {"from": computer(), "made": dt.datetime.now().isoformat(timespec="seconds"), "assets": load(base), "uses": uses(base),
            "songs": [s for s in songs.load(base) if s["id"] in used or s.get("found")]}


def merge(bundle: dict, base: str | Path = ".") -> dict:
    """Take in another computer's index and use log. Rows are matched by file (sha1), then id; nothing here is lost."""
    items, log = load(base), uses(base)
    new = renamed = new_songs = 0
    ids: dict[str, str] = {}
    for theirs in bundle.get("assets") or []:
        mine = next((a for a in items if theirs.get("sha1") and a.get("sha1") == theirs["sha1"]), None) \
            or next((a for a in items if a["id"] == theirs["id"] and (not a.get("sha1") or not theirs.get("sha1") or a["sha1"] == theirs["sha1"])), None)
        if mine:
            ids[theirs["id"]] = mine["id"]
            mine["on"] = list(dict.fromkeys(mine.get("on", []) + theirs.get("on", [])))
            mine["tags"] = _words(mine.get("tags", []) + theirs.get("tags", []))
            mine["people"] = _names(mine.get("people", []) + theirs.get("people", []))
            for k in ("url", "credit", "note", "found_for", "origin", "width", "height", "seconds", "bytes", "sha1"):
                if theirs.get(k) and not mine.get(k):
                    mine[k] = theirs[k]
            if not mine.get("file") and theirs.get("file") and mine["id"] == theirs["id"]:
                mine["file"], mine["thumb"] = theirs["file"], theirs.get("thumb")
            continue
        row, aid, n = dict(theirs), theirs["id"], 2
        while any(a["id"] == aid for a in items):
            aid, n = f"{theirs['id']}-{n}", n + 1
        if aid != theirs["id"]:        # its file is named after the id it has over there, and is not on this computer anyway
            renamed += 1
            row["file"] = row["thumb"] = None
        ids[theirs["id"]] = row["id"] = aid
        items.append(row)
        new += 1
    from . import songs
    mine_songs = songs.load(base)
    for theirs in bundle.get("songs") or []:          # the links only: a song is downloaded when an edit here uses it
        if not theirs.get("id") or not theirs.get("url"):
            continue
        match = next((s for s in mine_songs if s["url"] == theirs["url"]), None) or next((s for s in mine_songs if s["id"] == theirs["id"]), None)
        if match:
            ids[theirs["id"]] = match["id"]
        else:
            mine_songs.append({"source": songs.source_of(theirs["url"]), "title": theirs["id"], "artist": "", "tags": [], "looks": [], "energy": None,
                               "use": "baked", "licence": "unknown", "brand_safe": False, "starts": {}, "found": "", "added": dt.date.today().isoformat(),
                               "uses": 0, "last_used": None, **theirs})
            new_songs += 1
    if new_songs:
        songs._save(mine_songs, base)
    seen = {(u["id"], u["video"], u.get("how", ""), u.get("at")) for u in log}
    more = 0
    for u in bundle.get("uses") or []:
        row = {**u, "id": ids.get(u["id"], u["id"])}
        key = (row["id"], row["video"], row.get("how", ""), row.get("at"))
        if key not in seen:
            seen.add(key)
            log.append(row)
            more += 1
    _save(items, base)
    _write(root(base) / "uses.json", log)
    return {"assets": new, "renamed": renamed, "uses": more, "songs": new_songs}


def line(a: dict) -> str:
    us = a.get("uses")
    used = "" if us is None else f"  used {len(us)}x, last {us[0]['date']} in {us[0]['video']}" if us else "  never used"
    size = f"{a['width']}x{a['height']}" if a.get("width") else ""
    length = f"{a['seconds']:.0f}s" if a.get("seconds") else ""
    where = "" if a.get("file") else "  (link only)" if not a.get("on") else f"  (file on the {', '.join(a['on'])})"
    return (f"{a['id']:<34} {a['kind']:<10} {a['type']:<12} {a['title'][:44]:<44} {size:>9} {length:>5}"
            f"{used}{where}" + (f"  [{', '.join(a['tags'])}]" if a.get("tags") else ""))

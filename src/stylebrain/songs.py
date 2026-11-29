"""The song library: a list of links, downloaded only when an edit asks for the song.

Michael (29 Nov 2026): songs can come from YouTube, SoundCloud or an Instagram reel whose sound he
wants, and the library is the list of links, not a folder of audio. `add` records a link with its
tags; `get` downloads the sound once into `library/songs/cache/` and measures its tempo and length;
`pick` lists the songs that fit a blank, least used first, so versions of one reel get different
songs. Licensing is his call (personal posts): the licence is recorded and never blocks, and
`brand_safe` marks the songs cleared for paid work. Nothing here is committed: the list and the
cache are private (`library/songs/`).
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from .edl import EditError
from .media import run

USES = ("baked", "in_app")     # mixed into the export, or added in the app when posting
SOURCES = {"youtube": ("youtube.com", "youtu.be", "music.youtube.com"), "soundcloud": ("soundcloud.com",),
           "instagram": ("instagram.com",)}


def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "songs"


def _index(base: str | Path = ".") -> Path:
    return root(base) / "songs.json"


def load(base: str | Path = ".") -> list[dict]:
    path = _index(base)
    return json.loads(path.read_text()) if path.exists() else []


def _save(items: list[dict], base: str | Path = ".") -> None:
    root(base).mkdir(parents=True, exist_ok=True)
    _index(base).write_text(json.dumps(sorted(items, key=lambda s: s["id"]), indent=2) + "\n")


def source_of(url: str) -> str:
    """Where a link points: youtube, soundcloud, instagram, file (a path on this computer) or link."""
    if not re.match(r"https?://", url):
        return "file"
    host = re.sub(r"^https?://(www\.|m\.)?", "", url).split("/")[0].lower()
    for name, hosts in SOURCES.items():
        if any(host == h or host.endswith("." + h) for h in hosts):
            return name
    return "link"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "song"


def _words(values) -> list[str]:
    return sorted({v.strip().lower() for v in values or [] if v and v.strip()})


def lookup_title(url: str) -> str:
    """The title the site gives a link (needs the network and yt-dlp)."""
    out = run(["yt-dlp", "--no-playlist", "--skip-download", "--print", "%(title)s", url], text=True).stdout.strip()
    return out.splitlines()[-1] if out else ""


def get_song(song_id: str, base: str | Path = ".") -> dict:
    for s in load(base):
        if s["id"] == song_id:
            return s
    raise EditError(f"no song {song_id!r} in the library; see `stylebrain song-list`")


def add(url: str, title: str | None = None, *, artist: str = "", tags=(), looks=(), energy: int | None = None,
        use: str = "baked", licence: str = "unknown", brand_safe: bool = False, start: float | None = None,
        found: str = "", song_id: str | None = None, base: str | Path = ".", lookup=lookup_title) -> dict:
    """Record a link as a song. Nothing is downloaded until `get`."""
    url = url.strip()
    if not url:
        raise EditError("give the song's link (YouTube, SoundCloud, an Instagram reel) or a file")
    if use not in USES:
        raise EditError(f"use is one of: {', '.join(USES)}")
    if energy is not None and not 1 <= energy <= 5:
        raise EditError("energy runs from 1 (calm) to 5 (all out)")
    source = source_of(url)
    if source == "file":
        if not Path(url).exists():
            raise EditError(f"{url} is not a link and no file is there")
        url = str(Path(url).resolve())
    items = load(base)
    for s in items:
        if s["url"] == url:
            raise EditError(f"that link is already in the library as {s['id']}")
    title = (title or "").strip() or (Path(url).stem if source == "file" else lookup(url)) or "untitled"
    sid = song_id or "s-" + slug(f"{artist} {title}" if artist else title)
    if not re.fullmatch(r"s-[a-z0-9-]+", sid):
        raise EditError("a song id starts with s- and uses lower-case letters, digits and dashes")
    n, first = 2, sid
    while any(s["id"] == sid for s in items):
        if song_id:
            raise EditError(f"there is already a song {sid}")
        sid, n = f"{first}-{n}", n + 1
    song = {"id": sid, "url": url, "source": source, "title": title, "artist": artist, "tags": _words(tags),
            "looks": _words(looks), "energy": energy, "use": use, "licence": licence.strip() or "unknown",
            "brand_safe": bool(brand_safe), "starts": {"start": float(start)} if start is not None else {},
            "found": found, "added": dt.date.today().isoformat(), "uses": 0, "last_used": None}
    _save(items + [song], base)
    return song


def playlist(url: str) -> list[tuple[str, str]]:
    """(link, title) for every entry of a playlist (needs the network and yt-dlp)."""
    out = run(["yt-dlp", "--flat-playlist", "--print", "%(url)s\t%(title)s", url], text=True).stdout
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def add_playlist(url: str, base: str | Path = ".", entries=playlist, **fields) -> tuple[list[dict], list[str]]:
    """Every song of a playlist added with the same tags. Returns the songs added and the links skipped."""
    added, skipped = [], []
    for link, title in entries(url):
        try:
            added.append(add(link, title, base=base, **fields))
        except EditError:
            skipped.append(link)
    return added, skipped


def set_fields(song_id: str, base: str | Path = ".", **fields) -> dict:
    """Change a song's tags, looks, energy, use, licence, brand_safe, title or artist, or name a start point."""
    items = load(base)
    song = next((s for s in items if s["id"] == song_id), None)
    if song is None:
        raise EditError(f"no song {song_id!r} in the library")
    for key, value in fields.items():
        if value is None:
            continue
        if key in ("tags", "looks"):
            song[key] = _words(value)
        elif key == "starts":
            song["starts"].update({k: float(v) for k, v in value.items()})
        elif key == "use" and value not in USES:
            raise EditError(f"use is one of: {', '.join(USES)}")
        elif key == "energy" and not 1 <= value <= 5:
            raise EditError("energy runs from 1 (calm) to 5 (all out)")
        elif key in song:
            song[key] = value
        else:
            raise EditError(f"a song has no field {key!r}")
    _save(items, base)
    return song


def cached(song: dict, base: str | Path = ".") -> Path | None:
    if song["source"] == "file":
        path = Path(song["url"])
        return path if path.exists() else None
    found = sorted((root(base) / "cache").glob(song["id"] + ".*"))
    found = [p for p in found if p.suffix not in (".part", ".json", ".ytdl")]
    return found[0] if found else None


def download(url: str, dest: Path) -> Path:
    """The sound of a link saved as m4a (needs the network, yt-dlp and ffmpeg). `dest` has no suffix."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    out = run(["yt-dlp", "--no-playlist", "-f", "ba/b", "-x", "--audio-format", "m4a", "-o", f"{dest}.%(ext)s",
               "--print", "after_move:filepath", url], text=True).stdout
    lines = out.strip().splitlines()
    path = Path(lines[-1]) if lines else dest.with_suffix(".m4a")
    if not path.exists():
        raise EditError(f"the download of {url} did not leave a sound file")
    return path


def get(song_id: str, base: str | Path = ".", fetch=download, analyse=None) -> Path:
    """The song's sound file, downloaded on first use. Its tempo and length are measured and saved then."""
    song = get_song(song_id, base)
    path = cached(song, base)
    if path is None:
        if song["source"] == "file":
            raise EditError(f"{song['url']} is no longer there")
        path = fetch(song["url"], root(base) / "cache" / song["id"])
    if "tempo" not in song:
        if analyse is None:
            from . import music
            analyse = lambda p: music.analyse(p, cache=None)  # noqa: E731
        try:
            facts = analyse(path)
            beats = facts.get("beats") or []
            measured = {"tempo": facts["bpm"], "pulse": facts["clear"]}
            if beats:
                measured["first_beat"] = beats[0]
        except Exception as e:  # a song that cannot be measured is still usable
            measured = {"tempo": None, "pulse": 0.0, "note": f"not measured: {e}"}
        items = load(base)
        for s in items:
            if s["id"] == song_id:
                s.update(measured)
        _save(items, base)
    return path


def used(song_id: str, base: str | Path = ".", when: str | None = None) -> dict:
    """Count a use, so `pick` offers other songs first next time."""
    items = load(base)
    for s in items:
        if s["id"] == song_id:
            s["uses"] = s.get("uses", 0) + 1
            s["last_used"] = when or dt.datetime.now().isoformat(timespec="seconds")
            _save(items, base)
            return s
    raise EditError(f"no song {song_id!r} in the library")


def pick(base: str | Path = ".", *, tag: str | None = None, look: str | None = None,
         energy: tuple[int, int] | None = None, tempo: tuple[float, float] | None = None, source: str | None = None,
         use: str | None = None, brand_safe: bool = False) -> list[dict]:
    """Songs that fit, least recently used first. A song with no energy or tempo yet is not ruled out by them."""
    out = []
    for s in load(base):
        if tag and tag.lower() not in s["tags"]:
            continue
        if look and s["looks"] and look.lower() not in s["looks"]:
            continue
        if energy and s.get("energy") is not None and not energy[0] <= s["energy"] <= energy[1]:
            continue
        if tempo and s.get("tempo") and not tempo[0] <= s["tempo"] <= tempo[1]:
            continue
        if source and s["source"] != source:
            continue
        if use and s["use"] != use:
            continue
        if brand_safe and not s["brand_safe"]:
            continue
        out.append(s)
    return sorted(out, key=lambda s: (s.get("uses", 0), s.get("last_used") or "", s["id"]))


def line(s: dict, base: str | Path = ".") -> str:
    bits = [s["source"]]
    if s.get("energy") is not None:
        bits.append(f"energy {s['energy']}")
    if s.get("tempo"):
        bits.append(f"{s['tempo']:g} bpm")
    if s["tags"]:
        bits.append(", ".join(s["tags"]))
    if s["looks"]:
        bits.append("looks: " + ", ".join(s["looks"]))
    if s["use"] == "in_app":
        bits.append("add in the app")
    if s["brand_safe"]:
        bits.append("brand safe")
    bits.append(f"used {s.get('uses', 0)}x")
    bits.append("downloaded" if cached(s, base) else "not downloaded")
    name = f"{s['artist']} - {s['title']}" if s["artist"] else s["title"]
    return f"{s['id']}  {name}  ({'; '.join(bits)})"

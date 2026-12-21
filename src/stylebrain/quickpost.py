"""Post any finished video from this computer to Instagram, TikTok, YouTube Shorts and Facebook.

The calendar poster (`publish.py`) posts a reel that is on the calendar and prepared by
`crosspost`. This is the other door: pick any video file, write one caption, and each
platform gets its own version of it (hashtags cut to what that app allows, a YouTube
title from the first line). Michael checks the versions, then presses Post. Nothing is
sent without that press, and a platform that already has the video is never sent it twice.

Each video gets a folder in `library/crosspost/quick/` (not committed) holding one
`PLATFORM.txt` per app in the cross-poster's format, so an edit he makes there is what
goes out, and `quick.json` with the links of what was posted.

Commands: `stylebrain post-video FILE --caption "..."` (checks only; add `--post` to send),
and the dashboard's Upload page, which the "Post a video" desktop button opens.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import re
import time
from pathlib import Path

from . import crosspost as cp
from . import publish as pub

NAMES = {"instagram": "Instagram", "tiktok": "TikTok", "youtube-shorts": "YouTube Shorts", "facebook": "Facebook"}
VIDEO_TYPES = (".mp4", ".mov", ".m4v")
SEARCH = [("Desktop/AI Editor", 5), ("Movies", 3), ("Desktop", 2), ("Downloads", 1)]   # (folder under home, depth)
VOLUMES_DEPTH = 3       # external drives (the Extreme SSD) are searched this deep
RECENT = 20             # videos the picker lists, newest first
SEARCH_SECONDS = 3.0    # the picker never spends longer than this looking
SKIP_DIRS = {"node_modules", ".git", ".venv", "Library", "CacheClip", ".Trashes", "proxy", "Proxy", "frames"}
TAG = re.compile(r"(?<![\w#])#\w+")


def root(base: str | Path = ".") -> Path:
    return Path(base) / "library" / "crosspost" / "quick"


def split_tags(caption: str) -> tuple[str, list[str], list[str]]:
    """The caption's body, the hashtags inside its sentences, and the block of hashtags at its end."""
    lines = caption.strip().splitlines()
    tail: list[str] = []
    while lines and lines[-1].strip() and all(w.startswith("#") for w in lines[-1].split()):
        tail = lines.pop().split() + tail
    while lines and not lines[-1].strip():
        lines.pop()
    body = "\n".join(lines).strip()
    return body, TAG.findall(body), tail


def caption_for(platform: str, caption: str) -> tuple[str, list[str]]:
    """The caption with its end hashtags cut to what the app allows. Returns it and a note per cut."""
    body, inline, tail = split_tags(caption)
    cap = cp.PLATFORMS[platform]["hashtags_max"]
    keep = tail[: max(0, cap - len(inline))]
    notes = [f"kept {len(keep)} of your {len(tail)} end hashtags ({NAMES[platform]} allows {cap})"] if len(keep) < len(tail) else []
    return (body + ("\n\n" + " ".join(keep) if keep else "")).strip(), notes


def youtube_text(caption: str, title: str | None) -> tuple[dict, list[str]]:
    body, inline, tail = split_tags(caption)
    spec = cp.PLATFORMS["youtube-shorts"]
    first = next((ln for ln in body.splitlines() if ln.strip()), "")
    t = cp._fit_title(TAG.sub("", title or first).strip() or first, spec["title_max"])
    tags = [x.lstrip("#") for x in inline + tail]
    keep = tail[: max(0, spec["hashtags_max"] - len(inline))]
    desc = (body + ("\n\n" + " ".join(keep) if keep else "")).strip()
    notes = [] if title else ["the title is the caption's first line: give a title to choose your own"]
    return {"title": t, "description": desc, "tags": tags}, notes


def versions(video: str, caption: str, title: str | None = None,
             platforms: list[str] | None = None) -> dict[str, cp.Version]:
    """One version of the post per platform, checked the way the poster will check it before sending."""
    out = {}
    for p in platforms or pub.SHORT_FORM:
        if p == "youtube-shorts":
            text, notes = youtube_text(caption, title)
        else:
            c, notes = caption_for(p, caption)
            text = {"caption": c}
        v = cp.Version(p, cp.PLATFORMS[p]["name"], text, [], "", video, notes=notes)
        if p == "tiktok":
            v.notes.append("goes up private (only you) until TikTok approves the app: make it public in the TikTok app")
        v.problems = pub.recheck(p, {**text, "video": video}, video)
        out[p] = v
    return out


def folder_for(video: str | Path, base: str | Path = ".") -> Path:
    """One folder per video file, so checking twice, or pressing Post twice, finds the same record."""
    video = Path(video).expanduser().resolve()
    key = hashlib.sha1(str(video).encode()).hexdigest()[:8]
    return root(base) / f"{cp.slug(video.stem, 32)}-{key}"


def load(folder: str | Path) -> dict:
    p = Path(folder) / "quick.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save(folder: Path, rec: dict) -> None:
    (folder / "quick.json").write_text(json.dumps(rec, indent=2) + "\n")


def prepare(video: str | Path, caption: str, title: str | None = None, platforms: list[str] | None = None,
            base: str | Path = ".") -> Path:
    """Write each platform's version of the post. What was already posted stays recorded."""
    video = Path(video).expanduser()
    if not video.is_file():
        raise pub.PublishError(f"cannot find the video {video}")
    if not caption.strip():
        raise pub.PublishError("write a caption first")
    folder = folder_for(video, base)
    folder.mkdir(parents=True, exist_ok=True)
    rec = load(folder)
    vs = versions(str(video.resolve()), caption, title, platforms)
    for p, v in vs.items():
        (folder / f"{p}.txt").write_text(v.paste())
    rec.update(video=str(video.resolve()), caption=caption, title=title, platforms=list(vs),
               prepared=dt.datetime.now().isoformat(timespec="seconds"))
    rec.setdefault("posted", {})
    _save(folder, rec)
    return folder


def status(folder: str | Path, base: str | Path = ".") -> dict[str, dict]:
    """Where each platform stands: posted, ready, needs fixes or not connected. Reads his .txt edits."""
    folder = Path(folder)
    rec = load(folder)
    out = {}
    for p in rec.get("platforms", []):
        if p in rec.get("posted", {}):
            out[p] = {"state": "posted", **rec["posted"][p]}
            continue
        text = pub.read_paste(folder / f"{p}.txt")
        problems = pub.recheck(p, text, text.get("video"))
        if problems:
            out[p] = {"state": "needs fixes", "problems": problems, "text": text}
        elif not pub.connected(base).get(p):
            out[p] = {"state": "not connected", "text": text}
        else:
            out[p] = {"state": "ready", "text": text}
    return out


def post(folder: str | Path, *, only: list[str] | None = None, dry_run: bool = False, base: str | Path = ".",
         log=print) -> dict:
    """Send the prepared video to each ready platform. Only ever run on his press."""
    folder = Path(folder)
    rec = load(folder)
    if not rec:
        raise pub.PublishError(f"{folder} is not a prepared post: check the video first")
    report = {"post": Path(rec["video"]).name, "when": dt.datetime.now().isoformat(timespec="seconds"),
              "dry_run": dry_run, "results": {}}
    for p, st in status(folder, base).items():
        if only and p not in only:
            continue
        if st["state"] == "posted":
            report["results"][p] = {"skipped": "already posted", "url": st.get("url")}
            log(f"  {p}: already posted ({st.get('url')})")
            continue
        if st["state"] == "needs fixes":
            report["results"][p] = {"error": "; ".join(st["problems"])}
            log(f"  {p}: NOT posted: " + "; ".join(st["problems"]))
            continue
        if st["state"] == "not connected":
            report["results"][p] = {"error": f"not connected: run `stylebrain connect {'youtube' if p.startswith('youtube') else 'instagram' if p == 'facebook' else p}`"}
            log(f"  {p}: NOT posted: not connected")
            continue
        if dry_run:
            report["results"][p] = {"would_post": st["text"]["video"]}
            log(f"  {p}: ready")
            continue
        try:
            got = pub.post_to(p, st["text"]["video"], st["text"], base)
        except (pub.PublishError, OSError) as err:
            report["results"][p] = {"error": str(err)}
            log(f"  {p}: NOT posted: {err}")
            continue
        report["results"][p] = got
        rec["posted"][p] = {"url": got.get("url"), "privacy": got.get("privacy"), "when": report["when"]}
        _save(folder, rec)   # at once: a later failure never loses a link, and a second press skips this one
        extra = "" if got.get("privacy") == "public" else f" (went up {got.get('privacy')}: make it public in the app)"
        log(f"  {p}: posted {got.get('url') or '(link not given yet)'}{extra}")
    history = folder / "publish-log.json"
    old = json.loads(history.read_text()) if history.exists() else []
    history.write_text(json.dumps(old + [report], indent=2) + "\n")
    return report


def recent_videos(home: str | Path | None = None, limit: int = RECENT, volumes: str | Path = "/Volumes") -> list[dict]:
    """The newest finished videos on this computer and its drives, for the picker. Looks for a few seconds at most."""
    home = Path(home or Path.home())
    places = [(home / sub, depth) for sub, depth in SEARCH]
    v = Path(volumes)
    if v.is_dir():
        places += [(d, VOLUMES_DEPTH) for d in sorted(v.iterdir()) if d.is_dir() and not d.is_symlink()]
    stop = time.monotonic() + SEARCH_SECONDS
    seen: dict[str, dict] = {}
    for top, depth in places:
        stack = [(top, 0)]
        while stack and time.monotonic() < stop:
            d, level = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for ent in entries:
                if ent.name.startswith("."):
                    continue
                try:
                    if ent.is_dir(follow_symlinks=False):
                        if level < depth and ent.name not in SKIP_DIRS:
                            stack.append((Path(ent.path), level + 1))
                    elif ent.name.lower().endswith(VIDEO_TYPES):
                        st = ent.stat()
                        if st.st_size > 100_000:
                            seen[ent.path] = {"path": ent.path, "name": ent.name, "mtime": st.st_mtime,
                                              "mb": round(st.st_size / 1e6, 1)}
                except OSError:
                    continue
    return sorted(seen.values(), key=lambda x: -x["mtime"])[:limit]


# ---------------------------------------------------------------- the dashboard's part of the Upload page

STATE_CLASS = {"ready": "tag his", "posted": "tag", "needs fixes": "tag bad", "not connected": "tag bad"}


def _e(x) -> str:
    return html.escape(str(x if x is not None else ""))


def handle(field, base: str | Path = ".") -> dict:
    """A press on the 'Post any video' form. field(name) reads the form. Returns what the page shows."""
    step = field("step")
    if step == "q-check":
        video = field("video_path").strip() or field("video_pick").strip()
        chosen = [p for p in pub.SHORT_FORM if field(f"to_{p}")]
        folder = prepare(video, field("caption"), field("title").strip() or None, chosen or None, base)
        return {"folder": str(folder)}
    if step == "q-post":
        folder = Path(field("folder"))
        if root(base).resolve() not in folder.resolve().parents:
            raise pub.PublishError("that post is not one this page prepared")
        lines: list[str] = []
        report = post(folder, base=base, log=lambda line: lines.append(line.strip()))
        return {"folder": str(folder), "report": report, "lines": lines}
    return {}


def section(base: str | Path, hidden, shown: dict | None = None, videos: list[dict] | None = None,
            form: dict | None = None) -> str:
    """The 'Post any video' card: pick a file, one caption, check, then post. `hidden(**fields)` adds the page token."""
    shown, form = shown or {}, form or {}
    acc = pub.connected(base)
    videos = recent_videos() if videos is None else videos
    opts = "".join(f'<option value="{_e(v["path"])}"{" selected" if v["path"] == form.get("video") else ""}>'
                   f'{_e(v["name"])} ({dt.datetime.fromtimestamp(v["mtime"]).strftime("%d %b %H:%M")}, {v["mb"]} MB)'
                   f' {_e(str(Path(v["path"]).parent))}</option>' for v in videos)
    boxes = "".join(f'<label class="small"><input type="checkbox" name="to_{p}" value="1"'
                    f'{" checked" if acc.get(p) else ""}> {NAMES[p]}{"" if acc.get(p) else " (not connected)"}</label> '
                    for p in pub.SHORT_FORM)
    out = ['<div class="card"><h2>Post any video</h2><p class="dim small">Pick a finished video, write one caption '
           '(hashtags on the last line), press Check to see each app\'s version, then Post. Nothing is sent before you press Post.</p>'
           f'<form method="post" action="/upload">{hidden(step="q-check")}'
           f'<div><select name="video_pick" style="max-width:100%"><option value="">Pick a recent video</option>{opts}</select></div>'
           f'<div><input name="video_path" placeholder="or paste the full path of the file" style="width:100%"'
           f' value="{_e(form.get("video_path", ""))}"></div>'
           f'<div><textarea name="caption" rows="6" style="width:100%" placeholder="Caption">{_e(form.get("caption", ""))}</textarea></div>'
           f'<div><input name="title" placeholder="YouTube title (optional: the first line otherwise)" style="width:100%"'
           f' value="{_e(form.get("title", ""))}"></div>'
           f'<div>{boxes}</div><button>Check</button></form>']
    if shown.get("lines"):
        out.append('<div class="card"><h3>Posted</h3>' + "".join(f'<div class="small">{_e(x)}</div>' for x in shown["lines"]) + "</div>")
    if shown.get("folder"):
        folder = Path(shown["folder"])
        rec = load(folder)
        st = status(folder, base)
        rows = []
        for p, x in st.items():
            t = x.get("text") or {}
            words = (f'<b>{_e(t.get("title"))}</b><br>' if t.get("title") else "") + _e(t.get("caption") or t.get("description") or "").replace("\n", "<br>")
            rows.append(f'<tr><td><span class="{STATE_CLASS.get(x["state"], "tag")}">{NAMES[p]}: {_e(x["state"])}</span>'
                        + (f' <a class="small" href="{_e(x["url"])}">link</a>' if x.get("url") else "")
                        + "".join(f'<div class="warn small">{_e(q)}</div>' for q in x.get("problems", []))
                        + f'</td><td class="small">{words}</td></tr>')
        ready = [NAMES[p] for p, x in st.items() if x["state"] == "ready"]
        button = (f'<form method="post" action="/upload">{hidden(step="q-post", folder=str(folder))}'
                  f'<button>Post now to {_e(", ".join(ready))}</button></form>') if ready else \
            '<p class="dim small">Nothing here is ready to send.</p>'
        out.append(f'<div class="card go"><h3>{_e(Path(rec.get("video", "")).name)}</h3>'
                   f'<p class="dim small">This is exactly what each app gets. To change it, change the caption above and press Check again.</p>'
                   f'<table>{"".join(rows)}</table>{button}</div>')
    return "".join(out)

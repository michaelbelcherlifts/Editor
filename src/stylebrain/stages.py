"""The talking-reel workflow built in Resolve one stage at a time, each as its own timeline.

Michael watches the work happen in Resolve and gives fixes as markers, so the reel is never one
opaque render. One command per stage:

1. `stage-takes PLAN`: the raw takes, straight from a takes plan (the lines he picked, each with
   its source clip and times). J-cuts between lines, one marker per line with its words.
2. `stage-build 2`: the background and the cut-out of him, each on its own named track.
3. `stage-build 3`: panels, photo cards, graphics, captions, transitions, sound effects and music,
   each on its own named track.

and `stage-fixes` reads the notes he leaves as markers back as a numbered fix list, each tied to
the line and the source moment it sits on.

Layer files are kept per version. `stage-layer` copies each file into
`.stylebrain/<project>/stages/v<N>/<track>/` and marks it read-only, and once a timeline has been
built from a version its files are never replaced: a changed layer starts the next version, which
points at the old files for everything that did not change. (On the height boosters reel the v1
timeline pointed at files a later render overwrote, so v1 quietly became v3.)

The track layout is the one from his playbook (`docs/staged-build.md`).

NOT YET RUN AGAINST A REAL RESOLVE. Tested against the stand-in in `tests/fake_resolve.py`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import resolve_notes as notes
from .edl import EditError, EditList, Segment, format_time

LINE, CHECK = "stylebrain-line", "stylebrain-check"
JCUT, JUMP, MERGE = 5, 3, 1.0     # frames the next line is heard early; the same inside a line; seconds joined

# key, video or audio, track number, the name shown in Resolve, the stage that first shows it
TRACKS = [
    ("background", "video", 1, "Background", 2),
    ("panels", "video", 2, "Panels", 3),
    ("behind", "video", 3, "Transition behind Michael", 3),
    ("michael", "video", 4, "Michael cut out", 2),
    ("shade", "video", 5, "Shade", 2),
    ("cards", "video", 6, "Photo cards", 3),
    ("graphics", "video", 7, "Graphics", 3),
    ("captions", "video", 8, "Captions", 3),
    ("transitions", "video", 9, "Pixel transitions", 3),
    ("voice", "audio", 1, "Voice", 1),
    ("sfx", "audio", 2, "Sound effects", 3),
    ("music", "audio", 3, "Music", 3),
]
ALIASES = {"cutout": "michael", "cut-out": "michael", "bg": "background", "photos": "cards",
           "transition": "transitions", "sound": "sfx", "caption": "captions"}
STAGES = {"2": 2, "background": 2, "cutout": 2, "3": 3, "graphics": 3, "captions": 3, "all": 3}
STAGE_NAMES = {1: "stage 1 raw takes", 2: "stage 2 background and cut-out", 3: "stage 3 graphics and captions"}
STILLS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def track(key: str) -> tuple[str, str, int, str, int]:
    key = ALIASES.get(key.lower(), key.lower())
    for row in TRACKS:
        if row[0] == key:
            return row
    raise EditError(f"there is no {key!r} track; the tracks are " + ", ".join(r[0] for r in TRACKS if r[0] != "voice"))


# ------------------------------------------------------------------ takes plan

def read_plan(path: str | Path) -> dict:
    """A takes plan: {"name", "fps", "lines": [{"text", "source", "start", "end", "join", "section"}]}.

    Times are seconds in the source clip ("in" and "out" are read too). A source path is taken from
    the plan's own folder when it is not absolute. `join` marks a piece that carries on the line
    before it (a jump cut inside a line); `section` names a new section starting on that line.
    """
    path = Path(path)
    try:
        plan = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise EditError(f"could not read the takes plan {path}: {e}") from None
    if isinstance(plan, list):
        plan = {"lines": plan}
    lines = []
    for n, row in enumerate(plan.get("lines") or [], 1):
        start, end = row.get("start", row.get("in")), row.get("end", row.get("out"))
        if not row.get("source") or start is None or end is None:
            raise EditError(f"line {n} of the plan needs a source, a start and an end")
        source = Path(row["source"]).expanduser()
        if not source.is_absolute():
            source = (path.parent / source).resolve()
        if float(end) <= float(start):
            raise EditError(f"line {n} of the plan ends before it starts")
        lines.append({"text": str(row.get("text") or row.get("said") or "").strip(), "source": str(source),
                      "start": float(start), "end": float(end), "join": bool(row.get("join")),
                      "section": str(row.get("section") or "")})
    if not lines:
        raise EditError("the takes plan has no lines")
    return {"name": plan.get("name") or path.stem, "fps": plan.get("fps"), "format": plan.get("format", ""),
            "lines": lines, "unmatched": list(plan.get("unmatched") or [])}


def edit_from_plan(plan: dict, fps: float, jcut: int = JCUT, jump: int = JUMP, merge: float = MERGE) -> EditList:
    """The raw cut: one piece per line in order, J-cuts on every cut.

    Two pieces of the same clip less than `merge` seconds apart play as one clip, not a jump cut.
    """
    pieces: list[list] = []      # source, in, out, text, join
    for row in plan["lines"]:
        a, b = round(row["start"] * fps), round(row["end"] * fps)
        b = max(b, a + 1)
        last = pieces[-1] if pieces else None
        if last and last[0] == row["source"] and 0 <= a - last[2] <= round(merge * fps):
            last[2] = max(last[2], b)
            continue
        pieces.append([row["source"], a, b, row.get("text", ""), bool(row.get("join"))])
    segments = []
    for n, (source, a, b, text, join) in enumerate(pieces):
        lead = 0
        if n:
            room = min(b - a, segments[-1].duration) - 1
            lead = max(0, min(jump if join else jcut, room, a))
        segments.append(Segment(source, a, b, note=text[:60], audio_shift=-lead))
    return EditList(fps=fps, segments=tuple(segments), format=plan.get("format") or "")


def lines_from_marks(edit: EditList, marks: list[dict]) -> list[dict]:
    """Lines for a project the `takes` command made: its marks ({"frame", "text"} per line) as source ranges.

    A mark sits where the line is first heard, a few frames before its picture; the line runs from
    the piece that starts there to the piece before the next line's.
    """
    pieces = edit.pieces()
    firsts = []
    for mk in marks:
        f = int(mk["frame"])
        near = [n for n, (start, _) in enumerate(pieces) if f <= start <= f + 8]
        firsts.append(near[0] if near else max((n for n, (start, _) in enumerate(pieces) if start <= f), default=0))
    out = []
    for i, (mk, n) in enumerate(zip(marks, firsts)):
        last = (firsts[i + 1] - 1) if i + 1 < len(firsts) else len(pieces) - 1
        seg = pieces[n][1]
        end = seg.src_out
        for m in range(n + 1, max(n, last) + 1):
            if pieces[m][1].source == seg.source and pieces[m][1].src_out > end:
                end = pieces[m][1].src_out
        out.append({"text": str(mk.get("text", "")), "source": seg.source, "start": seg.src_in / edit.fps,
                    "end": end / edit.fps, "join": False, "section": str(mk.get("section", ""))})
    return out


def line_times(edit: EditList, lines: list[dict]) -> list[tuple[int, int] | None]:
    """Where each line now sits on the edit, in frames (None when it has been cut)."""
    out = []
    for row in lines:
        a, b = round(row["start"] * edit.fps), round(row["end"] * edit.fps)
        got = edit.timeline_ranges_for_source(row["source"], a, max(b, a + 1))
        out.append((got[0][0], got[-1][1]) if got else None)
    return out


def line_at(edit: EditList, lines: list[dict], frame: int) -> int | None:
    """The number (from 1) of the line playing at a frame of the edit."""
    best = None
    for n, span in enumerate(line_times(edit, lines), 1):
        if span and span[0] <= frame < span[1]:
            return n
        if span and span[0] <= frame:
            best = n
    return best


# ------------------------------------------------------------- the stage folder

def stage_dir(store) -> Path:
    return Path(store.dir) / "stages"


def _read(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save_lines(store, plan: dict) -> None:
    stage_dir(store).mkdir(parents=True, exist_ok=True)
    (stage_dir(store) / "lines.json").write_text(json.dumps(plan["lines"], indent=1))


def load_lines(store) -> list[dict]:
    return _read(stage_dir(store) / "lines.json", [])


def built(store) -> dict:
    """Every stage timeline built for this project: name -> {"stage", "edit", "version", "time"}."""
    return _read(stage_dir(store) / "built.json", {})


def _remember(store, timeline: str, stage: int, version: int | None) -> None:
    record = built(store)
    record[timeline] = {"stage": stage, "edit": store.head(), "version": version,
                        "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    stage_dir(store).mkdir(parents=True, exist_ok=True)
    (stage_dir(store) / "built.json").write_text(json.dumps(record, indent=1))


def versions(store) -> list[int]:
    return sorted(int(p.name[1:]) for p in stage_dir(store).glob("v*") if p.is_dir() and p.name[1:].isdigit())


def manifest(store, version: int | None = None) -> dict:
    """The layers of one version (default: the newest). An empty first version when there is none."""
    have = versions(store)
    version = version or (have[-1] if have else 1)
    return _read(stage_dir(store) / f"v{version}" / "layers.json", {"version": version, "built": [], "layers": []})


def _write_manifest(store, m: dict) -> None:
    folder = stage_dir(store) / f"v{m['version']}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "layers.json").write_text(json.dumps(m, indent=1))


def _copy(src: Path, dst: Path) -> None:
    """Copy a layer file into its version folder and make it read-only. A free clone on a Mac."""
    if dst.exists():
        raise EditError(f"{dst} is already there; a version's layer files are never overwritten")
    dst.parent.mkdir(parents=True, exist_ok=True)
    cloned = False
    if sys.platform == "darwin":
        cloned = subprocess.run(["cp", "-c", str(src), str(dst)], capture_output=True).returncode == 0
    if not cloned:
        shutil.copy2(src, dst)
    if dst.stat().st_size != src.stat().st_size:
        raise EditError(f"the copy of {src.name} is not the same size as the file; nothing was recorded")
    os.chmod(dst, 0o444)


def _seconds(path: Path) -> float:
    from .media import run
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
              text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        raise EditError(f"could not read the length of {path.name}; give it with --length") from None


def add_layer(store, key: str, file: str | Path, fps: float, name: str | None = None, at: int | None = None,
              line: int | None = None, src_in: int = 0, frames: int | None = None) -> tuple[dict, list[str]]:
    """Put a rendered layer file on one of the tracks of the newest version. Returns (the layer, notes).

    The file is copied into the version's own folder. A layer with the same track and name is
    replaced, and when a timeline has already been built from this version at that stage, the
    change goes into a new version so the built timeline keeps the files it was built from.
    """
    key, kind, _, shown, stage = track(key)
    if key == "voice":
        raise EditError("the voice track is the cut itself; change it with the edit commands")
    src = Path(file).expanduser()
    if not src.is_file():
        raise EditError(f"there is no file {src}")
    name = name or src.stem
    if not re.fullmatch(r"[\w .()+-]+", name):
        raise EditError("a layer name is letters, numbers, spaces, dots and dashes")
    if frames is None:
        if src.suffix.lower() in STILLS:
            raise EditError(f"{src.name} is a still; say how long it shows with --length")
        frames = max(1, round(_seconds(src) * fps) - src_in)
    if frames < 1:
        raise EditError("the layer would be shorter than one frame")
    m, out = manifest(store), []
    old = next((x for x in m["layers"] if x["track"] == key and x["name"] == name), None)
    done = max([b["stage"] for b in m["built"]] + [0])
    if done >= stage and (m["layers"] or m["built"]):
        was = m["version"]
        m = {"version": max(versions(store) + [was]) + 1, "built": [], "layers": [dict(x) for x in m["layers"]]}
        out.append(f"v{was} is already built in Resolve, so this starts v{m['version']}; "
                   f"v{was}'s timelines keep the files they were built from")
        old = next((x for x in m["layers"] if x["track"] == key and x["name"] == name), None)
    rel = f"v{m['version']}/{key}/{name}{src.suffix.lower()}"
    dst = stage_dir(store) / rel
    if old and old["file"] == rel and dst.exists():      # same version, not yet built: the old copy goes
        os.chmod(dst, 0o644)
        dst.unlink()
    _copy(src, dst)
    layer = {"track": key, "name": name, "file": rel, "at": None if line else (at or 0), "line": line,
             "src_in": src_in, "frames": frames, "size": dst.stat().st_size, "edit": store.head(),
             "from": str(src.resolve())}
    m["layers"] = [x for x in m["layers"] if x is not old] + [layer]
    _write_manifest(store, m)
    out.insert(0, f"{'replaced' if old else 'added'} {name!r} on {shown} in v{m['version']} "
                  f"({format_time(frames, fps)} long, kept as {dst})")
    return layer, out


def remove_layer(store, key: str, name: str) -> list[str]:
    key, _, _, shown, stage = track(key)
    m = manifest(store)
    old = next((x for x in m["layers"] if x["track"] == key and x["name"] == name), None)
    if old is None:
        raise EditError(f"there is no layer {name!r} on {shown}")
    out = []
    if max([b["stage"] for b in m["built"]] + [0]) >= stage:
        was = m["version"]
        m = {"version": max(versions(store) + [was]) + 1, "built": [], "layers": [dict(x) for x in m["layers"]]}
        out.append(f"v{was} is already built in Resolve, so this starts v{m['version']}")
    m["layers"] = [x for x in m["layers"] if not (x["track"] == key and x["name"] == name)]
    _write_manifest(store, m)
    return [f"took {name!r} off {shown} in v{m['version']} (its file is kept)"] + out


def layer_problems(store, m: dict) -> list[str]:
    """Layer files that went missing or changed size since they were added."""
    out = []
    for x in m["layers"]:
        path = stage_dir(store) / x["file"]
        if not path.is_file():
            out.append(f"layer {x['name']!r} ({x['track']}) is missing: {path}")
        elif path.stat().st_size != x["size"]:
            out.append(f"layer {x['name']!r} ({x['track']}) changed on disk since it was added; add it again")
    return out


def status(store, fps: float) -> str:
    have = versions(store)
    if not have:
        return "no layers yet; add one with `stylebrain stage-layer TRACK FILE`"
    lines = []
    for v in have:
        m = manifest(store, v)
        lines.append(f"v{v}: {len(m['layers'])} layers" + ("" if m["built"] else ", not built yet"))
        for b in m["built"]:
            lines.append(f"  built as {b['timeline']!r} (stage {b['stage']}, cut v{b['edit']})")
        for x in sorted(m["layers"], key=lambda x: (track(x["track"])[1], track(x["track"])[2], x["at"] or 0)):
            _, kind, index, shown, _ = track(x["track"])
            where = f"line {x['line']}" if x["line"] else format_time(x["at"], fps)
            own = "" if x["file"].startswith(f"v{v}/") else f"  (file from {x['file'].split('/')[0]})"
            lines.append(f"  {kind[0].upper()}{index} {shown:<26} {x['name']:<24} at {where}, "
                         f"{format_time(x['frames'], fps)}{own}")
    return "\n".join(lines)


# ------------------------------------------------------- checks from other tools

def peer_checks(edit: EditList, words: dict | None = None) -> tuple[list[tuple[float, str, str]], list[str]]:
    """Look-aways and bad joins found by the gaze and cut-check tools: [(seconds, kind, why)], and notes.

    Those tools live in `gaze.py` and `cutcheck.py`. When one is not installed or fails, the stage is
    still built and the note says the check did not run.
    """
    found, out = [], []
    try:
        from . import gaze  # type: ignore
        for row in gaze.in_edit(edit) or []:
            aways = row.get("away") or row.get("aways") or row.get("looks_away") or ([row] if "start" in row else [])
            for a in aways:
                get = a.get if isinstance(a, dict) else lambda k, d=None, a=a: getattr(a, k, d)
                if get("start") is None:
                    continue
                end = get("end")
                found.append((float(get("start")), "look-away",
                              f"he looks away ({get('kind', '')} {get('edge', row.get('edge', ''))})".replace("  ", " ").replace(" )", ")")
                              + (f" until {float(end):.2f} s" if end is not None else "")))
    except ImportError:
        out.append("the look-away check (gaze) is not installed, so look-aways were not checked")
    except Exception as e:      # a failing check must not stop the build
        out.append(f"the look-away check failed and was skipped: {e}")
    if words:
        try:
            from . import cutcheck  # type: ignore
            for p in cutcheck.check(edit, words) or []:
                found.append((float(p["at"]), str(p.get("kind", "cut")), str(p.get("why", ""))))
        except ImportError:
            out.append("the cut check (cut-check) is not installed, so joins were not checked for repeats")
        except Exception as e:
            out.append(f"the cut check failed and was skipped: {e}")
    return sorted(found), out


def matte_check(path: Path) -> list[str]:
    """Flicker in a cut-out layer, from the matte scan tool when it is installed."""
    try:
        from . import mattescan  # type: ignore
        bad = mattescan.scan(str(path)) or []
    except ImportError:
        return ["the matte scan is not installed, so the cut-out was not checked for flicker"]
    except Exception as e:
        return [f"the matte scan failed and was skipped: {e}"]
    return [f"matte {b.get('kind', 'flicker')} in {path.name} from {float(b['start']):.2f} to {float(b['end']):.2f} s"
            for b in bad]


# ----------------------------------------------------------- building in Resolve

def _name_tracks(timeline, names: dict[tuple[str, int], str]) -> list[str]:
    if not callable(getattr(timeline, "SetTrackName", None)):
        return ["this Resolve cannot name tracks from a script; the tracks are in the playbook's order"]
    failed = [f"{kind[0].upper()}{index}" for (kind, index), name in names.items()
              if index <= timeline.GetTrackCount(kind) and not timeline.SetTrackName(kind, index, name)]
    return [f"could not name {', '.join(failed)}"] if failed else []


def mark_lines(timeline, edit: EditList, lines: list[dict]) -> tuple[int, list[str]]:
    """One marker per line at its first frame, with its words as the note. Returns (placed, problems)."""
    placed, lost = 0, []
    used = {int(round(float(f))) for f in (timeline.GetMarkers() or {})}
    for n, (row, span) in enumerate(zip(lines, line_times(edit, lines)), 1):
        if span is None:
            lost.append(n)
            continue
        frame = span[0]
        while frame in used:
            frame += 1
        colour = "Green" if row.get("section") else "Blue"
        title = f"line {n}" + (f": {row['section']}" if row.get("section") else "")
        if timeline.AddMarker(frame, colour, title, row["text"], 1, LINE):
            used.add(frame)
            placed += 1
    problems = []
    if placed + len(lost) < len(lines):
        problems.append(f"{len(lines) - placed - len(lost)} line markers could not be placed")
    return placed, problems


def mark_checks(timeline, checks: list[tuple[float, str, str]], fps: float) -> int:
    used = {int(round(float(f))) for f in (timeline.GetMarkers() or {})}
    placed = 0
    for at, kind, why in checks:
        frame = max(0, round(at * fps))
        while frame in used:
            frame += 1
        if timeline.AddMarker(frame, "Yellow", f"check: {kind}", why, 1, CHECK):
            used.add(frame)
            placed += 1
    return placed


def build_takes(resolve, store, edit: EditList, lines: list[dict], name: str | None = None,
                checks: list[tuple[float, str, str]] | None = None):
    """Stage 1: the raw takes as a new timeline, a marker on every line. Returns the build report."""
    from .resolve_builder import build_timeline
    name = name or f"{store.project} v{store.head()} {STAGE_NAMES[1]}"
    report = build_timeline(resolve, edit, name)
    project = resolve.GetProjectManager().GetCurrentProject()
    timeline = project.GetCurrentTimeline()
    placed, problems = mark_lines(timeline, edit, lines)
    report.problems += problems
    report.notes.append(f"{placed} line markers" + (f", {mark_checks(timeline, checks, edit.fps)} check markers"
                                                    if checks else ""))
    report.notes += _name_tracks(timeline, {("video", 1): "Raw takes", ("audio", 1): "Voice"})
    if edit.has_split_edits:
        n = sum(1 for s in edit.audio_shifts() if s < 0)
        report.notes.append(f"{n} J-cuts: the next line is heard a few frames before the picture changes")
    _remember(store, report.timeline, 1, None)
    return report


def _layer_start(layer: dict, spans: list) -> int | None:
    if layer.get("line"):
        n = layer["line"]
        if not 1 <= n <= len(spans) or spans[n - 1] is None:
            return None
        return spans[n - 1][0]
    return layer.get("at") or 0


def build_stage(resolve, store, edit: EditList, stage: int, name: str | None = None, version: int | None = None,
                end_inclusive: bool | None = None):
    """Stage 2 or 3: a new timeline with every layer on its own named track. Returns the build report.

    Stage 2 shows the background, the cut-out and the shade; stage 3 shows everything. The voice is
    the cut's own sound on A1, J-cuts included. Without a cut-out layer yet, the raw takes stand in
    on the Michael track.
    """
    from .resolve_builder import BuildReport, _apply_format, _format_size, _match_project, _media_items, _unique_name
    if stage not in (2, 3):
        raise EditError("stage-build makes stage 2 (background and cut-out) or stage 3 (graphics and captions)")
    if not edit.segments:
        raise EditError("the edit is empty")
    m = manifest(store, version)
    broken = layer_problems(store, m)
    if broken:
        raise EditError("nothing was built:\n  " + "\n  ".join(broken))
    lines = load_lines(store)
    spans = line_times(edit, lines)
    layers = [x for x in m["layers"] if track(x["track"])[4] <= stage]
    waiting = len(m["layers"]) - len(layers)
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise EditError("no project is open in Resolve")
    resolve.GetProjectManager().SaveProject()
    pool = project.GetMediaPool()
    report_notes = _match_project(project, edit)
    problems: list[str] = []

    files = {x["file"]: str((stage_dir(store) / x["file"]).resolve()) for x in layers}
    wanted: dict[tuple[str, int], list[tuple[int, int, str, int, str]]] = {}   # track -> (start, frames, path, in, name)
    for x in layers:
        _, kind, index, shown, _ = track(x["track"])
        start = _layer_start(x, spans)
        if start is None:
            problems.append(f"layer {x['name']!r} belongs to line {x['line']}, which is not in the cut")
            continue
        if start >= edit.duration:
            report_notes.append(f"layer {x['name']!r} starts after the end of the cut")
        if x.get("edit") and x["edit"] != store.head() and not x.get("line"):
            report_notes.append(f"layer {x['name']!r} was timed against v{x['edit']} of the cut, which is now "
                                f"v{store.head()}; check it still lands where it should")
        wanted.setdefault((kind, index), []).append((start, x["frames"], files[x["file"]], x["src_in"], x["name"]))
    cutout = ("video", 4) in wanted
    if not cutout:
        wanted[("video", 4)] = [(start, seg.duration, seg.source, seg.src_in, "raw take")
                                for start, seg in edit.pieces()]
        report_notes.append("no cut-out layer yet, so the raw takes stand in on the Michael track")
    shifts = edit.audio_shifts()
    voice = [(start + shifts[n], b - a, source, a, "voice")
             for n, ((start, _), (source, a, b)) in enumerate(zip(edit.pieces(), edit.audio_ranges()))]
    top = max([i for (kind, i) in wanted if kind == "video"] + [5 if stage == 2 else 9])

    modes = [True, False] if end_inclusive is None else [end_inclusive]
    for attempt, mode in enumerate(modes):
        final = _unique_name(project, name or f"{store.project} v{m['version']} {STAGE_NAMES[stage]}")
        items = _media_items(pool, {p for rows in wanted.values() for _, _, p, _, _ in rows} | {v[2] for v in voice})
        timeline = pool.CreateEmptyTimeline(final)
        if timeline is None:
            raise EditError(f"Resolve would not create a timeline named {final!r}")
        project.SetCurrentTimeline(timeline)
        origin = timeline.GetStartFrame()
        adj = 1 if mode else 0
        while timeline.GetTrackCount("video") < top:
            if not timeline.AddTrack("video"):
                raise EditError(f"Resolve would not add video track {timeline.GetTrackCount('video') + 1}")

        def place(rows, index, media):
            for start, frames, path, src_in, _ in sorted(rows):
                pool.AppendToTimeline([{"mediaPoolItem": items[path], "startFrame": src_in,
                                        "endFrame": src_in + frames - adj, "trackIndex": index,
                                        "recordFrame": origin + start, "mediaType": media}])

        place(voice, 1, 2)
        # A camera clip can carry several sound channels and fill A1 to A4; sound effects and music go above.
        used = [t for t in range(1, timeline.GetTrackCount("audio") + 1) if timeline.GetItemListInTrack("audio", t)]
        base = max(used + [1]) + 1
        audio_at = {2: base, 3: base + 1}
        for (kind, index), rows in sorted(wanted.items()):
            if kind == "audio":
                while timeline.GetTrackCount("audio") < audio_at[index]:
                    if not timeline.AddTrack("audio"):
                        raise EditError("Resolve would not add an audio track")
                place(rows, audio_at[index], 2)
            else:
                place(rows, index, 1)

        deltas, found = set(), []
        for (kind, index), rows in sorted(wanted.items()):
            real = audio_at[index] if kind == "audio" else index
            got = {i.GetStart() - origin: i.GetDuration() for i in timeline.GetItemListInTrack(kind, real) or []}
            for start, frames, _, _, layer in rows:
                if start not in got:
                    found.append(f"{layer!r} did not land on {kind[0].upper()}{real}")
                elif got[start] != frames:
                    deltas.add(got[start] - frames)
                    found.append(f"{layer!r} on {kind[0].upper()}{real} is {got[start]} frames, expected {frames}")
        got_voice = sorted(i.GetStart() - origin for i in timeline.GetItemListInTrack("audio", 1) or [])
        if got_voice != sorted(v[0] for v in voice):
            found.append(f"the voice did not land: A1 has {len(got_voice)} clips, expected {len(voice)}")
        if deltas in ({1}, {-1}) and attempt + 1 < len(modes):
            pool.DeleteTimelines([timeline])     # wrong guess about endFrame; try the other way
            continue
        problems += found
        if edit.format:
            problems += _apply_format(timeline, edit)
        names = {(kind, index): shown for _, kind, index, shown, _ in TRACKS if kind == "video" and index <= top}
        names[("audio", 1)] = "Voice"
        names[("audio", audio_at[2])], names[("audio", audio_at[3])] = "Sound effects", "Music"
        if not cutout:
            names[("video", 4)] = "Michael (raw takes)"
        report_notes += _name_tracks(timeline, names)
        placed, lost = mark_lines(timeline, edit, lines)
        problems += lost
        if waiting:
            report_notes.append(f"{waiting} stage 3 layer(s) are waiting for `stage-build 3`")
        report_notes.append(f"layers from v{m['version']}: " + (", ".join(
            f"{shown} {len(wanted[(kind, index)])}" for _, kind, index, shown, _ in TRACKS
            if (kind, index) in wanted and not (kind == "video" and index == 4 and not cutout)) or "none")
            + f"; {placed} line markers")
        report = BuildReport(final, len(voice), sum(len(r) for r in wanted.values()), problems,
                             frame=edit.format and _format_size(edit), notes=report_notes)
        if report.ok:
            m["built"].append({"stage": stage, "timeline": final, "edit": store.head(),
                               "time": time.strftime("%Y-%m-%d %H:%M:%S")})
            _write_manifest(store, m)
            _remember(store, final, stage, m["version"])
        return report
    raise AssertionError("unreachable")


# ------------------------------------------------------------- his marker notes

KINDS = [   # the first that matches wins: (kind, stage, words)
    ("sound", 3, ("music", "song", "loud", "quiet", "volume", "sfx", "sound effect", "beat", "audio level")),
    ("captions", 3, ("caption", "subtitle", "font", "text", "typo", "spelling", "safe area")),
    ("graphics", 3, ("graphic", "photo", "picture", "sticker", "card", "chart", "table", "transition", "zoom",
                     "push", "panel", "sprite")),
    ("background", 2, ("background", "matte", "flicker", "cut-out", "cutout", "cut out", "edge", "halo", "shade")),
    ("cut", 1, ("look", "dead", "pause", "clip", "trim", "cut", "stutter", "repeat", "take", "jump", "head",
                "tight", "late", "early", "breath", "gap", "space", "word", "line", "flow", "splice", "stitch")),
]
STAGE_TITLES = {1: "Stage 1, the cut", 2: "Stage 2, background and cut-out", 3: "Stage 3, graphics, captions and sound",
                0: "Not sorted (read these yourself)"}


def sort_note(text: str) -> tuple[str, int]:
    """Which part of the build a note is about: (kind, stage). ("unsorted", 0) when it cannot be told."""
    low = text.lower()
    for kind, stage, keys in KINDS:
        if any(re.search(rf"\b{re.escape(k)}", low) for k in keys):
            return kind, stage
    return "unsorted", 0


def _clip_markers(timeline) -> list[dict]:
    """Markers he put on clips rather than on the timeline, as timeline frames with the track they are on."""
    origin, out = timeline.GetStartFrame(), []
    for kind in ("video", "audio"):
        for index in range(1, timeline.GetTrackCount(kind) + 1):
            label = f"{kind[0].upper()}{index}"
            if callable(getattr(timeline, "GetTrackName", None)):
                label += f" {timeline.GetTrackName(kind, index) or ''}".rstrip()
            for item in timeline.GetItemListInTrack(kind, index) or []:
                marks = item.GetMarkers() if callable(getattr(item, "GetMarkers", None)) else None
                for frame, mk in (marks or {}).items():
                    if str(mk.get("customData", "")).startswith(notes.OURS):
                        continue
                    start, length = item.GetStart() - origin, item.GetDuration()
                    left = item.GetLeftOffset() if callable(getattr(item, "GetLeftOffset", None)) else 0
                    # A clip marker is counted from the start of the clip's source; fall back to the clip's
                    # own start when that does not land inside the clip.
                    offset = int(round(float(frame))) - int(left or 0)
                    sure = 0 <= offset < length
                    if not sure:
                        offset = int(round(float(frame))) if 0 <= int(round(float(frame))) < length else 0
                    clip = item.GetName() if callable(getattr(item, "GetName", None)) else ""
                    out.append({"frame": start + offset, "colour": mk.get("color", ""), "name": mk.get("name", ""),
                                "note": mk.get("note", ""), "frames": int(mk.get("duration", 1) or 1),
                                "where": label + (f", clip {clip}" if clip else ""), "sure": sure})
    return out


def read_fixes(timeline, edit: EditList, lines: list[dict]) -> list[dict]:
    """His marker notes on a stage timeline as a fix list, in time order.

    Each fix has the time, the line and the source moment it sits on, the part of the build it is
    about, and `exact` when the marker covers a range (his in and out points, to be used as they are).
    """
    fps = edit.fps
    rows = [dict(mk, where="timeline", sure=True) for mk in notes.read_markers(timeline, fps) if not mk["ours"]]
    rows += _clip_markers(timeline)
    out = []
    for mk in sorted(rows, key=lambda r: r["frame"]):
        words = " ".join(x for x in (mk["name"], mk["note"]) if x and not re.fullmatch(r"Marker \d+", x)).strip()
        kind, stage = sort_note(words)
        frame = mk["frame"]
        fix = {"n": len(out) + 1, "frame": frame, "at": round(frame / fps, 3), "time": format_time(frame, fps),
               "exact": None, "colour": mk["colour"], "note": words, "where": mk["where"], "kind": kind,
               "stage": stage, "line": None, "line_text": "", "source": "", "source_at": None,
               "sure": mk.get("sure", True)}
        if mk["frames"] > 1:
            fix["exact"] = [round(frame / fps, 3), round((frame + mk["frames"]) / fps, 3)]
        if frame < edit.duration:
            source, src = edit.source_at(frame)
            fix["source"], fix["source_at"] = source, round(src / fps, 3)
            n = line_at(edit, lines, frame)
            if n:
                fix["line"], fix["line_text"] = n, lines[n - 1]["text"]
        out.append(fix)
    return out


def fixes_text(fixes: list[dict], timeline: str) -> str:
    if not fixes:
        return f"no notes from him on {timeline!r}"
    lines = [f"{len(fixes)} note(s) on {timeline!r}"]
    for stage in (1, 2, 3, 0):
        group = [f for f in fixes if f["stage"] == stage]
        if not group:
            continue
        lines.append(f"{STAGE_TITLES[stage]} ({len(group)})")
        for f in group:
            when = f["time"]
            if f["exact"]:
                when += f" to {f['exact'][1]:g} s (his exact range: use these points as they are)"
            head = f"  {f['n']}. {when}  [{f['kind']}]  {f['note'] or '(no words: ask him)'}"
            lines.append(head)
            tail = []
            if f["line"]:
                tail.append(f"line {f['line']} \"{f['line_text'][:70]}\"")
            if f["source"]:
                tail.append(f"{Path(f['source']).name} at {f['source_at']:g} s")
            if f["where"] != "timeline":
                tail.append("on " + f["where"] + ("" if f["sure"] else " (position is approximate)"))
            if tail:
                lines.append("       " + "; ".join(tail))
    return "\n".join(lines)


def save_fixes(store, timeline: str, fixes: list[dict]) -> Path:
    folder = stage_dir(store) / "fixes"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (re.sub(r"[^\w.-]+", "-", timeline).strip("-") + ".json")
    path.write_text(json.dumps({"timeline": timeline, "read": time.strftime("%Y-%m-%d %H:%M:%S"), "fixes": fixes},
                               indent=1))
    return path

"""Build an EditList in DaVinci Resolve as a brand new timeline.

Nothing existing is touched: each build makes a new timeline, so the previous
one is still there to go back to. After building, every clip is read back and
compared with what was asked for, because many Resolve scripting calls fail
without raising an error.

NOT YET RUN AGAINST A REAL RESOLVE. Written from the scripting README and
tested against a stand-in. One detail the README does not state is whether
`endFrame` in a clipInfo is inclusive; `build_timeline` works that out on the
first build by reading the result back, and retries the other way if needed.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field

from .edl import EditError, EditList

MAC_API = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
MAC_LIB = "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"


def connect(edit: str | None = None, lock: bool = True):
    """Connect to the running Resolve Studio (needs External scripting set to Local).

    One edit at a time: unless `lock` is False (only for commands that just look), the edit lock must be
    held (by `edit`, when named) and Resolve must have that edit's own project open, or nothing happens.
    """
    from . import machine
    held = machine.require(edit) if lock else None
    os.environ.setdefault("RESOLVE_SCRIPT_API", MAC_API)
    os.environ.setdefault("RESOLVE_SCRIPT_LIB", MAC_LIB)
    modules = os.path.join(os.environ["RESOLVE_SCRIPT_API"], "Modules")
    if modules not in sys.path:
        sys.path.append(modules)
    try:
        import DaVinciResolveScript as dvr  # type: ignore
    except ImportError:
        raise EditError("Resolve's scripting module was not found; is DaVinci Resolve Studio installed?") from None
    resolve = dvr.scriptapp("Resolve")
    if resolve is None:
        raise EditError("could not reach Resolve; open it, open a project, and set "
                        "Preferences > System > General > External scripting to Local")
    if lock:
        machine.check_resolve(resolve, held)
    return resolve


@dataclass
class BuildReport:
    timeline: str
    clips: int = 0
    overlays: int = 0
    problems: list[str] = field(default_factory=list)
    look: str = ""
    sounds: int = 0
    sound_tracks: list[str] = field(default_factory=list)
    frame: str = ""
    chapters: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def text(self) -> str:
        head = f"timeline {self.timeline!r}: {self.clips} clips, {self.overlays} overlays"
        if self.look:
            head += f", look {self.look.rsplit('/', 1)[-1]}"
        if self.sounds:
            head += f", {self.sounds} sound effects"
        if self.sound_tracks:
            head += " (" + ", ".join(self.sound_tracks) + ")"
        if self.frame:
            head += f", {self.frame}"
        if self.chapters:
            head += f", {self.chapters} chapter markers"
        notes = "".join(f"\n  note: {n}" for n in self.notes)
        if self.ok:
            return head + ", all checked" + notes
        return head + "\n" + "\n".join(f"  problem: {p}" for p in self.problems) + notes


def _walk(folder):
    for clip in folder.GetClipList() or []:
        yield clip
    for sub in folder.GetSubFolderList() or []:
        yield from _walk(sub)


def _media_items(media_pool, paths: set[str]) -> dict:
    """Find each file in the media pool, importing any that are missing."""
    found = {}
    for clip in _walk(media_pool.GetRootFolder()):
        path = clip.GetClipProperty("File Path")
        if path in paths:
            found.setdefault(path, clip)
    missing = sorted(paths - set(found))
    if missing:
        for clip in media_pool.ImportMedia(missing) or []:
            found.setdefault(clip.GetClipProperty("File Path"), clip)
    still = sorted(paths - set(found))
    if still:
        raise EditError("Resolve could not import: " + ", ".join(still))
    return found


def _unique_name(project, name: str) -> str:
    taken = {project.GetTimelineByIndex(i).GetName() for i in range(1, project.GetTimelineCount() + 1)}
    if name not in taken:
        return name
    n = 2
    while f"{name} ({n})" in taken:
        n += 1
    return f"{name} ({n})"


def _build_once(project, media_pool, edit: EditList, name: str, end_inclusive: bool):
    items = _media_items(media_pool, {s.source for s in edit.segments} | {o.source for o in edit.overlays})
    timeline = media_pool.CreateEmptyTimeline(name)
    if timeline is None:
        raise EditError(f"Resolve would not create a timeline named {name!r}")
    project.SetCurrentTimeline(timeline)
    origin = timeline.GetStartFrame()
    adj = 1 if end_inclusive else 0

    split = edit.has_split_edits
    main = [{"mediaPoolItem": items[seg.source], "startFrame": seg.src_in, "endFrame": seg.src_out - adj,
             "trackIndex": 1, "recordFrame": origin + start, **({"mediaType": 1} if split else {})}
            for start, seg in edit.pieces()]
    placed_main = media_pool.AppendToTimeline(main) or []
    if split:
        # J and L cuts: picture and sound are placed apart, the sound cut at its own points on A1.
        shifts, sound = edit.audio_shifts(), []
        for n, ((start, _), (source, a_in, a_out)) in enumerate(zip(edit.pieces(), edit.audio_ranges())):
            sound.append({"mediaPoolItem": items[source], "startFrame": a_in, "endFrame": a_out - adj,
                          "trackIndex": 1, "recordFrame": origin + start + shifts[n], "mediaType": 2})
        media_pool.AppendToTimeline(sound)

    placed_over = []
    for o in sorted(edit.overlays, key=lambda o: (o.track, o.at)):
        while timeline.GetTrackCount("video") < o.track:
            if not timeline.AddTrack("video"):
                raise EditError(f"Resolve would not add video track {o.track}")
        info = {"mediaPoolItem": items[o.source], "startFrame": o.src_in,
                "endFrame": o.src_in + o.duration - adj, "trackIndex": o.track,
                "recordFrame": origin + o.at, "mediaType": 1}
        placed_over += media_pool.AppendToTimeline([info]) or []
    return timeline, origin, placed_main, placed_over, items


def _check(timeline, origin: int, edit: EditList) -> tuple[list[str], set[int]]:
    """Compare what is on the timeline with the edit. Returns problems and the set of duration errors."""
    problems, deltas = [], set()
    got = sorted(timeline.GetItemListInTrack("video", 1) or [], key=lambda i: i.GetStart())
    want = edit.pieces()
    if len(got) != len(want):
        problems.append(f"main track has {len(got)} clips, expected {len(want)}")
    for n, (item, (start, seg)) in enumerate(zip(got, want), 1):
        d = item.GetDuration() - seg.duration
        if d:
            deltas.add(d)
            problems.append(f"clip {n} is {item.GetDuration()} frames, expected {seg.duration}")
        elif item.GetStart() != origin + start:
            problems.append(f"clip {n} starts at {item.GetStart() - origin}, expected {start}")
    by_track: dict[int, list] = {}
    for o in edit.overlays:
        by_track.setdefault(o.track, []).append(o)
    if edit.has_split_edits:
        shifts = edit.audio_shifts()
        want_sound = sorted(origin + start + shifts[n] for n, (start, _) in enumerate(edit.pieces()))
        got_sound = sorted(i.GetStart() for i in timeline.GetItemListInTrack("audio", 1) or [])
        if got_sound != want_sound:
            problems.append(f"the J and L cuts did not land: sound on A1 starts at {len(got_sound)} points, "
                            f"expected {len(want_sound)} at their own frames")
    for track, wanted in by_track.items():
        starts = {i.GetStart() - origin for i in timeline.GetItemListInTrack("video", track) or []}
        for o in wanted:
            if o.at not in starts:
                problems.append(f"overlay {o.name!r} is missing from V{track}")
    return problems, deltas


def _apply_look(project, items, path: str | list[str]) -> list[str]:
    """Put a LUT on the first colour node of each clip (one path, or one per clip). Returns problems."""
    if hasattr(project, "RefreshLUTList"):
        project.RefreshLUTList()
    paths = [path] * len(items) if isinstance(path, str) else list(path)
    failed = 0
    for item, path in zip(items, paths):
        if not path:
            continue
        ok = False
        graph = item.GetNodeGraph() if hasattr(item, "GetNodeGraph") else None
        if graph is not None and hasattr(graph, "SetLUT"):
            ok = bool(graph.SetLUT(1, path))
        if not ok and hasattr(item, "SetLUT"):
            ok = bool(item.SetLUT(1, path))
        failed += not ok
    if failed:
        what = f"the look {paths[0]!r}" if len(set(paths)) == 1 else "the signature look"
        return [f"{what} could not be put on {failed} of {len(items)} clips"]
    return []


def _format_size(edit: EditList) -> str:
    from .formats import get
    return get(edit.format).size


def _apply_format(timeline, edit: EditList) -> list[str]:
    """Give the timeline the format's frame (1920x1080 for long-form) as its own custom setting."""
    from .formats import get
    f = get(edit.format)
    ok = (timeline.SetSetting("useCustomSettings", "1")
          and timeline.SetSetting("timelineResolutionWidth", str(f.width))
          and timeline.SetSetting("timelineResolutionHeight", str(f.height)))
    if not ok:
        return [f"could not set the timeline to {f.size} for {f.name}; set it in Timeline > Timeline Settings"]
    return []


def _apply_chapters(timeline, edit: EditList) -> tuple[int, list[str]]:
    """One blue marker per chapter, so the chapters can be checked against the picture in Resolve."""
    placed, lost = 0, []
    for at, c in edit.chapter_times():
        if at is None:
            lost.append(c.title)
            continue
        placed += bool(timeline.AddMarker(at, "Blue", f"chapter: {c.title}", "YouTube chapter", 1, "stylebrain-chapter"))
    problems = [f"chapter {t!r} sits on a moment that was cut; add it again" for t in lost]
    if placed + len(lost) < len(edit.chapters):
        problems.append(f"{len(edit.chapters) - placed - len(lost)} chapter markers could not be placed")
    return placed, problems


def _apply_framing(project, placed, edit: EditList, clips: dict) -> list[str]:
    """Scale each main-track clip to cover the frame and slide it so its framing point is in the middle."""
    from .reframe import geometry

    if edit.format:
        from .formats import get
        tw, th = get(edit.format).width, get(edit.format).height
    else:
        try:
            tw, th = int(project.GetSetting("timelineResolutionWidth")), int(project.GetSetting("timelineResolutionHeight"))
        except (TypeError, ValueError):
            return ["could not read the timeline size, so clips were not reframed"]
    failed = 0
    for item, seg in zip(placed, edit.segments):
        try:
            sw, sh = (int(v) for v in str(clips[seg.source].GetClipProperty("Resolution")).lower().split("x"))
        except (TypeError, ValueError):
            failed += 1
            continue
        g = geometry(sw, sh, tw, th, *seg.framing)
        if abs(g["zoom"] - 1) < 1e-4 and abs(g["pan"]) < 0.5 and abs(g["tilt"]) < 0.5:
            continue
        ok = all(item.SetProperty(k, v) for k, v in
                 (("ZoomX", round(g["zoom"], 4)), ("ZoomY", round(g["zoom"], 4)),
                  ("Pan", round(g["pan"], 2)), ("Tilt", round(g["tilt"], 2))))
        failed += not ok
    if failed:
        return [f"{failed} of {len(placed)} clips could not be reframed"]
    return []


def _place_sound_mix(media_pool, timeline, origin: int, path: str, frames: int, end_inclusive: bool,
                     track: int = 2) -> list[str]:
    """Put a mixed sound effects file on an audio track, from the start of the timeline."""
    items = _media_items(media_pool, {path})
    while timeline.GetTrackCount("audio") < track:
        if not timeline.AddTrack("audio"):
            return ["Resolve would not add an audio track for the sound effects"]
    info = {"mediaPoolItem": items[path], "startFrame": 0, "endFrame": frames - (1 if end_inclusive else 0),
            "trackIndex": track, "recordFrame": origin, "mediaType": 2}
    placed = media_pool.AppendToTimeline([info]) or []
    on_track = timeline.GetItemListInTrack("audio", track) or []
    if not placed or not any(i.GetStart() == origin for i in on_track):
        return [f"the sound effects did not land on audio track {track}"]
    return []


def _match_project(project, edit: EditList) -> list[str]:
    """Make sure the project runs at the edit's frame rate before anything is built.

    Resolve fixes a project's frame rate once it has a timeline. An empty project is set to the edit's
    rate (and, when the edit has a format, its frame) here. A project that already has timelines at
    another rate is refused, with nothing built: on the first real run a 30 fps edit in a 24 fps
    project came out as short clips with gaps.
    """
    fps = float(project.GetSetting("timelineFrameRate"))
    if abs(fps - edit.fps) <= 0.01:
        return []
    notes = []
    if not project.GetTimelineCount() and project.SetSetting("timelineFrameRate", f"{edit.fps:g}"):
        now = float(project.GetSetting("timelineFrameRate"))
        if abs(now - edit.fps) <= 0.01:
            notes.append(f"the project had no timelines, so it was set from {fps:g} to {edit.fps:g} fps")
            if edit.format:
                from .formats import get
                f = get(edit.format)
                if (project.SetSetting("timelineResolutionWidth", str(f.width))
                        and project.SetSetting("timelineResolutionHeight", str(f.height))):
                    notes.append(f"and to {f.size}")
            return notes
    raise EditError(f"the open Resolve project is {fps:g} fps but the edit is {edit.fps:g} fps, and Resolve cannot "
                    "change a project's frame rate once it has a timeline. Nothing was built. Open a new project "
                    "(File > New Project) and run build again: an empty project is set to the edit's frame rate "
                    "for you.")


def build_timeline(resolve, edit: EditList, name: str, end_inclusive: bool | None = None,
                   sound_mix: str | list | None = None) -> BuildReport:
    """Create a new timeline from the edit and verify it.

    end_inclusive: whether a clipInfo's endFrame is the last frame used (True)
    or one past it (False). Leave as None to detect it automatically.
    sound_mix: one mixed file, or a list of (kind, file, count) from `sfx.stems`, each put on
    its own audio track above the ones the clips use (from A2 when clips have one channel).
    """
    if not edit.segments:
        raise EditError("the edit is empty")
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise EditError("no project is open in Resolve")
    resolve.GetProjectManager().SaveProject()
    media_pool = project.GetMediaPool()
    warn: list[str] = []
    notes = _match_project(project, edit)

    modes = [True, False] if end_inclusive is None else [end_inclusive]
    for attempt, mode in enumerate(modes):
        final = _unique_name(project, name)
        timeline, origin, main, over, clips = _build_once(project, media_pool, edit, final, mode)
        problems, deltas = _check(timeline, origin, edit)
        off_by_one = deltas in ({1}, {-1})
        if off_by_one and attempt + 1 < len(modes):
            media_pool.DeleteTimelines([timeline])  # wrong guess about endFrame; try the other way
            continue
        if edit.format:
            problems += _apply_format(timeline, edit)
        chapters = 0
        if edit.chapters:
            chapters, lost = _apply_chapters(timeline, edit)
            problems += lost
        if edit.clip_looks:
            problems += _apply_look(project, main, [edit.look_for(seg.source) for seg in edit.segments])
            if edit.finish:
                notes.append(f"the {edit.finish} finish (grain, vignette) is baked on export only; "
                             "in Resolve add it by hand, see docs/signature-look.md")
        elif edit.look:
            problems += _apply_look(project, main, edit.look)
        if edit.fill:
            problems += _apply_framing(project, main, edit, clips)
        tracks = []
        stems = [("", sound_mix, len(edit.sounds))] if isinstance(sound_mix, str) else list(sound_mix or [])
        # A camera clip can carry several sound channels, and Resolve gives each its own track (his Sony
        # clips fill A1 to A4). Effects and music go above the highest track the clips use.
        used = [t for t in range(1, timeline.GetTrackCount("audio") + 1) if timeline.GetItemListInTrack("audio", t)]
        base = max(used + [1]) + 1
        for n, (kind, path, count) in enumerate(stems):
            problems += _place_sound_mix(media_pool, timeline, origin, str(path), edit.duration, mode, track=base + n)
            if kind:
                tracks.append(f"{kind} on A{base + n}: {count}")
        return BuildReport(final, len(main), len(over), warn + problems,
                           look=edit.look or (f"signature {edit.finish}" if edit.clip_looks else ""),
                           sounds=len(edit.sounds) if stems else 0, sound_tracks=tracks,
                           frame=edit.format and _format_size(edit), chapters=chapters, notes=notes)
    raise AssertionError("unreachable")


# Calls added to the scripting API since the 2022 README the builder was written from (round 30,
# docs/techniques/resolve-scripting.md). Each would let the editor do natively what it bakes today.
# Versions are from an unofficial mirror of the 21.2 README; `api_check` asks his Resolve directly.
NEW_CALLS = [
    # (object, call, added in, what the editor could do with it)
    ("timeline", "DetectSceneCuts", "?", "split a long reference or vlog at its cuts inside Resolve"),
    ("timeline", "CreateSubtitlesFromAudio", "18.6", "Resolve's own captions as a check on our transcript"),
    ("timeline", "SetVoiceIsolationState", "20.1", "Voice Isolation on his voice track, instead of only on export"),
    ("timeline", "NormalizeAudioLevel", "21.1", "level clips to -14 LUFS in Resolve, matching export"),
    ("timeline", "DeleteGaps", "21.1.2", "close gaps left by a hand edit"),
    ("timeline", "ExportFrame", "21.1.2", "stills for review sheets straight from the timeline"),
    ("item", "SetSpeed", "21.1", "one constant speed per clip (Percentage); ramps still baked"),
    ("item", "SetFades", "21.1", "audio and video fades on a clip"),
    ("item", "AddTransition", "21.1", "a real dissolve on a cut (type, category, position, alignment, duration)"),
    ("item", "AddEffect", "21.1.2", "a Fusion, OFX or Fairlight effect added to a clip"),
    ("item", "RippleDeleteSilence", "21.1.2", "Resolve's pause removal by level (threshold dB, minimumToStrip frames)"),
    ("item", "AnalyzeAudioLevels", "21.1.2", "a clip's loudness read back to check the mix"),
    ("item", "CreateMagicMask", "?", "the person matte made in Resolve for his depth grade"),
    ("item", "SmartReframe", "?", "Resolve's reframe as a second opinion on ours"),
    ("item", "ApplyAutoColor", "21.2", "Resolve's auto balance before the signature look"),
]


def _has(obj, name: str) -> bool:
    try:
        return callable(getattr(obj, name, None))
    except Exception:
        return False


def api_check(resolve) -> dict:
    """Which of the newer scripting calls his Resolve has: its version and one row per call.

    Reads the current timeline and its first video clip; changes nothing. A call reads as missing
    (None) when there is no timeline or clip to ask.
    """
    version = ""
    if _has(resolve, "GetVersionString"):
        version = str(resolve.GetVersionString())
    project = resolve.GetProjectManager().GetCurrentProject()
    timeline = project.GetCurrentTimeline() if project else None
    item = None
    if timeline is not None:
        clips = timeline.GetItemListInTrack("video", 1) or []
        item = clips[0] if clips else None
    rows = []
    for kind, call, since, use in NEW_CALLS:
        obj = timeline if kind == "timeline" else item
        rows.append({"object": kind, "call": call, "since": since, "use": use,
                     "has": None if obj is None else _has(obj, call)})
    return {"version": version, "timeline": timeline.GetName() if timeline is not None else None,
            "clip": item is not None, "calls": rows}


def api_check_text(found: dict) -> str:
    lines = [f"Resolve {found['version'] or '(version unknown)'}; timeline: {found['timeline'] or 'none open'}"]
    for r in found["calls"]:
        mark = {True: "yes", False: "no ", None: "?  "}[r["has"]]
        lines.append(f"  {mark} {r['object']}.{r['call']} (since {r['since']}): {r['use']}")
    if not found["clip"]:
        lines.append("  open a timeline with a clip on V1 to check the clip calls")
    return "\n".join(lines)

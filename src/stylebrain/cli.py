"""Command line for Style Brain. Claude Code runs these while you talk through an edit.

Every command that changes the edit saves a new version, so `undo` always works.
Times are timeline times: seconds ("83.5"), "1:23.5", timecode "00:01:23:12", or frames "120f".
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from pathlib import Path

from . import transcript as tr
from .edl import EditError, EditList, Overlay, format_time, parse_time
from .store import Store, current_project, set_current_project


def _store(args) -> Store:
    name = args.project or current_project()
    if not name:
        raise EditError("no project selected; run `stylebrain new NAME --source FILE` first")
    return Store(name)


def _summary(edit: EditList) -> str:
    lines = [f"{len(edit.segments)} clips, {format_time(edit.duration, edit.fps)} long, "
             f"{len(edit.overlays)} overlays, {edit.fps:g} fps" + (f", look {Path(edit.look).stem}" if edit.look else "")
             + (f", {len(edit.sounds)} sounds" if edit.sounds else "")
             + (f", music {Path(edit.music.source).name} from {edit.music.start:g}s at {edit.music.gain_db:g} dB"
                if edit.music else "")]
    for start, seg in edit.pieces():
        lines.append(f"  {format_time(start, edit.fps):>10}  {Path(seg.source).name}  "
                     f"[{seg.src_in}-{seg.src_out})" + (f"  {seg.note}" if seg.note else "")
                     + (f"  framed x {seg.x:g} y {seg.y:g} zoom {seg.zoom:g}" if seg.framing != (0.5, 0.5, 1.0) else ""))
    for o in sorted(edit.overlays, key=lambda o: o.at):
        lines.append(f"  {format_time(o.at, edit.fps):>10}  overlay {o.name!r} on V{o.track}, "
                     f"{format_time(o.duration, edit.fps)}  {Path(o.source).name}")
    for x in sorted(edit.sounds, key=lambda x: x.at):
        lines.append(f"  {format_time(x.at, edit.fps):>10}  sound {x.name!r}  {Path(x.source).name}  {x.gain_db:+g} dB")
    return "\n".join(lines)


def _save(store: Store, before: EditList, after: EditList, message: str) -> None:
    version = store.commit(after, message)
    saved = before.duration - after.duration
    print(f"v{version}: {message}")
    if saved:
        print(f"  length {format_time(before.duration, before.fps)} -> {format_time(after.duration, after.fps)}")
    lost = len(before.overlays) - len(after.overlays)
    if lost > 0 and saved:       # not when an overlay was simply taken off by name
        print(f"  note: {lost} overlay(s) sat on the removed part and were removed with it")


def cmd_new(args) -> None:
    store = Store(args.name)
    if store.exists():
        raise EditError(f"a project named {args.name!r} already exists")
    fps, frames = args.fps, args.frames
    if fps is None or frames is None:
        from .media import probe
        pfps, pframes = probe(args.source)
        fps, frames = fps or pfps, frames or pframes
    edit = EditList.from_clip(str(Path(args.source).resolve()), frames, fps)
    store.commit(edit, f"start from {Path(args.source).name}")
    set_current_project(args.name)
    print(f"project {args.name!r} started\n" + _summary(edit))


def cmd_use(args) -> None:
    if not Store(args.name).exists():
        raise EditError(f"no project named {args.name!r}")
    set_current_project(args.name)
    print(f"now working on {args.name!r}")


def cmd_show(args) -> None:
    store = _store(args)
    print(f"{store.project} v{store.head()}\n" + _summary(store.load()))


def cmd_cut(args) -> None:
    store = _store(args); edit = store.load()
    t0, t1 = parse_time(args.start, edit.fps), parse_time(args.end, edit.fps)
    _save(store, edit, edit.remove_range(t0, t1), f"cut {args.start} to {args.end}")


def cmd_move(args) -> None:
    store = _store(args); edit = store.load()
    t = [parse_time(x, edit.fps) for x in (args.start, args.end, args.to)]
    _save(store, edit, edit.move_range(*t), f"move {args.start}-{args.end} to {args.to}")


def cmd_swap(args) -> None:
    store = _store(args); edit = store.load()
    t = [parse_time(x, edit.fps) for x in (args.a_start, args.a_end, args.b_start, args.b_end)]
    _save(store, edit, edit.swap_ranges(*t), f"swap {args.a_start}-{args.a_end} with {args.b_start}-{args.b_end}")


def _source_for(edit: EditList, source: str | None) -> str:
    sources = sorted({s.source for s in edit.segments})
    if source:
        match = [s for s in sources if s == source or Path(s).name == source]
        if len(match) != 1:
            raise EditError(f"{source!r} does not match exactly one source in this edit")
        return match[0]
    if len(sources) != 1:
        raise EditError("this edit uses several sources; say which with --source")
    return sources[0]


def _to_timeline(edit: EditList, source: str, spans: list[tuple[float, float]]) -> list[tuple[int, int]]:
    out = []
    for lo, hi in spans:
        out += edit.timeline_ranges_for_source(source, round(lo * edit.fps), round(hi * edit.fps))
    return out


def cmd_find(args) -> None:
    store = _store(args); edit = store.load()
    source = _source_for(edit, args.source)
    hits = tr.find_phrase(tr.load_words(args.transcript), args.phrase)
    ranges = _to_timeline(edit, source, hits)
    if not ranges:
        print("not found on the timeline (never said, or already cut)")
    for t0, t1 in ranges:
        print(f"{format_time(t0, edit.fps)} to {format_time(t1, edit.fps)}  ({t0}f-{t1}f)")


def cmd_cut_phrase(args) -> None:
    store = _store(args); edit = store.load()
    source = _source_for(edit, args.source)
    ranges = _to_timeline(edit, source, tr.find_phrase(tr.load_words(args.transcript), args.phrase))
    if not ranges:
        raise EditError("that phrase is not on the timeline (never said, or already cut)")
    if len(ranges) > 1 and not args.all:
        listing = ", ".join(format_time(t0, edit.fps) for t0, _ in ranges)
        raise EditError(f"said {len(ranges)} times (at {listing}); pass --all or cut by time")
    _save(store, edit, edit.remove_ranges(ranges), f"cut the words {args.phrase!r}")


def cmd_tighten(args) -> None:
    store = _store(args); edit = store.load()
    source = _source_for(edit, args.source)
    length = max(s.src_out for s in edit.segments if s.source == source) / edit.fps
    from . import rules
    args.min_gap, args.pad = rules.pick(args.min_gap, "pause_min_gap"), rules.pick(args.pad, "pause_air")
    cuts = tr.tighten_ranges(tr.load_words(args.transcript), args.min_gap, args.pad, length)
    ranges = _to_timeline(edit, source, cuts)
    if not ranges:
        print("no pauses that long; nothing changed")
        return
    _save(store, edit, edit.remove_ranges(ranges),
          f"tighten {len(ranges)} pauses of {args.min_gap:g}s or more")


def cmd_overlay_add(args) -> None:
    store = _store(args); edit = store.load()
    o = Overlay(args.name, str(Path(args.source).resolve()), parse_time(args.at, edit.fps),
                parse_time(args.duration, edit.fps), args.track, parse_time(args.start, edit.fps))
    _save(store, edit, edit.add_overlay(o), f"add overlay {args.name!r} at {args.at}")


def _source_range(args, edit: EditList) -> tuple[str, int, int]:
    """The file and frame range asked for by --from/--to, checked against the file."""
    path = str(Path(args.source).resolve())
    fps, frames = args.fps, args.frames
    if fps is None or frames is None:
        from .media import probe
        pfps, pframes = probe(path)
        fps, frames = fps or pfps, frames or pframes
    if abs(fps - edit.fps) > 0.01:
        raise EditError(f"{Path(path).name} is {fps:g} fps but this edit is {edit.fps:g} fps; "
                        "convert it to the edit's frame rate first so timings stay exact")
    lo = parse_time(args.start, edit.fps) if args.start else 0
    hi = parse_time(args.end, edit.fps) if args.end else frames
    if not 0 <= lo < hi <= frames:
        raise EditError(f"that range is outside {Path(path).name}, which is {format_time(frames, fps)} long")
    return path, lo, hi


def cmd_add_source(args) -> None:
    store = _store(args); edit = store.load()
    path, lo, hi = _source_range(args, edit)
    at = parse_time(args.at, edit.fps) if args.at else None
    from .edl import Segment
    new = edit.insert_segment(Segment(path, lo, hi, args.note or ""), at)
    where = f"at {args.at}" if args.at else "at the end"
    _save(store, edit, new, f"add {Path(path).name} {where}")
    print(f"  length {format_time(edit.duration, edit.fps)} -> {format_time(new.duration, new.fps)}")


CUTAWAY_LEAD = 3   # frames: the picture arrives this far before the word it shows (docs/techniques/sound-and-cut-timing.md,
                   # Nippard: the next word starts a median 3 frames after the new picture, 13 of 17 cuts)


def cutaway_frame(edit: EditList, source: str, words, phrase: str, lead: int = CUTAWAY_LEAD,
                  which: int = 1) -> int:
    """Where a cutaway over his voice goes: `lead` frames before the first word of `phrase` (the `which`-th
    time it is said on the timeline), never before frame 0."""
    ranges = _to_timeline(edit, source, tr.find_phrase(words, phrase))
    if not ranges:
        raise EditError(f"{phrase!r} is not on the timeline (never said, or already cut)")
    starts = sorted(t0 for t0, _ in ranges)
    if not 1 <= which <= len(starts):
        raise EditError(f"{phrase!r} is said {len(starts)} time(s) on the timeline; --which 1 to {len(starts)}")
    return max(0, starts[which - 1] - lead)


def cmd_broll(args) -> None:
    store = _store(args); edit = store.load()
    path, lo, hi = _source_range(args, edit)
    if args.on:
        if not args.transcript:
            raise EditError("--on needs --transcript (the word timings of the clip he is talking in)")
        speaker = _source_for(edit, args.speaker)
        at = cutaway_frame(edit, speaker, tr.load_words(args.transcript), args.on, args.lead, args.which)
        args.at = format_time(at, edit.fps)
    elif args.at:
        at = parse_time(args.at, edit.fps)
    else:
        raise EditError("say where: --at TIME, or --on \"words\" with --transcript")
    length = min(hi - lo, edit.duration - at)
    if args.duration:
        length = min(length, parse_time(args.duration, edit.fps))
    name = args.name or f"broll {Path(path).stem}@{args.at}"
    _save(store, edit, edit.add_overlay(Overlay(name, path, at, length, args.track, lo)),
          f"cover {format_time(length, edit.fps)} from {args.at} with {Path(path).name}")


def cmd_sources(args) -> None:
    edit = _store(args).load()
    for n, src in enumerate(edit.sources(), 1):
        used = sum(s.duration for s in edit.segments if s.source == src)
        print(f"  {n}. {Path(src).name}: {format_time(used, edit.fps)} on the main track  ({src})")
    extra = list(dict.fromkeys(o.source for o in edit.overlays))
    for src in extra:
        print(f"  above: {Path(src).name}  ({src})")


def cmd_overlay_remove(args) -> None:
    store = _store(args); edit = store.load()
    _save(store, edit, edit.remove_overlay(args.name), f"remove overlay {args.name!r}")


def _values(pairs: list[str] | None) -> dict:
    """Read --set key=value pairs; values are JSON when they parse as JSON, else text."""
    out = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise EditError(f"--set takes key=value, got {pair!r}")
        key, value = pair.split("=", 1)
        try:
            out[key] = json.loads(value)
        except json.JSONDecodeError:
            out[key] = value
    return out


def _params(text: str | None) -> dict:
    if not text:
        return {}
    try:
        data = json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)
    except (json.JSONDecodeError, OSError) as e:
        raise EditError(f"--params must be JSON, or @file.json: {e}") from None
    if not isinstance(data, dict):
        raise EditError("--params must be a JSON object")
    return data


def cmd_templates(args) -> None:
    from .templates import TEMPLATES
    for name, fn in sorted(TEMPLATES.items()):
        print(f"{name}: {(fn.__doc__ or '').strip().splitlines()[0]}")


def cmd_render(args) -> None:
    from .effects import render_template
    r = render_template(args.template, {**_params(args.params), **_values(args.set)}, args.out,
                        args.fps, *_anim_size(args))
    print(f"rendered {r.path}: {r.frames} frames at {r.fps:g} fps, {r.width}x{r.height}")


def cmd_arsenal(args) -> None:
    from . import arsenal
    found = arsenal.search(args.kind, args.beat, args.energy, args.creator, args.find, args.style, args.parody,
                           look=getattr(args, "look", None))
    if args.json:
        print(json.dumps(found, indent=1))
        return
    for e in found:
        who = f" [{', '.join(e['creators'])}]" if e.get("creators") else ""
        tag = "*" if e.get("style") == arsenal.HOUSE_STYLE else " "
        print(f"{tag}{e['id']:<26} {e['kind']:<10} e{e['energy']} {','.join(e['beats']):<24} {e['name']}{who}")
    print(f"{len(found)} of {len(arsenal.load())} entries (* = house pixel style)")


def cmd_arsenal_twins(args) -> None:
    from . import arsenal
    if args.merge:
        r = arsenal.merge_twins()
        print(f"{r['before']} entries became {r['after']}: {len(r['merged'])} folded into the effect they repeat "
              "(their words kept as examples; their old ids still work)")
        return
    groups = arsenal.word_twins()
    for g in groups:
        print(f"  {g[0]}: same effect as {', '.join(g[1:])}")
    print(f"{len(groups)} groups of entries that differ only by their words" + (" (arsenal-twins --merge folds them)" if groups else ""))


def cmd_arsenal_show(args) -> None:
    from . import arsenal
    e = arsenal.get(args.id)
    print(arsenal.describe(e))
    if args.at is not None:
        for line in arsenal.sound_steps(e, _secs(args.at)):
            print(f"  sound: {line}")


def cmd_arsenal_sheet(args) -> None:
    from . import arsenal
    found = arsenal.search(args.kind, args.beat, args.energy, args.creator, args.find, args.style, args.parody,
                           look=args.look)
    out = arsenal.sheet(found, args.out, args.width, args.height, args.columns)
    print(f"{out}: {sum('template' in e for e in found)} graphics")


def cmd_effect_save(args) -> None:
    from .effects import save
    path = save(args.name, args.template, _params(args.params), args.about or "", args.reference or "")
    print(f"saved effect {args.name!r} to {path}")


def cmd_effect_list(args) -> None:
    from .effects import list_effects
    effects = list_effects()
    if not effects:
        print("no saved effects yet")
    for e in effects:
        print(f"{e['name']} ({e['template']})" + (f": {e['about']}" if e.get("about") else ""))


def cmd_arsenal_check(args) -> None:
    from . import arsenal
    if args.frame1:
        rows = arsenal.frame1()
        late = [r for r in rows if not r["on_frame_1"]]
        for r in late:
            print(f"{r['id']}: nothing on frame 1; settled by {r['settle']:.2f} s (place with --frame1 for a 0:00 hook)")
        print(f"{len(rows)} hook graphics checked; {len(late)} show nothing on their first frame")
        return
    entries = [e for e in arsenal.load() if not args.style or args.style == "any" or (e.get("style") or "general") == args.style]
    rows = arsenal.check(entries)
    bad = [r for r in rows if r["problems"]]
    for r in rows:
        if r["problems"] or args.all:
            where = (f"{r['box'][1] * 100:.0f} to {r['box'][3] * 100:.0f}% down, {r['box'][0] * 100:.0f} to "
                     f"{r['box'][2] * 100:.0f}% across") if r["box"] else "nothing drawn"
            print(f"{r['id']}: {where}" + "".join(f"\n    problem: {p}" for p in r["problems"]))
    print(f"{len(rows)} graphics checked on a vertical frame; {len(bad)} land under an app's buttons or bars")


def cmd_arsenal_try(args) -> None:
    from . import arsenal
    out = args.out or f"try-{args.name}.mp4"
    path, notes = arsenal.try_on(args.name, args.clip, _secs(args.at), out, hold=args.hold)
    for n in notes:
        print(f"  {n}")
    print(f"preview: {path} (the edit is unchanged)")


def cmd_arsenal_gaps(args) -> None:
    from . import arsenal
    print(arsenal.gaps_text(arsenal.gaps(args.style)))


def cmd_arsenal_tint(args) -> None:
    from . import arsenal, reference
    colours = reference.palette(args.video, _secs(args.at), 6)
    sets = arsenal.tint(args.name, colours, args.dark)
    print("frame colours: " + ", ".join(f"{c['hex']} {c['share'] * 100:.0f}%" for c in colours))
    if not sets:
        print(f"{args.name} has no colour setting to tint")
        return
    flags = " ".join(f"--set {k}={v}" for k, v in sets.items())
    print(f"accent {arsenal.pick_accent(colours)}\nstylebrain effect-place {args.name} --at T {flags}")


def cmd_fonts(args) -> None:
    from .pagekit import font_sheet_page, fonts_text
    print(fonts_text())
    if args.sheet:
        from .render import render_still
        page, h = font_sheet_page(args.text)
        print(f"wrote {render_still(page, args.sheet, 1080, h)}")


def cmd_arsenal_looks(args) -> None:
    from . import arsenal
    print(arsenal.looks_text())


def cmd_arsenal_plan(args) -> None:
    from . import arsenal
    rows = arsenal.plan(_json_arg(args.beats, None), args.seconds, args.style, args.per, look=args.look)
    print(json.dumps(rows, indent=2) if args.json else arsenal.plan_text(rows))


def cmd_effect_render(args) -> None:
    from .effects import render_effect
    r = render_effect(args.name, _values(args.set), args.out, args.fps, *_anim_size(args))
    print(f"rendered {r.path}: {r.frames} frames at {r.fps:g} fps")


def cmd_ps2_story(args) -> None:
    from . import ps2
    scene = ps2.load_scene(args.scene)
    out = ps2.render_story(scene, args.out, args.fps)
    print(f"rendered {out}: {float(scene['duration']):.1f}s, 1080x1920, PS2 cutscene look with its sound bed")


def cmd_ps2_voices(args) -> None:
    from . import ps2
    scene = ps2.speak_lines(ps2.load_scene(args.scene), args.out)
    path = Path(args.out) / (Path(args.scene).stem + ".voiced.json")
    path.write_text(json.dumps(scene, indent=1))
    print(f"{len(scene['voice_files'])} lines spoken; render {path} with ps2-story")


def cmd_ps2_stills(args) -> None:
    from . import ps2
    scene = ps2.load_scene(args.scene)
    for path in ps2.stills(scene, [float(x) for x in args.at.split(",")], args.out):
        print(path)


def cmd_effect_place(args) -> None:
    from .effects import load as load_effect, render_effect, start_frame
    store = _store(args); edit = store.load()
    at = parse_time(args.at, edit.fps)
    skip = 0.0
    if args.frame1:
        from .arsenal import settle_time
        recipe = load_effect(args.name)
        skip = settle_time(recipe["template"], {**recipe["params"], **_values(args.set)})
    r = render_effect(args.name, _values(args.set), None, edit.fps, *_anim_size(args), skip=skip)
    start = start_frame(args.name, at, r.frames, args.hit, args.early)
    label = args.label or f"{args.name}@{args.at}"
    o = Overlay(label, str(Path(r.path).resolve()), start, r.frames, args.track)
    _save(store, edit, edit.add_overlay(o), f"place effect {args.name!r} at {args.at}")
    if start != at:
        print(f"  starts {at - start} frames before {args.at} so its peak lands there")
    if skip:
        print(f"  its first {skip:.2f} s (the entrance) left out, so it is already up on its first frame")
    print(f"  rendered {r.path}")


def _secs(text: str) -> float:
    return parse_time(text, 1000.0) / 1000.0


def cmd_ref_fetch(args) -> None:
    from . import reference
    path = reference.fetch(args.url, args.dest)
    print(json.dumps(reference.describe(str(path)), indent=2))


def cmd_ref_sheet(args) -> None:
    from . import reference
    times = reference.contact_sheet(args.video, _secs(args.start), _secs(args.end), args.out, args.count, args.columns)
    print(f"wrote {args.out}; frames in reading order at: " + ", ".join(f"{t:.2f}s" for t in times))


def cmd_ref_frames(args) -> None:
    from . import reference
    for f in reference.frames(args.video, _secs(args.start), _secs(args.end), args.out, args.count):
        print(f"{f['time']:.2f}s  {f['path']}")


def cmd_ref_motion(args) -> None:
    from . import reference
    m = reference.motion(args.video, _secs(args.start), _secs(args.end), args.threshold,
                         box=json.loads(args.box) if args.box else None)
    data = m.to_dict()
    if not args.curve:
        data.pop("curve")
    print(json.dumps(data, indent=2))


def cmd_ref_palette(args) -> None:
    from . import reference
    box = json.loads(args.box) if args.box else None
    for c in reference.palette(args.video, _secs(args.at), args.colours, box):
        print(f"{c['hex']}  {c['share'] * 100:.0f}%")


def cmd_ref_compare(args) -> None:
    from . import reference
    reference.compare_sheet(args.reference, _secs(args.ref_start), args.mine, _secs(args.mine_start),
                            args.seconds, args.out, args.count, background=args.background)
    print(f"wrote {args.out}: reference on top, yours below")


def cmd_undo(args) -> None:
    store = _store(args)
    print(f"back to v{store.undo()}\n" + _summary(store.load()))


def cmd_goto(args) -> None:
    store = _store(args)
    print(f"now at v{store.goto(args.version)}\n" + _summary(store.load()))


def cmd_log(args) -> None:
    for r in _store(args).log():
        print(f"{'*' if r['head'] else ' '} v{r['version']:<4} {r['time']}  {r['message']}")


def cmd_build(args) -> None:
    from .resolve_builder import build_timeline, connect
    store = _store(args); edit = store.load()
    name = args.name or f"{store.project} v{store.head()}"
    mixed = None
    if edit.sounds:
        from . import sfx
        mixed = [(kind, str(path.resolve()), count) for kind, path, count in
                 sfx.stems(edit, Path(".stylebrain") / "renders", f"{store.project}-v{store.head()}-sfx")]
    if edit.music:
        from . import export, music
        renders = Path(".stylebrain") / "renders"
        try:
            key = export.voice(edit, renders / f"{store.project}-v{store.head()}-voice.wav")
        except EditError as e:
            key = None
            print(f"note: the music is not lowered under the voice ({e})")
        bed = music.bed(edit, renders / f"{store.project}-v{store.head()}-music.wav", voice=key)
        mixed = (mixed or []) + [("music", str(bed.resolve()), 1)]
    from . import resolve_notes as notes
    _health_guard()
    resolve = connect(store.project)
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is not None:
        last, changed = notes.hand_changes(project, store)
        if changed:
            print(f"warning: {last!r} was changed by hand in Resolve since it was built:")
            for line in changed:
                print(f"  {line}")
            print("  The new timeline is built from the edit list and will NOT have these changes.")
            print(f"  {last!r} is left as it is. Colour grades, effects and keyframes cannot be read, so check those by eye.")
    report = build_timeline(resolve, edit, name, sound_mix=mixed)
    if report.ok and project is not None and project.GetCurrentTimeline() is not None:
        notes.remember_build(store, project.GetCurrentTimeline(), store.head())
    print(report.text())
    cut_reps = _rep_problems(edit)
    _placement_lines(edit)
    if not report.ok or cut_reps:
        sys.exit(1)


def _placement_lines(edit: EditList, platform: str = "all") -> None:
    """On a vertical edit, print overlays that land under the apps' buttons or on each other (advice, never a failure)."""
    from . import placement
    w, h = _wh(None, edit)
    if h <= w or not edit.overlays:
        return
    rep = placement.check(edit, platform)
    if rep.problems or rep.notes:
        print("placement (where the apps draw their buttons; `stylebrain placement` shows the template):")
        print(rep.text())


def cmd_placement(args) -> None:
    from . import placement
    print(placement.describe(args.platform))


def cmd_placement_guide(args) -> None:
    from . import placement
    w, h = _wh(args.size)
    out = placement.guide(args.out, args.platform, w, h)
    print(f"wrote {out}: red is always covered by the app, orange sometimes; cyan boxes are the slots. "
          "Put it on the top video track in Resolve and switch that track off before export.")


def cmd_placement_check(args) -> None:
    from . import placement
    edit = _store(args).load()
    rep = placement.check(edit, args.platform)
    print(rep.text())
    for name, box in rep.boxes.items():
        print(f"  {name}: {box[1] * 100:.0f} to {box[3] * 100:.0f}% down, {box[0] * 100:.0f} to {box[2] * 100:.0f}% across")
    if rep.problems:
        sys.exit(1)


def _wh(size: str | None, edit: EditList | None = None) -> tuple[int, int]:
    """The asked size, else the edit's format, else the house rule for frame, else 1080x1920."""
    from .formats import size_for
    return size_for(edit, size)


def _anim_size(args) -> tuple[int, int]:
    """The frame an animation is rendered at: what was asked, else the current edit's format, else the
    house rule for frame, else 1080x1920. On the first real run a caption came out 1920x1080 for a reel."""
    if args.width and args.height:
        return args.width, args.height
    edit = None
    name = getattr(args, "project", None) or current_project()
    if name:
        try:
            edit = Store(name).load()
        except (EditError, OSError):
            edit = None
    w, h = _wh(None, edit)
    return args.width or w, args.height or h


def _rep_problems(edit: EditList) -> list[str]:
    """Print every place the edit cuts into a measured rep, as problems. A lift must be shown whole."""
    from . import reps
    problems, _, by_eye = reps.check(edit)
    for line in problems:
        print(f"  problem: {line}")
    for line in by_eye:
        print(f"  check by eye (the rep times for this clip were marked unsure): {line}")
    if problems:
        print("  A lift has to be shown whole. Move the cut (`rep-check` lists the times), then build again.")
    return problems


def cmd_remix(args) -> None:
    from . import remix
    songs = sorted(str(p) for p in Path(args.songs).glob("*.mp3")) if args.songs else []
    if args.mode == "restyle":
        from . import restyle
        if not args.map:
            raise EditError("restyle needs the reel's video map (--map; `stylebrain video-map` makes one)")
        res = restyle.run(args.video, args.words, args.out, args.map, songs, args.versions, args.name,
                          args.plan_only, zoom_cap=args.zoom_cap)
        print(restyle.summary(res))
        return
    hooks = None
    if args.hooks:
        raw = json.loads(Path(args.hooks).read_text())
        hooks = [h if isinstance(h, dict) else {"line": h} for h in raw]
    res = remix.run(args.video, args.words, args.out, args.name, args.map, args.intent, songs, hooks, args.versions,
                    args.plan_only, footage_index=args.footage)
    print(remix.summary(res))


def cmd_video_map(args) -> None:
    from . import videomap
    m = videomap.build(args.video, words=args.words, people=not args.no_people, reps=not args.no_reps)
    out = args.out or str(Path(".stylebrain") / "maps" / (Path(args.video).stem + ".json"))
    videomap.save(m, out)
    print(json.dumps(m, indent=1) if args.json else videomap.summary(m))
    print(f"saved to {out}")


def cmd_reps(args) -> None:
    from . import reps
    box = None
    if args.box:
        try:
            box = tuple(float(x) for x in args.box.split(","))
        except ValueError:
            box = ()
        if len(box) != 4:
            raise EditError("--box is x0,y0,x1,y1 as shares of the frame, such as 0.2,0.25,0.95,0.5")
    between = tuple(args.between) if args.between else None
    method = args.method
    if method == "auto":
        try:
            import mediapipe  # noqa: F401
            method = "flow" if box else "pose"
        except ImportError:
            method = "flow"
    if method == "pose":
        from . import lifts
        result = lifts.measure(args.video, between, args.lift)
        # Tested on public clips (data/pose-research/RESULTS.md) the body reads which lift it is better than
        # it counts reps; the bar's movement was right on his side-on bench sets. In auto, when the body is
        # unsure or the lift is a bench, the bar's movement is read too and its reps are used if it is sure.
        if args.method == "auto" and (result["unsure"] or not result["reps"] or result.get("lift") == "bench"):
            flow = reps.measure(args.video, between, box)
            if flow["reps"] and not flow["unsure"]:
                print(f"Reps from the bar's movement; the lift ({result.get('lift') or 'unknown'}) from the body.")
                flow.update({k: result[k] for k in ("lift", "told_from") if k in result})
                result, method = flow, "flow"
            elif not result["reps"]:
                print("The body method found no rep; trying the bar's movement instead.")
                result, method = flow, "flow"
    else:
        result = reps.measure(args.video, between, box)
    saved = reps.save(result)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(reps.text(result))
        if method == "pose":
            from . import lifts
            print("\n".join(lifts.describe(result)))
        print(f"saved to {saved}")
    found = [reps.Rep(**r) for r in result["reps"]]
    if found and args.sheet:
        print(f"check sheet (start, far point, end of each rep): {reps.sheet(args.video, found, args.sheet)}")


def cmd_poses(args) -> None:
    from . import bodypose, posing
    track = bodypose.load(args.video, keep=args.person)
    result = posing.read_poses(track)
    out = Path(".stylebrain") / "poses" / (Path(args.video).name + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(posing.text(result))
        print(f"saved to {out}")
    if args.sheet and result["poses"]:
        print(f"check sheet (the frame at each pose hit): {posing.sheet(args.video, result['poses'], args.sheet)}")


def cmd_rep_trim(args) -> None:
    """End pieces just after the lockout of their last rep, so the re-rack and dead air are gone."""
    from . import reps
    store = _store(args); edit = store.load()
    spare = [s for s in reps.idle(edit, tail=args.tail) if args.piece in (None, s[0])]
    if not spare:
        print("Nothing to trim: no measured piece runs on after its last rep"
              + (f" (piece {args.piece})" if args.piece else "") + ".")
        return
    for _, _, _, line in spare:
        print(f"  trimmed: {line}")
    after = edit.remove_ranges([(a, b) for _, a, b, _ in spare])
    if reps.check(after)[0]:
        raise EditError("that trim would cut into a rep; nothing was changed")
    _save(store, edit, after, f"end {len(spare)} piece(s) at lockout")


def cmd_cut_motion(args) -> None:
    from . import cutflow
    edit = _store(args).load()
    print(cutflow.text(cutflow.motion_at_cuts(edit), edit.fps))


def cmd_match_find(args) -> None:
    from . import cutflow
    found = cutflow.frame_matches(args.a, args.b, args.step, args.top)
    if not found:
        print("no frames read from one of the clips")
        return
    print("Frame match cuts, best first (cut out of A at its time, into B at its time):")
    for m in found:
        print(f"  A {m.a:6.2f}s  ->  B {m.b:6.2f}s   match {m.score:.2f}  ({m.over:+.2f} over these clips' usual)")
    if found[0].score < cutflow.MATCH_WEAK:
        print(f"These two clips have no strong frame match (best under {cutflow.MATCH_WEAK}); a match cut would read "
              "as a jump cut. Check the sheet by eye either way.")
    elif found[0].over < cutflow.MATCH_OVER:
        print(f"The best match is barely above how alike any two moments of these clips are (under +{cutflow.MATCH_OVER}):"
              " they share a layout (same room, bars or burned-in text), so the cut may not read as a match. "
              "Check the sheet by eye.")
    if args.sheet:
        print(f"wrote {cutflow.match_sheet(args.a, args.b, found, args.sheet)} (A, B, and both laid over each other)")


def cmd_rep_check(args) -> None:
    from . import reps
    edit = _store(args).load()
    problems, unmeasured, by_eye = reps.check(edit)
    for line in problems:
        print(f"problem: {line}")
    for line in by_eye:
        print(f"check by eye (the rep times for this clip were marked unsure): {line}")
    for source in unmeasured:
        print(f"not measured: {source} (run `stylebrain reps {source}` if it shows a lift)")
    spare = reps.idle(edit)
    for _, _, _, line in spare:
        print(f"dead air: {line}")
    if spare:
        print("`stylebrain rep-trim` ends those pieces just after lockout (add --piece N for one).")
    if not problems:
        print("No measured rep is cut into." if len(unmeasured) < len({s.source for s in edit.segments})
              else "Nothing to check yet: no clip in this edit has had its reps measured.")
    else:
        sys.exit(1)


def _keep_markers(resolve) -> None:
    """Write every timeline's markers to disk each time Resolve is read, and point at his new ones elsewhere."""
    from . import resolve_notes as notes
    try:
        kept = notes.save_markers(resolve)
    except Exception as e:      # keeping a copy must never stop the edit, but a failure is said
        print(f"warning: his markers could not be saved to disk ({e})")
        return
    project = resolve.GetProjectManager().GetCurrentProject()
    now = project.GetCurrentTimeline().GetName() if project.GetCurrentTimeline() is not None else None
    for name, marks in kept["new"].items():
        if name != now:
            print(f"note: {len(marks)} new marker(s) of his are on ANOTHER timeline, {name!r}: read them with "
                  f"`stylebrain markers --everywhere` before building")


def cmd_markers_saved(args) -> None:
    """His markers as last saved to disk: for getting them back without asking him to place them again."""
    from . import resolve_notes as notes
    found = notes.saved_markers(args.resolve_project, back=args.back)
    if found is None:
        raise EditError("no markers have been saved to disk" + (f" for {args.resolve_project!r}" if args.resolve_project else ""))
    print(json.dumps(found, indent=2) if args.json else notes.markers_text(found))


def cmd_edit_lock(args) -> None:
    from . import machine
    if args.action == "take":
        if not args.name:
            raise EditError("name the edit: `stylebrain edit-lock take NAME --resolve \"Resolve project\"`")
        _, said = machine.take(args.name, args.resolve or "", args.note or "")
        print(said)
    elif args.action == "release":
        if not args.name:
            raise EditError("name the edit that lets go: `stylebrain edit-lock release NAME`")
        print(machine.release(args.name, args.his_ok or ""))
        from . import gc
        said = gc.after_release(args.name)
        if said:
            print(said)
    else:
        print(machine.lock_text())


def cmd_gc(args) -> None:
    """The garbage man: one-use files left by finished jobs, listed, and deleted only with --yes."""
    from . import gc
    s = gc.load()
    if args.hold or args.finish or args.unhold or args.auto is not None:
        for name in args.hold or []:
            s.hold = sorted(set(s.hold) | {name})
        for name in args.unhold or []:
            s.hold = [h for h in s.hold if h != name]
        for name in args.finish or []:
            s.finished = sorted(set(s.finished) | {name})
        if args.auto is not None:
            s.auto = args.auto == "on"
        gc.save(s)
        print(f"saved: auto {'on' if s.auto else 'off'}, on hold {s.hold or 'none'}, finished {s.finished or 'none'}")
        return
    if args.rules:
        print(gc.__doc__)
        return
    report = gc.sweep(s, only=args.reel)
    found = gc.garbage(report)
    if args.json:
        print(json.dumps({"garbage": [v.__dict__ for v in found], "skipped": report["skipped"]}, indent=1))
        return
    for name, why in report["skipped"].items():
        print(f"  {name}: left alone ({why})")
    by: dict = {}
    for v in found:
        key = next((n for n in report["reels"] if f"/{n}/" in v.path), "caches and old staged layers")
        by.setdefault(key, {}).setdefault(v.rule, [0, 0])
        by[key][v.rule][0] += 1
        by[key][v.rule][1] += v.size
    for name, rules in by.items():
        done = report["reels"].get(name, {}).get("finished")
        print(f"{name}{' (finished)' if done else ''}:")
        for rule, (n, size) in sorted(rules.items(), key=lambda r: -r[1][1]):
            print(f"  {n:5d} files {_gb(size):>9}  {rule}")
    total = sum(v.size for v in found)
    if not found:
        print("nothing to throw out")
        return
    if args.yes:
        freed = gc.delete(found, s.roots)
        print(f"deleted {len(found)} files, {_gb(freed)} freed; each is listed in {gc.log_path()}. "
              f"{gc.free_disk():.0f} GB free now")
    else:
        print(f"{len(found)} files, {_gb(total)} can go. Nothing was deleted: show him this list, and run again with --yes only on his yes "
              "(`gc --rules` prints what is kept and why)")


def cmd_resolve_open(args) -> None:
    """Switch Resolve's project: only for the edit that holds the machine, his markers and the project saved first."""
    from . import machine
    from . import resolve_notes as notes
    from .resolve_builder import connect
    lock = machine.require(args.edit)
    _health_guard(args)
    for line in notes.open_project(connect(lock=False), args.name, create=args.create):
        print(line)
    if lock:
        machine.bind_project(args.name)


def cmd_preshow(args) -> None:
    """The review before he sees anything; exit 1 unless every check passed."""
    from . import preshow
    if args.status:
        ok, why = preshow.receipt_ok(args.video)
        print(("may be shown: " if ok else "DO NOT SHOW HIM: ") + why)
        if not ok:
            sys.exit(1)
        return
    frame = None if args.frame == "any" else tuple(int(x) for x in args.frame.lower().split("x"))
    report = preshow.review(args.video, kind=args.kind, source=args.source, voice=args.voice, overlays=args.overlays,
                            no_overlays=args.no_overlays, reviewer=args.reviewer or "", same_light=args.same_light,
                            frame=frame, max_pause=args.max_pause, no_grade=args.no_grade)
    print(json.dumps(report, indent=2) if args.json else preshow.text(report))
    if not report["passed"]:
        sys.exit(1)


def cmd_machine(args) -> None:
    from . import machine
    print(machine.lock_text())
    print(machine.memory_text())


def cmd_workers(args) -> None:
    from . import machine
    print(machine.workers(args.per_worker_mb, args.ask))


def cmd_run_capped(args) -> None:
    from . import machine
    cmd = [c for c in args.cmd if c != "--"] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd:
        raise EditError("give the command after --, for example: stylebrain run-capped --edit NAME -- python render.py")
    code = machine.run_capped(cmd, args.edit, args.max_gb)
    if code:
        sys.exit(code)


def _resolve_timeline(store, edit):
    """The current Resolve timeline, with a warning line when it is not the latest build of this edit."""
    from . import resolve_notes as notes
    from .resolve_builder import connect
    _health_guard()
    resolve = connect(store.project)
    _keep_markers(resolve)
    _, timeline = notes.current(resolve)
    name = timeline.GetName()
    warn = ""
    if not name.startswith(f"{store.project} v{store.head()}"):
        warn = (f"note: the open timeline is {name!r}, not a build of version {store.head()} of this edit, "
                "so its times may not match the edit; build first to be sure")
    return timeline, warn


def cmd_resolve_api(args) -> None:
    from .resolve_builder import api_check, api_check_text, connect
    found = api_check(connect(lock=False))
    print(json.dumps(found, indent=2) if args.json else api_check_text(found))


def cmd_markers(args) -> None:
    from . import resolve_notes as notes
    store = _store(args); edit = store.load()
    if args.everywhere:
        from .resolve_builder import connect
        _health_guard()
        print(notes.markers_text(notes.save_markers(connect(store.project))))
        return
    timeline, warn = _resolve_timeline(store, edit)
    if args.clear:
        print(f"removed {notes.clear_notes(timeline)} review marker(s); his own markers were not touched")
        return
    head = notes.playhead(timeline, edit.fps)
    marks = [m for m in notes.read_markers(timeline, edit.fps) if args.all or not m["ours"]]
    if args.json:
        print(json.dumps({"timeline": timeline.GetName(), "playhead": head, "markers": marks, "warning": warn}, indent=2))
        return
    if warn:
        print(warn)
    print("playhead: " + ("unknown" if head is None else f"{format_time(head, edit.fps)}"
                          + ("  (past the end of the edit)" if head >= edit.duration else "")))
    if not marks:
        print("no markers on the timeline")
    for m in marks:
        length = f" for {format_time(m['frames'], edit.fps)}" if m["frames"] > 1 else ""
        text = " ".join(x for x in (m["name"], m["note"]) if x and not x.startswith("Marker "))
        print(f"  {format_time(m['frame'], edit.fps):>10}{length}  {m['colour']:<8} {text}")


# ---- the staged build: one Resolve timeline per stage of a talking reel (stages.py) ----

def _health_guard(args=None) -> None:
    """Ask Resolve if it is answering before any call that could hang; says what it fixed."""
    from . import resolve_health as health
    found = health.guard(getattr(args, "timeout", None) or health.TIMEOUT)
    for line in found.get("fixed", []):
        print(f"note: {line}")


def cmd_resolve_health(args) -> None:
    from . import resolve_health as health
    found = health.check(args.timeout, fix=args.fix)
    print(json.dumps(found, indent=2) if args.json else health.text(found))
    if found.get("state") != "ok":
        sys.exit(1)


def cmd_stage_takes(args) -> None:
    from . import resolve_health as health
    from . import stages
    if args.plan:
        plan = stages.read_plan(args.plan)
        name = args.name or plan["name"]
        args.name = name
        store = Store(name)
        fps = args.fps or plan["fps"] or (store.load().fps if store.exists() else None)
        if not fps:
            from .media import probe
            fps = probe(plan["lines"][0]["source"])[0]
        edit = stages.edit_from_plan(plan, float(fps), jcut=args.jcut, jump=args.jump, merge=args.merge)
        version = store.commit(edit, f"raw takes from {Path(args.plan).name}: {len(plan['lines'])} lines")
        set_current_project(name)
        print(f"v{version}: raw takes from {Path(args.plan).name}: {len(plan['lines'])} lines in "
              f"{len(edit.segments)} clips, {format_time(edit.duration, edit.fps)} long")
    else:                       # the project `stylebrain takes ... --new NAME` made, with its line marks
        if args.name:
            args.project = args.name
        store = _store(args); edit = store.load()
        marks = Path(store.dir) / "lines.json"
        if not marks.exists():
            raise EditError(f"{store.project!r} has no line marks ({marks}); make the cut with `stylebrain takes "
                            "CLIPS --picks FILE --new NAME`, or give a takes plan")
        plan = {"lines": stages.lines_from_marks(edit, json.loads(marks.read_text())), "unmatched": []}
        print(f"{store.project} v{store.head()}: {len(plan['lines'])} lines in {len(edit.segments)} clips, "
              f"{format_time(edit.duration, edit.fps)} long")
    stages.save_lines(store, plan)
    for missing in plan["unmatched"]:
        print(f"  no clean take: {missing if isinstance(missing, str) else json.dumps(missing)}")
    words = None
    if args.words:
        words = {str(k): v for k, v in json.loads(Path(args.words).read_text()).items()}
    checks, said = stages.peer_checks(edit, words)
    for at, kind, why in checks:
        print(f"  check {format_time(round(at * edit.fps), edit.fps)}  {kind}: {why}")
    for line in said:
        print(f"  note: {line}")
    if args.no_build:
        print("not built in Resolve (--no-build); run `stylebrain stage-takes` again without it, or `stylebrain build`")
        return
    from .resolve_builder import connect
    _health_guard(args)
    with health.watchdog(args.work_timeout, "the raw takes build"):
        report = stages.build_takes(connect(store.project), store, edit, plan["lines"], args.timeline, checks)
    print(report.text())
    if not report.ok:
        sys.exit(1)


def cmd_stage_layer(args) -> None:
    from . import stages
    store = _store(args); edit = store.load()
    if args.remove:
        if not args.file:
            raise EditError("say which layer to take off: stage-layer TRACK NAME --remove")
        print("\n".join(stages.remove_layer(store, args.track, args.file)))
        return
    if not args.file:
        raise EditError("give the layer's file: stage-layer TRACK FILE")
    if args.line and args.at:
        raise EditError("give --line or --at, not both")
    at = parse_time(args.at, edit.fps) if args.at else None
    src_in = parse_time(args.start, edit.fps) if args.start else 0
    frames = parse_time(args.length, edit.fps) if args.length else None
    layer, said = stages.add_layer(store, args.track, args.file, edit.fps, name=args.layer_name, at=at, line=args.line,
                                   src_in=src_in, frames=frames)
    print("\n".join(said))
    if layer["track"] == "michael" and not args.no_scan:
        for line in stages.matte_check(stages.stage_dir(store) / layer["file"]):
            print(f"  {line}")


def cmd_stage_build(args) -> None:
    from . import resolve_health as health
    from . import stages
    store = _store(args); edit = store.load()
    stage = stages.STAGES.get(str(args.stage).lower())
    if stage is None:
        raise EditError("say which stage: 2 (background and cut-out) or 3 (graphics and captions)")
    from .resolve_builder import connect
    _health_guard(args)
    with health.watchdog(args.work_timeout, f"the stage {stage} build"):
        report = stages.build_stage(connect(store.project), store, edit, stage, args.name, args.version)
    print(report.text())
    cut_reps = _rep_problems(edit)
    if not report.ok or cut_reps:
        sys.exit(1)


def cmd_stage_status(args) -> None:
    from . import stages
    store = _store(args); edit = store.load()
    print(f"{store.project}: cut v{store.head()}, {format_time(edit.duration, edit.fps)}, "
          f"{len(stages.load_lines(store))} lines")
    for name, row in stages.built(store).items():
        print(f"  stage {row['stage']} timeline {name!r} (cut v{row['edit']}"
              + (f", layers v{row['version']}" if row.get("version") else "") + f", {row['time']})")
    print(stages.status(store, edit.fps))


def cmd_stage_fixes(args) -> None:
    from . import resolve_notes as notes
    from . import stages
    from .resolve_builder import connect
    store = _store(args)
    _health_guard(args)
    resolve = connect(store.project)
    _keep_markers(resolve)
    project, timeline = notes.current(resolve)
    if args.timeline:
        timeline = notes.find_timeline(project, args.timeline)
        if timeline is None:
            raise EditError(f"there is no timeline named {args.timeline!r} in the open project")
    name = timeline.GetName()
    row = stages.built(store).get(name)
    edit = store.load(row["edit"]) if row else store.load()
    fixes = stages.read_fixes(timeline, edit, stages.load_lines(store))
    path = stages.save_fixes(store, name, fixes)
    if args.json:
        print(json.dumps({"timeline": name, "known": bool(row), "fixes": fixes}, indent=2))
        return
    if not row:
        print(f"note: {name!r} is not a stage timeline of {store.project!r}, so lines and source times are read "
              f"against the current cut (v{store.head()}) and may be off")
    elif row["edit"] != store.head():
        print(f"note: {name!r} was built from v{row['edit']} of the cut; the cut is now v{store.head()}. "
              "Times below are on the timeline he marked.")
    print(stages.fixes_text(fixes, name))
    print(f"saved to {path}")


def cmd_music_add(args) -> None:
    from . import music
    from .edl import Music
    store = _store(args); edit = store.load()
    song = None
    if re.fullmatch(r"s-[a-z0-9-]+", args.file) and not Path(args.file).exists():   # a song from the library
        from . import songs
        song = songs.get_song(args.file)
        path = songs.get(args.file).resolve()
        if args.start == 0.0 and song["starts"].get("start"):
            args.start = song["starts"]["start"]
    else:
        path = Path(args.file).resolve()
    info = music.analyse(path)
    new = edit.set_music(Music(str(path), args.start, args.gain, not args.no_duck))
    if song:
        songs.used(song["id"])
        if song["use"] == "in_app":
            print(f"  note: {song['id']} is marked to be added in the app when posting, not mixed into the file")
    _save(store, edit, new, f"music: {path.name} from {args.start:g}s at {args.gain:g} dB")
    pulse = "a clear pulse" if info["clear"] >= 0.5 else "no clear pulse, so beat times are a rough guide"
    print(f"  {info['bpm']:g} beats a minute, {pulse}; {len(music.timeline_beats(new, info['beats']))} beats fall in the edit")


def _span(text, kind=float):
    lo, _, hi = text.partition("-")
    return kind(lo), kind(hi or lo)


def _song_fields(args) -> dict:
    return {"artist": args.artist or "", "tags": args.tags or [], "looks": args.looks or [], "energy": args.energy,
            "use": args.use, "licence": args.licence, "brand_safe": args.brand_safe, "found": args.found or ""}


def cmd_song_add(args) -> None:
    from . import songs
    if args.playlist:
        added, skipped = songs.add_playlist(args.url, **_song_fields(args))
        print(f"added {len(added)} songs from the playlist" + (f"; {len(skipped)} were already in the library" if skipped else ""))
        for s in added:
            print("  " + songs.line(s))
        return
    s = songs.add(args.url, args.title, start=args.start, song_id=args.id, **_song_fields(args))
    print(f"added {songs.line(s)}\n  nothing is downloaded until an edit uses it (music-add {s['id']}) or `song-get {s['id']}`")


def cmd_song_list(args) -> None:
    from . import songs
    items = songs.pick(tag=args.tag, look=args.look, energy=_span(args.energy, int) if args.energy else None,
                       tempo=_span(args.tempo) if args.tempo else None, source=args.source, use=args.use,
                       brand_safe=args.brand_safe)
    if not items:
        print("no songs fit" if songs.load() else "the song library is empty; add a link with `stylebrain song-add URL`")
        return
    print(f"{len(items)} songs, least used first:")
    for s in items:
        print("  " + songs.line(s))


def cmd_song_get(args) -> None:
    from . import songs
    for sid in args.ids:
        path = songs.get(sid)
        s = songs.get_song(sid)
        tempo = f"{s['tempo']:g} beats a minute" if s.get("tempo") else "tempo not measured"
        print(f"{sid}: {path} ({tempo})")


def cmd_song_set(args) -> None:
    from . import songs
    starts = dict(pair.split("=", 1) for pair in args.mark or [])
    s = songs.set_fields(args.id, tags=args.tags, looks=args.looks, energy=args.energy, use=args.use,
                         licence=args.licence, brand_safe=True if args.brand_safe else None, title=args.title,
                         artist=args.artist, starts=starts or None)
    print(songs.line(s) + (f"\n  start points: {s['starts']}" if s["starts"] else ""))


def cmd_music_remove(args) -> None:
    store = _store(args); edit = store.load()
    if edit.music is None:
        raise EditError("there is no music on this edit")
    _save(store, edit, edit.set_music(None), "remove the music")


def cmd_music_beats(args) -> None:
    from . import music
    store = _store(args); edit = store.load()
    beats = music.timeline_beats(edit)
    info = music.analyse(edit.music.source)
    cuts = [start / edit.fps for start, _ in edit.pieces()][1:]
    print(f"{info['bpm']:g} beats a minute (pulse clarity {info['clear']:g}), {len(beats)} beats in the edit")
    print("beats: " + " ".join(f"{b:.2f}" for b in beats[:64]) + (" ..." if len(beats) > 64 else ""))
    for c in cuts:
        near = min(beats, key=lambda b: abs(b - c)) if beats else None
        off = "" if near is None else f"  {'on the beat' if abs(near - c) <= 1 / edit.fps else f'{c - near:+.2f}s from the beat at {near:.2f}s'}"
        print(f"  cut at {c:7.2f}s{off}")


def cmd_music_snap(args) -> None:
    from . import music
    store = _store(args); edit = store.load()
    words = None
    if args.transcript:
        from .autopilot import timeline_words
        words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
    new, lines = music.snap_cuts(edit, music.timeline_beats(edit), args.max_trim, words, args.every)
    for line in lines:
        print("  " + line)
    if new != edit:
        _save(store, edit, new, lines[-1])


def cmd_rules(args) -> None:
    from . import rules
    print(rules.text())


def cmd_rule(args) -> None:
    from . import rules
    if args.clear:
        rules.clear(args.name)
        print(f"house rule cleared: {args.name} is back to {rules._show(rules.get(args.name))}")
        return
    if args.value is None:
        raise EditError("give a value, or --clear")
    print(f"house rule saved: {args.name} {rules._show(rules.set_rule(args.name, args.value))}")


def cmd_rule_note(args) -> None:
    from . import rules
    if args.remove:
        print(f"note removed: {rules.remove_note(args.remove)}")
        return
    if not args.text:
        raise EditError("give the note in quotes, or --remove N")
    print(f"house rule saved as note {rules.add_note(args.text)}")


def cmd_split_edit(args) -> None:
    store = _store(args); edit = store.load()
    at = parse_time(args.at, edit.fps)
    n = edit.cut_near(at)
    cut = edit.pieces()[n][0]
    kind = args.kind
    frames = 0 if kind == "straight" else max(1, round((0.25 if args.seconds is None else args.seconds) * edit.fps))
    new = edit.split_edit(at, -frames if kind == "j" else frames)
    where = format_time(cut, edit.fps)
    message = (f"straight cut at {where}" if kind == "straight" else
               f"J-cut at {where}: the next line is heard {frames} frames before the picture changes" if kind == "j" else
               f"L-cut at {where}: the last line carries on {frames} frames over the new picture")
    _save(store, edit, new, message)
    print(f"  length unchanged, {format_time(new.duration, new.fps)}")


def cmd_reframe(args) -> None:
    from . import reframe
    store = _store(args); edit = store.load()
    w, h = _wh(args.size, edit)
    if args.auto:
        new, lines = reframe.plan(edit, w, h)
        print("\n".join(lines))
        message = "reframe to follow the subject"
    else:
        if args.x is None and args.y is None and args.zoom is None:
            raise EditError("say --auto, or give --x, --y or --zoom")
        t0 = parse_time(args.start, edit.fps) if args.start else 0
        t1 = parse_time(args.end, edit.fps) if args.end else edit.duration
        new = edit.reframe(t0, t1, args.x, args.y, args.zoom)
        parts = [f"{k} {v:g}" for k, v in (("x", args.x), ("y", args.y), ("zoom", args.zoom)) if v is not None]
        message = f"frame {format_time(t0, edit.fps)} to {format_time(t1, edit.fps)}: " + ", ".join(parts)
        if (args.zoom or 1) > 1 and args.y is None and all(s.y == 0.5 for s in new.segments if s.zoom == args.zoom):
            print("  note: the punch-in closes in on the middle of the picture; add --y 0.4 or lower if it crops his head")
    _save(store, edit, new, message)
    if not args.no_preview:
        sheet = Path(".stylebrain") / "renders" / f"{store.project}-v{store.head()}-framing.jpg"
        try:
            print(f"  frames to look at: {reframe.preview(new, sheet, w, h)}")
        except EditError as e:
            print(f"  note: no preview ({e})")


def cmd_speed(args) -> None:
    from . import speed
    store = _store(args); edit = store.load()
    t0, t1 = parse_time(args.start, edit.fps), parse_time(args.end, edit.fps)
    new, lines = speed.apply(edit, t0, t1, args.speed, store.dir / "speed", ramp=args.ramp, ramp_out=args.ramp_out,
                             smooth=args.smooth, sound=args.sound)
    how = f"{args.speed:g}x" + (f" with {args.ramp:g}s ramps" if args.ramp and args.ramp_out is None else "")
    if args.ramp_out is not None:
        how += f" with a {args.ramp:g}s ramp in and {args.ramp_out:g}s out"
    _save(store, edit, new, f"speed {format_time(t0, edit.fps)} to {format_time(t1, edit.fps)}: {how}")
    print("\n".join(lines))


def cmd_pixelate(args) -> None:
    from .bake import pixelate
    out = pixelate(args.clip, args.out, _secs(args.start) if args.start else None,
                   _secs(args.end) if args.end else None, args.block, args.colours)
    print(f"wrote {out}; put it in with `broll` or `replace`, or use `transition --kind pixel` on a cut")


def cmd_shake(args) -> None:
    from .bake import shake
    out = shake(args.clip, args.out, _secs(args.at), args.duration, args.amount)
    print(f"wrote {out}; put it in with `broll` or `replace` (pair it with a thud on the same frame)")


def cmd_brightness(args) -> None:
    from .bake import brightness
    levels = json.loads(args.levels)
    out = brightness(args.clip, args.out, levels, _secs(args.at), args.base, args.strength)
    print(f"wrote {out}; put it in with `broll` or `replace`, and place `brightness_slider` with the same "
          f"--set levels at the same moment so the slider and the picture move together")


def cmd_fisheye(args) -> None:
    from .bake import fisheye
    out = fisheye(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.strength)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_blackout(args) -> None:
    from .bake import blackout
    out = blackout(args.clip, args.out, _secs(args.at), args.hold, args.blinks)
    print(f"wrote {out}; put it in with `broll` or `replace` (put a hit or the drop where the picture comes back)")


def cmd_light_rays(args) -> None:
    from .bake import light_rays
    out = light_rays(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.x, args.y,
                     args.strength, args.threshold)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_screen_overlay(args) -> None:
    from .bake import screen_overlay
    crop = [float(v) for v in args.crop.split(",")] if args.crop else None
    if crop is not None and len(crop) != 4:
        raise SystemExit("--crop is x,y,w,h as shares of the recording")
    out = screen_overlay(args.clip, args.rec, args.out, _secs(args.at), args.rec_start, args.length, crop, args.x,
                         args.y, args.width, args.mode, rec_audio=args.rec_audio)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_dream(args) -> None:
    from .bake import dream
    out = dream(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.strength,
                warm=args.warm)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_muffle(args) -> None:
    from .bake import muffle
    out = muffle(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.cutoff,
                 args.ring, vignette=args.vignette)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_horror(args) -> None:
    from .bake import horror
    out = horror(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.strength,
                 args.flicker)
    print(f"wrote {out}; put it in with `broll` or `replace` (pair it with a horror sting)")


def cmd_shutter(args) -> None:
    from .bake import shutter
    out = shutter(args.clip, args.out, args.fps, args.angle, args.smooth)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_rolling_shutter(args) -> None:
    from .bake import rolling_shutter
    hits = [_secs(x) for x in args.hits.split(",")] if args.hits else None
    out = rolling_shutter(args.clip, args.out, hits, _secs(args.start), _secs(args.end) if args.end else None,
                          args.amount, args.decay, args.waves, rgb=args.rgb)
    print(f"wrote {out}; put it in with `broll` or `replace` (pair each hit with an impact sound)")


def cmd_invert(args) -> None:
    from .bake import invert
    hits = [_secs(x) for x in args.hits.split(",")] if args.hits else None
    out = invert(args.clip, args.out, hits, _secs(args.start), _secs(args.end) if args.end else None,
                 args.target, args.hold)
    print(f"wrote {out}; put it in with `broll` or `replace` (a hit or a bass note on each flash)")


def cmd_anamorphic(args) -> None:
    from .bake import anamorphic
    out = anamorphic(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.flare,
                     args.threshold, args.tint, args.length)
    print(f"wrote {out}; put it in with `broll` or `replace` (add 2.39 bars with the letterbox template)")


def cmd_rack_focus(args) -> None:
    from .bake import rack_focus
    out = rack_focus(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.to,
                     args.pull, args.blur)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_dolly_zoom(args) -> None:
    from .bake import dolly_zoom
    out = dolly_zoom(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.way,
                     args.amount)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_parallax(args) -> None:
    from .bake import parallax
    out = parallax(args.photo, args.out, args.duration, args.way, args.push, args.drift)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_silhouette(args) -> None:
    from .bake import silhouette
    out = silhouette(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.fade,
                     args.amount, args.rim)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_camera_float(args) -> None:
    from .bake import camera_float
    out = camera_float(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.amount,
                       args.roll, args.speed)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_slow_push(args) -> None:
    from .bake import slow_push
    out = slow_push(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.rate,
                    args.way, args.x, args.y)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_tilt_shift(args) -> None:
    from .bake import tilt_shift
    out = tilt_shift(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.focus,
                     args.band, args.blur, args.fall)
    print(f"wrote {out}; put it in with `broll` or `replace` (speed it up with `speed` for the full miniature look)")


def cmd_pop_out(args) -> None:
    from .bake import pop_out
    out = pop_out(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.zoom, args.dx,
                  args.dy, args.angle, args.shadow, args.outline)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_clone(args) -> None:
    from .bake import clone
    out = clone(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.copies,
                args.spacing, args.delay)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_mirror(args) -> None:
    from .bake import mirror
    out = mirror(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None, args.keep)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_radial_hit(args) -> None:
    from .bake import radial_hit
    try:
        centre = tuple(float(v) for v in args.centre.split(","))
        assert len(centre) == 2
    except (ValueError, AssertionError):
        raise EditError("--centre is x,y as shares of the frame, e.g. 0.5,0.4") from None
    out = radial_hit(args.clip, args.out, [_secs(a) for a in args.at.split(",")], args.length, args.strength,
                     centre)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_story_bank(args) -> None:
    from . import storybank as sb
    bank = sb.load()
    if args.story_command == "add":
        e = sb.add(bank, args.text, args.lesson, args.pillar)
        print(f"{e['id']}: {e['text']}" + (f" (lesson {e['lessons'][0]})" if e["lessons"] else "")
              + f"; saved in {sb.save(bank)}")
    elif args.story_command == "lesson":
        les = sb.add_lesson(bank, args.text)
        print(f"{les['id']}: {les['text']}; saved in {sb.save(bank)}")
    elif args.story_command == "use":
        sb.mark_used(bank, args.ids)
        sb.save(bank)
        print(f"marked used: {', '.join(args.ids)}")
    elif args.story_command == "ideas":
        made = sb.ideas(bank, args.count)
        text = json.dumps(made, indent=2, ensure_ascii=False)
        if args.out:
            Path(args.out).write_text(text + "\n")
            print(f"wrote {len(made)} ideas to {args.out}; add them with `stylebrain idea-import {args.out} "
                  "--source story-bank`, then `story-bank use ID` for the experiences you film")
        else:
            print(text)
    else:
        print(sb.list_text(bank))


def cmd_flicker(args) -> None:
    from .bake import flicker_silhouette
    out = flicker_silhouette(args.clip, args.out, _secs(args.start), _secs(args.end) if args.end else None,
                             args.rate, args.room, args.colour)
    print(f"wrote {out}; put it in with `broll` or `replace`")


def cmd_strip_collage(args) -> None:
    from .bake import strip_collage
    out = strip_collage(args.clips, args.out, args.duration, args.strips, args.tail)
    print(f"wrote {out}; open with it via `broll` or `replace` (a whoosh as the strips land, another on the bands)")


def cmd_ghost_stack(args) -> None:
    from .bake import ghost_stack
    out = ghost_stack(args.clip, args.out, args.start, args.end, others=args.other, offset=args.offset,
                      band=args.band, fade=args.fade, colour=args.colour)
    print(f"wrote {out}; put it in with `broll` or `replace` (a riser under the fade-in, a hit on the cut out)")


def cmd_bounce(args) -> None:
    from .bake import bounce
    out = bounce(args.clip, args.out, _secs(args.at), args.amount, args.duration)
    print(f"wrote {out}; put it in with `broll` or `replace` (pair it with a hit on the same frame)")


def cmd_transition(args) -> None:
    from . import transitions
    store = _store(args); edit = store.load()
    at = parse_time(args.at, edit.fps)
    way = args.direction or ("left" if args.left else "right")
    whip = {"axis": "y" if way in ("up", "down") else None, "distance": args.distance, "smear": args.smear}
    new, lines = transitions.apply(edit, at, args.kind, store.dir / "transitions", frames=args.frames,
                                   direction=-1 if way in ("left", "up") else 1, whip=whip)
    _save(store, edit, new, f"{args.kind} transition at {format_time(at, edit.fps)}")
    print("\n".join(lines))


def cmd_mask_glitch(args) -> None:
    from . import maskglitch
    store = _store(args); edit = store.load()
    at = parse_time(args.at, edit.fps)
    new, lines = maskglitch.apply(edit, at, store.dir / "transitions", frames=args.frames, mask=args.mask,
                                  method=args.method)
    _save(store, edit, new, f"mask glitch at {format_time(at, edit.fps)}")
    print("\n".join(lines))


def cmd_cover_find(args) -> None:
    from . import transitions
    runs = transitions.cover_points(args.clip, threshold=args.threshold)
    if not runs:
        print("no blackout moment in this clip (nothing goes nearly black for two frames or more)")
        return
    for a, b in runs:
        print(f"  {a:6.2f}s to {b:6.2f}s  dark for {b - a:.2f}s: cut at {(a + b) / 2:.2f}s")
    print("A blackout cut: end the outgoing piece and start the next one on these dark frames (hand over the lens).")


def cmd_wide_clip(args) -> None:
    from . import people
    out = people.wide_clip(args.source, args.start, args.end, args.out, x=args.x, share=args.share,
                           fill=args.fill, fps=args.fps, top=args.top, bottom=args.bottom)
    print(f"wrote {out}: {args.end - args.start:.2f}s, {round(args.share * 100)}% of the width, {args.fill} fill. "
          f"Lay it over the main track with `broll {out} --at T --duration D`.")


def cmd_behind(args) -> None:
    from . import people
    out = people.behind(args.base, args.text, args.out, fps=args.fps, hollow=args.hollow)
    print(f"wrote {out}: the text layer sits behind the person. Lay it over the main track with `broll`.")


def _creature_picks(photo: str, mask_path: str | None, count: int) -> list[dict]:
    """The real creatures whose colour suits this photo best (compose.rank_creatures)."""
    import cv2
    import numpy as np
    from . import compose
    rgb = cv2.cvtColor(cv2.imread(str(photo), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    if mask_path:
        mask = cv2.resize(cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE), rgb.shape[1::-1]).astype(np.float32) / 255
    else:
        from .people import person_matte_raw
        mask = person_matte_raw(rgb)
    return compose.rank_creatures(rgb, mask, compose.creature_colours(), count)


def cmd_summon_pick(args) -> None:
    picks = _creature_picks(args.photo, args.mask, args.count)
    for i, r in enumerate(picks, 1):
        print(f"{i}. {r['name']} ({r['colour']}, {r['height_m']:g} m): {r['why']} (score {r['score']:.2f})")
    print("Use one with `summon PHOTO dex:NAME`, or `summon PHOTO auto` for the top pick.")


def cmd_summon_pose(args) -> None:
    from . import summon
    pose, rs = summon.summon_partner(args.photo, args.out, args.count, kind=args.his_pose, theme=args.theme,
                                     look=None if args.look == "none" else args.look, stage=args.stage,
                                     camera=args.camera, mask_path=args.mask, finish=args.finish,
                                     room=None if args.room == "none" else args.room if args.room == "auto"
                                     else float(args.room))
    print(f"your pose: {pose.line()}" + (f" ({'; '.join(pose.reasons)})" if pose.reasons else ""))
    for r in rs:
        print(f"wrote {r['out']}: {r['out'].rsplit('-', 2)[-2]} {r['pose']} pose, {r['relation']} you on the "
              f"{r['side']}{', mirrored' if r['flip'] else ''} (outline match {r['match']:.2f}), "
              f"{r['look'] or 'no'} look." + (f" {r['room']}." if r.get("room") else ""))
        if r.get("composition"):
            from .composition import line
            print(f"  {line(r['composition'])}")
    if len(rs) > 1:
        from .social import contact
        print(f"overview: {contact([r['out'] for r in rs], Path(args.out) / 'overview.jpg')}")
    print("Personal posts only: characters are other people's art.")


def cmd_summon_sprites(args) -> None:
    from .composition import gaze_table, sprite_sheet
    out, names = sprite_sheet(args.name, args.out)
    known = gaze_table().get(args.name, {})
    print(f"wrote {out}: {', '.join(f'{n} ({known[n]})' if n in known else n for n in names)}")
    print("Label where each one looks (camera, left, right, away) in data/creature-photos/sprite-gaze.json.")


def cmd_summon(args) -> None:
    from . import summon
    chars = list(args.character)
    if any(c == "auto" or c.startswith("auto:") for c in chars):
        n = max([int(c.split(":")[1]) for c in chars if c.startswith("auto:")] or [1])
        picks = _creature_picks(args.photo, args.mask, max(n, 12) if args.together else n)
        if args.together:
            # a group reads like a person with a pet: one big one behind and the rest small (at his feet or on
            # his shoulder), not several giants fighting for the frame
            big = [r for r in picks if r["height_m"] >= 1.5][:1]
            small = [r for r in picks if r["height_m"] <= 0.9][:max(n - 1, 1)]
            picks = (big + small)[:max(n, 2)]
        else:
            picks = picks[:n]
        print("picked by colour: " + "; ".join(f"{r['name']} ({r['why']})" for r in picks))
        chars = [c for c in chars if not (c == "auto" or c.startswith("auto:"))] + [f"dex:{r['name']}" for r in picks]
    kw = dict(mask_path=args.mask, height=args.height, side=args.side, lift=args.lift, offset=args.offset,
              detail=args.detail, pixel=args.pixel, colours=args.colours, raw=args.raw, glow=args.glow,
              glow_amount=args.glow_amount, background=args.background, block=args.block, sparks=args.sparks,
              flip=True if args.flip else None, seed=args.seed, mode=args.place, pose=args.pose,
              my_height=args.my_height, stage=args.stage, camera=args.camera, rim=args.rim)
    if args.together:
        if len(chars) < 2:
            raise EditError("--together needs two or more characters")
        kw.pop("mode")
        kw.pop("pose")
        stage = kw.pop("stage")
        rs = summon.summon_group(args.photo, chars, args.out, stage=stage if stage != "none" else "pop", **kw)
        print(f"wrote {rs[-1]['out']}: " + "; ".join(f"{r['pose']} {r['mode']} you on the {r['side']}" for r in rs))
        print("Personal posts only: characters are other people's art. Crop to a post size with `social photo`.")
        return
    many = len(chars) > 1 or args.options > 1
    results = []
    for c in chars:
        if args.options > 1:
            results += summon.summon_options(args.photo, c, args.out, args.options, **kw)
            continue
        name = c.split("/")[-1].replace("dex:", "").replace(":", "-").rsplit(".", 1)[0]
        out = Path(args.out) / f"{Path(args.photo).stem}-{name}.jpg" if many else Path(args.out)
        results.append(summon.summon(args.photo, c, str(out), **kw))
    for r in results:
        size = f", {r['height_m']:g} m tall" if r.get("height_m") else ""
        print(f"wrote {r['out']}: {r['pose']} pose{size}, {r['mode']} you on the {r['side']}"
              f"{', mirrored' if r['flip'] else ''}, glow {r['glow']}, {r['background']} background, "
              f"each pixel {r['pixel']} px.")
    if many:
        from .social import contact
        sheet = contact([r["out"] for r in results], Path(args.out) / "overview.jpg")
        print(f"overview: {sheet}")
    print("Personal posts only: characters are other people's art. Crop to a post size with `social photo`.")


def _fx_settings(pairs) -> dict:
    out = {}
    for p in pairs or []:
        if "=" not in p:
            raise EditError("--set takes key=value")
        k, v = p.split("=", 1)
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out


def cmd_fx(args) -> None:
    from . import lightfx
    steps = lightfx.steps_for(args.preset, args.effect, _fx_settings(args.set))
    out = lightfx.bake_fx(args.clip, args.out, steps, _secs(args.start), _secs(args.end) if args.end else None,
                          args.fade)
    print(f"wrote {out} ({' + '.join(s[0] for s in steps)}); put it in with `broll` or `replace`")


def cmd_fx_still(args) -> None:
    from . import lightfx
    steps = lightfx.steps_for(args.preset, args.effect, _fx_settings(args.set))
    print(f"wrote {lightfx.still_fx(args.photo, args.out, steps)}")


def cmd_fx_list(args) -> None:
    from . import lightfx
    print(lightfx.list_text())


def cmd_keyframe(args) -> None:
    from . import moves
    move = moves.load(args.preset, args.keys)
    if args.who:
        move = {**move, "who": moves.parse_who(args.who), "follow": True}
    r = moves.bake(args.clip, args.out, move, _secs(args.at), args.beats, args.next, args.stretch, args.strength)
    extra = " (re-timed: silent through the move, sound back in sync after)" if r["retimed"] else ""
    print(f"wrote {r['out']}: {r['length']:.2f} s, the move runs {r['span']:.2f} s from {_secs(args.at):g}{extra}")
    if args.fusion:
        from .media import info
        i = info(args.clip)
        f = moves.fusion(move, args.fusion, i.fps or 30, _secs(args.at), r["beats"], args.stretch, args.strength,
                         (i.width, i.height), r["path"] or None)
        print(f"wrote {f}: paste it on the clip's Fusion page in DaVinci (Ctrl+V), then wire MediaIn1 into the first "
              "Move node and the last one into MediaOut1")


def cmd_stinger(args) -> None:
    from . import stinger
    r = stinger.make(args.out, args.logo, args.text, args.style, args.dur, args.size, args.over, _secs(args.at),
                     args.bg, args.font, args.colour, args.outline, args.glow, args.y, hold_out=args.hold_out)
    where = f"over {args.over} from {_secs(args.at):g} s" if args.over else ("transparent: drop it on a track above the "
                                                                              "video in DaVinci" if not args.bg else f"on {args.bg}")
    print(f"wrote {r['out']}: {r['length']:.2f} s, {args.style} reveal, {where}")


def cmd_stinger_cut(args) -> None:
    from . import stinger
    r = stinger.stinger_cut(args.a, args.b, args.out, _secs(args.at), args.logo, args.text, args.style, args.panel,
                            args.dur, args.size, args.font, args.colour, args.outline, args.glow, args.direction)
    print(f"wrote {r['out']}: {r['length']:.2f} s, the panel covers the cut at {r['cut']:.2f} s")


def cmd_sticker(args) -> None:
    from . import stickers
    r = stickers.place(args.clip, args.image, args.out, _secs(args.at), args.dur, args.x, args.y, args.size, args.cut,
                       args.motion, args.tilt, args.border, args.colour)
    print(f"wrote {r['out']}: {r['length']:.2f} s, the sticker is on from {_secs(args.at):g} s for {args.dur:g} s ({args.motion})")


def cmd_sticker_png(args) -> None:
    from . import stickers
    print(f"wrote {stickers.make_png(args.image, args.out, args.cut, args.border, args.colour)}")


def cmd_stinger_list(args) -> None:
    from . import stinger
    print(stinger.list_text())


def cmd_keyframe_fusion(args) -> None:
    from . import moves
    move = moves.load(args.preset, args.keys)
    size = tuple(int(v) for v in args.size.split("x"))
    print(f"wrote {moves.fusion(move, args.out, args.fps, _secs(args.at), args.beats, args.stretch, args.strength, size)}: "
          "paste it on the clip's Fusion page (Ctrl+V) between MediaIn1 and MediaOut1")


def cmd_keyframe_list(args) -> None:
    from . import moves
    print(moves.list_text())


def cmd_timelapse(args) -> None:
    from . import lapse
    r = lapse.timelapse(args.clip, args.out, args.speed, args.blend)
    print(f"wrote {r['out']}: {r['length']:.2f} s at {r['speed']:g}x, silent (put music or a riser under it)")
    print(f"in Resolve: {lapse.RESOLVE['timelapse']}")


def cmd_stabilise(args) -> None:
    from . import lapse
    r = lapse.stabilise(args.clip, args.out, args.mode, args.smooth, args.max_zoom)
    more = "" if r["zoom"] >= r["wanted"] else f" (it wanted {r['wanted']:.2f}x to hide every edge; the rest are mirrored)"
    print(f"wrote {r['out']}: steadied ({args.mode}, {r['shots']} shot{'s' if r['shots'] != 1 else ''}), zoomed {r['zoom']:.2f}x{more}; camera shake per frame "
          f"{r['shake_before']:.2f} -> {r['shake_after']:.2f} (thousandths of the width)")
    print(f"in Resolve: {lapse.RESOLVE['stabilise']}")


def cmd_hyperlapse(args) -> None:
    from . import lapse
    r = lapse.hyperlapse(args.clip, args.out, args.speed, args.smooth, args.blend)
    print(f"wrote {r['out']}: {r['length']:.2f} s at {r['speed']:g}x, steadied (zoom {r['zoom']:.2f}x), silent")
    print(f"in Resolve: {lapse.RESOLVE['hyperlapse']}")


def cmd_vfx(args) -> None:
    from . import vfx
    out = vfx.bake(args.clip, args.out, args.effect, _secs(args.at), float(args.dur) if args.dur else None, args.fade,
                   _fx_settings(args.set))
    print(f"wrote {out} ({args.effect} from {_secs(args.at):g} s)")
    print(f"in Resolve: {vfx.RESOLVE[args.effect]}")


def cmd_vfx_list(args) -> None:
    import inspect

    from . import vfx
    for name, fn in vfx.EFFECTS.items():
        doc = (fn.__doc__ or "").split("\n")[0]
        sig = ", ".join(f"{k}={v.default}" for k, v in inspect.signature(fn).parameters.items() if v.default is not inspect._empty)
        print(f"{name:<11} {doc}\n{'':<11} --set {sig}")


def cmd_greenscreen(args) -> None:
    from . import vfx
    print(f"wrote {vfx.key(args.clip, args.bg, args.out, args.colour, args.tolerance, args.soft, args.shrink)}")
    print(f"in Resolve: {vfx.RESOLVE['key']}")


def cmd_voice_clean(args) -> None:
    from . import audiofx
    print(f"wrote {audiofx.voice_clean(args.clip, args.out, args.strength, args.loudness)}")
    print(f"in Resolve: {audiofx.RESOLVE['voice']}")


def cmd_gym_sound(args) -> None:
    from . import audiofx
    print(f"wrote {audiofx.ambience(args.clip, args.out, args.punch, args.room)}")
    print(f"in Resolve: {audiofx.RESOLVE['ambience']}")


def cmd_sidechain(args) -> None:
    from . import audiofx
    print(f"wrote {audiofx.sidechain(args.music, args.voice, args.out, args.depth, args.release)}")
    print(f"in Resolve: {audiofx.RESOLVE['sidechain']}")


def cmd_volume_keys(args) -> None:
    from . import audiofx
    print(f"wrote {audiofx.volume(args.clip, args.out, args.keys, _secs(args.at))}")


def cmd_music_layers(args) -> None:
    from . import audiofx
    plan = json.loads(args.plan)
    print(f"wrote {audiofx.layers(args.stems, plan, args.out, args.fade)}")


def cmd_track_pin(args) -> None:
    from . import track
    r = track.pin(args.clip, args.out, args.box, args.card, args.text, _secs(args.start), _secs(args.end) if args.end else None,
                  args.fit, args.opacity, args.colour, perspective=args.perspective)
    print(f"wrote {r['out']}: pinned for {len(r['path'])} frames")
    if args.path:
        Path(args.path).write_text(json.dumps(r["path"]))
        print(f"wrote the surface's corners per frame to {args.path}")
    print(f"in Resolve: {track.RESOLVE['pin']}")


def cmd_paint_out(args) -> None:
    from . import track
    print(f"wrote {track.remove(args.clip, args.out, args.box, _secs(args.start), _secs(args.end) if args.end else None, args.track)}")
    print(f"in Resolve: {track.RESOLVE['remove']}")


def cmd_rapid_montage(args) -> None:
    from . import montage
    beats = [float(b) for b in args.beats.split(",")] if args.beats else None
    r = montage.rapid_montage(args.clips, args.out, args.music, beats, args.frames, args.per_beat, args.slow_every,
                              args.slow, args.size, music_start=args.music_start, count=args.count,
                              zoom_out=args.zoom_out, build_up=args.build_up)
    if args.finish:
        from pathlib import Path as _P2
        from . import finisher
        raw = str(_P2(r["out"]).with_suffix(".raw.mp4"))
        _P2(r["out"]).replace(raw)
        f = finisher.finish(raw, r["out"], finisher.cuts_from_pieces(r["pieces"]), args.finish, args.finish_text,
                            args.finish_sub)
        _P2(raw).unlink(missing_ok=True)
        print(f"  {args.finish} finisher: {f['flashes']} flashes" + (f", the card in at {f['card_at']:.2f} s" if f["card_at"] is not None else ""))
    slow = sum(1 for p in r["pieces"] if p["slow"])
    print(f"wrote {r['out']}: {len(r['pieces'])} pieces in {r['length']:.2f} s" + (f", {slow} slow-motion holds" if slow else ""))


def cmd_montage_finish(args) -> None:
    from . import finisher
    cuts = finisher.detect_cuts(args.clip) if args.cuts == "auto" else [_secs(c) for c in args.cuts.split(",") if c.strip()]
    f = finisher.finish(args.clip, args.out, cuts, args.style, args.text, args.sub, _secs(args.at) if args.at else None,
                        args.flash, args.colour)
    print(f"wrote {f['out']}: {len(cuts)} cuts, {f['flashes']} flashes"
          + (f", the card in at {f['card_at']:.2f} s" if f["card_at"] is not None else ""))


def cmd_crosscut(args) -> None:
    from . import montage
    r = montage.crosscut(args.a, args.b, args.out, args.every, args.size, sound=args.sound)
    print(f"wrote {r['out']}: {r['pieces']} pieces, {r['length']:.2f} s, cutting every {args.every:g} s")


def cmd_interrupts(args) -> None:
    from . import montage, moves
    from .media import info
    i = info(args.clip)
    move = montage.interrupts_move(i.duration, args.every, _secs(args.start))
    r = moves.bake(args.clip, args.out, move, _secs(args.start))
    n = len(move["tracks"]["scale"]) - 1
    print(f"wrote {r['out']}: {n} framing changes about every {args.every:g} s")
    if args.fusion:
        print(f"wrote {moves.fusion(move, args.fusion, i.fps or 30, _secs(args.start), size=(i.width, i.height))}")


def cmd_checklist(args) -> None:
    """Michael's 150-item effects checklist (7 Dec 2026): what is built, partly built or missing, by section."""
    from pathlib import Path as _P
    data = json.loads((_P(__file__).parent / "data" / "checklist.json").read_text())
    tot = {"built": 0, "partial": 0, "missing": 0}
    for sec in data:
        c = {"built": 0, "partial": 0, "missing": 0}
        for it in sec["items"]:
            c[it["state"]] += 1
            tot[it["state"]] += 1
        print(f"{sec['section']}: {c['built']}/{len(sec['items'])} built, {c['partial']} partial, {c['missing']} missing")
        if args.detail:
            for it in sec["items"]:
                if it["state"] != "built" or args.all:
                    print(f"  {it['state']:<8} {it['name']}" + (f"  ({it['where']})" if it["where"] else ""))
    print(f"total: {tot['built']} built, {tot['partial']} partial, {tot['missing']} missing of {sum(tot.values())}")


def cmd_grade_list(args) -> None:
    from . import grades
    print(grades.list_text())


def cmd_grade_steps(args) -> None:
    from . import grades
    print(grades.step_sheet(args.name), end="")


def cmd_grade_export(args) -> None:
    from . import grades
    names = list(grades.library()) if args.name == "all" else [args.name]
    for n in names:
        p = grades.export(n)
        print(f"{n}: {p['look']} (use with `look-use {n}`), {len(p['nodes'])} node LUTs and {p['sheet']}")


def cmd_grade_apply(args) -> None:
    from . import grades
    from .resolve_builder import connect
    for line in grades.apply_in_resolve(connect(), args.name):
        print(line)


def cmd_grade_preview(args) -> None:
    from . import grades
    names = args.names.split(",") if args.names else None
    print(f"wrote {grades.preview_sheet(args.photo, args.out, names)}")


def cmd_grade_clip(args) -> None:
    from . import grades
    from .look import apply_to_file
    p = grades.export(args.name)
    print(f"wrote {apply_to_file(args.clip, p['look'], args.out)} with {args.name}")


def cmd_card(args) -> None:
    from . import people
    out = people.card_clip(args.face, args.card, args.out, y=args.y, size=args.size, dim=args.dim,
                           face_start=args.face_start, card_start=args.card_start, duration=args.duration)
    if args.marks:
        bare = Path(str(out)).with_name(Path(str(out)).stem + ".nomarks.mp4")
        Path(str(out)).replace(bare)
        people.marks_over(str(bare), args.marks, str(out))
        bare.unlink(missing_ok=True)
        print(f"wrote {out}: you full frame, dimmed, with the card over the lower middle and the marks drawn on it. "
              "`add-source` or `broll` it in.")
        return
    print(f"wrote {out}: you full frame, dimmed, with the card over the lower middle. Point at it with --marks "
          "(arrows and circles), then `add-source` or `broll` it in.")


def cmd_react(args) -> None:
    from . import people
    out = people.react_clip(args.clip, args.face, args.out, corner=args.corner, size=args.size,
                            clip_start=args.clip_start, face_start=args.face_start, duration=args.duration,
                            sound=args.sound, fps=args.fps)
    print(f"wrote {out}: the clip full frame with your face-cam {args.corner}, {args.sound} sound. "
          f"Add it with `add-source {out}` or lay it over the main track with `broll`.")


def cmd_split(args) -> None:
    from . import people
    out = people.split_clip(args.a, args.b, args.out, layout=args.layout, gap=args.gap, colour=args.colour,
                            a_start=args.a_start, b_start=args.b_start, duration=args.duration, sound=args.sound,
                            fps=args.fps, a_x=args.a_x, b_x=args.b_x)
    where = "top and bottom" if args.layout == "stack" else "side by side"
    print(f"wrote {out}: both clips {where}, {args.sound} sound. "
          f"Add it with `add-source {out}`; labels go on with a text template.")


def cmd_speech_only(args) -> None:
    from . import people
    out, n = people.speech_only(args.source, args.transcript, args.out)
    print(f"wrote {out}: sound kept in {n} spoken stretches, muted between them. Use it as the source so a new song "
          "can sit under the edit.")


def cmd_export(args) -> None:
    from . import export
    store = _store(args); edit = store.load()
    w, h = _wh(args.size, edit)
    out = Path(args.out or Path("exports") / f"{store.project}-v{store.head()}.mp4")
    export.render(edit, out, w, h, args.fit, args.lufs, sounds=not args.no_sounds, music=not args.no_music,
                  voice_chain=args.voice_chain)
    print(f"exported {out} ({format_time(edit.duration, edit.fps)})")
    from . import recipes
    print(f"recipe: {recipes.save(store, video=out)}")
    _rep_problems(edit)
    _placement_lines(edit)
    if args.no_check:
        return
    c = export.check(out, edit.duration / edit.fps, w, h, args.lufs, sheet=out.with_suffix(".frames.jpg"),
                     talking=edit.music is not None and not args.no_music)
    print(c.text())
    if not c.ok:
        sys.exit(1)


def cmd_recipe_set(args) -> None:
    from . import recipes
    store = _store(args); store.head()
    said = recipes.set_meta(store, goal=args.goal, intent=args.intent, series=args.series, episode=args.episode, idea=args.idea,
                            look=args.look, grade=args.grade, fonts=args.fonts, captions=args.captions,
                            hook_line=args.hook_line, hook_type=args.hook_type, hook_clip=args.hook_clip,
                            hook_mode=args.hook_mode, hook_spoken=args.hook_spoken,
                            hook_draft=True if args.hook_draft else None, angle=args.angle,
                            hypothesis=args.hypothesis, parent=args.parent, post=args.post, template=args.template)
    print(f"{store.project}: " + ("; ".join(f"{k} {v}" for k, v in said.items()) or "nothing set yet"))


def cmd_recipe_save(args) -> None:
    from . import recipes
    store = _store(args)
    path = recipes.save(store, out=args.out, video=args.video)
    print(f"wrote {path}")
    print(recipes.describe(recipes.read(path)[0]))


def cmd_recipe_show(args) -> None:
    from . import recipes
    for r in recipes.read(args.file):
        if args.id and r.get("id") != args.id:
            continue
        print(json.dumps(r, indent=1) if args.json else recipes.describe(r))
        if args.steps:
            for step in r.get("steps") or []:
                print("    " + " ".join(str(a) for a in step))


def cmd_recipe_run(args) -> None:
    from . import recipes
    found = [r for r in recipes.read(args.file) if not args.id or r.get("id") == args.id]
    if len(found) != 1:
        raise EditError(f"{args.file} holds {len(found)} matching recipes; name one with --id")
    swap = dict(pair.split("=", 1) for pair in args.swap or [])
    n = recipes.replay(found[0], args.name, main, swap)
    recipes.set_meta(Store(args.name), parent=found[0].get("id"))
    print(f"{args.name}: rebuilt from {found[0].get('id')} in {n} steps; `stylebrain export` renders it")


def cmd_export_check(args) -> None:
    from . import export
    w, h = _wh(args.size)
    file = Path(args.file)
    c = export.check(file, args.seconds, w, h, args.lufs, sheet=None if args.no_sheet else file.with_suffix(".frames.jpg"),
                     talking=args.talking)
    print(json.dumps({"file": c.file, **c.facts, "problems": c.problems, "notes": c.notes, "sheet": c.sheet}, indent=2)
          if args.json else c.text())
    if not c.ok:
        sys.exit(1)


def cmd_style_learn(args) -> None:
    from . import style
    words = tr.load_words(args.transcript) if args.transcript else None
    profile = style.measure(args.video, words, args.threshold)
    path = style.save(args.name, profile, args.about or "")
    print(f"saved style {args.name!r} to {path}")
    print(style.summary(profile))


def cmd_style_show(args) -> None:
    from . import style
    p = style.load(args.name)
    print(json.dumps(p, indent=2) if args.json else style.summary(p))


def cmd_style_from_study(args) -> None:
    from . import creators
    for name, n in creators.build(args.folder):
        print(f"saved style {name!r} from {n} clips" + (" (thin)" if n < creators.MIN_CLIPS else ""))


def cmd_style_list(args) -> None:
    from . import style
    for name in style.list_styles():
        p = style.load(name)
        print(f"{name}: {p.get('about') or Path(p['source']).name}")


def cmd_camera_solve(args) -> None:
    from . import camsolve
    r = camsolve.camera_only(args.clip, args.out, args.fov, _secs(args.start), _secs(args.end) if args.end else None)
    print(f"solved the camera in {r['solved']} of {r['frames']} frames ({r['points']} points in 3D, "
          f"{r['error_px']:.2f} px error at full size)")
    if r["lost_at"] is not None:
        print(f"  lost the track at frame {r['lost_at']}: use --end to stop before it, or cut there")
    print(f"  wrote {r['json']}, {r['chan']} (Nuke/Blender/Fusion camera) and {r['setting']} (paste into Fusion)")


def cmd_tracked_text(args) -> None:
    from . import camsolve
    r = camsolve.tracked_text(args.clip, args.out, args.text, args.x, args.y, _secs(args.at) if args.at else None,
                              args.size, args.font, args.colour, args.fov, args.shadow, _secs(args.start),
                              _secs(args.end) if args.end else None)
    print(f"wrote {r['out']}: the words sit on the surface in {r['drawn']} of {r['frames']} frames "
          f"(camera solved in {r['solved']}, {r['error_px']:.2f} px error)")
    if r["lost_at"] is not None:
        print(f"  the solve lost the track at frame {r['lost_at']}: the words stop there")
    print(f"  Fusion: {r['setting']} has the solved camera and a Text3D placed on that surface")


def cmd_bg_pick(args) -> None:
    from . import bgpick
    m = bgpick.measure(args.video, args.rate)
    lengths = bgpick.lengths_from(args.lengths)
    picks = bgpick.pick(m, lengths, args.gap)
    for n, p in enumerate(picks, 1):
        flag = "" if p["ok"] else "   (weak: little sharp movement left; check it or give another recording)"
        print(f"  {n:2d}. {p['start']:.2f}-{p['end']:.2f} s  score {p['score']:+.2f}  sharp {p['sharp']:.0f}  motion {p['motion']:.1f}{flag}")
    if args.write:
        files = bgpick.write(m, picks, args.write, args.vertical)
        print(f"wrote {len(files)} backgrounds to {args.write}" + (" (9:16, following the action)" if args.vertical else ""))
    if args.json:
        Path(args.json).write_text(json.dumps(picks, indent=1), encoding="utf-8")


def cmd_then_now(args) -> None:
    from . import thennow
    r = thennow.then_now(args.old, args.new, args.out, args.mode, args.then, args.now, _secs(args.old_start),
                         _secs(args.new_start), _secs(args.duration) if args.duration else None, args.swap_at,
                         args.sound, args.soft)
    print(f"wrote {r['out']}: {r['length']:.2f} s, then and now ({r['mode']})")


def cmd_object_wipe(args) -> None:
    from . import objectwipe
    if args.find:
        found = objectwipe.passes(args.a)
        for p in found[:8]:
            print(f"  {p['start']:.2f}-{p['end']:.2f} s: covers {p['cover'] * 100:.0f}% at its most, travelling {p['direction']}")
        print(f"{len(found)} passes in {args.a}" + (" (the first is the best: give its times to --at/--end)" if found else ""))
        return
    if not args.b or not args.out:
        raise SystemExit("give the next clip and --out (or --find to list the passes)")
    r = objectwipe.wipe(args.a, args.b, args.out, _secs(args.at) if args.at else None, _secs(args.end) if args.end else None,
                        args.direction)
    print(f"wrote {r['out']}: {r['length']:.2f} s; the next clip comes in behind the object from {r['at']:.2f} to {r['end']:.2f} s "
          f"(travelling {r['direction']})")


def cmd_roto(args) -> None:
    from . import roto
    r = roto.roto(args.clip, args.out, args.mode, args.bg, args.who, args.choke, args.feather, args.steady,
                  _secs(args.start), _secs(args.end) if args.end else None)
    print(f"wrote {r['out']}: {r['frames']} frames, someone found in {r['coverage'] * 100:.0f}% of them")
    if r["coverage"] < 0.9:
        print("  he is missing from some frames: check those with `matte-scan` before using it")


def cmd_sfx_memes(args) -> None:
    from . import memesfx
    if args.out:
        for name in memesfx.SOUNDS:
            memesfx.write(name, f"{args.out}/{name}.wav")
        print(f"wrote {len(memesfx.SOUNDS)} sounds to {args.out}")
        return
    items = memesfx.make_all()
    print(f"added {len(items)} meme sounds to the library: " + ", ".join(t for _, (_, tags) in memesfx.SOUNDS.items() for t in tags[:1]))
    print("  place one: stylebrain sfx-place TAG --at TIME (e.g. boom, scratch, dun-dun, rimshot)")


def cmd_shot_match(args) -> None:
    from . import shotmatch
    span = lambda v: tuple(_secs(x) for x in v.split("-", 1)) if v else None   # noqa: E731
    r = shotmatch.match(args.hero, args.other, args.name, bake=args.bake, hero_span=span(args.hero_span),
                        other_span=span(args.other_span))
    print(f"saved {r['look']}: the clips' average colour was {r['before']} apart (delta E), now {r['after']}")
    if r["capped"]:
        print("  the hero is more saturated; the other clip kept its own saturation (no saturation boost)")
    if r["baked"]:
        print(f"  baked: {r['baked']}")
    print(f"  put it on: stylebrain look-use {args.name}, or load the .cube on the clip's first node in Resolve")


def cmd_look_make(args) -> None:
    from . import look
    path = look.make(args.name, args.reference, args.footage, args.strength)
    print(f"saved look {args.name!r} to {path}")


def cmd_look_preview(args) -> None:
    from . import look
    out = look.preview(args.video, look.find(args.name), _secs(args.at), args.out, args.reference,
                       _secs(args.ref_at))
    print(f"{out}: before, after" + (", reference" if args.reference else ""))


def cmd_look_pixel(args) -> None:
    from .look import from_palette
    path = from_palette(args.name, args.palette, args.strength)
    print(f"saved {path}; check it with `stylebrain look-preview {args.name} --video CLIP --out PREVIEW.jpg`")


def cmd_look_from_style(args) -> None:
    from . import look, style
    src = Path(args.style)
    profile = json.loads(src.read_text()) if src.suffix == ".json" and src.exists() else style.load(args.style)
    path = look.from_profile(args.name, profile, args.footage, args.strength)
    basis = f"measured from {args.footage}" if args.footage else "assuming a typical phone clip"
    print(f"saved look {args.name!r} to {path} ({basis})")


def cmd_look_list(args) -> None:
    from . import look
    for name in look.list_looks():
        print(name)


def cmd_look_use(args) -> None:
    from . import look
    store = _store(args); edit = store.load()
    if args.name == "none":
        _save(store, edit, edit.set_look(""), "remove the look")
    else:
        path = str(look.find(args.name).resolve())
        _save(store, edit, edit.set_look(path), f"use the look {args.name!r}")


def cmd_signature_list(args) -> None:
    from . import signature
    for sig in signature.SIGNATURES.values():
        print(f"{sig.name}: {sig.about}")
        print(f"  finish: grain {sig.grain:g}, vignette {sig.vignette:g}")


def cmd_signature_make(args) -> None:
    from . import signature
    names = list(signature.SIGNATURES) if args.name == "all" else [args.name]
    for name in names:
        if args.source != "rec709" and args.name == "all" and not signature.get(name).grade:
            continue
        print(f"saved {name} to {signature.make(name, args.strength, source=args.source)} "
              f"(finish: {signature.finish_filter(name)})")


def cmd_signature_trace(args) -> None:
    from . import signature
    for still in args.stills:
        print(f"{still} ({args.look}): stage, middle brightness, white, colour, colour against the source, skin hue/sat")
        for r in signature.trace(still, args.look):
            flag = "  << over the source" if r["ratio"] > 1.1 else ""
            skin = ""
            if "skin_hue" in r:
                skin = f"  skin {r['skin_hue']:.0f}deg/{r['skin_sat']:.2f}" + ("" if r["skin_ok"] else "  << skin off the reference band")
            print(f"  {r['stage']:<30} {r['median']:.3f}  {r['white']:.3f}  {r['colour']:.3f}  x{r['ratio']:.2f}{flag}{skin}")


def cmd_signature_sheet(args) -> None:
    from . import signature
    names = args.looks.split(",") if args.looks else [signature.DEFAULT]
    for n in names:
        signature.get(n)
    out = signature.sheet(args.stills, names, args.out, args.width, even_out=not args.plain)
    depth = "skin only" if signature._NO_MATTE_SAID else "person mask"
    print(f"before / after sheet: {out} (columns: original, {', '.join(names)}; depth from: {depth})")


def cmd_signature_use(args) -> None:
    from . import signature
    store = _store(args); edit = store.load()
    if args.name == "none":
        _save(store, edit, edit.set_signature({}, ""), "remove the signature look")
        return
    sig = signature.get(args.name)
    if signature.rejected(sig.name) and not args.anyway:
        raise EditError(f"he rejected the look {sig.name!r} (28 Nov 2026: oversaturated, not aesthetic); his default is "
                        f"{signature.DEFAULT!r}. Pass --anyway only if he asks for it by name")
    out = store.dir / "looks" / sig.name
    looks, found = signature.sign_edit(edit, sig.name, out)
    _save(store, edit, edit.set_signature(looks, sig.name if not args.no_finish else ""),
          f"use the signature look {sig.name!r}")
    for a in found:
        print(f"  {a.line()}")
    if not args.no_finish:
        print(f"  finish (halation, relight, grain) is baked on export; in Resolve add it by hand (docs/signature-look.md)")


def cmd_lyrics_lrc(args) -> None:
    from .lyrics import lrc_from_words
    from .transcribe import transcribe
    _, words = transcribe(args.song, None, args.engine, args.model)
    text = lrc_from_words(words, args.gap, args.max_words)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"wrote {args.out}: {text.count(chr(10))} lines from {len(words)} words. Singing transcribes worse than "
          "talking: check it by ear and fix the words before using it (times are where each line starts in the song).")


def cmd_follow_label(args) -> None:
    from . import bodypose
    from .follow import anchor_path, follow_label
    from .render import render_html
    track = bodypose.load(args.clip)
    path = anchor_path(track, args.point, args.smooth, _secs(args.start) if args.start else 0.0,
                       _secs(args.end) if args.end else None)
    if args.path_out:
        Path(args.path_out).write_text(json.dumps(path))
    duration = path[-1][0] + 0.05
    w, h = (track.width, track.height) if track.width and track.height else (1080, 1920)
    html, dur = follow_label(path, args.text, args.sub, args.style, args.accent, family=args.font, size=args.size,
                             lift=args.lift, duration=duration, width=w, height=h)
    render_html(html, args.out, dur, width=w, height=h)
    print(f"wrote {args.out} ({dur:.1f} s, {w}x{h}): '{args.text}' follows his {args.point} ({track.found():.0%} of frames "
          f"found him). Lay it over the clip from the same start; it holds where he was last seen when he leaves the frame.")


def cmd_hud(args) -> None:
    from . import bodypose, hud
    from .follow import anchor_path
    start = _secs(args.start) if args.start else 0.0
    end = _secs(args.end) if args.end else None
    track = bodypose.load(args.clip)
    points = [p.strip() for p in args.points.split(",") if p.strip()]
    paths = {p: anchor_path(track, p, args.smooth, start, end) for p in points}
    beats = [_secs(b) for b in args.beats.split(",")] if args.beats else []
    panel = tuple(float(v) for v in args.panel.split(","))
    out = hud.bake(args.clip, args.out, paths, start, end, args.colour, args.inset or None, args.zoom, beats,
                   panel=panel)
    print(f"wrote {out}: HUD on {', '.join(points)} ({track.found():.0%} of frames found him); "
          f"put it in with `broll` or `replace`")


def cmd_transcribe(args) -> None:
    from .transcribe import transcribe
    speech = None
    if args.speech:
        try:
            speech = [tuple(float(x) for x in part.split("-")) for part in args.speech.split(",")]
            assert all(len(r) == 2 and r[0] < r[1] for r in speech)
        except (ValueError, AssertionError):
            raise EditError("--speech takes ranges in seconds, such as 0-3.4 or 0-3.4,12-15") from None
    path, words = transcribe(args.video, args.out, args.engine, args.model, speech)
    print(f"{len(words)} words, saved to {path}")
    if speech is None and words:
        said = " ".join(w.text.strip() for w in words[:12])
        sung = "These look sung (the words are held long). " if tr.maybe_sung(words) else ""
        print(f"It starts: \"{said}\". {sung}Check these are his words: a song's lyrics or a borrowed sound are "
              "written down as speech too, and nothing here can tell them apart reliably. If so, run again with "
              "--speech START-END for the parts where he talks (leave the transcript out if he never does).")


def cmd_retakes(args) -> None:
    store = _store(args); edit = store.load()
    source = _source_for(edit, args.source)
    words = tr.load_words(args.transcript)
    found = tr.find_takes(words, args.min_words)
    if not found:
        print("no likely retakes found")
        return
    for t in found:
        said = " ".join(w.text for w in words if t.start <= w.start < t.end)[:70]
        where = ", ".join(format_time(lo, edit.fps) for lo, _ in _to_timeline(edit, source, [(t.start, t.end)])) or "already cut"
        print(f"  {where}: {t.end - t.start:.1f}s  {t.kind:<10} {'sure ' if t.sure else 'maybe'}  \"{said}\"  ({t.why})")
    if args.cut:
        chosen = [t for t in found if t.sure or args.maybe]
        ranges = _to_timeline(edit, source, [(t.start, t.end - 0.12) for t in chosen if t.end - t.start > 0.12])
        if ranges:
            _save(store, edit, edit.remove_ranges(ranges), f"cut {len(chosen)} likely retakes")
        left = len(found) - len(chosen)
        if left:
            print(f"  {left} marked maybe were left in; cut them by time, or run again with --maybe")


def cmd_srt(args) -> None:
    from .autopilot import timeline_words
    store = _store(args); edit = store.load()
    words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
    Path(args.out).write_text(tr.to_srt(words))
    print(f"{len(words)} words of the current cut written to {args.out}")


def _cut_list(args) -> tuple[list[float], float, float]:
    """Cut times, length and fps from --cuts/--seconds, --video, or the current edit."""
    if args.cuts is not None:
        if not args.seconds:
            raise EditError("--cuts needs --seconds")
        return [float(x) for x in args.cuts.replace(" ", "").split(",") if x], args.seconds, 30.0
    if args.video:
        from . import style
        m = style.measure(args.video, None)
        return m["cuts"], m["frame"]["seconds"], m["frame"]["fps"]
    from . import review
    edit = _store(args).load()
    return review.profile_of_edit(edit, None)["cuts"], edit.duration / edit.fps, edit.fps


def cmd_technique_targets(args) -> None:
    from . import techtargets as tt
    if not args.kind:
        for k in tt.kinds():
            print(f"{k:14} {tt.target(k)['what']}")
        return
    t = tt.target(args.kind)
    if args.json:
        print(json.dumps(t, indent=1)); return
    print(f"{args.kind}: {t['what']}")
    for k in ("length_seconds", "cuts_per_minute", "last_fifth", "setup_shot_seconds"):
        if k in t:
            v = t[k]
            print(f"  {k.replace('_', ' ')}: {v[0]:g}-{v[1]:g}" + (f" ({v[2]})" if len(v) > 2 else ""))
    for s, why in t.get("shapes", []):
        print(f"  shape {s}: {why}")
    for k, v in tt.follow(args.kind):
        print(f"  {k}: {v}")


def cmd_technique_check(args) -> None:
    from . import techtargets as tt
    cuts, seconds, fps = _cut_list(args)
    beats = None
    if args.music:
        from . import music
        beats = [b - args.music_start for b in music.analyse(args.music)["beats"] if b >= args.music_start]
    elif args.cuts is None and not args.video:
        from . import music
        edit = _store(args).load()
        if edit.music is not None:
            beats = music.timeline_beats(edit)
    p, found = tt.check(args.kind, cuts, seconds, fps, beats)
    if args.json:
        print(json.dumps(tt.to_json(p, found), indent=1)); return
    from . import pace_shape as ps
    print(ps.describe(p))
    for f in found:
        print(f"  {'ok ' if f.ok else 'off'} {f.check}: {f.text}")
    print("to follow by hand:")
    for k, v in tt.follow(args.kind):
        print(f"  {k}: {v}")


def cmd_pace_shape(args) -> None:
    from . import pace_shape as ps
    refs = ps.library()
    if args.library:
        t = ps.shape_table(refs)
        if args.json:
            print(json.dumps(t, indent=1)); return
        print("shape            clips  median reach vs own creator (x)  share above own median")
        for s, v in t["shapes"].items():
            r = "" if v["median_reach"] is None else f"{10 ** v['median_reach']:.2f}x"
            a = "" if v["share_above_median"] is None else f"{v['share_above_median'] * 100:.0f}%"
            print(f"{s:16} {v['clips']:5}  {r:>8}  {a:>6}")
        print("\nby creator (or round):")
        for c, v in sorted(t["creators"].items()):
            print(f"  {c:14} " + ", ".join(f"{k} {n}" for k, n in v.items() if n))
        print("\nThe creator study scanned at a low frame rate and rarely sees 0.3 s bursts; rounds 97 on measure every frame.")
        return
    if args.plan:
        if not args.seconds:
            raise EditError("--plan needs --seconds")
        cuts = ps.plan(args.plan, args.seconds, args.per_minute)
        p = ps.profile(cuts, args.seconds)
        if args.json:
            print(json.dumps({"cuts": cuts, "profile": p.to_dict()})); return
        print(f"{args.plan} plan, {len(cuts)} cuts: " + ", ".join(f"{c:g}" for c in cuts))
        print(ps.describe(p))
        return
    cuts, seconds, _ = _cut_list(args)
    p = ps.profile(cuts, seconds)
    near = ps.nearest(p, refs, args.near)
    plan = ps.burst_plan(seconds) if args.burst else None
    if args.json:
        print(json.dumps({"profile": p.to_dict(), "nearest": [{"distance": d, **{k: r[k] for k in ("source", "creator", "id", "title", "shape", "seconds", "reach")}} for d, r in near], "burst": plan}, indent=1))
        return
    print(ps.describe(p))
    print("closest measured Shorts:")
    for d, r in near:
        who = r["creator"] or r["source"]
        reach = "" if r["reach"] is None else f", {10 ** r['reach']:.2f}x its creator's median"
        print(f"  {who} {r['id']} \"{r['title'][:50]}\" ({r['shape']}, {r['seconds']:g}s{reach})")
    if plan:
        print(("burst: " + f"{plan['shots']} shots of {plan['shot_seconds']:g}s from {plan['start']:g}s to {plan['end']:g}s. "
               + plan["command"]) if plan["burst"] else "burst: none, " + plan["why"])


def cmd_review(args) -> None:
    from . import review, story, style
    target = style.load(args.style) if args.style else None
    fps, cuts, words, mine = 30.0, None, None, None
    if args.video:
        words = tr.load_words(args.transcript) if args.transcript else None
        mine = style.measure(args.video, words)
        if words:
            mine["words"] = [[w.text, w.start, w.end] for w in words]
        fps, cuts, duration = mine["frame"]["fps"], mine["cuts"], mine["frame"]["seconds"]
    else:
        from .autopilot import timeline_words
        store = _store(args); edit = store.load()
        fps, duration = edit.fps, edit.duration / edit.fps
        if args.transcript:
            words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
        mine = review.profile_of_edit(edit, words)
        cuts = mine["cuts"] if len(edit.pieces()) > 1 else None
    hook = [f for f in story.hook_check(words, duration, cuts) if f.serious] if words else []
    if not words and args.video:  # music and pictures only: the opening is judged on the picture alone
        first = min(cuts) if cuts else duration
        if first > 1.5:
            hook = [story.Finding(first, "first_change", story.first_change_text(first))]
    found = review.compare(mine, target, args.limit) if target else []
    if args.markers:
        if args.video:
            raise EditError("--markers writes onto the Resolve timeline of the current edit; leave out --video")
        from . import resolve_notes as notes
        timeline, warn = _resolve_timeline(store, edit)
        if warn:
            print(warn)
        notes.clear_notes(timeline)
        placed, failed = notes.add_notes(timeline, [(x.at, x.kind, x.text) for x in [*hook, *found]], fps)
        print(f"wrote {placed} review marker(s) onto {timeline.GetName()!r}"
              + (f"; {failed} could not be placed" if failed else ""))
    if args.json:
        print(json.dumps({"hook": story.to_json(hook), "style": review.to_json(found)}, indent=2))
        return
    if hook:
        print(f"Story and hook first, {len(hook)} to fix:")
        for f in hook:
            print(f.line())
    elif words:
        print("No hook problems measured.")
    if args.kind:   # pacing against the measured Shorts of its kind (technique-check)
        from . import techtargets as tt
        _, checks = tt.check(args.kind, list(cuts or []), duration, fps)
        off = [f for f in checks if not f.ok]
        print(f"Against measured {args.kind} Shorts: " + ("on target." if not off else f"{len(off)} off:"))
        for f in off:
            print(f"  {f.check}: {f.text}")
    if not target:
        if args.kind:
            return
        if not words and not args.video:
            raise EditError("give --transcript for the hook check, or a style to compare against")
        if not words:
            print("No transcript given, so only the picture was checked" + ("." if hook else ": no problems measured."))
        return
    if not found:
        print(f"nothing stands out against {args.style!r}")
    else:
        print(f"{len(found)} things to look at, measured against {args.style!r}:")
        for s in found:
            print(s.line(fps))


def cmd_auto(args) -> None:
    from . import autopilot
    result = autopilot.run(args.name, args.source, args.transcript, args.style, args.look,
                           True if args.captions else None, False if args.keep_retakes else None,
                           not args.no_build, args.width, args.height, preset=args.preset, font=args.font,
                           intent=args.intent)
    print(result.text(Store(args.name).load().fps))


def cmd_presets(args) -> None:
    from . import presets
    print("Ready-made first-cut styles (auto NAME --source FILE --preset ...):")
    print(presets.listing())
    from .pagekit import EMBEDDED, FONTS
    names = list(FONTS) + [k for k in EMBEDDED if k not in FONTS]
    print(f"Caption fonts (--font): {', '.join(names)} (montserrat and anton ship with the editor), "
          "or the exact name of any font installed on this computer.")


def cmd_preset_preview(args) -> None:
    from . import presets
    names = list(presets.PRESETS) if args.name == "all" else [args.name]
    for name in names:
        out = presets.preview(name, args.out if len(names) == 1 else None, args.width, args.height, font=args.font)
        print(f"  {name}: {out}" if out else f"  {name}: no captions on screen, nothing to preview")


def cmd_score(args) -> None:
    from . import score as sc
    if args.questions:
        for key, text in {**sc.JUDGEMENTS, **sc.NUMBERS, **sc.FLAGS}.items():
            print(f"  {key}: {text}")
        return
    if not args.transcript and not args.video and not getattr(args, "from_edit", False):
        raise EditError("score needs --video, --transcript, or both")
    words = tr.drop_phantom_speech(tr.load_words(args.transcript)) if args.transcript else []
    judge = json.loads(Path(args.judge[1:]).read_text() if args.judge and args.judge.startswith("@") else args.judge or "{}")
    cuts = frame = audio = None
    duration = args.seconds
    if args.video:
        from . import style
        m = style.measure(args.video, None)
        cuts, frame, audio, duration = m["cuts"], m["frame"], m["audio"], m["frame"]["seconds"]
    if getattr(args, "from_edit", False):
        from . import style
        edit = _store(args).load()
        cuts = style.edit_cuts(edit)
        duration = duration or edit.duration / edit.fps
    if duration is None:
        duration = words[-1].end if words else 0.0
    result = sc.score(words, duration, cuts, frame, audio, judge)
    from . import intent as it
    if args.all_intents:
        rows = it.all_lenses(result, judge)
        print(json.dumps({**result.to_dict(), "lenses": rows}, indent=2) if args.json
              else result.text() + "\nThrough each intent, best first:\n" + it.format_all(rows))
        return
    if args.intent:
        lens = it.lens(result, args.intent, judge)
        print(json.dumps({**result.to_dict(), "lens": lens}, indent=2) if args.json else result.text() + "\n" + it.format_lens(lens))
        return
    print(json.dumps(result.to_dict(), indent=2) if args.json else result.text())


def cmd_know(args) -> None:
    from . import knowledge as kb
    rows = kb.load()
    if args.id:
        print(json.dumps(kb.get(args.id), indent=2, ensure_ascii=False))
        return
    if args.gaps:
        gaps = [d for d in kb.gaps(rows) if not args.scope or args.scope in d["scope"]]
        if args.json:
            print(json.dumps(gaps, indent=2, ensure_ascii=False))
            return
        for d in gaps:
            print(f"{d['state']:<8} {d['id']}: {d.get('gap') or 'written down only; nothing stops it being broken'}"
                  + (f"  [{d['owner']}]" if d.get("owner") else ""))
        s = kb.summary(rows)
        print(f"{s['total']} rules: {s['built']} held by the software, {s['partial']} partly, {s['recorded']} written down only, "
              f"{s['gap'] + s['backlog']} not held yet.")
        return
    if args.json:
        print(json.dumps(kb.select(rows, scope=args.scope, intent=args.intent, state=args.state), indent=2, ensure_ascii=False))
        return
    print(kb.brief(args.scope, args.intent, [d for d in rows if not args.state or d["state"] == args.state], quotes=args.quotes))


def cmd_where(args) -> None:
    from . import guide
    print(guide.where(" ".join(args.keyword), limit=args.limit))


def cmd_brief(args) -> None:
    from . import guide
    print(guide.brief(args.job, intent=args.intent) if args.job else guide.job_list())


def cmd_finish(args) -> None:
    """The chores after an edit is done, in order, stopping at the first that fails."""
    from . import export, guide, recipes
    from . import knowledge as kb
    store = _store(args); edit = store.load()
    lacks = guide.recipe_lacks(recipes.meta(store))
    if lacks and not args.anyway:
        print(f"1. recipe: not complete. Say what the edit list cannot know first:\n   stylebrain recipe-set {' '.join(f'{f} ...' for f in lacks)}"
              "\n   (or pass --anyway to export without them)")
        sys.exit(1)
    print("1. recipe: complete" if not lacks else f"1. recipe: exported without {', '.join(lacks)}")
    w, h = _wh(args.size, edit)
    if args.file:
        out = Path(args.file)
        if not out.exists():
            raise EditError(f"{out} is not there")
        expect = args.seconds
        print(f"2. file: {out} (rendered outside; the edit list was not exported)")
    else:
        out = Path(args.out or Path("exports") / f"{store.project}-v{store.head()}.mp4")
        export.render(edit, out, w, h, args.fit, args.lufs, voice_chain=args.voice_chain)
        expect = edit.duration / edit.fps
        print(f"2. exported {out} ({format_time(edit.duration, edit.fps)})")
        _rep_problems(edit)
        _placement_lines(edit)
    recipe_path = recipes.save(store, video=out)
    breaks = []
    for r in recipes.read(recipe_path):
        breaks += kb.check_recipe(r)
    c = export.check(out, expect, w, h, args.lufs, sheet=out.with_suffix(".frames.jpg"),
                     talking=edit.music is not None and not args.file)
    print("3. check: " + c.text().replace("\n", "\n   "))
    if breaks:
        print("   his rules: " + kb.format_breaks(breaks).strip().replace("\n", "\n   "))
    if not c.ok:
        print("Stopped: fix the problems above, then run `stylebrain finish` again. No record or preview was made.")
        sys.exit(1)
    print(f"4. record ({recipe_path}):")
    try:
        cmd_record_add(argparse.Namespace(recipe=str(recipe_path), intent=None, map=None, video=str(out), transcript=args.transcript,
                                          seconds=None, judge=None))
    except Exception as e:  # a record that cannot be measured must not lose the export
        print(f"   not written: {type(e).__name__}: {e}. Run `stylebrain record-add {recipe_path}` by hand.")
    if args.no_preview:
        print("5. preview: skipped")
    else:
        small = guide.preview(out, args.preview_dir, seconds=c.facts["seconds"])
        print(f"5. preview: {small} ({small.stat().st_size / 1e6:.1f} MB)")
    print(f"Left for you: look at the frame sheet ({c.sheet or out.with_suffix('.frames.jpg')}) and say what you see; "
          "`stylebrain ledger-recipes`; the five trial versions (`stylebrain brief trials`). Nothing was posted.")


def cmd_research_kit(args) -> None:
    from . import researchkit as research
    names = [n for n in (args.tools or "").split(",") if n] or research.tools()
    if args.out:
        Path(args.out).write_text(research.bundle(names))
        print(f"wrote {args.out}: the kit with {', '.join(names)}. Keep it in localStorage.__kitcode and add it with a blob-URL "
              "script on pages that block the fetch (Instagram).")
        return
    print("Run this once on each YouTube page (it loads the kit and the tools from the repository):\n")
    print(research.loader(names, args.sha or research.commit()))
    print(f"\nThen: kit.start({json.dumps(names)}, 30)  and  kit.poll()  until it returns results. "
          "At the end of the round: kit.dump(), saved to a file for `stylebrain research-digest`.")


def cmd_drivers(args) -> None:
    from . import drivers
    names = [n for n in (args.attrs or "").split(",") if n] or None
    hold = [n for n in (args.hold or "").split(",") if n]
    if args.words:
        found = drivers.word_drivers(shuffles=min(args.shuffles, 1000))
        print(f"Each word in the title or spoken opening (in 15+ Shorts), inside each creator, age held:")
        for r in found[:args.top]:
            print(f"  {r['attribute']:20} {r['effect']:.2f}x  p {r['p']:<7g} creators the same way {r['creators_up']:>5}  ({r['with_word']} Shorts)")
        print(f"{len(found)} words tested; trust p under about {0.05 / max(len(found), 1):.4f}. docs/techniques/reach-drivers.md")
        return
    if args.combined:
        r = drivers.combined(**({"names": tuple(names)} if names else {}))
        print(f"One fit inside each creator, {r['clips']} clips, {r['creators']} creators (age held):")
        for k, v in r["effects"].items():
            print(f"  {k:30} {v:.2f}x per standard deviation")
        print(f"Share of each creator's spread in reach explained: {r['r2_in']:.0%} on these clips "
              f"(age alone {r['r2_age_only']:.0%}); {r['r2_out']:.0%} on a creator left out (age alone "
              f"{r['r2_out_age_only']:.0%}). docs/techniques/reach-drivers.md")
        return
    if args.halves:
        for label, part in zip(("older half", "newer half"), drivers.halves()):
            print(f"{label} of each creator's Shorts:")
            for r in drivers.table(part, names=names or ["cuts_per_minute", "cuts_3_10s"], shuffles=args.shuffles, hold=hold)[:args.top]:
                print(f"  {r['attribute']:30} {r['effect']:.2f}x  p {r['p']:<7g} creators the same way {r['creators_up']:>5}  ({r['clips']} clips)")
        return
    data = drivers.subset(args.only) if args.only else None
    rows = drivers.table(data, names=names, shuffles=args.shuffles, hold=hold)
    if args.json:
        print(json.dumps(rows, indent=1)); return
    print(f"Inside each creator, {'age and ' + ', '.join(hold) if hold else 'age'} held, {args.shuffles} shuffles "
          "(reach multiple for one standard deviation more):")
    for r in rows[:args.top]:
        print(f"  {r['attribute']:30} {r['effect']:.2f}x  p {r['p']:<7g} creators the same way {r['creators_up']:>5}  ({r['clips']} clips)")
    print(f"{len(rows)} attributes tested; with this many, trust p under about {0.05 / max(len(rows), 1):.4f} "
          "and a lean shared by most creators. docs/techniques/reach-drivers.md")


def cmd_research_next(args) -> None:
    from . import researchnext as rn
    if not (args.browser or args.ig or args.creator):
        r = rn.cloud_pick(which=args.cloud)
        if not r:
            print("every cloud round is done; add one to data/technique-research/coverage.json, or run a --browser round")
            return
        print(f"next cloud round ({r['method']}, no browser): {r['id']}")
        for line in rn.cloud_steps(r, args.round):
            print("  " + line)
        return
    p = rn.pick(ig=args.ig, n_tools=args.tools, creator=args.creator)
    if not p:
        print("no gap left" + ("" if args.ig else "; try --ig for Instagram-only creators")); return
    where = p["yt"] or ("instagram " + p["ig"])
    print(f"next: {p['name']} ({where}, {p['kind']}) with {', '.join(p['tools'])}; not yet measured: {', '.join(p['missing'])}")
    for line in rn.steps(p, args.round):
        print("  " + line)


def cmd_research_digest(args) -> None:
    from . import researchkit as research
    text = research.digest(Path(args.file).read_text(), only=args.only, title=args.title or "")
    from . import pace_shape as ps
    shapes = ps.round_shapes(Path(args.file))
    if shapes:   # avsync kept the cut times: name each video's pacing shape (docs/techniques/pacing-shape.md)
        text += "\nPacing shape (`stylebrain pace-shape`):\n" + "".join(f"- {line}\n" for line in shapes)
    if args.save:
        out = Path(args.file).with_suffix(".digest.md")
        out.write_text(text)
        print(f"wrote {out}\n")
    print(text, end="")


def cmd_know_add(args) -> None:
    from . import knowledge as kb
    d = kb.add(args.rule, quote=args.quote or "", scope=args.scope or None, who=args.who, said=args.said, did=args.id,
               gap=args.gap or "", private=args.private)
    print(f"written down as {d['id']} ({'private' if args.private else 'library/knowledge/directives.json'}). "
          "It is marked as not held yet: build a check or a setting for it, then set its state and a verify entry.")


def cmd_know_check(args) -> None:
    from . import knowledge as kb
    if args.recipe:
        from . import intent as it
        from . import recipes
        breaks = []
        for r in recipes.read(args.recipe):
            breaks += kb.check_recipe(r)
            if r.get("intent") and r["intent"] not in it.names():
                breaks.append({"id": "intent-lenses", "rule": f"a recipe's intent is one of {', '.join(it.names())}",
                               "found": [str(r["intent"])], "context": "recipe"})
    else:
        text = Path(args.file).read_text() if args.file else " ".join(args.text)
        if not text.strip():
            raise EditError("give some words, --file or --recipe")
        breaks = kb.check_text(text, args.context, flags=set(args.allow or []))
    print(json.dumps(breaks, indent=2, ensure_ascii=False) if args.json else kb.format_breaks(breaks))
    if breaks:
        raise SystemExit(1)


def cmd_know_verify(args) -> None:
    from . import intent as it
    from . import knowledge as kb
    rows = kb.load()
    bad = kb.problems(rows) + it.problems()
    failed = kb.verify(rows)
    for line in bad:
        print(f"  file: {line}")
    for did, why in failed.items():
        print(f"  {did}: {'; '.join(why)}")
    s = kb.summary(rows)
    print(f"{s['total']} rules checked: {s['built']} held and proven, {len(failed)} with a claim that does not hold, "
          f"{len(bad)} problem(s) in the files.")
    if bad or failed:
        raise SystemExit(1)


def cmd_record_add(args) -> None:
    from . import recipes
    from . import record as rec
    found = recipes.read(args.recipe)
    if len(found) > 1 and (args.video or args.transcript or args.judge):
        raise EditError("that file holds several recipes; measure them one at a time from their own recipe files")
    records = rec.load_all()
    for recipe in found:
        row = rec.from_recipe(recipe, args.intent)
        if args.map:
            row["map"] = args.map
        if args.video or args.transcript or args.seconds or args.judge:
            words = tr.drop_phantom_speech(tr.load_words(args.transcript)) if args.transcript else []
            cuts = frame = audio = None
            duration = args.seconds or (recipe.get("length") if isinstance(recipe.get("length"), (int, float)) else None)
            if args.video:
                from . import style
                m = style.measure(args.video, None)
                cuts, frame, audio, duration = m["cuts"], m["frame"], m["audio"], m["frame"]["seconds"]
            elif isinstance(recipe.get("cuts"), list):
                cuts = [float(c) for c in recipe["cuts"]]
            if duration is None:
                duration = words[-1].end if words else 0.0
            rec.measure(row, words, duration, cuts, frame, audio, _json_arg(args.judge, None))
        rec.save(row)
        print(rec.describe(row, records))


def cmd_record_post(args) -> None:
    from . import record as rec
    row = rec.load(args.id)
    p = rec.add_post(row, args.url, args.platform, args.trial, args.posted, args.version)
    rec.save(row)
    print(f"{row['id']}: noted on {p['platform']}{' as a trial' if p['trial'] else ''} at {p['posted']}. "
          f"Numbers are read at {', '.join(rec.AGES)} (`record-result`).")


def cmd_record_result(args) -> None:
    from . import record as rec
    row = rec.load(args.id)
    rec.add_result(row, {m: getattr(args, m) for m in rec.METRICS}, args.age, args.post)
    rec.save(row)
    print(rec.describe(row, rec.load_all()))


def cmd_dashboard(args) -> None:
    from . import dashboard
    dashboard.serve(".", args.port, not args.no_open)


def cmd_idea_inbox(args) -> None:
    from . import dashboard
    if args.do_import:
        made = dashboard.import_inbox()
        print(f"added {len(made)} ideas ({made[0]['id']} to {made[-1]['id']})" if made else "The idea inbox is empty.")
        return
    items = dashboard.inbox()
    print("\n".join(f"{i['added']}  {i['pillar']:<9} {i['title']}" for i in items) or "The idea inbox is empty.")


def cmd_stats_set(args) -> None:
    from . import dashboard
    acc = dashboard.set_account(".", args.platform, args.followers, args.date)
    row = acc[args.platform][-1]
    print(f"{args.platform}: {row['followers']:,} followers on {row['date']} ({len(acc[args.platform])} readings kept)")


def cmd_notes(args) -> None:
    from . import dashboard
    items = [n for n in dashboard.notes() if args.all or not n["reply"]]
    print("\n".join(f"{n['id']}  {n['at']}  {n['text']}" + (f"\n      answered: {n['reply']['text']}" if n["reply"] else "") for n in items)
          or "No notes waiting for an answer.")


def cmd_note_reply(args) -> None:
    from . import dashboard
    dashboard.reply_note(".", args.id, args.text)
    print(f"{args.id} answered; it shows under his note on the dashboard.")


def cmd_repost_done(args) -> None:
    from . import dashboard, ledger
    led = ledger.load()
    p = dashboard.mark_reposted(led, args.post, args.date)
    ledger.save(led)
    print(f"{args.post} noted as reposted on {p['reposted'][-1]}; it rests {dashboard.rest_days()} days before it is listed again.")


def cmd_asset_add(args) -> None:
    from . import assets
    a = assets.add(args.file, args.kind, args.title, type=args.type or "", tags=args.tags or "", people=args.people or "", url=args.url or "",
                   credit=args.credit or "", note=args.note or "", found_for=args.video or "", move=args.move)
    print(("already in the library: " if a.get("already") else "filed: ") + assets.line(a))
    if args.video and args.how:
        assets.use(a["id"], args.video, args.how, at=args.at)
        print(f"  use logged: {args.video}: {args.how}")
    elif not a.get("already"):
        print(f"  when a video uses it: stylebrain asset-use {a['id']} VIDEO --how \"how it was used\"")


def cmd_asset_find(args) -> None:
    from . import assets
    rows = assets.find(" ".join(args.words), kind=args.kind, type=args.type, tag=args.tag, person=args.person, unused=args.unused, video=args.video)
    if args.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        return
    if not rows:
        print("nothing in the library fits" if assets.load() else "the asset library is empty on this computer; `stylebrain asset-add FILE` files one")
        return
    print(f"{len(rows)} assets, least recently used first:")
    for a in rows:
        print("  " + assets.line(a))


def cmd_asset_show(args) -> None:
    from . import assets
    a = assets.get(args.id)
    f = assets.file_of(a)
    print(assets.line({**a, "uses": assets.uses_of(args.id)}))
    print(f"  file: {f.resolve() if f else 'not on this computer' + (' (on the ' + ', '.join(a['on']) + ': ' + a.get('origin', '') + ')' if a.get('on') else '')}")
    for k in ("url", "credit", "note", "found_for", "added"):
        if a.get(k):
            print(f"  {k.replace('_', ' ')}: {a[k]}")
    if a.get("people"):
        print(f"  shows: {', '.join(a['people'])}")
    for u in assets.uses_of(args.id):
        at = f" at {u['at']:.1f} s" if u.get("at") is not None else ""
        print(f"  used {u['date']} in {u['video']}{at}: {u.get('how') or '-'}")


def cmd_asset_use(args) -> None:
    from . import assets
    u = assets.use(args.id, args.video, args.how or "", at=args.at, when=args.date)
    print(f"logged: {u['video']} used {u['id']} ({u['kind']}) on {u['date']}" + (f": {u['how']}" if u["how"] else ""))


def cmd_asset_set(args) -> None:
    from . import assets
    print(assets.line(assets.set_fields(args.id, title=args.title, type=args.type, tags=args.tags, people=args.people, url=args.url,
                                        credit=args.credit, note=args.note)))


def cmd_asset_import(args) -> None:
    from . import assets
    r = assets.import_manifest(json.loads(Path(args.manifest).read_text(encoding="utf-8")))
    print(f"{r['video']}: {r['added']} assets filed, {r['already']} were already in the library, {r['uses']} uses logged")
    for line in r["problems"]:
        print(f"  problem: {line}")
    if r["problems"]:
        raise SystemExit(1)


def cmd_asset_videos(args) -> None:
    from . import assets
    rows = [v for v in assets.videos() if not args.video or v["video"] == assets.slug(args.video)]
    if not rows:
        print("no use is logged yet; `stylebrain asset-use ID VIDEO --how \"...\"` logs one")
    for v in rows:
        print(f"{v['video']} ({v['date']}):")
        for u in v["used"]:
            at = f" at {u['at']:.1f} s" if u.get("at") is not None else ""
            print(f"  {u['kind']:<10} {u['id']:<34} {u['title'][:40]}{at}" + (f": {u['how']}" if u.get("how") else ""))


def cmd_asset_check(args) -> None:
    from . import assets
    rows = assets.check()
    for r in rows:
        print((r["id"] + ": " if r["id"] else "") + r["problem"])
    n = assets.types()
    print("; ".join(f"{k}: {sum(v.values())}" for k, v in n.items()) + f"; {len(assets.uses())} uses logged")
    if rows:
        raise SystemExit(1)


def cmd_asset_export(args) -> None:
    from . import assets
    b = assets.export()
    Path(args.out).write_text(json.dumps(b, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {len(b['assets'])} assets, {len(b['songs'])} songs and {len(b['uses'])} uses (no media), for `asset-merge` on another computer")


def cmd_asset_merge(args) -> None:
    from . import assets
    r = assets.merge(json.loads(Path(args.bundle).read_text(encoding="utf-8")))
    print(f"took in {r['assets']} new assets, {r['songs']} new songs and {r['uses']} new uses" + (f" ({r['renamed']} given a new id, theirs was taken)" if r["renamed"] else ""))


def cmd_dashboard_data(args) -> None:
    from . import dashdata
    few = lambda names: (": " + ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")) if names else ""      # noqa: E731
    if args.action == "push":
        r = dashdata.push(args.folder)
        print(f"sent {len(r['sent'])} files to {args.folder}{few(r['sent'])}; {r['same']} were already there")
        if r["kept"]:
            print(f"left alone, the shared copy is newer (pull first){few(r['kept'])}")
    elif args.action == "pull":
        r = dashdata.pull(args.folder, dry=args.dry_run)
        print(("would take" if args.dry_run else "took") + f" in {len(r['new'])} new files{few(r['new'])}; replaced {len(r['replaced'])}{few(r['replaced'])}; "
              f"{r['same']} the same; {len(r['mine_newer'])} newer here{few(r['mine_newer'])}")
        if r["assets"]:
            a = r["assets"]
            print(f"media library: {a['assets']} new assets, {a['songs']} new songs, {a['uses']} new uses")
        if r["aside"]:
            print(f"the replaced copies are kept in {r['aside']}")
    elif args.action == "status":
        r = dashdata.status(args.folder)
        print(f"{r['same']} files the same; only here {len(r['only_here'])}{few(r['only_here'])}; only in {args.folder} {len(r['only_there'])}{few(r['only_there'])}; "
              f"different {len(r['differ'])}{few(r['differ'])}; the shared folder holds {r['bytes'] / 1e6:.1f} MB")
    elif args.action == "pack":
        made = dashdata.pack(args.folder, args.out or args.folder, args.max_mb)
        print(f"packed {args.folder} into {len(made)} zips: " + ", ".join(str(m) for m in made))
    else:
        if not args.zips:
            raise EditError("name the zips: dashboard-data unpack FOLDER --zips A.zip B.zip")
        print(f"unpacked {dashdata.unpack(args.zips, args.folder)} files into {args.folder}; now `dashboard-data pull {args.folder}`")


def cmd_idea_model(args) -> None:
    from . import ideascore, inspiration, outliers
    if args.show:
        m = ideascore.load(".")
        print(ideascore.model_text(m) if m else "No idea model on this computer yet. `stylebrain idea-model` trains one from the creator database.")
        return
    db = inspiration._db(outliers.root("."))
    if db is None:
        raise EditError("no creator database here (universe.db); run `creator-round` on his Mac first")
    try:
        m = ideascore.train(db)
    finally:
        db.close()
    print(f"saved {ideascore.save('.', m)}")
    print(ideascore.model_text(m))


def cmd_idea_score(args) -> None:
    from . import content, ideascore, ideaview
    data = ideascore.videos(".")
    model = ideascore.load(".")
    if args.text:
        ideas = [{"id": "text", "title": args.text}]
    else:
        plan = content.Plan(".")
        ideas = [plan.idea(i) for i in args.ids] if args.ids else [i for i in plan.ideas if i["status"] in ("idea", "planned")]
    reads = [(i, ideascore.read(".", i, data, model)) for i in ideas]
    if args.ids or args.text:
        for i, r in reads:
            print(ideascore.read_text(i, r))
            if args.plan and i["id"] != "text":
                print()
                print(ideaview.text(ideaview.view(".", i["id"])))
        return
    reads.sort(key=lambda ir: -(ir[1]["verdict"]["times"] or 0))
    for i, r in reads[:args.top]:
        print(f"{r['verdict']['text']:<22} {i['id']:<6} {i['title'][:80]}")


def cmd_inspiration(args) -> None:
    from . import inspiration
    if args.note is not None or args.save or args.unsave:
        key = inspiration.find(".", args.key or "")["key"] if args.key else None
        if not key:
            raise EditError("name the reel: inspiration --key ID --save | --unsave | --note TEXT")
        if args.note is not None:
            inspiration.note(".", key, args.note)
        if args.save or args.unsave:
            inspiration.save(".", key, bool(args.save))
        print(f"kept for {key}: {inspiration.saves('.').get(key) or 'nothing'}")
        return
    d = inspiration.feed(".", q=args.q or "", saved=args.saved, studied=args.studied, days=args.days, sort=args.sort, top=args.top)
    print(f"{d['found']} reels fit ({d['counts']['all']} in the feed, {d['counts']['saved']} saved by him, {d['counts']['studied']} studied)")
    print(inspiration.text(d["rows"], args.top))


def cmd_creator_views(args) -> None:
    from . import analytics
    if args.take:
        data = json.loads(Path(args.take).read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else data.get("items") or data.get("videos") or []
        rows = [{"id": r.get("id"), "views": r.get("views") or (r.get("details") or {}).get("view_count_int") or r.get("view_count_int")} for r in rows]
        print(f"kept {analytics.add_readings(rows, args.day)} view counts from {args.take}")
        return
    them = [t for t in analytics.theirs() if not args.creator or t["creator"] in args.creator]
    ids = [t["link"].rsplit("/", 1)[-1].replace("watch?v=", "") for t in sorted(them, key=lambda t: -t["views"])][:args.limit or None]
    rows, failed = analytics.fetch_views(ids, pause=args.pause, log=print)
    kept = analytics.add_readings(rows, args.day)
    print(f"read {kept} of {len(ids)} view counts from YouTube and kept them in data/creator-study/views.json" + (f"; {len(failed)} would not read" if failed else "")
          + ". The Analytics page's Moving now chart reads them; commit the file.")


def cmd_reel_measure(args) -> None:
    from . import analytics
    files = []
    for f in args.files:
        p = Path(f)
        files += sorted(x for x in p.iterdir() if x.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm"}) if p.is_dir() else [p]
    r = analytics.measure_all(files, post=args.post, again=args.again)
    print(f"measured {len(r['made'])} reels (length, cuts a minute, first cut); {r['total']} of his posts are measured now. The Analytics page reads them.")
    if r["unknown"]:
        print(f"could not tell which post these are (name the post with --post ID): {', '.join(r['unknown'][:10])}")
    for line in r["failed"]:
        print(f"  would not read: {line}")


def cmd_asset_previews(args) -> None:
    from . import assets
    r = assets.make_previews(only_missing=not args.all)
    print(f"made {len(r['made'])} moving previews of clips in the media library ({r['skipped']} were there already)" + (": " + ", ".join(r["made"][:8]) if r["made"] else ""))
    for line in r["failed"]:
        print(f"  would not read: {line}")


def cmd_asset_thumbs(args) -> None:
    from . import assets
    made = assets.fetch_thumbs()
    print(f"fetched {len(made)} pictures from source links for assets whose file is on another computer" + (": " + ", ".join(made) if made else ""))


def cmd_research_log(args) -> None:
    from . import research
    r = research.log(args.stream, args.summary, findings=args.finding or (), videos=args.video or (), report=args.report or "", at=args.at)
    print(f"logged a {r['stream']} run at {r['at']}: {r['summary']}")


def cmd_research_runs(args) -> None:
    from . import research
    for s in research.streams():
        print(f"{s['name']}: " + (f"last ran {s['ago']} ({s['last']}), {s['runs']} runs known" if s["last"] else "no run recorded"))
        for r in s["latest"][: args.last]:
            print(f"    {r['at'][:16]}  {r['summary'][:110]}")


def cmd_effect_previews(args) -> None:
    from . import dashboard
    if args.photo:
        from . import lightfx
        n = lightfx.draw_previews(args.photo, dashboard.home(".") / "effects", only_missing=not args.all)
        print(f"drew {n} light, lens and grade pictures from {args.photo}")
        if args.photo_only:
            return
    if not args.clips_only:
        n = dashboard.draw_effect_previews(".", only_missing=not args.all)
        print(f"drew {n} effect pictures into library/dashboard/effects")
    r = dashboard.draw_effect_clips(".", only_missing=not args.all, only=set(args.only) if args.only else None)
    print(f"rendered {r['made']} moving previews over the example footage (library/dashboard/example-a.mp4, example-b.mp4); "
          f"{len(r['failed'])} would not render; {r['skipped']} effects are cutting moves with nothing to render. "
          "The dashboard's Effects page plays them on hover.")


def cmd_records(args) -> None:
    from . import record as rec
    rows = rec.load_all()
    if args.id:
        row = rec.load(args.id)
        print(json.dumps(row, indent=2, ensure_ascii=False) if args.json else rec.describe(row, rows))
    elif args.csv:
        Path(args.csv).write_text(rec.to_csv(rows))
        print(f"{len(rows)} rows written to {args.csv}")
    elif args.due:
        owed = [d for r in rows for d in rec.due(r)]
        print("\n".join(f"{d['id']}: {d['platform']} {d['post']} at {d['age']}" for d in owed) or "No readings owed.")
    else:
        print(json.dumps([rec.row(r, rows) for r in rows], indent=2) if args.json else rec.listing(rows))


def cmd_intents(args) -> None:
    from . import intent as it
    if args.calibration:
        print(it.format_calibration(it.calibration()))
        return
    print(json.dumps(it.load(), indent=2) if args.json else it.listing())


def cmd_verdict(args) -> None:
    from . import intent as it
    machine = None
    if args.score_json:
        data = json.loads(Path(args.score_json).read_text())
        machine = data.get("lens") or {"total": data["total"], "tier": it.tier_of(data["total"])}
    from . import record as rec
    row = rec.load(args.video) if rec.path(args.video).exists() else None
    if row and not machine and row.get("score"):
        machine = {"total": row["score"]["lens_total"], "tier": row["score"]["tier"]}
    v = it.add_verdict(args.video, args.tier, args.words or "", args.intent or (row or {}).get("intent"), machine, args.said)
    if row:
        row["verdict"] = {k: v[k] for k in ("tier", "said", "words") if k in v}
        rec.save(row)
    print(f"logged: {v['video']} is a {v['tier']} as {v['intent']}"
          + (f"; the machine said {machine['tier']} ({machine['total']})" if machine else "") + ". " + it.format_calibration(it.calibration()))


def _json_arg(text: str | None, default):
    if not text:
        return default
    return json.loads(Path(text[1:]).read_text() if text.startswith("@") else text)


def _clip_inputs(args) -> tuple[list, float, list | None]:
    words = tr.drop_phantom_speech(tr.load_words(args.transcript))
    cuts, duration = None, getattr(args, "seconds", None)
    if getattr(args, "video", None):
        from . import style
        m = style.measure(args.video, None)
        cuts, duration = m["cuts"], m["frame"]["seconds"]
    if duration is None:
        duration = words[-1].end if words else 0.0
    return words, duration, cuts


def cmd_hook_check(args) -> None:
    from . import story
    words, duration, cuts = _clip_inputs(args)
    found = story.hook_check(words, duration, cuts, _json_arg(args.judge, {}))
    if args.json:
        print(json.dumps(story.to_json(found), indent=2))
        return
    serious = [f for f in found if f.serious]
    print(f"{len(serious)} hook problems" + (f", {len(found) - len(serious)} things to check by eye" if len(found) > len(serious) else "") + ":")
    for f in found:
        print(f.line())


def cmd_loop_check(args) -> None:
    from . import story
    words = tr.drop_phantom_speech(tr.load_words(args.transcript)) if args.transcript else []
    gap = dark = level = None
    silent = False
    duration = args.seconds
    if args.video:
        import numpy as np

        from .media import has_audio, info, read_frame, run
        duration = info(args.video).duration
        first, last = (read_frame(args.video, t, width=64).astype(float) for t in (0.0, max(duration - 0.08, 0.0)))
        gap, dark = float(np.abs(first - last).mean() / 255.0), bool(last.mean() < 12)
        silent = not has_audio(args.video)
        if not silent:
            err = run(["ffmpeg", "-v", "info", "-nostats", "-ss", f"{max(duration - 0.25, 0):.3f}", "-i", args.video,
                       "-vn", "-af", "volumedetect", "-f", "null", "-"], text=True).stderr
            m = re.search(r"mean_volume: (-?[0-9.]+) dB", err)
            level = float(m.group(1)) if m else None
    if duration is None:
        if not words:
            raise EditError("loop-check needs --video, --transcript, or both")
        duration = words[-1].end
    found = story.loop_check(words, duration, gap, bool(dark), level)
    if args.json:
        print(json.dumps(story.to_json(found), indent=2))
        return
    serious = [f for f in found if f.serious]
    print(f"{len(serious)} thing(s) that break the loop" if serious else "Nothing breaks the loop at the seam.")
    for f in found:
        print(f.line())
    if not args.video:
        print("    No video given: the last frame and the sound at the end were not checked.")
    elif silent:
        print("    This file has no sound track: the sound at the end was not checked.")


def cmd_loop_trim(args) -> None:
    from .autopilot import timeline_words
    store = _store(args); edit = store.load()
    words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
    if not words:
        raise EditError("no words of that transcript are left in the edit")
    end = min(edit.duration, round((words[-1].end + args.air) * edit.fps))
    if edit.duration - end < 2:
        print("it already ends on the last word; nothing changed")
        return
    _save(store, edit, edit.remove_range(end, edit.duration),
          f"end {args.air:g}s after the last word (\"{words[-1].text.strip()}\") so it runs into the opening")


def cmd_beats(args) -> None:
    from . import story
    words, duration, _ = _clip_inputs(args)
    try:
        bm = story.beat_map(words, duration, _json_arg(args.beats, None), _json_arg(args.questions, None), args.limit)
    except ValueError as e:
        raise EditError(str(e)) from e
    print(json.dumps(bm.to_dict(), indent=2) if args.json else bm.text())


def cmd_hooks(args) -> None:
    from . import story
    if args.examples is not None or args.niche:
        kind = args.examples or None
        try:
            found = story.proven_examples(kind, args.niche, limit=args.limit)
        except ValueError as e:
            raise EditError(str(e)) from e
        if not found:
            print("no researched examples" + (f" of {kind}" if kind else "") + (f" in {args.niche}" if args.niche else "")
                  + " (library/hooks/patterns.json)")
            return
        lib = story.hook_library().get("patterns", {})
        if kind and lib.get(kind, {}).get("why"):
            print(f"{kind}: {lib[kind]['why']}")
            for t in lib[kind].get("for_michael", []):
                print(f"  for you: {t}")
        for e in found:
            views = f"{e['views']:,}" if e.get("views") else "?"
            print(f"  {views:>12} views  [{e['type']}] {e['title']}  ({e.get('creator', '')}, {e.get('niche', '')})")
            if e.get("opening"):
                print(f"               opens: \"{e['opening']}\"")
        return
    if args.spoken is None:
        print("Hook types (write three options, each a different type):")
        lib = story.hook_library().get("patterns", {})
        for key, (what, example) in story.HOOK_TYPES.items():
            n = len(lib.get(key, {}).get("examples", []))
            print(f"  {key:<11}{what}. e.g. \"{example}\"" + (f"  [{n} proven]" if n else ""))
        print("Proven examples with views: stylebrain hooks --examples TYPE [--niche powerlifting]")
        return
    kinds = story.classify_hook(args.spoken)
    print("type: " + (", ".join(kinds) if kinds else "none of the hook types; it may not hook at all"))
    lay = story.hook_layers(args.spoken)
    print(f"layers: {lay['layers']} of {len(story.HOOK_LAYERS)} (" + (", ".join(lay["have"]) or "none") + ")")
    for a in lay["add"]:
        print(f"  could add {a}")
    tq = story.three_questions(args.spoken)
    print(f"three questions (its.normss): {tq['count']} of 3 answered ("
          + (", ".join(story.THREE_QUESTIONS[k][0] for k, ok in tq["answered"].items() if ok) or "none") + ")")
    for a in tq["add"]:
        print(f"  answer {a}")
    problems = story.check_hook_option(args.spoken, args.text or "")
    print("hook ok" if not problems else "\n".join(f"  {p}" for p in problems))


def cmd_retention(args) -> None:
    from . import story
    raw = _json_arg(args.points, None)
    if not raw:
        raise EditError('give the curve as JSON or @file: [[0, 100], [3, 72], [10, 60], ...] (seconds, % watching)')
    pts = [(p["t"], p["v"]) if isinstance(p, dict) else (p[0], p[1]) for p in raw]
    try:
        d = story.retention_diagnosis(pts, args.seconds)
    except ValueError as e:
        raise EditError(str(e)) from e
    if args.json:
        print(json.dumps(d, indent=2)); return
    print(f"kept to the end: {d['kept_to_end']:.0%}")
    for k in story.RETENTION_PARTS:
        print(f"  {k:<8} lost {d['lost'][k]:.0%}")
    print("fix " + d["fix"] if d["worst"] else d["fix"])


def cmd_script_check(args) -> None:
    from . import story
    if args.questions or not args.script:
        for key, text in story.STORY_QUESTIONS.items():
            print(f"  {key}: {text}")
        return
    from . import box
    raw = Path(args.script).read_text()
    text = box.spoken(raw)
    if args.intent:
        from . import intent as intent_mod
        if args.intent not in intent_mod.names():
            raise EditError(f"unknown intent {args.intent!r}; use {', '.join(intent_mod.names())}")
    out = story.check_script(text, intent=args.intent, order=args.pain_value_cta)
    from . import knowledge as kb
    out["rule_breaks"] = kb.check_text(text, "script")
    out["notes"] = list(out.get("notes", [])) + [f"breaks his rule {b['id']}: {b['rule']} (found: {', '.join(b['found'])})"
                                                  for b in out["rule_breaks"]]
    from . import box
    out["voice"] = box.voice_check(text)
    out["loops"] = box.loop_check(raw)
    out["notes"] += out["loops"]
    out["notes"] += [f"reads as machine-written, line {v['line']}: {v['tell']} ({v['found']})" for v in out["voice"]]
    if args.story:
        try:
            out["story_points"] = story.story_points(_json_arg(args.story, {}))
        except ValueError as e:
            raise EditError(str(e)) from e
    if args.json:
        print(json.dumps(out, indent=2))
        return
    print(f"{out['lines']} lines, about {out['seconds']:.0f}s spoken, sentences average {out['average_sentence_words']} words")
    if "story_points" in out:
        print(f"story {out['story_points']:g} / 25" + ("" if out["story_points"] >= 20 else ": under 20, rework the story before the lines"))
    print("\n".join(f"  {n}" for n in out["notes"]) if out["notes"] else "  no problems measured")
    # Story Loop, second half (DM reel #34): the first line is tested, not guessed. Three openings go out as
    # trial reels of the finished video and the one with the best hold wins.
    print("  then test three first lines as trial reels: stylebrain trial-suggest FINAL.mp4 --reel NAME "
          "--hook \"first line A\" --hook \"first line B\" (the control keeps the original)")


def cmd_unslop(args) -> None:
    from . import unslop
    r = unslop.lint(args.file)
    print(json.dumps(r, indent=2) if args.json else unslop.format_report(r))


def cmd_clip_add(args) -> None:
    from . import learn
    words = tr.load_words(args.transcript) if args.transcript else []
    judge = json.loads(Path(args.judge[1:]).read_text() if args.judge and args.judge.startswith("@") else args.judge or "{}")
    cuts = frame = audio = colour = None
    duration = args.seconds
    if args.video:
        from . import style
        m = style.measure(args.video, None)
        cuts, frame, audio, colour, duration = m["cuts"], m["frame"], m["audio"], m["colour"], m["frame"]["seconds"]
    outcome = {k: getattr(args, k) for k in ("views", "subscribers", "retention", "swiped_away", "reach", "likes",
                                             "comments", "shares", "saves") if getattr(args, k) is not None}
    if duration is None and words:
        duration = words[-1].end
    if duration is None:
        if not outcome and args.age_days is None:
            raise EditError("give --video or --transcript to measure the clip, or results such as --views or --likes")
        attrs = {}  # results only: update what happened to a clip already in the set
    else:
        attrs = learn.attributes(words, duration, cuts, frame, audio, colour, judge)
    if args.age_days is not None:
        attrs["age_days"] = args.age_days
    path = learn.add(args.id, attrs, outcome, args.about or "", args.mine)
    print(f"saved {path}")


def cmd_clip_import(args) -> None:
    from . import learn
    ids = learn.import_analytics(args.csv, args.subscribers, reels_only=not args.all_posts)
    need = [c["id"] for c in learn.load_all() if c["id"] in ids and learn.unmeasured(c)]
    print(f"{len(ids)} clips read from the analytics file; {len(need)} still need attributes (clip-add ID --video ...)")


def cmd_clip_list(args) -> None:
    from . import learn
    clips = learn.load_all()
    for c in clips:
        o = c["outcome"]
        print(f"{c['id']:<16}{'mine ' if c.get('mine') else '     '}{len(c['attributes']):>3} attributes  "
              f"views {o.get('views', '-')}  {c.get('about', '')[:50]}")
    print(f"{len(clips)} clips")


def cmd_clip_pull(args) -> None:
    from . import learn
    print(f"took {learn.pull(args.folder)} clip records into the learning set")


def cmd_learn(args) -> None:
    from . import learn
    within = True if args.within else False if args.mixed else None
    clips = learn.load_all()
    if args.records:
        from . import record as rec
        clips = rec.as_clips(rec.load_all()) + ([] if args.records == "only" else clips)
    result = learn.fit(clips, args.target, only_mine=args.mine, within=within)
    print(json.dumps(result, indent=2) if args.json else learn.report(result))


def cmd_clip_tag(args) -> None:
    from . import learn
    if args.questions:
        for key, text in learn.TAG_HELP.items():
            print(f"  {key}: {text}")
            if key in learn.TAGS:
                print(f"    answer with exactly one of: {', '.join(learn.TAGS[key])}")
        print("  The rest are true or false. Leave out anything you cannot tell.")
        print("  Tag from the video and words only, before seeing any results.")
        return
    if not args.id or not args.tags:
        raise EditError("give a clip id and --tags as JSON, or --questions")
    attrs = learn.tag_attributes(_json_arg(args.tags, {}))
    if not any(c["id"] == args.id for c in learn.load_all()):
        raise EditError(f"no clip {args.id!r} in the learning set")
    learn.add(args.id, attrs)
    print(f"tagged {args.id}: " + ", ".join(k[4:] for k, v in attrs.items() if v))


def cmd_backtest(args) -> None:
    from . import learn
    b = learn.backtest(learn.load_all(), args.target, args.first, args.step, args.top, only_mine=not args.everyone)
    print(json.dumps(b, indent=2) if args.json else learn.backtest_report(b))


def cmd_sfx_basics(args) -> None:
    from . import sfx
    for i in sfx.make_basics():
        print(f"  {i['file']}: {', '.join(i['tags'])}")


def cmd_sfx_add(args) -> None:
    from . import sfx
    i = sfx.add(args.file, args.tags.split(","), args.licence, args.source or "", args.credit or "")
    print(f"added {i['file']} ({i['seconds']:g}s): {', '.join(i['tags'])}")


def cmd_sfx_list(args) -> None:
    from . import sfx
    for i in sfx.load():
        print(f"  {i['file']:<40}{i['seconds']:>6g}s  {i['licence']:<10}{', '.join(i['tags'])}")


def cmd_sfx_fetch(args) -> None:
    from . import sfx
    added, skipped = sfx.fetch(args.query, (args.tags or args.query).split(","), args.count, args.max_seconds,
                                licence=args.licence)
    for i in added:
        print(f"  added {i['file']} ({i['seconds']:g}s, licence {i['licence']}) from {i['source']}")
    for line in skipped:
        print(f"  skipped {line}")
    print(f"{len(added)} added, {len(skipped)} skipped")


def cmd_sfx_place(args) -> None:
    from . import sfx
    store = _store(args); edit = store.load()
    at = parse_time(args.at, edit.fps)
    sound = sfx.sound_for(edit, args.tag, at, args.name or f"{args.tag}@{args.at}", args.gain, safe_only=args.ad,
                          on_hit=not args.from_start)
    _save(store, edit, edit.add_sound(sound), f"place sound {args.tag!r} at {args.at}")


def cmd_sfx_auto(args) -> None:
    from . import sfx
    store = _store(args); edit = store.load()
    words = None
    if args.transcript:
        from .autopilot import timeline_words
        words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
    from . import rules
    args.gain, args.per_minute = rules.pick(args.gain, "sound_gain"), rules.pick(args.per_minute, "sounds_per_minute")
    try:
        beats = tuple(parse_time(b, edit.fps) / edit.fps for b in args.beats.split(",")) if args.beats else ()
    except EditError:
        raise EditError("--beats is a list of times, such as 12.5,31") from None
    new, lines = sfx.auto_place(edit, words, tuple(args.on.split(",")), args.gain, args.duck, args.min_cut_gap,
                                 safe_only=args.ad, per_minute=args.per_minute, beats=beats)
    if not lines:
        print("nothing to place sounds on")
        return
    _save(store, edit, new, f"place {sum(x.name.startswith('auto:') for x in new.sounds)} sounds automatically")
    for line in lines:
        print("  " + line)


def cmd_sfx_remove(args) -> None:
    store = _store(args); edit = store.load()
    prefix = "" if args.name == "all" else "auto:" if args.name == "auto" else args.name
    new = edit.remove_sounds(prefix)
    _save(store, edit, new, f"remove {len(edit.sounds) - len(new.sounds)} sounds")


def _focus(text: str | None) -> tuple[float, float]:
    if not text:
        return (0.5, 0.5)
    try:
        x, y = (float(v) for v in text.split(","))
    except ValueError:
        raise EditError("--focus is two fractions, like 0.5,0.3") from None
    return x, y


def _report(stills, what: str) -> None:
    print(f"{len(stills)} {what}:")
    for s in stills:
        print(f"  {s.path}  {s.width}x{s.height}")
        for problem in s.problems:
            print(f"    problem: {problem}")


def cmd_social_sizes(args) -> None:
    from . import social
    for sz in social.SIZES.values():
        x, y, w, h = sz.safe
        print(f"  {sz.name:10} {sz.width}x{sz.height}  text inside x {x}-{x + w}, y {y}-{y + h}  ({sz.about})")


def cmd_social_photo(args) -> None:
    from . import social
    s = social.photo(args.source, args.out, args.size, args.look, args.text or "", args.place, _focus(args.focus))
    _report([s], "image")


def cmd_social_carousel_draft(args) -> None:
    from . import social
    words = tr.load_words(args.transcript)
    slides = social.carousel_draft(words, args.video, args.hook, args.cta, args.max_words, args.max_ideas,
                                   social.brand())
    social.save_plan(args.out, slides, look=args.look or "", size="portrait")
    print(f"{len(slides)} slides drafted from what was said, saved to {args.out}. Rewrite the text, then render:")
    for n, s in enumerate(slides, 1):
        print(f"  {n:2}. [{s.kind}] {s.text}")
    for problem in social.check_carousel(slides):
        print(f"  problem: {problem}")


def cmd_social_carousel(args) -> None:
    from . import social
    slides, data = social.load_plan(args.plan)
    for problem in social.check_carousel(slides):
        print(f"problem: {problem}")
    stills = social.render_carousel(slides, args.out, args.look or data.get("look") or None,
                                    data.get("size", "portrait"))
    social.contact([s.path for s in stills], Path(args.out) / "overview.jpg")
    _report(stills, "slides")


def cmd_social_covers(args) -> None:
    from . import social
    times = [_secs(t) for t in args.at.split(",")] if args.at else None
    stills = social.covers(args.video, args.title, args.out, args.count, args.look, args.thumbnail, times)
    _report(stills, "covers (each cover_N.jpg has a cover_N_grid.jpg showing the profile grid crop)")


def cmd_social_stories(args) -> None:
    from . import social
    stories = social.story_suggestions(args.hook, args.video, args.topic or "", args.cta, social.brand())
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "stories.json").write_text(json.dumps([s.to_dict() for s in stories], indent=2) + "\n")
    stills = social.render_stories(stories, args.out, args.look)
    for s, st in zip(stories, stills):
        print(f"  day +{s.day:g} {s.kind}: \"{social.plain(s.text)}\"  sticker: {s.sticker}")
        print(f"     {st.path}" + "".join(f"\n     problem: {p}" for p in st.problems))


def cmd_social_package(args) -> None:
    from . import social
    words = tr.load_words(args.transcript)
    out = args.out or str(Path("library") / "social" / args.name)
    r = social.package(args.video, words, args.title, out, args.hook, args.look, args.topic or "", args.cta,
                       args.caption or "", args.thumbnail)
    count = lambda f: sum(len(p["files"]) if f == "cover" else 1 for p in r["posts"] if p["format"] == f)  # noqa: E731
    print(f"package {r['name']!r} in {out}: {count('cover')} cover options, a carousel of {count('carousel') and len(next(p for p in r['posts'] if p['format'] == 'carousel')['files'])} slides, {count('story')} stories")
    for problem in r["problems"]:
        print(f"  problem: {problem}")
    print(f"  look at {out}/carousel_overview.jpg, covers_overview.jpg and stories_overview.jpg")

# ----- content plan: ideas, series, calendar, weekly plans, shoot lists (nothing ever posts)

def _plan():
    from .content import Plan
    return Plan()


def _kv(pairs) -> dict:
    out = {}
    for item in pairs or []:
        if "=" not in item:
            raise EditError(f"expected KEY=VALUE, got {item!r}")
        k, v = item.split("=", 1)
        out[k.strip()] = None if v.strip().lower() in ("", "none", "null") else v.strip()
    return out


def cmd_idea_add(args) -> None:
    plan = _plan()
    i = plan.add_idea(args.title, args.pillar, format=args.format, hook=args.hook, series=args.series,
                      cta=args.cta, source=args.source, location=args.location,
                      shots=[s.strip() for s in (args.shots or "").split(";") if s.strip()],
                      note=args.note, score=args.score, draft=args.draft, hold=args.hold,
                      hook_type=args.hook_type, topic=args.topic, pace=args.pace, goal=args.goal, bet=args.bet,
                      intent=args.intent)
    plan.save()
    ep = f", episode {i['episode']} of {i['series']}" if i["series"] else ""
    print(f"{i['id']}: {i['title']} ({i['format']}, {i['pillar']}{ep})")
    from . import knowledge as kb
    for b in kb.check_text("\n".join(x for x in (args.title, args.hook, args.note) if x), "idea"):
        print(f"  WARNING, breaks his rule {b['id']}: {b['rule']} (found: {', '.join(b['found'])})")


def cmd_idea_import(args) -> None:
    plan = _plan()
    items = json.loads(Path(args.file).read_text())
    made = plan.import_ideas(items if isinstance(items, list) else items.get("ideas", []), source=args.source)
    plan.save()
    print(f"added {len(made)} ideas ({made[0]['id']} to {made[-1]['id']})" if made else "no ideas in the file")


def cmd_idea_list(args) -> None:
    plan = _plan()
    ideas = [i for i in plan.ideas if (not args.status or i["status"] == args.status)
             and (not args.pillar or i["pillar"] == args.pillar) and (not args.format or i["format"] == args.format)]
    if args.json:
        print(json.dumps(ideas, indent=2)); return
    for i in ideas:
        when = plan._first_date(i["id"]) or "-"
        print(f"{i['id']:<5}{i['status']:<10}{i['format']:<10}{i['pillar']:<9}{when:<11}{i['title']}"
              + (f"  [{i['series']} #{i['episode']}]" if i["series"] else "")
              + (f"  score {i['score']:g}" if i["score"] is not None else "")
              + (f"  on hold: {i['hold']}" if i.get("hold") else ""))
    print(f"{len(ideas)} ideas")


def cmd_idea_set(args) -> None:
    plan = _plan()
    fields = _kv(args.set)
    if args.status:
        fields["status"] = args.status
    if not fields and not args.add_note:
        raise SystemExit("nothing to change: give --status, --set KEY=VALUE or --add-note TEXT")
    i = plan.set_idea(args.id, **fields)
    if args.add_note:
        plan.add_note(args.id, args.add_note)
    plan.save()
    done = [f"{k} = {i[k]}" for k in fields] + (["note += " + args.add_note.strip()] if args.add_note else [])
    print(f"{i['id']}: " + ", ".join(done))


def cmd_series_add(args) -> None:
    plan = _plan()
    plan.add_series(args.key, args.name, args.premise)
    plan.save()
    print(f"series {args.key!r}: {args.name}")


def cmd_series_list(args) -> None:
    for s in _plan().series_view():
        print(f"{s['key']}: {s['name']} ({len(s['episodes'])} episodes)\n  {s['premise']}")
        for e in s["episodes"]:
            print(f"  #{e['episode']} {e['id']} {e['status']:<9}{e['date'] or '-':<11}{e['title']}")


def cmd_plan_settings(args) -> None:
    plan = _plan()
    st = plan.settings
    for k, v in _kv(args.set).items():
        group, _, key = k.partition(".")
        if group in ("volume", "pillars") and key:
            if v is None:
                st[group].pop(key, None)
            else:
                st[group][key] = float(v)
        elif group in st and not key:
            if isinstance(st[group], bool):
                st[group] = str(v).lower() in ("1", "true", "yes", "on")
            else:
                st[group] = float(v) if isinstance(st[group], float) else int(v)
        else:
            raise EditError(f"unknown setting {k!r} (try volume.reel=7, pillars.run=0.2, coaching_per_week=2)")
    plan.save()
    print(json.dumps(st, indent=2))


def cmd_plan_week(args) -> None:
    from .content import format_rows
    plan = _plan()
    result = plan.propose_week(args.week)
    plan.save()
    print(f"Proposed {len(result['posts'])} posts for the week of {result['week']}. Nothing is final until "
          f"`plan-approve {result['week']}`, and nothing posts by itself.")
    print(format_rows(plan.rows(result["week"], 7)))
    for s in result["shortfalls"]:
        print(f"backlog short: {s}")


def cmd_plan_stories(args) -> None:
    from .content import format_stories
    plan = _plan()
    out = plan.plan_stories(args.week)
    plan.save()
    print(json.dumps(out, indent=2) if args.json else format_stories(out))


def cmd_stories(args) -> None:
    from .content import format_stories
    out = _plan().stories(args.start, args.days)
    print(json.dumps(out, indent=2) if args.json else format_stories(out))


def cmd_story_add(args) -> None:
    plan = _plan()
    f = plan.add_story(args.date, args.text, kind=args.kind, sticker=args.sticker or "", when=args.when)
    plan.save()
    print(f"added a {f['kind']} story on {args.date}")


def cmd_plan_approve(args) -> None:
    plan = _plan()
    done = plan.approve_week(args.week)
    plan.save()
    print(f"approved {len(done)} posts")


def cmd_calendar(args) -> None:
    from .content import format_rows, to_html
    plan = _plan()
    if args.html:
        Path(args.html).write_text(to_html(plan, args.start, args.days))
        print(f"wrote {args.html}")
    elif args.json:
        print(json.dumps(plan.rows(args.start, args.days), indent=2))
    else:
        print(format_rows(plan.rows(args.start, args.days)))


def cmd_post_add(args) -> None:
    plan = _plan()
    p = plan.schedule(args.idea, args.date, cta=args.cta,
                      platforms=args.platforms.split(",") if args.platforms else None)
    plan.save()
    print(f"{p['id']}: {args.idea} on {p['date']} to {', '.join(p['platforms'])}, cta {p['cta']}")


def cmd_post_set(args) -> None:
    plan = _plan()
    p = plan.set_post(args.id, date=args.date, cta=args.cta, status=args.status,
                      platforms=args.platforms.split(",") if args.platforms else None)
    plan.save()
    print(f"{p['id']}: {p['date']}, {', '.join(p['platforms'])}, cta {p['cta']}, {p['status']}")


def cmd_post_result(args) -> None:
    plan = _plan()
    p = plan.record_result(args.id, url=args.url, platform=args.platform, views=args.views, reach=args.reach, likes=args.likes,
                           comments=args.comments, saves=args.saves, sends=args.sends, follows=args.follows,
                           enquiries=args.enquiries)
    plan.save()
    print(f"{p['id']}: {p['status']}" + (f", {p['url']}" if p["url"] else "")
          + "".join(f", {k} {v:g}" for k, v in p["results"].items()))


def cmd_social_import(args) -> None:
    plan = _plan()
    made = plan.import_social(json.loads(Path(args.package).read_text()), args.reel)
    plan.save()
    for p in made:
        print(f"{p['id']}: {p['format']} on {p['date']} ({plan.idea(p['idea'])['title']}), cta {p['cta']}")
    print(f"placed {len(made)} posts around {args.reel}")


def cmd_crosspost(args) -> None:
    from . import crosspost
    plan = _plan()
    chapter_list = None
    if args.chapters_from:
        from . import longform
        edit = Store(args.chapters_from).load()
        report = longform.check_chapters(_chapter_items(edit), edit.duration / edit.fps)
        if report.problems:
            raise EditError("the chapters of " + args.chapters_from + " need fixing first: " + "; ".join(report.problems))
        chapter_list = [{"at": line.split(" ", 1)[0], "label": line.split(" ", 1)[1]} for line in report.lines]
    r = crosspost.make(plan, args.post, video=args.video, long_video=args.long_video, transcript=args.transcript,
                       out_dir=args.out, chapter_list=chapter_list)
    plan.save()
    print(f"{r['post']} ({r['title']}, {r['date']}): {len(r['versions'])} versions in {r['dir']}")
    for v in r["versions"]:
        state = "ready" if not v["problems"] else f"{len(v['problems'])} to fix"
        print(f"  {v['platform']:<15}{state:<10}{r['dir']}/{v['platform']}.txt")
        for p in v["problems"]:
            print(f"      fix: {p}")
    print("drafts only: rewrite them in his voice before he sees them; nothing was posted")


def cmd_crosspost_week(args) -> None:
    from . import crosspost
    plan = _plan()
    rows = crosspost.week(plan, args.week, make_missing=args.make)
    if args.make:
        plan.save()
    print(json.dumps(rows, indent=2) if args.json else crosspost.format_week(rows))


def cmd_connect(args) -> None:
    from getpass import getpass

    from . import publish as pub
    apps = pub.app_ids()
    if args.platform == "status":
        for p, ok in pub.connected().items():
            print(f"  {p}: {'connected' if ok else 'not connected'}")
        return
    if args.platform == "youtube":
        pub.connect_youtube(args.client)
        print("YouTube connected: library/accounts/youtube.json")
    elif args.platform == "tiktok":
        key = args.key or apps.get("tiktok_client_key") or input("TikTok client key: ").strip()
        secret = args.secret or getpass("TikTok client secret (hidden as you paste): ").strip()
        pub.connect_tiktok(key, secret, audited=args.audited)
        print("TikTok connected: library/accounts/tiktok.json"
              + ("" if args.audited else " (posts go up private until TikTok audits the app)"))
    else:
        app_id = args.app_id or apps.get("meta_app_id") or input("Meta app id: ").strip()
        secret = args.app_secret or getpass("Meta app secret (hidden as you paste): ").strip()
        a = pub.connect_instagram(args.token, app_id, secret, config_id=args.config_id or apps.get("meta_config_id"))
        print(f"Instagram connected: @{a.get('username')} through the Page {a.get('page')!r} (Facebook Reels too)")


def cmd_publish(args) -> None:
    from . import publish as pub
    plan = _plan()
    post = args.post
    if post in ("today", "tomorrow") or post[:1].isdigit():
        import datetime as _dt
        day = _dt.date.today() + _dt.timedelta(days=1) if post == "tomorrow" else post
        post = pub.due_post(plan, day)
    idea = plan.idea(plan.post(post)["idea"])
    print(f"{'checking' if args.dry_run else 'posting'} {post}: {idea['title']}")
    r = pub.publish(plan, post, only=args.only.split(",") if args.only else None, dry_run=args.dry_run)
    plan.save()
    print(pub.format_report(r))
    if any(x.get("error") for x in r["results"].values()):
        sys.exit(1)


# ---------------------------------------------------------------- hook ledger

def cmd_ledger_asset(args) -> None:
    from . import ledger
    led = ledger.load()
    a = ledger.add_asset(led, args.kind, args.about, aid=args.id, video=args.video, start=args.start, end=args.end,
                         text=args.text)
    if args.post:
        led["assets"][a["id"]]["post"] = args.post
        if args.start is not None:
            ledger.add_use(led, args.post, a["id"], at=args.start, source="typed")
    ledger.save(led)
    print(f"asset {a['id']} ({a['kind']}): {a['about']}")


def cmd_ledger_use(args) -> None:
    from . import ledger
    led = ledger.load()
    if args.drop:
        print(f"removed {ledger.drop_use(led, args.post, args.asset)} use(s) of {args.asset} from {args.post}")
    else:
        u = ledger.add_use(led, args.post, args.asset, role=args.role, at=args.at)
        print(f"{args.post}: {args.asset} as {u['role']}" + (f" at {u['at']:g}s" if u.get("at") is not None else ""))
    ledger.save(led)


def cmd_ledger_import(args) -> None:
    from . import ledger, trials
    led = ledger.load()
    if args.export:
        print(f"results for {len(ledger.import_export(led, args.export))} posts from {args.export}")
    got = ledger.import_trials(led, trials.all_trials())
    print(f"{len(got)} trial versions in the ledger")
    ledger.save(led)


def cmd_ledger_recipes(args) -> None:
    from . import ledger, recipes
    files = []
    for path in args.paths or ["exports"]:
        path = Path(path)
        files += sorted(path.rglob("*.json")) if path.is_dir() else [path]
    found = []
    for f in files:
        try:
            found += recipes.read(f)
        except (ValueError, EditError):
            continue
    if not found:
        raise EditError("no recipes there: give recipe files or folders that hold them (default: exports/)")
    led = ledger.load()
    got = ledger.import_recipes(led, found)
    ledger.save(led)
    print(f"{len(got)} recipes in the ledger ({len(led['assets'])} assets, {len(led['posts'])} posts)")
    print("When one is posted: `stylebrain ledger-posted RECIPE_ID LINK`, so its results find it.")


def cmd_ledger_posted(args) -> None:
    from . import ledger
    led = ledger.load()
    code = ledger.posted(led, args.recipe, args.link, when=args.when, kind="trial" if args.trial else None)
    ledger.save(led)
    print(f"{args.recipe} is post {code}; its results arrive with `stylebrain ledger-import EXPORT.csv`")
    from . import record
    if record.path(args.recipe).exists() and "/" in args.link:      # the link is typed once: the video record gets it too
        rec = record.load(args.recipe)
        record.add_post(rec, args.link, trial=args.trial, posted=args.when)
        record.save(rec)
        print(f"and noted in the video record {args.recipe}")


def cmd_ledger_formulas(args) -> None:
    from . import ledger
    g = ledger.group_records(ledger.load(), args.by, args.target)
    print(json.dumps(g, indent=2) if args.json else ledger.format_groups(g))


def cmd_ledger_print(args) -> None:
    from . import ledger
    prints = ledger.load_prints()
    if args.thumbs:
        prints.update(dict(np_load(args.thumbs)))
    for v in args.videos:
        key = Path(v).stem
        if key in prints and not args.again:
            continue
        prints[key] = ledger.thumbs(v)
        print(f"  {key}: {len(prints[key]) / ledger.FPS:.1f}s")
    ledger.save_prints(prints)
    print(f"{len(prints)} posts fingerprinted")


def np_load(path):
    import numpy as np
    return np.load(path)


def cmd_ledger_find(args) -> None:
    from . import ledger
    groups = ledger.find_repeats(ledger.load_prints(), thresh=args.match, min_seconds=args.min_seconds)
    if args.json:
        print(json.dumps(groups, indent=2))
        return
    if not groups:
        print("no shot appears in more than one post")
    for n, g in enumerate(groups[: args.top], 1):
        print(f"{n}. in {g['posts']} posts ({g['front']} at the front): "
              + ", ".join(f"{u['post']}@{u['at']:g}s" for u in g["uses"][:12]) + (" ..." if g["posts"] > 12 else ""))
    print("Look at a group's frames before naming it; then `stylebrain ledger-asset` and `ledger-scan`.")


def cmd_ledger_scan(args) -> None:
    from . import ledger
    led, prints = ledger.load(), ledger.load_prints()
    aids = [args.asset] if args.asset else [k for k, a in led["assets"].items() if a.get("end") is not None]
    for aid in aids:
        a = led["assets"][aid]
        hits = ledger.locate(ledger.asset_frames(a, prints), prints, thresh=args.match)
        for h in hits:
            ledger.add_use(led, h["post"], aid, at=h["at"], source="scan")
        print(f"{aid}: in {len(hits)} posts: " + ", ".join(f"{h['post']}@{h['at']:g}s" for h in hits))
    ledger.save(led)


def cmd_ledger_report(args) -> None:
    from . import ledger
    r = ledger.report(ledger.load(), args.target, args.min_uses)
    print(json.dumps(r, indent=2) if args.json else ledger.format_report(r))


def cmd_ledger_predict(args) -> None:
    from . import ledger
    uses = [(a, "hook") for a in args.hook or []] + [(a, "body") for a in args.body or []]
    p = ledger.predict(ledger.load(), uses, args.target, source=args.source)
    print(json.dumps(p, indent=2) if args.json else ledger.format_predict(p))


def cmd_ledger_prescribe(args) -> None:
    from . import ledger
    p = ledger.prescribe(ledger.load(), args.target, args.role)
    print(json.dumps(p, indent=2) if args.json else ledger.format_prescribe(p))


def cmd_ledger_list(args) -> None:
    from . import ledger
    led = ledger.load()
    for aid, a in sorted(led["assets"].items()):
        n = sum(any(u["asset"] == aid for u in p["uses"]) for p in led["posts"].values())
        print(f"  {aid:<30}{a['kind']:<10}{n:>3} posts  {a.get('about', '')[:60]}")
    print(f"{len(led['assets'])} assets, {len(led['posts'])} posts")


# ---------------------------------------------------------------- trial reels

def _spec_arg(text: str) -> dict:
    text = text[1:] if text.startswith("@") else text
    if Path(text).exists():
        return json.loads(Path(text).read_text())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise EditError("give the spec as a JSON file or JSON text") from None


def cmd_trial_suggest(args) -> None:
    from . import trials
    caption, goal = args.caption or "", args.goal
    if args.post:
        plan = _plan()
        idea = plan.idea(plan.post(args.post)["idea"])
        goal = goal or idea.get("goal")
    spec = trials.suggest(args.video, args.reel, hooks=args.hook, goal=goal or "reach", caption=caption,
                          post=args.post)
    out = Path(args.out) if args.out else trials.root() / spec["reel"] / "spec.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=2) + "\n")
    for n, v in enumerate(spec["variants"], 1):
        print(f"  v{n} {v['kind']:<10}{trials.describe(v)}")
    problems = [p for p in trials.check_spec(spec) if p]
    print(f"draft spec in {out}: the hooks and hypotheses are suggestions; change them, then "
          f"`stylebrain trial-make {out}`")
    for p in problems:
        print(f"  to fill in: {p}")


def cmd_trial_make(args) -> None:
    from . import trials
    spec = _spec_arg(args.spec)
    print(f"rendering {len(spec.get('variants') or [])} versions of {spec.get('reel')}")
    r = trials.make(spec, check=args.check)
    folder = trials.root() / r["reel"]
    if args.share_on or args.start:
        for w in trials.schedule(r, start=args.start, share_on=args.share_on, at=args.at, gap_hours=args.gap_hours):
            print(f"  warning: {w}")
        trials.save(r)
        (folder / "post-sheet.md").write_text(trials.sheet(r))
    for v in r["variants"]:
        extra = f"  check: {'; '.join(v['check'])}" if v.get("check") else ""
        print(f"  {v['id']} {Path(v['file']).name} ({v['seconds']:.1f}s){extra}")
    print(f"first frames: {folder / 'first-frames.jpg'}; posting sheet: {folder / 'post-sheet.md'}; nothing was posted")


def cmd_trial_schedule(args) -> None:
    from . import trials
    r = trials.load(args.reel)
    warnings = trials.schedule(r, start=args.start, share_on=args.share_on, at=args.at, gap_hours=args.gap_hours)
    trials.save(r)
    (trials.root() / r["reel"] / "post-sheet.md").write_text(trials.sheet(r))
    for v in r["variants"]:
        print(f"  {v['id']} {v['kind']:<10}{v['scheduled']}")
    if r.get("share_on"):
        print(f"  share the winner to everyone on {r['share_on']}")
    for w in warnings:
        print(f"  warning: {w}")


def cmd_trial_result(args) -> None:
    from . import trials
    r = trials.load(args.reel)
    nums = {k: getattr(args, k) for k in trials.NUMBERS}
    v = trials.record_result(r, args.version, url=args.url, posted=args.posted, **nums)
    trials.save(r)
    print(f"{r['reel']} {v['id']}: " + (", ".join(f"{k} {x:g}" for k, x in v["results"].items()) or "posted")
          + (f" ({v['url']})" if v.get("url") else ""))


def cmd_trial_score(args) -> None:
    from . import trials
    r = trials.load(args.reel)
    s = trials.score(r, min_views=args.min_views)
    print(json.dumps(s, indent=2) if args.json else trials.format_score(s, r))


def cmd_trial_promote(args) -> None:
    from . import trials
    r = trials.load(args.reel)
    v = trials.promote(r, args.version)
    trials.save(r)
    note = "" if r["winner"] == v["id"] else f" (the scores favoured {r['winner']}; kept as his call)"
    print(f"{r['reel']}: {v['id']} ({v['change']}) shared to everyone{note}")


def cmd_trial_learn(args) -> None:
    from . import trials
    res = trials.learn(trials.all_trials())
    print(json.dumps(res, indent=2) if args.json else trials.format_learn(res))


def cmd_trial_list(args) -> None:
    from . import trials
    rows = trials.all_trials()
    if not rows:
        print("no trial sets yet")
    for t in rows:
        posted = sum(1 for v in t["variants"] if v.get("posted"))
        read = sum(1 for v in t["variants"] if v.get("results"))
        print(f"  {t['reel']:<36}{len(t['variants'])} versions, {posted} posted, {read} with results"
              + (f", promoted {t['promoted']}" if t.get("promoted") else ""))


def cmd_trial_copy(args) -> None:
    from . import trials
    files = trials.copy_to(trials.load(args.reel), args.folder)
    print(f"copied {len(files)} files to {Path(args.folder) / args.reel}")


def cmd_trial_publish(args) -> None:
    from . import publish as pub
    got = pub.publish_trial(args.reel, args.version, dry_run=args.dry_run)
    if args.dry_run:
        print(f"ready: would post {got['would_post']} to Instagram as a trial reel (manual sharing)")
    else:
        print(f"posted {args.reel} {args.version} as a trial reel: {got['url']}")


def cmd_post_video(args) -> None:
    from . import quickpost as qp
    if args.list:
        for v in qp.recent_videos():
            print(f"{v['path']}  ({v['mb']} MB)")
        return
    if not args.video:
        raise EditError("give the video file (or --list to see recent ones)")
    caption = Path(args.caption_file).read_text() if args.caption_file else (args.caption or "")
    folder = qp.prepare(args.video, caption, args.title, args.only.split(",") if args.only else None)
    print(f"prepared in {folder}")
    for p, st in qp.status(folder).items():
        print(f"  {p}: {st['state']}" + "".join(f"\n    - {x}" for x in st.get("problems", [])))
    if not args.post:
        print("checked only, nothing sent. Read the .txt files above, then run again with --post to send.")
        return
    r = qp.post(folder)
    if any(x.get("error") for x in r["results"].values()):
        sys.exit(1)


def cmd_publish_shortcut(args) -> None:
    from . import publish as pub
    path = pub.shortcut(args.where, ".")
    print(f"double-click {path} to pick a video and post it everywhere; "
          f"\"Post today's reel\" beside it posts the calendar's reel for today")


def cmd_shoot_list(args) -> None:
    from .content import format_shoot_list
    sl = _plan().shoot_list(args.week)
    print(json.dumps(sl, indent=2) if args.json else format_shoot_list(sl, scripts=args.scripts))


def cmd_angles(args) -> None:
    from .cinematography import coverage, format_library, library
    if args.check:
        print(json.dumps(coverage(args.check), indent=2))
    elif args.json:
        print(json.dumps(library(), indent=2))
    else:
        print(format_library())


def cmd_bets(args) -> None:
    from .content import format_bets
    b = _plan().bets()
    print(json.dumps(b, indent=2) if args.json else format_bets(b))


def cmd_week_report(args) -> None:
    from .content import format_week_report
    rep = _plan().week_report(args.week)
    print(json.dumps(rep, indent=2) if args.json else format_week_report(rep))


def _clip_transcript(video: str, given: str | None) -> str:
    if given:
        return given
    base = Path(video)
    for cand in (base.with_suffix(".words.json"), base.with_suffix(".en-orig.vtt"), base.with_suffix(".en.vtt")):
        if cand.exists():
            return str(cand)
    from .transcribe import transcribe
    path, _ = transcribe(video)
    return str(path)


def cmd_clip_find(args) -> None:
    from . import autoclip as ac
    transcript = _clip_transcript(args.video, args.transcript)
    words = tr.drop_phantom_speech(tr.load_words(transcript))
    cands = ac.find(words, args.count, args.min, args.max, args.skip_intro)
    out = Path(args.out or Path("exports") / "clips" / Path(args.video).stem)
    settings = {"count": args.count, "min": args.min, "max": args.max, "skip_intro": args.skip_intro}
    path = ac.save_candidates(out, args.video, transcript, cands, settings)
    brief = ac.judging_brief(cands)
    (out / "brief.txt").write_text(brief, encoding="utf-8")
    print(f"{len(cands)} candidates saved to {path}")
    print(f"judge them (one agent per clip is fine), save {out / 'judgements.json'} as "
          '{"c01": {"story": 4, ...}, ...}, then run `stylebrain clip-cut ' + str(out) + "`\n")
    print(brief)


def cmd_clip_cut(args) -> None:
    from . import autoclip as ac
    from .media import probe
    out = Path(args.dir)
    data, cands = ac.load_candidates(out)
    judge_path = Path(args.judge) if args.judge else out / "judgements.json"
    judgements = json.loads(judge_path.read_text()) if judge_path.exists() else {}
    if not judgements:
        print("no judgements found: scoring on measured parts only (judged parts get a neutral value)")
    only = set(args.only.split(",")) if args.only else None
    words = tr.drop_phantom_speech(tr.load_words(data["transcript"]))
    source = data["source"]
    cands += ac.extra_candidates(words, cands, judgements)
    fps, frames = probe(source)
    w, h = _wh(args.size)
    made = []
    for c in cands:
        if only and c.id not in only:
            continue
        if judgements and not only and not args.all and c.id not in judgements:
            print(f"not judged, not cut: {c.id} (--all cuts it too)")
            continue
        j = judgements.get(c.id) or {}
        if j.get("skip") or j.get("drop"):
            print(f"skipping {c.id}: {j.get('skip') or j.get('drop')}")
        else:
            beats = j.get("spans")
            if beats:
                played = sum(float(b) - float(a) for a, b in beats)
                print(f"cutting {c.id} (about {played:.0f}s from {len(beats)} beats)...", flush=True)
            else:
                print(f"cutting {c.id} ({c.seconds:.0f}s from {ac._clock(c.start)})...", flush=True)
        try:
            made.append(ac.make(c, source, words, out, judgements.get(c.id), w, h, render=not args.no_render,
                                captions=not args.no_captions, reframe=not args.no_reframe,
                                hook_seconds=args.hook_seconds, fps=fps, total_frames=frames,
                                punch=args.punch_ins, layout=args.layout))
        except EditError as e:
            m = ac.Made(c, judgements.get(c.id) or {})
            m.skipped = f"could not cut: {e}"
            made.append(m)
    ranked = ac.rank(made)
    (out / "review.json").write_text(json.dumps([m.to_dict() for m in ranked], indent=2) + "\n")
    page = ac.sheet(ranked, out / "review.html", source, args.title or f"Clips from {Path(source).stem}")
    print(f"\nreview sheet: {page}  (nothing has been posted)")
    for n, m in enumerate(ranked, 1):
        if not m.score:
            print(f"  --  {m.candidate.id}  not cut: {m.skipped}")
            continue
        tag = f"  ({m.skipped})" if m.skipped else ""
        print(f"  #{n} {m.candidate.id}  {m.total}/100  {m.seconds:.0f}s  {m.score['verdict']}{tag}")
        print(f"      fix: {ac.fix_for(m)}")
        for note in ac.headline_notes(m.judge["hook_text"]) if m.judge.get("hook_text") else []:
            print(f"      headline: {note}")
        for line in m.cuts:
            print(f"      cut: {line}")


def cmd_clip_compile(args) -> None:
    from . import autoclip as ac
    out = Path(args.dir)
    data, _ = ac.load_candidates(out)
    review = out / "review.json"
    judge_path = out / "judgements.json"
    judgements = json.loads(judge_path.read_text()) if judge_path.exists() else {}
    if args.ids:
        picks = [x.strip() for x in args.ids.split(",") if x.strip()]
    else:
        if not review.exists():
            raise EditError(f"no review.json in {out}: run clip-cut first, or name the clips with --ids")
        ranked = [r for r in json.loads(review.read_text()) if r.get("score") and not r.get("skipped")]
        picks = [r["id"] for r in ranked[:args.top]]
    words = tr.drop_phantom_speech(tr.load_words(data["transcript"]))
    w, h = _wh(args.size)
    target, log = ac.compile_ranked(out, picks, args.title, words, judgements, w, h,
                                    render=not args.no_render, captions=not args.no_captions)
    print(f"ranked compilation, counting down to #1 ({', '.join(picks)} best first):")
    for line in log:
        print(f"  {line}")
    print(f"{'rendered' if not args.no_render else 'planned'}: {target}  (nothing has been posted)")


def cmd_format(args) -> None:
    from . import formats
    store = _store(args); edit = store.load()
    if not args.name:
        f = formats.of(edit)
        w, h = _wh(None, edit)
        print(f"format: {f.name} ({f.about})" if f else f"no format set; frame {w}x{h} from the house rule or the default")
        for name, x in formats.FORMATS.items():
            print(f"  {name:<12} {x.size:<10} {x.about}")
        return
    f = formats.get(args.name)
    _save(store, edit, edit.set_format(f.name), f"format {f.name} ({f.size})")
    print(f"format {f.name}: {f.size}, {f.about}. Exports, builds and reframing now use {f.size}.")
    if f.width > f.height and any(s.framing != (0.5, 0.5, 1.0) for s in edit.segments):
        print("  note: clips were framed for another shape; run `stylebrain reframe --auto` again")


def _chapter_items(edit: EditList) -> list[tuple[float | None, str]]:
    return [(None if at is None else at / edit.fps, c.title) for at, c in edit.chapter_times()]


def cmd_chapter(args) -> None:
    store = _store(args); edit = store.load()
    if args.remove:
        _save(store, edit, edit.remove_chapter(args.title), f"remove chapter {args.title!r}")
        return
    if args.at is None:
        raise EditError("give a time and a title, such as: stylebrain chapter 2:10 \"Why I tried it\"")
    t = parse_time(args.at, edit.fps)
    _save(store, edit, edit.add_chapter(args.title, t), f"chapter at {format_time(t, edit.fps)}: {args.title}")


def cmd_chapters(args) -> None:
    from . import longform
    edit = _store(args).load()
    report = longform.check_chapters(_chapter_items(edit), edit.duration / edit.fps)
    if args.json:
        print(json.dumps({"lines": report.lines, "problems": report.problems, "notes": report.notes}, indent=2))
    else:
        print(report.text())
    if args.out:
        Path(args.out).write_text("\n".join(report.lines) + "\n")
        print(f"description block written to {args.out}")


def cmd_longform_check(args) -> None:
    from . import longform, style
    from .autopilot import timeline_words
    store = _store(args); edit = store.load()
    words = timeline_words(edit, _source_for(edit, args.source), tr.load_words(args.transcript))
    duration = edit.duration / edit.fps
    cuts = style.cut_times(args.video) if args.video else None
    chapters = [(at, t) for at, t in _chapter_items(edit) if at is not None]
    payoff = _secs_on(args.payoff, edit) if args.payoff else None
    cta = [_secs_on(c, edit) for c in args.cta] if args.cta else None
    found = longform.structure_check(words, duration, chapters, cuts, payoff, cta)
    if args.json:
        print(json.dumps([f.__dict__ for f in found], indent=2))
        return
    serious = [f for f in found if f.serious]
    print(f"long-form check, {longform.clock(duration)}, {len(chapters)} chapters: "
          f"{len(serious)} to fix, {len(found) - len(serious)} to look at")
    for f in found:
        print(("  ! " if f.serious else "    ") + f.line())
    if not found:
        print("  nothing found")


def _secs_on(text: str, edit: EditList) -> float:
    return parse_time(text, edit.fps) / edit.fps


def cmd_outline(args) -> None:
    from . import longform
    if args.kind is None:
        for k, (about, _) in longform.OUTLINES.items():
            print(f"  {k:<11} {about}")
        return
    print(longform.outline_text(args.kind, args.minutes))


def _gb(n: int) -> str:
    return f"{n / 1e9:.2f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def cmd_footage_setup(args) -> None:
    from . import footage
    cfg = footage.setup(args.inbox, args.library, args.finals)
    for line in footage.status():
        print(line)
    if not cfg.get("inbox"):
        print("Google Drive for desktop was not found. Install it, sign in, then run footage-setup again.")


def cmd_footage_status(args) -> None:
    from . import footage
    for line in footage.status():
        print(line)


def cmd_footage_pull(args) -> None:
    from . import footage
    done = footage.pull(source=args.source, name=args.name, dry_run=args.dry_run)
    if not done:
        print("nothing new to pull (files still uploading wait a minute before they count)")
        return
    for r in done:
        print(f"  {r.kind:<10} {r.source.name}  ->  {r.dest}" + (f"  (recorded {r.note})" if r.note else ""))
    total = sum(r.size for r in done)
    verb = "would copy" if args.dry_run else "copied and checked"
    print(f"{verb} {len(done)} files, {_gb(total)}")


def cmd_footage_list(args) -> None:
    from . import footage
    rows = footage.shoots()
    if not rows:
        print("no shoots yet: `stylebrain footage-pull` brings them in")
    for r in rows:
        kinds = ", ".join(f"{n} {k}" for k, n in sorted(r["kinds"].items()))
        print(f"  {r['shoot']:<32} {r['files']:>3} files  {_gb(r['bytes']):>9}  {kinds}")


def cmd_footage_clips(args) -> None:
    from . import footage
    for p in footage.clips(args.shoot, kind=args.kind):
        print(p)


def cmd_footage_index(args) -> None:
    from . import clipindex, footage
    clips = [Path(c) for c in args.clips]
    if args.shoot:
        clips += [c for c in footage.clips(args.shoot) if c.suffix.lower() in footage.VIDEO]
    if not clips:
        index = clipindex.load()
        changed = clipindex.mark_used(index)
        clipindex.save(index)
        print(clipindex.format_gaps(clipindex.gaps(index)) + (f"\n{changed} clips had their use updated from the video records." if changed else ""))
        return
    rows = clipindex.add(clips, transcripts=args.transcripts, measure_reps=args.reps, read_lift=args.read_lift, lift=args.lift,
                         tags=[t.strip() for t in (args.tag or "").split(",") if t.strip()], note=args.note)
    print(clipindex.format_rows(rows))
    print(f"{len(rows)} clips indexed in {clipindex.path()}")


def cmd_footage_find(args) -> None:
    from . import clipindex
    yes_no = {"yes": True, "no": False, None: None}
    rows = clipindex.find(clipindex.load(), lift=args.lift, min_reps=args.min_reps, speech=yes_no[args.speech],
                          unused=args.unused, vertical=True if args.vertical else False if args.wide else None,
                          shoot=args.shoot, tag=args.tag, min_seconds=args.min_seconds, max_seconds=args.max_seconds,
                          words=args.words, guesses=args.guesses)
    if args.json:
        print(json.dumps(rows, indent=2)); return
    if args.paths:
        print("\n".join(r["path"] for r in rows)); return
    print(clipindex.format_rows(rows))
    print(f"{len(rows)} clips")


def cmd_look_next(args) -> None:
    from . import arsenal, record as rec
    fits = [f.strip() for f in (args.fits or "").split(",") if f.strip()]
    for f in fits:
        if f not in arsenal.LOOKS:
            raise EditError(f"look is one of {', '.join(arsenal.LOOKS)}")
    r = rec.next_look(rec.load_all(), avoid=args.avoid, fits=fits)
    if args.json:
        print(json.dumps(r, indent=2)); return
    print(f"Next look: {r['why']}.")
    print("Then, in order: " + ", ".join(r["order"][1:]) + ". Set it with `recipe-set look=NAME` so the record keeps it.")


def cmd_plan_intents(args) -> None:
    from .content import format_intent_mix
    m = _plan().intent_mix(args.week)
    print(json.dumps(m, indent=2) if args.json else format_intent_mix(m))

# ---- the talking-reel checks: where he looks, which take, a clean cut, his head across cuts, the matte ----

def _words_file(source: str, folder: str | None = None) -> Path | None:
    """The word-timing file of a clip: beside it (NAME.words.json), or in a transcripts folder."""
    src = Path(source)
    spots = [src.with_suffix(".words.json"), src.with_suffix(".json")]
    for d in ([Path(folder)] if folder else []) + [Path(".stylebrain") / "transcripts"]:
        spots = [d / (src.stem + ".words.json"), d / (src.stem + ".json")] + spots
    return next((q for q in spots if q.exists()), None)


def _edit_words(edit: EditList, folder: str | None = None) -> tuple[dict, list[str]]:
    found, missing = {}, []
    for src in edit.sources():
        f = _words_file(src, folder)
        if f:
            found[src] = [w for w in tr.load_words(f) if w.text.strip()]
        else:
            missing.append(src)
    return found, missing


def _spoken(edit: EditList, words: dict) -> list[tuple[float, float]]:
    """Timeline seconds where a word is being said."""
    out, at = [], 0
    for seg in edit.segments:
        a, b = seg.src_in / edit.fps, seg.src_out / edit.fps
        out += [(at / edit.fps + max(w.start, a) - a, at / edit.fps + min(w.end, b) - a)
                for w in words.get(seg.source, []) if w.end > a and w.start < b]
        at += seg.duration
    return out


def cmd_gaze(args) -> None:
    from . import gaze
    samples = gaze.load(args.video, fresh=args.fresh)
    words = tr.load_words(args.transcript) if args.transcript else None
    speech = [(w.start - 0.2, w.end + 0.2) for w in words] if words else None
    usual = gaze.usual_gaze(samples, speech)
    away = gaze.looks_away(samples, usual, limit=args.limit)
    rows = gaze.by_line(words, samples, away) if words else None
    if args.json:
        print(json.dumps({"usual": usual, "on_camera": round(gaze.share_on_camera(samples, away), 3),
                          "away": [{"start": w.start, "end": w.end, "kind": w.kind, "by": w.by} for w in away],
                          "lines": rows}, indent=2))
        return
    print(gaze.text(args.video, samples, away, usual))
    if rows:
        print("By line (a take should end before his eyes leave):")
        print(gaze.lines_text(rows))
    if args.sheet and away:
        print(f"check sheet (before, during and after each look-away): {gaze.sheet(args.video, away, args.sheet)}")


def cmd_gaze_check(args) -> None:
    from . import gaze
    edit = _store(args).load()
    rows = gaze.in_edit(edit, limit=args.limit)
    print(json.dumps(rows, indent=2) if args.json else gaze.edit_text(rows))


def cmd_gaze_trim(args) -> None:
    from . import gaze
    store = _store(args); edit = store.load()
    words, missing = _edit_words(edit, args.transcripts)
    if missing and not args.no_words:
        raise EditError("no word timings for " + ", ".join(Path(m).name for m in missing) + "; run `stylebrain transcribe` "
                        "on them so a trim cannot cut a word, or pass --no-words to trim on the look-away alone")
    cut = gaze.trims(edit, gaze.in_edit(edit, limit=args.limit), _spoken(edit, words), tail=args.tail)
    if not cut:
        print("Nothing to trim: no piece starts or ends on a look-away that is clear of his words.")
        return
    for _, _, why in cut:
        print(f"  trimmed: {why}")
    _save(store, edit, edit.remove_ranges([(a, b) for a, b, _ in cut]), f"trim {len(cut)} look-away(s) off piece ends")


def _source_sizes(edit: EditList) -> dict:
    from .media import info
    return {src: (info(src).width, info(src).height) for src in edit.sources()}


def cmd_head_check(args) -> None:
    from . import gaze
    edit = _store(args).load()
    w, h = _wh(args.size, edit)
    rows = gaze.head_jumps(edit, _source_sizes(edit), w, h)
    print(json.dumps(rows, indent=2) if args.json else gaze.jumps_text(rows))


def cmd_head_match(args) -> None:
    from . import gaze
    store = _store(args); edit = store.load()
    w, h = _wh(args.size, edit)
    sizes = _source_sizes(edit)
    at = (args.x if args.x is not None else 0.5, args.y) if args.y is not None else None
    new, notes = gaze.head_match(edit, sizes, w, h, max_zoom=args.max_zoom, at=at, base_zoom=args.zoom)
    for n in notes:
        print(f"  note: {n}")
    _save(store, edit, new, "frame every piece so his head stays in one place")
    print(gaze.jumps_text(gaze.head_jumps(new, sizes, w, h)))


def _take_clips(args):
    from . import takes
    from .transcribe import transcribe
    pairs = []
    for clip in args.clips:
        f = _words_file(clip, args.transcripts)
        if f is None:
            f, _ = transcribe(clip, engine=getattr(args, "engine", None), model=getattr(args, "model", None))
            print(f"transcribed {Path(clip).name} to {f}")
        pairs.append((str(Path(clip).resolve()) if Path(clip).exists() else clip, str(f)))
    return takes.load_clips(pairs)


def cmd_transcript_doc(args) -> None:
    from . import takes
    text = takes.doc(_take_clips(args), args.title or "")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"{len(text.splitlines())} lines, saved to {args.out}")
    else:
        print(text)


def cmd_takes(args) -> None:
    from . import takes
    clips = _take_clips(args)
    if args.picks:
        plan = takes.from_picks(Path(args.picks).read_text(), clips, tidy=not args.verbatim)
    else:
        plan = takes.propose(clips, Path(args.script).read_text() if args.script else "")
    print(takes.sheet(plan))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(plan, indent=2) + "\n")
        print(f"plan saved to {args.out}")
    if args.new:
        store = Store(args.new)
        if store.exists():
            raise EditError(f"a project named {args.new!r} already exists")
        from .media import probe
        fps = args.fps or probe(clips[0].source)[0]
        levels = None if args.no_sound else {c.source: takes.loudness(c.source) for c in clips if Path(c.source).exists()}
        edit, marks = takes.to_edit(plan, clips, fps, levels, jcut=args.jcut)
        store.commit(edit, f"takes from {'his picks' if args.picks else 'the first pick list'}: {len(plan['lines'])} lines")
        set_current_project(args.new)
        marks_file = Path(".stylebrain") / args.new / "lines.json"
        marks_file.parent.mkdir(parents=True, exist_ok=True)
        marks_file.write_text(json.dumps(marks, indent=2) + "\n")
        print(f"project {args.new!r} started\n" + _summary(edit))
        print(f"each line's place on the timeline (for markers and captions): {marks_file}")
        words = {c.source: list(c.words) for c in clips}
        from . import cutcheck
        print(cutcheck.text(cutcheck.check(edit, words)))


def cmd_cut_check(args) -> None:
    from . import cutcheck
    if args.transcript:
        problems = cutcheck.check_words([w for w in tr.load_words(args.transcript) if w.text.strip()])
    else:
        edit = _store(args).load()
        words, missing = _edit_words(edit, args.transcripts)
        if missing:
            print("  note: no word timings for " + ", ".join(Path(m).name for m in missing) + "; those pieces are not checked")
        problems = cutcheck.check(edit, words)
    print(json.dumps(problems, indent=2) if args.json else cutcheck.text(problems))


def cmd_matte_scan(args) -> None:
    from . import mattescan
    cuts = [float(c) for c in args.cuts.split(",")] if args.cuts else None
    if cuts is None and args.edit_cuts:
        edit = _store(args).load()
        at, cuts = 0, []
        for seg in edit.segments[:-1]:
            at += seg.duration
            cuts.append(at / edit.fps)
    fps, frames = mattescan.read(args.video)
    found = mattescan.find(frames, fps, cuts)
    print(json.dumps(found, indent=2) if args.json else mattescan.text(args.video, found, len(frames), fps))

# ---- the biggest token costs: a render looked at by script first, the plan without the whole file ----

def cmd_glance(args) -> None:
    from . import glance
    r = glance.report(args.video, args.against, args.out, check=not args.no_check)
    print(json.dumps(r, indent=2) if args.json else glance.text(r))


def cmd_plan_brief(args) -> None:
    from . import plansync
    print(plansync.brief(_plan()))


def cmd_box_check(args) -> None:
    from . import box
    plan = _plan()
    ids = args.ids or None
    found = box.check_plan(plan, ids=ids, start=args.start, days=args.days, held=args.held)
    if args.json:
        print(json.dumps(found, indent=2)); return
    print(box.format_plan_check(plan, found, noted=ids))
    if found:
        raise SystemExit(1)


def cmd_frames(args) -> None:
    from . import frames
    if not args.id:
        print(frames.format_list(frames.load(args.creator))); return
    fr = frames.get(args.id)
    if not (args.example or args.fill or args.out):
        print(frames.format_frame(fr)); return
    vals = {}
    for kv in args.fill or []:
        key, _, val = kv.partition("=")
        vals[key.strip().upper()] = val
    text = frames.fill(fr, vals, example=args.example)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"wrote {args.out}; {len(frames.SLOT.findall(text))} slots left for him. Next: stylebrain voice-check {args.out}")
    else:
        print(text, end="")


def cmd_sprint_time(args) -> None:
    from . import sprint
    try:
        cols, fps = sprint.column_motion(args.clip, start=args.start, end=args.end)
        r = sprint.time_run(cols, fps, args.start_x, args.finish_x)
    except sprint.SprintError as e:
        raise EditError(str(e)) from e
    r["start_s"], r["finish_s"] = round(r["start_s"] + args.start, 3), round(r["finish_s"] + args.start, 3)
    if args.stills:
        r["stills"] = sprint.stills(args.clip, r, args.start_x, args.finish_x, args.stills)
    print(json.dumps(r, indent=2) if args.json else sprint.format_result(r) + ("\n  check by eye: " + ", ".join(r["stills"]) if args.stills else ""))


def cmd_idea_backtest(args) -> None:
    from . import ideatest
    plan = _plan()
    creators, outliers, where, data, db = _creator_db()
    if args.file:           # candidates not on the calendar yet: [{"title", "what", "like": [...]}], ranked by their reading
        items = json.loads(Path(args.file).read_text())
        for it in items:
            it.update({k: v for k, v in ideatest.apply({}, ideatest.backtest(db, it["like"], kind=None if args.any_kind else "short")).items() if k != "like"})
        items.sort(key=lambda it: (not it["backtest"]["solid"], -(it["backtest"]["lift"] or 0)))
        if args.out:
            Path(args.out).write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n")
        for it in items:
            b = it["backtest"]
            print(f"{(str(b['lift']) + 'x') if b['lift'] is not None else '   ?':>6}  {'solid' if b['solid'] else 'thin ':<5} {b['outliers']:>3}/{b['videos']:<4} {b['creators']:>2} creators  {it['title'][:70]}")
        return
    ids = args.ids or ([i["id"] for i in plan.ideas if i.get("like")] if args.all else [])
    if not ids:
        raise EditError("name an idea, or --all for every idea that has its word groups (`like`)")
    out = {}
    for iid in ids:
        idea = plan.idea(iid)
        like = args.like if (args.like and len(ids) == 1) else idea.get("like")
        if not like:
            raise EditError(f"{iid} has no word groups yet: give --like \"full day of eating\" (one or more)")
        bt = ideatest.backtest(db, like, kind=None if args.any_kind else "short")
        out[iid] = bt
        if args.write:
            ideatest.apply(idea, bt)
        if not args.json:
            print(f"{iid}  {idea['title'][:70]}\n  " + ideatest.text(bt).replace("\n", "\n  "))
    if args.write:
        plan.save()
    if args.json:
        print(json.dumps(out, indent=1))


def cmd_box_laws(args) -> None:
    from . import box
    plan = _plan()
    if args.tag:
        try:
            box.tag_laws(plan, {k: [w.strip() for w in v.split(",") if w.strip()] for k, v in _kv(args.tag).items()})
        except ValueError as e:
            raise EditError(str(e)) from e
        plan.save()
    c = box.law_cover(plan, start=args.start, days=args.days)
    print(json.dumps(c, indent=2) if args.json else box.format_law_cover(c))


def cmd_voice_check(args) -> None:
    from . import box
    if Path(args.script).is_dir():  # a folder of scripts: one line each, so a batch costs one command
        from . import knowledge as kb, story
        bad = 0
        for f in sorted(Path(args.script).glob("*.txt")):
            text = f.read_text()
            loops = box.loop_check(text)
            text = box.spoken(text)
            said = "\n".join(ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("["))
            tells = box.voice_check(text) + [{"line": 0, "tell": x} for x in loops]
            breaks = kb.check_text(text, "script")
            secs = story.check_script(said)["seconds"] if said.strip() else 0
            blanks = text.count("[")
            bad += bool(tells or breaks)
            print(f"{f.name:<44}{secs:>4.0f} s  {blanks:>2} blanks  " + ("clean" if not (tells or breaks) else
                  "; ".join([(f"line {t['line']} " if t["line"] else "") + t["tell"] for t in tells] + [f"rule {b['id']}" for b in breaks])))
        if bad:
            raise SystemExit(1)
        return
    text = Path(args.script).read_text() if Path(args.script).exists() else args.script
    if args.loops:
        print(box.format_loops(text))
        bad = box.loop_check(text)
        print("\n".join(bad) if bad else "Every line opens a question.")
        if bad:
            raise SystemExit(1)
        return
    found = box.voice_check(box.spoken(text))
    if args.json:
        print(json.dumps(found, indent=2)); return
    print(box.format_voice(found))
    if found:
        raise SystemExit(1)


def cmd_idea_loop(args) -> None:
    from . import box
    plan = _plan()
    if args.file:
        done = box.apply_loops(plan, json.loads(Path(args.file).read_text()))
        plan.save()
        for iid, bad in done:
            print(f"{iid}: loop chain written" + "".join(f"\n    {b}" for b in bad))
        return
    if not all((args.id, args.premise, args.loop1, args.close is not None, args.loop2, args.rehook, args.length)):
        raise EditError("give an idea id with --premise --loop1 --close --loop2 --rehook --length, or --file BATCH.json")
    note = box.loop_note(args.premise, args.loop1, args.close, args.loop2, args.rehook, args.length, args.extra or "")
    fields = {"note": note}
    if args.hook:
        fields["hook"] = args.hook
    i = plan.set_idea(args.id, **fields)
    bad = box.check_idea(i)
    plan.save()
    print(f"{i['id']}: note written as a loop chain" + ("" if not bad else "\n" + "\n".join(f"    {b}" for b in bad)))


def cmd_zyloh_ideas(args) -> None:
    from . import box
    ideas = box.zyloh_ideas(box.read_clips(args.tsv), top=args.top)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ideas, indent=2))
    print(f"{len(ideas)} then-and-now ideas written to {out}; add them with `idea-import {out} --source zyloh`")



# Outliers: the free outlier finder and remix studio (outliers.py) -------------------------------

def _outlier_store():
    from . import outliers
    where = outliers.root(".")
    return outliers, where, outliers.load(where)


def cmd_watch(args) -> None:
    from . import outliers
    rows = outliers.watchlist(".")
    if args.niche:
        rows = [r for r in rows if r.get("niche") == args.niche]
    print(outliers.watch_text(rows))


def cmd_watch_add(args) -> None:
    from . import outliers
    r = outliers.watch_add(".", args.platform, args.handle, args.niche or "", args.why or "", args.name or "")
    print(f"watching {r['handle']} on {r['platform']}")


def cmd_watch_drop(args) -> None:
    from . import outliers
    outliers.watch_drop(".", args.platform, args.handle)
    print(f"stopped watching {args.handle} on {args.platform}")


def cmd_outlier_scan(args) -> None:
    outliers, where, data = _outlier_store()
    handles = list(args.handles)
    if args.watch:
        handles += [r["handle"] for r in outliers.watchlist(".") if r["platform"] == "youtube"
                    and (not args.niche or r.get("niche") == args.niche)]
    if not handles:
        raise EditError("name channels (@handle) or use --watch")
    got = outliers.scan(handles, args.tab, args.pages)
    for c in got["channels"]:
        if c.get("error"):
            print(f"  {c['handle']}: {c['error']}")
    seen = outliers.ingest(data, got)
    if args.details:
        new = outliers.ranked(data, args.min, None, top=args.details)
        outliers.add_details(data, outliers.details([r["id"] for r in new if not r.get("published")]))
    outliers.save(where, data)
    (where / "scans").mkdir(parents=True, exist_ok=True)
    (where / "scans" / f"{got['at'][:10]}-{args.tab}.json").write_text(json.dumps(got))
    print(f"{seen['channels']} channels, {seen['videos']} videos, {seen['outliers']} at {outliers.OUTLIER:g}x or more; `outliers --days 60` lists them")


def cmd_outlier_ingest(args) -> None:
    outliers, where, data = _outlier_store()
    for f in args.files:
        got = json.loads(Path(f).read_text())
        if isinstance(got, list):  # the scanner's `dates` rows
            print(f"{f}: details for {outliers.add_details(data, got, args.platform)} videos")
        else:
            seen = outliers.ingest(data, got)
            print(f"{f}: {seen['channels']} channels, {seen['videos']} videos, {seen['outliers']} outliers")
    outliers.save(where, data)


def cmd_outliers(args) -> None:
    outliers, where, data = _outlier_store()
    handles = None
    if args.niche:
        handles = {r["handle"].lower() for r in outliers.watchlist(".") if r.get("niche") == args.niche}
    rows = outliers.ranked(data, args.min, args.days, args.kind, args.platform, handles, top=args.top)
    if args.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False))
    else:
        print(outliers.ranked_text(rows, data))


def cmd_outlier_break(args) -> None:
    outliers, where, data = _outlier_store()
    fields = {"hook": args.hook, "hook_type": args.hook_type, "idea": args.idea, "format": args.format,
              "why": args.why, "payoff": args.payoff}
    if any(fields.values()):
        outliers.save_breakdown(data, args.ref, fields)
        outliers.save(where, data)
    print(outliers.break_card(outliers.video(data, args.ref)))


def cmd_outlier_study(args) -> None:
    from . import outlierstudy
    outliers, where, data = _outlier_store()
    if args.ref:
        todo = [outliers.video(data, args.ref)]
    else:
        todo = [r for r in outliers.ranked(data, args.min, args.days, top=10_000) if args.again or not r.get("auto")][:args.top]
    if not todo:
        print("nothing to study: every outlier in that window has been read")
        return
    import time
    start, minutes = time.monotonic(), getattr(args, "minutes", None)
    with _study_slot():
        for v in todo:
            if minutes and (time.monotonic() - start) / 60 >= minutes:
                print(f"out of time after {minutes:g} minutes; the rest wait for the next round")
                break
            try:
                _study_room(where)
                got = outlierstudy.study(v, where / "study", keep_video=args.keep, people=args.people)
            except machine_stop() as err:
                print(f"stopped before {v['key']}: {err}")
                break
            except EditError as err:
                print(f"{v['key']}: not studied ({err})")
                continue
            stored = data["videos"][v["key"]]
            stored["auto"], stored["study"] = got["auto"], {"words": got["words"], "map": got["map"]}
            outliers.save(where, data)        # after each one: a stopped run keeps what it finished
            print(f"{v['key']}  {v['title'][:60]}\n    " + "\n    ".join(outlierstudy.measure_text(got["auto"])))


STUDY_LOCK = "outlier-study"
STUDY_FREE_GB = 5        # disk that must stay free while outliers are downloaded and read


def machine_stop():
    from . import machine
    return machine.MemoryStop


@contextlib.contextmanager
def _study_slot():
    """Downloading and transcribing is a heavy job, and his machine runs one at a time: take the one-edit lock
    for the length of the study, and refuse while an edit holds it."""
    from . import machine
    if os.environ.get(machine.SKIP_ENV):
        yield
        return
    held = machine.read_lock()
    if held and held["edit"] != STUDY_LOCK:
        raise EditError(f"one job at a time: {machine.held_text(held)}. The outliers are read when that edit releases the machine; "
                        "scans and counts are light and can still run.")
    machine.take(STUDY_LOCK, note="reading outliers by script: download, transcribe, on-screen text")
    try:
        yield
    finally:
        machine.release(STUDY_LOCK)


def _study_room(where) -> None:
    """Memory and disk before each download: stop the round, never fill the machine."""
    import shutil
    from . import machine
    machine.ready(need_mb=3000)
    Path(where).mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(where).free / 1e9
    if free < STUDY_FREE_GB:
        raise machine.MemoryStop(f"only {free:.1f} GB of disk is free and {STUDY_FREE_GB} GB must stay free")


def cmd_outlier_captions(args) -> None:
    """Transcripts read in the browser pane (OF.captions): measured by script with no download. No on-screen text."""
    from . import outlierstudy
    outliers, where, data = _outlier_store()
    (where / "study").mkdir(parents=True, exist_ok=True)
    for f in args.files:
        for row in json.loads(Path(f).read_text()):
            key = f"{args.platform}:{row['id']}"
            if key not in data["videos"] or not row.get("lines"):
                print(f"{key}: " + ("not in the store" if key not in data["videos"] else "no captions"))
                continue
            segs = [{"start": float(ln[0]), "end": float(ln[2]) if len(ln) > 2 and ln[2] > ln[0] else float(ln[0]) + 2.0, "text": ln[1]} for ln in row["lines"]]
            for a, b in zip(segs, segs[1:]):          # rolling captions overlap: a line ends where the next begins
                a["end"] = min(a["end"], b["start"]) if b["start"] > a["start"] else a["end"]
            v = data["videos"][key]
            if row.get("seconds"):
                v["seconds"] = row["seconds"]
            if v.get("auto") and "map" in v["auto"].get("sources", []):
                continue                               # a full study (with the picture) is not replaced by words alone
            words = where / "study" / f"{row['id']}.words.json"
            words.write_text(json.dumps(segs, indent=1, ensure_ascii=False))
            v["auto"], v["study"] = outlierstudy.measure(v, segs), {"words": str(words), "map": None}
            print(f"{key}  {v['title'][:60]}\n    " + "\n    ".join(outlierstudy.measure_text(v["auto"])))
    outliers.save(where, data)


def cmd_outlier_patterns(args) -> None:
    from . import outlierstudy
    outliers, where, data = _outlier_store()
    rows = outliers.ranked(data, args.min, args.days, top=10_000)
    p = outlierstudy.patterns(rows)
    print(json.dumps(p, indent=1) if args.json else outlierstudy.patterns_text(p))


def cmd_outlier_merge(args) -> None:
    outliers, where, data = _outlier_store()
    for f in args.stores:
        print(f"{f}: {outliers.merge(data, outliers.load(Path(f).parent) if Path(f).name == 'store.json' else json.loads(Path(f).read_text()))} videos added or updated")
    outliers.save(where, data)


def cmd_outlier_run(args) -> None:
    """The whole round with no model in it: scan the watch list, date the outliers, study the new ones, count."""
    import argparse
    cmd_outlier_scan(argparse.Namespace(handles=[], watch=True, niche=args.niche, tab=args.tab, pages=args.pages, details=args.details, min=args.min))
    cmd_outlier_study(argparse.Namespace(ref=None, min=args.min, days=args.days, top=args.study, again=False, keep=False, people=False))
    cmd_outlier_patterns(argparse.Namespace(min=args.min, days=args.days, json=False))


# Creators: the outlier scripts at the size of every creator (universe.py) -------------------------

def _creator_db():
    from . import universe as creators
    outliers, where, data = _outlier_store()
    db = creators.open_db(where)
    creators.seed_watchlist(db, outliers.watchlist("."))
    return creators, outliers, where, data, db


def cmd_creators(args) -> None:
    creators, outliers, where, data, db = _creator_db()
    if args.due is not None:
        rows = creators.due(db, limit=args.due)
        print(json.dumps([creators.scan_ref(r) for r in rows]) if args.json else "\n".join(creators.scan_ref(r) for r in rows))
        return
    print(creators.status_text(creators.status(db)))
    if args.list:
        print(creators.listing(db, None if args.list == "all" else args.list, args.top))


def cmd_creator_discover(args) -> None:
    creators, outliers, where, data, db = _creator_db()
    if args.file:
        for f in args.file:
            got = json.loads(Path(f).read_text())
            print(f"{f}: {creators.add_found(db, got.get('found', got) if isinstance(got, dict) else got, source='pane')} new candidates")
    else:
        rep = creators.discover(db, creators.seeds("."), queries=args.queries, related=args.related, resolve=args.resolve, pause=args.pause)
        print(f"{rep.get('sources', 0)} places looked, {rep.get('found', 0)} channels seen, {rep.get('new', 0)} new candidates"
              + (f". {rep['stopped']}" if rep.get("stopped") else ""))
    print(creators.status_text(creators.status(db)))


def cmd_creator_crawl(args) -> None:
    creators, outliers, where, data, db = _creator_db()
    sd = creators.seeds(".")
    if args.file:
        for f in args.file:
            got = json.loads(Path(f).read_text())
            if isinstance(got, list):
                print(f"{f}: details for {creators.add_details(db, got)} videos")
            else:
                seen = creators.ingest_scan(db, got, sd)
                print(f"{f}: {seen.get('channels', 0)} channels, {seen.get('videos', 0)} videos, {seen.get('new', 0)} new, {seen.get('outliers', 0)} outliers")
    else:
        rep = creators.crawl(db, sd, max_channels=args.max, minutes=args.minutes, pages=args.pages, backfill_pages=args.backfill_pages,
                             tab=args.tab, details=args.details, pause=args.pause)
        print(f"{rep.get('channels', 0)} creators scanned, {rep.get('videos', 0)} videos read, {rep.get('new', 0)} new; candidates judged: "
              f"{rep.get('watched', 0)} kept, {rep.get('off-niche', 0)} off-niche, {rep.get('small', 0)} too small; "
              f"{rep.get('failed', 0)} failed; {rep.get('left', 0)} still due" + (f". {rep['stopped']}" if rep.get("stopped") else ""))
    n = creators.to_store(db, data, min_x=args.min, days=args.days, top=args.shortlist)
    outliers.save(where, data)
    print(f"{n} current outliers are on the shortlist (`outliers --days {args.days}`, `outlier-study`)")


def cmd_outlier_terms(args) -> None:
    creators, outliers, where, data, db = _creator_db()
    t = creators.terms(db, min_x=args.min, min_videos=args.videos, min_creators=args.creators, days=args.days or None, kind=args.kind, top=args.top)
    print(json.dumps(t, indent=1) if args.json else creators.terms_text(t, args.min))


def cmd_outlier_search(args) -> None:
    creators, outliers, where, data, db = _creator_db()
    rows = creators.search(db, " ".join(args.words), min_x=args.min, part=args.part, top=args.top)
    print(json.dumps(rows, indent=1) if args.json else creators.search_text(rows))


def cmd_creator_round(args) -> None:
    """Everything, by script, inside a budget: find creators, scan the ones due, shortlist the outliers, read
    the new ones (only when no edit holds his machine), index the words, count what they share."""
    creators, outliers, where, data, db = _creator_db()
    sd = creators.seeds(".")
    got = creators.from_store(db, data)
    if got:
        print(f"taken in from the store: {got.get('videos', 0)} videos, {got.get('studies', 0)} studies")
    if args.discover:
        print("Looking for creators:")
        rep = creators.discover(db, sd, queries=args.queries, related=args.related, resolve=args.resolve, pause=args.pause)
        print(f"  {rep.get('new', 0)} new candidates" + (f". {rep['stopped']}" if rep.get("stopped") else ""))
    print("Scanning the creators that are due:")
    cmd_creator_crawl(argparse.Namespace(file=None, max=args.max, minutes=args.minutes, pages=args.pages, backfill_pages=args.backfill_pages,
                                         tab="shorts", details=args.details, pause=args.pause, min=args.min, days=args.days, shortlist=args.shortlist))
    if args.study:
        print("Reading the new outliers:")
        try:
            cmd_outlier_study(argparse.Namespace(ref=None, min=args.min, days=args.days, top=args.study, again=False, keep=False, people=False,
                                                 minutes=args.study_minutes))
        except EditError as err:
            print(f"  not read this round: {err}")
    outliers_, where, data = _outlier_store()
    got = creators.from_store(db, data)
    print(f"{got.get('studies', 0)} new studies in the search index")
    cmd_outlier_patterns(argparse.Namespace(min=args.min, days=args.days, json=False))
    print(creators.terms_text(creators.terms(db, min_x=args.min), args.min))
    print(creators.status_text(creators.status(db)))


# Hook backtest: which traits of the first 3 s go with beating a creator's usual (hookbacktest.py) ---

def cmd_hook_study(args) -> None:
    import time
    from . import hookbacktest as hb
    creators, outliers, where, data, db = _creator_db()
    free = hb.from_studies(db, where)
    if free:
        print(f"{free} hooks taken from outliers already read in full")
    todo = hb.sample(db, per_creator=args.per_creator, min_x=args.min)[:args.max]
    if args.dry or not todo:
        print(f"{len(todo)} hooks to study" + (":" if todo else ": every outlier of a watched creator and its ordinary twin has been read"))
        for v in todo:
            print(f"  {v['role']:<8} {v['x']:>6.1f}x  {v['channel'][:20]:<20} {v['title'][:60]}")
        return
    start, n = time.monotonic(), 0
    with _study_slot():
        for v in todo:
            if (time.monotonic() - start) / 60 >= args.minutes:
                print(f"out of time after {args.minutes:g} minutes; the rest wait for the next run")
                break
            try:
                _study_room(where)
                got = hb.study_one(db, v, where / "hooks", people=not args.no_people)
            except machine_stop() as err:
                print(f"stopped before {v['key']}: {err}")
                break
            except EditError as err:
                print(f"{v['key']}: not studied ({err})")
                continue
            n += 1
            a = got["auto"]
            print(f"{v['role']:<8} {v['x']:>6.1f}x  {v['channel'][:18]:<18} said: \"{(a.get('hook_said') or '')[:60]}\"" + (f"  shown: {' / '.join(a['hook_shown'])[:50]}" if a.get("hook_shown") else ""))
    print(f"{n} hooks studied in {(time.monotonic() - start) / 60:.0f} minutes; `hook-backtest` counts them")


def cmd_hook_backtest(args) -> None:
    from . import hookbacktest as hb
    creators, outliers, where, data, db = _creator_db()
    hb.from_studies(db, where)
    hb.repair(db)
    bt = hb.backtest(hb.studied(db, args.min, paired=not args.unpaired))
    print(json.dumps(bt, indent=1) if args.json else hb.backtest_text(bt, thin=not args.solid))


def cmd_hook_score(args) -> None:
    from . import hookbacktest as hb
    creators, outliers, where, data, db = _creator_db()
    hb.from_studies(db, where)
    hb.repair(db)
    hook = hb.new_hook(args.said or "", args.shown or "", first_cut=args.first_cut, speaks_at=args.speaks_at,
                       lift_first=True if args.lift_first else False if args.no_lift_first else None, then=args.then or "")
    s = hb.score(hook, hb.backtest(hb.studied(db, args.min)))
    if args.json:
        print(json.dumps({**s, "traits": hook}, indent=1))
        return
    print("This hook: " + (", ".join(k for k, v in hook.items() if v) or "no trait the scripts know"))
    print(hb.score_text(s))


# Growth: fast growers against long-established creators (growth.py) -------------------------------

def cmd_growth(args) -> None:
    from . import growth
    creators, outliers, where, data, db = _creator_db()
    if args.dates:
        print(f"{growth.dates(db, pause=args.pause)} upload dates read")
    ps = growth.profiles(db)
    if args.json:
        print(json.dumps({"profiles": ps, "compare": growth.compare(db, ps)}, indent=1))
        return
    print(growth.profiles_text(ps) if not args.compare else growth.compare_text(growth.compare(db, ps)))
    if not args.compare:
        print(growth.compare_text(growth.compare(db, ps)))


def cmd_creator_card(args) -> None:
    from . import growth
    creators, outliers, where, data, db = _creator_db()
    for ref in args.creators:
        cd = growth.card(db, ref, top=args.top)
        print(json.dumps(cd, indent=1) if args.json else growth.card_text(cd))


def cmd_outlier_remix(args) -> None:
    outliers, where, data = _outlier_store()
    v = outliers.video(data, args.ref)
    print(outliers.remix_brief(v))
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(outliers.remix_batch(v, args.n, args.pillar), indent=1, ensure_ascii=False))
        print(f"\n{args.n} blank remixes written to {out}")


def cmd_outlier_remix_check(args) -> None:
    from . import outliers
    items = json.loads(Path(args.file).read_text())
    bad_any = False
    for title, bad in outliers.remix_check(items, outliers.load(outliers.root(".")), outliers.watchlist(".")):
        print(f"{title}: " + ("passes" if not bad else "") + "".join(f"\n    {b}" for b in bad))
        bad_any |= bool(bad)
    if bad_any:
        sys.exit(1)


def cmd_idea_find(args) -> None:
    from . import plansync
    print(plansync.find_text(_plan(), " ".join(args.words), args.top))


def cmd_trend_stale(args) -> None:
    from . import plansync
    print(plansync.stale_text(_plan(), args.days))


def cmd_listicle_plan(args) -> None:
    from . import listicle
    p = listicle.plan(args.title, listicle.parse_items(args.items), secs=args.secs, hook=args.hook,
                      last=args.last, tease=args.tease, tiers=args.tiers or "")
    print(listicle.text(p))
    if args.save:
        Path(args.save).write_text(json.dumps(p["graphic"]["params"], indent=1))
        print(f"graphic params saved to {args.save}")


def cmd_trend_sources(args) -> None:
    import datetime as dt
    from . import trendsources as ts
    sources = ts.load()
    today = dt.date.today()
    if args.read:
        try:
            ts.mark(args.read, sources, today)
        except ValueError as e:
            raise SystemExit(str(e))
        print(f"marked read today: {', '.join(args.read)}")
        return
    rows = ts.due(sources, ts.read_dates(), today)
    print(ts.prompt(rows) if args.prompt else ts.text(rows))


def cmd_plan_sync(args) -> None:
    from . import plansync
    shared = Path(args.shared) if args.shared else plansync.SHARED
    local = _plan().path
    if args.action == "pull":
        print(plansync.pull(local, shared))
    elif args.action == "push":
        print(plansync.push(local, shared, label=args.label or "", force=args.force))
    else:
        print(plansync.pack(shared, remove=not args.keep_files))


def cmd_footage_clear(args) -> None:
    from . import footage
    safe, kept = footage.clear(yes=args.yes)
    for line in kept:
        print(f"  kept: {line}")
    if not safe:
        print("nothing in the inbox is both pulled and checked, so nothing to clear")
        return
    size = sum(p.stat().st_size for p in safe) if not args.yes else 0
    if args.yes:
        print(f"removed {len(safe)} files from the Drive inbox. They sit in the Drive trash for 30 days "
              "and still count toward the 15 GB until the trash is emptied.")
    else:
        print(f"{len(safe)} files ({_gb(size)}) are safely in the library and can leave the inbox; "
              "run again with --yes to remove them")


def cmd_dm_log(args) -> None:
    """Merge a dm_scout.js list into the private catalog of reels he DMed to the burner; print what is unstudied."""
    from . import dmreels
    if args.mark:
        r = dmreels.mark(args.mark, args.note or "studied", args.built or [])
        print(f"{r['code']} marked studied ({r['studied']})" + (f", built: {', '.join(r['built'])}" if r["built"] else ""))
        return
    scouted = json.loads(Path(args.file).read_text()) if args.file else []
    if isinstance(scouted, dict):
        scouted = scouted.get("log", [])
    todo, added = dmreels.merge(scouted, args.sender or "")
    print(f"{added} new in the catalog ({dmreels.catalog_path()}); {len(todo)} not studied yet")
    for r in todo:
        print(f"  {r['href']}  {r['creator']}  {r['text'][:80]}")


def cmd_doctor(args) -> None:
    """Is this Mac ready to be the only machine: tools, drives, folders, GitHub push, garbage man, space."""
    from . import doctor
    print(doctor.report())


def cmd_footage_final(args) -> None:
    from . import footage
    print(f"copied to {footage.final(args.file)}; it shows in the Drive app under Style Brain/Finals")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="stylebrain", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-p", "--project", help="project name (default: the current one)")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, fn, help, *arguments, **fixed):
        s = sub.add_parser(name, help=help)
        for flags, kw in arguments:
            s.add_argument(*flags, **kw)
        s.set_defaults(fn=fn, **fixed)

    A = lambda *flags, **kw: (flags, kw)  # noqa: E731
    tx = [A("--transcript", required=True, help="word-timing JSON for the source clip"),
          A("--source", help="which source clip the transcript belongs to")]

    add("new", cmd_new, "start a project from one source clip", A("name"), A("--source", required=True),
        A("--fps", type=float), A("--frames", type=int))
    add("use", cmd_use, "switch to another project", A("name"))
    add("show", cmd_show, "show the current edit")
    add("cut", cmd_cut, "cut a stretch of the timeline and close the gap", A("start"), A("end"))
    add("move", cmd_move, "move a section to another point", A("start"), A("end"), A("to"))
    add("swap", cmd_swap, "swap two sections", A("a_start"), A("a_end"), A("b_start"), A("b_end"))
    add("find", cmd_find, "find where a phrase is on the timeline", A("phrase"), *tx)
    add("cut-phrase", cmd_cut_phrase, "cut the words of a phrase", A("phrase"), *tx,
        A("--all", action="store_true", help="cut every time it is said"))
    add("tighten", cmd_tighten, "shorten long pauses", *tx,
        A("--min-gap", type=float, help="default: the house rule, else 0.6"),
        A("--pad", type=float, help="default: the house rule, else 0.12"))
    add("overlay-add", cmd_overlay_add, "place a clip above the main track", A("name"),
        A("--source", required=True), A("--at", required=True), A("--duration", required=True),
        A("--track", type=int, default=2), A("--start", default="0", help="where in the clip to start from"))
    clip = [A("source"), A("--from", dest="start", help="where in the clip to start (default: its start)"),
            A("--to", dest="end", help="where in the clip to stop (default: its end)"),
            A("--fps", type=float), A("--frames", type=int)]
    add("add-source", cmd_add_source, "add another clip, or part of one, to the main track", *clip,
        A("--at", help="timeline position (default: the end)"), A("--note"))
    add("broll", cmd_broll, "cover part of the timeline with another clip (picture only), main audio keeps playing",
        *clip, A("--at"), A("--duration"), A("--track", type=int, default=2), A("--name"),
        A("--on", help="the words it shows: it starts --lead frames before he says them (needs --transcript)"),
        A("--transcript", help="word timings of the clip he is talking in"),
        A("--speaker", help="which source clip is talking, when the edit uses several"),
        A("--lead", type=int, default=CUTAWAY_LEAD, help="frames before the word (default 3, as measured)"),
        A("--which", type=int, default=1, help="when the words are said more than once, which time"))
    add("sources", cmd_sources, "list the clips this edit uses")
    add("overlay-remove", cmd_overlay_remove, "remove an overlay", A("name"))
    size = [A("--width", type=int, help="default: the edit's format, else the house rule for frame, else 1080"),
            A("--height", type=int, help="default: as for --width, else 1920")]
    sets = A("--set", action="append", metavar="KEY=VALUE", help="change one setting (repeatable)")
    add("templates", cmd_templates, "list animation templates")
    pick = [A("--kind", choices=["text", "caption", "graphic", "transition", "cut", "pairing", "light", "look", "move", "vfx", "audio"]), A("--beat"),
            A("--energy", help="1 to 5, or a range such as 3-5"), A("--creator"), A("--find", help="any word"),
            A("--style", help="pixel (the house look), general, or any (default)"),
            A("--parody", action="store_true", help="include game-script catchphrase lines (opt-in, use rarely)"),
            A("--look", help="one named look (see arsenal-looks), e.g. cinematic or clean-teaching")]
    add("arsenal", cmd_arsenal, "browse the effects arsenal by kind, story beat, energy and creator",
        *pick, A("--json", action="store_true"))
    add("arsenal-twins", cmd_arsenal_twins, "entries that are the same effect with other words (should be one entry "
        "with example text); --merge folds them into one, keeping the words as examples and the old ids working",
        A("--merge", action="store_true"))
    add("arsenal-show", cmd_arsenal_show, "one arsenal entry: what it is, its sounds, how to place it",
        A("id"), A("--at", help="where it would go, to print the matching sfx-place commands"))
    add("arsenal-sheet", cmd_arsenal_sheet, "a preview sheet of arsenal graphics", *pick,
        A("--out", required=True), A("--width", type=int, default=540), A("--height", type=int, default=960),
        A("--columns", type=int, default=5))
    add("render", cmd_render, "render a template to a transparent .mov", A("template"),
        A("--params", help="JSON object, or @file.json"), sets, A("--out"),
        A("--fps", type=float, default=30.0), *size)
    add("effect-save", cmd_effect_save, "save a named effect recipe", A("name"),
        A("--template", required=True), A("--params", help="JSON object, or @file.json"),
        A("--about"), A("--reference", help="where the effect was copied from"))
    add("effect-list", cmd_effect_list, "list saved effects")
    add("ps2-story", cmd_ps2_story, "render a true story as a PS2-style low-poly cutscene (scene JSON in library/ps2/)",
        A("scene"), A("--out", required=True), A("--fps", type=float, default=30.0))
    add("ps2-voices", cmd_ps2_voices, "speak a PS2 story's lines (Kokoro stock voices, Chatterbox clone of his voice)",
        A("scene"), A("--out", required=True))
    add("ps2-stills", cmd_ps2_stills, "PNG frames of a PS2 story scene at given times, to check shots",
        A("scene"), A("--at", required=True, help="comma-separated seconds"), A("--out", default="ps2-stills"))
    add("effect-render", cmd_effect_render, "render a saved effect to a file", A("name"), sets, A("--out"),
        A("--fps", type=float, default=30.0), *size)
    add("arsenal-check", cmd_arsenal_check, "draw every graphic on a vertical frame and flag any under the apps' buttons",
        A("--style", default="pixel", help="pixel (default), general or any"), A("--all", action="store_true",
        help="list every graphic's box, not only the problems"),
        A("--frame1", action="store_true", help="instead, list hook graphics that show nothing on their first frame"))
    add("arsenal-try", cmd_arsenal_try, "see an arsenal entry or combo on a clip around one moment (changes nothing)",
        A("name"), A("--clip", required=True), A("--at", required=True, help="the moment, e.g. 4.2 or 0:04.2"),
        A("--out"), A("--hold", type=float, default=1.5, help="seconds after --at for a combo's {end} steps"))
    add("arsenal-gaps", cmd_arsenal_gaps, "how many entries serve each story beat, thinnest first",
        A("--style", default="any", help="any (default), pixel or general"))
    add("arsenal-tint", cmd_arsenal_tint, "an entry in a video's own colours: the --set flags for effect-place",
        A("name"), A("--from", dest="video", required=True, help="the video (or reference) to take colours from"),
        A("--at", required=True, help="a frame that shows the look, e.g. 3.0"),
        A("--dark", action="store_true", help="dark box fill in that colour instead of white"))
    add("arsenal-plan", cmd_arsenal_plan, "options from the arsenal for each story beat of an edit (places nothing)",
        A("--beats", required=True, help='JSON or @file: [{"label": "hook", "start": 0}, ...]'),
        A("--seconds", type=float, help="the edit's length (default: 5 s after the last beat)"),
        A("--style", default="any", help="any (default: options alternate between looks), pixel or general"),
        A("--per", type=int, default=3, help="options per beat"), A("--json", action="store_true"),
        A("--look", help="keep to one named look (see arsenal-looks) so the video holds together"))
    add("fonts", cmd_fonts, "the fonts every template can take (--set font=NAME), by kind; --sheet draws them all",
        A("--sheet", help="write a picture of every embedded font to this file (.jpg or .png)"),
        A("--text", default="Squat 600 lbs", help="the words to show in each font"))
    add("arsenal-looks", cmd_arsenal_looks, "the named looks a video can pick (fonts, accents, how many entries)")
    add("effect-place", cmd_effect_place, "render a saved effect and place it on the timeline", A("name"),
        A("--at", required=True), sets, A("--track", type=int, default=2), A("--label"),
        A("--hit", action="store_true", help="--at is where its peak lands (a transition's covered frame), "
          "e.g. the cut or a music hit"),
        A("--early", type=int, default=0, help="start this many frames sooner (1 for a music hit, up to 3 "
          "for a text box before its line)"),
        A("--frame1", action="store_true", help="leave out the entrance so the graphic is already up on its "
          "first frame (a hook at 0:00)"), *size)
    span = [A("video"), A("--start", required=True), A("--end", required=True)]
    add("ref-fetch", cmd_ref_fetch, "download a reference video for private study", A("url"),
        A("--dest", default="references"))
    add("ref-sheet", cmd_ref_sheet, "one image of evenly spaced frames from a moment", *span,
        A("--out", required=True), A("--count", type=int, default=24), A("--columns", type=int, default=6))
    add("ref-frames", cmd_ref_frames, "save larger single frames from a moment", *span,
        A("--out", required=True), A("--count", type=int, default=12))
    add("ref-motion", cmd_ref_motion, "when things move in a moment, and for how long", *span,
        A("--threshold", type=float, default=0.6), A("--curve", action="store_true"),
        A("--box", help="[x, y, w, h] as fractions: watch only this part of the frame"))
    add("ref-palette", cmd_ref_palette, "main colours of a frame", A("video"), A("--at", required=True),
        A("--colours", type=int, default=5), A("--box", help="[x, y, w, h] as fractions"))
    add("ref-compare", cmd_ref_compare, "reference on top, your render below, at matching moments",
        A("reference"), A("mine"), A("--ref-start", default="0"), A("--mine-start", default="0"),
        A("--seconds", type=float, required=True), A("--out", required=True),
        A("--count", type=int, default=8), A("--background"))
    add("style-learn", cmd_style_learn, "measure a video's editing style and save it", A("video"),
        A("--name", required=True), A("--transcript", help="word-timing JSON, for speech pace"),
        A("--about"), A("--threshold", type=float, default=0.3, help="how big a change counts as a cut"))
    add("style-show", cmd_style_show, "describe a saved style", A("name"), A("--json", action="store_true"))
    add("style-list", cmd_style_list, "list saved styles")
    add("style-from-study", cmd_style_from_study, "save one style per creator from the creator study",
        A("folder", nargs="?", default="data/creator-study"))
    add("camera-solve", cmd_camera_solve, "solve the 3D camera move of a shot (it must move, not just pan): writes the camera "
        "as JSON, a .chan file and a Fusion .setting with a Camera3D",
        A("clip"), A("--out", required=True, help="path without extension for the camera files"),
        A("--fov", type=float, default=69.0, help="horizontal field of view in degrees (phone main lens about 69)"),
        A("--start", default="0"), A("--end"))
    add("tracked-text", cmd_tracked_text, "3D tracked text: words laid on a floor or wall in the shot that stay put as the "
        "camera moves (a camera solve, not a 2D pin)",
        A("clip"), A("--out", required=True), A("--text", required=True),
        A("--x", type=float, default=0.5, help="where on screen the words sit, 0..1 across"),
        A("--y", type=float, default=0.7, help="0..1 down (the floor is usually low in frame)"),
        A("--at", help="the time whose frame --x/--y refer to"), A("--size", type=float, default=0.35,
        help="width of the words as a share of their distance from the camera"), A("--font"),
        A("--colour", default="#ffffff"), A("--fov", type=float, default=69.0),
        A("--shadow", type=float, default=0.5, help="0 for no contact shadow"), A("--start", default="0"), A("--end"))
    add("bg-pick", cmd_bg_pick, "pick background stretches from a long gameplay or B-roll recording by script: sharp, moving, "
        "no cut inside, one per line; --write cuts them, --vertical follows the action in a 9:16 crop",
        A("video"), A("lengths", help="seconds like 3.2,2.5,4, or a lines.json (one background per line)"),
        A("--write", help="folder to cut the picks into (bg-01.mp4 ...)"), A("--vertical", action="store_true"),
        A("--gap", type=float, default=1.0, help="seconds kept between picks"),
        A("--rate", type=float, default=6.0, help="samples a second to measure"), A("--json", help="save the picks"))
    add("then-now", cmd_then_now, "then and now: an old clip (his 2021 Bedwars TikToks) against what he does now, "
        "stacked or one after the other, with a year tag on each",
        A("old"), A("new"), A("--out", required=True), A("--mode", default="stack", choices=["stack", "swap"]),
        A("--then", default="2021", help="the old clip's tag, e.g. '2021 · ZYLOH · 266K'"),
        A("--now", default="NOW", help="the new clip's tag, e.g. '2026 · 760 KG'"),
        A("--old-start", default="0"), A("--new-start", default="0"), A("--duration"),
        A("--swap-at", type=float, default=2.5, help="swap mode: when the new clip comes in (s)"),
        A("--sound", default="both", choices=["old", "new", "both"]),
        A("--soft", type=float, default=0.5, help="0..1 how much the old clip looks like an old upload"))
    add("object-wipe", cmd_object_wipe, "an object wipe: something big crosses the lens (someone walking past, a plate, a pillar) "
        "and the next clip appears behind it; --find lists the passes in a clip",
        A("a"), A("b", nargs="?"), A("--out"), A("--find", action="store_true"), A("--at"), A("--end"),
        A("--direction", choices=["left", "right"], help="the way the object travels (found when not given)"))
    add("roto", cmd_roto, "rotoscope him out of a clip at full size (edges follow the picture, steady over time): a transparent "
        "ProRes 4444 .mov, the matte, or him over a new background",
        A("clip"), A("--out", required=True), A("--mode", default="cutout", choices=["cutout", "matte", "bg"]),
        A("--bg", help="a picture or clip to put behind him (mode bg)"), A("--who", default="both", choices=["both", "left", "right"]),
        A("--choke", type=float, default=0.0, help="pixels to pull the edge in (negative grows it)"),
        A("--feather", type=float, default=1.5), A("--steady", type=float, default=0.5, help="0..0.9 how much the edge holds over time"),
        A("--start", default="0"), A("--end"))
    add("sfx-memes", cmd_sfx_memes, "make the meme and comedy sounds (boom, record scratch, air horn, boing, slide whistles, "
        "dun dun, sad trombone, ding, crickets, bonk, rimshot, buzzer, slow-mo drop) into the sound library, all synthesised here",
        A("--out", help="write the .wav files to this folder instead of the library"))
    add("shot-match", cmd_shot_match, "match one camera's colour to another (A and B cam, phone and camera) as a look (.cube)",
        A("hero", help="the clip whose colour the other should take"), A("other"), A("--name", required=True),
        A("--bake", help="also write a copy of the other clip with the match on"),
        A("--hero-span", help="only sample this stretch of the hero, e.g. 2-6"), A("--other-span"))
    add("look-make", cmd_look_make, "make a colour look (LUT) that moves your footage toward a reference",
        A("name"), A("--reference", required=True), A("--footage", required=True, help="your own clip"),
        A("--strength", type=float, default=1.0, help="0 to 1"))
    add("look-from-style", cmd_look_from_style, "make a colour look from a measured style (no reference video)",
        A("name"), A("--style", required=True, help="saved style name, or a profile .json file"),
        A("--footage", help="your own clip, measured so the look starts from it"),
        A("--strength", type=float, default=0.8, help="0 to 1"))
    add("look-pixel", cmd_look_pixel, "make the house pixel colour grade from one of the pixel palettes",
        A("name"), A("--palette", default="fire"), A("--strength", type=float, default=0.6, help="0 to 1"))
    add("look-preview", cmd_look_preview, "before / after / reference image for a look", A("name"),
        A("--video", required=True), A("--at", default="0"), A("--out", required=True),
        A("--reference"), A("--ref-at", default="0"))
    add("look-list", cmd_look_list, "list saved looks")
    add("look-use", cmd_look_use, "put a saved look on the edit ('none' removes it)", A("name"))
    add("signature-list", cmd_signature_list, "list the signature look candidates")
    add("signature-make", cmd_signature_make, "save a signature look as a plain .cube LUT (or 'all')", A("name"),
        A("--strength", type=float, default=1.0, help="0 to 1"),
        A("--source", default="rec709", choices=["rec709", "slog3", "hlg"],
          help="the camera values the LUT takes (staged looks only): finished Rec.709, Sony S-Log3, iPhone HLG"))
    add("signature-trace", cmd_signature_trace,
        "the colour budget of a look on stills: brightness and colour after each stage", A("stills", nargs="+"),
        A("--look", default="neon", help="default neon, his pick"))
    add("signature-sheet", cmd_signature_sheet, "before / after grid of stills through the signature looks",
        A("stills", nargs="+"), A("--out", required=True), A("--looks", help="comma-separated; default neon, his pick"),
        A("--width", type=int, default=360), A("--plain", action="store_true", help="no per-still evening-out"))
    add("signature-use", cmd_signature_use, "put a signature look on the edit, measured clip by clip (no name: neon, his pick; 'none' removes it)",
        A("name", nargs="?", default="neon"), A("--no-finish", action="store_true", help="no grain or vignette on export"),
        A("--anyway", action="store_true", help="use a look he rejected, when he asks for it by name"))
    add("lyrics-lrc", cmd_lyrics_lrc, "a draft .lrc lyrics file for a song (timed lines) from the local speech-to-text tool",
        A("song"), A("--out", required=True), A("--engine"), A("--model"),
        A("--gap", type=float, default=0.6, help="a pause this long starts a new line"),
        A("--max-words", type=int, default=7))
    add("hud", cmd_hud, "a copy of a clip with a HUD tracker: green boxes on body points joined by dotted lines, a grey zoom panel on one, glitches on the beat",
        A("clip"), A("--out", required=True), A("--start"), A("--end"),
        A("--points", default="head,left_hand,right_hand", help="body points to box: head, chest, hips, left_hand, right_hand, feet"),
        A("--inset", default="right_hand", help="the point the zoom panel shows ('' for none)"),
        A("--zoom", type=float, default=2.5), A("--panel", default="0.6,0.12", help="the zoom panel's top-left corner x,y"),
        A("--beats", help="clip times to glitch on, comma separated"),
        A("--colour", default="#39ff14"), A("--smooth", type=float, default=0.3))
    add("follow-label", cmd_follow_label, "a label pinned to him that moves with him through a clip (body tracking), as a transparent video",
        A("clip"), A("--text", required=True), A("--sub", default=""), A("--out", required=True),
        A("--point", default="head", help="head, chest, hips, left_hand, right_hand or feet"),
        A("--style", default="tag", help="tag, bubble or pixel"), A("--accent", default="#ffd400"),
        A("--font", default="montserrat"), A("--size", type=int, default=54),
        A("--lift", type=float, default=0.09, help="how far above the point, as a share of the frame height"),
        A("--smooth", type=float, default=0.35, help="0 sticks hard, 0.9 floats"),
        A("--start", help="clip time to start (seconds or m:ss)"), A("--end"),
        A("--path-out", help="also save the path as .json (for --set path=FILE on the template)"))
    add("transcribe", cmd_transcribe, "make a word-timing transcript with a local speech-to-text tool",
        A("video"), A("--out"), A("--engine"), A("--model"),
        A("--speech", help="keep only words spoken in these seconds, such as 0-3.4,12-15 (drops song lyrics)"))
    add("retakes", cmd_retakes, "list likely failed attempts: repeats, restarts, lines said again, 'start over', stutters", *tx,
        A("--min-words", type=int, default=4), A("--cut", action="store_true", help="cut the sure ones"),
        A("--maybe", action="store_true", help="with --cut, also cut the ones marked maybe"))
    add("srt", cmd_srt, "write subtitles for the current cut", *tx, A("--out", required=True))
    add("review", cmd_review, "hook check, then compare the current cut (or a video file) with a saved style", A("style", nargs="?"),
        A("--video", help="a finished video file to review, not the current edit"),
        A("--transcript"), A("--source"), A("--limit", type=int, default=8), A("--json", action="store_true"),
        A("--markers", action="store_true", help="also write the notes onto the Resolve timeline as markers"),
        A("--kind", help="also check pacing against measured Shorts of this kind (talk, music-montage, challenge, skit ...)"))
    add("pace-shape", cmd_pace_shape, "name the pacing shape of the current cut, a video or cut times (eased, crescendo, mid-burst ...) and the closest measured creator Shorts",
        A("--video"), A("--cuts", help="cut times in seconds, comma separated"), A("--seconds", type=float),
        A("--near", type=int, default=3), A("--burst", action="store_true", help="also plan a mid-video fast run (talks of 30 s or more)"),
        A("--library", action="store_true", help="shapes across every measured Short and how each did against its creator's median"),
        A("--plan", help="write cut times for a shape (eased, even, crescendo, mid-burst, setup-then-busy, one-take) with --seconds"),
        A("--per-minute", type=float, default=24.0, help="cuts a minute for --plan"),
        A("--json", action="store_true"))
    add("technique-targets", cmd_technique_targets, "measured editing targets for a kind of Short (talk, music-montage, challenge, skit, lift, daily-log, explainer), each with its research round",
        A("kind", nargs="?"), A("--json", action="store_true"))
    add("technique-check", cmd_technique_check, "check the current cut (or a video, or cut times) against the measured targets for its kind of Short",
        A("kind"), A("--video"), A("--cuts", help="cut times in seconds, comma separated"), A("--seconds", type=float),
        A("--music", help="the song, to check cuts against its beats (the current edit's song is used by default)"),
        A("--music-start", type=float, default=0.0, help="where in the song the video starts"),
        A("--json", action="store_true"))
    add("auto", cmd_auto, "first cut in one go: retakes, pauses, look, captions, build, review", A("name"),
        A("--source", required=True), A("--transcript"), A("--style"), A("--look"),
        A("--captions", action="store_true"), A("--keep-retakes", action="store_true"),
        A("--preset", help="a ready-made style; see `presets`"),
        A("--intent", help="what the video is for (`intents`): sets captions and the length it is checked against, and goes in the recipe"),
        A("--font", help="caption font: a named choice from `presets`, or an installed font's name"),
        A("--no-build", action="store_true"),
        A("--width", type=int, help="default: the house rule for frame, else 1920"), A("--height", type=int))
    add("presets", cmd_presets, "list the ready-made first-cut styles")
    add("preset-preview", cmd_preset_preview, "render a few seconds of a preset's captions to pick by sight",
        A("name", help="a preset name, or all"), A("--out"), A("--font"), A("--width", type=int, default=1080),
        A("--height", type=int, default=1920))
    add("score", cmd_score, "score a short clip on the virality rubric, part by part",
        A("--transcript", help="word timings of the clip (leave out for a clip with no speech)"),
        A("--video", help="the clip, to measure cuts, frame and sound"),
        A("--seconds", type=float, help="clip length when no video is given"),
        A("--judge", help="Claude's judgements as JSON or @file (see --questions)"),
        A("--questions", action="store_true", help="list the judgements and flags"), A("--json", action="store_true"),
        A("--from-edit", action="store_true", help="take the cuts from the project's edit list (exact) instead of the pixels"),
        A("--intent", help="judge it for what it is meant to do and give a tier, S to D (`intents` lists them)"),
        A("--all-intents", action="store_true", help="the score through every intent: what this video is best used for"))
    add("intents", cmd_intents, "the intent lenses (reach, follows, consistency, coaching ...) and the tier ladder",
        A("--calibration", action="store_true", help="how the machine's tiers compare with his verdicts so far"), A("--json", action="store_true"))
    add("verdict", cmd_verdict, "log the tier he gave a finished video, in his words, to set the tier lines",
        A("video"), A("tier", help="S, A, B, C or D"), A("--words", help="what he said"), A("--intent"),
        A("--score-json", help="the `score --intent ... --json` output for the same video"), A("--said", help="the day, default today"))
    nums = [A(f"--{m.replace('_', '-')}", type=float, dest=m) for m in
            ("views", "reach", "likes", "comments", "shares", "saves", "follows", "skip_rate", "avg_watch")]
    add("record-add", cmd_record_add, "start or refresh a video's record from its recipe: measure, score by intent, test the rules",
        A("recipe", help="the NAME.recipe.json saved beside the export"), A("--intent"), A("--map", help="the video map file, when remix made one"),
        A("--video", help="the finished file, to measure cuts, frame and sound"), A("--transcript"), A("--seconds", type=float),
        A("--judge", help="the judgements as JSON or @file; kept in the record and reused next time"))
    add("record-post", cmd_record_post, "note where and when he posted a video (nothing here posts)", A("id"), A("url"),
        A("--platform"), A("--trial", action="store_true"), A("--posted", help="when, like 2026-12-01T18:00 (default now)"),
        A("--version", help="the trial version id, when it is one"))
    add("record-result", cmd_record_result, "store a post's numbers at 24h, 72h or 7d", A("id"),
        A("--age", default="latest", help="24h, 72h, 7d or latest"), A("--post", help="which post: a link, shortcode or platform"), *nums)
    add("dashboard", cmd_dashboard, "open the dashboard: what to film, edit, post, read and repost next, ideas, work in progress, calendar, effects, media library, research",
        A("--port", type=int, default=8760), A("--no-open", action="store_true", help="do not open the browser"))
    asset_kinds = A("--kind", choices=("still", "broll", "background", "sound"), help="still, broll, background or sound (guessed from the file when left out)")
    asset_fields = [A("--title"), A("--type", help="the kind of thing within its kind, such as lifter, shoe, sticker, gym, minecraft"),
                    A("--tags", help="comma-separated"), A("--people", help="who it shows, comma-separated"), A("--url", help="where it came from"),
                    A("--credit"), A("--note")]
    add("asset-add", cmd_asset_add, "file a still, B-roll clip, background video or sound in the media library, so it is never scraped twice",
        A("file", nargs="?", help="the file; leave out with --url for something kept only as a link"), asset_kinds, *asset_fields,
        A("--video", help="the video it was gathered for"), A("--how", help="with --video: how that video used it (logs the use)"),
        A("--at", type=float, help="seconds into that video"), A("--move", action="store_true", help="move the file in rather than copy it"))
    add("asset-find", cmd_asset_find, "search the media library before downloading anything: stills, B-roll, backgrounds, sounds",
        A("words", nargs="*"), asset_kinds, A("--type"), A("--tag"), A("--person"), A("--video", help="only what this video used"),
        A("--unused", action="store_true", help="only assets no video has used"), A("--json", action="store_true"))
    add("asset-show", cmd_asset_show, "one asset: where its file is, where it came from, every use", A("id"))
    add("asset-use", cmd_asset_use, "log that a video used an asset, a song (s-...) or an effect (arsenal id, or fx:NAME for a one-off), and how",
        A("id"), A("video"), A("--how", help="one line: how the video used it"), A("--at", type=float, help="seconds into the video"),
        A("--date", help="the day (default today)"))
    add("asset-set", cmd_asset_set, "change what is written about an asset", A("id"), *asset_fields)
    add("asset-import", cmd_asset_import, "file everything a finished video gathered, and how it used each, from a manifest (the backfill)",
        A("manifest", help="JSON: video, date, assets [{kind, type, title, file, url, tags, people, how, at}], effects [{id, how, at}]"))
    add("asset-videos", cmd_asset_videos, "what each video used: assets, songs and effects in order", A("video", nargs="?"))
    add("asset-check", cmd_asset_check, "the media library's counts, and any file missing or not in the index")
    add("asset-export", cmd_asset_export, "the asset index and use log as one file for another computer (no media)", A("out"))
    add("asset-merge", cmd_asset_merge, "take in another computer's asset index and use log", A("bundle"))
    add("dashboard-data", cmd_dashboard_data, "carry everything the dashboard reads that is not committed between this computer and a shared folder",
        A("action", choices=["push", "pull", "status", "pack", "unpack"]), A("folder", help="the shared folder (project files dashboard/data in the cloud)"),
        A("--dry-run", action="store_true", help="pull: say what would change"), A("--out", help="pack: where the zips go (default the folder)"),
        A("--max-mb", type=float, default=20.0, help="pack: biggest zip"), A("--zips", nargs="*", help="unpack: the zips"))
    add("idea-model", cmd_idea_model, "train the idea virality model from every scanned video (title words inside each creator), test it on unseen creators and save it; --show prints the saved one",
        A("--show", action="store_true", help="print the saved model and its test, train nothing"))
    add("idea-score", cmd_idea_score, "virality read for ideas before any script: the model's score and a backtest on the closest scanned videos; no ids lists every open idea, best first",
        A("ids", nargs="*", help="idea ids, e.g. i256"), A("--text", help="score a new idea typed here instead"),
        A("--plan", action="store_true", help="also print the idea view: similar reels, openings, hook test"), A("--top", type=int, default=40))
    add("inspiration", cmd_inspiration, "the dashboard's inspiration feed in plain lines: viral niche reels with their numbers, his saves and his notes on their structure",
        A("--q", help="words to search"), A("--saved", action="store_true", help="only the reels he saved"), A("--studied", action="store_true"),
        A("--days", type=int, help="posted in the last N days"), A("--sort", default="x", choices=["x", "views", "new", "pace"]), A("--top", type=int, default=15),
        A("--key", help="one reel, to save or note"), A("--save", action="store_true"), A("--unsave", action="store_true"), A("--note", help="his note on its structure"))
    add("creator-views", cmd_creator_views, "read the niche creators' view counts again from YouTube, so the Analytics page can show which videos are moving now",
        A("--creator", action="append", help="only this creator's videos (repeat)"), A("--limit", type=int, help="only the N biggest"),
        A("--pause", type=float, default=1.0, help="seconds between requests"), A("--day", help="the day of the reading (default today)"),
        A("--take", help="take counts from a JSON file instead (a list of id and views) and fetch nothing"))
    add("reel-measure", cmd_reel_measure, "measure his posted reels' length, cuts a minute and first cut from the files, for the Analytics page",
        A("files", nargs="+", help="reel files or folders; a file is matched to its post by the post id in its name"),
        A("--post", help="the post id, for one file whose name does not carry it"), A("--minutes", type=float, help="stop starting new ones after this long"), A("--again", action="store_true", help="measure again what is already measured"))
    add("asset-previews", cmd_asset_previews, "a small moving preview of every B-roll and background clip, for the dashboard's Media library to play on hover",
        A("--all", action="store_true", help="make again what is already there"))
    add("asset-thumbs", cmd_asset_thumbs, "fetch pictures from source links for assets whose file is on another computer (after asset-merge)")
    add("research-log", cmd_research_log, "log one finished research run for the dashboard: what it found and which ideas it speaks to",
        A("stream", help="burner, growth, technique, effects"), A("summary", help="one line: what the run found"),
        A("--finding", action="append", help="a further finding (repeat)"), A("--video", action="append", help="an idea or video id it speaks to (repeat)"),
        A("--report", help="the report's name or link"), A("--at", help="when it ended, ISO time (default now)"))
    add("research-runs", cmd_research_runs, "when each research stream last ran and its latest findings", A("--last", type=int, default=3))
    add("effect-previews", cmd_effect_previews, "render a picture and a small moving preview of every effect over example footage, for the dashboard's Effects page",
        A("--all", action="store_true", help="redo the ones already made"), A("--clips-only", action="store_true", help="skip the still pictures"),
        A("--only", action="append", help="just this effect id (repeat)"),
        A("--photo", help="one of his stills: also draws every light, lens and grade preset on it"),
        A("--photo-only", action="store_true", help="with --photo, stop after those (no playwright needed)"))
    add("idea-inbox", cmd_idea_inbox, "ideas he typed on the dashboard that the plan has not taken in yet",
        A("--import", dest="do_import", action="store_true", help="move them into the plan"))
    add("stats-set", cmd_stats_set, "his follower count on a platform, for the dashboard's stats page",
        A("platform", help="instagram, youtube, tiktok or facebook"), A("--followers", type=int, required=True), A("--date", help="the day it was read (default today)"))
    add("notes", cmd_notes, "notes he left on the dashboard that have no answer yet",
        A("--all", action="store_true", help="answered ones too"))
    add("note-reply", cmd_note_reply, "answer a note he left on the dashboard",
        A("id", help="the note's id, as `notes` shows it"), A("text"))
    add("repost-done", cmd_repost_done, "note that an old reel was reposted, so the repost list rests it again",
        A("post", help="the reel's id as the repost list shows it"), A("--date", help="the day it was reposted (default today)"))
    add("records", cmd_records, "every video's row: intent, tier, his verdict, results, and what is still owed",
        A("id", nargs="?"), A("--due", action="store_true", help="readings that are owed"), A("--csv", help="write the flat table to a file"),
        A("--json", action="store_true"))
    add("know", cmd_know, "his standing rules for a job, from the knowledge base (read before starting)",
        A("id", nargs="?", help="show one rule in full"), A("--scope", help="edit, hook, story, text, look, grade, sound, music, "
          "photo, ps2, calendar, distribution, trials, remix, templates, model, footage, longform, process, brand"),
        A("--intent"), A("--state", help="built, partial, recorded, gap or backlog"), A("--gaps", action="store_true",
          help="the rules the software does not hold yet"), A("--quotes", action="store_true"), A("--json", action="store_true"))
    add("where", cmd_where, "which module, command, document or skill covers something (instead of reading the layout list)",
        A("keyword", nargs="+"), A("--limit", type=int, default=8))
    add("brief", cmd_brief, "one job's reading list, first commands, his rules and what is owed after (no job: the list of jobs)",
        A("job", nargs="?"), A("--intent"))
    add("research-kit", cmd_research_kit, "the one line (or one file) that loads the measuring tools in the browser pane",
        A("--tools", help="comma separated, such as avsync,rampfind (default: all)"), A("--out", help="write one file holding everything instead"),
        A("--sha", help="the commit to load from (default: origin/main)"))
    add("drivers", cmd_drivers, "what goes with reach inside each creator: every measured attribute, age held, shuffle-tested (creator study)",
        A("--attrs", help="only these, comma separated"), A("--hold", help="also hold these attributes, comma separated"),
        A("--shuffles", type=int, default=1000), A("--top", type=int, default=20), A("--json", action="store_true"),
        A("--halves", action="store_true", help="run on each creator's older and newer half apart (does a lean last?)"),
        A("--combined", action="store_true", help="fit the strongest attributes together (or --attrs) and say how much they explain"),
        A("--words", action="store_true", help="test each word of the titles and spoken openings (topics)"),
        A("--only", choices=["talk", "music"], help="only talking Shorts (speech over half the time) or only the rest"))
    add("research-next", cmd_research_next, "the next research round by script: the creator and kit tools with the biggest gap, and the pane calls",
        A("--browser", action="store_true", help="a video round in the browser pane on the Mac (default: a cloud round)"),
        A("--cloud", help="a named cloud round from coverage.json"),
        A("--ig", action="store_true", help="also offer Instagram-only creators"), A("--creator"),
        A("--tools", type=int, default=2, help="how many tools this round"), A("--round", type=int))
    add("research-digest", cmd_research_digest, "a research round's results (what kit.dump() returned) as one short table",
        A("file"), A("--only", nargs="*", help="keep rows whose name holds one of these"), A("--title"),
        A("--save", action="store_true", help="also write FILE.digest.md beside it"))
    add("know-add", cmd_know_add, "write down a rule, preference or finding the moment he gives it",
        A("rule", help="the rule in one line"), A("--quote", help="his words"), A("--scope", action="append"), A("--id"),
        A("--who", default="michael", help="michael, finding, research or house"), A("--said", help="the day, default today"),
        A("--gap", help="what would have to be built to hold it"), A("--private", action="store_true",
          help="keep it out of the public repository (his numbers, plans not public)"))
    add("know-check", cmd_know_check, "test a hook line, script, caption, idea or recipe against his rules",
        A("text", nargs="*"), A("--file"), A("--recipe", help="a recipe file: its hook, on-screen text and captions are tested"),
        A("--context", default="on_screen", help="on_screen, script, caption or idea"),
        A("--allow", action="append", help="a flag that switches a rule off for this text, such as parody"), A("--json", action="store_true"))
    add("know-verify", cmd_know_verify, "prove every rule said to be held by code really is (also run by the tests)")
    clip = [A("--transcript", required=True, help="word timings of the clip"),
            A("--video", help="the clip, to measure cuts"), A("--seconds", type=float, help="length when no video is given")]
    add("remix", cmd_remix, "the remix engine: re-edit a video into scored, different versions (map, plan, place, gate, "
        "score, pick, render); nothing posts",
        A("video"), A("--words", required=True, help="word timings of the video (the transcribe output)"),
        A("--out", default="exports/remix", help="folder for the versions and the set file"),
        A("--name", help="name for the files (default the video's name)"), A("--map", help="a saved video map to use"),
        A("--intent", default="viral", help="the lens the versions are judged by (`stylebrain intents`)"),
        A("--songs", help="a folder of songs the short versions may use"),
        A("--hooks", help="a JSON list of hook lines in his words ({line, type, draft}) to use before the engine's own"),
        A("--footage", help="the footage index (`footage-index --reps`), for cutaways of whole reps"),
        A("--versions", type=int, default=5), A("--plan-only", action="store_true", help="plan and score; render nothing"),
        A("--mode", choices=["remix", "restyle"], default="remix",
          help="restyle: keep his cut and hook; change only captions, fonts, transitions and the song"),
        A("--zoom-cap", type=float, default=1.25,
          help="restyle: the most punch-in used to crop his old captions off-frame (else a plate covers them)"))
    add("video-map", cmd_video_map, "a map of what is in a video: shots, its old title, caption band, insets, faces, lifts, "
        "colours and spoken lines (the remix engine's first stage)",
        A("video"), A("--words", help="word timings of the video (the transcribe output), for captions and lines"),
        A("--out", help="where to save the map (default .stylebrain/maps/NAME.json)"),
        A("--no-people", action="store_true", help="skip faces and the person's box"),
        A("--no-reps", action="store_true", help="skip the rep finder"), A("--json", action="store_true"))
    add("reps", cmd_reps, "find where each rep of a lift starts and ends in a clip (a local script, no frames to read)",
        A("video"), A("--between", type=float, nargs=2, metavar=("START", "END"),
                      help="roughly where the set is, in seconds; safest for a single rep"),
        A("--box", metavar="x0,y0,x1,y1", help="where the bar is, as shares of the frame (left,top,right,bottom)"),
        A("--sheet", help="save the frame at each rep's start, far point and end to this image"),
        A("--method", default="auto", choices=["auto", "pose", "flow"],
          help="pose: from the body's joints (tells the lift, phases and idle time); flow: from the bar's "
               "movement; auto (default): pose when MediaPipe is installed"),
        A("--lift", choices=["bench", "squat", "deadlift", "sumo"], help="the lift, if you know it (pose method)"),
        A("--json", action="store_true"))
    plat = A("--platform", default="all", choices=["all", "reels", "tiktok", "shorts"], help="which app's buttons to clear (default: all three)")
    add("placement", cmd_placement, "where captions, pop-ups and graphics go on a vertical video: safe box, slots, covered areas", plat)
    add("placement-guide", cmd_placement_guide, "a transparent picture of the covered areas and slots to lay over the edit",
        plat, A("--out", default="exports/placement-guide.png"), A("--size", help="WIDTHxHEIGHT, default the edit's frame or 1080x1920"))
    add("placement-check", cmd_placement_check, "which overlays land under an app's buttons or on each other", plat)
    add("poses", cmd_poses, "which bodybuilding poses are held in a clip and when each is hit (a local model)",
        A("video"), A("--sheet", help="save the frame at each pose hit, labelled, to this image"),
        A("--person", type=int, default=0, help="follow the n-th biggest person at the start (0: the biggest)"),
        A("--json", action="store_true"))
    add("cut-motion", cmd_cut_motion, "how much the picture moves either side of each cut; lists cuts made on a still moment and cuts where the movement flips direction")
    add("match-find", cmd_match_find, "the moments in two clips whose picture lines up best, for a frame match cut (him in the same place, the world changes)",
        A("a"), A("b"), A("--step", type=float, default=0.2, help="seconds between moments compared (0.04 to 2)"),
        A("--top", type=int, default=5, help="how many matches to list"),
        A("--sheet", help="write a check picture here (.jpg): A, B and both laid over each other"))
    add("rep-check", cmd_rep_check, "check that no cut in the edit lands inside a measured rep, and list dead air after a lift")
    add("rep-trim", cmd_rep_trim, "end pieces just after the lockout of their last rep (cuts the re-rack and dead air)",
        A("--piece", type=int, help="only this piece (number from rep-check)"),
        A("--tail", type=float, default=0.35, help="seconds of lockout to keep after the last rep (default 0.35)"))
    add("loop-check", cmd_loop_check, "how cleanly a short runs from its end back into its opening",
        A("--transcript", help="word timings of the clip"), A("--video", help="the clip, to check the last frame and sound"),
        A("--seconds", type=float, help="length when no video is given"), A("--json", action="store_true"))
    add("loop-trim", cmd_loop_trim, "end the edit just after the last word, so a replay runs straight into the hook", *tx,
        A("--air", type=float, default=0.1, help="seconds kept after the last word"))
    add("hook-check", cmd_hook_check, "what holds the first seconds back, with the second it happens", *clip,
        A("--judge", help="JSON or @file: text_on_frame_1, undelivered, first_point"), A("--json", action="store_true"))
    add("beats", cmd_beats, "beat map of a long-form transcript: dead stretches and \"and then\" runs", *clip,
        A("--beats", help='your labels as JSON or @file: [{"label": "hook", "start": 0}, ...]'),
        A("--questions", help="extra re-hook times you marked, as a JSON list of seconds"),
        A("--limit", type=float, default=60.0, help="longest stretch allowed with no new question"),
        A("--json", action="store_true"))
    add("hooks", cmd_hooks, "list hook types, show proven examples, or check one written hook", A("spoken", nargs="?"),
        A("--text", help="the on-screen text that goes with it"),
        A("--examples", nargs="?", const="", help="researched examples with views, of one TYPE or all"),
        A("--niche", help="powerlifting, running, food, guns, lockpicking or fpv"),
        A("--limit", type=int, default=8))
    add("retention", cmd_retention, "which part lost viewers (hook, buildup or payoff) from a retention curve",
        A("points", help='JSON or @file: [[seconds, percent watching], ...]'), A("--seconds", type=float,
        help="video length (default: the last point)"), A("--json", action="store_true"))
    add("script-check", cmd_script_check, "measured checks on a written script (one spoken line per line)", A("script", nargs="?"),
        A("--questions", action="store_true", help="list the five story questions"),
        A("--story", help="your answers to the five story questions, JSON or @file"),
        A("--intent", help="what the video is for (`intents`); coaching warns on an info hook and offers a desire hook"),
        A("--pain-value-cta", action="store_true",
          help="check it runs pain point, then value, then the ask (heydominik's trial reel ad order)"),
        A("--json", action="store_true"))
    add("unslop", cmd_unslop, "flag machine-made signs in captions, on-screen text or a text plan (hugomxnning's list): "
        "emojis and icons, every word animated, one italic font everywhere, everything popping in, rounded boxes; "
        "dead space over 100 ms needs the cut (preshow)",
        A("file", help="a .txt (one text per line), .srt, or a plan .json (objects with text, entry, family, look, radius)"),
        A("--json", action="store_true"))
    add("clip-add", cmd_clip_add, "add a clip's attributes and results to the learning set", A("id"),
        A("--transcript"), A("--video"), A("--seconds", type=float), A("--judge"), A("--about"),
        A("--views", type=float), A("--subscribers", type=float), A("--retention", type=float),
        A("--swiped-away", type=float), A("--reach", type=float), A("--likes", type=float),
        A("--comments", type=float), A("--shares", type=float), A("--saves", type=float),
        A("--age-days", type=float, help="days since it was posted, so older clips are compared fairly"),
        A("--mine", action="store_true", help="it is one of your own clips"))
    add("clip-import", cmd_clip_import, "read results from an Instagram (Meta Business Suite) or YouTube Studio export (CSV)", A("csv"),
        A("--subscribers", "--followers", type=int, help="your follower or subscriber count, for the reach target"),
        A("--all-posts", action="store_true", help="include photos and carousels, not only reels"))
    add("clip-list", cmd_clip_list, "list clips in the learning set")
    add("clip-tag", cmd_clip_tag, "say what a clip is (format, topic, hook, flags) so formats can be backtested",
        A("id", nargs="?"), A("--tags", help="JSON or @file, such as {\"format\": \"how_to\", \"topic\": \"bench\", \"series\": true}"),
        A("--questions", action="store_true", help="list the tags and what each means"))
    add("backtest", cmd_backtest, "test what the model learned on the posts that came next, in posting order",
        A("--target", default="reached"), A("--first", type=int, help="clips to fit on before the first prediction"),
        A("--step", type=int, default=10), A("--top", type=float, default=0.2, help="share counted as a hit"),
        A("--everyone", action="store_true", help="include clips that are not yours"), A("--json", action="store_true"))
    add("learn", cmd_learn, "learn which attributes go with clips doing well", A("--target", default="reach"),
        A("--mine", action="store_true", help="use only your own clips"), A("--json", action="store_true"),
        A("--within", action="store_true", help="compare each clip with its own creator's usual (the default when there are several creators)"),
        A("--mixed", action="store_true", help="pool all creators together; mostly learns who the creator is"),
        A("--records", nargs="?", const="with", choices=("with", "only"),
          help="include the video records (recipe choices and intent as well as edit attributes); `only` to use nothing else"))
    add("clip-pull", cmd_clip_pull, "copy clip records from a shared folder into the learning set", A("folder"))
    add("sfx-basics", cmd_sfx_basics, "make a starter set of sounds (pop, click, whoosh, thud, riser)")
    add("sfx-add", cmd_sfx_add, "add a sound file to the library", A("file"), A("--tags", required=True),
        A("--licence", required=True, help="recorded, not enforced: own, cc0, by, unknown ..."), A("--source"), A("--credit"))
    add("sfx-list", cmd_sfx_list, "list the sound library")
    add("sfx-fetch", cmd_sfx_fetch, "download sounds from Openverse into the library (CC0 unless told otherwise)", A("query"),
        A("--licence", default="cc0", help="cc0 (default), a list such as cc0,by, or any"),
        A("--tags", help="tags to file them under (default: the query)"), A("--count", type=int, default=5),
        A("--max-seconds", type=float, default=4.0))
    add("sfx-place", cmd_sfx_place, "place one sound by tag", A("tag"), A("--at", required=True),
        A("--gain", type=float, default=-12.0), A("--name"), A("--ad", action="store_true", help="paid ad: use only your own, made-here, CC0 or public-domain sounds"),
        A("--from-start", action="store_true", help="start the sound at --at instead of landing its loudest moment there"))
    add("sfx-auto", cmd_sfx_auto, "place sounds on cuts, graphics and zooms, lowered under speech",
        A("--transcript", help="word timings, to lower sounds under speech"), A("--source"),
        A("--on", default="cuts,overlays,zooms", help="any of cuts, overlays, zooms, risers"),
        A("--per-minute", type=float, help="most automatic sounds a minute (0 for no limit; default: the house rule, else 8)"),
        A("--beats", help="times of story beats that get a hit and are kept first, such as 12.5,31"),
        A("--gain", type=float, help="default: the house rule, else -14"),
        A("--duck", type=float, default=6.0), A("--min-cut-gap", type=float, default=2.5), A("--ad", action="store_true", help="paid ad: use only your own, made-here, CC0 or public-domain sounds"))
    add("sfx-remove", cmd_sfx_remove, "remove a sound by name, or 'auto' or 'all'", A("name"))

    sb = sub.add_parser("story-bank", help="his experiences and lessons, paired into reel ideas (private, ~/.stylebrain)")
    sbsub = sb.add_subparsers(dest="story_command", required=True)
    for name, hlp, extra in (
            ("add", "an experience (what happened), with its lesson", [
                A("text"), A("--lesson", help="the lesson it taught"),
                A("--pillar", default="life", choices=["strength", "run", "humour", "life"])]),
            ("lesson", "a lesson on its own, to pair with any experience", [A("text")]),
            ("list", "the experiences and lessons", []),
            ("use", "mark experiences as used (filmed)", [A("ids", nargs="+")]),
            ("ideas", "unused experiences paired with lessons, as idea-import JSON", [
                A("--count", type=int, default=5), A("--out", help="write the JSON here (else print it)")])):
        s_ = sbsub.add_parser(name, help=hlp)
        for flags, kw in extra:
            s_.add_argument(*flags, **kw)
        s_.set_defaults(fn=cmd_story_bank)

    soc = sub.add_parser("social", help="photos, carousels, covers and stories for Instagram and YouTube")
    ssub = soc.add_subparsers(dest="social_command", required=True)

    def sadd(name, fn, help, *arguments):
        s = ssub.add_parser(name, help=help)
        for flags, kw in arguments:
            s.add_argument(*flags, **kw)
        s.set_defaults(fn=fn)

    lk = A("--look", help="a saved colour look, or a .cube file")
    ctas = A("--cta", default="follow", choices=["follow", "save", "send", "comment", "coaching", "none"])
    sadd("sizes", cmd_social_sizes, "list sizes and where text must stay")
    sadd("photo", cmd_social_photo, "crop a photo or video frame (video.mp4@12.5) to a size, with a look and text",
         A("source"), A("--out", required=True), A("--size", default="portrait"), lk, A("--text"),
         A("--place", default="bottom", choices=["top", "middle", "bottom"]),
         A("--focus", help="point to keep in view when cropping, as x,y fractions"))
    sadd("carousel-draft", cmd_social_carousel_draft, "draft carousel slides from what was said in a reel",
         A("--transcript", required=True), A("--video", help="the reel, for each slide's picture"),
         A("--hook", help="slide 1 text (default: the first sentence)"), ctas, lk,
         A("--max-words", type=int, default=22), A("--max-ideas", type=int, default=8), A("--out", required=True))
    sadd("carousel", cmd_social_carousel, "render a carousel plan (JSON) to slides", A("plan"),
         A("--out", required=True), lk)
    sadd("covers", cmd_social_covers, "reel cover options (and YouTube thumbnails) from a video and its title",
         A("video"), A("--title", required=True), A("--out", required=True), A("--count", type=int, default=3),
         A("--at", help="cover moments, comma separated (default: sharpest frames)"), lk,
         A("--thumbnail", action="store_true", help="also make 1280x720 YouTube thumbnails"))
    sadd("stories", cmd_social_stories, "three story suggestions with drafts, to post around a reel",
         A("--hook", required=True), A("--video"), A("--topic"), ctas, lk, A("--out", required=True))
    sadd("package", cmd_social_package, "one reel in: carousel, covers and three stories out, with package.json",
         A("video"), A("--transcript", required=True), A("--title", required=True), A("--name", required=True),
         A("--hook"), A("--topic"), ctas, lk, A("--caption"), A("--thumbnail", action="store_true"), A("--out"))

    from .content import CTAS, FORMATS, STORY_KINDS
    pillar = A("--pillar", required=True, help="strength, run, humour or life")
    add("idea-add", cmd_idea_add, "add an idea to the backlog", A("title"), pillar,
        A("--format", default="reel", choices=list(FORMATS)), A("--hook"), A("--series"),
        A("--cta", choices=list(CTAS)), A("--source", default="own", help="own, trend, clip, analytics ..."),
        A("--location", help="where it is filmed: gym, track, range, kitchen ..."),
        A("--shots", help="shots to film, separated by ;"), A("--note"), A("--score", type=float), A("--draft"),
        A("--hold", help="keep it out of weekly plans until ready, with the reason"),
        A("--hook-type", help="the hook type it tests (see `hooks`)"), A("--topic", help="what it is about, one short tag"),
        A("--pace", choices=["fast", "steady"]), A("--goal", choices=["reach", "follows"], help="what it is meant to do"),
        A("--intent", help="the lens it is made for (see `intents`); read from the goal or ask when left out"),
        A("--bet", help="the expectation in words; by default made from the tags"))
    add("idea-import", cmd_idea_import, "add ideas from a JSON list (trend report, clip candidates, notes)",
        A("file"), A("--source"))
    add("idea-list", cmd_idea_list, "list the idea backlog", A("--status"), A("--pillar"), A("--format"),
        A("--json", action="store_true"))
    add("idea-set", cmd_idea_set, "change an idea (status, hook, score, draft, one_off ...)", A("id"), A("--status"), sets,
        A("--add-note", metavar="TEXT", help="add a sentence to the end of the idea's note (dated evidence, re-checks)"))
    add("series-add", cmd_series_add, "start a series", A("key"), A("--name", required=True),
        A("--premise", required=True))
    add("series-list", cmd_series_list, "list series and their episodes")
    add("plan-settings", cmd_plan_settings, "show or change weekly volume, pillar mix and call-to-action rules", sets)
    week = A("week", nargs="?", default="next-week", help="any date in the week, this-week or next-week")
    add("plan-week", cmd_plan_week, "propose a week's posts from the backlog (for approval)", week)
    add("plan-intents", cmd_plan_intents, "a week's posts by intent (reach, follows, coaching ...) and which have none set",
        week, A("--json", action="store_true"))
    add("plan-stories", cmd_plan_stories, "plan each day's stories for a week (theme, post shares, stickers)",
        week, A("--json", action="store_true"))
    add("stories", cmd_stories, "show planned stories", A("--start", default="today"),
        A("--days", type=int, default=7), A("--json", action="store_true"))
    add("story-add", cmd_story_add, "add a story by hand to a day (kept when the week is planned again)",
        A("date"), A("text"), A("--kind", default="behind", choices=list(STORY_KINDS)), A("--sticker"),
        A("--when", default="during the day"))
    add("plan-approve", cmd_plan_approve, "approve a proposed week onto the calendar", week)
    add("calendar", cmd_calendar, "show the calendar (two weeks by default)", A("--start", default="today"),
        A("--days", type=int, default=14), A("--html", help="write a page instead"), A("--json", action="store_true"))
    add("post-add", cmd_post_add, "put an idea on a date", A("idea"), A("date"), A("--cta", choices=list(CTAS)),
        A("--platforms", help="comma-separated, default by format"))
    add("post-set", cmd_post_set, "move, re-target or drop a post", A("id"), A("--date"),
        A("--cta", choices=list(CTAS)), A("--platforms"), A("--status"))
    add("post-result", cmd_post_result, "record that he posted it, and its numbers", A("id"), A("--url"),
        A("--platform", help="instagram, tiktok, youtube-shorts or youtube: keep a link and numbers per app"),
        *[A(f"--{k}", type=float) for k in ("views", "reach", "likes", "comments", "saves", "sends", "follows",
                                            "enquiries")])
    add("social-import", cmd_social_import, "place a carousel/story package around a reel's post", A("package"),
        A("--reel", required=True, help="the reel's post id"))
    add("crosspost", cmd_crosspost, "prepare a post's versions for each platform (captions, titles, hashtags, checks)",
        A("post", help="the calendar post id"), A("--video", help="the exported cut; default the idea's draft"),
        A("--long-video", help="a 16:9 export for YouTube long-form"),
        A("--transcript", help="word timings; default a .json/.srt next to the video"), A("--out"),
        A("--chapters-from", help="use the chapters set on this project's edit (stylebrain chapter) for YouTube"))
    add("crosspost-week", cmd_crosspost_week, "which of a week's reels are ready for every platform", week,
        A("--make", action="store_true", help="prepare every approved post that has a cut and no package yet"),
        A("--json", action="store_true"))
    add("connect", cmd_connect, "sign in to an account the poster uses (once per account; `connect status` lists them)",
        A("platform", choices=["youtube", "instagram", "tiktok", "status"]),
        A("--client", help="YouTube: client_secret.json (default: the newest one in Downloads)"),
        A("--key", help="TikTok client key (default: library/accounts/apps.json)"), A("--secret", help="asked for when left out"),
        A("--audited", action="store_true", help="TikTok: the app passed TikTok's audit"),
        A("--token", help="Instagram: a user token instead of signing in"),
        A("--app-id", help="Meta app id (default: library/accounts/apps.json)"), A("--app-secret", help="asked for when left out"),
        A("--config-id", help="Meta: a Facebook Login for Business configuration id"))
    add("publish", cmd_publish, "post a prepared reel to Instagram, TikTok and YouTube Shorts (only when he asks)",
        A("post", help="post id, a date, today or tomorrow"), A("--only", help="comma-separated platforms"),
        A("--dry-run", action="store_true", help="check everything, send nothing"))
    when = [A("--start", help="first trial, such as '2026-11-29 18:00'"),
            A("--share-on", help="the day the winner should reach the main feed (trials end two days before)"),
            A("--at", default="18:00", help="clock time for every trial (default 18:00)"),
            A("--gap-hours", type=float, default=24.0, help="hours between versions (default 24)")]
    add("trial-suggest", cmd_trial_suggest, "draft five trial versions of a finished reel (one change each)",
        A("video"), A("--reel", required=True, help="a short name for the reel"),
        A("--hook", action="append", help="an alternative opening line (repeat for two); | splits lines"),
        A("--goal", choices=["reach", "follows"]), A("--caption"), A("--post", help="its calendar post id"),
        A("--out"))
    add("trial-make", cmd_trial_make, "render a reel's trial versions, labelled, with a posting sheet",
        A("spec", help="spec JSON file (from trial-suggest) or JSON text"),
        A("--check", action="store_true", help="check each file like a platform would"), *when)
    add("trial-schedule", cmd_trial_schedule, "when to post each trial version", A("reel"), *when)
    add("trial-result", cmd_trial_result, "a trial version's link or its insights", A("reel"), A("version"),
        A("--url"), A("--posted", help="when it went up, if not now"),
        *[A(f"--{k.replace('_', '-')}", dest=k, type=float) for k in ("views", "reach", "likes", "comments", "shares",
                                                                       "saves", "follows")],
        A("--skip-rate", dest="skip_rate", type=float, help="percent"),
        A("--avg-watch", dest="avg_watch", type=float, help="seconds"),
        A("--hours", type=float, help="hours since it was posted when read"))
    add("trial-score", cmd_trial_score, "rank a reel's trial versions and name the winner", A("reel"),
        A("--min-views", type=int, default=300), A("--json", action="store_true"))
    add("trial-promote", cmd_trial_promote, "record the version he shared to everyone", A("reel"), A("version"))
    add("trial-learn", cmd_trial_learn, "which kinds of change win across every reel tested",
        A("--json", action="store_true"))
    add("trial-list", cmd_trial_list, "list trial sets")
    add("trial-copy", cmd_trial_copy, "copy a reel's versions and sheet to a folder (e.g. Drive finals)",
        A("reel"), A("folder"))
    add("trial-publish", cmd_trial_publish, "post one version to Instagram as a trial reel (only when he asks)",
        A("reel"), A("version"), A("--dry-run", action="store_true"))
    add("ledger-asset", cmd_ledger_asset, "name a reusable hook clip, hook line or b-roll with a stable id",
        A("kind", choices=["hook_clip", "hook_text", "hook_line", "broll", "audio"]), A("about", help="what it is"),
        A("--id"), A("--video", help="the file it is cut from"), A("--post", help="or the post it is cut from"),
        A("--start", type=float), A("--end", type=float), A("--text", help="the words, for a hook line"))
    add("ledger-use", cmd_ledger_use, "record that a post used an asset", A("post", help="shortcode or REEL/vN"),
        A("asset"), A("--role", choices=["hook", "body"]), A("--at", type=float, help="second it starts"),
        A("--drop", action="store_true", help="remove the use instead"))
    add("ledger-import", cmd_ledger_import, "results from an insights export, and every trial version",
        A("export", nargs="?", help="Instagram insights CSV"))
    add("ledger-recipes", cmd_ledger_recipes, "put every recipe in the ledger: what the video is and the hooks and song it used",
        A("paths", nargs="*", help="recipe files or folders (default: exports/)"))
    add("ledger-posted", cmd_ledger_posted, "tie a recipe to the post it became, so its results find it",
        A("recipe", help="the recipe's id"), A("link", help="the Instagram link or shortcode"),
        A("--when", help="when it was posted, e.g. 2026-11-30T18:00"), A("--trial", action="store_true", help="posted as a trial reel"))
    add("ledger-formulas", cmd_ledger_formulas, "hits by template, series, hook type or angle: the count the proof rule reads",
        A("--by", default="template", choices=["template", "series", "hook_type", "angle", "goal", "look"]),
        A("--target", default="viral", choices=["reach", "views", "shares", "saves", "follows", "likes", "comments", "watch", "viral", "pull"]),
        A("--json", action="store_true"))
    add("ledger-print", cmd_ledger_print, "fingerprint posts' videos so reused shots can be found",
        A("videos", nargs="*", help="files named by their shortcode"), A("--thumbs", help="an npz made elsewhere"),
        A("--minutes", type=float, help="stop starting new ones after this long"), A("--again", action="store_true"))
    add("ledger-find", cmd_ledger_find, "shots that recur across posts (reused hooks and b-roll)",
        A("--match", type=float, default=0.92), A("--min-seconds", type=float, default=1.0),
        A("--top", type=int, default=20), A("--json", action="store_true"))
    add("ledger-scan", cmd_ledger_scan, "find where each clip asset appears in the fingerprinted posts",
        A("--asset"), A("--match", type=float, default=0.88))
    add("ledger-report", cmd_ledger_report, "each asset's hits against the posts around it",
        A("--target", default="reach", choices=["reach", "views", "shares", "saves", "follows", "likes", "comments", "watch", "viral", "pull"]), A("--min-uses", type=int, default=1),
        A("--json", action="store_true"))
    add("ledger-predict", cmd_ledger_predict, "the chance a remix with these assets is a hit",
        A("--hook", action="append"), A("--body", action="append"), A("--source", help="post it is remixed from"),
        A("--target", default="reach", choices=["reach", "views", "shares", "saves", "follows", "likes", "comments", "watch", "viral", "pull"]), A("--json", action="store_true"))
    add("ledger-prescribe", cmd_ledger_prescribe, "which hooks to reuse, which to test, which are wearing out",
        A("--role", default="hook", choices=["hook", "body"]),
        A("--target", default="reach", choices=["reach", "views", "shares", "saves", "follows", "likes", "comments", "watch", "viral", "pull"]), A("--json", action="store_true"))
    add("ledger-list", cmd_ledger_list, "the assets and how many posts used each")
    add("post-video", cmd_post_video, "post any finished video everywhere with one caption (checks only unless --post; only when he asks)",
        A("video", nargs="?"), A("--caption"), A("--caption-file"), A("--title", help="YouTube title (default: the caption's first line)"),
        A("--only", help="comma-separated platforms"), A("--post", action="store_true", help="send it (only when he asks)"),
        A("--list", action="store_true", help="list recent videos on this computer"))
    add("publish-shortcut", cmd_publish_shortcut, "make the double-click 'Post today's reel' button",
        A("where", nargs="?", default=".", help="folder for the shortcut, e.g. the Desktop"))
    add("shoot-list", cmd_shoot_list, "what to film for a week, by location (each idea's script draft is named; --scripts prints its lines)", week,
        A("--scripts", action="store_true", help="print each script draft under its idea"), A("--json", action="store_true"))
    add("angles", cmd_angles, "camera angles and in-camera transitions for a shoot day (cinematography), or check shot lines for angle coverage",
        A("--check", nargs="+", help="shot lines to check: which angles they cover and what to add"),
        A("--json", action="store_true"))
    add("bets", cmd_bets, "score each post's bet against its results, and each hook type, topic and pace",
        A("--json", action="store_true"))
    add("week-report", cmd_week_report, "planned versus posted for a week, with results", week,
        A("--json", action="store_true"))
    add("undo", cmd_undo, "go back one version")
    add("goto", cmd_goto, "jump to a version", A("version", type=int))
    add("log", cmd_log, "list versions")
    out = [A("--size", help="default: the house rule for frame, else 1080x1920"), A("--lufs", type=float, default=-14.0, help="target loudness")]
    add("resolve-api", cmd_resolve_api, "which newer Resolve scripting calls (speed, fades, transitions) his Resolve has",
        A("--json", action="store_true"))
    add("resolve-health", cmd_resolve_health, "ask Resolve if it is answering, with a time limit (a stuck Resolve costs seconds)",
        A("--fix", action="store_true", help="move Resolve off the Deliver page, where scripted calls hang"),
        A("--timeout", type=float, default=8.0, help="seconds to wait for an answer"), A("--json", action="store_true"))
    health = [A("--timeout", type=float, default=8.0, help="seconds to wait for Resolve to answer before giving up"),
              A("--work-timeout", type=float, default=120.0, help="seconds the build may take before it is stopped")]
    add("stage-takes", cmd_stage_takes, "stage 1: the raw takes from a takes plan as a Resolve timeline, J-cuts and a marker per line",
        A("plan", nargs="?", help="takes plan JSON (lines with text, source, start and end in seconds); "
                                  "left out, the current project made by `takes --new` is built"),
        A("--name", help="project name (default: the plan's name)"), A("--fps", type=float),
        A("--jcut", type=int, default=5, help="frames the next line is heard before the picture changes"),
        A("--jump", type=int, default=3, help="the same on a jump cut inside a line"),
        A("--merge", type=float, default=1.0, help="pieces of one clip closer than this many seconds play as one clip"),
        A("--words", help="word timings by source clip (JSON), so joins are checked for repeats and stutters"),
        A("--timeline", help="name for the Resolve timeline"),
        A("--no-build", action="store_true", help="make the cut but do not touch Resolve"), *health)
    add("stage-layer", cmd_stage_layer, "put a rendered layer file on one track of the staged build, kept in its version's own folder",
        A("track", help="background, panels, behind, cutout, shade, cards, graphics, captions, transitions, sfx or music"),
        A("file", nargs="?", help="the layer file (with --remove: the layer's name)"),
        A("--name", dest="layer_name", help="layer name (default: the file's name); the same name replaces"),
        A("--at", help="where it starts on the timeline (default: the start)"),
        A("--line", type=int, help="start it on this line of the takes plan instead"),
        A("--from", dest="start", help="start this far into the file"), A("--length", help="how long it shows"),
        A("--remove", action="store_true"), A("--no-scan", action="store_true", help="skip the cut-out flicker scan"))
    add("stage-build", cmd_stage_build, "stages 2 and 3: a new Resolve timeline with every layer on its own named track",
        A("stage", help="2 (background and cut-out) or 3 (graphics, captions, sound)"), A("--name"),
        A("--version", type=int, help="build an older layer version"), *health)
    add("stage-status", cmd_stage_status, "the staged build so far: layer versions, their files and the timelines built")
    add("stage-fixes", cmd_stage_fixes, "his marker notes on a stage timeline as a numbered fix list, by line and source time",
        A("--timeline", help="a timeline by name (default: the open one)"), A("--json", action="store_true"), *health)
    add("markers", cmd_markers, "read his markers and playhead from the open Resolve timeline",
        A("--all", action="store_true", help="include review markers written by this tool"),
        A("--clear", action="store_true", help="remove the review markers this tool wrote"),
        A("--everywhere", action="store_true", help="his markers on EVERY timeline of the open project, new ones flagged"),
        A("--json", action="store_true"))
    add("markers-saved", cmd_markers_saved, "his markers as last saved to disk (every read saves them): get them back, never ask him to redo them",
        A("--resolve-project", help="Resolve project name (default: the one saved last)"),
        A("--back", type=int, default=0, help="an earlier save: 1 is the one before the last"), A("--json", action="store_true"))
    add("edit-lock", cmd_edit_lock, "one edit at a time on his machine: show, take or release the lock every Resolve call and render asks first",
        A("action", nargs="?", choices=["show", "take", "release"], default="show"), A("name", nargs="?", help="the edit (the stylebrain project name)"),
        A("--resolve", help="the Resolve project this edit works in; builds into any other project are refused"),
        A("--note", help="what the edit is doing, for the thread that finds the machine taken"),
        A("--his-ok", help="release ANOTHER edit's lock: Michael's own words saying to move on"))
    add("resolve-open", cmd_resolve_open, "switch Resolve to another project safely: his markers to disk and the open project saved first (lock holder only)",
        A("name", help="Resolve project name"), A("--create", action="store_true", help="make the project if it is not there"),
        A("--edit", help="the edit that holds the machine"), A("--timeout", type=float, default=8.0))
    add("preshow", cmd_preshow, "the review BEFORE Michael sees a render: blips, sync, pauses, grade against the source, overlays, a second look; writes the receipt",
        A("video", help="the exact file he would be shown"),
        A("--kind", choices=["talking", "lift", "other"], default="talking", help="talking also checks pauses in his speech"),
        A("--source", help="the ungraded export of this same cut, to judge the grade against"),
        A("--no-grade", action="store_true", help="the picture's colour was not touched"),
        A("--same-light", action="store_true", help="one room, one light: brightness must hold steady across the video"),
        A("--voice", help="his voice-only track (music hides pauses)"),
        A("--overlays", help="JSON list of every picture or clip laid over the video (name, file, box, says, shows, him, looked)"),
        A("--no-overlays", action="store_true", help="nothing is laid over the video"),
        A("--reviewer", help="who other than the maker looked at the frame sheet against the source, and what they found"),
        A("--max-pause", type=float, default=0.6, help="seconds of silence allowed in his speech"),
        A("--frame", default="1080x1920", help="the shape the video must be, or `any`"),
        A("--status", action="store_true", help="only say whether this file has a passing review"),
        A("--json", action="store_true"))
    add("machine", cmd_machine, "who holds the machine, its memory, and the limits every job runs under")
    add("workers", cmd_workers, "how many workers a job may run at once on this machine right now (never all cores)",
        A("--per-worker-mb", type=float, default=1500, help="memory one worker needs (a 4K frame job: 1500)"),
        A("--ask", type=int, help="the most you want"))
    add("run-capped", cmd_run_capped, "run any heavy command (a render script, ffmpeg) under the memory watch: stopped before it can fill the machine",
        A("--edit", help="the edit that holds the machine"), A("--max-gb", type=float, help="a lower limit for this job"),
        A("cmd", nargs=argparse.REMAINDER, help="-- then the command"))
    add("music-add", cmd_music_add, "put a music track under the edit: a file, or a song id from the library", A("file"),
        A("--start", type=float, default=0.0, help="seconds into the song where the edit begins"),
        A("--gain", type=float, default=-21.0, help="level in dB (default -21: clearly under his voice)"),
        A("--no-duck", action="store_true", help="do not lower it under speech"))
    add("music-remove", cmd_music_remove, "take the music off")
    song = [A("--artist"), A("--tags", nargs="*", help="words to find it by, such as rap, chiptune, hype, calm"),
            A("--looks", nargs="*", help="named looks it suits, such as pixel or neon-night"),
            A("--energy", type=int, help="1 (calm) to 5 (all out)"),
            A("--use", choices=["baked", "in_app"], default="baked",
              help="baked: mixed into the export; in_app: added in the app when posting"),
            A("--licence", default="unknown", help="what is known about its licence (recorded, never blocks)"),
            A("--brand-safe", action="store_true", help="cleared for paid work"),
            A("--found", help="where it came from, such as a trend report")]
    add("song-add", cmd_song_add, "add a song to the library by its link (YouTube, SoundCloud, an Instagram reel) or file",
        A("url"), A("--title"), A("--id", help="its id (default: s- and the title)"),
        A("--start", type=float, help="seconds in where edits should begin"),
        A("--playlist", action="store_true", help="the link is a playlist: add every song in it"), *song)
    add("song-list", cmd_song_list, "songs that fit, least used first", A("--tag"), A("--look"),
        A("--energy", help="such as 3-5"), A("--tempo", help="beats a minute, such as 90-130"),
        A("--source", choices=["youtube", "soundcloud", "instagram", "file", "link"]),
        A("--use", choices=["baked", "in_app"]), A("--brand-safe", action="store_true"))
    add("song-get", cmd_song_get, "download songs now and measure their tempo (music-add does this by itself)",
        A("ids", nargs="+"))
    add("song-set", cmd_song_set, "change a song's tags, looks, energy or start points", A("id"), A("--title"),
        A("--artist"), A("--tags", nargs="*"), A("--looks", nargs="*"), A("--energy", type=int),
        A("--use", choices=["baked", "in_app"]), A("--licence"), A("--brand-safe", action="store_true"),
        A("--mark", nargs="*", help="named start points in seconds, such as drop=31.4"))
    add("music-beats", cmd_music_beats, "show the tempo, the beats and how far each cut is from one")
    add("music-snap", cmd_music_snap, "move cuts back onto the beat by trimming the clip before each",
        A("--max-trim", type=float, default=0.3, help="most seconds a cut may move"),
        A("--every", type=int, default=1, help="use every Nth beat"),
        A("--transcript", help="word timings, so no word is clipped"), A("--source"))
    add("rules", cmd_rules, "show the house rules: his standing corrections")
    add("rule", cmd_rule, "set a house rule, such as: rule pause_min_gap 0.45", A("name"), A("value", nargs="?"),
        A("--clear", action="store_true", help="go back to the default"))
    add("rule-note", cmd_rule_note, "save a correction in his words for Claude to follow", A("text", nargs="?"),
        A("--remove", type=int, help="remove note N"))
    for kind, text in (("j", "J-cut: the next piece's sound comes in before its picture"),
                       ("l", "L-cut: the sound carries on after the picture has changed"),
                       ("straight", "make a J or L cut a plain cut again")):
        add(f"{kind}cut" if kind != "straight" else "straight-cut", cmd_split_edit, text,
            A("at", help="a time at or near the cut"),
            *([] if kind == "straight" else [A("--seconds", type=float, help="how far the sound leads or trails (default 0.25)")]),
            kind=kind)
    add("reframe", cmd_reframe, "place the crop when footage fills a frame of another shape, or punch in",
        A("--auto", action="store_true", help="follow the subject through every shot"),
        A("--from", dest="start"), A("--to", dest="end"),
        A("--x", type=float, help="0 is the left edge, 1 the right"), A("--y", type=float, help="0 is the top"),
        A("--zoom", type=float, help="1 is no punch-in"), A("--size", help="default: the house rule for frame, else 1080x1920"),
        A("--no-preview", action="store_true"))
    add("format", cmd_format, "set where this video is posted (reel, short, longform): sets its frame and checks",
        A("name", nargs="?"))
    add("chapter", cmd_chapter, "start a YouTube chapter at a time, or --remove one", A("at", nargs="?"), A("title"),
        A("--remove", action="store_true"))
    add("chapters", cmd_chapters, "the chapter list for the YouTube description, checked against YouTube's rules",
        A("--out", help="also write the description block to this file"), A("--json", action="store_true"))
    add("longform-check", cmd_longform_check, "check a long-form cut: opening, chapters, re-hooks, pace, payoff",
        *tx, A("--video", help="the rendered cut, to find long shots"),
        A("--payoff", help="when the main question is answered"),
        A("--cta", action="append", help="when a pitch runs (repeatable); found in the words if not given"),
        A("--json", action="store_true"))
    add("outline", cmd_outline, "a chapter plan for a long-form video (experiment, list, challenge, day, explainer)",
        A("kind", nargs="?"), A("--minutes", type=float, default=14.0))
    add("speed", cmd_speed, "slow motion or speed-up on part of the timeline, with optional ramps in and out",
        A("--from", dest="start", required=True), A("--to", dest="end", required=True),
        A("--speed", type=float, required=True, help="0.5 is half speed, 2 is double"),
        A("--ramp", type=float, default=0.0, help="seconds of source to ease in and out of the speed"),
        A("--ramp-out", type=float, default=None,
          help="seconds to ease back out, when different from --ramp (sharp in, gentle out: --ramp 0.15 --ramp-out 0.5)"),
        A("--smooth", action="store_true", help="make in-between frames by motion interpolation (slower to render)"),
        A("--sound", action="store_true", help="keep the clip's own sound, pitch kept (no ramps)"))
    add("pixelate", cmd_pixelate, "a copy of a clip with the picture made blocky (the house pixel look)",
        A("clip"), A("--out", required=True), A("--start", help="from this time in the clip (default: the start)"),
        A("--end", help="to this time (default: the end)"), A("--block", type=int, default=24,
        help="block size on a 1080-wide frame"), A("--colours", type=int, help="also cut it to this many colours (4 to 256)"))
    add("shake", cmd_shake, "a copy of a clip with the picture shaking on a hit, dying away",
        A("clip"), A("--out", required=True), A("--at", required=True, help="the hit, as a time in the clip"),
        A("--duration", type=float, default=0.3), A("--amount", type=float, default=0.025,
        help="largest jolt as a share of the frame"))
    add("brightness", cmd_brightness, "a copy of a clip brightening and dimming along phone brightness levels (goes with brightness_slider)",
        A("clip"), A("--out", required=True), A("--levels", required=True, help='[[t, 0-1], ...] from --at, e.g. "[[0,0.6],[1,0.1],[2,1]]"'),
        A("--at", default="0", help="where the levels start, as a time in the clip"),
        A("--base", type=float, help="the level where the picture stays as filmed (default: the first level)"),
        A("--strength", type=float, default=0.5, help="how far the picture moves (up to 1.5)"))
    add("fisheye", cmd_fisheye, "a copy of a clip with a fisheye bulge for a stretch of it (action-cam look)",
        A("clip"), A("--out", required=True), A("--start", default="0", help="from this time in the clip"),
        A("--end", help="to this time (default: the end)"), A("--strength", type=float, default=0.5, help="0.05 to 1"))
    add("blackout", cmd_blackout, "a copy of a clip that flickers to black on a hit and holds it, then slams back",
        A("clip"), A("--out", required=True), A("--at", required=True, help="when it goes black, as a time in the clip"),
        A("--hold", type=float, default=0.4, help="seconds until the picture comes back"),
        A("--blinks", type=int, default=2, help="quick black flickers before the hold (0 to 4)"))
    add("light-rays", cmd_light_rays, "a copy of a clip with light rays streaming from a light in the shot",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--x", type=float, default=0.5, help="the light, as a share of the width"),
        A("--y", type=float, default=0.15, help="the light, as a share of the height"),
        A("--strength", type=float, default=0.7), A("--threshold", type=float, default=0.72,
                                                     help="how bright a spot must be to throw rays (0.3 to 0.99)"))
    add("screen-overlay", cmd_screen_overlay, "a copy of a clip with his own phone screen recording laid over it, black keyed out (record Control Center on a black screen)",
        A("clip"), A("rec", help="the screen recording"), A("--out", required=True),
        A("--at", default="0", help="when it appears in the clip"),
        A("--rec-start", type=float, default=0.0, help="where to start in the recording (seconds)"),
        A("--length", type=float, help="seconds of the recording to use (default: the rest of it)"),
        A("--crop", help="x,y,w,h of the recording to keep, as shares (0.0,0.0,1.0,0.45 keeps the top)"),
        A("--x", type=float, default=0.5), A("--y", type=float, default=0.3, help="centre, as shares of the frame"),
        A("--width", type=float, default=0.8, help="width as a share of the frame"),
        A("--mode", default="screen", choices=["screen", "key"], help="screen: light parts glow through; key: solid"),
        A("--rec-audio", type=float, default=0.0, help="mix in the recording's own sound, 0 to 1"))
    add("dream", cmd_dream, "a copy of a clip with the dream look (soft glow, lifted shadows, a little warmth) for a stretch of it",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--strength", type=float, default=0.6, help="0.1 to 1"), A("--warm", type=float, default=0.3, help="0 to 1"))
    add("muffle", cmd_muffle, "a copy of a clip whose sound goes muffled (and a vignette closes in) for a stretch: the 'how life sounds after X' gag",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--cutoff", type=float, default=500, help="low-pass in Hz, 200 to 2000 (lower is more muffled)"),
        A("--ring", type=float, default=0.0, help="ringing in the ears, 0 to 1"),
        A("--vignette", type=float, default=0.5, help="0 to 1; 0 leaves the picture alone"))
    add("horror", cmd_horror, "a copy of a clip in the horror-film look (drained sick colour, grain, flickering light) for a stretch of it, for a joke",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--strength", type=float, default=0.8, help="0.1 to 1"),
        A("--flicker", type=float, default=0.5, help="0 to 1; 0 is a steady light"))
    add("shutter", cmd_shutter, "a copy of a clip with cinematic motion blur at 24 or 30 fps (the 180 degree shutter), from 60 or 120 fps phone footage",
        A("clip"), A("--out", required=True), A("--fps", type=float, default=24.0),
        A("--angle", type=float, default=180.0, help="shutter angle in degrees, 45 to 360 (180 is the film rule)"),
        A("--smooth", action="store_true", help="make in-between frames first (slower; for 30 fps footage)"))
    add("rolling-shutter", cmd_rolling_shutter, "a copy of a clip whose picture wobbles sideways like a phone's rolling shutter, kicked on each hit (plate slam, beat drop) or steady over a stretch",
        A("clip"), A("--out", required=True), A("--hits", help="comma-separated clip times the wobble kicks in, e.g. 1.2,3.4"),
        A("--start", default="0"), A("--end"),
        A("--amount", type=float, default=0.04, help="how far rows slide, share of the width (0.005 to 0.15)"),
        A("--decay", type=float, default=0.4, help="seconds each hit takes to settle"),
        A("--waves", type=float, default=1.5, help="wave bends down the frame (0.5 to 6)"),
        A("--rgb", type=float, default=0.3, help="red/blue split along the wave, 0 to 1"))
    add("invert", cmd_invert, "a copy of a clip where his colours flip to a negative and the room stays (or the room flips and he stays), flashed on each hit or on for a stretch",
        A("clip"), A("--out", required=True), A("--hits", help="comma-separated clip times it flashes, e.g. 1.2,3.4"),
        A("--start", default="0"), A("--end"),
        A("--target", default="subject", choices=["subject", "background", "all"]),
        A("--hold", type=float, default=0.15, help="seconds each flash lasts (0.03 to 2)"))
    add("anamorphic", cmd_anamorphic, "a copy of a clip with anamorphic lens streaks: bright lights throw thin horizontal blue streaks across the frame, for a stretch",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--flare", type=float, default=0.6, help="strength, 0.05 to 1.5"),
        A("--threshold", type=float, default=0.85, help="how bright a light must be to streak, 0.4 to 0.99"),
        A("--tint", default="#5fb4ff", help="streak colour (#rrggbb); #ffb070 for a warm streak"),
        A("--length", type=float, default=0.6, help="how far streaks reach, share of the width"))
    add("rack-focus", cmd_rack_focus, "a copy of a clip where the focus pulls from the room onto him (or from him to the room), as a focus puller would",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--to", default="subject", choices=["subject", "room"], help="where the focus lands"),
        A("--pull", type=float, default=0.8, help="seconds the pull takes, 0.1 to 4"),
        A("--blur", type=float, default=0.012, help="softest blur, share of the width (0.002 to 0.04)"))
    add("dolly-zoom", cmd_dolly_zoom, "a copy of a clip with a dolly zoom (vertigo shot): he stays the same size while the room swells or falls away behind him",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--way", default="in", choices=["in", "out"], help="in: the room swells toward the camera; out: it falls away"),
        A("--amount", type=float, default=0.25, help="how much the room grows, 0.05 to 0.8"))
    add("parallax", cmd_parallax, "a clip made from a photo where he comes forward off the room (2.5D parallax), as if the camera tracked past him",
        A("photo"), A("--out", required=True), A("--duration", type=float, default=3.0, help="seconds, 0.5 to 15"),
        A("--way", default="in", choices=["in", "out", "side"], help="push in to him, pull out, or only slide"),
        A("--push", type=float, default=0.08, help="how much more he grows than the room, 0 to 0.4"),
        A("--drift", type=float, default=0.03, help="how far he and the room slide apart, share of the width"))
    add("silhouette", cmd_silhouette, "a copy of a clip where he darkens to a backlit silhouette with a rim of light on his edge",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--fade", type=float, default=0.5, help="seconds he takes to go dark, 0 to 4"),
        A("--amount", type=float, default=0.85, help="how dark he goes, 0.2 to 1"),
        A("--rim", type=float, default=0.8, help="rim light strength, 0 to 1.5"))
    add("camera-float", cmd_camera_float, "a copy of a clip with the slow drift and tilt of a handheld or gimbal camera (cinematic float)",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--amount", type=float, default=0.006, help="largest drift, share of the width (0.001 to 0.03)"),
        A("--roll", type=float, default=0.4, help="largest tilt in degrees, 0 to 3"),
        A("--speed", type=float, default=0.35, help="main drift rate in Hz, 0.05 to 2 (0.35 is a breathing operator)"))
    add("slow-push", cmd_slow_push, "a copy of a clip with a slow cinematic push-in or pull-out, about 3% a second (docs/techniques/match-cuts.md)",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--rate", type=float, default=0.03, help="growth a second, 0.005 to 0.15 (0.03 is the cinematic median)"),
        A("--way", default="in", choices=["in", "out"]), A("--x", type=float, default=0.5), A("--y", type=float, default=0.5))
    add("tilt-shift", cmd_tilt_shift, "a copy of a clip through a tilt-shift lens: one level band sharp, the rest soft, so a wide shot looks like a model",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--focus", type=float, default=0.6, help="where the sharp band sits, share of the height from the top"),
        A("--band", type=float, default=0.18, help="how tall the sharp band is, share of the height"),
        A("--blur", type=float, default=0.012, help="softest blur, share of the width (0.002 to 0.04)"),
        A("--fall", type=float, default=0.25, help="how far the softness takes to build, share of the height"))
    add("pop-out", cmd_pop_out, "a copy of a clip where a cut-out copy of him lifts off the frame (bigger, moved or turned, with a shadow) while the shot plays under it",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--zoom", type=float, default=1.12, help="how much bigger the cut-out copy is, 1 to 1.6"),
        A("--dx", type=float, default=0.0, help="move it sideways, share of the width (within 0.3)"),
        A("--dy", type=float, default=-0.02, help="move it up (negative) or down, share of the width"),
        A("--angle", type=float, default=0.0, help="turn it, degrees (within 30)"),
        A("--shadow", type=float, default=0.5, help="drop shadow strength, 0 to 1"),
        A("--outline", type=float, default=0.0, help="white sticker edge, share of the width (0 to 0.03)"))
    add("clone", cmd_clone, "a copy of a clip with copies of him standing beside him (the clone effect), optionally a beat behind",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--copies", type=int, default=2, help="how many clones, 1 to 4 (half each side)"),
        A("--spacing", type=float, default=0.3, help="gap between clones, share of the width"),
        A("--delay", type=float, default=0.0, help="each clone plays this many seconds behind (0 to 1.5)"))
    add("mirror", cmd_mirror, "a copy of a clip with one half of the frame reflected onto the other (the mirror effect)",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--keep", default="left", choices=["left", "right", "top", "bottom"], help="the half that is kept"))
    add("radial-hit", cmd_radial_hit, "a copy of a clip with a radial (zoom) blur smear on the beat, inside the shot",
        A("clip"), A("--out", required=True),
        A("--at", required=True, help="the beat time(s), comma separated (seconds or m:ss)"),
        A("--length", type=float, default=0.2, help="seconds the smear lasts, easing out (0.03 to 1)"),
        A("--strength", type=float, default=0.7, help="how hard it smears, 0.1 to 1"),
        A("--centre", default="0.5,0.5", help="the point it smears out from, x,y as shares of the frame"))
    add("flicker", cmd_flicker, "a copy of a clip where the room goes dark and he flickers as a glowing white silhouette, like a failing light",
        A("clip"), A("--out", required=True), A("--start", default="0"), A("--end"),
        A("--rate", type=float, default=8.0, help="flicker changes a second, 1 to 20"),
        A("--room", type=float, default=0.55, help="how much darker the room goes, 0 to 1"),
        A("--colour", default="#ffffff", help="the glow colour (#rrggbb)"))
    add("strip-collage", cmd_strip_collage, "a montage opener: clips as tall strips, reshuffled into wide bands, settling on the last clip",
        A("clips", nargs="+", help="the montage clips, then the shot it settles on (2 to 9 in all)"),
        A("--out", required=True),
        A("--duration", type=float, default=3.0, help="seconds of collage, 1 to 8"),
        A("--strips", type=int, default=6, help="how many strips and bands, 3 to 12"),
        A("--tail", type=float, default=1.5, help="seconds the last clip plays on whole afterwards"))
    add("ghost-stack", cmd_ghost_stack, "the ghost pose stack: his pose in colour, grey ghosts of other poses fading in above and below",
        A("clip"), A("--out", required=True), A("--start", type=float, required=True), A("--end", type=float, required=True),
        A("--other", action="append", help="a clip for a ghost band (give it twice: top, then bottom); default: the same clip"),
        A("--offset", type=float, default=0.6, help="without --other: how far ahead and behind the ghosts play, seconds"),
        A("--band", type=float, default=0.3, help="each ghost band's share of the height"),
        A("--fade", type=float, default=0.8, help="seconds the ghosts take to fade in"),
        A("--colour", action="store_true", help="the three-up colour panel instead (no grey, no fade)"))
    add("bounce", cmd_bounce, "a copy of a clip that punches in on a hit and springs back",
        A("clip"), A("--out", required=True), A("--at", required=True, help="the hit, as a time in the clip"),
        A("--amount", type=float, default=0.08, help="how much bigger at the peak (0.01 to 0.3)"),
        A("--duration", type=float, default=0.5))
    add("transition", cmd_transition, "a whip pan, zoom blur, spin, stretch, ripple, 3D flip, glitch, liquid displace, particles, pixel dissolve, band slice (slice), film burn (burn) or inverted glitch (invertglitch) over a cut, baked into the frames on each side",
        A("--at", required=True, help="the cut (the nearest cut within half a second is used)"),
        A("--kind", default="whip", choices=["whip", "zoom", "pixel", "spin", "stretch", "ripple", "flip", "glitch", "displace", "particles", "maskflash", "slice", "burn", "invertglitch", "blastoff", "vortex"]),
        A("--frames", type=int, default=6, help="frames blurred on each side of the cut"),
        A("--left", action="store_true", help="whip to the left instead of the right (burn: the light comes in from the right)"),
        A("--direction", choices=["right", "left", "up", "down"], help="whip: which way the camera moves (up and down too)"),
        A("--distance", type=float, help="whip: how far it throws the picture, 0 to 3 (1 is the default)"),
        A("--smear", type=float, help="whip: how much it smears, 0.2 to 3 (1 is the default)"))
    add("mask-glitch", cmd_mask_glitch, "the next shot's subject, cut out, blinks over the last frames before a cut (white shape, colour), then the cut",
        A("--at", required=True, help="the cut (the nearest cut within half a second is used)"),
        A("--frames", type=int, default=4, help="frames before the cut, 2 to 12"),
        A("--mask", help="a picture of the subject's mask (white = subject); else it is found"),
        A("--method", default="auto", choices=["auto", "person", "centre"],
          help="how to find the subject: a person, or the main object in the middle of the frame"))
    add("cover-find", cmd_cover_find, "where a clip goes nearly black (a hand over the lens): the place for a blackout cut",
        A("clip"), A("--threshold", type=float, default=0.08, help="mean level 0 to 1 counted as black"))
    add("wide-clip", cmd_wide_clip, "a lift shown wide in a vertical frame so the bar and plates stay in view",
        A("source"), A("--start", type=float, required=True), A("--end", type=float, required=True),
        A("--out", required=True), A("--x", type=float, default=0.5, help="centre of the kept part, 0 left to 1 right"),
        A("--share", type=float, default=0.62, help="share of the source width kept (0.62 shows a full barbell)"),
        A("--fill", default="blur", choices=["blur", "film"], help="blur: the shot blurred above and below; film: black bars"),
        A("--top", type=float, default=0.0, help="top of the kept box, 0 to 1 (with --bottom: the box around lifter and bar)"),
        A("--bottom", type=float, default=1.0, help="bottom of the kept box, 0 to 1"),
        A("--fps", type=float))
    add("behind", cmd_behind, "put a text layer (e.g. a rendered big_title) behind the person in a vertical clip",
        A("base", help="the 1080x1920 clip"), A("text", help="transparent .mov, same start"), A("--out", required=True),
        A("--fps", type=float, default=30.0),
        A("--hollow", type=int, default=0, help="hollow text: keep the letters' outline this many pixels wide across him (6 suits a 400 px title)"))
    add("summon", cmd_summon, "a creature or character standing behind you in a photo, in the pixel look",
        A("photo"), A("character", nargs="+",
                      help="dex:NAME[:art|gba|home|shiny] (a real creature, downloaded), an image file, or a web address"),
        A("--out", required=True, help="the picture; a folder when you give several characters"),
        A("--mask", help="a person mask (white = you) instead of finding you with MediaPipe"),
        A("--place", default="auto", choices=["auto", "behind", "beside", "sky", "air", "float", "shoulder", "ground"],
          help="where it goes; auto picks from its real size and kind"),
        A("--pose", help="art, home, front, back, gba, dp, bw, showdown, showdown-back, shiny (default: the best fit of several)"),
        A("--my-height", type=float, default=1.8, help="your height in metres, to scale creatures to their real size"),
        A("--height", type=float, help="its height as a share of yours (overrides real size)"),
        A("--side", default="auto", choices=["auto", "left", "right", "centre"]),
        A("--lift", type=float, default=0.0, help="raise it off the ground, as a share of your height (fliers)"),
        A("--offset", type=float, default=0.0, help="move it sideways, as a share of the width"),
        A("--pixel", type=int, help="size of one pixel on screen (default: the photo width / 120)"),
        A("--detail", type=int, help="how many pixels tall the art becomes instead (fewer = chunkier)"),
        A("--colours", type=int, default=18, help="palette size of the pixel art"),
        A("--raw", action="store_true", help="keep the art as it is, not pixelated"),
        A("--glow", help="glow colour #rrggbb (default: the character's own colour)"),
        A("--glow-amount", type=float, default=1.0, help="0 for no glow or spill, 1 normal, up to 2"),
        A("--background", default="keep", help="keep, pixel (your photo pixelated), route, night-city, cave, sunset, or an image"),
        A("--block", type=int, help="pixel size of a drawn or pixelated background"),
        A("--options", type=int, default=1, help="write this many different takes (pose, side, mirror) to pick from"),
        A("--sparks", type=int, default=22), A("--flip", action="store_true", help="mirror the character"),
        A("--seed", type=int, default=5),
        A("--stage", default="none", choices=["none", "pop", "dusk", "tint"],
          help="calm the room so you and it lead: pop (darker edges, less colour), dusk (darker), tint (toward its opposite colour)"),
        A("--together", action="store_true", help="all the characters in one picture, composed as a group"),
        A("--camera", type=float, default=1.0,
          help="camera height in metres (about waist height for full-body shots): sets the horizon for perspective"),
        A("--rim", type=float, default=0.0, help="a thin edge of its light on you, 0 (off, the default) to 1"))
    add("summon-sprites", cmd_summon_sprites, "every era's game sprite of one creature on a sheet, to label its gaze",
        A("name"), A("--out", default="sprites.png", help="the sheet to write"))
    add("summon-pose", cmd_summon_pose, "a real creature that complements your pose in a photo, finished in your look",
        A("photo"), A("--out", required=True, help="a folder for the takes and overview.jpg"),
        A("--count", type=int, default=3, help="how many different creatures to try"),
        A("--his-pose", choices=["double-biceps", "flex-one", "back", "side", "arm-out", "relaxed"],
          help="your pose, when the reading is wrong"),
        A("--theme", choices=["tongue", "flex", "punch", "kick", "lift", "eat", "sleep", "hype", "run"],
          help="what you're doing in the photo: picks creatures that do the same (tongue: Lickitung)"),
        A("--look", default="neon", help="the grade over the whole picture (your signature looks), or none"),
        A("--stage", default="pop", choices=["none", "pop", "dusk", "tint"]),
        A("--camera", type=float, default=1.0), A("--mask"),
        A("--finish", default="sprite", choices=["pixel", "sprite", "vector"],
          help="sprite (his pick, 29 Nov): its real game sprite blown up whole; pixel: our pixelation of its art; vector: its "
               "drawing scaled with every line kept"),
        A("--room", default="auto", help="carry the room on beside you when you fill the frame: auto (only when "
                                         "no partner your size fits), none, or a share of the width such as 0.4"))
    add("summon-pick", cmd_summon_pick, "which real creatures suit a photo's colours best",
        A("photo"), A("--mask"), A("--count", type=int, default=5))
    add("fx", cmd_fx, "light, lens and film effects on a clip: halation, bloom, mist, light leaks, grain, weave, flicker, vignette, aberration, lens, dust (presets in fx-list)",
        A("clip"), A("--out", required=True), A("--preset", help="a preset from fx-list, such as halation-classic or super8"),
        A("--effect", help="one effect by name instead of a preset"), A("--set", action="append", help="a setting, key=value (repeatable)"),
        A("--start", default="0"), A("--end"), A("--fade", type=float, default=0.0, help="seconds to fade the effect in and out"))
    add("fx-still", cmd_fx_still, "the same light, lens and film effects on a photo",
        A("photo"), A("--out", required=True), A("--preset"), A("--effect"), A("--set", action="append"))
    add("fx-list", cmd_fx_list, "the light, lens and film presets")
    mv = [A("--preset", help="a move from keyframe-list, such as crash-zoom or freeze-hold"),
          A("--keys", help="keyframes as JSON (text or a .json file): {\"scale\": [[0, 1, \"out\"], [\"4f\", 1.2]]}; laid over --preset"),
          A("--at", default="0", help="when the move starts in the clip"),
          A("--beats", help="beat times 1.0,1.5,... or auto (read from the clip's sound) for the moves that pulse"),
          A("--stretch", type=float, default=1.0, help="stretch the move's timing (2 = twice as long)"),
          A("--strength", type=float, default=1.0, help="scale how far it goes (0.5 = half the zoom, shake or tilt)")]
    add("keyframe", cmd_keyframe, "keyframed moves on a clip: zooms, crash zooms, shakes, whips, slides, tilts, spins, freezes, reverses, speed ramps, "
        "ghost echo, spotlight that follows him, blur, glow, grade and RGB ramps (presets in move-list; any keys with --keys)",
        A("clip"), A("--out", required=True), *mv, A("--next", help="the next clip, for a move that is a transition"),
        A("--who", help="in a two-shot, who the move follows when: 0:left,2.5:right (left, right or both)"),
        A("--fusion", help="also write the move as a Fusion .setting for DaVinci"))
    add("keyframe-fusion", cmd_keyframe_fusion, "a keyframed move as Fusion tools (.setting) to paste on a clip's Fusion page in DaVinci",
        A("--out", required=True), *mv, A("--fps", type=float, default=30.0), A("--size", default="1080x1920"))
    add("keyframe-list", cmd_keyframe_list, "the keyframed moves")
    lg = [A("--logo", help="a PNG logo (its alpha is kept)"), A("--text", help="or words set in one of our fonts (his initials, name)"),
          A("--style", default="pop", help="pop, shine, glitch, stamp, sweep, spin or flicker"),
          A("--font"), A("--colour", default="#ffffff"), A("--outline"), A("--glow", default="#ffffff"),
          A("--size", type=float, default=0.5, help="logo width as a share of the frame")]
    add("stinger", cmd_stinger, "an animated logo: revealed (pop, shine, glitch, stamp, sweep, spin, flicker), held and gone; "
        "transparent .mov for a DaVinci track, on a colour, or over a clip",
        A("--out", required=True), *lg, A("--dur", type=float, default=1.6), A("--over", help="a clip to put it over"),
        A("--at", default="0"), A("--bg", help="a background colour instead of transparent"),
        A("--y", type=float, default=0.5, help="height of its centre, 0 top to 1 bottom"),
        A("--hold-out", action="store_true", help="stay on at the end instead of leaving"))
    add("stinger-cut", cmd_stinger_cut, "a stinger transition: a panel sweeps across the cut with the logo on it and leaves on the next clip",
        A("a"), A("b"), A("--out", required=True), A("--at", required=True, help="when in A the panel starts"), *lg,
        A("--panel", default="#111111"), A("--dur", type=float, default=1.0),
        A("--direction", default="left", choices=["left", "right", "up", "down"], help="the side the panel comes in from"))
    sk = [A("--cut", default="auto", choices=["auto", "person", "flat", "none"],
            help="how the background comes off: its own alpha or a flat backdrop (auto), the person mask, or none"),
          A("--border", type=float, default=0.035), A("--colour", default="#ffffff", help="the die-cut border colour")]
    add("sticker", cmd_sticker, "a meme or reaction sticker slapped on a clip: background off, white die-cut border, shadow, "
        "pops on and rocks, spins, bobs or pulses",
        A("clip"), A("image"), A("--out", required=True), A("--at", default="0"), A("--dur", type=float, default=2.0),
        A("--x", type=float, default=0.5), A("--y", type=float, default=0.3), A("--size", type=float, default=0.35),
        A("--motion", default="rock", choices=["rock", "spin", "bob", "pulse", "still"]), A("--tilt", type=float, default=-6.0), *sk)
    add("sticker-png", cmd_sticker_png, "a picture made into a sticker PNG (background off, die-cut border, shadow) for a DaVinci track",
        A("image"), A("--out", required=True), *sk)
    add("stinger-list", cmd_stinger_list, "the logo reveals and how each is done in DaVinci")
    add("vfx", cmd_vfx, "VFX on a clip: lightning round him, sparks, a chalk clap, drifting smoke, embers, a muscle pump glow, "
        "muscle definition (vfx-list for the settings)",
        A("clip"), A("--out", required=True), A("--effect", required=True), A("--at", default="0"), A("--dur"),
        A("--fade", type=float, default=0.15), A("--set", action="append", help="a setting, key=value"))
    add("vfx-list", cmd_vfx_list, "the VFX and their settings")
    add("greenscreen", cmd_greenscreen, "key out a green (or blue) screen and put him over a picture or a clip",
        A("clip"), A("--bg", required=True), A("--out", required=True), A("--colour", choices=["green", "blue"], default="green"),
        A("--tolerance", type=float, default=0.35), A("--soft", type=float, default=0.12), A("--shrink", type=int, default=1))
    add("voice-clean", cmd_voice_clean, "clean gym dialogue: rumble, hiss and room noise out, presence up, esses softened, compressed, -14 LUFS",
        A("clip"), A("--out", required=True), A("--strength", type=float, default=0.6), A("--loudness", type=float, default=-14.0))
    add("gym-sound", cmd_gym_sound, "make the gym sound bigger: clanks and plate thuds forward, the room lifted a little",
        A("clip"), A("--out", required=True), A("--punch", type=float, default=0.6), A("--room", type=float, default=0.4))
    add("sidechain", cmd_sidechain, "mix music that pumps around the voice (ducks on every word, swells back in the gaps)",
        A("music"), A("voice"), A("--out", required=True), A("--depth", type=float, default=0.7), A("--release", type=float, default=0.2))
    add("volume-keys", cmd_volume_keys, "volume keyframes on a clip's sound: [[t, dB], ...] or swell-drop, silence-before, fade-in, fade-out, duck-talk",
        A("clip"), A("--out", required=True), A("--keys", required=True), A("--at", default="0"))
    add("music-layers", cmd_music_layers, "dynamic music layering: stems switched on and off by section",
        A("stems", nargs="+"), A("--plan", required=True, help='[[0, [0]], [8, [0, 1]], [16, [0, 1, 2]], [24, []]]'),
        A("--out", required=True), A("--fade", type=float, default=0.5))
    add("track-pin", cmd_track_pin, "pin a card, picture or text to a flat surface that moves with the camera (a wall, a screen, a poster)",
        A("clip"), A("--out", required=True), A("--box", required=True, help="the surface on the first frame: x,y,w,h in shares"),
        A("--card", help="a picture (PNG with alpha works)"), A("--text"), A("--start", default="0"), A("--end"),
        A("--fit", choices=["contain", "fill"], default="contain", help="fill stretches it over the box (screen replacement)"),
        A("--opacity", type=float, default=1.0), A("--colour", default="#ffffff"), A("--path", help="save the corners per frame (JSON)"),
        A("--perspective", action="store_true", help="let it tilt in depth too (screens filmed at an angle)"))
    add("paint-out", cmd_paint_out, "paint out a logo, sign or distraction in a box (held still, or --track with the camera)",
        A("clip"), A("--out", required=True), A("--box", required=True), A("--start", default="0"), A("--end"),
        A("--track", action="store_true"))
    add("rapid-montage", cmd_rapid_montage, "a rapid-fire montage: the liveliest 3-5 frames of each clip, cut on the beats of a song",
        A("clips", nargs="+"), A("--out", required=True), A("--music"), A("--music-start", type=float, default=0.0),
        A("--beats", help="beat times instead of reading the song"), A("--frames", type=int, default=4),
        A("--per-beat", type=int, default=1), A("--slow-every", type=int, default=0, help="every Nth piece a slow-motion hold"),
        A("--slow", type=float, default=2.5), A("--count", type=int), A("--size", default="1080x1920"),
        A("--zoom-out", type=float, default=0.0, help="one smooth zoom from this scale to 100%% across all the cuts (1.5)"),
        A("--build-up", action="store_true", help="speed the cutting up toward the end: 4 beats a cut, then 2, 1, then half a beat"),
        A("--finish", choices=["levelup", "flashes"], help="a finisher over the cuts: levelup (pixel flash on each cut, LEVEL UP card on the fast end) or flashes"),
        A("--finish-text", default="LEVEL UP!"), A("--finish-sub", help="a stat line under the card, e.g. 'STR 98 > 99'"))
    add("montage-finish", cmd_montage_finish, "a finisher over a montage's cuts: a flash on every cut and, in the pixel look, a LEVEL UP "
        "card over the fast end that bumps on each cut",
        A("clip"), A("--out", required=True), A("--cuts", default="auto", help="cut times 1.2,1.8,... or auto (found in the video)"),
        A("--style", default="levelup", choices=["levelup", "flashes"]), A("--text", default="LEVEL UP!"), A("--sub"),
        A("--at", help="when the card comes in (default: where the fast cuts start)"), A("--flash", type=float, default=0.85),
        A("--colour", default="#ffffff"))
    add("crosscut", cmd_crosscut, "cross-cut two scenes on one clock (twin A vs twin B, the lift and the crowd)",
        A("a"), A("b"), A("--out", required=True), A("--every", type=float, default=1.5),
        A("--sound", choices=["a", "b", "both"], default="a"), A("--size", default="1080x1920"))
    add("interrupts", cmd_interrupts, "pattern interrupts: change the framing every 2-4 s on a talking clip (punch in, out, tilt)",
        A("clip"), A("--out", required=True), A("--every", type=float, default=3.0), A("--start", default="0"),
        A("--fusion", help="also write it as a Fusion .setting"))
    add("timelapse", cmd_timelapse, "a clip as a time-lapse (a workout or a meal prep compressed), the skipped frames smeared in",
        A("clip"), A("--out", required=True), A("--speed", type=float, default=8.0),
        A("--blend", type=float, default=1.0, help="0 strobes (one frame in N), 1 smears all of them in"))
    add("stabilise", cmd_stabilise, "steady handheld footage: smooth keeps the walk and takes out the shake, lock holds it like a tripod",
        A("clip"), A("--out", required=True), A("--mode", choices=["smooth", "lock"], default="smooth"),
        A("--smooth", type=float, default=1.0, help="seconds the camera path is smoothed over"),
        A("--max-zoom", type=float, default=1.25, help="the most it may zoom in to hide the edges"))
    add("hyperlapse", cmd_hyperlapse, "a moving time-lapse: steadied, then sped up (a walk through the gym)",
        A("clip"), A("--out", required=True), A("--speed", type=float, default=8.0), A("--smooth", type=float, default=2.0),
        A("--blend", type=float, default=0.5))
    add("checklist", cmd_checklist, "Michael's 150-item effects checklist: built, partly built or missing, by section",
        A("--detail", action="store_true", help="list the items not built yet"), A("--all", action="store_true", help="with --detail, list every item"))
    add("grade-list", cmd_grade_list, "the colour grades, each written out node by node")
    add("grade-steps", cmd_grade_steps, "how to build one grade by hand in DaVinci Resolve, node by node", A("name"))
    add("grade-export", cmd_grade_export, "write a grade's LUT (for look-use), one LUT per node and its step sheet", A("name", help="a grade, or all"))
    add("grade-apply", cmd_grade_apply, "put a grade on the open Resolve timeline's clips, node by node where the clips have the nodes", A("name"))
    add("grade-preview", cmd_grade_preview, "one still through many grades, labelled, to pick from",
        A("photo"), A("--out", required=True), A("--names", help="grades, comma separated (default all)"))
    add("grade-clip", cmd_grade_clip, "a copy of a clip with a grade baked in", A("clip"), A("name"), A("--out", required=True))
    add("card", cmd_card, "the breakdown layout: you talking full frame, dimmed, with a screen card over the lower middle",
        A("face", help="you talking"), A("card", help="the screen recording, chart or clip to explain"), A("--out", required=True),
        A("--y", type=float, default=0.64, help="the card's centre as a share of the height (0.3 to 0.8)"),
        A("--size", type=float, default=0.9, help="card width as a share of the frame width (0.4 to 1)"),
        A("--dim", type=float, default=0.7, help="how bright the room stays behind the card (0.2 to 1)"),
        A("--face-start", type=float, default=0.0), A("--card-start", type=float, default=0.0), A("--duration", type=float),
        A("--marks", help="hand-drawn marks over the card, e.g. 'arrow 0.2,0.45 0.4,0.6 @0.5;circle 0.6,0.66 0.1 @1.4' "
          "(shares of the frame, @ seconds)"))
    add("react", cmd_react, "a reaction layout: a clip full frame with your face-cam boxed in a corner",
        A("clip", help="what you react to"), A("face", help="your face-cam recording"), A("--out", required=True),
        A("--corner", default="bottom-left", choices=["bottom-left", "bottom-right", "top-left", "top-right"]),
        A("--size", type=float, default=0.40, help="face box width as a share of the frame width (0.2 to 0.6)"),
        A("--clip-start", type=float, default=0.0), A("--face-start", type=float, default=0.0),
        A("--duration", type=float), A("--sound", default="face", choices=["face", "clip", "both"]),
        A("--fps", type=float, default=30.0))
    add("split", cmd_split, "two clips at once, stacked or side by side (these can coexist, day 1 vs now)",
        A("a", help="top (stack) or left (side) clip"), A("b", help="bottom or right clip"), A("--out", required=True),
        A("--layout", default="stack", choices=["stack", "side"]), A("--gap", type=int, default=8),
        A("--colour", default="white"), A("--a-start", type=float, default=0.0), A("--b-start", type=float, default=0.0),
        A("--duration", type=float), A("--sound", default="a", choices=["a", "b", "both"]),
        A("--fps", type=float, default=30.0), A("--a-x", type=float, default=0.5), A("--b-x", type=float, default=0.5))
    add("speech-only", cmd_speech_only, "copy a clip with its sound muted wherever nobody is talking",
        A("source"), A("--transcript", required=True, help="word timings of the source"), A("--out", required=True))
    add("export", cmd_export, "render the edit to a file ready to post, then check it", A("out", nargs="?"), *out,
        A("--fit", default="fill", choices=["fill", "fit"], help="fill crops to cover the frame; fit keeps it all with bars"),
        A("--no-sounds", action="store_true"), A("--no-music", action="store_true"),
        A("--voice-chain", action="store_true",
          help="clean up the voice: high-pass, EQ, de-esser and gentle compression (docs/techniques/voice-sound.md)"),
        A("--no-check", action="store_true"))
    add("finish", cmd_finish, "after an edit is done: recipe check, export, file check, record and a small preview, in one go",
        A("out", nargs="?"), *out, A("--file", help="a file rendered in Resolve: check and record that instead of exporting"),
        A("--seconds", type=float, help="how long a --file should be"),
        A("--fit", default="fill", choices=["fill", "fit"]), A("--voice-chain", action="store_true"),
        A("--transcript", help="word timings of the finished video, for the record's speech measures"),
        A("--anyway", action="store_true", help="export even though the recipe is not complete"),
        A("--no-preview", action="store_true"), A("--preview-dir", help="default: the project files previews folder, else exports/previews"))
    add("recipe-set", cmd_recipe_set, "say what the edit list cannot know about this video (goal, hook, look, what it tests)",
        A("--goal"), A("--intent", help="the lens it is judged by, such as reach or follows"), A("--series"), A("--episode"), A("--idea", help="the calendar idea, such as i84"), A("--look"),
        A("--grade"), A("--fonts", nargs="*"), A("--captions", help="the caption preset"), A("--hook-line"),
        A("--hook-type", help="a hook type from `stylebrain hooks`"), A("--hook-clip", help="a ledger id, such as h-..."),
        A("--hook-mode", choices=["front", "over"]), A("--hook-spoken", help="the first spoken line"),
        A("--hook-draft", action="store_true", help="the hook line is a draft he has not approved"),
        A("--angle", help="what this version is going for"), A("--hypothesis", help="what this version tests"),
        A("--parent", help="the recipe this one was remixed from"), A("--post", help="the post's shortcode"),
        A("--template", help="the template it was built from"))
    add("recipe-save", cmd_recipe_save, "write this video's recipe (export does this by itself, beside the file)",
        A("--out", help="the recipe file to write"), A("--video", help="the finished file it goes beside"))
    add("recipe-show", cmd_recipe_show, "read a recipe file", A("file"), A("--id"), A("--steps", action="store_true"),
        A("--json", action="store_true"))
    add("recipe-run", cmd_recipe_run, "rebuild a recipe as a new project, with files or words swapped", A("file"),
        A("name", help="the new project's name"), A("--id", help="which recipe, when the file holds a reel's set"),
        A("--swap", nargs="*", help="OLD=NEW: replace a path or text in every step (new footage, a new hook line)"))
    add("export-check", cmd_export_check, "check a finished file (from here or from Resolve) before posting", A("file"), *out,
        A("--seconds", type=float, help="how long it should be"), A("--no-sheet", action="store_true"),
        A("--talking", action="store_true", help="he talks over music: note if the music sits too close under the words"),
        A("--json", action="store_true"))
    add("clip-find", cmd_clip_find, "propose reel-length moments from a long recording, for judging", A("video"),
        A("--transcript", help="word timings (default: VIDEO.words.json or the YouTube .en-orig.vtt beside it, "
                               "else it is transcribed)"),
        A("--count", type=int, default=8), A("--min", type=float, default=15.0), A("--max", type=float, default=60.0),
        A("--skip-intro", type=float, default=0.0, help="seconds at the start to leave out"),
        A("--out", help="folder for the clips (default: exports/clips/VIDEO-NAME)"))
    add("clip-cut", cmd_clip_cut, "cut, frame, caption, render and score the candidates, then write a review sheet",
        A("dir", help="the folder clip-find wrote"),
        A("--judge", help="judgements JSON (default: DIR/judgements.json)"),
        A("--only", help="candidate ids, comma separated"), A("--size", help="default: 1080x1920"),
        A("--hook-seconds", type=float, help="how long the text hook stays (default: the whole clip)"),
        A("--title"), A("--no-render", action="store_true", help="plan and score only, no video"),
        A("--all", action="store_true", help="also cut candidates the judgements leave out (by default only judged ones are cut)"),
        A("--no-captions", action="store_true"), A("--no-reframe", action="store_true"),
        A("--punch-ins", action="store_true", help="alternate a 1.15x punch-in at sentence starts (off unless asked)"),
        A("--layout", default="crop", choices=["crop", "clipper"],
          help="crop follows the subject in 9:16; clipper fits the whole picture between bands with the hook as headline"))
    add("clip-compile", cmd_clip_compile, "join the best cut clips into a ranked count-down (\"Top 3 ...\"), number 1 last",
        A("dir", help="the folder clip-cut wrote"), A("--title", required=True, help="top band, such as 'Top 3 Togi moments'"),
        A("--top", type=int, default=3, help="how many of the ranked clips (default 3)"),
        A("--ids", help="clip ids, best first, instead of the ranking"), A("--size", help="default: 1080x1920"),
        A("--no-render", action="store_true"), A("--no-captions", action="store_true"))
    add("footage-setup", cmd_footage_setup, "find Google Drive and set the inbox, finals and footage library folders",
        A("--inbox", help="default: My Drive/Style Brain/Inbox"), A("--finals", help="default: My Drive/Style Brain/Finals"),
        A("--library", help="where footage is kept, such as the SSD (default: Videos/Style Brain Footage)"))
    add("footage-status", cmd_footage_status, "show the footage folders, free space and what is waiting in the inbox")
    add("footage-pull", cmd_footage_pull, "copy new footage from the Drive inbox (or a camera card) into the library",
        A("--source", help="pull from this folder instead, such as a camera card's DCIM"),
        A("--name", help="name the shoot, such as 'bench day'"), A("--dry-run", action="store_true"))
    add("footage-list", cmd_footage_list, "list the shoots in the footage library")
    add("footage-clips", cmd_footage_clips, "full paths of one shoot's clips", A("shoot"),
        A("--kind", help="phone, camera, drone, action-cam, audio, photos or other"))
    add("footage-index", cmd_footage_index, "index clips so footage is picked by lookup (no clips: what the index is missing)",
        A("clips", nargs="*"), A("--shoot", help="index every video of this shoot"),
        A("--reps", action="store_true", help="read the reps of clips not read yet (slower)"),
        A("--read-lift", action="store_true", help="read the lift from the body (needs MediaPipe); an unsure reading is kept as a guess"),
        A("--transcripts", help="a folder of NAME.words.json files, when they are not beside the clips"),
        A("--lift", choices=["bench", "squat", "deadlift", "sumo"], help="name the lift by hand"),
        A("--tag", help="tags to add, separated by commas (b-roll, flex, walk ...)"), A("--note"))
    add("footage-find", cmd_footage_find, "clips that fit: by lift, reps, talking, shoot, tag, length, unused first",
        A("--lift", choices=["bench", "squat", "deadlift", "sumo"]), A("--min-reps", type=int),
        A("--guesses", action="store_true", help="with --lift: also clips the body reader guessed as that lift, after the sure ones"),
        A("--speech", choices=["yes", "no"]), A("--words", help="words his line starts with"),
        A("--unused", action="store_true", help="only clips no finished video has used"),
        A("--vertical", action="store_true"), A("--wide", action="store_true"), A("--shoot"), A("--tag"),
        A("--min-seconds", type=float), A("--max-seconds", type=float),
        A("--paths", action="store_true", help="print paths only"), A("--json", action="store_true"))
    add("look-next", cmd_look_next, "the look for the next video, so neighbouring videos differ",
        A("--avoid", type=int, help="how many of the last videos' looks to leave out (3 by default)"),
        A("--fits", help="looks that suit this video, separated by commas"), A("--json", action="store_true"))
    add("gc", cmd_gc, "the garbage man: list (and with --yes delete) one-use renders, frame dumps and downloads; "
        "keeps footage, exports, assets, markers and plans",
        A("reel", nargs="?", help="only this reel folder"), A("--yes", action="store_true"),
        A("--json", action="store_true"), A("--rules", action="store_true", help="print what is kept and what goes"),
        A("--hold", action="append", help="never sweep this reel"), A("--unhold", action="append"),
        A("--finish", action="append", help="mark a reel finished: its working files may go"),
        A("--auto", choices=["on", "off"], help="after every edit-lock release, say what could go (it never deletes by itself)"))
    add("dm-log", cmd_dm_log, "the reels he DMs to the burner: merge a dm_scout.js list, list the unstudied ones",
        A("file", nargs="?", help="JSON from dm_scout.js (window.__dm.log)"), A("--sender"),
        A("--mark", help="a shortcode to mark studied"), A("--note"), A("--built", action="append"))
    add("doctor", cmd_doctor, "is this Mac ready: tools, drives, folders, GitHub push, garbage man, free space")
    add("footage-clear", cmd_footage_clear, "remove inbox files that are safely copied, to free Drive space",
        A("--yes", action="store_true"))
    add("footage-final", cmd_footage_final, "copy a finished export to Drive Style Brain/Finals for posting from the phone",
        A("file"))
    # the talking-reel checks, one block
    add("gaze", cmd_gaze, "when he looks at the camera and when he looks away, in a clip (a local face model)",
        A("video"), A("--transcript", help="word timings of the clip: eye contact is then given line by line"),
        A("--sheet", help="save the frames before, during and after each look-away to this image"),
        A("--limit", type=float, default=13.0, help="degrees off his usual gaze that count as away (default 13)"),
        A("--fresh", action="store_true", help="read the clip again"), A("--json", action="store_true"))
    add("gaze-check", cmd_gaze_check, "the look-aways inside each piece of the edit",
        A("--limit", type=float, default=13.0), A("--json", action="store_true"))
    add("gaze-trim", cmd_gaze_trim, "trim look-aways off the start and end of pieces, never into a word",
        A("--limit", type=float, default=13.0), A("--tail", type=float, default=0.2, help="seconds kept after a last word"),
        A("--transcripts", help="folder of word-timing files"), A("--no-words", action="store_true"))
    add("head-check", cmd_head_check, "how far his head jumps across each cut", A("--size"), A("--json", action="store_true"))
    add("head-match", cmd_head_match, "frame every piece so his head is the same size in the same place",
        A("--size"), A("--max-zoom", type=float, default=1.35, help="the most any piece is punched in past the biggest head"),
        A("--zoom", type=float, default=1.0, help="punch every piece in by this much first, to leave room to move the picture"),
        A("--x", type=float), A("--y", type=float,
        help="where his head goes down the frame, 0 to 1 (default: where it sits on average)"))
    add("transcript-doc", cmd_transcript_doc, "the word-for-word transcript document of raw clips, a line per breath",
        A("clips", nargs="+"), A("--out"), A("--title"), A("--transcripts", help="folder of word-timing files"),
        A("--engine"), A("--model"))
    add("takes", cmd_takes, "which take of each line to use: a first pick list, or his pasted picks found in the footage",
        A("clips", nargs="+"), A("--script", help="the script, as a guide"), A("--picks", help="his pick list (a text file)"),
        A("--verbatim", action="store_true", help="keep restarts and stutters inside his picks"),
        A("--out", help="save the plan as JSON"), A("--new", metavar="NAME", help="start a project from the plan"),
        A("--fps", type=float), A("--jcut", type=int, default=5, help="frames the voice leads the picture on each cut"),
        A("--no-sound", action="store_true", help="do not read the sound to place line ends"),
        A("--transcripts", help="folder of word-timing files"), A("--engine"), A("--model"))
    add("cut-check", cmd_cut_check, "repeats, stutters, scraps, clipped words, rushed joins and dead space in the cut",
        A("--transcript", help="word timings of a finished file, in place of the edit"),
        A("--transcripts", help="folder of word-timing files"), A("--json", action="store_true"))
    add("matte-scan", cmd_matte_scan, "drop-outs, flicker and jumps in a cut-out matte, frame by frame",
        A("video"), A("--cuts", help="seconds where the picture cuts on purpose, separated by commas"),
        A("--edit-cuts", action="store_true", help="take the cuts from the current edit"), A("--json", action="store_true"))
    add("glance", cmd_glance, "look at a render by script first: checks, shots and one small picture; --against OLD shows only what changed",
        A("video"), A("--against", metavar="OLD", help="the version before: only the stretches that differ are listed and shown"),
        A("--out", help="where the picture goes (default .stylebrain/glance/NAME.jpg)"),
        A("--no-check", action="store_true", help="skip the loudness and black-frame check"), A("--json", action="store_true"))
    add("plan-brief", cmd_plan_brief, "the content plan in a screenful: counts, the next two weeks, the newest ideas")
    add("box-check", cmd_box_check, "does each planned idea fit the box: loop chain in the note, loop 1 closed by 6 s, hook not the lift, on program, fitness only",
        A("ids", nargs="*", help="idea ids (default: every reel posted in the window)"), A("--start", help="first day, YYYY-MM-DD (default today)"),
        A("--days", type=int, default=14), A("--held", action="store_true", help="check ideas on hold too"), A("--json", action="store_true"))
    add("frames", cmd_frames, "proven creators' scripts as line-by-line frames with [SLOTS] (Vince Wilkinson's Shorts, 16 Dec): list, show one, or write a script from one",
        A("id", nargs="?", help="a frame id; none lists them by views"), A("--creator", help="only this creator's frames (file stem, such as vince)"),
        A("--example", action="store_true", help="fill the stat maxing example values"),
        A("--fill", nargs="*", metavar="SLOT=TEXT", help="values for slots; a slot left out stays in brackets for him"),
        A("--out", help="write the script here (one spoken line per line, # opens: under each)"))
    add("sprint-time", cmd_sprint_time, "time a sprint from a side-on tripod clip by counting frames (first movement at the start cone to the finish cone)",
        A("clip"), A("--start-x", type=float, required=True, help="where the start line is across the frame, 0 (left) to 1 (right)"),
        A("--finish-x", type=float, required=True, help="where the finish line is across the frame, 0 to 1"),
        A("--from", dest="start", type=float, default=0.0, help="start looking here (seconds), after he has settled on the line"),
        A("--to", dest="end", type=float, help="stop looking here (seconds)"),
        A("--stills", metavar="DIR", help="save the start and finish frames with both lines drawn"), A("--json", action="store_true"))
    add("idea-backtest", cmd_idea_backtest, "backtest an idea (not a script) against the creator database: how often past videos of its kind beat their creator's usual, and the similar reels with links",
        A("ids", nargs="*"), A("--like", action="append", metavar="WORDS", help="a word group that says what kind of video it is (repeatable); kept on the idea"),
        A("--all", action="store_true", help="every idea that already has its word groups"), A("--any-kind", action="store_true", help="count long videos too, not only shorts"),
        A("--write", action="store_true", help="save similar reels and the reading on the idea for the dashboard"), A("--json", action="store_true"),
        A("--file", metavar="CANDIDATES.json", help="rank candidate ideas that are not on the calendar yet: a list of {title, what, like}"),
        A("--out", metavar="RESULTS.json", help="with --file: write the candidates with their similar reels and readings"))
    add("box-laws", cmd_box_laws, "his eleven content laws against the planned reels: how many serve each, and which law nothing serves",
        A("--start", help="first day, YYYY-MM-DD (default today)"), A("--days", type=int, default=14),
        A("--tag", nargs="+", metavar="ID=law,law", help="write the LAWS line on ideas, such as i256=before,transformation"),
        A("--json", action="store_true"))
    add("voice-check", cmd_voice_check, "machine-writing tells in a script or a line (not-X-but-Y, closers, dashes, stock words); run before the humanizer skill",
        A("script", help="a file, one spoken line per line, the text itself, or a folder of .txt scripts (one line per script: seconds, blanks left for him, tells, lines that open no question, rules broken)"),
        A("--loops", action="store_true", help="print the loop chain: each line and the question its `# opens:` note leaves"), A("--json", action="store_true"))
    add("idea-loop", cmd_idea_loop, "write an idea's note as a loop chain in the one shape box-check reads", A("id", nargs="?"),
        A("--file", help="many at once: a JSON list of {id, premise, loop1, close, loop2, rehook, length, hook, title, shots}; no id but a title and pillar adds a new idea, and date schedules it"),
        A("--premise"), A("--loop1"), A("--close", type=float, help="the second loop 1 closes"),
        A("--loop2"), A("--rehook"), A("--length", help='such as "40 to 50 s"'),
        A("--hook", help="the first line said or shown"), A("--extra", help="anything else for the note"))
    add("zyloh-ideas", cmd_zyloh_ideas, "then-and-now reel ideas from the list of his old Minecraft clips (maybezyloh-tiktok.tsv), ready for idea-import",
        A("tsv"), A("--top", type=int, default=20), A("--out", default=".stylebrain/zyloh-ideas.json"))
    add("watch", cmd_watch, "the creators on his outlier watch list (audience like his)", A("--niche"))
    add("watch-add", cmd_watch_add, "add a creator to the outlier watch list", A("platform", choices=["youtube", "instagram", "tiktok"]),
        A("handle"), A("--niche", help="gym, powerlifting, hybrid, story ..."), A("--why", help="why their audience is his"), A("--name"))
    add("watch-drop", cmd_watch_drop, "take a creator off the outlier watch list", A("platform"), A("handle"))
    add("outlier-scan", cmd_outlier_scan, "read watched YouTube channels signed out (his Mac; the cloud cannot reach YouTube) and score every video against its channel",
        A("handles", nargs="*", help="@handles, or --watch"), A("--watch", action="store_true", help="every YouTube creator on the watch list"),
        A("--niche"), A("--tab", choices=["shorts", "videos"], default="shorts"), A("--pages", type=int, default=2, help="pages per channel, about 48 Shorts each"),
        A("--details", type=int, default=30, help="look up publish dates for this many top outliers (0: none)"), A("--min", type=float, default=3.0))
    add("outlier-ingest", cmd_outlier_ingest, "add a scan file from the browser script (data/outliers/youtube_outliers.js) or its dates rows to the outlier store",
        A("files", nargs="+"), A("--platform", default="youtube"))
    add("outliers", cmd_outliers, "videos that beat their own creator's usual by the most: x = views / the channel's median video of that kind",
        A("--min", type=float, default=3.0), A("--days", type=int, help="published in the last N days"), A("--kind", choices=["short", "long"]),
        A("--platform"), A("--niche", help="only creators of this niche on the watch list"), A("--top", type=int, default=20), A("--json", action="store_true"))
    add("outlier-break", cmd_outlier_break, "one outlier's card; with fields, save its breakdown (hook, type, idea, format, why, payoff)",
        A("ref", help="youtube:ID, the id or its URL"), A("--hook"), A("--hook-type"), A("--idea"), A("--format"), A("--why"), A("--payoff"))
    add("outlier-study", cmd_outlier_study, "read outliers by script, no model: download, transcribe, read the on-screen text, measure the hook, pacing and format, delete the download",
        A("ref", nargs="?", help="one video (youtube:ID, id or URL); default: the top outliers not yet read"), A("--top", type=int, default=10),
        A("--days", type=int, default=60), A("--min", type=float, default=3.0), A("--minutes", type=float, help="stop starting new ones after this long"), A("--again", action="store_true", help="read ones already read"),
        A("--keep", action="store_true", help="keep the downloaded video"), A("--people", action="store_true", help="also find faces and lifts (slower)"))
    add("outlier-captions", cmd_outlier_captions, "measure outliers from captions read in the browser pane (OF.captions): the transcript with no download",
        A("files", nargs="+"), A("--platform", default="youtube"))
    add("outlier-patterns", cmd_outlier_patterns, "what the studied outliers share: hook types, formats, length, first cut, stakes (a count, not an opinion)",
        A("--days", type=int), A("--min", type=float, default=3.0), A("--json", action="store_true"))
    add("outlier-merge", cmd_outlier_merge, "fold another outlier store into this one (his Mac's into the shared one, or back)", A("stores", nargs="+"))
    add("outlier-run", cmd_outlier_run, "the whole round by script: scan the watch list, date the outliers, study the new ones, print the patterns",
        A("--niche"), A("--tab", choices=["shorts", "videos"], default="shorts"), A("--pages", type=int, default=2), A("--details", type=int, default=30),
        A("--min", type=float, default=3.0), A("--days", type=int, default=60), A("--study", type=int, default=10, help="outliers to read this round"))
    add("creators", cmd_creators, "the creator database: how many are watched, candidates, off-niche; what is due for a scan",
        A("--list", nargs="?", const="all", help="list them (all, or one of candidate, watched, off-niche, small, gone)"), A("--top", type=int, default=40),
        A("--due", type=int, nargs="?", const=40, help="only print the handles due for a scan (for the browser script)"), A("--json", action="store_true"))
    add("creator-discover", cmd_creator_discover, "find creators by script: searches, hashtag pages and the videos beside his outliers (library/knowledge/creator-seeds.json)",
        A("--queries", type=int, default=6, help="searches and hashtags this round (the ones run longest ago)"), A("--related", type=int, default=6),
        A("--resolve", type=int, default=20, help="Shorts to look up for their channel"), A("--pause", type=float, default=1.0, help="seconds between requests"),
        A("--file", nargs="+", help="channels found in the browser pane (OF.find) instead of asking YouTube from here"))
    add("creator-crawl", cmd_creator_crawl, "scan the creators that are due, inside a budget; stops and resumes, judges candidates by the niche word list, shortlists the outliers",
        A("--max", type=int, default=40, help="creators this round"), A("--minutes", type=float, default=20), A("--pages", type=int, default=2),
        A("--backfill-pages", dest="backfill_pages", type=int, default=6, help="pages on a creator's first scan (48 Shorts a page)"),
        A("--tab", choices=["shorts", "videos"], default="shorts"), A("--details", type=int, default=60), A("--pause", type=float, default=1.0),
        A("--min", type=float, default=3.0), A("--days", type=int, default=60), A("--shortlist", type=int, default=200, help="outliers kept in store.json"),
        A("--file", nargs="+", help="scan files from the browser pane (OF.scan) instead of asking YouTube from here"))
    add("outlier-terms", cmd_outlier_terms, "title words and phrases outliers carry more often than ordinary videos, across creators (a count over every scanned video)",
        A("--days", type=int, default=90), A("--min", type=float, default=3.0), A("--videos", type=int, default=5), A("--creators", type=int, default=3),
        A("--kind", choices=["short", "long"], default="short"), A("--top", type=int, default=30), A("--json", action="store_true"))
    add("outlier-search", cmd_outlier_search, "search every title, transcript and on-screen word in the creator database",
        A("words", nargs="+"), A("--min", type=float, default=0, help="only videos at this many x their creator's usual"),
        A("--part", choices=["title", "said", "shown", "description"]), A("--top", type=int, default=20), A("--json", action="store_true"))
    add("creator-round", cmd_creator_round, "the whole loop at any size, no model: find creators, scan those due, shortlist, read the new outliers, index, count",
        A("--no-discover", dest="discover", action="store_false"), A("--queries", type=int, default=6), A("--related", type=int, default=6),
        A("--resolve", type=int, default=20), A("--max", type=int, default=40), A("--minutes", type=float, default=20), A("--pages", type=int, default=2),
        A("--backfill-pages", dest="backfill_pages", type=int, default=6), A("--details", type=int, default=60), A("--pause", type=float, default=1.0),
        A("--min", type=float, default=3.0), A("--days", type=int, default=60), A("--shortlist", type=int, default=200),
        A("--study", type=int, default=10, help="outliers to download and read this round (0: none)"),
        A("--study-minutes", dest="study_minutes", type=float, default=30))
    add("hook-study", cmd_hook_study, "read the first 12 s of each watched creator's outliers and their ordinary twins by script (no model): what is said, shown, cut and lifted",
        A("--per-creator", dest="per_creator", type=int, default=4, help="outliers per creator (each brings one ordinary video)"),
        A("--max", type=int, default=60), A("--minutes", type=float, default=30), A("--min", type=float, default=3.0),
        A("--no-people", dest="no_people", action="store_true", help="skip finding the lift (faster; 'opens on the lift' stays unknown)"),
        A("--dry", action="store_true", help="only list what would be studied"))
    add("hook-backtest", cmd_hook_backtest, "which hook traits sit on outliers more often than on the same creator's ordinary videos: odds, range, videos, creators",
        A("--min", type=float, default=3.0), A("--solid", action="store_true", help="leave out traits on too few videos"),
        A("--unpaired", action="store_true", help="also count outliers read in full, which have no ordinary twin"), A("--json", action="store_true"))
    add("hook-score", cmd_hook_score, "score a hook he has not filmed against the backtest: what he says and shows in the first 3 s, the first cut, the lift",
        A("--said", help="what is said in the first 3 s"), A("--shown", help="on-screen text in the first 3 s (/ between lines)"),
        A("--then", help="what is said next, by 6 s (closes the loop)"), A("--first-cut", dest="first_cut", type=float, help="seconds to the first cut"),
        A("--speaks-at", dest="speaks_at", type=float, default=0.2), A("--lift-first", dest="lift_first", action="store_true"),
        A("--no-lift-first", dest="no_lift_first", action="store_true"), A("--min", type=float, default=3.0), A("--json", action="store_true"))
    add("growth", cmd_growth, "which watched creators grew fast and which are long established (upload history, view trend), and what the two groups do differently",
        A("--dates", action="store_true", help="first read the upload dates it needs from YouTube (his Mac; two light requests a creator)"),
        A("--compare", action="store_true", help="only the comparison"), A("--pause", type=float, default=1.0), A("--json", action="store_true"))
    add("creator-card", cmd_creator_card, "one creator to take from: growth numbers, their series and how each does, their biggest outliers with the hook as read, their winning title words",
        A("creators", nargs="+", help="@handles"), A("--top", type=int, default=8), A("--json", action="store_true"))
    add("outlier-remix", cmd_outlier_remix, "his version of an outlier: what to keep, his box rules, and a blank batch for idea-loop --file",
        A("ref"), A("--out", help="write the blank batch here"), A("-n", type=int, default=3), A("--pillar", default="strength"))
    add("outlier-remix-check", cmd_outlier_remix_check, "a filled remix batch against the box and his rules, before it touches the calendar", A("file"))
    add("idea-find", cmd_idea_find, "the ideas most like some words (check for a duplicate before adding one)",
        A("words", nargs="+"), A("--top", type=int, default=8))
    add("listicle-plan", cmd_listicle_plan, "a ranked list planned as shots, length and the countdown or tier graphic's params (items best first)",
        A("title"), A("items", nargs="+", help="ITEM or ITEM=NOTE, best (#1) first"),
        A("--secs", type=float, default=2.0, help="seconds per item (default 2)"),
        A("--hook", type=float, default=1.5, help="seconds of title card before the first reveal"),
        A("--last", type=float, default=1.5, help="#1 stays this many times longer"),
        A("--tease", default="WAIT FOR #1"), A("--tiers", help="tier letters such as SABC for a tier list instead"),
        A("--save", help="write the graphic params JSON here"))
    add("trend-sources", cmd_trend_sources, "trend roundup pages due for a read, the web-fetch prompt for them, and marking them read",
        A("--prompt", action="store_true", help="print the instructions for a web-fetch agent"),
        A("--read", nargs="+", metavar="NAME", help="mark these pages read today"))
    add("trend-stale", cmd_trend_stale, "trend ideas not yet posted whose newest dated evidence is old (re-check or drop them)",
        A("--days", type=int, default=14, help="older than this many days (default 14)"))
    add("plan-sync", cmd_plan_sync, "fetch the shared plan, send it back (refused if someone else changed it), or pack old backups into one zip",
        A("action", choices=["pull", "push", "pack"]), A("--label", help="what this push was for, kept with its backup"),
        A("--shared", help="the shared folder (default /mnt/project-files/content-calendar)"),
        A("--force", action="store_true", help="push over a shared plan that changed since the pull"),
        A("--keep-files", action="store_true", help="pack: copy into the zip but leave the loose files"))
    add("build", cmd_build, "build the current edit in Resolve as a new timeline", A("--name"))

    args = p.parse_args(argv)
    try:
        # Every command that changes a project goes in its journal, so a recipe's steps are the real ones.
        target = args.name if args.command in ("new", "auto") else (args.project or current_project())
        before = Store(target).head() if target and Store(target).exists() else 0
        args.fn(args)
        if args.command == "stage-takes" and args.plan:      # the project is named by the plan, known only once it is read
            before, target = (before if target == args.name else 0), args.name
        if target and Store(target).exists() and Store(target).head() != before:
            from . import recipes
            recipes.journal(Store(target), list(argv if argv is not None else sys.argv[1:]), before, Store(target).head())
    except EditError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()

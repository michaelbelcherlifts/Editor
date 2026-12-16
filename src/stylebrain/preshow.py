"""The review that runs BEFORE Michael sees anything. No passing receipt, no "check this".

Written after 14 Dec 2026, when version after version went to him unreviewed: a grade that "looks worse
than the original footage" with lighting that was "not consistent", one-frame blips at 19 cuts, pictures
"stretched or squeezed", clips "pointing at my legs and not my self", a two-leg extension shown while he
said single-leg, pauses still in his speech, and picture 11 frames shorter than the sound. Every one of
those is measured here, by script, on the exact file he would be shown:

  frame      the picture is the right shape and its pixels are square (nothing squeezed in the encode)
  sync       picture and sound are the same length, to the frame
  blips      no one-frame flashes or bounces: two jumps closer together than a shot can be
  black      no black gap frames inside the video
  pauses     no silence in his speech longer than the limit (give the voice-only track when there is music)
  grade      against the ungraded cut: not darker, not greyer, saturation not boosted, light no less even
  overlays   every picture and clip laid over him: shown at its own shape, him in the middle of the crop
             (measured with the pose model when it is installed), and what it shows agrees with what he says
  reviewer   somebody other than the one who made the change looked at the frame sheet and wrote what they saw

`review()` returns the rows and writes a receipt beside the video, tied to that file's size and time, so
a re-render needs a new review. `receipt_ok()` is what a thread checks before it writes to him.
A check that could not be run is "not checked", and "not checked" is not a pass.
"""

from __future__ import annotations

import json
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

from .edl import EditError
from .media import run

MIN_SHOT = 0.2          # seconds: two jumps closer than this are a blip, not two cuts
SPIKE_TIMES = 4.0       # a jump is a frame that changes this many times more than the frames around it ...
SPIKE_FLOOR = 1.5       # ... and by at least this much (mean luma change, 0 to 255, at 160 px wide)
MAX_PAUSE = 0.6         # seconds of silence allowed inside his speech
SILENCE_DB = -35.0
DARKER = 0.93           # graded mean brightness under this share of the source: darker than the original
GREYER = 0.85           # graded saturation under this share: greyed
BOOSTED = 1.10          # over this share: a saturation boost, which he ruled out for good
UNEVEN = 1.15           # light may not vary this much more than it did in the source
SAME_LIGHT_SWING = 6.0  # one room, one light: brightness may swing this many levels over the whole video
STRETCH = 0.03          # an overlay's shape may differ this much from the box it is shown in
OFF_CENTRE = 0.15       # him this far from the middle of a crop is off centre
HEAD_BAND = (0.06, 0.6) # his nose sits in this band of the crop's height (not his legs)
ONE = {"single", "one", "unilateral", "each", "1"}
TWO = {"two", "both", "double", "bilateral", "2"}
SIDES = ({"left"}, {"right"})
SUFFIX = ".preshow.json"


def _row(check: str, state: str, detail: str) -> dict:
    return {"check": check, "state": state, "detail": detail}


# ------------------------------------------------------------------ reading the file

def streams(video: str) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)], text=True).stdout
    found = json.loads(out)
    info: dict = {"duration": float(found.get("format", {}).get("duration") or 0)}
    for s in found.get("streams", []):
        kind = s.get("codec_type")
        if kind in ("video", "audio") and kind not in info:
            info[kind] = s
    return info


def _fps(v: dict) -> float:
    a, _, b = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").partition("/")
    try:
        return float(a) / float(b or 1) or 30.0
    except (ValueError, ZeroDivisionError):
        return 30.0


def frame_rows(info: dict, want: tuple[int, int] | None) -> list[dict]:
    v = info.get("video")
    if not v:
        return [_row("frame", "fail", "the file has no picture")]
    w, h = int(v["width"]), int(v["height"])
    sar = v.get("sample_aspect_ratio") or "1:1"
    if sar not in ("1:1", "0:1", "N/A"):
        return [_row("frame", "fail", f"{w}x{h} with pixels of shape {sar}: the picture is squeezed in the encode")]
    if want and abs(w / h - want[0] / want[1]) > 0.01:
        return [_row("frame", "fail", f"{w}x{h} is not the shape of {want[0]}x{want[1]}")]
    return [_row("frame", "pass", f"{w}x{h}, square pixels")]


def sync_rows(info: dict) -> list[dict]:
    v, a = info.get("video"), info.get("audio")
    if not v or not a:
        return [_row("sync", "pass" if v else "fail", "no sound in the file" if v else "no picture")]
    try:
        dv, da = float(v["duration"]), float(a["duration"])
    except (KeyError, ValueError):
        return [_row("sync", "unchecked", "the file does not say how long its picture and sound are; export as .mp4 or .mov")]
    frames = abs(dv - da) * _fps(v)
    if frames > 1.5:
        return [_row("sync", "fail", f"picture is {dv:.3f} s and sound is {da:.3f} s: {frames:.0f} frames apart, "
                                     "so lips drift. A trim was applied to one and not the other.")]
    return [_row("sync", "pass", f"picture and sound are the same length ({dv:.2f} s)")]


def frame_changes(video: str) -> list[tuple[float, float]]:
    """(time, how much the picture changed from the frame before) for every frame, small and grey."""
    out = run(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
               "scale=160:-2,format=gray,tblend=all_mode=difference,signalstats,"
               "metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"], text=True).stdout
    rows, t = [], None
    for line in out.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
        elif line.startswith("lavfi.signalstats.YAVG=") and t is not None:
            rows.append((t, float(line.split("=", 1)[1])))
    return rows


def jumps(changes: list[tuple[float, float]], window: int = 12) -> list[float]:
    """Times where the picture jumps: a frame that changes far more than the frames around it."""
    out = []
    values = [v for _, v in changes]
    for i, (t, v) in enumerate(changes):
        if i == 0:
            continue                # the first frame is compared with nothing
        near = values[max(1, i - window):i] + values[i + 1:i + 1 + window]
        base = statistics.median(near) if near else 0.0
        if v > max(SPIKE_FLOOR, base * SPIKE_TIMES):
            out.append(t)
    return out


def blips(times: list[float], min_shot: float = MIN_SHOT) -> list[tuple[float, float]]:
    """Pairs of jumps too close together to be two cuts: a flash frame, a one-frame piece, a bounce."""
    return [(a, b) for a, b in zip(times, times[1:]) if b - a < min_shot]


def blip_rows(video: str) -> list[dict]:
    cuts = jumps(frame_changes(video))
    bad = blips(cuts)
    if bad:
        where = ", ".join(f"{a:.2f} s" for a, _ in bad[:12]) + (" ..." if len(bad) > 12 else "")
        return [_row("blips", "fail", f"{len(bad)} blip(s): the picture jumps twice within {MIN_SHOT:g} s at {where}. "
                                      "A piece is too short to be a shot (a sped-up pause, a flash frame, a wipe that pops off).")]
    return [_row("blips", "pass", f"{len(cuts)} jump(s) in the picture, none closer than {MIN_SHOT:g} s to the next")]


def black_rows(video: str, duration: float) -> list[dict]:
    err = run(["ffmpeg", "-v", "info", "-i", str(video), "-an", "-vf", "scale=160:-2,blackdetect=d=0.03:pix_th=0.08",
               "-f", "null", "-"], text=True).stderr
    inside = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
              if float(a) > 0.1 and float(b) < duration - 0.1]
    if inside:
        return [_row("black", "fail", "black frames inside the video at " + ", ".join(f"{a:.2f} s" for a, _ in inside[:10]))]
    return [_row("black", "pass", "no black gap frames")]


def silences(audio: str, longest: float = MAX_PAUSE, db: float = SILENCE_DB) -> list[tuple[float, float]]:
    err = run(["ffmpeg", "-v", "info", "-i", str(audio), "-vn", "-af", f"silencedetect=noise={db:g}dB:d={longest:g}",
               "-f", "null", "-"], text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", err)]
    return list(zip(starts, ends))


def pause_rows(video: str, voice: str | None, duration: float, longest: float, has_audio: bool) -> list[dict]:
    if not (voice or has_audio):
        return [_row("pauses", "unchecked", "no sound to listen to")]
    found = [(a, b) for a, b in silences(voice or video, longest) if a > 0.15 and b < duration - 0.15]
    heard = "his voice track" if voice else "the video's own sound (with music under it, give --voice: music hides pauses)"
    if found:
        return [_row("pauses", "fail", f"{len(found)} pause(s) over {longest:g} s in {heard}: "
                     + ", ".join(f"{a:.2f} to {b:.2f} s" for a, b in found[:10]) + ". Cut them; do not speed them up into one-frame pieces.")]
    return [_row("pauses", "pass", f"no pause over {longest:g} s in {heard}")]


def levels(video: str, per_second: float = 2.0) -> list[tuple[float, float]]:
    """(brightness, saturation) of the picture, a few times a second."""
    out = run(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf",
               f"fps={per_second:g},scale=160:-2,signalstats,metadata=print:file=-", "-f", "null", "-"], text=True).stdout
    ys = [float(x) for x in re.findall(r"lavfi\.signalstats\.YAVG=([\d.]+)", out)]
    ss = [float(x) for x in re.findall(r"lavfi\.signalstats\.SATAVG=([\d.]+)", out)]
    return list(zip(ys, ss))


def _swing(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[int(len(ordered) * 0.95) - 1] - ordered[int(len(ordered) * 0.05)] if len(ordered) >= 4 else 0.0


def grade_compare(graded: list[tuple[float, float]], source: list[tuple[float, float]], same_light: bool = False) -> list[dict]:
    """The grade against the ungraded cut it was made from."""
    if abs(len(graded) - len(source)) > max(2, 0.03 * len(source)) or len(source) < 4:
        return [_row("grade", "unchecked", "the source is not the same cut as the video (different length): give the "
                                           "ungraded export of this same cut with --source")]
    gy, sy = statistics.fmean(y for y, _ in graded), statistics.fmean(y for y, _ in source)
    gs, ss = statistics.fmean(s for _, s in graded), statistics.fmean(s for _, s in source)
    even_g, even_s = statistics.pstdev(y for y, _ in graded), statistics.pstdev(y for y, _ in source)
    swing_g, swing_s = _swing([y for y, _ in graded]), _swing([y for y, _ in source])
    bad = []
    if gy < sy * DARKER:
        bad.append(f"darker than the original (brightness {gy:.0f} against {sy:.0f})")
    if ss > 1 and gs < ss * GREYER:
        bad.append(f"greyer than the original (saturation {gs:.1f} against {ss:.1f})")
    if ss > 1 and gs > ss * BOOSTED:
        bad.append(f"saturation boosted (saturation {gs:.1f} against {ss:.1f}); his rule is never")
    if even_g > even_s * UNEVEN + 0.5:
        bad.append(f"light is less even than in the original (it varies {even_g:.1f} against {even_s:.1f})")
    if same_light and swing_g > SAME_LIGHT_SWING:
        bad.append(f"one room, but brightness swings {swing_g:.0f} levels across the video (the original swings {swing_s:.0f}): "
                   "match the clips to each other first, then add the look")
    if bad:
        return [_row("grade", "fail", "; ".join(bad))]
    note = (f"; note: brightness swings {swing_g:.0f} levels across the video, pass --same-light if it is one room"
            if swing_g > SAME_LIGHT_SWING and not same_light else "")
    return [_row("grade", "pass", f"brightness {gy:.0f} (original {sy:.0f}), saturation {gs:.1f} (original {ss:.1f}), "
                                  f"light as even as the original{note}")]


# ------------------------------------------------------------------ what is laid over him

def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower().replace("-", " ")))


def says_shows(says: str, shows: str) -> str:
    """Why a picture disagrees with the words spoken over it ('' when it does not)."""
    a, b = _words(says), _words(shows)
    for x, y, name in ((ONE, TWO, "one and two"), *((s, o, "left and right") for s, o in (SIDES, SIDES[::-1]))):
        if a & x and b & y and not b & x:
            return f"he says {sorted(a & x)[0]!r} and the picture shows {sorted(b & y)[0]!r} ({name} do not agree)"
        if a & y and b & x and not b & y and name == "one and two":
            return f"he says {sorted(a & y)[0]!r} and the picture shows {sorted(b & x)[0]!r} ({name} do not agree)"
    return ""


def centred(cx: float, nose_y: float) -> str:
    """Why he is not in the middle of a crop ('' when he is). Both numbers are shares of the crop, 0 to 1."""
    if abs(cx - 0.5) > OFF_CENTRE:
        return f"he sits {'left' if cx < 0.5 else 'right'} of centre ({cx:.2f} across; the middle is 0.50)"
    if not HEAD_BAND[0] <= nose_y <= HEAD_BAND[1]:
        return (f"his head is at {nose_y:.2f} down the crop" + (": the crop is on his legs or body, not on him"
                if nose_y > HEAD_BAND[1] or nose_y < 0 else ": his head is cut off at the top"))
    return ""


def measure_him(file: str) -> tuple[float, float] | None:
    """Where he is in a clip or still, by the pose model: (centre of head and chest across, nose height). None when
    the model is not installed or finds nobody."""
    try:
        import numpy as np
        from . import bodypose as bp
        from .media import info
        i = info(file)
        track = bp.read(file, 0.0, min(i.duration, 6.0), per_second=2.0, kind="lite", people=1) if i.duration >= 0.2 else None
    except Exception:
        return None
    if track is None:
        return None
    seen = [p for p in track.image if p is not None]
    if not seen:
        return None
    cx = float(np.mean([np.mean([p[j, 0] for j in (bp.NOSE, bp.L_SHOULDER, bp.R_SHOULDER)]) for p in seen]))
    return cx, float(np.mean([p[bp.NOSE, 1] for p in seen]))


def _shape(file: str) -> tuple[int, int] | None:
    try:
        v = streams(file).get("video")
        return (int(v["width"]), int(v["height"])) if v else None
    except Exception:
        return None


def overlay_rows(rows: list[dict], measure=measure_him) -> list[dict]:
    """Every picture or clip laid over the video, from a list written by whoever placed them.

    Each entry: name, file (as shown, after its crop), box [w, h] it is shown in, says (his words while it is up),
    shows (what is in the picture, written after looking at it), him (true when it is a clip or photo of him),
    subject [across, nose height] when it cannot be measured, looked (true).
    """
    out = []
    for r in rows:
        name = r.get("name") or Path(str(r.get("file", "?"))).name
        bad, notes = [], []
        if not r.get("looked"):
            bad.append("nobody looked at it (set looked after opening the picture)")
        if not (r.get("says") or "").strip() or not (r.get("shows") or "").strip():
            bad.append("it does not say which words it sits on and what it shows")
        else:
            clash = says_shows(r["says"], r["shows"])
            if clash:
                bad.append(clash + ": use a picture of what he says, or keep it and add an asterisk note if he misspoke")
        shape, box = (_shape(r["file"]) if r.get("file") and Path(r["file"]).exists() else None), r.get("box")
        if r.get("file") and shape is None:
            bad.append(f"its file {r['file']} cannot be read")
        elif shape and box and abs((shape[0] / shape[1]) / (box[0] / box[1]) - 1) > STRETCH:
            bad.append(f"stretched or squeezed: the picture is {shape[0]}x{shape[1]} and it is shown in a {box[0]}x{box[1]} "
                       "box. Crop it to the box's shape; never scale one side.")
        elif not box:
            bad.append("no box size, so its shape cannot be checked")
        if r.get("him"):
            found = measure(r["file"]) if r.get("file") and shape else None
            if found is None and r.get("subject"):
                found, how = (float(r["subject"][0]), float(r["subject"][1])), "by eye"
            else:
                how = "measured"
            if found is None:
                bad.append("where he is in the crop was not measured or written down (subject: [across, nose height])")
            else:
                off = centred(*found)
                if off:
                    bad.append(off)
                else:
                    notes.append(f"he is centred ({how}: {found[0]:.2f} across, head at {found[1]:.2f})")
        out.append(_row(f"overlay {name}", "fail" if bad else "pass",
                        "; ".join(bad) if bad else "its own shape, agrees with his words" + ("; " + notes[0] if notes else "")))
    return out


# ------------------------------------------------------------------ the whole review and its receipt

def _stamp(video: str) -> dict:
    st = Path(video).stat()
    return {"size": st.st_size, "mtime": int(st.st_mtime)}


def receipt_path(video: str) -> Path:
    return Path(str(video) + SUFFIX)


def review(video: str, *, kind: str = "talking", source: str | None = None, voice: str | None = None,
           overlays: str | None = None, no_overlays: bool = False, reviewer: str = "", same_light: bool = False,
           frame: tuple[int, int] | None = (1080, 1920), max_pause: float = MAX_PAUSE, no_grade: bool = False,
           write: bool = True) -> dict:
    """Run every check on the file he would be shown. Returns {"passed", "rows", ...} and writes the receipt."""
    if not Path(video).exists():
        raise EditError(f"{video} is not there")
    info = streams(video)
    duration = info["duration"]
    rows = frame_rows(info, frame) + sync_rows(info) + blip_rows(video) + black_rows(video, duration)
    if kind == "talking":
        rows += pause_rows(video, voice, duration, max_pause, "audio" in info)
    if source:
        rows += grade_compare(levels(video), levels(source), same_light)
    elif no_grade:
        rows.append(_row("grade", "pass", "said to have no grade or look on it"))
    else:
        rows.append(_row("grade", "unchecked", "no --source: give the ungraded export of this same cut, or --no-grade "
                                               "when the picture's colour was not touched"))
    if overlays:
        listed = json.loads(Path(overlays).read_text())
        listed = listed.get("overlays", listed) if isinstance(listed, dict) else listed
        rows += overlay_rows(listed) or [_row("overlays", "fail", "the overlay list is empty")]
    elif no_overlays:
        rows.append(_row("overlays", "pass", "said to have nothing laid over the video"))
    else:
        rows.append(_row("overlays", "unchecked", "no --overlays list: write one entry per picture or clip laid over "
                                                  "the video, or pass --no-overlays when there are none"))
    if len(reviewer.strip()) >= 20:
        rows.append(_row("reviewer", "pass", reviewer.strip()))
    else:
        rows.append(_row("reviewer", "unchecked", "no second look: someone other than whoever made the change watches the "
                                                  "frame sheet (stylebrain glance) against the source and writes what they saw, "
                                                  "passed with --reviewer \"who looked and what they found\""))
    report = {"video": str(video), "kind": kind, "when": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "passed": all(r["state"] == "pass" for r in rows), "rows": rows, **_stamp(video)}
    if write:
        receipt_path(video).write_text(json.dumps(report, indent=1))
    return report


def receipt_ok(video: str) -> tuple[bool, str]:
    """Has THIS file passed the review? (ok, why not)."""
    path = receipt_path(video)
    if not Path(video).exists():
        return False, f"{video} is not there"
    if not path.exists():
        return False, "it has not been reviewed: run `stylebrain preshow` on it"
    found = json.loads(path.read_text())
    now = _stamp(video)
    if (found.get("size"), found.get("mtime")) != (now["size"], now["mtime"]):
        return False, "the file changed after its review: review the new render"
    if not found.get("passed"):
        failed = [r["check"] for r in found.get("rows", []) if r["state"] != "pass"]
        return False, "its review did not pass: " + ", ".join(failed)
    return True, f"reviewed {found.get('when', '')} and passed"


def text(report: dict) -> str:
    mark = {"pass": "ok  ", "fail": "FAIL", "unchecked": "??  "}
    lines = [f"pre-show review of {report['video']} ({report['kind']})"]
    lines += [f"  {mark[r['state']]} {r['check']}: {r['detail']}" for r in report["rows"]]
    bad = [r for r in report["rows"] if r["state"] != "pass"]
    lines.append("PASSED: it may be shown to him." if not bad else
                 f"DO NOT SHOW HIM: {sum(r['state'] == 'fail' for r in bad)} failed, "
                 f"{sum(r['state'] == 'unchecked' for r in bad)} not checked. Fix, re-render, review again.")
    return "\n".join(lines)

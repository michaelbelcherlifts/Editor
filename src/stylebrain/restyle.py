"""Restyle: an old reel reposted with his cut, order, opening and hook exactly as they are.

Only four things change, and every version changes all four so the versions differ as much as allowed:
  1. transitions from the arsenal, on his own shot changes only (from the video map), never across a rep;
  2. captions: his old burned-in captions covered by a plate cut to where they really sit (measured by reading
     the frames), for exactly the time they show, with his same words on it in a caption style from the library;
  3. fonts and colours: a different named look from the library per version;
  4. the song: a different song per version, under his voice alone. That needs the voice pulled out of the old
     mix (a stem separator); until then the song is swapped only where his voice has no music under it, and the
     other reels are marked "song pending".
The old burned-in title stays as it is: it is his hook. Each version saves a recipe and a record like the remix
engine's, with `changed` listing only captions, fonts, transitions and song.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .edl import EditError

CHANGED = ["captions", "fonts", "transitions", "song"]

# a caption style from the library for each named look (arsenal captions.json, template caption_style)
CAPTIONS = {
    "pixel": {"id": "cap-box-active", "style": "box_active", "family": "pixel"},
    "cinematic": {"id": "cap-cine-subtitle", "style": "minimal", "family": "serif"},
    "clean-teaching": {"id": "cap-boxed-line", "style": "boxed_line", "family": "clean"},
    "neon-night": {"id": "cap-neon-value", "style": "sweep", "family": "condensed"},
    "editorial": {"id": "cap-lift-tall", "style": "single", "family": "tall"},
    "field-report": {"id": "cap-field-talk", "style": "boxed_line", "family": "condensed"},
}
# overlay transitions from the arsenal for each look (placed with their peak on his cut)
TRANSITIONS = {
    "pixel": ["px-tr-checker", "px-tr-bars"],    # not the dither fade (holds black) or the swirl (half-frame)
    "cinematic": ["tr-flash-long", "tr-dip"],
    "clean-teaching": ["tr-swipe", "tr-iris"],
    "neon-night": ["tr-camera-flash", "tr-flash"],
    "editorial": ["tr-shutter", "tr-swipe-double"],
    "field-report": ["tr-dip", "tr-shutter"],
}
PLATE_FILL = {"pixel": "#101828", "cinematic": "#0b0b0b", "clean-teaching": "#151515", "neon-night": "#0d0a1a",
              "editorial": "#111111", "field-report": "#1c1f14"}
VOICE_LOSS_DB = -3.0        # the separated voice may be at most this much quieter than in the old mix
ZOOM_CAP = 1.25            # his rule: a punch-in to crop the old captions out only up to this much (setting)


# ---------------------------------------------------------------- his old captions

def caption_boxes(video: str, words: list[dict], band: dict | None, samples: int = 40, ocr=None, frame=None) -> list:
    """Where his old captions really sit: read the frames at his words and keep the boxes whose text is a word
    he says right then, in the lower part of the frame (near the map's caption band when there is one)."""
    from . import videomap
    from .media import read_frame
    ocr = ocr or videomap.ocr_image
    frame = frame or (lambda t: read_frame(video, t, width=720))
    if not words:
        return []
    step = max(1, len(words) // samples)
    out = []
    for w in words[::step]:
        t = (w["start"] + w["end"]) / 2
        near = {_key(x["word"]) for x in words if abs((x["start"] + x["end"]) / 2 - t) < 1.0}
        try:
            found = ocr(frame(t))
        except EditError:
            continue
        for text, conf, box in found:
            k = _key(text)
            if conf < 0.4 or not k or box[1] < 0.3:
                continue
            if band and not (band["top"] - 0.05 <= (box[1] + box[3]) / 2 <= band["bottom"] + 0.05):
                continue
            if any(k == n or (len(k) > 3 and k in n) for n in near):
                out.append({"t": round(t, 2), "text": text, "box": [round(v, 4) for v in box]})
    return out


def _key(text: str) -> str:
    return re.sub(r"\W", "", str(text).lower())


def plate_rect(boxes: list[dict], band: dict | None, min_w: float = 0.56, min_h: float = 0.06,
               pad: tuple[float, float] = (0.03, 0.014)) -> list[float] | None:
    """The plate: every measured caption box inside it with a margin, centred where they sit, at least wide and
    tall enough to carry new captions. None when there are no old captions."""
    bs = [b["box"] for b in boxes]
    if not bs and band:
        bs = [[band["left"], band["top"], band["right"], band["bottom"]]]
    if not bs:
        return None
    x0, y0 = min(b[0] for b in bs) - pad[0], min(b[1] for b in bs) - pad[1]
    x1, y1 = max(b[2] for b in bs) + pad[0], max(b[3] for b in bs) + pad[1]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = max(x1 - x0, min_w), max(y1 - y0, min_h)
    rect = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
    rect = [max(0.02, rect[0]), max(0.0, rect[1]), min(0.98, rect[2]), min(0.80, rect[3])]   # never into the apps
    return [round(v, 4) for v in rect]


def caption_spans(words: list[dict], length: float, join: float = 1.5, lead: float = 0.1,
                  tail: float = 0.5) -> list[tuple[float, float]]:
    """When his old captions show: his words, with short pauses joined so the plate does not blink."""
    spans: list[list[float]] = []
    for w in words:
        a, b = max(0.0, w["start"] - lead), min(length, w["end"] + tail)
        if spans and a - spans[-1][1] < join:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in spans]


# ---------------------------------------------------------------- zoom the old captions off-frame, or a plate

def crop_zoom(rect: list[float], shot: dict, title: list[dict], cap: float = ZOOM_CAP) -> dict:
    """The punch-in that pushes the old captions off the bottom of the frame for one shot: the view keeps the
    top (y from 0 to 1/zoom), so the zoom needed is 1 / (caption top). Used only when it is no more than `cap`,
    his face, the person in a lift and the bar stay fully in frame, and the old title is fully in or fully out.
    Returns {zoom, x, y} or {reason} when the plate must be used instead."""
    top = rect[1]
    if top <= 0:
        return {"reason": "the captions reach the top"}
    z = round(1.0 / top + 0.01, 3)
    if z > cap:
        return {"reason": f"needs {z:.2f}x, over the {cap:.2f}x cap"}
    view = (0.5 - 0.5 / z, 0.0, 0.5 + 0.5 / z, 1.0 / z)
    inside = lambda b: view[0] <= b[0] and b[2] <= view[2] and b[1] >= view[1] and b[3] <= view[3]
    keep = list(shot.get("faces") or [])
    if (shot.get("lift") or {}).get("likely") and shot.get("person"):
        keep.append(shot["person"])
    if any(not inside(b) for b in keep):
        return {"reason": "his face or the lift would leave the frame"}
    for t in title:
        if t["start"] < shot["end"] and shot["start"] < t["end"]:
            b = t["box"]
            out = b[2] <= view[0] or b[0] >= view[2] or b[1] >= view[3]
            if not inside(b) and not out:
                return {"reason": "the old title would be cut in half"}
    return {"zoom": z, "x": 0.5, "y": round(0.5 / z, 4)}


def caption_fix(m: dict, rect: list[float] | None, cap: float = ZOOM_CAP) -> list[dict]:
    """Per shot: zoom (when modest and nothing important is lost) or plate."""
    out = []
    for s in m["shots"]:
        if not rect:
            out.append({"start": s["start"], "end": s["end"], "fix": "none"})
            continue
        z = crop_zoom(rect, s, m.get("title") or [], cap)
        out.append({"start": s["start"], "end": s["end"], "fix": "zoom" if "zoom" in z else "plate", **z})
    return out


def plate_spans(spans: list[tuple[float, float]], fixes: list[dict]) -> list[tuple[float, float]]:
    """The caption spans minus the shots a zoom already cleans."""
    zoomed = [(f["start"], f["end"]) for f in fixes if f["fix"] == "zoom"]
    out = []
    for a, b in spans:
        pieces = [(a, b)]
        for za, zb in zoomed:
            nxt = []
            for x, y in pieces:
                if zb <= x or za >= y:
                    nxt.append((x, y))
                    continue
                if x < za:
                    nxt.append((x, za))
                if zb < y:
                    nxt.append((zb, y))
            pieces = nxt
        out += [(round(x, 3), round(y, 3)) for x, y in pieces if y - x >= 1 / 30]
    return out


# ---------------------------------------------------------------- his shot changes

def transition_points(m: dict, min_gap: float = 1.5, edge: float = 0.6, rep_pad: float = 0.6) -> list[float]:
    """His own shot changes that may carry a transition: not at the very start or end, not within `rep_pad` of a
    rep on either side (a lift is shown whole), at least `min_gap` apart."""
    shots, length = m["shots"], m["duration"]
    out = []
    for prev, nxt in zip(shots, shots[1:]):
        t = nxt["start"]
        if t < edge or t > length - edge:
            continue
        reps = [r for s in (prev, nxt) for r in ((s.get("lift") or {}).get("reps") or [])]
        if any(r["start"] - rep_pad <= t <= r["end"] + rep_pad for r in reps):
            continue
        if (prev.get("lift") or {}).get("likely") and (nxt.get("lift") or {}).get("likely") and \
                abs(t - prev["end"]) < 0.05 and reps:
            continue                     # a cut between two lift shots: leave it alone
        if out and t - out[-1] < min_gap:
            continue
        out.append(round(t, 3))
    return out


# ---------------------------------------------------------------- the voice and the song

def levels(path: str, words: list[dict]) -> dict:
    """Loudness (dB, RMS) while he speaks and in the pauses between his words."""
    import subprocess

    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    db = lambda x: round(float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)), 1) if x.size else None
    cut = lambda s, e: a[int(max(0.0, s) * 16000):int(max(0.0, e) * 16000)]
    speech = [cut(w["start"], w["end"]) for w in words]
    pauses = [cut(p["end"] + 0.05, n["start"] - 0.05) for p, n in zip(words, words[1:]) if n["start"] - p["end"] > 0.2]
    return {"speech_db": db(np.concatenate(speech)) if speech else db(a),
            "pause_db": db(np.concatenate(pauses)) if pauses else None}


def separator() -> str | None:
    """The stem separator (Demucs, installed as its own tool), or None."""
    import shutil
    return shutil.which("demucs") or (str(Path.home() / ".local/bin/demucs")
                                      if (Path.home() / ".local/bin/demucs").exists() else None)


def voice_track(video: str, words: list[dict], work: str | Path, log=print) -> dict:
    """His voice alone: the old mix split into voice and everything else (Demucs, htdemucs), the voice put back
    on the picture as NAME.voice.mp4. Measured: how loud the music was under him (the other stem while he
    speaks, against his voice), and how much the split changed his voice and the pauses. Nobody has listened to
    it: these are numbers only. Without the separator: the music check from the mix alone, no voice file."""
    import subprocess
    work = Path(work)
    name = Path(video).stem
    tool = separator()
    if not tool:
        return {"file": None, "music": None, "note": "no stem separator installed"}
    work.mkdir(parents=True, exist_ok=True)
    wav = work / f"{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vn", "-ac", "2", "-ar", "44100", str(wav)], check=True)
    log(f"  pulling his voice out of the mix ({name}) ...")
    r = subprocess.run([tool, "--two-stems", "vocals", "-n", "htdemucs", "-d", "cpu", "-o", str(work), str(wav)],
                       capture_output=True, text=True)
    stem = work / "htdemucs" / name
    if r.returncode or not (stem / "vocals.wav").exists():
        raise EditError(f"the stem separator failed: {(r.stderr or r.stdout)[-300:]}")
    before, voice, rest = levels(str(wav), words), levels(str(stem / "vocals.wav"), words), \
        levels(str(stem / "no_vocals.wav"), words)
    out = work / f"{name}.voice.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", str(stem / "vocals.wav"), "-map", "0:v:0",
                    "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out)], check=True)
    change = round(voice["speech_db"] - before["speech_db"], 1)
    if change < VOICE_LOSS_DB:          # the split took part of his voice with the music: do not use it
        return {"file": None, "music": None, "note": f"the separated voice lost {-change:.0f} dB of his voice"}
    under = None if rest["speech_db"] is None or before["speech_db"] is None else \
        round(rest["speech_db"] - before["speech_db"], 1)
    return {"file": str(out), "music_under_db": under, "music": under is not None and under > -30.0,
            "voice_change_db": change,
            "pauses_before_db": before["pause_db"], "pauses_after_db": voice["pause_db"],
            "heard": False}


# ---------------------------------------------------------------- versions

def looks(m: dict, n: int, records: list[dict] | None = None) -> list[str]:
    """n different named looks. With the video records: in `look-next` order (looks the last videos used come
    last, so neighbouring videos differ); without: an order seeded by the video."""
    from .arsenal import LOOKS
    names = sorted(LOOKS)
    if records is not None:
        from .record import next_look
        nxt = next_look(records)
        order = nxt["order"] + [x for x in nxt["recent"][::-1] if x not in nxt["order"]]
        return (order + [x for x in names if x not in order])[:n]
    seed = int(hashlib.sha1(Path(m["video"]).name.encode()).hexdigest(), 16) % len(names)
    names = names[seed:] + names[:seed]
    return names[:n]


def caption_size(words: list[dict], family: str, rect: list[float], per: int, width: int = 1080,
                 height: int = 1920, style: str = "") -> int:
    """The biggest caption size whose longest group of `per` words fits the plate. The `minimal` style draws
    at 62% of the size it is given, so it is given more."""
    if style == "minimal":
        return int(caption_size(words, family, rect, per, width, height) / 0.62)
    from .textfx import _CHAR_W
    cw = _CHAR_W.get(family, 0.66)
    groups = [" ".join(_clean(w["word"]) for w in words[i:i + per]) for i in range(0, len(words), per)]
    longest = max((len(g) for g in groups), default=8)
    by_w = (rect[2] - rect[0]) * width * 0.9 / (max(longest, 4) * cw)
    by_h = (rect[3] - rect[1]) * height * 0.62
    return int(max(34, min(by_w, by_h, 96)))


def _clean(word: str) -> str:
    return re.sub(r"[^\w'%+-]", "", str(word))


def plan(m: dict, words: list[dict], boxes: list[dict], title: str, song_files: list[str], voice: dict,
         n: int = 5, zoom_cap: float = ZOOM_CAP, records: list[dict] | None = None) -> dict:
    """The set: n versions, each a different look, caption style, transition set and (when allowed) song."""
    from .arsenal import LOOKS
    rect = plate_rect(boxes, m.get("caption_band"))
    notes: list[str] = []
    fixes = caption_fix(m, rect, zoom_cap)
    spans = plate_spans(caption_spans(words, m["duration"]), fixes) if rect else []
    framing = [{"from": f["start"], "to": f["end"], "zoom": f["zoom"], "x": f["x"], "y": f["y"]}
               for f in fixes if f["fix"] == "zoom"]
    cuts = transition_points(m)
    nz = sum(f["fix"] == "zoom" for f in fixes)
    if rect:
        why = sorted({f.get("reason") for f in fixes if f["fix"] == "plate"} - {None})
        notes.append(f"old captions: zoom on {nz} of {len(fixes)} shot(s), plate on {len(fixes) - nz}"
                     + (f" ({'; '.join(why)})" if why else "") + f"; zoom cap {zoom_cap:.2f}x")
    versions = []
    if not rect:
        notes.append("no old captions found: new captions go in the caption slot without a plate")
    pending = not voice.get("file") and voice.get("music") is not False
    if pending:
        notes.append("song pending: his voice could not be pulled out of the old mix "
                     f"({voice.get('note', 'no separated voice')})")
    elif voice.get("file"):
        notes.append(f"his voice alone (Demucs): the old music sat {-voice['music_under_db']:.0f} dB under him; "
                     f"his voice changed {voice['voice_change_db']:+.1f} dB, pauses {voice['pauses_before_db']} -> "
                     f"{voice['pauses_after_db']} dB; not yet heard by ear")
    if not pending and song_files and n > len(song_files):
        notes.append(f"only {len(song_files)} songs in the folder: versions past {len(song_files)} reuse one "
                     "from a later point in it")
    for k, name in enumerate(looks(m, n, records)):
        cap = CAPTIONS.get(name, {"id": "cap-box-active", "style": "box_active", "family": LOOKS[name]["fonts"][0]})
        accent = LOOKS[name]["accents"][k % len(LOOKS[name]["accents"])] if name != "cinematic" else \
            LOOKS[name]["accents"][1]
        per = 1 if cap["style"] == "single" else 2
        r = rect or [0.2, 0.70, 0.8, 0.76]
        size = caption_size(words, cap["family"], r, per, style=cap["style"])
        trs = TRANSITIONS.get(name, ["tr-flash"])
        song = None
        if not pending and song_files:
            f = song_files[k % len(song_files)]
            song = {"file": f, "start": round(12.0 * (k // len(song_files)), 1)}
        versions.append({
            "n": k + 1, "look": name, "family": cap["family"], "accent": accent,
            "caption": {**cap, "size": size, "per": per, "y": round((r[1] + r[3]) / 2, 4)},
            "plate": {"rect": rect, "fill": PLATE_FILL.get(name, "#111111"), "spans": spans} if rect else None,
            "framing": framing, "caption_spans": caption_spans(words, m["duration"]),
            "transitions": [{"at": t, "id": trs[i % len(trs)]} for i, t in enumerate(cuts)],
            "song": song, "song_pending": pending, "title": title,
        })
    return {"versions": versions, "notes": notes, "plate": rect, "cuts": cuts, "voice": voice, "fixes": fixes,
            "zoom_cap": zoom_cap,
            "caption_boxes": len(boxes)}


def gates(v: dict, words: list[dict]) -> list[str]:
    """House checks before rendering: his words on screen pass the word check (no franchise name, ...)."""
    from . import knowledge
    text = " ".join(w["word"] for w in words)
    return [f"{x['rule']}: {x['found']}" for x in knowledge.check_text(text, "on_screen")]


def steps(v: dict, words: list[dict], out: str, parent: str | None) -> list[list[str]]:
    """The ordinary stylebrain commands for one version (one change per command). The cut is untouched."""
    cmds: list[list[str]] = []
    for f in v.get("framing") or []:
        cmds.append(["reframe", "--from", f"{f['from']:.3f}", "--to", f"{f['to']:.3f}", "--zoom", str(f["zoom"]),
                     "--x", str(f["x"]), "--y", str(f["y"]), "--no-preview"])
    rect = (v["plate"] or {}).get("rect")
    cap = v["caption"]
    for i, (a, b) in enumerate((v["plate"] or {}).get("spans") or []):
        cmds.append(["effect-place", "tx-cover-plate", "--at", f"{a:.3f}", "--track", "2", "--label", f"plate{i}",
                     "--set", f"rect={json.dumps(rect)}", "--set", f"fill={v['plate']['fill']}",
                     "--set", "radius=0.3", "--set", f"duration={b - a:.3f}"])
    for i, (a, b) in enumerate(v.get("caption_spans") or [(0.0, max(w["end"] for w in words) + 0.5)]):
        ws = [{"word": _clean(w["word"]), "start": round(w["start"] - a, 3), "end": round(w["end"] - a, 3)}
              for w in words if a <= w["start"] < b and _clean(w["word"])]
        if not ws:
            continue
        cmds.append(["effect-place", cap["id"], "--at", f"{a:.3f}", "--track", "3", "--label", f"captions{i}",
                     "--set", f"words={json.dumps(ws)}", "--set", f"style={cap['style']}",
                     "--set", f"family={cap['family']}", "--set", f"accent={v['accent']}",
                     "--set", f"size={cap['size']}", "--set", f"max_words={cap['per']}", "--set", f"y={cap['y']}",
                     "--set", f"duration={b - a:.3f}", "--set", "text=null"])
    for j, tr in enumerate(v["transitions"]):
        cmds.append(["effect-place", tr["id"], "--at", f"{tr['at']:.3f}", "--hit", "--track", "4",
                     "--label", f"transition{j}"])
    if v.get("song"):
        cmds.append(["music-add", v["song"]["file"], "--start", str(v["song"]["start"])])
    meta = ["recipe-set", "--intent", "viral", "--angle", "restyle", "--look", v["look"], "--fonts", v["family"],
            "--captions", v["caption"]["id"], "--hook-line", v["title"], "--hook-mode", "front",
            "--hypothesis", "same cut and hook; new captions, fonts, transitions" +
            ("" if v.get("song_pending") else " and song")]
    if parent:
        meta += ["--parent", parent]
    cmds.append(meta)
    cmds.append(["export", out])
    return cmds


def qa(v: dict, out: str, words: list[dict], samples: int = 12, ocr=None) -> list[str]:
    """Read the finished frames: no old caption may show outside the plate. A spoken word read in the caption
    rows but outside the plate is his old caption peeking out."""
    from . import videomap
    from .media import read_frame
    rect = (v["plate"] or {}).get("rect")
    if not rect:
        return []
    ocr = ocr or videomap.ocr_image
    problems = []
    step = max(1, len(words) // samples)
    for w in words[::step]:
        t = (w["start"] + w["end"]) / 2
        near = {_key(x["word"]) for x in words if abs((x["start"] + x["end"]) / 2 - t) < 1.0}
        try:
            found = ocr(read_frame(out, t, width=720))
        except EditError:
            continue
        for text, conf, box in found:
            k = _key(text)
            cy = (box[1] + box[3]) / 2
            inside = rect[0] - 0.01 <= box[0] and box[2] <= rect[2] + 0.01 and rect[1] - 0.01 <= cy <= rect[3] + 0.01
            if conf >= 0.5 and k in near and rect[1] - 0.04 <= cy <= rect[3] + 0.04 and not inside:
                problems.append(f"an old caption shows outside the plate at {t:.1f}s ({text})")
    return problems


def run(video: str, words_json: str, out_dir: str, map_path: str, songs: list[str] | None = None, n: int = 5,
        name: str | None = None, plan_only: bool = False, base: str | Path = ".", log=print,
        zoom_cap: float = ZOOM_CAP) -> dict:
    """Restyle one reel into n versions: measure, plan, gate, render, check, record."""
    from . import remix
    name = name or Path(video).stem
    m = json.loads(Path(map_path).read_text())
    words = [{"word": w, "start": a, "end": b} for a, b, w, _n in remix.words_of(words_json) if w.strip()]
    title = " ".join(t["text"] for t in (m.get("title") or [])[:1]) or (m.get("lines") or [{"text": ""}])[0]["text"]
    title = re.sub(r"[^\w' %+-]", "", title).strip()
    log(f"reading where his old captions sit ({name}) ...")
    boxes = caption_boxes(video, words, m.get("caption_band"))
    voice = voice_track(video, words, Path(out_dir) / "voice", log) if not plan_only or separator() else {}
    from .record import load_all
    s = plan(m, words, boxes, title, sorted(songs or []), voice, n, zoom_cap, records=load_all(base))
    s.update(name=name, video=video, map=map_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for v in s["versions"]:
        v["gates"] = gates(v, words)
        v["file"] = str(out / f"{name}-r{v['n']}-{v['look']}.mp4")
    if not plan_only:
        for v in s["versions"]:
            if v["gates"]:
                log(f"  r{v['n']} dropped: {'; '.join(v['gates'])}")
                continue
            try:
                render(v, voice.get("file") or video, words, map_path, name, base, log, parent=Path(video).name)
            except EditError as e:                 # one version failing its checks does not stop the rest
                v["gates"] = [str(e).splitlines()[-1].strip()]
                log(f"  r{v['n']} dropped: {v['gates'][0]}")
    (out / f"{name}.restyle.json").write_text(json.dumps(s, indent=1) + "\n")
    return s


def render(v: dict, source: str, words: list[dict], map_path: str, name: str, base: str | Path = ".",
           log=print, parent: str | None = None) -> dict:
    """Build and export one version as an ordinary project, check its frames, write its record."""
    import shutil

    from . import record as rec
    from . import recipes
    from .remix import _run
    project = f"restyle-{name}-r{v['n']}"
    pdir = Path(base) / ".stylebrain" / project
    if pdir.exists():
        shutil.rmtree(pdir)
    cur = Path(base) / ".stylebrain" / "CURRENT"
    keep = cur.read_text() if cur.exists() else None
    _run(project, ["new", project, "--source", source], base)
    if keep is not None:
        cur.write_text(keep)
    report = []
    for cmd in steps(v, words, v["file"], parent=None):
        said = _run(project, cmd, base)
        if cmd[0] == "export":
            report = [ln for ln in said.splitlines() if "problem" in ln or "ready to post" in ln or "LUFS" in ln]
    check = _run(project, ["placement-check"], base)
    v["render"] = {"report": report, "placement": check.splitlines()[-1] if check else "",
                   "qa": qa(v, v["file"], words)}
    rp = Path(v["file"]).with_suffix(".recipe.json")
    found = recipes.read(rp) if rp.exists() else []
    if found:
        recipe = found[0]
        recipe.update({"angle": "restyle", "parent": parent or Path(source).name, "changed": CHANGED if not v["song_pending"]
                       else [c for c in CHANGED if c != "song"]})
        rp.write_text(json.dumps(recipe, indent=1) + "\n")
        row = rec.from_recipe(recipe, "viral", base)
        row["map"] = map_path
        rec.save(row, base)
        v["record"] = row["id"]
    log(f"  r{v['n']} {v['look']}: " + "; ".join(report[-1:] + [v["render"]["placement"]] + v["render"]["qa"]))
    return v


def summary(s: dict) -> str:
    lines = [f"{s['name']}: {len(s['versions'])} versions; plate {s['plate']} from {s['caption_boxes']} caption "
             f"readings; {len(s['cuts'])} shot change(s) for transitions"]
    lines += [f"  note: {x}" for x in s["notes"]]
    for v in s["versions"]:
        state = "dropped: " + "; ".join(v["gates"]) if v.get("gates") else Path(v.get("file", "")).name
        lines.append(f"  r{v['n']} {v['look']:<15} {v['caption']['id']:<18} {v['family']:<10} "
                     f"{len(v['transitions'])} transition(s)  song "
                     f"{'pending' if v['song_pending'] else Path(v['song']['file']).stem if v['song'] else '-'}  {state}")
        for p in (v.get("render") or {}).get("qa", []):
            lines.append(f"     QA: {p}")
    return "\n".join(lines)

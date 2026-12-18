"""Outlier study: what an outlier says, shows and does, read by scripts and not by a language model.

Michael, 16 Dec 2026: "the goal is to not use an LLM just yet and have scripts that can pull everything and
then transcribe and do OCR." And on remixes: "a lot of these guys are my friends. I don't want to be, quote,
stealing content... We want it to be different enough to where I have my own spin on it."

Three scripted parts, all free and local:

- `study`: one outlier is downloaded (`reference.fetch`, yt-dlp), transcribed (`transcribe`, local whisper;
  YouTube's own captions when no speech tool is installed), mapped (`videomap.build`: shots and the words
  burned into the picture, read by the Mac's text recogniser), and the download is deleted again. What is
  kept is small text: the word timings and the map.
- `measure`: the breakdown a script can make from those: the hook as said and as shown in the first three
  seconds, its hook types, the first cut, cuts and words a minute, how much of it is talk, when a stake or a
  number first lands, and a format named by rule. No model is asked anything.
- `spin_check`: a remix against the video it came from. It must name what is his own, change at least three
  things, one of them the structure or the frame, whoever made the original, and its words must not track the original's.

`patterns` counts what the studied outliers share, so "what is ripping" is a table and not an opinion.
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from pathlib import Path

from .edl import EditError

HOOK_S = 3.0            # the hook is what is said and shown in the first three seconds
LINE_S = 8.0            # ...and the opening line is everything said by here, as the hook library keeps it
STAKE = r"\$\s?\d|\b(win|wins|won|bet|pay|paying|paid|free|prize|give you|i'?ll give|owe|lose|loser|punishment|forfeit)\b"
NUMBER = r"\b(\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|twenty|fifty|hundred|thousand|million)\b"
STAKE_BY = 10.0        # a stake counts as part of the hook only when it is named by here
YOU = r"\b(you|your|you're|yours)\b"
STOP = set("a an and are as at be but by can do for from get got has have he her his how i i'm if in is it its just like me "
           "my of on or so that the then there they this to up was we what when who will with you your".split())
# What a remix can change. A remix that changes fewer than MIN_CHANGED of these is the same video again.
AXES = {"stat": "the skill or stat being tested", "stake": "what is on the line", "people": "who is in it",
        "setting": "where and when it happens", "structure": "how the video is built, beat by beat",
        "payoff": "what the ending gives", "frame": "the lens it is told through (his stat maxing world)"}
MIN_CHANGED = 3         # one rule for every creator (his word, 16 Dec: "It shouldn't matter which lifters are my friends")
MAX_RUN = 4             # words in a row shared with the original's hook or title
MAX_OVERLAP = 0.5       # share of the remix hook's own words that are the original hook's words


# ------------------------------------------------------------------ words

def read_vtt(path: str | Path) -> list[dict]:
    """YouTube's auto captions (.vtt) as segments {start, end, text}; the rolling repeats are dropped."""
    def secs(t: str) -> float:
        h, m, s = t.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    cues: list[list] = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.search(r"(\d+:\d\d:\d\d[.,]\d+)\s*-->\s*(\d+:\d\d:\d\d[.,]\d+)", line)
        if m:
            cues.append([secs(m.group(1)), secs(m.group(2)), []])
        elif cues and line.strip() and not line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            cues[-1][2].append(re.sub(r"<[^>]+>", "", line).strip())
    out: list[dict] = []
    for start, end, lines in cues:
        text = " ".join(ln for ln in lines if ln)
        if not text:
            continue
        if out:
            last, new = out[-1]["text"].split(), text.split()
            said = " ".join(s["text"] for s in out[-3:]).split()
            for k in range(min(len(said), len(new)), 0, -1):       # a cue that begins with words already shown
                if said[-k:] == new[:k]:
                    new = new[k:]
                    break
            text = " ".join(new)
        if text:
            out.append({"start": round(start, 2), "end": round(end, 2), "text": text})
    return out


def segments(words_json: str | Path) -> list[dict]:
    """A transcript file as segments {start, end, text}: whisper's own shape, a flat word list, or ours."""
    d = json.loads(Path(words_json).read_text())
    if isinstance(d, dict) and d.get("segments"):
        out = []
        for s in d["segments"]:
            ws = s.get("words") or []
            out.append({"start": float(ws[0]["start"] if ws else s["start"]), "end": float(ws[-1]["end"] if ws else s["end"]),
                        "text": s["text"].strip(), "words": [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w["end"])} for w in ws]})
        return out
    if isinstance(d, list) and d and "word" in d[0]:
        return [{"start": float(d[0]["start"]), "end": float(d[-1]["end"]), "text": " ".join(w["word"].strip() for w in d),
                 "words": [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w["end"])} for w in d]}]
    return list(d) if isinstance(d, list) else []


def _timed_words(segs: list[dict]) -> list[tuple[float, str]]:
    """(time, word) for every word; a segment with no word timings spreads its words evenly."""
    out = []
    for s in segs:
        if s.get("words"):
            out += [(w["start"], w["word"]) for w in s["words"]]
            continue
        ws = s["text"].split()
        span = max(s["end"] - s["start"], 0.01)
        out += [(s["start"] + span * n / max(len(ws), 1), w) for n, w in enumerate(ws)]
    return out


def _first(pattern: str, words: list[tuple[float, str]]) -> float | None:
    """When a pattern is first said: on one word, or on a pair that starts at that word ("give you", "$ 100")."""
    for n, (t, w) in enumerate(words):
        pair = w + " " + (words[n + 1][1] if n + 1 < len(words) else "")
        m = re.search(pattern, pair, re.IGNORECASE)
        if m and m.start() <= len(w):
            return round(t, 1)
    return None


# ------------------------------------------------------------------ the scripted breakdown

def shown_text(vmap: dict, until: float = HOOK_S) -> list[str]:
    """Words burned into the picture that are on screen before `until`: the title first, then labels."""
    out = [t["text"] for t in vmap.get("title") or [] if t["start"] < until]
    out += [lb["text"] for lb in vmap.get("labels") or [] if lb["start"] < until]
    seen, keep = set(), []
    for t in out:
        k = re.sub(r"\W+", " ", t.lower()).strip()
        if k and k not in seen:
            seen.add(k)
            keep.append(t.strip())
    return keep


def name_format(m: dict) -> str:
    """The format, named by rule from the measurements. Rules are ordered: the first that fits wins."""
    types = set(m.get("hook_types") or [])
    if m["seconds"] and m["talk_share"] < 0.15:
        return "no talking: montage or a lift to music" if m["shots"] > 2 else "no talking: one take"
    if m.get("speaker_turns", 0) >= 4 and not types & {"test", "challenge", "versus", "how-many"}:
        return "conversation with someone: interview or a bit"
    if types & {"test", "challenge", "versus", "how-many"} and m.get("stake_at") is not None:
        return "challenge with a stake"
    if types & {"test", "challenge", "versus", "how-many"}:
        return "challenge"
    if m["shots"] <= 2:
        return "one take, talking"
    if m["cuts_per_10s"] >= 4:
        return "fast voiceover over B-roll" if m["talk_share"] > 0.6 else "fast montage with some talk"
    if m["talk_share"] > 0.6:
        return "spoken log over B-roll" if m["cuts_per_10s"] >= 1.5 else "talking to camera"
    return "mixed: talk and action"


def measure(v: dict, segs: list[dict], vmap: dict | None = None) -> dict:
    """The breakdown a script can make of one video from its transcript and its map. Nothing is guessed:
    a field a source cannot give is left out."""
    from .story import classify_hook
    vmap = vmap or {}
    words = [(t, w) for t, w in _timed_words(segs) if w.strip(">")]
    seconds = float(vmap.get("duration") or v.get("seconds") or (segs[-1]["end"] if segs else 0))
    said_hook = " ".join(w for t, w in words if t < HOOK_S).strip()
    opening = " ".join(w for t, w in words if t < LINE_S).strip()
    shown = shown_text(vmap) if vmap else []
    types: list[str] = []
    for text in (opening, " ".join(shown), v.get("title", "")):
        types += [k for k in classify_hook(text) if k not in types]
    talk = sum(min(s["end"], seconds or s["end"]) - s["start"] for s in segs)
    shots = vmap.get("shots") or []
    m = {"seconds": round(seconds, 1), "hook_said": said_hook, "opening": opening[:260], "hook_shown": shown, "hook_types": types,
         "first_word_at": round(words[0][0], 1) if words else None,
         "words": len(words), "words_per_min": round(len(words) / seconds * 60) if seconds else None,
         "talk_share": round(min(talk / seconds, 1.0), 2) if seconds else 0.0,
         "question_in_hook": "?" in said_hook or bool(re.match(r"\s*(how|what|why|who|can|could|would|do|does|is|are|did)\b", said_hook, re.IGNORECASE)),
         "you_in_hook": bool(re.search(YOU, said_hook, re.IGNORECASE)),
         "number_in_hook": bool(re.search(NUMBER, said_hook + " " + " ".join(shown))),
         "stake_at": next((t for t in [_first(STAKE, words)] if t is not None and t <= STAKE_BY), None), "number_at": _first(NUMBER, words),
         "shots": len(shots) or None, "first_cut_at": round(shots[1]["start"], 1) if len(shots) > 1 else None,
         "cuts_per_10s": round((len(shots) - 1) / seconds * 10, 1) if shots and seconds else 0.0,
         "captions_burned_in": bool(vmap.get("caption_band")), "title_on_screen": bool(vmap.get("title")),
         "lift_shots": sum(1 for s in shots if (s.get("lift") or {}).get("likely")),
         # YouTube's own captions mark a change of speaker with ">>"; a speech tool does not, so 0 can mean unknown
         "speaker_turns": sum(s["text"].count(">>") for s in segs),
         "sources": [k for k, ok in (("transcript", bool(segs)), ("map", bool(vmap))) if ok]}
    m["shots"] = m["shots"] or 0
    m["format"] = name_format(m)
    return m


def measure_text(m: dict) -> list[str]:
    """A measured breakdown in plain lines, the facts first."""
    out = [f"said in the first {HOOK_S:g} s: \"{m['hook_said']}\"" if m.get("hook_said") else f"nothing said in the first {HOOK_S:g} s"]
    if m.get("hook_shown"):
        out.append("on screen in the first 3 s: " + " / ".join(m["hook_shown"]))
    out.append("hook types: " + (", ".join(m["hook_types"]) or "none of the known ones"))
    out.append(f"format (by rule): {m['format']}")
    bits = [f"{m['seconds']:g} s"]
    if m.get("shots"):
        bits.append(f"{m['shots']} shots, {m['cuts_per_10s']:g} cuts per 10 s" + (f", first cut at {m['first_cut_at']:g} s" if m.get("first_cut_at") is not None else ""))
    if m.get("words_per_min"):
        bits.append(f"{m['words_per_min']} words a minute, talk over {m['talk_share']:.0%} of it")
    out.append(", ".join(bits))
    marks = [name for name, on in (("a question", m.get("question_in_hook")), ("'you'", m.get("you_in_hook")), ("a number", m.get("number_in_hook"))) if on]
    if marks:
        out.append("the hook has " + ", ".join(marks))
    if m.get("stake_at") is not None:
        out.append(f"a stake is named at {m['stake_at']:g} s")
    if m.get("speaker_turns"):
        out.append(f"{m['speaker_turns']} changes of speaker: a second person is in it")
    if m.get("captions_burned_in") or m.get("title_on_screen"):
        out.append("burned in: " + ", ".join(n for n, on in (("a title", m.get("title_on_screen")), ("captions", m.get("captions_burned_in"))) if on))
    return out


# ------------------------------------------------------------------ study: download, transcribe, map, measure

def study(v: dict, work: str | Path, keep_video: bool = False, people: bool = False, fetch=None, transcribe=None, build=None) -> dict:
    """Download one video, read it by script, and return {"auto", "words", "map"}; the download is deleted after.

    `fetch`, `transcribe` and `build` are the real tools unless a test hands in its own.
    """
    from . import reference, videomap
    from . import transcribe as tr
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    try:
        if fetch:
            video = Path(fetch(v["url"], work, max_height=720))
        else:       # with a local transcript the captions are not needed, and asking for them is what YouTube rate-limits
            video = Path(reference.fetch(v["url"], work, max_height=720, subs=not tr.available()))
    except Exception:
        for f in work.glob(f"{v['id']}.*"):         # a failed download leaves parts behind; the study files are kept
            if not f.name.endswith((".words.json", ".map.json")):
                f.unlink(missing_ok=True)
        raise
    words_file = work / f"{v['id']}.words.json"
    segs: list[dict] = []
    try:
        if transcribe or tr.available():
            (transcribe or tr.transcribe)(str(video), words_file)
            segs = segments(words_file)
        else:
            vtt = sorted(work.glob(f"{video.stem}*.vtt"))
            if vtt:
                segs = read_vtt(vtt[0])
                words_file.write_text(json.dumps(segs, indent=1, ensure_ascii=False))
        vmap = (build or videomap.build)(str(video), words=str(words_file) if words_file.exists() else None, people=people, reps=people)
        map_file = work / f"{v['id']}.map.json"
        map_file.write_text(json.dumps(vmap, indent=1, ensure_ascii=False))
    finally:
        if not keep_video:
            for f in work.glob(f"{video.stem}.*"):
                if f.suffix in (".mp4", ".webm", ".mkv", ".m4a", ".vtt") or f.name.endswith(".info.json"):
                    f.unlink(missing_ok=True)
    return {"auto": measure(v, segs, vmap), "words": str(words_file) if segs else None, "map": str(map_file)}


# ------------------------------------------------------------------ what the outliers share

def patterns(videos: list[dict]) -> dict:
    """Counts over the studied outliers: which hook types, formats and marks keep turning up, and their sizes."""
    done = [v for v in videos if v.get("auto")]
    if not done:
        return {"studied": 0}
    types, formats = Counter(), Counter()
    for v in done:
        types[(v["auto"].get("hook_types") or ["none"])[0]] += 1        # the first is the most specific fit
        formats[v["auto"]["format"]] += 1
    share = lambda key: round(sum(1 for v in done if v["auto"].get(key)) / len(done), 2)      # noqa: E731
    def med(key):
        got = [v["auto"][key] for v in done if v["auto"].get(key) is not None and "map" in v["auto"].get("sources", []) or key in ("seconds", "words_per_min") and v["auto"].get(key)]
        return statistics.median(got) if got else None
    return {"studied": len(done), "hook_types": types.most_common(), "formats": formats.most_common(),
            "median_seconds": med("seconds"), "median_first_cut": med("first_cut_at"), "median_cuts_per_10s": med("cuts_per_10s"),
            "median_words_per_min": med("words_per_min"),
            "question_in_hook": share("question_in_hook"), "you_in_hook": share("you_in_hook"), "number_in_hook": share("number_in_hook"),
            "stake_named": round(sum(1 for v in done if v["auto"].get("stake_at") is not None) / len(done), 2),
            "captions_burned_in": share("captions_burned_in"), "with_picture": sum(1 for v in done if "map" in v["auto"].get("sources", []))}


def patterns_text(p: dict) -> str:
    if not p.get("studied"):
        return "No outlier has been studied yet. Run `outlier-study --top 10` on his Mac."
    n = p["studied"]
    return "\n".join([
        f"{n} outliers studied by script:",
        "  hook types: " + ", ".join(f"{k} {c}" for k, c in p["hook_types"][:8]),
        "  formats:    " + ", ".join(f"{k} {c}" for k, c in p["formats"]),
        "  typical: " + ", ".join(f"{label} {p[key]:g}{unit}" for label, key, unit in (
            ("length", "median_seconds", " s"), ("first cut at", "median_first_cut", " s"), ("cuts per 10 s", "median_cuts_per_10s", ""),
            ("words a minute", "median_words_per_min", "")) if p.get(key) is not None)
        + ("" if p.get("median_first_cut") is not None else " (cuts and on-screen text need the full study on his Mac)"),
        f"  the hook has a question in {p['question_in_hook']:.0%}, 'you' in {p['you_in_hook']:.0%}, a number in {p['number_in_hook']:.0%}; "
        f"a stake is named in {p['stake_named']:.0%}"
        + (f"; captions burned in on {p['captions_burned_in']:.0%}" if p.get("with_picture") else "")])


# ------------------------------------------------------------------ his own spin

def _content(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", (text or "").lower()) if w not in STOP]


def shared_run(a: str, b: str) -> list[str]:
    """The longest run of words the two lines share, in order."""
    x, y = re.findall(r"[a-z0-9']+", (a or "").lower()), re.findall(r"[a-z0-9']+", (b or "").lower())
    best: list[str] = []
    for i in range(len(x)):
        for j in range(len(y)):
            k = 0
            while i + k < len(x) and j + k < len(y) and x[i + k] == y[j + k]:
                k += 1
            if k > len(best):
                best = x[i:i + k]
    return best


def spin_check(item: dict, source: dict) -> list[str]:
    """What makes a remix too close to the video it came from; an empty list when it is his own.

    The item names its `spin` (what is his, in a line) and what it `changed` (three or more of AXES, one of
    them the structure or the frame; the same for every creator). Its hook and title must not share a run of words with the original's, and most of its
    hook's words must be its own.
    """
    out = []
    if not str(item.get("spin") or "").strip():
        out.append("no `spin`: say in one line what is his own in this version")
    changed = [c for c in item.get("changed") or [] if c in AXES]
    unknown = [c for c in item.get("changed") or [] if c not in AXES]
    if unknown:
        out.append(f"`changed` has {', '.join(unknown)}; it takes {', '.join(AXES)}")
    if len(set(changed)) < MIN_CHANGED:
        out.append(f"changes {len(set(changed))} thing(s); a remix changes at least {MIN_CHANGED} of: {', '.join(AXES)}")
    if "structure" not in changed and "frame" not in changed:
        out.append("change the structure or the frame too, so it does not read as the original's format")
    auto, bd = source.get("auto") or {}, source.get("breakdown") or {}
    theirs = [t for t in (source.get("title"), auto.get("opening"), bd.get("hook"), " ".join(auto.get("hook_shown") or [])) if t]
    for mine in (item.get("hook"), item.get("title")):
        for t in theirs:
            run = shared_run(mine or "", t)
            if len(run) >= MAX_RUN:
                out.append(f"shares the words \"{' '.join(run)}\" with the original; say it his way")
    hook = set(_content(item.get("hook", "")))
    their = set(_content(" ".join(t for t in (auto.get("opening"), bd.get("hook")) if t)))
    if hook and their and len(hook & their) / len(hook) > MAX_OVERLAP:
        out.append(f"{len(hook & their)} of the hook's {len(hook)} words are the original hook's ({', '.join(sorted(hook & their))})")
    return list(dict.fromkeys(out))




def check_item_source(item: dict) -> str:
    """The outlier a remix item names in its EVIDENCE line."""
    m = re.search(r"remix of (https?://\S+)", item.get("extra") or "")
    if not m:
        raise EditError("no EVIDENCE line naming the outlier it remixes")
    return m.group(1).rstrip(".),")

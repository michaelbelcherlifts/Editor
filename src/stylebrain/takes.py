"""Which take of each line to use, worked out from word-for-word transcripts by a script, not by reading.

Michael, on the height boosters reel (6 Dec 2026): "you should have looked at the transcripts of the
videos I uploaded, figured out what pieces match closest to the script, and then also see how well that
would have flowed in conversation, because I used the script as a guideline, not as every single word".
Then he asked for "a text document of the transcripts of all the videos", pasted back the lines he wanted,
and that list became the cut. This module is that loop as commands:

- `doc`: the transcript document of every clip, word for word, a line per breath (what he reads).
- `propose`: a first pick list made the way he made his: footage order, the last clean take of each idea,
  false starts and "nope" takes dropped, ad-libs and bridges kept, the script only a guide.
- `from_picks`: his pasted list (his words, optional [m:ss.s] stamps and ===== CLIP ===== headers) found
  in the footage again, so nobody matches lines by hand.
- `to_edit`: a plan made into an edit list, each line ending just after its last word (never clipped),
  starting clean of the word before it, long pauses shortened but short ones left, J-cuts on the cuts.

A plan is plain data: {"lines": [{"text", "source", "start", "end", "said", "score", "notes"}], "unmatched": []}.
Times are seconds in the source clip. Nothing here needs a model; it reads word timings only.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from .edl import EditError, EditList, Segment
from .transcript import Word, _norm, load_words

GAP = 0.5            # a pause this long starts a new line in the document
LEAD = 0.06          # seconds of air kept before a line's first word
TAIL = 0.20          # and after its last ("a lot of the clips are getting cut off early")
PAUSE_OVER = 0.50    # only pauses longer than this are shortened ("it seems like I'm talking too fast")
PAUSE_TO = 0.33      # and only down to this
REJECT = {"nope", "no", "sorry", "again", "wait", "cut", "scratch", "redo"}
CHATTER = REJECT | {"alright", "all", "right", "okay", "ok", "here", "we", "go", "one", "more", "time", "so", "um", "uh"}
SMALL = {"the", "a", "an", "so", "and", "but", "that", "to", "i", "it", "it's", "is", "of", "in", "then", "we", "you"}
ENDS = (".", "!", "?")


@dataclass(frozen=True)
class Clip:
    source: str
    words: tuple[Word, ...]

    @property
    def name(self) -> str:
        return Path(self.source).name


def load_clips(pairs: list[tuple[str, str]]) -> list[Clip]:
    """Clips from (video path, word-timing file) pairs, in shooting order."""
    return [Clip(src, tuple(w for w in load_words(words) if _norm(w.text))) for src, words in pairs]


def _stamp(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def _ends(word: Word) -> bool:
    return word.text.rstrip("\"')").endswith(ENDS)


# ---------------------------------------------------------------- the document he reads

def breaths(words, gap: float = GAP) -> list[tuple[int, int]]:
    """Index ranges of words said without a pause of `gap` or more."""
    out, i = [], 0
    for n in range(1, len(words) + 1):
        if n == len(words) or words[n].start - words[n - 1].end >= gap:
            if n > i:
                out.append((i, n))
            i = n
    return out


def doc(clips: list[Clip], title: str = "", gap: float = GAP) -> str:
    """Every clip word for word, retakes and stumbles included: one line per stretch of talking."""
    lines = [f"{title or 'Transcripts'}: word-for-word transcripts of the raw footage",
             f"Each line is one stretch of talking; a new line starts wherever you paused for more than {gap:g} s.",
             "Timestamps are minutes:seconds into that clip. Paste back the lines you want, in order, and edit freely.", ""]
    for c in clips:
        lines += [f"===== {c.name} =====", ""]
        lines += [f"[{_stamp(c.words[a].start)}] " + " ".join(w.text for w in c.words[a:b]) for a, b in breaths(c.words, gap)]
        lines.append("")
    return "\n".join(lines)


def clips_from_doc(text: str, pace: float = 3.0) -> list[Clip]:
    """Clips rebuilt from a transcript document, for when the word timings are not at hand. The timings
    are rough (words spread evenly from each line's stamp), good for choosing takes, not for cutting."""
    clips, name, words = [], None, []
    for raw in text.splitlines():
        head = re.match(r"\s*=+\s*(.+?)\s*=+\s*$", raw)
        if head:
            if name and words:
                clips.append(Clip(name, tuple(words)))
            name, words = head.group(1), []
            continue
        m = re.match(r"\s*\[(\d+):(\d+(?:\.\d+)?)\]\s*(.+)", raw)
        if m and name:
            t = int(m.group(1)) * 60 + float(m.group(2))
            for tok in m.group(3).split():
                if _norm(tok):
                    words.append(Word(tok, round(t, 3), round(t + 0.8 / pace, 3)))
                    t += 1 / pace
    if name and words:
        clips.append(Clip(name, tuple(words)))
    return clips


# ---------------------------------------------------------------- cleaning one stretch of words

def clean(words: list[Word], reach: int = 10) -> tuple[list[tuple[int, int]], list[str]]:
    """The index ranges of `words` worth keeping, and what was dropped: restarts at the front ("so my so my
    study shows that every so my study shows"), words said twice in a row ("that's why that's why"), and a
    stray small word left over from the take before."""
    tok = [_norm(w.text) for w in words]
    notes, s, n = [], 0, len(tok)
    moved = True
    while moved:
        moved = False
        for j in range(s + 1, min(n - 1, s + reach) + 1):
            if tok[j:j + 2] == tok[s:s + 2] and len(tok[j:j + 2]) == 2:
                same_three = tok[j:j + 3] == tok[s:s + 3] and j + 3 <= n
                if same_three or not any(_ends(w) for w in words[s:j]) or j - s <= 2:
                    notes.append(f"dropped a restart: \"{' '.join(w.text for w in words[s:j])}\"")
                    s, moved = j, True
                    break
    if n - s >= 5 and tok[s] in SMALL and not _ends(words[s]) and words[s + 1].start - words[s].end >= 0.35:
        notes.append(f"dropped a stray \"{words[s].text}\" left from the take before")
        s += 1
    keep, a, i = [], s, s
    while i < n:
        hit = next((k for k in (4, 3, 2, 1) if i + 2 * k <= n and tok[i:i + k] == tok[i + k:i + 2 * k]
                    and (k > 1 or (len(tok[i]) > 1 and not tok[i].isdigit()))), 0)
        if hit:
            notes.append(f"dropped a stutter: \"{' '.join(w.text for w in words[i:i + hit])}\"")
            if i > a:
                keep.append((a, i))
            a = i = i + hit
        else:
            i += 1
    if n > a:
        keep.append((a, n))
    return keep, notes


# ---------------------------------------------------------------- his pasted list, found in the footage

def from_picks(text: str, clips: list[Clip], min_run: int = 3, tidy: bool = True) -> dict:
    """Find every line of his pasted list in the footage. A line can run across several takes; each run of
    words found is one piece. Among equal matches the one near its [m:ss.s] stamp wins, then the later take
    (he re-says a line until it is right, so the last one is the clean one)."""
    stream = [(ci, wi, _norm(w.text)) for ci, c in enumerate(clips) for wi, w in enumerate(c.words)]
    where: dict[str, list[int]] = {}
    for q, (_, _, t) in enumerate(stream):
        where.setdefault(t, []).append(q)
    first_of = {ci: next(q for q, s in enumerate(stream) if s[0] == ci) for ci in range(len(clips)) if clips[ci].words}
    pos, clip_floor, lines, unmatched = -1, 0, [], []

    def run_len(q: int, want: list[str]) -> int:
        n = 0
        while n < len(want) and q + n < len(stream) and stream[q + n][2] == want[n] and stream[q + n][0] == stream[q][0]:
            n += 1
        return n

    for raw in text.splitlines():
        head = re.match(r"\s*=+\s*(.+?)\s*=+\s*$", raw)
        if head:
            hit = [ci for ci, c in enumerate(clips) if c.name.lower() == head.group(1).strip().lower()]
            if hit and hit[0] in first_of:
                clip_floor = first_of[hit[0]]
            continue
        for stamp, body in re.findall(r"(?:\[(\d+:\d+(?:\.\d+)?)\])?\s*([^\[]+)", raw):
            want = [t for t in (_norm(x) for x in body.split()) if t]
            if not want:
                continue
            at = None
            if stamp:
                m, s = stamp.split(":")
                at = int(m) * 60 + float(s)
            p, pieces, missed = 0, [], []
            while p < len(want):
                best, best_key = None, None
                for q in where.get(want[p], ()):
                    n = run_len(q, want[p:])
                    ci, wi, _ = stream[q]
                    near = at is not None and not pieces and abs(clips[ci].words[wi].start - at) <= 2.5 and q >= clip_floor
                    joins = bool(pieces) and q == pieces[-1][1]
                    key = (n, near, joins, q > pos and q >= clip_floor, q)
                    if best_key is None or key > best_key:
                        best, best_key = q, key
                n = best_key[0] if best_key else 0
                last_bit = n == len(want) - p and pieces and best == pieces[-1][1]
                if n < min_run and not last_bit and not (n == len(want) and n >= 1):
                    missed.append(want[p]); p += 1
                    continue
                if pieces and best == pieces[-1][1]:
                    pieces[-1] = (pieces[-1][0], best + n)
                else:
                    pieces.append((best, best + n))
                pos, p = best + n - 1, p + n
            if missed:
                unmatched.append({"line": body.strip(), "words": missed})
            for qa, qb in pieces:
                ci = stream[qa][0]
                ws = list(clips[ci].words[stream[qa][1]:stream[qb - 1][1] + 1])
                kept, notes = clean(ws) if tidy else ([(0, len(ws))], [])
                base = stream[qa][1]
                for n, (a, b) in enumerate(kept):
                    lines.append(_line(clips[ci], base + a, base + b, body.strip() if len(pieces) == len(kept) == 1 else "",
                                       1.0, notes if n == 0 else []))
    return {"lines": lines, "unmatched": unmatched}


def _line(clip: Clip, a: int, b: int, text: str, score: float, notes: list[str]) -> dict:
    said = " ".join(w.text for w in clip.words[a:b])
    return {"text": text or said, "source": clip.source, "start": round(clip.words[a].start, 3),
            "end": round(clip.words[b - 1].end, 3), "said": said, "score": round(score, 2), "notes": list(notes),
            "words": [a, b]}


# ---------------------------------------------------------------- a first pick list, made his way

def script_lines(script: str) -> list[str]:
    """The spoken sentences of a script: headings like [DATA] and stage notes in (brackets) are left out."""
    body = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", script)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", body) if len(_tokens(s)) >= 2]


def _tokens(text: str) -> list[str]:
    return [t for t in (_norm(x) for x in text.split()) if t]


def _weights(units: list[list[str]]) -> dict[str, float]:
    seen: dict[str, int] = {}
    for u in units:
        for t in set(u):
            seen[t] = seen.get(t, 0) + 1
    return {t: math.log(1 + len(units) / n) * (1.5 if any(ch.isdigit() for ch in t) else 1.0) for t, n in seen.items()}


def _overlap(a: list[str], b: list[str], w: dict[str, float]) -> float:
    """How much of the smaller line's meaning the two share: rare words and numbers count most."""
    sa, sb = set(a), set(b)
    wa, wb = sum(w.get(t, 1.0) for t in sa), sum(w.get(t, 1.0) for t in sb)
    return sum(w.get(t, 1.0) for t in sa & sb) / max(min(wa, wb), 1e-9)


def _within(a: list[str], b: list[str], w: dict[str, float]) -> float:
    """How much of line `a` is said again in line `b` (0..1), rare words and numbers counting most."""
    sa, sb = set(a), set(b)
    return sum(w.get(t, 1.0) for t in sa & sb) / max(sum(w.get(t, 1.0) for t in sa), 1e-9)


def propose(clips: list[Clip], script: str = "", gap: float = GAP, look_ahead: int = 12, same: float = 0.6) -> dict:
    """A first pick list from the footage alone, the way he made his: go through it in order, keep the last
    clean take of each idea, drop false starts, set-up chatter and any take he said "nope" to, keep ad-libs.
    With a `script`, takes of the same script line count as one idea, and each kept line says which script
    line it answers. Every drop is listed in the plan's `dropped`, so nothing is hidden."""
    units = []                                   # [clip index, a, b, tokens, notes]
    for ci, c in enumerate(clips):
        for ba, bb in breaths(c.words, gap):
            s = ba
            for n in range(ba + 1, bb + 1):       # split a breath at sentence ends too
                if n == bb or _ends(c.words[n - 1]):
                    kept, notes = clean(list(c.words[s:n]))
                    if kept:
                        a, b = s + kept[0][0], s + kept[-1][1]
                        units.append([ci, a, b, [_norm(w.text) for w in c.words[a:b]], notes])
                    s = n
    for i in range(len(units) - 1, 0, -1):       # the camera split a take: a clip's last words run on into the next clip
        u, v = units[i - 1], units[i]
        if v[0] == u[0] + 1 and v[1] == 0 and clips[v[0]].words[0].start < 0.6 and not _ends(clips[u[0]].words[u[2] - 1]) \
                and u[2] == len(clips[u[0]].words):
            u.append("carries"); v.append("carried")
    w = _weights([u[3] for u in units])
    lines_script = [_tokens(s) for s in script_lines(script)] if script else []
    raw_script = script_lines(script) if script else []

    def bound(tok):
        if not lines_script:
            return None, 0.0
        def fit(s):
            meat = (set(tok) & set(s)) - SMALL
            need = min(2, len(set(s) - SMALL)) or 1
            return _overlap(tok, s, w) if len(meat) >= need else 0.0
        scores = [fit(s) for s in lines_script]
        k = max(range(len(scores)), key=scores.__getitem__)
        return (k, scores[k]) if scores[k] >= 0.5 else (None, scores[k])

    binds = [bound(u[3]) for u in units]
    dropped, keep = [], [True] * len(units)

    def drop(i, why):
        if keep[i]:
            keep[i] = False
            c = clips[units[i][0]]
            dropped.append({"source": c.source, "start": round(c.words[units[i][1]].start, 2),
                            "said": " ".join(x.text for x in c.words[units[i][1]:units[i][2]]), "why": why})

    for i, u in enumerate(units):
        c = clips[u[0]]
        if len(u[3]) <= 2 and not _ends(c.words[u[2] - 1]) and "carries" not in u:
            drop(i, "a false start")
            continue
        if set(u[3]) <= CHATTER and len(u[3]) <= 4:
            if set(u[3]) & REJECT and i and "carried" not in u:
                drop(i - 1, "he said \"" + " ".join(u[3]) + "\" straight after it")
            drop(i, "set-up talk, not a line")
    for i, u in enumerate(units):
        if not keep[i] or "carries" in u or "carried" in u:
            continue
        for j in range(i + 1, min(len(units), i + 1 + look_ahead)):
            v = units[j]
            if not keep[j]:
                continue
            said = _within(u[3], v[3], w)
            again = said >= same or (len(u[3]) >= 4 and u[3][:4] == v[3][:4] and said >= 0.45)
            same_line = binds[i][0] is not None and binds[i][0] == binds[j][0] and binds[j][1] >= binds[i][1] * 0.7 \
                and said >= 0.3
            if again or same_line:
                drop(i, "said again later" if again else "a later take of the same script line")
                break
    spoken = [i for i in range(len(units)) if keep[i]]
    if lines_script:                              # nothing before the first script line or after the last one
        hits = [i for i in spoken if binds[i][0] is not None]
        if hits:
            for i in spoken:
                if i < hits[0] or (i > hits[-1] and "carried" not in units[i]):
                    drop(i, "outside the scripted part")
    lines = []
    for i, u in enumerate(units):
        if not keep[i]:
            continue
        c = clips[u[0]]
        notes = list(u[4])
        k, score = binds[i]
        if lines_script:
            notes.append(f"script: \"{raw_script[k]}\"" if k is not None else "ad-lib (not in the script; kept for flow)")
        if not _ends(c.words[u[2] - 1]) and u[3][-1] in {"and", "the", "a", "to", "from", "with", "of", "but", "so", "or", "i"} and "carries" not in u:
            notes.append("UNFINISHED: ends on \"" + c.words[u[2] - 1].text + "\"")
        prev = lines[-1] if lines else None
        if prev and prev["source"] == c.source and prev["words"][1] == u[1] \
                and c.words[u[1]].start - c.words[u[1] - 1].end < gap:      # the same breath: one line
            merged = _line(c, prev["words"][0], u[2], "", max(prev["score"], score if k is not None else 0.0),
                           prev["notes"] + [n for n in notes if n not in prev["notes"]])
            lines[-1] = merged
        else:
            lines.append(_line(c, u[1], u[2], "", score if k is not None else 0.0, notes))
    for ln in lines:
        if len(ln["notes"]) > 1 and any(n.startswith("script:") for n in ln["notes"]):
            ln["notes"] = [n for n in ln["notes"] if not n.startswith("ad-lib")]
    used = {binds[i][0] for i in range(len(units)) if keep[i]}
    return {"lines": lines, "dropped": dropped,
            "unmatched": [{"line": raw_script[k], "words": []} for k in range(len(raw_script)) if k not in used]}


def sheet(plan: dict, clips: list[Clip] | None = None) -> str:
    """The plan as a list he can read, edit and paste back (the format `from_picks` reads)."""
    out, last = [], None
    for ln in plan["lines"]:
        if ln["source"] != last:
            out += ["", f"===== {Path(ln['source']).name} ====="]
            last = ln["source"]
        out.append(f"[{_stamp(ln['start'])}] {ln['said']}")
        out += [f"        ({n})" for n in ln.get("notes", [])]
    total = sum(ln["end"] - ln["start"] + LEAD + TAIL for ln in plan["lines"])
    out.insert(0, f"{len(plan['lines'])} lines, about {total:.0f} s before pauses are tightened.")
    for u in plan.get("unmatched", []):
        out.append(f"NOT FOUND in the footage: {u['line']}" + (f"  (words: {' '.join(u['words'])})" if u.get("words") else ""))
    if plan.get("dropped"):
        out += ["", f"Left out ({len(plan['dropped'])}):"]
        out += [f"  {Path(d['source']).name} [{_stamp(d['start'])}] {d['said'][:80]}  <- {d['why']}" for d in plan["dropped"]]
    return "\n".join(out).strip() + "\n"


# ---------------------------------------------------------------- a plan made into an edit

def quiet_edges(level, start: float, end: float, floor_db: float | None = None, step: float = 0.01,
                reach_out: float = 0.35, reach_in: float = 0.25) -> tuple[float, float]:
    """Move a line's start back and its end on until the sound has really stopped. Word timings from a speech
    tool end early on trailing consonants; this reads the sound itself. `level` is the loudness in dB every
    `step` seconds (see `loudness`)."""
    n = len(level)
    if n == 0:
        return start, end
    floor = sorted(level)[n // 10] if floor_db is None else floor_db
    loud = floor + 12.0
    i = min(n - 1, max(0, round(end / step)))
    stop = min(n - 1, i + round(reach_out / step))
    while i < stop and (level[i] > loud or level[min(n - 1, i + 1)] > loud or level[min(n - 1, i + 2)] > loud):
        i += 1
    j = min(n - 1, max(0, round(start / step)))
    stop = max(0, j - round(reach_in / step))
    while j > stop and (level[j] > loud or level[max(0, j - 1)] > loud):
        j -= 1
    return round(min(start, j * step), 3), round(max(end, i * step), 3)


def loudness(video: str, step: float = 0.01, rate: int = 8000):
    """The loudness of a clip's sound in dB, one value every `step` seconds."""
    import numpy as np

    from .media import run
    raw = run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"]).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    k = int(rate * step)
    x = x[:len(x) // k * k].reshape(-1, k)
    return (20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-6)).tolist()


def spans(plan: dict, clips: list[Clip], levels: dict | None = None, lead: float = LEAD, tail: float = TAIL,
          pause_over: float = PAUSE_OVER, pause_to: float = PAUSE_TO) -> list[dict]:
    """Each line of the plan as the source spans to cut: air before the first word and after the last,
    never reaching the words either side, and pauses over `pause_over` shortened to `pause_to` (shorter
    ones stay as he said them). `levels` maps a source to its `loudness`, to end on real silence."""
    by_source = {c.source: c for c in clips}
    out = []
    for ln in plan["lines"]:
        c = by_source.get(ln["source"])
        if c is None:
            raise EditError(f"the plan names {ln['source']}, which is not one of the clips")
        a, b = ln.get("words") or _find(c, ln)
        ws = c.words
        parts, s = [], a
        for n in range(a + 1, b + 1):
            if n == b or ws[n].start - ws[n - 1].end > pause_over:
                parts.append((s, n)); s = n
        for k, (pa, pb) in enumerate(parts):
            start, end = ws[pa].start, ws[pb - 1].end
            if levels and ln["source"] in levels:
                start, end = quiet_edges(levels[ln["source"]], start, end)
            inner_lead = lead if k == 0 else pause_to / 2
            inner_tail = tail if k == len(parts) - 1 else pause_to / 2
            lo = ws[pa - 1].end + 0.02 if pa > 0 else 0.0
            hi = ws[pb].start - 0.02 if pb < len(ws) else end + inner_tail
            out.append({"source": ln["source"], "start": round(max(lo, min(start, max(start - inner_lead, lo))), 3),
                        "end": round(max(end, min(end + inner_tail, hi)), 3), "line": len(out) if k == 0 else None,
                        "text": ln["said"] if k == 0 else "", "first_of_line": k == 0})
    return out


def _find(clip: Clip, ln: dict) -> tuple[int, int]:
    a = min(range(len(clip.words)), key=lambda i: abs(clip.words[i].start - ln["start"]))
    b = min(range(len(clip.words)), key=lambda i: abs(clip.words[i].end - ln["end"])) + 1
    return a, max(b, a + 1)


def to_edit(plan: dict, clips: list[Clip], fps: float, levels: dict | None = None, jcut: int = 5, jcut_inside: int = 3,
            **timing) -> tuple[EditList, list[dict]]:
    """The plan as an edit list, plus where each line starts on the timeline (for markers and captions).
    On every cut the next line's voice leads its picture: `jcut` frames between lines, `jcut_inside`
    where a pause was shortened inside a line. The sound keeps each span exactly; the picture cut sits later."""
    cut = spans(plan, clips, levels, **timing)
    if not cut:
        raise EditError("the plan has no lines")
    frames = [(max(0, math.floor(s["start"] * fps)), math.ceil(s["end"] * fps)) for s in cut]
    lead = [0] + [jcut if s["first_of_line"] else jcut_inside for s in cut[1:]] + [0]
    segments, marks, at = [], [], 0
    for n, (s, (a, b)) in enumerate(zip(cut, frames)):
        room = max(0, min(b - a - 2, (frames[n - 1][1] - frames[n - 1][0] - 2) if n else 0))
        lead[n] = min(lead[n], room)
    for n, (s, (a, b)) in enumerate(zip(cut, frames)):
        seg = Segment(s["source"], a + lead[n], b + lead[n + 1], note=s["text"][:60], audio_shift=-lead[n])
        if s["first_of_line"]:
            marks.append({"at": round((at - lead[n]) / fps, 3), "frame": max(0, at - lead[n]), "text": s["text"]})
        segments.append(seg)
        at += seg.duration
    return EditList(fps=fps, segments=tuple(segments)), marks

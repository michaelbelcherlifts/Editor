"""Is the cut clean? The checks Michael made by ear on the height boosters reel, made by a script.

His notes on the first versions (6 Dec 2026): "there's bad takes still in there. There's glitches. There are
repeated segments", then "a lot of the clips are getting cut off early, and then there's some instances where
there's extra noise. And then some of the pauses you cut out where it seems like I'm talking too fast".
Each of those can be read off the word timings and the edit list, before anything is rendered:

- repeat   the same run of words is said twice (a bad take left in)
- stutter  a word or two said twice in a row ("that's why that's why")
- scrap    a piece too short to hold a word (the "glitches": breaths between cuts)
- clipped  a cut lands inside a word or right on its end (line endings cut off early)
- noise    a piece opens on the tail of a word that is not part of it (the "extra noise")
- tight    a sentence ends and the next starts with almost no air (he sounds sped up)
- dead     a pause long enough to be dead space

`check` reads the edit and the clips' word timings. `check_words` reads a transcript of a finished file,
for a cut made somewhere else. Nothing here needs a model.
"""

from __future__ import annotations

from pathlib import Path

from .edl import EditList
from .transcript import Word, _norm

MIN_TAIL = 0.08       # a cut closer than this after a word's end clips it
SCRAP = 0.30          # a piece shorter than this with no whole word in it is a scrap
TIGHT = 0.10          # air between a sentence's end and the next line, across a cut
DEAD = 0.80           # a pause this long is dead space
REPEAT_WORDS = 4      # words in a row said twice that start a look for a repeated take
REPEAT_LONG = 7       # or 4 at the start of a line both times
REPEAT_WITHIN = 25.0  # seconds
ENDS = (".", "!", "?")


def _hit(at: float, kind: str, why: str, piece: int | None = None) -> dict:
    return {"at": round(max(at, 0.0), 3), "kind": kind, "why": why, "piece": piece}


def check_words(words: list[Word]) -> list[dict]:
    """Repeats, stutters, long pauses in a list of words on one clock (a transcript of a finished cut)."""
    tok = [_norm(w.text) for w in words]
    out, i, n = [], 0, len(tok)
    while i < n:
        k = next((k for k in (4, 3, 2, 1) if i + 2 * k <= n and tok[i:i + k] == tok[i + k:i + 2 * k]
                  and (k > 1 or (len(tok[i]) > 1 and not tok[i].isdigit()))
                  and not words[i + k - 1].text.rstrip("\"')").endswith(ENDS)), 0)
        if k:
            out.append(_hit(words[i].start, "stutter", f"\"{' '.join(w.text for w in words[i:i + k])}\" is said twice in a row"))
            i += k
        else:
            i += 1
    def opens(i: int) -> bool:
        return i == 0 or words[i].start - words[i - 1].end >= 0.4 or words[i - 1].text.rstrip("\"')").endswith(ENDS)

    seen: dict[tuple, int] = {}
    skip_to = 0
    for i in range(n - REPEAT_WORDS + 1):
        key = tuple(tok[i:i + REPEAT_WORDS])
        j = seen.get(key)
        if j is not None and i >= skip_to and i - j >= REPEAT_WORDS and words[i].start - words[j].start <= REPEAT_WITHIN:
            m = REPEAT_WORDS
            while i + m < n and j + m < i and tok[i + m] == tok[j + m]:
                m += 1
            # a refrain inside two different lines ("white light rate on the platform") is not a bad take:
            # a repeat is a long run, or a line that starts the same way twice
            if m < REPEAT_LONG and not (opens(i) and opens(j)):
                seen[key] = i
                continue
            out.append(_hit(words[j].start, "repeat", f"\"{' '.join(w.text for w in words[i:i + m])}\" is said at "
                                                      f"{words[j].start:.1f}s and again at {words[i].start:.1f}s"))
            skip_to = i + m
        seen[key] = i
    for a, b in zip(words, words[1:]):
        if b.start - a.end >= DEAD:
            out.append(_hit(a.end, "dead", f"{b.start - a.end:.2f}s of nothing after \"{a.text}\""))
    return sorted(out, key=lambda h: h["at"])


def check(edit: EditList, words_by_source: dict[str, list[Word]]) -> list[dict]:
    """Every problem in the edit as it stands, in timeline seconds. The sound of each piece is what is
    checked (with J-cuts the sound and the picture change at different frames)."""
    fps = edit.fps
    out, line, at = [], [], 0.0
    ends: list[tuple[float, bool, int]] = []          # per piece with words: (timeline end of last word, ends a sentence, piece)
    for n, (source, fa, fb) in enumerate(edit.audio_ranges(), 1):
        a, b = fa / fps, fb / fps
        words = words_by_source.get(source) or words_by_source.get(Path(source).name)
        if words is None:
            at += b - a
            continue
        whole = []
        for w in words:
            inside = min(b, w.end) - max(a, w.start)
            length = max(w.end - w.start, 1e-3)
            if inside <= 0.02:
                continue
            if inside >= length * 0.9:
                whole.append(w)
            elif w.start < a:
                out.append(_hit(at, "noise", f"piece {n} opens on the end of \"{w.text}\" ({inside:.2f}s of it)", n))
            elif inside >= length * 0.5 or inside >= 0.12:
                out.append(_hit(at + w.start - a, "clipped", f"piece {n} cuts \"{w.text}\" off {w.end - b:.2f}s before it ends", n))
            else:
                out.append(_hit(at + w.start - a, "noise", f"piece {n} ends on the start of \"{w.text}\" ({inside:.2f}s of it)", n))
        if not whole:
            if b - a < SCRAP:
                out.append(_hit(at, "scrap", f"piece {n} is {b - a:.2f}s long and holds no word", n))
        else:
            last = whole[-1]
            if b - last.end < MIN_TAIL:
                out.append(_hit(at + last.end - a, "clipped", f"piece {n} ends {max(b - last.end, 0) * 1000:.0f} ms after "
                                                              f"\"{last.text}\"; its ending will sound cut off", n))
            first_at = at + whole[0].start - a
            if ends and ends[-1][1] and first_at - ends[-1][0] < TIGHT:
                out.append(_hit(first_at, "tight", f"only {max(first_at - ends[-1][0], 0) * 1000:.0f} ms between the line "
                                                   f"before and \"{whole[0].text}\" (piece {n}); it will sound rushed", n))
            ends.append((at + last.end - a, last.text.rstrip("\"')").endswith(ENDS), n))
            line += [Word(w.text, at + w.start - a, at + w.end - a) for w in whole]
        at += b - a
    return sorted(out + check_words(line), key=lambda h: h["at"])


def text(problems: list[dict]) -> str:
    if not problems:
        return "The cut reads clean: no repeats, stutters, scraps, clipped words or dead space."
    counts: dict[str, int] = {}
    for p in problems:
        counts[p["kind"]] = counts.get(p["kind"], 0) + 1
    lines = [f"{len(problems)} problem(s) in the cut: " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) + "."]
    lines += [f"  {p['at']:7.2f}s  {p['kind']:8} {p['why']}" for p in problems]
    return "\n".join(lines)

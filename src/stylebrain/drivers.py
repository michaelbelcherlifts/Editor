"""What goes with reach inside a creator: every measured attribute, age held, tested by shuffling.

The creator study (`data/creator-study/records/`) gives each Short's attributes and its views against its own
creator's median (log10). Comparing creators mostly finds who the creator is, so each attribute and the reach are
measured against the creator's own average, and the clip's age (log days before the newest clip) is held in a
least-squares fit. The p value comes from shuffling the attribute inside each creator (`shuffles` times), and
`creators_up` counts the creators whose own clips lean the same way. `effect` is the reach multiple for one
standard deviation more of the attribute.

Opening words (`open_*`, from the first ~450 characters of speech in `transcript_start`): first sentence length,
starting on "I"/"my" or on "so"/"today", the share of "you", a turn word (but, actually, instead ...), a question, a
number, a stakes word. Extra attributes come from the per-second timeline: `still_motion` (median movement in seconds with no cut: the
picture moving, not cutting), `text_first_second`, `cuts_first_3s_tl`. Rerun when new clips or his own insights
arrive (`stylebrain drivers`), so the table is never worked out by hand again.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np

STUDY = Path(__file__).resolve().parents[2] / "data" / "creator-study" / "records"
import re

_TURN = re.compile(r"\b(but|however|instead|actually|turns out|until|except)\b", re.I)
_STAKES = re.compile(r"\b(never|first|last|only|impossible|fail\w*|record|max|pr|died|broke|hurt|mistake|wrong)\b", re.I)


def opening_features(text: str) -> dict[str, float]:
    """Simple counts on the first ~450 characters of speech (`transcript_start`): the opening's shape in words."""
    text = re.sub(r"\[[^\]]*\]", " ", text or "").strip()
    if len(text) < 40:
        return {}
    first = re.split(r"(?<=[.?!])\s+", text)[0]
    words = text.split()
    low = text.lower()
    return {"open_first_sentence_words": float(len(first.split())),
            "open_starts_with_i": float(bool(re.match(r"(i|i'm|i've|my)\b", low))),
            "open_starts_with_so": float(bool(re.match(r"(so|okay|ok|alright|today)\b", low))),
            "open_you_share": sum(w.lower().strip(",.?!") in ("you", "your", "you're") for w in words) / len(words),
            "open_turn": float(bool(_TURN.search(text))),
            "open_question": float("?" in text),
            "open_number": float(bool(re.search(r"\d", text))),
            "open_stakes": float(bool(_STAKES.search(text)))}


SKIP = {"vertical", "has_transcript", "scanned_seconds", "seconds"}   # not editing choices, or the same for all


def _timeline(r: dict) -> list[dict]:
    fields = (r.get("timeline_fields") or "").split(",")
    rows = []
    for chunk in (r.get("timeline") or "").split(";"):
        if chunk:
            try:
                rows.append(dict(zip(fields, map(float, chunk.split(",")))))
            except ValueError:
                continue
    return rows


LOUDNESS = Path(__file__).resolve().parents[2] / "data" / "technique-research" / "shorts_loudness.csv"


def _loudness(path: Path = LOUDNESS) -> dict[str, float]:
    """Integrated loudness (LUFS) per Short id, measured in round 28."""
    import csv
    if not Path(path).exists():
        return {}
    with open(path, newline="") as f:
        return {r["id"]: float(r["lufs"]) for r in csv.DictReader(f) if r.get("lufs") not in (None, "")}


WINDOWS = ((0, 3), (3, 6), (6, 10), (10, 20), (20, None))   # round 114


def cut_windows(timeline: list[dict]) -> dict[str, float]:
    """Cuts per second inside each stretch of the Short (only stretches the Short reaches in full)."""
    out = {}
    n = len(timeline)
    for lo, hi in WINDOWS:
        end = n if hi is None else hi
        if n < end or end - lo < 3:
            continue
        name = f"cuts_{lo}_{'on' if hi is None else hi}_rate"
        out[name] = sum(x.get("cuts", 0) for x in timeline[lo:end]) / (end - lo)
    return out


def longest_place(timeline: list[dict]) -> dict[str, float]:
    """Round 128: where the longest uncut stretch sits, its middle as a share of the Short (0 start, 1 end)."""
    edges = [0] + [i for i, x in enumerate(timeline) if x.get("cuts", 0)] + [len(timeline)]
    a, b = max(zip(edges, edges[1:]), key=lambda e: e[1] - e[0])
    return {"longest_place": (a + b) / 2 / len(timeline)} if b > a else {}


def rows(study: Path = STUDY) -> list[dict]:
    lufs = _loudness() if Path(study) == STUDY else {}
    recs = [json.loads(f.read_text()) for f in sorted(Path(study).glob("*.json"))]
    recs = [r for r in recs if r.get("format") == "short" and r.get("reach_vs_creator_median") is not None
            and r.get("meta", {}).get("published")]
    if not recs:
        return []
    newest = max(dt.datetime.fromisoformat(r["meta"]["published"]) for r in recs)
    out = []
    for r in recs:
        age = (newest - dt.datetime.fromisoformat(r["meta"]["published"])).days + 1
        a = {k: float(v) for k, v in r.get("attributes", {}).items() if isinstance(v, (int, float)) and k not in SKIP}
        a.update(opening_features(r.get("transcript_start", "")))
        secs = r.get("attributes", {}).get("seconds")
        if isinstance(secs, (int, float)) and secs > 0:
            a["length_s"] = float(secs)            # round 113: length itself, not an editing choice
            a["log_length"] = math.log10(secs)
        if r["meta"].get("id") in lufs:
            a["loudness_lufs"] = lufs[r["meta"]["id"]]
        t = _timeline(r)
        if len(t) >= 6:
            still = [x.get("motion", 0.0) for x in t if not x.get("cuts")]
            a["still_motion"] = statistics.median(still) if still else 0.0
            a["text_first_second"] = float(t[0].get("text_share", 0) > 0)
            a["cuts_first_3s_tl"] = sum(x.get("cuts", 0) for x in t[:3])
            a.update(cut_windows(t))
            a.update(longest_place(t))
        out.append({"creator": r["creator"], "id": r["meta"].get("id"), "age": math.log10(max(age, 1)),
                    "reach": r["reach_vs_creator_median"], "attrs": a})
    return out


def _demean(values: list[float], groups: list[str]) -> np.ndarray:
    by = defaultdict(list)
    for v, g in zip(values, groups):
        by[g].append(v)
    mean = {g: statistics.mean(v) for g, v in by.items()}
    return np.array([v - mean[g] for v, g in zip(values, groups)], float)


def driver(data: list[dict], name: str, shuffles: int = 1000, seed: int = 0, hold: list[str] | None = None) -> dict | None:
    have = [d for d in data if name in d["attrs"] and all(h in d["attrs"] for h in hold or [])]
    if len(have) < 30:
        return None
    groups = [d["creator"] for d in have]
    x = _demean([d["attrs"][name] for d in have], groups)
    if x.std() == 0:
        return None
    y = _demean([d["reach"] for d in have], groups)
    controls = [_demean([d["age"] for d in have], groups)] + [_demean([d["attrs"][h] for d in have], groups) for h in hold or []]

    def fit(xx: np.ndarray) -> float:
        return float(np.linalg.lstsq(np.column_stack([xx, *controls, np.ones(len(xx))]), y, rcond=None)[0][0])

    base = fit(x)
    idx = defaultdict(list)
    for k, g in enumerate(groups):
        idx[g].append(k)
    rng = random.Random(seed)
    hits = 0
    for _ in range(shuffles):
        xp = x.copy()
        for ks in idx.values():
            sh = ks[:]
            rng.shuffle(sh)
            xp[ks] = x[sh]
        if abs(fit(xp)) >= abs(base):
            hits += 1
    up = total = 0
    for g, ks in idx.items():
        xs, ys = x[ks], y[ks]
        if len(ks) >= 8 and xs.std() > 0:
            total += 1
            up += int((np.corrcoef(xs, ys)[0, 1] > 0) == (base > 0))
    return {"attribute": name, "clips": len(have), "effect": round(float(10 ** (base * x.std())), 2),
            "p": round((hits + 1) / (shuffles + 1), 4), "creators_up": f"{up}/{total}",
            "held": ["age", *(hold or [])]}


def table(data: list[dict] | None = None, names: list[str] | None = None, shuffles: int = 1000,
          hold: list[str] | None = None) -> list[dict]:
    data = rows() if data is None else data
    names = names or sorted({k for d in data for k in d["attrs"]})
    out = [r for r in (driver(data, n, shuffles, hold=[h for h in hold or [] if h != n]) for n in names) if r]
    return sorted(out, key=lambda r: (r["p"], -abs(math.log10(r["effect"]) if r["effect"] > 0 else 0)))


def halves(data: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """Each creator's older and newer half of Shorts (round 117: does a lean hold in both?)."""
    data = rows() if data is None else data
    by = defaultdict(list)
    for d in data:
        by[d["creator"]].append(d)
    old, new = [], []
    for ds in by.values():
        ds = sorted(ds, key=lambda d: -d["age"])      # oldest first
        old += ds[:len(ds) // 2]
        new += ds[len(ds) // 2:]
    return old, new


COMBINED = ("cuts_3_10s", "motion", "text_on_frame_1", "longest_shot", "log_length")   # round 124


def combined(data: list[dict] | None = None, names: tuple[str, ...] = COMBINED) -> dict:
    """One within-creator fit of reach on several edit attributes at once (age held).

    `r2_in` is the share of each creator's spread in reach the fit explains on the clips it was fitted on;
    `r2_out` fits on all but one creator and scores the one left out, so it is the honest number for a new video.
    """
    data = rows() if data is None else data
    have = [d for d in data if all(n in d["attrs"] for n in names)]
    groups = [d["creator"] for d in have]
    cols = [_demean([d["age"] for d in have], groups)] + [_demean([d["attrs"][n] for d in have], groups) for n in names]
    sd = [c.std() or 1.0 for c in cols]
    X = np.column_stack([c / s for c, s in zip(cols, sd)])
    y = _demean([d["reach"] for d in have], groups)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    r2_in = 1 - float(((y - X @ beta) ** 2).sum() / (y ** 2).sum())
    agex = 1 - float(((y - X[:, :1] @ np.linalg.lstsq(X[:, :1], y, rcond=None)[0]) ** 2).sum() / (y ** 2).sum())

    def out_of_sample(M: np.ndarray) -> float:
        resid = tot = 0.0
        for g in sorted(set(groups)):
            test = np.array([k == g for k in groups])
            b = np.linalg.lstsq(M[~test], y[~test], rcond=None)[0]
            resid += float(((y[test] - M[test] @ b) ** 2).sum())
            tot += float((y[test] ** 2).sum())
        return 1 - resid / tot

    return {"clips": len(have), "creators": len(set(groups)), "r2_in": round(r2_in, 3), "r2_age_only": round(agex, 3),
            "r2_out": round(out_of_sample(X), 3), "r2_out_age_only": round(out_of_sample(X[:, :1]), 3),
            "effects": {n: round(float(10 ** b), 2) for n, b in zip(("age",) + tuple(names), beta)}}


STOP = set("the a an and or to of in on for is it i you my me this that with be at so but just what was are we your do "
           "not have like if they all its it's i'm im can get got about how from up out one no as by he she them his her "
           "our there their will would more don't dont when".split())


def word_drivers(data: list[dict] | None = None, min_clips: int = 15, shuffles: int = 500,
                 study: Path = STUDY) -> list[dict]:
    """Round 125: each word in a Short's title or spoken opening, present or not, tested like an attribute."""
    import re
    data = rows(study) if data is None else data
    text = {}
    for f in Path(study).glob("*.json"):
        r = json.loads(f.read_text())
        text[r.get("meta", {}).get("id")] = (r["meta"].get("title", "") + " " + r.get("transcript_start", "")).lower()
    words = {d["id"]: set(re.findall(r"[a-z']{3,}", text.get(d["id"], ""))) - STOP for d in data}
    counts: dict[str, int] = defaultdict(int)
    for ws in words.values():
        for w in ws:
            counts[w] += 1
    out = []
    for w in sorted(k for k, c in counts.items() if min_clips <= c <= len(data) - min_clips):
        trial = [{**d, "attrs": {"word": float(w in words[d["id"]])}} for d in data]
        r = driver(trial, "word", shuffles)
        if r:
            out.append({**r, "attribute": w, "with_word": counts[w]})
    return sorted(out, key=lambda r: r["p"])


def subset(kind: str, data: list[dict] | None = None, cut: float = 0.5) -> list[dict]:
    """Round 126: talking Shorts (speech over half the time) or music-led ones (the rest)."""
    data = rows() if data is None else data
    talk = kind == "talk"
    return [d for d in data if (d["attrs"].get("speech_share", 0) >= cut) == talk]

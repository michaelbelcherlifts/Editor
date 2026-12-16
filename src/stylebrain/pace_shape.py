"""Pacing shape: where in a Short the cuts come, named and compared with the reference creators.

Every cut timeline measured so far (the 254-clip creator study in `data/creator-study/records/` and the
browser-pane research rounds in `data/technique-research/rounds/`) is a reference. `profile` turns cut times
into a shape: cuts per fifth against the average, fast runs (bursts of cuts under `BURST_GAP` apart), and the
length of the opening shot. `classify` names it:

- `one-take`: no cut, or one.
- `crescendo`: the last fifth cuts at least 1.8x the average (Alex Eubank's "Vision is everything", round 106).
- `mid-burst`: a fast run centred between 20% and 70%, and the last fifth eased (Chris Bumstead's talks, round 107).
- `setup-then-busy`: a long first shot (4 s, or a quarter of a Short under 16 s), then a busier ending
  (Tren Twins skits, round 104).
- `eased`: the last fifth under 0.8x (the usual reference shape, round 8).
- `even`: none of the above.

`library()` loads every reference with its shape, `nearest()` names the closest references to a cut, and
`shape_table()` shows how often each creator uses each shape and, for the creator study, how the clips of each
shape did against their creator's usual reach. `burst_plan()` places a mid-video fast run in a talking reel.
Read docs/techniques/pacing-shape.md.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "data" / "creator-study" / "records"
ROUNDS = ROOT / "data" / "technique-research" / "rounds"

BURST_GAP = 0.6       # cuts closer than this belong to one fast run
BURST_MIN = 5         # cuts in a run before it counts as a burst
# Who each browser-pane round measured, where its file does not say (memory of rounds 97 to 107).
ROUND_CREATOR = {"r97": "russel", "r98": "russel", "r99": "russel", "r100": "mekluvin", "r101": "mekluvin",
                 "r102": "mekluvin", "r103": "mekluvin", "r104": "tren", "r105": "tren", "r106": "alex", "r107": "cbum"}
SHAPES = ("one-take", "crescendo", "mid-burst", "setup-then-busy", "eased", "even")


@dataclass
class Profile:
    seconds: float
    cuts: int
    fifths: list[float]                       # cuts per fifth / average per fifth
    bursts: list[dict] = field(default_factory=list)  # {start, end, cuts, gap, centre (0..1)}
    first_shot: float = 0.0
    shape: str = "even"

    def to_dict(self) -> dict:
        return asdict(self)


def bursts(cuts: list[float], seconds: float, gap: float = BURST_GAP, least: int = BURST_MIN) -> list[dict]:
    out, run = [], []
    for t in sorted(cuts):
        if run and t - run[-1] >= gap:
            if len(run) >= least:
                out.append(run)
            run = []
        run.append(t)
    if len(run) >= least:
        out.append(run)
    return [{"start": round(r[0], 2), "end": round(r[-1], 2), "cuts": len(r),
             "gap": round((r[-1] - r[0]) / (len(r) - 1), 2),
             "centre": round((r[0] + r[-1]) / 2 / seconds, 2) if seconds else 0.0} for r in out]


def profile(cuts: list[float], seconds: float) -> Profile:
    cuts = sorted(c for c in cuts if 0 <= c <= seconds)
    if seconds <= 0:
        raise ValueError("a Short needs a length")
    counts = [sum(1 for c in cuts if seconds * k / 5 <= c < seconds * (k + 1) / 5 or (k == 4 and c == seconds))
              for k in range(5)]
    avg = len(cuts) / 5
    fifths = [round(n / avg, 2) if avg else 0.0 for n in counts]
    p = Profile(round(seconds, 2), len(cuts), fifths, bursts(cuts, seconds),
                round(cuts[0] if cuts else seconds, 2))
    p.shape = classify(p)
    return p


def classify(p: Profile) -> str:
    if p.cuts <= 1:
        return "one-take"
    last = p.fifths[4]
    if last >= 1.8 and p.cuts >= 8:  # with a handful of cuts one late cut makes a "crescendo" by chance
        return "crescendo"
    if last < 0.8 and any(0.2 <= b["centre"] <= 0.7 for b in p.bursts):
        return "mid-burst"
    if p.first_shot >= min(4.0, 0.25 * p.seconds) and last >= 1.2:   # round 104: 4-5 s setup
        return "setup-then-busy"
    if last < 0.8:
        return "eased"
    return "even"


def _round_videos(path: Path):
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return
    stack = [d]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for key, v in x.items():
                secs = v.get("dur", v.get("seconds")) if isinstance(v, dict) else None
                if isinstance(v, dict) and isinstance(v.get("cuts"), list) and isinstance(secs, (int, float)):
                    yield key, {**v, "dur": secs}   # rounds saved by hand say "dur", kit.dump() says "seconds"
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(x, list):
            stack.extend(i for i in x if isinstance(i, (dict, list)))


def library(study: Path = STUDY, rounds: Path = ROUNDS) -> list[dict]:
    """Every measured cut timeline with its shape. Study clips carry reach against their creator's median."""
    out = []
    for f in sorted(Path(study).glob("*.json")) if Path(study).exists() else []:
        r = json.loads(f.read_text())
        if r.get("format") != "short":
            continue
        secs = r.get("attributes", {}).get("scanned_seconds") or r.get("meta", {}).get("seconds")
        if not secs:
            continue
        p = profile(r.get("cuts") or [], float(secs))
        out.append({"source": "study", "creator": r.get("creator"), "id": r.get("meta", {}).get("id"),
                    "title": r.get("meta", {}).get("title", ""), "reach": r.get("reach_vs_creator_median"),
                    "cut_times": sorted(r.get("cuts") or []), **p.to_dict()})
    # The rounds read every frame in the browser pane, so where a round re-measured a study clip its cuts win
    # (the study scanned a few frames a second and misses 0.3 s cuts); creator and reach stay from the study.
    by_id = {o["id"]: o for o in out}
    done = set()
    for f in sorted(Path(rounds).glob("r*.json")) if Path(rounds).exists() else []:
        for vid, v in _round_videos(f):
            if vid in done or v["dur"] <= 0:
                continue
            done.add(vid)
            p = profile([float(c) for c in v["cuts"]], float(v["dur"]))
            old = by_id.get(vid)
            row = {"source": f.stem, "creator": old["creator"] if old else ROUND_CREATOR.get(f.stem), "id": vid,
                   "title": (old or {}).get("title") or v.get("title", ""), "reach": old["reach"] if old else None,
                   "cut_times": sorted(v["cuts"]), **p.to_dict()}
            if old:
                out[out.index(old)] = row
            else:
                out.append(row)
    return out


def _vector(p: dict | Profile) -> list[float]:
    d = p.to_dict() if isinstance(p, Profile) else p
    first = min(d["first_shot"] / d["seconds"], 1.0) if d["seconds"] else 0.0
    burst = max((b["cuts"] for b in d["bursts"]), default=0) / 10
    centre = max(d["bursts"], key=lambda b: b["cuts"])["centre"] if d["bursts"] else 0.0
    return [*(min(f, 4.0) / 2 for f in d["fifths"]), first, min(burst, 2.0), centre]


def nearest(p: Profile, refs: list[dict], n: int = 3) -> list[tuple[float, dict]]:
    v = _vector(p)
    scored = []
    for r in refs:
        if r["cuts"] <= 1 and p.cuts > 1:
            continue
        w = _vector(r)
        dist = sum((a - b) ** 2 for a, b in zip(v, w)) ** 0.5 + abs(r["seconds"] - p.seconds) / 60
        scored.append((round(dist, 3), r))
    return sorted(scored, key=lambda s: s[0])[:n]


def shape_table(refs: list[dict]) -> dict:
    """Shapes per creator, and the median reach (against the creator's median) of study clips of each shape."""
    by_shape: dict[str, dict] = {}
    for s in SHAPES:
        rows = [r for r in refs if r["shape"] == s]
        reach = [r["reach"] for r in rows if r.get("reach") is not None]
        by_shape[s] = {"clips": len(rows), "with_reach": len(reach),
                       "median_reach": round(statistics.median(reach), 2) if reach else None,
                       "share_above_median": round(sum(x > 0 for x in reach) / len(reach), 2) if reach else None}
    by_creator: dict[str, dict] = {}
    for r in refs:
        c = r.get("creator") or r["source"]
        by_creator.setdefault(c, {s: 0 for s in SHAPES})[r["shape"]] += 1
    return {"shapes": by_shape, "creators": by_creator}


def burst_plan(seconds: float, fps: float = 30.0, at: float = 0.35, length: float = 4.0,
               frames: int = 10) -> dict:
    """Where to drop a fast run of clips into a talking reel (round 107): a third of the way in, 3 to 5 s of
    shots `frames` long, under the voice. Shorter than 30 s: no burst (his short talks had none)."""
    if seconds < 30:
        return {"burst": False, "why": "under 30 s: Chris Bumstead's short talks have no burst; keep the cuts every 2 to 5 s"}
    shot = frames / fps
    count = max(BURST_MIN, round(length / shot))
    start = round(seconds * at, 2)
    return {"burst": True, "start": start, "end": round(start + count * shot, 2), "shots": count,
            "shot_seconds": round(shot, 3),
            "command": f"uv run stylebrain rapid-montage CLIPS... --frames {frames} --count {count} --out burst.mp4",
            "why": "the 45 to 60 s talks put 9 to 21 cuts about 0.3 s apart at 30 to 62%, on the action, then ease off"}


def describe(p: Profile) -> str:
    words = {"one-take": "one take", "crescendo": "speeds up into the end (crescendo)",
             "mid-burst": "a fast run in the middle, eased ending", "setup-then-busy": "long setup shot, busier ending",
             "eased": "eases off at the end", "even": "even cutting"}
    runs = "; ".join(f"fast run {b['start']:g}-{b['end']:g}s ({b['cuts']} cuts, {b['gap']:g}s apart)" for b in p.bursts)
    return (f"{p.seconds:g}s, {p.cuts} cuts, cuts per fifth against the average {', '.join(f'{f:g}' for f in p.fifths)}: "
            f"{words[p.shape]}" + (f". {runs}" if runs else ""))


def round_shapes(path: Path) -> list[str]:
    """One line per video of a round file that kept cut times (kit.dump() since round 108, or a hand-saved round)."""
    out = []
    for vid, v in _round_videos(Path(path)):
        if v["dur"] > 0:
            p = profile([float(c) for c in v["cuts"]], float(v["dur"]))
            out.append(f"{vid} {v.get('title', '')[:40]!r}: {describe(p)}")
    return out


# Density of cuts per fifth for each shape, before scaling to the cuts a minute wanted (round 8: calm hook tenth,
# busy middle, last fifth ~0.6x; round 106 crescendo; round 104 skits).
WEIGHTS = {"eased": [0.9, 1.2, 1.25, 1.05, 0.6], "even": [1, 1, 1, 1, 1], "mid-burst": [0.9, 1.2, 1.25, 1.05, 0.5],
           "crescendo": [0.5, 0.7, 1.0, 1.3, 2.4], "setup-then-busy": [0.0, 1.0, 1.15, 1.25, 1.6]}


def plan(shape: str, seconds: float, per_minute: float, fps: float = 30.0) -> list[float]:
    """Cut times (snapped to frames) that give `shape` at about `per_minute` cuts a minute: a skeleton for a first
    cut or a template, which `profile` names back as the same shape (the test holds it). Where the cuts land on
    the footage is still chosen by the words, beats and action."""
    if shape == "one-take":
        return []
    if shape not in WEIGHTS:
        raise ValueError(f"no plan for {shape!r}; shapes: {', '.join(WEIGHTS)}, one-take")
    total = max(2, round(per_minute * seconds / 60))
    weights = WEIGHTS[shape]
    burst = burst_plan(seconds, fps) if shape == "mid-burst" else None
    if burst and burst["burst"]:
        total = max(2, total - burst["shots"], round(total * 0.6))   # the burst adds cuts, but keep the talk moving
    w = sum(weights)
    counts = [round(total * x / w) for x in weights]
    cuts: list[float] = []
    start = 0.0
    if shape == "setup-then-busy":
        start = min(4.5, seconds * 0.3)   # the setup shot (round 104: 4-5 s)
        cuts.append(start)
    for k, n in enumerate(counts):
        a, b = max(seconds * k / 5, start), seconds * (k + 1) / 5
        if n <= 0 or b <= a:
            continue
        step = (b - a) / n
        cuts += [a + step * (i + 0.5) for i in range(n)]
    if burst and burst["burst"]:
        cuts = [c for c in cuts if not burst["start"] - 0.5 <= c <= burst["end"] + 0.5]
        cuts += [burst["start"] + burst["shot_seconds"] * i for i in range(burst["shots"] + 1)]
    frame = 1 / fps
    snapped = sorted({round(round(c / frame) * frame, 3) for c in cuts if frame <= c <= seconds - frame})
    return snapped

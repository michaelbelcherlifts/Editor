"""What goes with reach inside a creator: every measured attribute, age held, tested by shuffling.

The creator study (`data/creator-study/records/`) gives each Short's attributes and its views against its own
creator's median (log10). Comparing creators mostly finds who the creator is, so each attribute and the reach are
measured against the creator's own average, and the clip's age (log days before the newest clip) is held in a
least-squares fit. The p value comes from shuffling the attribute inside each creator (`shuffles` times), and
`creators_up` counts the creators whose own clips lean the same way. `effect` is the reach multiple for one
standard deviation more of the attribute.

Extra attributes come from the per-second timeline: `still_motion` (median movement in seconds with no cut: the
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


def rows(study: Path = STUDY) -> list[dict]:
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
        t = _timeline(r)
        if len(t) >= 6:
            still = [x.get("motion", 0.0) for x in t if not x.get("cuts")]
            a["still_motion"] = statistics.median(still) if still else 0.0
            a["text_first_second"] = float(t[0].get("text_share", 0) > 0)
            a["cuts_first_3s_tl"] = sum(x.get("cuts", 0) for x in t[:3])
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

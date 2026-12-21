"""A virality read for an idea, before any script exists.

"This virality variable that we created at the start ... takes all this research that we've done and then
tries to use an ML model to predict a virality of it, and then we can back test an idea, not a script, just
an idea to see if it goes viral." (Michael, 21 Dec 2026)

Two readings, both from the creator database (`universe.db`: every scanned video of every watched creator,
with its multiple of that creator's usual):

- the model: which words and word pairs in a video's title go with beating the creator's usual, counted
  inside each creator (so a big channel's vocabulary does not win by size) and shrunk towards nothing when
  few videos carry them. It is tested on creators it never saw, and that test is stored with it: when the
  test shows no skill the score says so instead of giving a number.
- the backtest: the scanned videos closest to the idea, outliers and flops alike, and what share of them
  beat their creator's usual against the share of all videos that did.

An idea is its title, premise and topic. Hook lines, shots and scripts are never read.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import random
from collections import defaultdict
from pathlib import Path

from . import content, inspiration, outliers
from .ideaview import _words, premise

MIN_VIDEOS = 8          # a word needs this many videos...
MIN_CREATORS = 3        # ...from this many creators before it carries any weight
SHRINK = 20.0           # videos at which a word keeps half of its measured lean
CAP = 1.5               # no single word moves the score by more than this (log odds)
FOLDS = 5
SKILL = 0.55            # held-out AUC under this is no better than a coin worth acting on
NEAR = 30               # videos in an idea's backtest
MIN_NEAR = 8            # fewer close videos than this is no backtest
Z90 = 1.645
FILE = "idea-model.json"


def feats(text: str) -> set[str]:
    ws = _words(text)
    return set(ws) | {f"{a} {b}" for a, b in zip(ws, ws[1:])}


def idea_text(idea: dict) -> str:
    return " ".join([idea.get("title") or "", premise(idea), idea.get("topic") or ""])


def rows(db, kind: str = "short", min_per_creator: int = 8) -> list[dict]:
    """Every scored video of a watched creator: its creator, title and whether it beat the usual."""
    out = [{"key": r["key"], "creator": r["creator"], "title": r["title"] or "", "x": r["x"], "hit": r["x"] >= outliers.OUTLIER,
            "views": r["views"], "id": r["id"], "platform": r["platform"], "handle": r["handle"], "name": r["name"]}
           for r in db.execute("SELECT v.key, v.creator, v.title, v.x, v.views, v.id, v.platform, c.handle, c.name FROM videos v "
                               "JOIN creators c ON c.key=v.creator WHERE (c.status='watched' OR c.pinned=1) AND v.x IS NOT NULL AND v.kind=?", (kind,))]
    per = defaultdict(int)
    for r in out:
        per[r["creator"]] += 1
    return [r for r in out if per[r["creator"]] >= min_per_creator]


def fit(data: list[dict]) -> dict:
    """Weights: for each word, the odds of an outlier with it against without it, pooled inside creators
    (Mantel-Haenszel), as a log, shrunk by how many videos carry it."""
    by_creator: dict[str, list[dict]] = defaultdict(list)
    for r in data:
        by_creator[r["creator"]].append(r)
    tot = {c: (sum(r["hit"] for r in rs), len(rs)) for c, rs in by_creator.items()}
    with_: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))     # word -> creator -> [hits with, videos with]
    for r in data:
        for f in r.get("feats") or feats(r["title"]):
            cell = with_[f][r["creator"]]
            cell[0] += r["hit"]
            cell[1] += 1
    weights = {}
    for f, per in with_.items():
        n = sum(c[1] for c in per.values())
        if n < MIN_VIDEOS or len(per) < MIN_CREATORS:
            continue
        num = den = 0.0
        for c, (a, m) in per.items():
            hits, size = tot[c]
            b, c_ = m - a, hits - a                      # with & ordinary, without & outlier
            d = size - m - c_
            num += a * d / size
            den += b * c_ / size
        w = math.log((num + 0.5) / (den + 0.5)) * n / (n + SHRINK)
        if abs(w) >= 0.05:
            weights[f] = round(max(-CAP, min(CAP, w)), 3)
    return {"weights": weights, "videos": len(data), "outliers": sum(r["hit"] for r in data), "creators": len(by_creator)}


def raw(model: dict, fs: set[str]) -> float:
    w = model["weights"]
    return sum(w[f] for f in fs if f in w)


def _auc(pairs: list[tuple[float, bool]]) -> tuple[float, int] | None:
    pos = [s for s, h in pairs if h]
    neg = [s for s, h in pairs if not h]
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg)), len(pos) * len(neg)


def validate(data: list[dict], folds: int = FOLDS, seed: int = 7) -> dict:
    """The test that matters: fit on some creators, score the others' videos, and see whether a higher score
    really went with more outliers inside each unseen creator."""
    creators = sorted({r["creator"] for r in data})
    random.Random(seed).shuffle(creators)
    fold = {c: k % folds for k, c in enumerate(creators)}
    scored = []
    for k in range(min(folds, len(creators))):
        model = fit([r for r in data if fold[r["creator"]] != k])
        scored += [(r["creator"], raw(model, r["feats"]), r["hit"]) for r in data if fold[r["creator"]] == k]
    per: dict[str, list[tuple[float, bool]]] = defaultdict(list)
    for c, s, h in scored:
        per[c].append((s, h))
    num = den = 0.0
    for pairs in per.values():
        a = _auc(pairs)
        if a:
            num += a[0] * a[1]
            den += a[1]
    ordered = sorted(scored, key=lambda t: t[1])
    n = len(ordered)
    bands = []
    for q in range(5):
        part = ordered[q * n // 5:(q + 1) * n // 5]
        if part:
            bands.append({"upto": part[-1][1], "videos": len(part), "rate": round(sum(h for _, _, h in part) / len(part), 4)})
    base = sum(h for _, _, h in scored) / n if n else 0
    return {"auc": round(num / den, 3) if den else None, "base": round(base, 4), "bands": bands, "videos": n, "creators": len(per)}


def train(db, today: dt.date | None = None) -> dict:
    data = rows(db)
    for r in data:
        r["feats"] = feats(r["title"])
    model = fit(data)
    model["test"] = validate(data) if len({r["creator"] for r in data}) >= FOLDS else {"auc": None, "base": 0, "bands": [], "videos": 0, "creators": 0}
    model["trained"] = (today or dt.date.today()).isoformat()
    return model


def path(base: str | Path = ".") -> Path:
    return outliers.root(base) / FILE


def save(base: str | Path, model: dict) -> Path:
    p = path(base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(model, indent=1, sort_keys=True), encoding="utf-8")
    return p


def load(base: str | Path = ".") -> dict | None:
    try:
        return json.loads(path(base).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def skilled(model: dict | None) -> bool:
    return bool(model) and ((model.get("test") or {}).get("auc") or 0) >= SKILL


def score(model: dict | None, text: str) -> dict:
    """An idea against the model. `times` is how the outlier rate of test videos that scored like this compares
    with the rate of all test videos; it is None when the model has not shown skill on unseen creators."""
    if not model:
        return {"state": "no model", "times": None, "known": [], "raw": 0.0}
    fs = feats(text)
    known = sorted(((f, model["weights"][f]) for f in fs if f in model["weights"]), key=lambda kv: -abs(kv[1]))
    s = sum(w for _, w in known)
    test = model.get("test") or {}
    out = {"raw": round(s, 3), "known": known[:6], "auc": test.get("auc"), "videos": model["videos"], "creators": model["creators"], "times": None}
    if not skilled(model):
        return {**out, "state": "no skill"}
    if not known:
        return {**out, "state": "no known words"}
    band = next((b for b in test["bands"] if s <= b["upto"]), test["bands"][-1])
    return {**out, "state": "scored", "times": round(band["rate"] / test["base"], 2) if test["base"] else None,
            "band": test["bands"].index(band) + 1, "rate": band["rate"], "base": test["base"]}


def near(data: list[dict], text: str, top: int = NEAR) -> list[dict]:
    """The scanned videos closest to the idea by its rarer words, outliers and ordinary alike."""
    want = feats(text)
    if not want:
        return []
    seen: dict[str, int] = defaultdict(int)
    hits = []
    for r in data:
        shared = (r.get("feats") or feats(r["title"])) & want
        if shared:
            hits.append((r, shared))
            for f in shared:
                seen[f] += 1
    n = len(data)
    weight = {f: math.log(1 + n / c) * (2 if " " in f else 1) for f, c in seen.items()}
    floor = math.log(1 + n / max(1, n // 50))           # one word that a fiftieth of all videos carry is not a match
    scored = [(sum(weight[f] for f in shared), r) for r, shared in hits]
    scored = [(s, r) for s, r in scored if s > floor]
    scored.sort(key=lambda t: -t[0])
    return [dict(r, match=round(s, 2)) for s, r in scored[:top]]


def backtest(data: list[dict], text: str) -> dict:
    """What happened to the videos closest to this idea: how many beat their creator's usual, against the rate
    of all videos, with a 90% range on the ratio."""
    close = near(data, text)
    base = sum(r["hit"] for r in data) / len(data) if data else 0
    if len(close) < MIN_NEAR or not base:
        return {"state": "too few", "videos": len(close), "base": round(base, 4), "times": None, "top": []}
    hit = sum(r["hit"] for r in close)
    p = (hit + 0.5) / (len(close) + 1)
    se = math.sqrt((1 - p) / (p * (len(close) + 1)))
    times = p / base
    tops = sorted(close, key=lambda r: -r["x"])[:3]
    return {"state": "tested", "videos": len(close), "outliers": hit, "creators": len({r["creator"] for r in close}), "base": round(base, 4),
            "times": round(times, 2), "low": round(times * math.exp(-Z90 * se), 2), "high": round(times * math.exp(Z90 * se), 2),
            "median_x": round(sorted(r["x"] for r in close)[len(close) // 2], 2),
            "top": [{"title": r["title"], "x": r["x"], "views": r["views"], "channel": r["name"] or r["handle"],
                     "url": outliers._url(r["platform"], r["id"], True, r["handle"] or "")} for r in tops]}


def verdict(s: dict, b: dict | None = None) -> dict:
    """One line for a list: the backtest where there is one, else the model, else why there is no number."""
    if b and b["state"] == "tested":
        lean = "above" if b["low"] > 1 else "below" if b["high"] < 1 else "even"
        return {"times": b["times"], "lean": lean, "from": "backtest",
                "text": f"{b['times']:g}x" + ("" if lean != "even" else " (not clear)")}
    if s["state"] == "scored":
        return {"times": s["times"], "lean": "above" if s["times"] > 1.15 else "below" if s["times"] < 0.87 else "even", "from": "model", "text": f"{s['times']:g}x"}
    why = {"no model": "no model yet", "no skill": "model not proven", "no known words": "nothing like it yet"}[s["state"]]
    return {"times": None, "lean": "none", "from": "", "text": why}


def read(base: str | Path, idea: dict, data: list[dict] | None = None, model: dict | None = None) -> dict:
    """Both readings for one idea. `data` are the scanned videos (None skips the backtest, for long lists)."""
    text = idea_text(idea)
    s = score(model if model is not None else load(base), text)
    b = backtest(data, text) if data is not None else None
    return {"model": s, "backtest": b, "verdict": verdict(s, b)}


def videos(base: str | Path = ".") -> list[dict] | None:
    """Every scored video on this computer with its words ready, or None where there is no creator database."""
    db = inspiration._db(outliers.root(base))
    if db is None:
        return None
    try:
        data = rows(db)
    except Exception:           # an older database: no backtest, the page still opens
        return None
    finally:
        db.close()
    for r in data:
        r["feats"] = feats(r["title"])
    return data


def board(base: str | Path = ".", ids: list[str] | None = None) -> dict[str, dict]:
    """Verdicts for many ideas at once (the calendar and Next up): one read of the database for all of them."""
    plan = content.Plan(base)
    model, data = load(base), videos(base)
    out = {}
    for i in plan.ideas:
        if ids is not None and i["id"] not in ids:
            continue
        kept = i.get("backtest") or {}
        if kept.get("lift") is not None:        # a reading stored on the idea by `idea-backtest --write` is the idea's number
            lean = "even" if not kept.get("solid") else "above" if kept["lift"] > 1 else "below"
            out[i["id"]] = {"times": kept["lift"], "lean": lean, "from": "backtest", "text": f"{kept['lift']:g}x" + ("" if kept.get("solid") else " (thin)")}
        else:
            out[i["id"]] = read(base, i, data, model)["verdict"]
    return out


def model_text(m: dict) -> str:
    t = m.get("test") or {}
    out = [f"Trained {m['trained']} on {m['videos']:,} videos ({m['outliers']:,} outliers) from {m['creators']} creators; {len(m['weights'])} words and pairs carry weight."]
    if t.get("auc") is None:
        out.append(f"Not tested: it needs {FOLDS} creators with scanned videos.")
    else:
        out.append(f"On creators it never saw: {t['auc']:.3f} (0.5 is a coin, 1 is perfect), {t['videos']:,} videos, {t['creators']} creators. "
                   + ("That is enough to act on." if skilled(m) else f"Under {SKILL}, so ideas get no number from the model yet."))
        out += [f"  score fifth {k + 1}: {b['rate']:.1%} outliers ({b['videos']} videos)" for k, b in enumerate(t["bands"])]
    top = sorted(m["weights"].items(), key=lambda kv: -kv[1])
    out.append("Leans up: " + ", ".join(f"{k} ({v:+.2f})" for k, v in top[:12]))
    out.append("Leans down: " + ", ".join(f"{k} ({v:+.2f})" for k, v in top[::-1][:12]))
    return "\n".join(out)


def read_text(idea: dict, r: dict) -> str:
    s, b = r["model"], r["backtest"]
    out = [f"{idea['id']}  {idea['title']}", f"  virality: {r['verdict']['text']}" + (f" ({r['verdict']['from']})" if r["verdict"]["from"] else "")]
    if b and b["state"] == "tested":
        out.append(f"  backtest: {b['outliers']} of the {b['videos']} closest videos beat their creator's usual ({b['times']:g}x the usual rate of "
                   f"{b['base']:.0%}, range {b['low']:g} to {b['high']:g}; {b['creators']} creators; middle video {b['median_x']:g}x)")
        out += [f"    {t['x']:.1f}x  {t['channel']}: {t['title'][:70]}  {t['url']}" for t in b["top"]]
    elif b:
        out.append(f"  backtest: only {b['videos']} close videos, under the {MIN_NEAR} it needs")
    if s["state"] == "scored":
        out.append(f"  model: test videos that scored like this were outliers {s['rate']:.0%} of the time against {s['base']:.0%} ({s['times']:g}x); "
                   f"held-out skill {s['auc']:.2f}")
    elif s["state"] == "no skill":
        out.append(f"  model: no number, its test on unseen creators came to {s['auc']}" if s.get("auc") else "  model: no number, not tested yet")
    elif s["state"] == "no model":
        out.append("  model: not trained on this computer (`stylebrain idea-model`)")
    if s["known"]:
        out.append("  words it knows: " + ", ".join(f"{k} ({w:+.2f})" for k, w in s["known"]))
    return "\n".join(out)

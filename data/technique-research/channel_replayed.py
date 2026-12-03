"""Within-channel links between YouTube's most-replayed graph and views.

Reads channel_replayed.csv (one row per long video). For each channel, log views
are regressed on log age in days; the residual is the views measure. Each graph
feature is ranked within its channel and correlated with the residual rank;
p values come from shuffling views within each channel.

    uv run python data/technique-research/channel_replayed.py [--as-of 2026-12-03]
"""
import argparse, csv, datetime as dt, math
from pathlib import Path
import numpy as np

FEATURES = ["top_at", "first_bin", "ratio_first", "median_bin", "last5", "ratio_end", "has_chapters", "length_s"]


def rank(x):
    return np.argsort(np.argsort(np.asarray(x, float))).astype(float)


def load(path, as_of):
    by = {}
    for r in csv.DictReader(open(path)):
        for k in ["length_s", "views", "top_at", "first_bin", "median_bin", "last5", "has_chapters"]:
            r[k] = float(r[k])
        days = max(1, (as_of - dt.date.fromisoformat(r["published"])).days)
        r["age"], r["lv"] = math.log(days), math.log(r["views"])
        r["ratio_first"] = r["first_bin"] / r["median_bin"]
        r["ratio_end"] = r["last5"] / r["median_bin"]
        by.setdefault(r["channel"], []).append(r)
    groups = [g for g in by.values() if len(g) >= 10]
    for g in groups:
        b = np.polyfit([r["age"] for r in g], [r["lv"] for r in g], 1)
        res = [r["lv"] - np.polyval(b, r["age"]) for r in g]
        for r, e in zip(g, res):
            r["resid"] = e
    return groups


def pooled(groups, f, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for g in groups:
        xs.append((rank([r[f] for r in g]) + .5) / len(g))
        ys.append((rank([r["resid"] for r in g]) + .5) / len(g))
    x = np.concatenate(xs)
    r0 = np.corrcoef(x, np.concatenate(ys))[0, 1]
    hits = 0
    for _ in range(n):
        yp = np.concatenate([rng.permutation(y) for y in ys])
        hits += abs(np.corrcoef(x, yp)[0, 1]) >= abs(r0)
    per = [float(np.corrcoef(a, b)[0, 1]) for a, b in zip(xs, ys)]
    return r0, hits / n, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(Path(__file__).with_name("channel_replayed.csv")))
    ap.add_argument("--as-of", default="2026-12-03")
    a = ap.parse_args()
    groups = load(a.csv, dt.date.fromisoformat(a.as_of))
    print("videos", sum(map(len, groups)), "channels", [g[0]["channel"] for g in groups])
    for f in FEATURES:
        r0, p, per = pooled(groups, f)
        pos = sum(v > 0 for v in per)
        print(f"{f:13s} {r0:+.2f}  p={p:.3f}  positive in {pos}/{len(per)}  " + " ".join(f"{v:+.2f}" for v in per))


if __name__ == "__main__":
    main()

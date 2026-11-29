"""Train and test the bodybuilding pose classifier (a random forest) (`src/stylebrain/data/pose_model.json`).

    uv run --with scikit-learn python data/pose-research/train_poses.py TRACKS_FOLDER \
        --labels LABELS.txt [LABELS2.txt ...] --requests REQUESTS.json [REQUESTS2.json ...] [--calls] [--save]

TRACKS_FOLDER is what `export_tracks.py` made (posing/*.npz joint numbers, index.json, and the posing
videos' .vtt captions copied into posing/). Labels:

- hand labels (`pose_labels.py`): `CLIP NUMBER POSE` lines, NUMBER counting the frames of that clip in the
  requests file. These are the truth: every accuracy below is measured on them only.
- `--calls` also trains (never tests) on the frames just after a judge calls a pose in the captions, a weak
  label: the athlete may still be moving into it, or the speaker may only be talking about it.

Accuracy is measured by leaving out whole channels (five folds, grouped by channel), so every number is for
people and cameras the model never saw. scikit-learn is only needed here; the saved model runs on numpy.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from stylebrain import bodypose as B
from stylebrain import posing as P

DROP = {"unclear"}


def args(argv):
    out, key = defaultdict(list), None
    for a in argv[1:]:
        if a.startswith("--"):
            key = a[2:]
            out[key]
        else:
            out[key].append(a)
    return argv[0], out


def hand_rows(tracks_dir: Path, labels: list[str], requests: list[str], tracks: dict):
    req = {}
    for r in requests:
        req.update(json.loads(Path(r).read_text()))
    rows = []
    for f in labels:
        for line in Path(f).read_text().splitlines():
            parts = line.split()
            if len(parts) != 3 or parts[2] in DROP:
                continue
            vid, num, lab = parts[0], int(parts[1]), parts[2]
            if vid not in tracks or vid not in req or not 1 <= num <= len(req[vid]):
                continue
            tr = tracks[vid]
            t = np.asarray(tr.times)
            i = int(np.argmin(np.abs(t - req[vid][num - 1]["t"])))
            # The labelled frame and its neighbours (a held pose looks the same a fifth of a second either side).
            for k in (i - 1, i, i + 1):
                if 0 <= k < len(t) and tr.image[k] is not None and tr.world[k] is not None:
                    rows.append((vid, lab, P.features(tr.image[k], tr.world[k]), k == i))
    return rows


def call_rows(tracks_dir: Path, tracks: dict):
    rows = []
    for vid, tr in tracks.items():
        vtts = sorted((tracks_dir / "posing").glob(vid + "*.vtt"))
        if not vtts:
            continue
        said = P.calls(vtts[0].read_text(errors="ignore"))
        t = np.asarray(tr.times)
        move = P.motion(tr)
        for k, (at, pose) in enumerate(said):
            nxt = said[k + 1][0] if k + 1 < len(said) else t[-1]
            for i in np.flatnonzero((t >= at + 2.0) & (t <= min(at + 8.0, nxt - 0.5))):
                if tr.image[i] is not None and np.nan_to_num(move[i], nan=9) < P.STILL:
                    rows.append((vid, pose, P.features(tr.image[i], tr.world[i]), False))
    return rows


def fit(X, y, seed=0):
    from sklearn.ensemble import RandomForestClassifier
    mean, scale = X.mean(axis=0), X.std(axis=0) + 1e-6
    # A forest of 60 trees: 68% on unseen channels with 1,484 frames, against 61% for a small network.
    clf = RandomForestClassifier(60, min_samples_leaf=5, max_depth=12, random_state=seed, n_jobs=-1)
    # Balance the poses: repeat the rarer ones so a common pose does not drown them out.
    counts = Counter(y)
    top = max(counts.values())
    idx = np.concatenate([np.repeat(np.flatnonzero(y == c), max(1, round(top / counts[c] / 2))) for c in counts])
    clf.fit((X[idx] - mean) / scale, y[idx])
    return clf, mean, scale


def export(clf, mean, scale, about) -> dict:
    out = {"labels": [str(c) for c in clf.classes_], "mean": mean.round(6).tolist(), "scale": scale.round(6).tolist(),
           "about": about}
    if hasattr(clf, "estimators_"):
        trees = []
        for e in clf.estimators_:
            t = e.tree_
            v = t.value[:, 0, :]
            v = v / np.maximum(v.sum(axis=1, keepdims=True), 1e-12)
            leaf = t.children_left < 0
            trees.append({"feature": np.where(leaf, -1, t.feature).tolist(), "threshold": t.threshold.round(5).tolist(),
                          "left": t.children_left.tolist(), "right": t.children_right.tolist(),
                          "value": [[[int(k), round(float(r[k]), 3)] for k in np.flatnonzero(r > 0.0005)] if leaf[i] else []
                                    for i, r in enumerate(v)]})
        out["trees"] = trees
    else:
        out["layers"] = [[w.round(6).tolist(), b.round(6).tolist()] for w, b in zip(clf.coefs_, clf.intercepts_)]
    return out


def main(argv):
    folder, opt = args(argv)
    folder = Path(folder)
    index = {e["id"]: e for e in json.loads((folder / "index.json").read_text())}
    tracks = {p.stem: B.from_npz(p) for p in sorted((folder / "posing").glob("*.npz"))}
    hand = hand_rows(folder, opt["labels"], opt["requests"], tracks)
    weak = call_rows(folder, tracks) if "calls" in opt else []
    channel = {v: (index.get(v, {}).get("channel") or v) for v in tracks}
    print(f"hand-labelled frames: {sum(1 for r in hand if r[3])} "
          f"({dict(Counter(r[1] for r in hand if r[3]))}); weak caption frames: {len(weak)}")
    groups = sorted({channel[r[0]] for r in hand})
    rng = np.random.default_rng(3)
    rng.shuffle(groups)
    folds = [set(groups[k::5]) for k in range(5)]
    right, total, mix = Counter(), Counter(), Counter()
    for held in folds:
        train = [r for r in hand + weak if channel[r[0]] not in held]
        test = [r for r in hand if channel[r[0]] in held and r[3]]
        if not test or len({r[1] for r in train}) < 2:
            continue
        clf, mean, scale = fit(np.array([r[2] for r in train]), np.array([r[1] for r in train]))
        model = P.Model(export(clf, mean, scale, {}))
        pred = [model.labels[k] for k in model.probabilities(np.array([r[2] for r in test])).argmax(axis=1)]
        for r, p in zip(test, pred):
            total[r[1]] += 1
            right[r[1]] += r[1] == p
            if r[1] != p:
                mix[(r[1], p)] += 1
    acc = sum(right.values()) / max(1, sum(total.values()))
    poses = [k for k in total if k != "other"]
    pose_acc = sum(right[k] for k in poses) / max(1, sum(total[k] for k in poses))
    print(f"held-out (channels never trained on, 5 folds): {acc:.1%} of {sum(total.values())} frames right; "
          f"{pose_acc:.1%} of the {sum(total[k] for k in poses)} frames that hold a named pose")
    for k in sorted(total):
        print(f"  {k:<22} {right[k]:>4}/{total[k]:<4} {right[k] / total[k]:.0%}")
    print("most common mix-ups:", [(a, b, n) for (a, b), n in mix.most_common(10)])
    if "save" in opt:
        rows = hand + weak
        clf, mean, scale = fit(np.array([r[2] for r in rows]), np.array([r[1] for r in rows]))
        about = {"hand_frames": sum(1 for r in hand if r[3]), "weak_frames": len(weak), "channels": len(groups),
                 "held_out_accuracy": round(acc, 3), "held_out_pose_accuracy": round(pose_acc, 3),
                 "per_pose": {k: [int(right[k]), int(total[k])] for k in sorted(total)}}
        P.MODEL.parent.mkdir(parents=True, exist_ok=True)
        P.MODEL.write_text(json.dumps(export(clf, mean, scale, about), separators=(",", ":")))
        print(f"saved {P.MODEL}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Train and test the bodybuilding pose classifier (`src/stylebrain/data/pose_model.json`).

    uv run --with scikit-learn python data/pose-research/train_poses.py TRACKS_FOLDER [--save]

TRACKS_FOLDER is what `export_tracks.py` made (posing/*.npz joint numbers, index.json), with the
posing videos' .vtt captions copied into posing/ (or calls.json). Labels come from two places:

- the judges' calls in prejudging captions ("front double biceps" ...): the frames after a call where
  the body is still are that pose, up to the next call or nine seconds;
- `labels.json` beside this script: stretches labelled by hand after looking at frames,
  {"VIDEO_ID": [[start, end, "pose"], ...]}. Hand labels win where the two overlap.

Frames where the body moves fast are `transition`. Whole videos are held out for testing (no frame of a
test video is trained on), so the accuracy printed is what to expect on a clip the model has not seen.
scikit-learn is only needed here; the saved model runs on numpy alone.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from stylebrain import bodypose as B
from stylebrain import posing as P

HERE = Path(__file__).parent
FAST = 1.2          # body movement (torso lengths a second) over this is a transition
EVERY = 1           # every labelled frame (posing is read at 2.5 to 5 frames a second)


def tracks(folder: Path) -> dict[str, B.Track]:
    return {p.stem: B.from_npz(p) for p in sorted((folder / "posing").glob("*.npz"))}


def call_labels(folder: Path, vid: str, length: float) -> list[tuple[float, float, str]]:
    vtts = sorted((folder / "posing").glob(vid + "*.vtt"))
    if vtts:
        said = P.calls(vtts[0].read_text(errors="ignore"))
    elif (folder / "calls.json").exists():
        said = [tuple(x) for x in json.loads((folder / "calls.json").read_text()).get(vid, [])]
    else:
        return []
    out = []
    for k, (at, pose) in enumerate(said):
        nxt = said[k + 1][0] if k + 1 < len(said) else length
        a, b = at + 1.5, min(at + 9.0, nxt - 0.3)
        if b - a >= 1.0:
            out.append((a, b, pose))
    return out


def frames_for(track: B.Track, spans, hand: bool):
    t = np.asarray(track.times)
    move = P.motion(track)
    X, y, w = [], [], []
    for a, b, pose in spans:
        for i in np.flatnonzero((t >= a) & (t <= b))[::EVERY]:
            if track.image[i] is None:
                continue
            m = move[i]
            if np.isnan(m) or m > P.STILL * (2.0 if hand else 1.0):
                continue
            X.append(P.features(track.image[i], track.world[i]))
            y.append(pose)
            w.append(1.0)
    # Transitions: fast-moving frames anywhere in the clip.
    for i in np.flatnonzero(np.nan_to_num(move) > FAST)[::EVERY * 2]:
        if track.image[i] is not None:
            X.append(P.features(track.image[i], track.world[i]))
            y.append("transition")
            w.append(0.5)
    return X, y, w


def build(folder: Path):
    hand = json.loads((HERE / "labels.json").read_text()) if (HERE / "labels.json").exists() else {}
    index = {e["id"]: e for e in json.loads((folder / "index.json").read_text())}
    data = {}
    for vid, tr in tracks(folder).items():
        length = tr.times[-1] if tr.times else 0
        spans = [tuple(s) for s in hand.get(vid, [])]
        from_calls = [s for s in call_labels(folder, vid, length)
                      if not any(s[0] < h[1] and s[1] > h[0] for h in spans)]
        if not spans and not from_calls:
            continue
        X1, y1, _ = frames_for(tr, spans, True)
        X2, y2, _ = frames_for(tr, from_calls, False)
        X, y = X1 + X2, y1 + y2
        if y:
            data[vid] = (np.array(X), np.array(y), index.get(vid, {}).get("channel") or vid)
    return data


def split(data, share=0.3, seed=7):
    """Hold out whole channels, so the test videos come from people the model has not seen."""
    channels = sorted({c for _, _, c in data.values()})
    random.Random(seed).shuffle(channels)
    held = set(channels[: max(1, round(len(channels) * share))])
    train = [v for v, (_, _, c) in data.items() if c not in held]
    test = [v for v, (_, _, c) in data.items() if c in held]
    return train, test


def fit(X, y, seed=0):
    from sklearn.neural_network import MLPClassifier
    mean, scale = X.mean(axis=0), X.std(axis=0) + 1e-6
    clf = MLPClassifier(hidden_layer_sizes=(64, 32), alpha=1e-3, max_iter=600, random_state=seed,
                        early_stopping=True, validation_fraction=0.15)
    clf.fit((X - mean) / scale, y)
    return clf, mean, scale


def export(clf, mean, scale, about) -> dict:
    return {"labels": [str(c) for c in clf.classes_], "mean": mean.round(6).tolist(), "scale": scale.round(6).tolist(),
            "layers": [[w.round(6).tolist(), b.round(6).tolist()] for w, b in zip(clf.coefs_, clf.intercepts_)],
            "about": about}


def report(model: P.Model, data, vids) -> tuple[float, dict, Counter]:
    right, total = Counter(), Counter()
    confusion = Counter()
    for v in vids:
        X, y, _ = data[v]
        pred = [model.labels[k] for k in model.probabilities(X).argmax(axis=1)]
        for a, b in zip(y, pred):
            total[a] += 1
            right[a] += a == b
            if a != b:
                confusion[(a, b)] += 1
    acc = sum(right.values()) / max(1, sum(total.values()))
    per = {k: (right[k], total[k]) for k in sorted(total)}
    return acc, per, confusion


def main(argv):
    folder = Path(argv[0])
    data = build(folder)
    counts = Counter(l for _, y, _ in data.values() for l in y)
    print(f"{len(data)} labelled videos; frames per pose: {dict(counts)}")
    train, test = split(data)
    Xtr = np.concatenate([data[v][0] for v in train])
    ytr = np.concatenate([data[v][1] for v in train])
    clf, mean, scale = fit(Xtr, ytr)
    model = P.Model(export(clf, mean, scale, {}))
    acc, per, conf = report(model, data, test)
    print(f"held-out frames ({len(test)} videos from channels never trained on): {acc:.1%} right")
    for k, (r, n) in per.items():
        print(f"  {k:<22} {r:>4}/{n:<4} {r / n:.0%}")
    print("most common mix-ups:", conf.most_common(8))
    if "--save" in argv:
        # The saved model is trained on everything; the accuracy above is from the held-out run.
        X = np.concatenate([d[0] for d in data.values()])
        y = np.concatenate([d[1] for d in data.values()])
        clf, mean, scale = fit(X, y)
        about = {"videos": len(data), "frames": int(len(y)), "held_out_accuracy": round(acc, 3),
                 "held_out_videos": len(test), "per_pose": {k: [int(r), int(n)] for k, (r, n) in per.items()}}
        P.MODEL.parent.mkdir(parents=True, exist_ok=True)
        P.MODEL.write_text(json.dumps(export(clf, mean, scale, about)))
        print(f"saved {P.MODEL}")


if __name__ == "__main__":
    main(sys.argv[1:])

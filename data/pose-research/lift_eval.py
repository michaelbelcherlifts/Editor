"""Measure the body-based lift reader on the downloaded lift clips.

    uv run python data/pose-research/lift_eval.py predict TRACKS_FOLDER OUT.json
    uv run python data/pose-research/lift_eval.py sheets OUT.json FOOTAGE_FOLDER SHEETS_FOLDER
    uv run python data/pose-research/lift_eval.py score OUT.json TRUTH.json

`predict` reads the joint numbers (export_tracks.py) and writes what the reader finds in each clip.
`sheets` (on the computer that has the footage) saves, for each clip, the frames at each rep's start,
far point and end, to be checked by eye. `score` compares with the truth written after checking:
{"ID": {"lift": "squat", "reps": 3, "whole": true, "note": ""}, ...} where `whole` says every found rep
starts and ends at the hold (none cut inside a rep).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from stylebrain import bodypose as B
from stylebrain import lifts
from stylebrain.reps import Rep, sheet

GROUP = {"squat": "squat", "deadlift": "deadlift", "sumo": "sumo", "bench": "bench"}


def predict(tracks: str, out: str) -> None:
    tracks = Path(tracks)
    index = {e["id"]: e for e in json.loads((tracks / "index.json").read_text())}
    res = {}
    for p in sorted((tracks / "lifts").glob("*.npz")):
        e = index.get(p.stem, {})
        r = lifts.read_lift(B.from_npz(p))
        res[p.stem] = {"searched": e.get("group"), "title": e.get("title"), "lift": r["lift"],
                       "reps": r["reps"], "idle": r["idle"], "trim": r["trim"], "seen": r.get("seen"),
                       "note": r.get("note", ""), "told_from": r.get("told_from")}
    Path(out).write_text(json.dumps(res, indent=1))
    agree = Counter((v["searched"], v["lift"]) for v in res.values())
    print(f"{len(res)} clips. searched-for lift vs lift read (the search is only a rough truth):")
    for (s, l), n in sorted(agree.items(), key=lambda x: (str(x[0][0]), -x[1])):
        print(f"  searched {s!s:<9} read {l or '(none)':<9} {n}")


def sheets(pred: str, footage: str, folder: str) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for vid, v in json.loads(Path(pred).read_text()).items():
        reps = [Rep(**r) for r in v["reps"]]
        src = Path(footage) / "lifts" / f"{vid}.mp4"
        if reps and src.exists():
            sheet(str(src), reps, folder / f"{vid}.jpg")
            print(f"{vid}: {v['lift']} {len(reps)} reps -> {folder / (vid + '.jpg')}")
        else:
            print(f"{vid}: {v['lift'] or 'no lift'}, no reps found")


def score(pred: str, truth: str) -> None:
    pred, truth = json.loads(Path(pred).read_text()), json.loads(Path(truth).read_text())
    n = lift_ok = count_ok = near = committed = committed_ok = none = none_ok = 0
    for vid, t in truth.items():
        if vid not in pred:
            continue
        p = pred[vid]
        k = len(p["reps"])
        if t.get("lift") in (None, "", "none"):
            none += 1
            none_ok += k == 0 or "UNSURE" in p.get("note", "")
            continue
        n += 1
        lift_ok += p["lift"] == t["lift"]
        committed += bool(p["lift"])
        committed_ok += bool(p["lift"]) and p["lift"] == t["lift"]
        count_ok += p["lift"] == t["lift"] and k == t.get("reps", -1)
        near += p["lift"] == t["lift"] and abs(k - t.get("reps", -99)) <= 1
    print(f"{n} clips of one lifter: lift right {lift_ok}/{n} (right in {committed_ok} of the {committed} where it named a "
          f"lift), lift and exact rep count {count_ok}/{n}, lift and count within one {near}/{n}; "
          f"{none_ok}/{none} clips that are not one set gave no reps or were marked unsure")


if __name__ == "__main__":
    {"predict": predict, "sheets": sheets, "score": score}[sys.argv[1]](*sys.argv[2:])

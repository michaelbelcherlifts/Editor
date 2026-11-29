"""Hand labels for the pose recognizer: pick frames to label, and make sheets to label them from.

    uv run python data/pose-research/pose_labels.py pick TRACKS_FOLDER REQUESTS.json [PER_CLIP]
    uv run python data/pose-research/pose_labels.py sheets REQUESTS.json FOOTAGE_FOLDER SHEETS_FOLDER

`pick` chooses moments where the followed person is still (holding something), spread through each clip,
plus moments just after a judge calls a pose, and saves the person's box at each. `sheets` (on the computer
with the footage) saves sheets of twelve numbered frames with that person boxed in red, to be labelled by
eye. Labels go in a text file, one line per frame: `CLIP_ID NUMBER POSE` with POSE one of the keys in
`stylebrain.posing.POSES` (without `transition`), or `other` (standing, walking, talking, a pose not in the
list) or `unclear` (the boxed person is hidden, too small, or the box is not on one person).
"""

from __future__ import annotations

import json
import zlib
import subprocess
import sys
from pathlib import Path

import numpy as np

from stylebrain import bodypose as B
from stylebrain import posing as P

GAP = 5.0


def pick(tracks: str, out: str, per_clip: str = "20") -> None:
    tracks, per_clip = Path(tracks), int(per_clip)
    req = {}
    for f in sorted((tracks / "posing").glob("*.npz")):
        tr = B.from_npz(f)
        t = np.asarray(tr.times)
        move = np.convolve(np.nan_to_num(P.motion(tr), nan=9.0), np.ones(3) / 3, mode="same")
        still = [i for i in np.argsort(move) if move[i] < 0.5 and tr.image[i] is not None]
        vtt = sorted((tracks / "posing").glob(f.stem + "*.vtt"))
        called = [a + 3.0 for a, _ in P.calls(vtt[0].read_text(errors="ignore"))] if vtt else []
        chosen: list[int] = []
        for when in called:
            i = int(np.argmin(np.abs(t - when)))
            if tr.image[i] is not None and all(abs(t[i] - t[j]) >= 2.0 for j in chosen):
                chosen.append(i)
        order = np.random.default_rng(zlib.crc32(f.stem.encode())).permutation(len(still))
        for i in [still[k] for k in order]:
            if len(chosen) >= per_clip + len(called) // 2:
                break
            if all(abs(t[i] - t[j]) >= GAP for j in chosen):
                chosen.append(i)
        items = []
        for i in sorted(chosen):
            p = tr.image[i]
            seen = p[:, 3] > 0.3
            xs, ys = p[seen, 0], p[seen, 1]
            if len(xs) < 5:
                continue
            pad = 0.03
            items.append({"t": round(float(t[i]), 2), "box": [round(float(max(0, xs.min() - pad)), 3), round(float(max(0, ys.min() - pad)), 3),
                                                       round(float(min(1, xs.max() + pad)), 3), round(float(min(1, ys.max() + pad)), 3)]})
        if items:
            req[f.stem] = items
    Path(out).write_text(json.dumps(req, indent=0))
    print(f"{sum(len(v) for v in req.values())} frames in {len(req)} clips")


def sheets(requests: str, footage: str, folder: str) -> None:
    req = json.loads(Path(requests).read_text())
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for vid, items in req.items():
        src = next(iter(sorted((Path(footage) / "posing").glob(vid + ".mp4"))), None)
        if src is None:
            print(f"{vid}: video not found")
            continue
        for s in range(0, len(items), 12):
            part = items[s:s + 12]
            cmd, graph = ["ffmpeg", "-v", "error", "-y"], []
            # Windows ffmpeg has no default font for drawtext: name one.
            font = ":fontfile='C\\:/Windows/Fonts/arial.ttf'" if sys.platform == "win32" else ""
            for k, it in enumerate(part):
                x0, y0, x1, y1 = it["box"]
                cmd += ["-ss", f"{it['t']:.2f}", "-i", str(src)]
                graph.append(f"[{k}:v]trim=end_frame=1,scale=360:-2,setsar=1,"
                             f"drawbox=x=iw*{x0}:y=ih*{y0}:w=iw*{x1 - x0}:h=ih*{y1 - y0}:color=red:t=3,"
                             f"drawtext=text='{s + k + 1}  {it['t']:.1f}s':fontcolor=white:fontsize=20:box=1:boxcolor=black@0.7:x=4:y=4{font}[f{k}]")
            n = len(part)
            cols = min(4, n)
            layout = "|".join(f"{'+'.join(['w0'] * (i % cols)) or '0'}_{'+'.join(['h0'] * (i // cols)) or '0'}" for i in range(n))
            tail = (f";{''.join(f'[f{i}]' for i in range(n))}xstack=inputs={n}:layout={layout}:fill=black[o]" if n > 1
                    else "")
            g = ";".join(graph) + tail
            if n == 1:
                g = g.replace("[f0]", "[o]")
            out = folder / f"{vid}-{s // 12 + 1}.jpg"
            subprocess.run(cmd + ["-filter_complex", g, "-map", "[o]", "-frames:v", "1", str(out)], check=True)
            print(out)


if __name__ == "__main__":
    {"pick": pick, "sheets": sheets}[sys.argv[1]](*sys.argv[2:])

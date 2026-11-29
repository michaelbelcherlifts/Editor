"""Read the body joints of every downloaded test clip and save only the numbers (no pictures).

    uv run python data/pose-research/export_tracks.py FOOTAGE_FOLDER OUT_FOLDER [POSING_FRAMES_A_SECOND]

FOOTAGE_FOLDER is what collect.py made. OUT_FOLDER gets one `ID.npz` per clip (times, the 33 joints in
the picture with visibility, the 33 joints in 3D, frame size) and a copy of index.json and the posing
captions' pose calls (`calls.json`), so the footage itself never has to leave the computer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from stylebrain import bodypose as B
from stylebrain import posing as P


def pack(track: B.Track, path: Path) -> None:
    n = len(track.times)
    img = np.full((n, B.COUNT, 4), np.nan, np.float16)
    wor = np.full((n, B.COUNT, 3), np.nan, np.float16)
    for i in range(n):
        if track.image[i] is not None:
            img[i] = track.image[i]
            wor[i] = track.world[i]
    np.savez_compressed(path, times=np.asarray(track.times, np.float32), image=img, world=wor,
                        size=np.array([track.width, track.height]), per_second=np.float32(track.per_second))


def main(src: str, out: str, posing_rate: str = "5") -> None:
    src, out = Path(src), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    index = json.loads((src / "index.json").read_text())
    (out / "index.json").write_text(json.dumps(index, indent=1))
    calls = {}
    for e in index:
        kind = e["kind"]
        vids = sorted((src / kind).glob(e["id"] + ".mp4")) or sorted((src / kind).glob(e["id"] + ".*[!t]"))
        vids = [v for v in vids if v.suffix in (".mp4", ".webm", ".mkv")]
        target = out / kind / (e["id"] + ".npz")
        if kind == "posing":
            vtt = sorted((src / kind).glob(e["id"] + "*.vtt"))
            if vtt:
                calls[e["id"]] = P.calls(vtt[0].read_text(errors="ignore"))
        if not vids or target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        rate = float(posing_rate) if kind == "posing" else 10.0
        try:
            track = B.read(str(vids[0]), per_second=rate, people=3 if kind == "posing" else 2)
        except Exception as ex:  # noqa: BLE001
            print(f"skip {vids[0].name}: {ex}", flush=True)
            continue
        pack(track, target)
        print(f"{kind}/{e['id']}: {len(track.times)} frames, person seen in {track.found():.0%}", flush=True)
    (out / "calls.json").write_text(json.dumps(calls, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])

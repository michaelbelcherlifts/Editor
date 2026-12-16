"""Does the cut-out flicker? A matte read frame by frame, so nobody has to watch for it.

Michael, before the second height boosters render (6 Dec 2026): "I'm fairly confident that there are going
to be black flickers of me in the video where I cut out because there was glitches last time."

`scan` reads a matte (a grey video, white = him) or any video with an alpha channel, and reports:

- drop     his matte shrinks sharply for a few frames and comes back (a hole, or he vanishes)
- flicker  one frame differs from both its neighbours far more than they differ from each other
- jump     the matte changes shape at once and stays changed, away from a known cut
- empty    no person in the matte for a stretch

Each is a frame range in seconds, ready to become markers. Uses ffmpeg and numpy only.
"""

from __future__ import annotations

import subprocess

from .edl import EditError

WIDTH = 96


def read(video: str, width: int = WIDTH):
    """(fps, frames) where frames is (n, h, w) floats 0..1: the alpha channel if the file has one, else its grey."""
    import numpy as np

    from .media import info
    i = info(video)
    h = max(2, round(i.height * width / i.width / 2) * 2)
    alpha = "a" in i.pix_fmt.replace("gray", "") and i.pix_fmt.startswith(("yuva", "rgba", "bgra", "argb", "abgr", "gbrap", "ya"))
    vf = ("alphaextract," if alpha else "") + f"scale={width}:{h},format=gray"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    n = len(raw) // (width * h)
    if not n:
        raise EditError(f"no frames could be read from {video}")
    return i.fps, np.frombuffer(raw[:n * width * h], np.uint8).reshape(n, h, width).astype(np.float32) / 255


def find(frames, fps: float, cuts: list[float] | None = None, window: int = 15) -> list[dict]:
    """The bad frame ranges in a matte. `cuts` are the seconds where the picture cuts on purpose."""
    import numpy as np
    n = len(frames)
    area = frames.reshape(n, -1).mean(axis=1)
    step = np.zeros(n)
    step[1:] = np.abs(frames[1:] - frames[:-1]).reshape(n - 1, -1).mean(axis=1)
    skip = np.zeros(n)                                   # frame t against t-2: small when t-1 was a one-frame blip
    skip[2:] = np.abs(frames[2:] - frames[:-2]).reshape(n - 2, -1).mean(axis=1)
    cut_frames = {round(c * fps) + d for c in (cuts or []) for d in (-1, 0, 1)}
    usual = np.array([np.median(area[max(0, i - window):i + window + 1]) for i in range(n)])
    calm = np.array([np.median(step[max(0, i - window):i + window + 1]) for i in range(n)])
    marks = [""] * n
    for i in range(n):
        if usual[i] < 0.01 and area[i] < 0.01:
            marks[i] = "empty"
        elif usual[i] >= 0.02 and area[i] < usual[i] * 0.6:
            marks[i] = "drop"
    for i in range(1, n - 1):
        big = step[i] > max(0.012, 4 * calm[i])
        if not big or marks[i] or i in cut_frames or marks[i - 1] in ("drop", "empty"):
            continue
        if step[i + 1] > step[i] * 0.5 and skip[i + 1] < step[i] * 0.5:
            marks[i] = "flicker"                           # frame i is the odd one out; i+1 is back to what i-1 was
        elif skip[i + 1] >= step[i] * 0.5 and skip[i] >= step[i] * 0.5 and step[i] > max(0.03, 8 * calm[i]):
            marks[i] = "jump"
    out, i = [], 0
    while i < n:
        if not marks[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and marks[j + 1] == marks[i]:
            j += 1
        kind = marks[i]
        if kind == "drop" and j - i + 1 > fps * 1.5:
            kind = "smaller"                               # not a glitch: he moved away or sat down
        if kind != "smaller":
            out.append({"start": round(i / fps, 3), "end": round((j + 1) / fps, 3), "frames": [i, j], "kind": kind,
                        "why": {"drop": f"his matte falls to {area[i:j + 1].min() / max(usual[i], 1e-6):.0%} of its usual size",
                                "flicker": "one frame unlike the frames either side of it",
                                "jump": "the matte changes shape at once, away from a cut",
                                "empty": "no person in the matte"}[kind]})
        i = j + 1
    return out


def scan(video: str, cuts: list[float] | None = None) -> list[dict]:
    """The bad stretches of a matte file, each with start, end (seconds), frames, kind and why."""
    fps, frames = read(video)
    return find(frames, fps, cuts)


def text(video: str, found: list[dict], frames: int, fps: float) -> str:
    if not found:
        return f"{video}: all {frames} frames read; no drop-outs, flicker or jumps in the matte."
    lines = [f"{video}: {len(found)} bad stretch(es) in {frames} frames:"]
    lines += [f"  {f['start']:7.2f}-{f['end']:7.2f}s  frames {f['frames'][0]}-{f['frames'][1]}  {f['kind']:8} {f['why']}" for f in found]
    return "\n".join(lines)

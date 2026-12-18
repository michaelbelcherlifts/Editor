"""Time a sprint from a side-on tripod clip by counting frames.

He films alone, so there is no laser gate. The camera does not move; a cone marks the start line and one marks
the finish. The clock starts on his first movement at the start line and stops on the frame the front of his body
reaches the finish line. The answer is good to one frame either way, so shoot at 60 frames a second or more.

`time_run` is the whole method and needs nothing but lists, so it is tested without a video. `column_motion`
reads the clip through ffmpeg, which hands back one small row a frame.
"""

from __future__ import annotations

import subprocess

SAMPLE_W = 480
PIXEL_CHANGE = 22      # grey levels a pixel must change by to count as moving
MIN_PX = 3             # moving pixels a column needs to count
HOLD = 3               # frames the first movement must last, so one flicker does not start the clock
START_ZONE = 0.06      # half width of the start zone, as a share of the frame width


class SprintError(ValueError):
    pass


def _moving(col: list[int], lo: int, hi: int) -> list[int]:
    """Columns between lo and hi that move, keeping only runs of two or more side by side."""
    on = [x for x in range(max(0, lo), min(len(col), hi + 1)) if col[x] >= MIN_PX]
    s = set(on)
    return [x for x in on if x - 1 in s or x + 1 in s]


def time_run(cols: list[list[int]], fps: float, start_x: float, finish_x: float) -> dict:
    """cols[i][x] = moving pixels in column x of frame i. start_x and finish_x are 0..1 across the frame."""
    if not cols or fps <= 0:
        raise SprintError("no frames to time")
    if abs(finish_x - start_x) < 0.2:
        raise SprintError("the start and finish lines are too close together in the frame to time a run")
    w = len(cols[0])
    sx, fx = int(round(start_x * (w - 1))), int(round(finish_x * (w - 1)))
    right = fx > sx
    zone = max(2, int(round(START_ZONE * w)))
    lo, hi = min(sx, fx) - zone, max(sx, fx) + zone

    start = None
    for i in range(len(cols) - HOLD + 1):
        if all(_moving(cols[j], sx - zone, sx + zone) for j in range(i, i + HOLD)):
            start = i
            break
    if start is None:
        raise SprintError("no movement found at the start line; check --start-x against the cone")

    finish = None
    for i in range(start + 1, len(cols)):
        m = _moving(cols[i], lo, hi)
        if not m:
            continue
        lead = max(m) if right else min(m)
        if (lead >= fx) if right else (lead <= fx):
            finish = i
            break
    if finish is None:
        raise SprintError("he never reaches the finish line in this clip; check --finish-x against the cone")
    return {"start_frame": start, "finish_frame": finish, "start_s": round(start / fps, 3),
            "finish_s": round(finish / fps, 3), "seconds": round((finish - start) / fps, 2),
            "plus_minus": round(1.0 / fps, 3), "fps": round(fps, 2),
            "method": "video timed: first movement at the start line to the front of his body at the finish line"}


def column_motion(video: str, start: float = 0.0, end: float | None = None) -> tuple[list[list[int]], float]:
    """Moving pixels per column for every frame from `start` to `end` (seconds), and the clip's frame rate."""
    from .media import info
    i = info(video)
    fps = float(i.fps)
    h = max(2, int(round(SAMPLE_W * i.height / i.width / 2)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}"]
    if end is not None:
        cmd += ["-t", f"{max(0.0, end - start):.3f}"]
    # ffmpeg does the work: change from the frame before, a yes or no per pixel, then each column averaged to one
    # value, so only SAMPLE_W bytes a frame come back and nothing large is held.
    vf = (f"scale={SAMPLE_W}:{h},format=gray,tblend=all_mode=difference,"
          f"lut=y='if(gt(val,{PIXEL_CHANGE}),255,0)',scale={SAMPLE_W}:1:flags=area")
    cmd += ["-i", video, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    dec = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cols = [[0] * SAMPLE_W]          # the first frame has no frame before it
    try:
        while True:
            b = dec.stdout.read(SAMPLE_W)
            if len(b) < SAMPLE_W:
                break
            cols.append([round(v * h / 255) for v in b])
    finally:
        dec.stdout.close()
        dec.wait()
    return cols, fps


def stills(video: str, result: dict, start_x: float, finish_x: float, out_dir: str, offset: float = 0.0) -> list[str]:
    """The start and finish frames with both lines drawn, so a person can check the clock by eye."""
    from pathlib import Path
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    made = []
    lines = (f"drawbox=x=iw*{start_x:.4f}:y=0:w=3:h=ih:color=lime:t=fill,"
             f"drawbox=x=iw*{finish_x:.4f}:y=0:w=3:h=ih:color=red:t=fill")
    for name in ("start", "finish"):
        out = str(Path(out_dir) / f"{name}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{offset + result[name + '_s']:.3f}", "-i", video,
                        "-frames:v", "1", "-vf", lines, out], check=True)
        made.append(out)
    return made


def format_result(r: dict) -> str:
    warn = "" if r["fps"] >= 59 else f"\n  only {r['fps']:g} frames a second: shoot at 60 or more for a time worth quoting"
    return (f"{r['seconds']:.2f} s, give or take {r['plus_minus']:.3f} s ({r['fps']:g} frames a second)\n"
            f"  clock starts at {r['start_s']:.3f} s, stops at {r['finish_s']:.3f} s in the clip\n"
            f"  {r['method']}; label it video timed on screen, never laser{warn}")

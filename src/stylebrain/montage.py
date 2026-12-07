"""Montage builders (Michael's checklist, 7 Dec 2026, and DM reels #09/#21): a rapid-fire montage cut on the beat,
a variable-speed montage, cross-cutting between two scenes, and pattern interrupts every few seconds.

- `rapid-montage CLIPS... --music SONG`: finds the liveliest moment in each clip (most movement between frames),
  cuts a piece of 3 to 5 frames (or a beat's length) there, and lines the pieces up on the song's beats. With
  `--slow N` every Nth piece is a longer slow-motion hold, so it breathes (variable-speed montage).
- `crosscut A B --every 1.5`: alternate between two scenes running at the same time (twin A vs twin B, the lift and
  the crowd), each picking up where its own time has reached, so both stories keep moving.
- `interrupts CLIP --every 3`: a change every 2 to 4 seconds on a talking clip: punch in, back out, a tilt, a reset,
  as hard cuts in framing (the jump-cut zoom), built as one keyed move so it can also be pasted in Fusion.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from .edl import EditError


def liveliness(src: str, per_second: float = 10.0, width: int = 96):
    """How much each moment moves: mean frame difference sampled `per_second`, as [(t, score)]."""
    import numpy as np

    from .media import info
    i = info(src)
    h = int(round(i.height * width / i.width / 2) * 2) or 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps={per_second:g},scale={width}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    size = width * h
    frames = [np.frombuffer(raw[k:k + size], np.uint8).astype(np.int16) for k in range(0, len(raw) - size + 1, size)]
    out = []
    for k in range(1, len(frames)):
        out.append((k / per_second, float(np.abs(frames[k] - frames[k - 1]).mean())))
    return out


def _piece(src: str, start: float, length: float, out: Path, w: int, h: int, fps: float, slow: float = 1.0) -> None:
    from .media import run
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if slow != 1.0:
        vf += f",setpts={1 / slow:g}*PTS,minterpolate=fps={fps:g}:mi_mode=blend"
    vf += f",fps={fps:g}"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length * slow:.3f}", "-i", src, "-an", "-vf", vf,
         "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])


def _concat(parts: list[Path], out: str, music: str | None, music_start: float, length: float) -> None:
    from .bake import _VIDEO_OUT
    from .media import run
    with tempfile.TemporaryDirectory() as tmp:
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst)]
        if music:
            cmd += ["-ss", f"{music_start:.3f}", "-i", music, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
        cmd += _VIDEO_OUT + ["-t", f"{length:.3f}", out]
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        run(cmd)


def build_up_lengths(gaps: list[float]) -> list[float]:
    """Piece lengths for a montage that speeds up into the end, from the gaps between a song's beats: four beats a
    cut over the first quarter, two over the second, one beat a cut until the last 15%, then two cuts a beat.
    Round 106 (docs/techniques/pacing-shape.md): Alex Eubank's "Vision is everything" cuts every 2 to 3 s, then
    every 0.6 s, then every 0.3 s into the last frame, each cut on a sound onset."""
    n, out, i = len(gaps), [], 0
    while i < n:
        p = i / n
        step = 4 if p < 0.25 else 2 if p < 0.5 else 1 if p < 0.85 else 0
        if step:
            take = gaps[i:i + step]
            out.append(sum(take))
            i += len(take)
        else:
            out += [gaps[i] / 2, gaps[i] / 2]
            i += 1
    return out


def rapid_montage(clips: list[str], out: str, music: str | None = None, beats: list[float] | None = None,
                  frames: int = 4, per_beat: int = 1, slow_every: int = 0, slow: float = 2.5, size: str = "1080x1920",
                  fps: float = 30.0, music_start: float = 0.0, count: int | None = None, zoom_out: float = 0.0,
                  build_up: bool = False) -> dict:
    """Short pieces of the clips, each from its liveliest moments, cut on the beats (or `frames` long without a song).
    `per_beat` pieces share each beat; `slow_every` N makes every Nth piece a slow-motion hold of a whole beat.
    `zoom_out` 1.5 runs one smooth zoom from 150% to 100% across all the cuts (miracampschool's zoom-out made of
    3-frame cuts: give --frames 3). `build_up` speeds the cutting up toward the end instead (`build_up_lengths`)."""
    if not clips:
        raise EditError("give the clips")
    w, h = (int(v) for v in size.split("x"))
    if music and beats is None:
        from .music import analyse
        beats = [b - music_start for b in analyse(music)["beats"] if b >= music_start]
    if beats:
        gaps = [b - a for a, b in zip(beats, beats[1:]) if b > a]
        if build_up:
            lengths = build_up_lengths(gaps)
        else:
            lengths = []
            for g in gaps:
                lengths += [g / per_beat] * per_beat
    else:
        lengths = [frames / fps] * (count or 3 * len(clips))
    if count:
        lengths = lengths[:count]
    lengths = [max(2 / fps, round(x * fps) / fps) for x in lengths]
    # the best moments of each clip, best first, at least a second apart
    moments = {}
    for c in clips:
        scores = sorted(liveliness(c), key=lambda s: -s[1])
        picked = []
        for t, _ in scores:
            if all(abs(t - p) > 1.0 for p in picked):
                picked.append(t)
            if len(picked) >= 12:
                break
        moments[c] = picked or [0.0]
    plan, used = [], {c: 0 for c in clips}
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for k, ln in enumerate(lengths):
            c = clips[k % len(clips)]
            t = moments[c][used[c] % len(moments[c])]
            used[c] += 1
            hold = slow_every and (k + 1) % slow_every == 0
            if hold and not beats:
                ln = lengths[k] = ln * slow                 # without a song a hold is longer, so it reads as one
            p = Path(tmp) / f"p{k:04d}.mp4"
            src_len = ln / slow if hold else ln
            _piece(c, max(0.0, t - src_len / 2), src_len, p, w, h, fps, slow if hold else 1.0)
            parts.append(p)
            plan.append({"clip": c, "at": round(t, 2), "length": round(ln, 3), "slow": bool(hold)})
        total = sum(lengths)
        if zoom_out and zoom_out > 1:
            from . import moves
            flat = str(Path(tmp) / "flat.mp4")
            _concat(parts, flat, music, music_start, total)
            moves.bake(flat, out, {"tracks": {"scale": [[0, zoom_out, "out"], [total, 1.0]]}})
        else:
            _concat(parts, out, music, music_start, total)
    return {"out": out, "pieces": plan, "length": round(total, 2)}


def crosscut(a: str, b: str, out: str, every: float = 1.5, size: str = "1080x1920", fps: float = 30.0,
             sound: str = "a", length: float | None = None) -> dict:
    """Alternate between two scenes every `every` seconds, both on one clock (each piece starts where its scene's
    time has reached). Sound from a, b, or both mixed."""
    from .bake import _VIDEO_OUT
    from .media import has_audio, info, run
    w, h = (int(v) for v in size.split("x"))
    total = length or min(info(a).duration, info(b).duration)
    if every <= 0.1:
        raise EditError("--every is at least 0.1 s")
    with tempfile.TemporaryDirectory() as tmp:
        parts, t, k = [], 0.0, 0
        while t < total - 1e-3:
            ln = min(every, total - t)
            p = Path(tmp) / f"c{k:04d}.mp4"
            _piece(a if k % 2 == 0 else b, t, ln, p, w, h, fps)
            parts.append(p)
            t += ln
            k += 1
        silent = str(Path(tmp) / "v.mp4")
        _concat(parts, silent, None, 0, total)
        srcs = [s for s, on in ((a, sound in ("a", "both")), (b, sound in ("b", "both"))) if on and has_audio(s)]
        if not srcs:
            run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-c", "copy", out])
        else:
            ins = []
            for s in srcs:
                ins += ["-i", s]
            mix = "".join(f"[{k + 1}:a]" for k in range(len(srcs)))
            fc = f"{mix}amix=inputs={len(srcs)}:duration=longest:normalize=0[a]" if len(srcs) > 1 else f"{mix}anull[a]"
            run(["ffmpeg", "-v", "error", "-y", "-i", silent] + ins + ["-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", out])
    return {"out": out, "pieces": k, "length": round(total, 2)}


INTERRUPTS = [  # each change: [scale, rotation, x]
    [1.0, 0, 0], [1.15, 0, 0], [1.0, 0, 0], [1.25, 0, 0.03], [1.08, -3, 0], [1.0, 0, 0], [1.2, 0, -0.03], [1.1, 2.5, 0],
]


def interrupts_move(length: float, every: float = 3.0, start: float = 0.0, jitter: float = 0.35, seed: int = 4) -> dict:
    """A keyed move that changes the framing every 2-4 s (`every` give or take `jitter` of it): hard cuts in scale,
    a little tilt and shift, never two the same in a row."""
    import random
    rng = random.Random(seed)
    keys = {"scale": [], "rot": [], "x": []}
    t, k = 0.0, 0
    while t < length - start:
        s, r, x = INTERRUPTS[k % len(INTERRUPTS)]
        for name, v in (("scale", s), ("rot", r), ("x", x)):
            keys[name].append([round(t, 3), v, "hold"])
        t += every * (1 + rng.uniform(-jitter, jitter))
        k += 1
    for name in keys:
        keys[name].append([round(length - start, 3), keys[name][-1][1]])
    return {"tracks": keys, "about": "pattern interrupts"}

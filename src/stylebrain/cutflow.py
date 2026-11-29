"""Cut on action: how much the picture moves on each side of every cut.

Measured on reference Shorts (docs/techniques/cut-on-action.md): editors almost never cut
where the picture is still on both sides (1 of 44 cuts, against 11 to 18% of random moments).
A still cut reads as dead air and shows the cut; a cut inside movement is carried by it.
`motion_at_cuts` reads a few frames either side of each cut on the main track and compares
their movement with the edit's usual movement; `still_cuts` lists the ones to look at.

It also reads which way the picture travels on each side (docs/techniques/match-cuts.md): a
movement that carries on the same way across the cut hides it (a motion match cut), and one that
flips (left to right, then right to left) reads as a jump unless it is meant.
"""

from __future__ import annotations

from dataclasses import dataclass

from .edl import EditList, format_time

SIDE = 3          # frames read on each side of a cut (the measuring script uses 3)
STILL = 0.6       # below this share of the edit's median movement on both sides, a cut is still
MOVING = 1.5      # above this on both sides, the cut is on action
WIDTH = 64
TRAVEL = 1.0      # pixels (at WIDTH) the picture must shift over a side to have a direction
CARRIES = 0.7     # cosine between the two sides' travel at or above this: the movement carries on
FLIPS = -0.7      # at or below this: it reverses


@dataclass
class CutMotion:
    n: int              # 1-based cut number
    at: int             # timeline frame of the cut
    before: float       # movement over the last frames of the piece before, as a share of the median
    after: float        # movement over the first frames of the piece after
    kind: str           # "still", "on action", "into motion", "out of motion" or "steady"
    direction: str = "" # "carries" or "flips" when both sides travel, else ""


def _changes(frames) -> list[float]:
    import numpy as np
    f = frames.astype(np.int16)
    return [float(np.abs(f[n] - f[n - 1]).mean()) for n in range(1, len(f))]


def _travel(frames) -> tuple[float, float]:
    """How far the picture shifts (dx, dy in pixels) from the first frame to the last, by phase correlation."""
    import numpy as np
    if len(frames) < 2:
        return 0.0, 0.0
    a, b = (frames[i].astype(float) for i in (0, -1))
    if a.ndim == 3:
        a, b = a.mean(axis=2), b.mean(axis=2)
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w)) if h > 4 and w > 4 else 1.0
    fa, fb = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    cross = fb * np.conj(fa)
    mag = np.abs(cross)
    if mag.max() < 1e-6:
        return 0.0, 0.0
    r = np.fft.ifft2(cross / (mag + 1e-9 * mag.max())).real
    dy, dx = np.unravel_index(int(np.argmax(r)), r.shape)
    dy = dy - h if dy > h // 2 else dy
    dx = dx - w if dx > w // 2 else dx
    return float(dx), float(dy)


def _direction(before, after) -> str:
    import math
    (bx, by), (ax, ay) = before, after
    nb, na = math.hypot(bx, by), math.hypot(ax, ay)
    if nb < TRAVEL or na < TRAVEL:
        return ""
    cos = (bx * ax + by * ay) / (nb * na)
    return "carries" if cos >= CARRIES else "flips" if cos <= FLIPS else ""


def _kind(b: float, a: float) -> str:
    if b < STILL and a < STILL:
        return "still"
    if b >= MOVING and a >= MOVING:
        return "on action"
    if a > MOVING * b:
        return "into motion"
    if b > MOVING * a:
        return "out of motion"
    return "steady"


def motion_at_cuts(edit: EditList, reader=None, side: int = SIDE) -> list[CutMotion]:
    """Movement either side of every cut. `reader(path, start, end)` returns frames (tests pass a stand-in)."""
    if reader is None:
        from .media import read_frames

        def reader(path, start, end):
            return read_frames(path, start, end, width=WIDTH)
    fps, pieces = edit.fps, edit.pieces()
    if len(pieces) < 2:
        return []
    sides, every = [], []
    for k in range(1, len(pieces)):
        _, a = pieces[k - 1]
        at, b = pieces[k]
        n_a, n_b = min(side + 1, a.duration), min(side + 1, b.duration)
        fa = reader(a.source, (a.src_out - n_a) / fps, a.src_out / fps) if n_a > 1 else []
        fb = reader(b.source, b.src_in / fps, (b.src_in + n_b) / fps) if n_b > 1 else []
        before, after = (_changes(fa) if len(fa) else []), (_changes(fb) if len(fb) else [])
        sides.append((at, before, after, _direction(_travel(fa), _travel(fb))))
        every += before + after
    # The usual movement: each piece sampled across its length, so the median is not just cut edges.
    for _, seg in pieces:
        if seg.duration > 2 * side + 2:
            mid = (seg.src_in + seg.src_out) // 2
            every += _changes(reader(seg.source, (mid - side) / fps, (mid + side) / fps))
    every = sorted(x for x in every if x > 0) or [1.0]
    med = every[len(every) // 2] or 1.0
    mean = lambda xs: sum(xs) / len(xs) / med if xs else 1.0  # noqa: E731
    out = []
    for n, (at, before, after, way) in enumerate(sides, 1):
        b, a = round(mean(before), 2), round(mean(after), 2)
        out.append(CutMotion(n, at, b, a, _kind(b, a), way))
    return out


def still_cuts(found: list[CutMotion]) -> list[CutMotion]:
    return [c for c in found if c.kind == "still"]


def text(found: list[CutMotion], fps: float) -> str:
    if not found:
        return "no cuts on the main track"
    way = {"carries": "; the movement carries on the same way", "flips": "; the movement flips direction"}
    lines = [f"cut {c.n} at {format_time(c.at, fps)}: before {c.before:g}x, after {c.after:g}x of the usual movement "
             f"({c.kind}){way.get(c.direction, '')}" for c in found]
    still = still_cuts(found)
    on = sum(c.kind == "on action" for c in found)
    lines.append(f"{len(found)} cuts: {on} on action, {len(still)} still. Reference Shorts cut on a still moment "
                 "about 1 time in 44; trim the still frames or move the cut onto a movement.")
    flips = [c.n for c in found if c.direction == "flips"]
    if flips:
        lines.append(f"Direction flips at cut {', '.join(map(str, flips))}: the picture travels one way, then the other. "
                     "In a lift montage or a walk that reads as a jump; a cutaway between, or a mirrored clip, smooths "
                     "it. In a handheld skit it is normal (3 of 5 such cuts flipped in a Tren Twins skit; "
                     "docs/techniques/match-cuts.md).")
    return "\n".join(lines)

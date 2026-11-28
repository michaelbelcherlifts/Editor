"""Cut on action: how much the picture moves on each side of every cut.

Measured on reference Shorts (docs/techniques/cut-on-action.md): editors almost never cut
where the picture is still on both sides (1 of 44 cuts, against 11 to 18% of random moments).
A still cut reads as dead air and shows the cut; a cut inside movement is carried by it.
`motion_at_cuts` reads a few frames either side of each cut on the main track and compares
their movement with the edit's usual movement; `still_cuts` lists the ones to look at.
"""

from __future__ import annotations

from dataclasses import dataclass

from .edl import EditList, format_time

SIDE = 3          # frames read on each side of a cut (the measuring script uses 3)
STILL = 0.6       # below this share of the edit's median movement on both sides, a cut is still
MOVING = 1.5      # above this on both sides, the cut is on action
WIDTH = 64


@dataclass
class CutMotion:
    n: int              # 1-based cut number
    at: int             # timeline frame of the cut
    before: float       # movement over the last frames of the piece before, as a share of the median
    after: float        # movement over the first frames of the piece after
    kind: str           # "still", "on action", "into motion", "out of motion" or "steady"


def _changes(frames) -> list[float]:
    import numpy as np
    f = frames.astype(np.int16)
    return [float(np.abs(f[n] - f[n - 1]).mean()) for n in range(1, len(f))]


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
        before = _changes(reader(a.source, (a.src_out - n_a) / fps, a.src_out / fps)) if n_a > 1 else []
        after = _changes(reader(b.source, b.src_in / fps, (b.src_in + n_b) / fps)) if n_b > 1 else []
        sides.append((at, before, after))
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
    for n, (at, before, after) in enumerate(sides, 1):
        b, a = round(mean(before), 2), round(mean(after), 2)
        out.append(CutMotion(n, at, b, a, _kind(b, a)))
    return out


def still_cuts(found: list[CutMotion]) -> list[CutMotion]:
    return [c for c in found if c.kind == "still"]


def text(found: list[CutMotion], fps: float) -> str:
    if not found:
        return "no cuts on the main track"
    lines = [f"cut {c.n} at {format_time(c.at, fps)}: before {c.before:g}x, after {c.after:g}x of the usual movement ({c.kind})"
             for c in found]
    still = still_cuts(found)
    on = sum(c.kind == "on action" for c in found)
    lines.append(f"{len(found)} cuts: {on} on action, {len(still)} still. Reference Shorts cut on a still moment "
                 "about 1 time in 44; trim the still frames or move the cut onto a movement.")
    return "\n".join(lines)

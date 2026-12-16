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
                     "it. In a handheld skit it is normal (3 of 5 such cuts flipped in a Tren Twins skit), and in "
                     "cinematic b-roll it is as common as carrying on (6 and 6 in 10 Blaze Kennedy reels, "
                     "docs/techniques/match-cuts.md).")
    return "\n".join(lines)


# --- frame match cuts (docs/techniques/match-cuts.md): two shots whose picture lines up -------------------
MATCH_W, MATCH_H = 36, 64
MATCH_WEAK = 0.35   # two different clean shots scored 0.17, the same shot 0.9
STATIC_SPREAD = 8.0     # grey levels: a pixel that varies less than this through both clips is a fixed overlay
MATCH_MIN_MOVING = 0.2  # masking needs at least a fifth of the frame moving, or nothing is left to compare
MATCH_OVER = 0.10   # a real match must also stand this far above the 90th percentile of every pair of the two clips:
                    # round 85 measured 98 cuts in 8 finished Shorts and reels, and their layout scores sat at the
                    # level of random pairs from the same video (0.2 to 0.8, raised by letterbox bars, burned-in text
                    # and one room), so a high score alone can just mean the clips share a frame layout


@dataclass
class FrameMatch:
    a: float            # seconds into clip A (the cut goes out of A here)
    b: float            # seconds into clip B (and into B here)
    score: float        # -1..1: how closely the layout of light and edges lines up
    over: float = 0.0   # score minus the 90th percentile of all pairs of the two clips (their shared background)


def _gray_frames(src: str, step: float, width: int = MATCH_W, height: int = MATCH_H):
    """Every `step` seconds of a clip as a small grey picture (height x width), squeezed to one shape so clips
    of any frame can be compared."""
    import subprocess

    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps=1/{step:g},scale={width}:{height}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (width * height)
    return np.frombuffer(raw[:n * width * height], np.uint8).reshape(n, height, width)


def layout(gray, keep=None):
    """A frame's layout as one vector: where the light sits and where the edges run, each evened out so a
    brighter or darker shot of the same shape still matches. `keep` (a True/False picture) scores only those
    pixels, the rest count as zero."""
    import cv2
    import numpy as np
    g = cv2.GaussianBlur(np.asarray(gray, np.float32), (0, 0), 1.0)
    edges = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    parts = []
    for p in (g, edges):
        if keep is not None:
            p = np.where(keep, p - p[keep].mean(), 0)
        else:
            p = p - p.mean()
        parts.append(p.ravel() / (np.linalg.norm(p) + 1e-6))
    return np.concatenate(parts) / np.sqrt(2)


def frame_matches(a: str, b: str, step: float = 0.2, top: int = 5, gap: float = 0.6,
                  frames_a=None, frames_b=None) -> list[FrameMatch]:
    """The best places to match-cut from clip A to clip B: every pair of moments (one each `step` seconds)
    scored by how closely the layout lines up, best first, at most `top`, no two within `gap` seconds of each
    other on both sides. Frames can be passed in (grey arrays) for tests."""
    import numpy as np
    if not 0.04 <= step <= 2:
        raise ValueError("step is 0.04 to 2 seconds")
    fa = frames_a if frames_a is not None else _gray_frames(a, step)
    fb = frames_b if frames_b is not None else _gray_frames(b, step)
    if not len(fa) or not len(fb):
        return []
    # pixels that never change through both clips (letterbox bars, a burned-in title or logo they share) are
    # left out: round 86 found they made any two moments of a barred reel score 0.79, 0.27 without them
    both = np.concatenate([fa, fb]).astype(np.float32)
    keep = both.std(axis=0) >= STATIC_SPREAD
    keep = keep if MATCH_MIN_MOVING <= keep.mean() < 0.95 else None
    va = np.stack([layout(f, keep) for f in fa])
    vb = np.stack([layout(f, keep) for f in fb])
    scores = va @ vb.T
    base = float(np.percentile(scores, 90))
    found: list[FrameMatch] = []
    for flat in np.argsort(scores, axis=None)[::-1]:
        i, j = divmod(int(flat), scores.shape[1])
        m = FrameMatch(round(i * step, 2), round(j * step, 2), round(float(scores[i, j]), 3),
                       round(float(scores[i, j]) - base, 3))
        if any(abs(m.a - f.a) < gap and abs(m.b - f.b) < gap for f in found):
            continue
        found.append(m)
        if len(found) >= top:
            break
    return found


def match_sheet(a: str, b: str, found: list[FrameMatch], out: str, width: int = 270) -> str:
    """A picture to check the matches by eye: one row per match, A's frame, B's frame, and the two laid over
    each other at half each (a good frame match looks like one picture)."""
    import subprocess

    import cv2
    import numpy as np

    def grab(src, t):
        h = int(width * 16 / 9)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf",
                              f"scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8)[:width * h * 3].reshape(h, width, 3)

    rows = []
    for m in found:
        fa, fb = grab(a, m.a), grab(b, m.b)
        ghost = cv2.addWeighted(fa, 0.5, fb, 0.5, 0)
        row = np.hstack([fa, fb, ghost])
        cv2.putText(row, f"A {m.a:.2f}s  B {m.b:.2f}s  {m.score:.2f}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (255, 255, 255), 2)
        rows.append(row)
    if not rows:
        raise ValueError("no matches to draw")
    cv2.imwrite(out, np.vstack(rows))
    return out

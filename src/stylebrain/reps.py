"""Where each rep of a lift starts and ends in a clip, found by a local script.

Michael, on the first cut from his own footage: "you cut half of the bench press out ... the full idea
of the clip needs to be there", and he asked for something that runs as a script so nobody has to
look through frames to find a press. A cut in a lift clip must hold whole reps: leaving the hold, the
far point (chest, the hole, or lockout from the floor), and back to the hold.

How it works (needs numpy and OpenCV: `uv sync --all-extras`):

1. The clip is read small and grey, fifteen frames a second, and the movement between frames is
   measured (optical flow). Only up-and-down movement counts: a bar goes down and comes back up,
   people walking past mostly go sideways.
2. The frame is split into small squares. In each, a "move" is a stretch of steady movement one way.
   A rep is a move one way followed by a move back of about the same size. Stillness ends a move, so
   the hold after the unrack and a pause on the chest are not mistaken for part of a rep.
3. The squares that show the longest run of such reps are where the bar is. Their movement is put
   together and read once more for the times.
4. The first big move says which way the lift goes: down then up for a bench or a squat, up then
   down for a deadlift.

The first version looked at the whole picture for anything rhythmic. On his real clips it found him
walking in and sitting down, not the bar (0 of 5 clips right), so it was replaced with this, which is
the method that got 5 of 5 on his side-on bench clips when run by hand in a box around the bar.

`box` limits the search to part of the frame, and `between` to part of the clip. The times are a
measurement, not a judgement: `sheet` saves the frames at each rep's start, far point and end so they
can be checked at a glance. A lift seen from the foot end, or one that travels under about 3% of the
frame, is marked as unsure.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .edl import EditError, EditList
from .media import info, read_frames, run

PER_SECOND = 15.0
WIDTH = 180
CELL = 20             # the size of one square, in pixels of the small picture
CHUNK = 12.0
FOLDER = Path(".stylebrain") / "reps"
LONGEST_PAUSE = 5.0   # the longest stillness inside one rep (a paused bench is about 1.5s)
LONGEST_REST = 8.0    # the longest stillness between two reps of one set
SMALL = 0.03          # travel under this share of the frame height is too little to trust
SHALLOW = 0.5         # a rep goes at least this share as deep as the set's typical rep (and at most 1/this)
OFF_HOLD = 0.45       # a rep starts and ends within this share of a rep's depth of the hold height
TAIL = 0.35           # a piece may hold lockout this long after its last rep; more reads as dead air
SLACK = 0.2           # a cut this close to a rep's measured start or end does not count as cutting it


@dataclass(frozen=True)
class Rep:
    start: float          # leaves the hold
    turn: float           # the far point: chest, the hole, or lockout for a deadlift
    end: float            # back at the hold
    depth: float = 1.0    # how far it travelled, as a share of the frame height

    @property
    def seconds(self) -> float:
        return round(self.end - self.start, 3)


@dataclass(frozen=True)
class Move:
    """A stretch of steady movement one way: sample numbers and how far it went (+ is down the frame)."""
    first: int
    last: int
    travel: float


# ---------------------------------------------------------------- pure signal work

def _smooth(x, n: int):
    import numpy as np
    x = np.asarray(x, float)
    if n <= 1 or len(x) < n:
        return x
    pad = n // 2
    padded = np.concatenate([np.full(pad, x[0]), x, np.full(pad, x[-1])])
    return np.convolve(padded, np.ones(n) / n, mode="valid")[: len(x)]


def moves(speed, per_second: float = PER_SECOND, floor: float | None = None) -> list[Move]:
    """The big moves in a line of up-and-down speed (share of the frame per second, + is down). Moves under
    0.4 of the third biggest are dropped, or under `floor` when it is given."""
    import numpy as np

    v = _smooth(speed, max(1, round(per_second * 0.2)))
    if len(v) < 3:
        return []
    level = float(np.percentile(np.abs(v), 95))
    if level < 1e-6:
        return []
    still = 0.2 * level
    gap = max(1, round(per_second * 0.2))
    found: list[list] = []                       # [first, last, sign]
    for i, x in enumerate(v):
        if abs(x) <= still:
            continue
        sign = 1 if x > 0 else -1
        if found and found[-1][2] == sign and i - found[-1][1] <= gap:
            found[-1][1] = i
        else:
            found.append([i, i, sign])
    out = []
    for a, b, _ in found:
        went = np.cumsum(v[a: b + 1]) / per_second
        total = float(went[-1])
        if abs(total) < 1e-9:
            continue
        # A move starts and ends where the bar has really left and really arrived (5% and 95% of the
        # way), not where it first creeps: a slow drift at lockout does not stretch the rep.
        share = went / total
        first = a + int(np.argmax(share >= 0.05))
        last = a + int(np.argmax(share >= 0.95))
        out.append(Move(first, max(last, first), total))
    if not out:
        return []
    if floor is not None:
        return [m for m in out if abs(m.travel) >= floor]
    sizes = sorted((abs(m.travel) for m in out), reverse=True)
    typical = sizes[min(2, len(sizes) - 1)]      # the third biggest: one stray lunge cannot set the bar
    return [m for m in out if abs(m.travel) >= 0.4 * typical]


def pair(found: list[Move], times, per_second: float = PER_SECOND, pad: float = 0.12) -> list[Rep]:
    """The longest run of reps in a list of moves: each a move one way and a move back of similar size."""
    best: list[Rep] = []
    chain: list[Move] = []

    def close(chain):
        nonlocal best
        reps = []
        for a, b in zip(chain[0::2], chain[1::2]):
            small, big = sorted((abs(a.travel), abs(b.travel)))
            if small < 0.45 * big:
                continue
            start = max(float(times[a.first]) - pad, float(times[0]))
            end = min(float(times[b.last]) + pad, float(times[-1]))
            turn = (float(times[a.last]) + float(times[b.first])) / 2
            reps.append(Rep(round(start, 2), round(turn, 2), round(end, 2), round((small + big) / 2, 4)))
        if (len(reps), sum(r.depth for r in reps)) > (len(best), sum(r.depth for r in best)):
            best = reps

    for m in found:
        if chain:
            last = chain[-1]
            quiet = (m.first - last.last) / per_second
            opposite = (m.travel > 0) != (last.travel > 0)
            half_way = len(chain) % 2 == 1          # the last move was the way out: this one must be the way back
            if opposite and quiet <= (LONGEST_PAUSE if half_way else LONGEST_REST):
                chain.append(m)
                continue
            close(chain)
            chain = []
        chain.append(m)
    if chain:
        close(chain)
    return best


def one_set(reps: list[Rep], times, speed, per_second: float = PER_SECOND) -> list[Rep]:
    """Only the reps that belong to one set: about as deep as the others, and starting and ending at
    the height the bar is held at. The unrack, the walkout, the rack and sitting up are an up-and-down
    too, but smaller or bigger than a rep, or they start or end somewhere else."""
    import numpy as np

    if len(reps) < 2:
        return reps
    depths = [r.depth for r in reps]
    if len(reps) == 2:
        reps = [r for r in reps if r.depth >= SHALLOW * max(depths)]
        return edges(reps)
    typical = float(np.median(depths))
    height = np.cumsum(np.asarray(speed, float)) / per_second
    t = np.asarray(times, float)

    def at(moment):
        return float(height[min(int(np.searchsorted(t, moment)), len(t) - 1)])
    hold = float(np.median([at(r.start) for r in reps] + [at(r.end) for r in reps]))
    return edges([r for r in reps
                  if SHALLOW * typical <= r.depth <= typical / SHALLOW
                  and abs(at(r.start) - hold) <= OFF_HOLD * typical and abs(at(r.end) - hold) <= OFF_HOLD * typical])


def edges(reps: list[Rep]) -> list[Rep]:
    """Drop a first or last "rep" that stands apart from the set: the walkout a few seconds before a
    squat, the fake rep after the rack, sitting up after a bench. It stands apart when the wait next to
    it is much longer than the waits inside the set, or a little longer while it is also shallower."""
    reps = list(reps)
    while len(reps) >= 2:
        waits = [b.start - a.end for a, b in zip(reps, reps[1:])]
        depths = sorted(r.depth for r in reps)
        typical = depths[len(depths) // 2] if len(reps) > 2 else max(depths)
        for at, wait, others in ((0, waits[0], waits[1:]), (-1, waits[-1], waits[:-1])):
            usual = sorted(others)[len(others) // 2] if others else None
            far = wait > max(3 * usual, 2.5) if usual is not None else False
            apart = wait > (max(1.3 * usual, 1.0) if usual is not None else 2.0)
            if far or (apart and reps[at].depth < 0.75 * typical):
                del reps[at]
                break
        else:
            return reps
    return reps


def find_reps(times, speed, per_second: float = PER_SECOND) -> list[Rep]:
    """Reps in a line of up-and-down speed."""
    return one_set(pair(moves(speed, per_second), times, per_second), times, speed, per_second)


# ---------------------------------------------------------------- reading the clip

def load(video: str, start: float = 0.0, end: float | None = None, per_second: float = PER_SECOND,
         width: int = WIDTH):
    """The clip read small and grey: (times, frames). Needs numpy."""
    import numpy as np

    end = info(video).duration if end is None else end
    if end - start < 1.0:
        raise EditError("that is under a second: too short to hold a rep")
    parts, a = [], start
    while a < end - 1e-6:
        b = min(a + CHUNK, end)
        try:
            f = read_frames(video, a, b, fps=per_second, width=width)
        except EditError:
            break
        parts.append((f.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)).astype(np.uint8))
        a = b
    if not parts:
        raise EditError(f"could not read frames from {video}")
    frames = np.concatenate(parts)
    return start + np.arange(len(frames)) / per_second, frames


def cell_speeds(frames, per_second: float = PER_SECOND, cell: int = CELL,
                box: tuple[float, float, float, float] | None = None):
    """Up-and-down speed in each square of the frame over time: an array (frames, rows, columns), in
    shares of the frame height per second, + is down. A square only counts where the movement in it
    is more up-and-down than sideways. Needs OpenCV."""
    try:
        import cv2
    except ImportError:
        raise EditError("finding reps needs OpenCV: run `uv sync --all-extras`") from None
    import numpy as np

    n, h, w = frames.shape
    x0, y0, x1, y1 = 0, 0, w, h
    if box:
        bx0, by0, bx1, by1 = box
        if not (0 <= bx0 < bx1 <= 1 and 0 <= by0 < by1 <= 1):
            raise EditError("--box is x0,y0,x1,y1 as shares of the frame, such as 0.2,0.25,0.95,0.5")
        x0, y0, x1, y1 = int(bx0 * w), int(by0 * h), int(bx1 * w), int(by1 * h)
    rows, cols = max(1, (y1 - y0) // cell), max(1, (x1 - x0) // cell)
    out = np.zeros((n, rows, cols), np.float32)
    for i in range(1, n):
        flow = cv2.calcOpticalFlowFarneback(frames[i - 1, y0:y1, x0:x1], frames[i, y0:y1, x0:x1], None,
                                            0.5, 3, 15, 3, 5, 1.2, 0)
        fx, fy = flow[..., 0], flow[..., 1]
        moving = np.hypot(fx, fy) > 0.5
        for r in range(rows):
            for c in range(cols):
                sl = (slice(r * cell, (r + 1) * cell), slice(c * cell, (c + 1) * cell))
                m = moving[sl]
                if m.sum() < 0.12 * m.size:
                    continue
                vy, vx = float(np.median(fy[sl][m])), float(np.median(fx[sl][m]))
                if abs(vy) >= abs(vx):
                    out[i, r, c] = vy
    return out * per_second / h


def read_set(times, speeds, per_second: float = PER_SECOND) -> tuple[list[Rep], dict]:
    """The reps in a clip from its squares: the squares with the longest run of reps, read together."""
    import numpy as np

    n, rows, cols = speeds.shape
    scored = []
    for r in range(rows):
        for c in range(cols):
            line = speeds[:, r, c]
            if not line.any():
                continue
            reps = find_reps(times, line, per_second)
            if reps:
                scored.append((len(reps), sum(x.depth for x in reps), r, c, reps))
    if not scored:
        return [], {"squares": 0}
    # The bar's squares show the most travel over the most reps. Counting reps alone let a square with
    # two tiny wobbles beat the square holding his one real rep.
    scored.sort(key=lambda s: s[1] * min(s[0], 3), reverse=True)
    count, _, r0, c0, lead = scored[0]
    a, b = lead[0].start, lead[-1].end
    far = sorted(x.depth for x in lead)[len(lead) // 2]
    keep = (times >= a - 2.0) & (times <= b + 2.0)
    # Squares that saw the same reps at the same times move with the bar: read them together.
    with_it = [(r, c) for k, _, r, c, reps in scored
               if abs(k - count) <= 1 and sum(1 for x in reps for y in lead if abs(x.turn - y.turn) < 0.5) >= 0.6 * count
               # ... and that travel about as far: a square the plate only brushes would water the figure down.
               and sorted(x.depth for x in reps)[len(reps) // 2] >= 0.6 * far]
    together = np.median(np.stack([speeds[keep, r, c] for r, c in with_it]), axis=0)
    reps = find_reps(times[keep], together, per_second)
    if len(reps) < count:
        reps = lead
    return reps, {"squares": len(with_it), "where": [round((c0 + 0.5) / cols, 2), round((r0 + 0.5) / rows, 2)]}


def measure(video: str, between: tuple[float, float] | None = None,
            box: tuple[float, float, float, float] | None = None, per_second: float = PER_SECOND) -> dict:
    """Find the reps in a clip. `between` limits the search in time, `box` in the frame."""
    if between and between[1] <= between[0]:
        raise EditError("--between needs a start before its end")
    a, b = between if between else (0.0, None)
    times, frames = load(video, max(a - 0.5, 0.0), None if b is None else b + 0.5, per_second)
    reps, about = read_set(times, cell_speeds(frames, per_second, box=box), per_second)
    how = "up-and-down movement" + (" in the box you gave" if box else "") + (" in the stretch you gave" if between else "")
    out = {"video": str(video), "how": how, "reps": [asdict(r) for r in reps],
           "set": [reps[0].start, reps[-1].end] if reps else None, **about}
    notes = []
    if not reps:
        notes.append("No rep was found. Say roughly where the set is with --between START END, or where the "
                     "bar is with --box x0,y0,x1,y1 (shares of the frame).")
    else:
        if min(r.depth for r in reps) < SMALL:
            notes.append(f"UNSURE: the bar travels under {round(SMALL * 100)}% of the frame here (seen from the "
                         "foot end, or far away). Check every rep on the sheet before cutting on these times.")
        if len(reps) == 1 and not between:
            notes.append("UNSURE: one rep found with nothing to compare it to. Check it on the sheet, or give "
                         "--between around the lift.")
        sizes = [r.depth for r in reps]
        if max(sizes) > 2.2 * min(sizes):
            notes.append("One rep travels much less than the others: check it on the sheet.")
    if notes:
        out["note"] = " ".join(notes)
    out["unsure"] = any(n.startswith("UNSURE") for n in notes)
    return out


# ---------------------------------------------------------------- saved results and the edit

def path_for(video: str, base: str | Path = ".") -> Path:
    return Path(base) / FOLDER / (Path(video).name + ".json")


def save(result: dict, base: str | Path = ".") -> Path:
    p = path_for(result["video"], base)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, indent=2))
    return p


def saved(video: str, base: str | Path = ".") -> list[Rep] | None:
    """The reps measured for a clip, or None when it has not been measured."""
    p = path_for(video, base)
    if not p.exists():
        return None
    return [Rep(**r) for r in json.loads(p.read_text()).get("reps", [])]


def unsure(video: str, base: str | Path = ".") -> bool:
    """Whether the saved measurement of a clip was marked as unsure."""
    p = path_for(video, base)
    return p.exists() and bool(json.loads(p.read_text()).get("unsure"))


def whole(reps: list[Rep], a: float, b: float) -> tuple[float, float]:
    """Stretch a time range so it holds every rep it touches from start to end."""
    for r in reps:
        if r.start < b and r.end > a:
            a, b = min(a, r.start), max(b, r.end)
    return round(a, 2), round(b, 2)


def broken(reps: list[Rep], a: float, b: float, slack: float = SLACK) -> list[tuple[int, Rep, str]]:
    """Reps a time range cuts into: (number, rep, what is missing)."""
    out = []
    for n, r in enumerate(reps, 1):
        if r.end <= a + slack or r.start >= b - slack:
            continue
        lost = []
        if r.start < a - slack:
            lost.append("the way out" if a <= r.turn else "the way out and part of the way back")
        if r.end > b + slack:
            lost.append("the end of the way back" if b >= r.turn else "the far point and the way back")
        if lost:
            out.append((n, r, " and ".join(lost)))
    return out


def check(edit: EditList, base: str | Path = ".") -> tuple[list[str], list[str], list[str]]:
    """Every piece of the edit against the reps measured in its clip: (problems, clips never measured,
    lines to check by eye). A cut into a rep whose measurement was marked unsure is not called a
    problem, because the measurement may be what is wrong."""
    problems, unmeasured, by_eye = [], [], []
    at = 0
    for n, seg in enumerate(edit.segments, 1):
        reps = saved(seg.source, base)
        a, b = seg.src_in / edit.fps, seg.src_out / edit.fps
        where = f"piece {n} at {at / edit.fps:.2f}s ({Path(seg.source).name} {a:.2f}-{b:.2f}s)"
        if reps is None:
            if seg.source not in unmeasured:
                unmeasured.append(seg.source)
        else:
            for number, r, lost in broken(reps, a, b):
                wa, wb = whole(reps, a, b)
                (by_eye if unsure(seg.source, base) else problems).append(f"{where} cuts rep {number} ({r.start:.2f}-{r.end:.2f}s) and loses {lost}; "
                                f"whole reps need {wa:.2f}-{wb:.2f}s")
        at += seg.src_out - seg.src_in
    return problems, unmeasured, by_eye


def idle(edit: EditList, base: str | Path = ".", tail: float = TAIL) -> list[tuple[int, int, int, str]]:
    """Pieces that keep running after their last rep is done: the re-rack, sitting up, walking off.
    Michael on three-gyms v3: "it takes like an extra second to go to the third rep because we don't
    cut out the re-rack ... dead space where nothing seems to be happening".

    Returns (piece number, first idle frame, end frame, line) in edit time. Only clips whose reps were
    measured and not marked unsure count, and only a piece that holds at least one whole rep.
    """
    out, at = [], 0
    for n, seg in enumerate(edit.segments, 1):
        a, b = seg.src_in / edit.fps, seg.src_out / edit.fps
        reps = None if unsure(seg.source, base) else saved(seg.source, base)
        inside = [r for r in reps or [] if r.start >= a - SLACK and r.end <= b + SLACK]
        if inside:
            done = max(r.end for r in inside) + tail
            spare = b - done
            if spare > 0.15:
                first = at + round((done - a) * edit.fps)
                out.append((n, first, at + seg.duration,
                            f"piece {n} ({Path(seg.source).name}) runs {spare + tail:.2f}s past the end of its last rep "
                            f"(lockout at {done - tail:.2f}s): the rack or dead air"))
        at += seg.duration
    return out


def sheet(video: str, reps: list[Rep], out: str | Path, width: int = 200) -> Path:
    """One row per rep: the frame at its start, its far point and its end, with the time on each."""
    if not reps:
        raise EditError("there are no reps to show")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    moments = [t for r in reps for t in (r.start, r.turn, r.end)]
    for label in (True, False):
        cmd, parts = ["ffmpeg", "-v", "error", "-y"], []
        for i, t in enumerate(moments):
            cmd += ["-ss", f"{t:.3f}", "-i", str(video)]
            text = (f",drawtext=text='{t:.2f}s':fontcolor=white:fontsize=18:box=1:boxcolor=black@0.6:x=4:y=4"
                    if label else "")
            parts.append(f"[{i}:v]trim=end_frame=1,scale={width}:-2,setsar=1{text}[f{i}]")
        grid = "".join(f"[f{i}]" for i in range(len(moments)))
        layout = "|".join(f"{'+'.join(['w0'] * (i % 3)) or '0'}_{'+'.join(['h0'] * (i // 3)) or '0'}"
                          for i in range(len(moments)))
        graph = ";".join(parts) + f";{grid}xstack=inputs={len(moments)}:layout={layout}[o]"
        try:
            run(cmd + ["-filter_complex", graph, "-map", "[o]", "-frames:v", "1", str(out)])
            return out
        except EditError:
            if not label:
                raise
    return out


def text(result: dict) -> str:
    reps = [Rep(**r) for r in result["reps"]]
    if not reps:
        return result.get("note", "no reps found")
    a, b = result["set"]
    lines = [f"{len(reps)} rep{'s' if len(reps) != 1 else ''} between {a:.2f}s and {b:.2f}s ({result['how']})"]
    for n, r in enumerate(reps, 1):
        lines.append(f"  rep {n}: {r.start:6.2f}s to {r.end:6.2f}s  ({r.seconds:.1f}s, far point at {r.turn:.2f}s, "
                     f"travels {r.depth * 100:.1f}% of the frame)")
    if result.get("note"):
        lines.append("  note: " + result["note"])
    return "\n".join(lines)

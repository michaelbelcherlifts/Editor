"""Reading a lift from the body: which lift it is, where each rep starts, turns and ends, and the idle time
around the set (walking up, unracking, the walkout, setting up, racking), read from the body's joints.

This is the second way `stylebrain reps` finds reps (`--method pose`). The first (`reps.py`) follows the
bar's movement in the picture and is right on side-on bench sets, but it fails when the bar travels
little in the picture (a bench filmed from the foot end) and it cannot tell a squat from a deadlift.
The body model sees the lifter's joints from any side, so it can.

How it works:

1. `bodypose` reads the main person's joints ten times a second.
2. The lift is read from how the body is held: lying down is a bench; standing with the hands by the
   shoulders is a squat; standing with the arms hanging is a deadlift. A deadlift is sumo when the feet
   are wide and the hands are inside the knees, conventional when the hands are outside the knees.
3. One line of height follows the bar for that lift: the hands against the shoulders for a bench, the
   shoulders for a squat (the bar is on them), the hands for a deadlift. Its movement goes through the
   same rep finder as the bar method (`reps.find_reps`): a move one way and a move back of about the
   same size, with stillness ending a move.
4. Each rep is split into its phases (down, pause, up for a bench or a squat; pull, lockout, down for a
   deadlift), and the time outside the reps is labelled: `setup` before the first rep (walking up, the
   unrack or the walkout, the grip), `rest` between reps, `after` (racking, dropping the bar, walking
   off), and `empty` where nobody is in the picture. `trim` suggests where a cut could start and end so
   the set keeps a short lead-in and every rep whole.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from . import bodypose as B
from .reps import PER_SECOND as _FLOW_RATE, Rep, find_reps  # noqa: F401

LIFTS = ("bench", "squat", "deadlift", "sumo")
VISIBLE = 0.5          # joints the model is less sure of than this are ignored
LYING = 55.0           # the torso is more than this many degrees from upright: a bench
HANDS_HIGH = 0.6       # hands within this many torso lengths below the shoulders: the bar is on the back
LEAD = 0.6             # seconds kept before the first rep and after the last when trimming
STILL = 0.04           # a stretch moving less than this (torso lengths a second) is a pause
LONG_REST = 2.0        # a rest between reps longer than this is worth knowing about


@dataclass(frozen=True)
class Phase:
    name: str
    start: float
    end: float


@dataclass(frozen=True)
class Idle:
    kind: str           # setup, rest, after, empty
    start: float
    end: float
    what: str = ""      # what is happening, when it can be told (walkout, unrack, grip ...)

    @property
    def seconds(self) -> float:
        return round(self.end - self.start, 2)


# ---------------------------------------------------------------- lines read from the joints

def _pick(track: B.Track, a: int, b: int, axis: int):
    """One coordinate of a pair of joints (left and right), weighted by how visible each is."""
    import numpy as np
    out = np.full(len(track.image), np.nan)
    for i, p in enumerate(track.image):
        if p is None:
            continue
        w = np.clip(p[[a, b], 3] - VISIBLE + 0.1, 0, None)
        if w.sum() <= 0:
            continue
        out[i] = float((p[[a, b], axis] * w).sum() / w.sum())
    return out


def _median_filter(x, n: int = 3):
    import numpy as np
    x = np.asarray(x, float)
    if len(x) < n:
        return x
    pad = n // 2
    padded = np.concatenate([np.full(pad, x[0]), x, np.full(pad, x[-1])])
    win = np.lib.stride_tricks.sliding_window_view(padded, n)
    import warnings
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(win, axis=1)


def lines(track: B.Track) -> dict:
    """The lines the lift is read from, one value per frame, NaN where the person was not seen.
    Heights are shares of the frame height (down is +). `torso` is the torso length in the same units,
    `tilt` the torso's angle from upright in degrees."""
    import numpy as np
    aspect = (track.width / track.height) if track.height else 1.0
    out = {}
    for name, (a, b) in {"shoulder": (B.L_SHOULDER, B.R_SHOULDER), "hip": (B.L_HIP, B.R_HIP),
                         "wrist": (B.L_WRIST, B.R_WRIST), "knee": (B.L_KNEE, B.R_KNEE),
                         "ankle": (B.L_ANKLE, B.R_ANKLE), "elbow": (B.L_ELBOW, B.R_ELBOW)}.items():
        out[name + "_y"] = B.fill(_median_filter(_pick(track, a, b, 1)), max(5, int(track.per_second)))
        out[name + "_x"] = B.fill(_median_filter(_pick(track, a, b, 0)), max(5, int(track.per_second))) * aspect
    dx = out["shoulder_x"] - out["hip_x"]
    dy = out["shoulder_y"] - out["hip_y"]
    out["torso"] = np.hypot(dx, dy)
    with np.errstate(invalid="ignore"):
        out["tilt"] = np.degrees(np.arctan2(np.abs(dx), np.abs(dy)))
    out["hands"] = out["wrist_y"] - out["shoulder_y"]           # + when the hands are below the shoulders
    # The torso's angle from upright in 3D (the model's joints in metres): a bench filmed from the head or
    # foot end looks upright in the picture, but the torso points along the camera's line.
    t3 = np.full(len(track.world), np.nan)
    for i, w in enumerate(track.world):
        if w is None:
            continue
        v = (w[B.L_SHOULDER] + w[B.R_SHOULDER]) / 2 - (w[B.L_HIP] + w[B.R_HIP]) / 2
        t3[i] = np.degrees(np.arctan2(np.hypot(v[0], v[2]), abs(v[1])))
    out["tilt3d"] = B.fill(_median_filter(t3), max(5, int(track.per_second)))
    return out


def _world_widths(track: B.Track, frames) -> dict:
    """How wide the feet, knees and hands are against the shoulders, from the 3D joints (metres around
    the hips), at the given frames. The median over those frames."""
    import numpy as np

    def dist(w, a, b):
        return float(np.linalg.norm(w[a] - w[b]))
    feet, hands_in = [], []
    for i in frames:
        w = track.world[i] if 0 <= i < len(track.world) else None
        p = track.image[i] if 0 <= i < len(track.image) else None
        if w is None or p is None:
            continue
        shoulders = dist(w, B.L_SHOULDER, B.R_SHOULDER)
        if shoulders < 0.15:
            continue
        feet.append(dist(w, B.L_ANKLE, B.R_ANKLE) / shoulders)
        hands_in.append(dist(w, B.L_WRIST, B.R_WRIST) - dist(w, B.L_KNEE, B.R_KNEE))
    if not feet:
        return {}
    return {"feet": round(float(np.median(feet)), 2), "hands_minus_knees": round(float(np.median(hands_in)), 3)}


# ---------------------------------------------------------------- which lift

def which_lift(track: B.Track, ln: dict | None = None, frames=None) -> tuple[str, dict]:
    """The lift in a clip (bench, squat, deadlift or sumo) and what it was told from. `frames` limits
    the reading to part of the clip (the reps, once they are known)."""
    import numpy as np
    ln = ln or lines(track)
    idx = np.arange(len(ln["tilt"])) if frames is None else np.asarray(frames, int)
    idx = idx[~np.isnan(ln["tilt"][idx])] if len(idx) else idx
    if len(idx) == 0:
        return "", {"why": "nobody was seen clearly enough"}
    tilt = float(np.nanmedian(ln["tilt"][idx]))
    torso = float(np.nanmedian(ln["torso"][idx]))
    why = {"tilt": round(tilt, 1)}
    if tilt > LYING:
        return "bench", why | {"why": "lying down"}
    # Standing: where the hands are held, read at the top (the frames where the shoulders are highest).
    shoulder = ln["shoulder_y"][idx]
    top = idx[shoulder <= np.nanpercentile(shoulder, 30)]
    hands = float(np.nanmedian(ln["hands"][top])) / max(torso, 1e-6)
    why["hands_below_shoulders"] = round(hands, 2)
    if hands < HANDS_HIGH:
        return "squat", why | {"why": "standing with the hands by the shoulders"}
    # A deadlift: sumo or conventional, read at the bottom (the frames where the hands are lowest).
    wrist = ln["wrist_y"][idx]
    bottom = idx[wrist >= np.nanpercentile(wrist, 70)]
    widths = _world_widths(track, bottom)
    why |= widths
    # Measured on 37 public deadlift and sumo clips: sumo stances are 1.3 to 2.3 shoulder widths with the
    # hands inside the knees; conventional are 0.4 to 1.2 with the hands outside. Filmed side-on, both
    # look narrow and the hands overlap the knees, so there it cannot be told and conventional is assumed.
    if widths and ((widths["feet"] >= 1.3 and widths["hands_minus_knees"] < 0.06)
                   or (widths["feet"] >= 1.0 and widths["hands_minus_knees"] < -0.1)):
        return "sumo", why | {"why": "arms hanging; feet wide and hands inside the knees"}
    if widths and widths["feet"] < 1.2 and widths["hands_minus_knees"] > 0.06:
        return "deadlift", why | {"why": "arms hanging; hands outside the knees"}
    if widths:
        why["unsure"] = "sumo or conventional cannot be told from this angle; read as conventional"
    return "deadlift", why | {"why": "arms hanging; hands outside the knees"}


def bar_line(lift: str, ln: dict):
    """The height that follows the bar for a lift (down is +)."""
    if lift == "bench":
        return ln["hands"]           # the hands come down to the chest and back, against the shoulders
    if lift == "squat":
        return ln["shoulder_y"]      # the bar sits on the shoulders
    return ln["wrist_y"]             # deadlifts: the hands hold the bar


# ---------------------------------------------------------------- reps, phases and idle time

def _speed(y, per_second: float):
    import numpy as np
    y = np.asarray(y, float)
    known = ~np.isnan(y)
    if known.sum() < 3:
        return np.zeros(len(y))
    y = np.interp(np.arange(len(y)), np.flatnonzero(known), y[known])
    v = np.gradient(y) * per_second
    v[~known] = 0.0                 # no movement is read where the person was not seen
    return v


def phases(rep: Rep, lift: str, times, y, torso: float) -> list[Phase]:
    """A rep split into its parts. A stretch at the far point where the bar hardly moves is a pause
    (a paused bench, a held lockout)."""
    import numpy as np
    t = np.asarray(times, float)
    near = np.flatnonzero((t >= rep.start) & (t <= rep.end))
    out_name, far_name, back_name = (("pull", "lockout", "down") if lift in ("deadlift", "sumo")
                                     else ("down", "pause", "up"))
    if len(near) < 3:
        return [Phase(out_name, rep.start, rep.turn), Phase(back_name, rep.turn, rep.end)]
    v = np.abs(np.gradient(np.asarray(y, float)[near])) * (1 / max(t[1] - t[0], 1e-6)) / max(torso, 1e-6)
    turn_i = int(np.argmin(np.abs(t[near] - rep.turn)))
    a = b = turn_i
    while a > 0 and v[a - 1] < STILL * 3:
        a -= 1
    while b < len(near) - 1 and v[b + 1] < STILL * 3:
        b += 1
    pa, pb = float(t[near][a]), float(t[near][b])
    if pb - pa >= 0.4:
        return [Phase(out_name, rep.start, round(pa, 2)), Phase(far_name, round(pa, 2), round(pb, 2)),
                Phase(back_name, round(pb, 2), rep.end)]
    return [Phase(out_name, rep.start, rep.turn), Phase(back_name, rep.turn, rep.end)]


def _what_before(lift: str, ln: dict, times, a: float, b: float) -> str:
    """What happens before the first rep, when it can be told from the joints."""
    import numpy as np
    t = np.asarray(times, float)
    k = (t >= a) & (t <= b)
    if k.sum() < 3:
        return ""
    torso = float(np.nanmedian(ln["torso"][k])) or 1.0
    # Walking shows as the hips moving across the picture, or the body growing or shrinking (walking
    # toward or away from the camera).
    sideways = max(float(np.nanmax(ln["hip_x"][k]) - np.nanmin(ln["hip_x"][k])) / torso,
                   float(np.nanpercentile(ln["torso"][k], 90) / max(np.nanpercentile(ln["torso"][k], 10), 1e-6)) - 1)
    if lift == "squat":
        return "unrack and walkout" if sideways > 0.3 else "unrack"
    if lift == "bench":
        return "lying down, grip and unrack"
    return "walking up and setting up" if sideways > 0.6 else "setting up"


def idle_time(reps: list[Rep], lift: str, ln: dict, times, seen) -> list[Idle]:
    """The stretches outside the reps, labelled."""
    import numpy as np
    t = np.asarray(times, float)
    if len(t) == 0:
        return []
    first, last = float(t[0]), float(t[-1])
    out: list[Idle] = []

    def add(kind, a, b, what=""):
        if b - a >= 0.3:
            out.append(Idle(kind, round(a, 2), round(b, 2), what))

    # Nobody in the picture for more than a second.
    gone = ~np.asarray(seen, bool)
    k = 0
    while k < len(t):
        if gone[k]:
            j = k
            while j + 1 < len(t) and gone[j + 1]:
                j += 1
            if t[j] - t[k] >= 1.0:
                add("empty", float(t[k]), float(t[j]))
            k = j + 1
        else:
            k += 1
    if not reps:
        return sorted(out, key=lambda x: x.start)
    add("setup", first, reps[0].start, _what_before(lift, ln, t, first, reps[0].start))
    for x, y in zip(reps, reps[1:]):
        add("rest", x.end, y.start, "long rest" if y.start - x.end > LONG_REST else "")
    add("after", reps[-1].end, last, "rack and walk off" if lift in ("squat", "bench") else "bar down and walk off")
    return sorted(out, key=lambda x: x.start)


def trim(reps: list[Rep], times, lead: float = LEAD) -> tuple[float, float] | None:
    """Where a cut of the set could start and end: a short lead-in, every rep whole, a short tail."""
    if not reps:
        return None
    return round(max(float(times[0]), reps[0].start - lead), 2), round(min(float(times[-1]), reps[-1].end + lead), 2)


def shot_cuts(track: B.Track, ln: dict, seen):
    """Frames where the picture cuts: the body's place across the frame or its size changes and stays
    changed (an edit's cut, a new camera angle, another person taken for the lifter). The model's joints
    flicker when the bar or plates hide them, so only a change that holds for a second each side
    counts. A rep never spans one."""
    import numpy as np
    n = len(track.image)
    cut = np.zeros(n, bool)
    w = max(3, int(round(track.per_second * 1.0)))
    x = (ln["shoulder_x"] + ln["hip_x"]) / 2
    size = ln["torso"]
    for i in range(w, n - w + 1):
        before, after = slice(i - w, i), slice(i, i + w)
        if seen[before].mean() < 0.6 or seen[after].mean() < 0.6:
            continue
        sb, sa = np.nanmedian(size[before]), np.nanmedian(size[after])
        if not (sb > 0 and sa > 0):
            continue
        moved = abs(np.nanmedian(x[after]) - np.nanmedian(x[before])) / max(sb, sa)
        grew = max(sa, sb) / min(sa, sb)
        if moved > 0.6 or grew > 1.4:
            cut[i] = True
    # One cut is one frame: keep the first frame of each run.
    return cut & ~np.concatenate([[False], cut[:-1]])


def _steady(x, seconds_n: int = 21):
    """A slowly changing version of a line (rolling median), for the body's size: the torso looks
    shorter for a moment when a joint is hidden, which must not look like the bar moving."""
    import numpy as np
    x = np.asarray(x, float)
    out = _median_filter(x, seconds_n)
    known = ~np.isnan(out)
    if known.any() and not known.all():
        out = np.interp(np.arange(len(x)), np.flatnonzero(known), out[known])
    return out


FAMILIES = {"bench": "bench", "squat": "squat", "pull": "deadlift"}
MIN_TRAVEL = {"bench": 0.25, "squat": 0.3, "deadlift": 0.45}   # torso lengths the bar must travel in a rep


def _posture_ok(lift: str, ln: dict, k) -> bool:
    """Whether a rep's body is held the way this lift holds it, from the rep's typical (median) tilt and
    hand height: the joints flicker for a frame or two when plates or the bar hide them."""
    import numpy as np
    size = _steady(ln["torso"])[k]
    tilt = float(np.nanmedian(ln["tilt"][k]))
    tilt3d = float(np.nanmedian(ln["tilt3d"][k]))
    hands = float(np.nanmedian(ln["hands"][k] / size))
    if np.isnan(tilt) or np.isnan(hands):
        return False
    lying = tilt > LYING or tilt3d > 65
    if lift == "bench":
        return lying and hands < 0.2               # the arms press up: the hands are above the shoulders
    if lift == "squat":
        return not lying and hands < HANDS_HIGH
    return tilt <= 80 and hands > HANDS_HIGH        # a pull: the hands hang below the chest


def candidates(times, speed, per_second: float, lift: str) -> list[Rep]:
    """Every rep-shaped stretch in a line (torso lengths, + is down): a move the lift's way out (down for a
    bench or a squat, up for a deadlift) and a move back of about the same size, with at most a long
    pause between. Unlike `reps.find_reps` this keeps every one, not only the longest run, so a walk-in
    or a setup that looks like a rep can be thrown out without losing the set."""
    from .reps import LONGEST_PAUSE, moves
    out_sign = -1 if lift in ("deadlift", "sumo") else 1
    from .reps import Move
    found = []
    for m in moves(speed, per_second, floor=0.15):
        # A move that stalls for a moment (a sticking point, a joint hidden at the chest) is still one move.
        if found and (found[-1].travel > 0) == (m.travel > 0) and (m.first - found[-1].last) / per_second <= 1.0:
            found[-1] = Move(found[-1].first, m.last, found[-1].travel + m.travel)
        else:
            found.append(m)
    floor = 0.6 * MIN_TRAVEL[lift if lift in MIN_TRAVEL else "deadlift"]
    found = [m for m in found if abs(m.travel) >= floor]
    reps = []
    for a, b in zip(found, found[1:]):
        if (a.travel > 0) != (out_sign > 0) or (b.travel > 0) == (a.travel > 0):
            continue
        small, big = sorted((abs(a.travel), abs(b.travel)))
        if small < 0.5 * big or (b.first - a.last) / per_second > LONGEST_PAUSE:
            continue
        start = max(float(times[a.first]) - 0.12, float(times[0]))
        end = min(float(times[b.last]) + 0.12, float(times[-1]))
        turn = (float(times[a.last]) + float(times[b.first])) / 2
        reps.append(Rep(round(start, 2), round(turn, 2), round(end, 2), round((small + big) / 2, 3)))
    return reps


def consistent(reps: list[Rep]) -> list[Rep]:
    """Reps of one set travel about as far as each other: drop any under half the typical one."""
    if len(reps) < 3:
        return reps
    typical = sorted(r.depth for r in reps)[len(reps) // 2]
    return [r for r in reps if r.depth >= 0.5 * typical]


def check_reps(found: list[Rep], lift: str, ln: dict, t, seen, cuts) -> tuple[list[Rep], list[str]]:
    """Keep only the reps that look like this lift: the lifter seen and held in the lift's position, the
    bar travelling far enough against the body's size, no walking, and no cut in the picture inside.
    Returns the kept reps and why each other one was dropped."""
    import numpy as np
    kept, why = [], []
    for r in found:
        k = (t >= r.start) & (t <= r.end)
        if not k.any():
            continue
        torso = float(np.nanmedian(_steady(ln["torso"])[k]))
        y = bar_line(lift, ln)[k]
        travel = (float(np.nanmax(y) - np.nanmin(y)) / torso) if torso else 0.0
        drift = (float(np.nanmax(ln["hip_x"][k]) - np.nanmin(ln["hip_x"][k])) / torso) if torso else 9.0
        reason = ""
        if seen[k].mean() < 0.6:
            reason = "lifter not seen"
        elif travel < MIN_TRAVEL[lift]:
            reason = f"too small ({travel:.2f} torso lengths)"
        elif lift != "bench" and drift > 0.6:
            reason = "walking"
        elif not _posture_ok(lift, ln, k):
            reason = "body not held like a " + lift
        if reason:
            why.append(f"{r.start:.2f}-{r.end:.2f}s: {reason}")
        else:
            kept.append(r)
    return kept, why


def read_lift(track: B.Track, lift: str | None = None, between: tuple[float, float] | None = None) -> dict:
    """Everything about the lift in a clip from its joints: the lift, the reps and their phases, the idle
    time and a suggested trim. `lift` skips telling which lift it is.

    Every lift is tried: its bar line is read for reps, and the reps are kept only where the body is held
    like that lift (`check_reps`). The lift with the most kept reps wins; a deadlift is then told sumo or
    conventional from the stance and grip in its reps."""
    import numpy as np

    ln = lines(track)
    t = np.asarray(track.times, float)
    keep = ((t >= between[0] - 0.5) & (t <= between[1] + 0.5)) if between else np.ones(len(t), bool)
    seen = np.array([p is not None for p in track.image]) & ~np.isnan(ln["shoulder_y"]) & ~np.isnan(ln["torso"])
    if not (seen & keep).any():
        return {"lift": "", "reps": [], "phases": [], "idle": [], "trim": None,
                "note": "No lifter was seen clearly enough to read the lift."}
    sp = track.per_second
    cuts = shot_cuts(track, ln, seen)
    tk = t[keep]
    tries = {}
    wanted = [lift if lift in ("bench", "squat") else "deadlift"] if lift else ["bench", "squat", "deadlift"]
    size = _steady(ln["torso"])
    # How much of the clip the person spends lying down: a bench is not looked for in a clip of someone
    # standing, nor a squat or pull in a clip of someone lying on a bench.
    k = keep & seen
    lying = float(np.mean((ln["tilt"][k] > LYING) | (ln["tilt3d"][k] > 65))) if k.any() else 0.0
    if not lift:
        wanted = [n for n in wanted if (n == "bench" and lying >= 0.25) or (n != "bench" and lying <= 0.75)] or wanted
    for name in wanted:
        line = bar_line(name, ln) / size                      # in torso lengths: a camera cut-in does not move the bar
        v = _speed(line[keep], sp)
        v[cuts[keep]] = 0.0
        found = candidates(tk, v, sp, name)
        kept, dropped = check_reps(found, name, ln, t, seen, cuts)
        tries[name] = (consistent(kept), dropped, found)
    best = max(tries, key=lambda n: (len(tries[n][0]), sum(r.depth for r in tries[n][0])))
    found, dropped, raw = tries[best]
    told = {"why": "given"} if lift else {"why": f"most reps held like a {best}",
                                           "tried": {n: len(v[0]) for n, v in tries.items()},
                                           "lying": round(lying, 2)}
    name = best
    if best == "deadlift":
        if lift in ("deadlift", "sumo"):
            name = lift
        elif found:
            in_reps = np.flatnonzero(np.any([(t >= r.start) & (t <= r.end) for r in found], axis=0) & seen)
            kind, why = which_lift(track, ln, in_reps)
            name = "sumo" if kind == "sumo" else "deadlift"
            told |= {k: v for k, v in why.items() if k != "why"}
    if not found and not lift:
        name = ""
    y = bar_line(best, ln)
    torso = float(np.nanmedian(ln["torso"][seen]))
    result = {
        "lift": name,
        "told_from": told,
        # Depth is measured in torso lengths; it is reported as a share of the frame height like the bar method.
        "reps": [asdict(r) | {"depth": round(r.depth * torso, 4)} for r in found],
        "phases": [[asdict(p) for p in phases(r, name, t, y, torso)] for r in found],
        "idle": [asdict(x) | {"seconds": x.seconds} for x in idle_time(found, name, ln, tk, seen[keep])],
        "trim": trim(found, tk),
        "seen": round(float(seen[keep].mean()), 2),
        "dropped": dropped,
        "cuts": int(cuts[keep].sum()),
    }
    notes = []
    if result["seen"] < 0.6:
        notes.append(f"UNSURE: the lifter was seen in only {round(result['seen'] * 100)}% of the frames.")
    if result["cuts"] >= 3:
        notes.append(f"UNSURE: the picture cuts {result['cuts']} times; this looks like an edited video, not one set.")
    if not found:
        notes.append("No rep was found from the body. Try --method flow, or --between around the set.")
    elif len(found) == 1 and not between:
        notes.append("UNSURE: one rep found with nothing to compare it to. Check it on the sheet.")
    if notes:
        result["note"] = " ".join(notes)
    return result


# ---------------------------------------------------------------- the `reps` command's body method

def measure(video: str, between: tuple[float, float] | None = None, lift: str | None = None,
            base: str = ".") -> dict:
    """Reps from the body, in the same shape `reps.measure` gives, plus the lift, phases, idle and trim."""
    track = B.load(video, base=base)
    out = read_lift(track, lift, between)
    reps = out.pop("reps")
    result = {"video": str(video), "how": f"the body's joints ({out['lift'] or 'no lift'})", "reps": reps,
              "set": [reps[0]["start"], reps[-1]["end"]] if reps else None, **out}
    if reps:
        depths = [r["depth"] for r in reps]
        if max(depths) > 2.2 * min(depths):
            result["note"] = (result.get("note", "") + " One rep travels much less than the others: check it "
                              "on the sheet.").strip()
    result["unsure"] = "UNSURE" in result.get("note", "")
    return result


def describe(result: dict) -> list[str]:
    """Extra lines for the `reps` report: the lift, each rep's phases, the idle time and the trim."""
    lines = []
    if result.get("lift"):
        why = (result.get("told_from") or {}).get("why", "")
        lines.append(f"  lift: {result['lift']}" + (f" ({why})" if why else ""))
    for n, ph in enumerate(result.get("phases") or [], 1):
        lines.append(f"  rep {n} phases: " + ", ".join(f"{p['name']} {p['start']:.2f}-{p['end']:.2f}s" for p in ph))
    for x in result.get("idle") or []:
        lines.append(f"  idle {x['kind']}: {x['start']:.2f}-{x['end']:.2f}s ({x['seconds']:.1f}s)"
                     + (f", {x['what']}" if x.get("what") else ""))
    if result.get("trim"):
        a, b = result["trim"]
        lines.append(f"  trim: the set fits in {a:.2f}-{b:.2f}s with every rep whole")
    return lines

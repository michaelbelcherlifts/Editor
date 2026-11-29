import pytest

np = pytest.importorskip("numpy")

from stylebrain import bodypose as B  # noqa: E402
from stylebrain import lifts  # noqa: E402


def frame(shoulder, hip, wrist, knee, ankle, x=0.5, lying=False, feet=0.8, hands=0.45, knees=0.5):
    """One person's joints. Heights are shares of the frame height; standing unless `lying` (then the
    torso runs left to right at the shoulder height). `feet`, `hands`, `knees` are the widths in the 3D
    joints, against shoulders 0.4 m apart."""
    img = np.zeros((B.COUNT, 4), np.float32)
    img[:, 3] = 0.0
    world = np.zeros((B.COUNT, 3), np.float32)

    def put(pair, px, py, half):
        for k, side in zip(pair, (-1, 1)):
            img[k] = (px, py, 0.0, 0.95)
            world[k] = (side * half / 2, 0, 0)
    if lying:
        put((B.L_SHOULDER, B.R_SHOULDER), x - 0.15, shoulder, 0.4)
        put((B.L_HIP, B.R_HIP), x + 0.15, shoulder, 0.3)
        put((B.L_WRIST, B.R_WRIST), x - 0.15, wrist, hands)
        put((B.L_ELBOW, B.R_ELBOW), x - 0.15, (shoulder + wrist) / 2, hands)
        put((B.L_KNEE, B.R_KNEE), x + 0.35, shoulder - 0.05, knees)
        put((B.L_ANKLE, B.R_ANKLE), x + 0.45, shoulder + 0.1, feet * 0.4)
    else:
        put((B.L_SHOULDER, B.R_SHOULDER), x, shoulder, 0.4)
        put((B.L_HIP, B.R_HIP), x + 0.03, hip, 0.3)
        put((B.L_WRIST, B.R_WRIST), x, wrist, hands)
        put((B.L_ELBOW, B.R_ELBOW), x, (shoulder + wrist) / 2, hands)
        put((B.L_KNEE, B.R_KNEE), x - 0.02, knee, knees)
        put((B.L_ANKLE, B.R_ANKLE), x, ankle, feet * 0.4)
    return img, world


def track(frames, per_second=10.0):
    return B.Track("clip.mp4", [round(i / per_second, 3) for i in range(len(frames))],
                   [f[0] if f else None for f in frames], [f[1] if f else None for f in frames], 1080, 1920, per_second)


def wave(lead, count, out, back, rest, tail, per_second=10.0):
    """A 0..1 line: 0 at the hold, 1 at the far point, with `count` reps; and the true (start, end)."""
    v, marks = [], []
    v += [0.0] * int(lead * per_second)
    for _ in range(count):
        a = len(v) / per_second
        v += list(np.linspace(0, 1, int(out * per_second)))
        v += list(np.linspace(1, 0, int(back * per_second)))
        marks.append((a, len(v) / per_second))
        v += [0.0] * int(rest * per_second)
    v += [0.0] * int(tail * per_second)
    return np.array(v), marks


def squat(count=3):
    s, marks = wave(4, count, 1.4, 1.2, 1.0, 3)
    frames = []
    for k, d in enumerate(s):
        walk = 0.3 * min(k, 20) / 20            # walks back in the first two seconds
        frames.append(frame(0.25 + 0.2 * d, 0.5 + 0.22 * d, 0.27 + 0.2 * d, 0.7 + 0.03 * d, 0.92, x=0.5 - walk))
    return track(frames), marks


def deadlift(sumo=False, count=3):
    s, marks = wave(4, count, 1.2, 1.2, 0.8, 3)
    frames = []
    for d in s:
        up = 1 - d if False else d                 # d: 0 bar on the floor, 1 lockout
        frames.append(frame(0.42 - 0.17 * up, 0.6 - 0.1 * up, 0.82 - 0.27 * up, 0.72, 0.92,
                            feet=1.9 if sumo else 0.8, hands=0.35 if sumo else 0.55, knees=0.6 if sumo else 0.4))
    # A deadlift starts at the floor: shift the hold to the bottom by flipping the wave's meaning.
    return track(frames), marks


def bench(count=4):
    s, marks = wave(5, count, 1.0, 0.8, 0.5, 3)
    return track([frame(0.6, 0.6, 0.35 + 0.18 * d, 0.6, 0.6, lying=True) for d in s]), marks


def close(found, marks, slack=0.35):
    assert len(found) == len(marks)
    for r, (a, b) in zip(found, marks):
        assert abs(r["start"] - a) < slack and abs(r["end"] - b) < slack


def test_each_lift_is_told_apart():
    assert lifts.which_lift(squat()[0])[0] == "squat"
    assert lifts.which_lift(bench()[0])[0] == "bench"
    assert lifts.which_lift(deadlift()[0])[0] == "deadlift"
    assert lifts.which_lift(deadlift(sumo=True)[0])[0] == "sumo"


@pytest.mark.parametrize("make,lift", [(squat, "squat"), (bench, "bench"), (deadlift, "deadlift"),
                                       (lambda: deadlift(sumo=True), "sumo")])
def test_reps_are_found_whole_from_the_body(make, lift):
    t, marks = make()
    out = lifts.read_lift(t)
    assert out["lift"] == lift
    close(out["reps"], marks)
    assert out["trim"][0] <= out["reps"][0]["start"] and out["trim"][1] >= out["reps"][-1]["end"]


def test_idle_time_is_labelled():
    t, marks = squat()
    out = lifts.read_lift(t)
    kinds = [x["kind"] for x in out["idle"]]
    assert kinds[0] == "setup" and kinds[-1] == "after" and kinds.count("rest") == 2
    assert out["idle"][0]["what"] == "unrack and walkout"
    assert out["idle"][0]["end"] == out["reps"][0]["start"]


def test_phases_split_each_rep_and_a_held_lockout_is_seen():
    s, marks = wave(3, 1, 1.0, 1.0, 0, 3)
    s = np.concatenate([s[:40], np.ones(15), s[40:]])        # held at the far point for 1.5 s
    t = track([frame(0.42 - 0.17 * d, 0.6 - 0.1 * d, 0.82 - 0.27 * d, 0.72, 0.92) for d in s])
    out = lifts.read_lift(t, lift="deadlift")
    names = [p["name"] for p in out["phases"][0]]
    assert names == ["pull", "lockout", "down"]
    lock = out["phases"][0][1]
    assert lock["end"] - lock["start"] >= 1.0


def test_frames_without_the_lifter_are_empty_and_noted():
    t, _ = squat()
    t.image[60:90] = [None] * 30
    t.world[60:90] = [None] * 30
    out = lifts.read_lift(t)
    assert any(x["kind"] == "empty" for x in out["idle"])


def test_nobody_seen_gives_a_note_not_a_crash():
    t = track([None] * 50)
    out = lifts.read_lift(t)
    assert out["lift"] == "" and out["reps"] == [] and "note" in out


def test_follow_keeps_the_same_person():
    a = frame(0.3, 0.5, 0.5, 0.7, 0.9, x=0.3)
    b = frame(0.2, 0.55, 0.6, 0.8, 0.98, x=0.75)      # bigger, but appears later
    small_first = [[a]] + [[a, b]] * 5
    picked = B.follow(small_first)
    assert all(abs(p[0][B.L_SHOULDER, 0] - 0.3) < 1e-6 for p in picked)

import shutil

import pytest

np = pytest.importorskip("numpy")

from stylebrain import media, reps  # noqa: E402
from stylebrain.edl import EditList, Segment  # noqa: E402
from stylebrain.reps import Rep  # noqa: E402

FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def lift(per_second=15.0, lead=4.0, count=4, out=1.0, pause=0.3, back=1.0, top=0.6, tail=3.0, travel=0.2,
         first=+1):
    """Up-and-down speed of a bar: still, then `count` reps (out, pause, back), then still.
    `first` is the way the rep starts: +1 down the frame (bench, squat), -1 up (deadlift)."""
    v, marks = [], []

    def add(seconds, speed):
        v.extend([speed] * round(seconds * per_second))
    add(lead, 0.0)
    for _ in range(count):
        start = len(v) / per_second
        add(out, first * travel / out)
        add(pause, 0.0)
        add(back, -first * travel / back)
        marks.append((start, len(v) / per_second))
        add(top, 0.0)
    add(tail, 0.0)
    return np.arange(len(v)) / per_second, np.array(v), marks


def noisy(v, seed=1, size=0.004):
    return v + np.random.default_rng(seed).normal(0, size, len(v))


def test_reps_are_found_whole_whichever_way_the_lift_goes():
    for first in (+1, -1):                        # a bench goes down first, a deadlift comes up first
        t, v, marks = lift(first=first)
        found = reps.find_reps(t, noisy(v))
        assert len(found) == 4
        for r, (a, b) in zip(found, marks):
            assert abs(r.start - a) < 0.3 and abs(r.end - b) < 0.3
            assert r.start < r.turn < r.end and 0.15 < r.depth < 0.25


def test_a_hold_after_the_unrack_is_not_part_of_the_first_rep():
    # The unrack is a small move, then a 4.7s hold (his C0121), then five reps.
    t, v, marks = lift(count=5, lead=6.0)
    v[15:22] = -0.1                               # the bar comes up off the hooks a little at 1s
    found = reps.find_reps(t, noisy(v))
    assert len(found) == 5 and abs(found[0].start - marks[0][0]) < 0.4


def test_a_first_or_last_rep_that_stands_apart_is_dropped():
    def r(a, b, depth=0.07):
        return Rep(a, (a + b) / 2, b, depth)
    bench = [r(41.0, 42.7), r(43.1, 44.7), r(45.1, 46.6), r(47.1, 48.7), r(49.1, 50.8)]
    assert reps.edges(bench + [r(56.1, 57.3)]) == bench            # his C0040: a fake rep 5s after the rack
    squat = [r(47.3, 50.6, 0.15), r(52.4, 55.3, 0.15), r(57.3, 60.5, 0.15)]
    assert reps.edges([r(42.9, 44.5, 0.085)] + squat) == squat     # his C0046: the walkout, shallower, 3s before
    assert reps.edges(squat) == squat
    single = [r(45.1, 48.2, 0.073)]
    assert reps.edges(single + [r(50.75, 51.8, 0.044)]) == single  # his C0098: sitting up after a single
    pair = [r(10.0, 12.0), r(14.5, 16.5)]                          # two real reps with a long breath between
    assert reps.edges(pair) == pair


def test_a_paused_rep_stays_one_rep():
    t, v, marks = lift(count=1, out=0.6, pause=1.5, back=0.5)
    found = reps.find_reps(t, noisy(v))
    assert len(found) == 1
    a, b = marks[0]
    assert abs(found[0].start - a) < 0.4 and abs(found[0].end - b) < 0.4
    assert a + 0.6 <= found[0].turn <= a + 2.1    # the far point is inside the pause


def test_a_rep_that_never_comes_back_is_not_counted_and_stillness_has_none():
    t, v, marks = lift(count=2)
    cut = int((marks[1][0] + 0.8) * 15)           # the clip stops on the way down into rep two
    assert len(reps.find_reps(t[:cut], v[:cut])) == 1
    assert reps.find_reps(t, np.zeros(len(t))) == []


def test_whole_and_broken_say_what_a_cut_loses():
    r = [Rep(10.0, 11.5, 13.0), Rep(13.4, 15.0, 16.5)]
    assert reps.whole(r, 11.0, 14.0) == (10.0, 16.5)
    assert reps.whole(r, 20.0, 22.0) == (20.0, 22.0)
    assert [(n, what) for n, _, what in reps.broken(r, 11.0, 16.5)] == [(1, "the way out")]
    assert reps.broken(r, 12.0, 16.5)[0][2] == "the way out and part of the way back"
    assert reps.broken(r, 10.0, 16.5) == [] and reps.broken(r, 9.9, 13.05) == []
    assert reps.broken(r, 10.0, 14.0)[0][2] == "the far point and the way back"
    assert reps.broken(r, 10.0, 16.0)[0][2] == "the end of the way back"


def test_the_edit_is_checked_against_saved_reps(tmp_path):
    reps.save({"video": "bench.mp4", "reps": [{"start": 10.0, "turn": 11.5, "end": 13.0, "depth": 0.1}]}, tmp_path)
    edit = EditList(fps=30.0, segments=(Segment("bench.mp4", 345, 420), Segment("other.mp4", 0, 60)))
    problems, unmeasured, by_eye = reps.check(edit, tmp_path)
    assert unmeasured == ["other.mp4"] and by_eye == []
    assert len(problems) == 1 and "cuts rep 1" in problems[0] and "whole reps need 10.00-14.00s" in problems[0]
    good = EditList(fps=30.0, segments=(Segment("bench.mp4", 295, 395),))
    assert reps.check(good, tmp_path) == ([], [], [])
    # A clip whose measurement was marked unsure is not called a problem: the times may be what is wrong.
    reps.save({"video": "bench.mp4", "unsure": True,
               "reps": [{"start": 10.0, "turn": 11.5, "end": 13.0, "depth": 0.01}]}, tmp_path)
    problems, _, by_eye = reps.check(edit, tmp_path)
    assert problems == [] and len(by_eye) == 1 and "cuts rep 1" in by_eye[0]


def test_the_unrack_the_walkout_and_the_rack_are_not_reps():
    # His squat C0046: a walkout dip before the set, three reps, then the walk back and down into the rack.
    t, v, marks = lift(count=3, lead=8.0, tail=8.0, out=1.6, back=1.5, top=1.8)
    fps = 15

    def bump(at, seconds, travel):
        n = round(seconds * fps)
        v[round(at * fps): round(at * fps) + n] = travel / seconds
        v[round(at * fps) + n: round(at * fps) + 2 * n] = -travel / seconds
    bump(3.0, 0.5, 0.07)                           # the walkout: down a little and back
    bump(marks[-1][1] + 3.0, 0.6, -0.08)           # the rack: up over the hooks and down
    found = reps.find_reps(t, noisy(v))
    assert len(found) == 3
    for r, (a, b) in zip(found, marks):
        assert abs(r.start - a) < 0.3 and abs(r.end - b) < 0.3
    # After a bench set he sits up: one move much bigger than a rep, never a rep.
    t, v, marks = lift(count=5, tail=8.0)
    at = round((marks[-1][1] + 2.0) * fps)
    v[at: at + 15] = -0.6
    v[at + 30: at + 45] = 0.6
    assert len(reps.find_reps(t, noisy(v))) == 5


def moving_bar(tmp_path, per_second=15, count=4, walker=True, **kw):
    """A small clip: a bar with plates that goes down and up `count` times while someone bigger than the
    bar walks across the frame below it (what fooled the first version on his real clips)."""
    t, v, marks = lift(per_second, count=count, travel=0.12, **kw)
    h, w = 320, 180
    y = 90 + np.cumsum(v) / per_second * h
    rng = np.random.default_rng(3)
    back = rng.integers(30, 70, (h, w)).astype(np.uint8)          # a still, textured gym
    frames = np.repeat(np.repeat(back[None, :, :, None], len(v), 0), 3, 3)
    plate = rng.integers(120, 255, (36, 30)).astype(np.uint8)
    body = rng.integers(90, 200, (90, 34)).astype(np.uint8)
    for i in range(len(v)):
        top = int(round(y[i]))
        frames[i, top + 15: top + 21, 20:160] = 230               # the bar
        frames[i, top: top + 36, 100:130] = plate[..., None]      # the plates
        if walker:
            x = int(i / len(v) * (w - 34))
            frames[i, 215:305, x: x + 34] = body[..., None]
    raw = tmp_path / "raw.rgb"
    raw.write_bytes(frames.tobytes())
    out = tmp_path / "set.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r",
               str(per_second), "-i", str(raw), "-pix_fmt", "yuv420p", "-r", "30", str(out)])
    return out, marks


@FFMPEG
def test_a_set_is_found_in_a_clip_with_someone_walking_through(tmp_path):
    pytest.importorskip("cv2")
    clip, marks = moving_bar(tmp_path)
    result = reps.measure(str(clip))
    found = [Rep(**r) for r in result["reps"]]
    assert len(found) == 4 and result["how"] == "up-and-down movement"
    for r, (a, b) in zip(found, marks):
        assert abs(r.start - a) < 0.5 and abs(r.end - b) < 0.5 and 0.08 < r.depth < 0.16
    assert result["where"][1] < 0.6                                # it read the bar, not the walker's feet
    assert "4 reps between" in reps.text(result) and "note" not in result
    saved = reps.save(result, tmp_path)
    assert saved.exists() and len(reps.saved(str(clip), tmp_path)) == 4
    sheet = reps.sheet(str(clip), found, tmp_path / "sheet.jpg")
    assert sheet.exists() and media.info(str(sheet)).width == 600


@FFMPEG
def test_a_paused_single_is_found_in_a_stretch_and_a_box(tmp_path):
    pytest.importorskip("cv2")
    clip, marks = moving_bar(tmp_path, count=1, walker=False, out=0.6, pause=1.5, back=0.6)
    a, b = marks[0]
    result = reps.measure(str(clip), between=(a - 1.5, b + 1.5), box=(0.05, 0.15, 0.95, 0.7))
    assert len(result["reps"]) == 1 and "box you gave" in result["how"] and "stretch you gave" in result["how"]
    assert abs(result["reps"][0]["start"] - a) < 0.5 and abs(result["reps"][0]["end"] - b) < 0.5
    alone = reps.measure(str(clip))                                # with nothing to compare it to, it says so
    assert len(alone["reps"]) == 1 and "UNSURE" in alone["note"]
    with pytest.raises(Exception, match="--box"):
        reps.measure(str(clip), box=(0.9, 0.1, 0.2, 0.5))


@FFMPEG
def test_reps_and_rep_check_from_the_command_line(tmp_path, monkeypatch, capsys):
    pytest.importorskip("cv2")
    from stylebrain.cli import main
    clip, marks = moving_bar(tmp_path)
    monkeypatch.chdir(tmp_path)
    main(["reps", str(clip), "--sheet", "sheet.jpg", "--box", "0,0,1,0.7"])
    out = capsys.readouterr().out
    assert "4 reps between" in out and "check sheet" in out and "in the box you gave" in out
    with pytest.raises(SystemExit):
        main(["reps", str(clip), "--box", "0.2,0.5"])
    capsys.readouterr()
    main(["new", "bench", "--source", str(clip)])
    main(["rep-check"])
    assert "No measured rep is cut into." in capsys.readouterr().out
    a = marks[0][0] + 1.5                         # a cut that starts after the far point of rep one
    main(["cut", "0", f"{a:.2f}"])
    with pytest.raises(SystemExit):
        main(["rep-check"])
    assert "cuts rep 1" in capsys.readouterr().out


def test_dead_air_after_the_last_rep_is_listed_and_trimmed(tmp_path, monkeypatch, capsys):
    # His three-gyms v3: piece two held the re-rack for a second after the second rep.
    from stylebrain.cli import main
    monkeypatch.chdir(tmp_path)
    for name in ("a.mp4", "b.mp4"):
        (tmp_path / name).write_bytes(b"")
    reps.save({"video": "a.mp4", "reps": [{"start": 2.0, "turn": 3.0, "end": 4.0, "depth": 0.07},
                                          {"start": 4.4, "turn": 5.4, "end": 6.4, "depth": 0.07}]}, tmp_path)
    edit = EditList(fps=30.0, segments=(Segment("a.mp4", 30, 240), Segment("b.mp4", 0, 60)))   # a: 1.0s to 8.0s
    found = reps.idle(edit, tmp_path)
    assert [(n, a, b) for n, a, b, _ in found] == [(1, 172, 210)] and "runs 1.60s past" in found[0][3]
    assert reps.idle(EditList(fps=30.0, segments=(Segment("a.mp4", 30, 200),)), tmp_path) == []   # 0.27s is a held lockout
    reps.save({"video": "a.mp4", "unsure": True, "reps": [{"start": 2.0, "turn": 3.0, "end": 4.0, "depth": 0.01}]},
              tmp_path / "x")
    assert reps.idle(edit, tmp_path / "x") == []                 # never trims on times that were marked unsure
    main(["new", "t", "--source", "a.mp4", "--fps", "30", "--frames", "300"])
    main(["cut", "0", "1"])
    capsys.readouterr()
    main(["rep-check"])
    out = capsys.readouterr().out
    assert "dead air: piece 1 (a.mp4) runs 3.60s past" in out and "rep-trim" in out
    main(["rep-trim"])
    out = capsys.readouterr().out
    assert "trimmed: piece 1" in out and "end 1 piece(s) at lockout" in out
    from stylebrain.cli import _store
    import argparse
    after = _store(argparse.Namespace(project=None)).load()
    assert after.duration == round(5.75 * 30)                    # 1.0s to 6.75s: both reps and a held lockout
    main(["rep-check"])
    assert "dead air" not in capsys.readouterr().out
    main(["rep-trim"])
    assert "Nothing to trim" in capsys.readouterr().out

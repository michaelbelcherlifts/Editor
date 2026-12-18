import pytest

from stylebrain import sprint


def run_cols(n=400, w=100, start=60, speed=0.5, body=4, left=False):
    """A still scene, then a body `body` columns wide moving from x=10 (or 90) at `speed` columns a frame."""
    cols = []
    for i in range(n):
        c = [0] * w
        if i >= start:
            x = int(10 + (i - start) * speed) if not left else int(90 - (i - start) * speed)
            for k in range(body):
                if 0 <= x - k < w:
                    c[x - k] = 12
        cols.append(c)
    return cols


def test_times_a_run_left_to_right():
    r = sprint.time_run(run_cols(), 60.0, 0.10, 0.90)
    # 79 columns at half a column a frame is about 158 frames
    assert r["start_frame"] == 60
    assert 155 <= r["finish_frame"] - r["start_frame"] <= 162
    assert r["seconds"] == pytest.approx(2.63, abs=0.06)
    assert r["plus_minus"] == pytest.approx(1 / 60, abs=0.001)
    assert "video timed" in r["method"]


def test_times_a_run_right_to_left():
    r = sprint.time_run(run_cols(left=True), 60.0, 0.90, 0.10)
    assert r["start_frame"] == 60 and r["seconds"] == pytest.approx(2.6, abs=0.1)


def test_one_flicker_does_not_start_the_clock():
    cols = run_cols()
    cols[20][10] = cols[20][11] = 12
    assert sprint.time_run(cols, 60.0, 0.10, 0.90)["start_frame"] == 60


def test_says_so_when_he_never_finishes_or_never_starts():
    with pytest.raises(sprint.SprintError, match="finish line"):
        sprint.time_run(run_cols(n=120), 60.0, 0.10, 0.90)
    with pytest.raises(sprint.SprintError, match="start line"):
        sprint.time_run([[0] * 100 for _ in range(50)], 60.0, 0.10, 0.90)
    with pytest.raises(sprint.SprintError, match="too close"):
        sprint.time_run(run_cols(), 60.0, 0.45, 0.55)


def test_low_frame_rate_is_called_out():
    r = sprint.time_run(run_cols(), 30.0, 0.10, 0.90)
    assert "60 or more" in sprint.format_result(r)

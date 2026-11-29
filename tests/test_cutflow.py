import numpy as np

from stylebrain import cutflow
from stylebrain.edl import EditList, Segment


def _reader(moving: dict):
    """Frames whose change per frame is `moving[source]` levels everywhere."""
    def read(path, start, end):
        n = max(2, round((end - start) * 30))
        step = moving[path]
        return np.stack([np.full((4, 4, 3), (i * step) % 250, np.uint8) for i in range(n)])
    return read


def test_still_and_moving_cuts_are_told_apart():
    speeds = {"/v/a.mov": 1, "/v/b.mov": 1, "/v/c.mov": 10, "/v/d.mov": 30, "/v/e.mov": 30}
    edit = EditList(fps=30.0, segments=tuple(Segment(p, 0, 30) for p in speeds))
    found = cutflow.motion_at_cuts(edit, reader=_reader(speeds))
    assert [c.at for c in found] == [30, 60, 90, 120]
    assert found[0].kind == "still"            # a still shot cut to a still shot
    assert found[1].kind == "into motion"
    assert found[2].kind == "into motion"
    assert found[3].kind == "on action"
    assert cutflow.still_cuts(found) == [found[0]]
    assert "1 still" in cutflow.text(found, 30.0)


def test_one_piece_has_no_cuts():
    assert cutflow.motion_at_cuts(EditList.from_clip("/v/a.mov", 90, 30.0), reader=_reader({})) == []


def _panning(ways: dict):
    """A random texture sliding `ways[source]` pixels a frame (dx, dy)."""
    tex = np.random.default_rng(1).integers(0, 255, (36, 64, 3)).astype(np.uint8)
    def read(path, start, end):
        n = max(2, round((end - start) * 30))
        i0 = round(start * 30)
        dx, dy = ways[path]
        return np.stack([np.roll(tex, ((i0 + i) * dy, (i0 + i) * dx), axis=(0, 1)) for i in range(n)])
    return read


def test_direction_carries_or_flips_across_a_cut():
    ways = {"/v/a.mov": (2, 0), "/v/b.mov": (3, 0), "/v/c.mov": (-2, 0), "/v/d.mov": (0, 0), "/v/e.mov": (0, 2)}
    edit = EditList(fps=30.0, segments=tuple(Segment(p, 0, 30) for p in ways))
    found = cutflow.motion_at_cuts(edit, reader=_panning(ways))
    assert [c.direction for c in found] == ["carries", "flips", "", ""]   # right, right, left, still, down
    text = cutflow.text(found, 30.0)
    assert "flips direction" in text and "Direction flips at cut 2" in text


def test_travel_reads_the_shift_between_first_and_last_frame():
    read = _panning({"x": (-3, 1)})
    assert cutflow._travel(read("x", 0, 4 / 30)) == (-9.0, 3.0)

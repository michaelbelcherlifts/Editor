import json

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from stylebrain import composition as C
from stylebrain.summon import Placement


def _scene(x=100, flip=False, w=200, h=300, W=1000, H=800):
    mask = np.zeros((H, W), np.float32)
    mask[200:800, 500:700] = 1          # him, feet below the frame
    alpha = np.zeros((60, 40), bool)
    alpha[5:60, 5:35] = True
    p = Placement(x, 500, w, h, 800, "left", (500, 200, 700, 800), "beside", flip, 0.0, 800)
    return (H, W), mask, (500, 200, 700, 800), p, alpha


def test_clean_take_passes():
    shape, mask, box, p, a = _scene(x=250)
    r = C.check(shape, mask, box, p, a, relation="face-him", gaze_as_drawn="left", feet_seen=False,
                his_height_px=500)
    assert r["fails"] == ["looks_right"]          # drawn looking left, standing left of him, not mirrored
    p.flip = True
    r = C.check(shape, mask, box, p, a, relation="face-him", gaze_as_drawn="left", feet_seen=False,
                his_height_px=500)
    assert r["ok"], r


def test_catches_frame_cut_cover_and_distance():
    shape, mask, box, p, a = _scene(x=-120)
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "whole_in_frame" in r["fails"] and "together" in r["fails"]
    shape, mask, box, p, a = _scene(x=420)
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "clear_of_him" in r["fails"]


def test_camera_gaze_fails_when_it_should_look_at_him():
    # Michael, 29 Nov, on the sprite Lickitung: "its eyes are looking at the camera"
    shape, mask, box, p, a = _scene(x=280)
    for rel in ("face-him", "echo"):
        r = C.check(shape, mask, box, p, a, relation=rel, gaze_as_drawn="camera", feet_seen=False,
                    his_height_px=500)
        assert "looks_right" in r["fails"]
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "looks_right" not in r["fails"]
    r = C.check(shape, mask, box, p, a, relation="face-him", gaze_as_drawn=None, feet_seen=False,
                his_height_px=500)
    assert "looks_right" in r["unchecked"]


def test_gaze_table_and_ranking(tmp_path):
    t = {"lickitung": {"bw": "camera", "pt": "left"}}
    assert C.gaze("lickitung", "pt", t) == "left"
    assert C.screen_gaze("left", True) == "right"
    assert C.want_flip("left", "right") is True and C.want_flip("camera", "right") is None
    assert C.rank_gaze("lickitung", ["bw", "pt", "dp"], "face-him", t) == ["pt", "dp", "bw"]
    assert C.rank_gaze("lickitung", ["bw", "pt"], "back", t) == ["bw", "pt"]


def test_committed_table_is_valid():
    t = C.gaze_table()
    assert t["lickitung"]["bw"] == "camera"
    assert all(g in C.GAZES for poses in t.values() for g in poses.values())


def test_save_writes_record(tmp_path):
    take = tmp_path / "x.jpg"
    rep = {"checks": [], "fails": [], "unchecked": [], "passed": 0, "of": 0, "ok": True}
    d = json.loads(C.save(rep, take, {"creature": "machamp"}).read_text())
    assert d["creature"] == "machamp" and d["composition"]["ok"]
    assert C.line({**rep, "fails": ["size"]}).startswith("composition 0/0 (failed: size")


def test_not_huge_flags_a_bulky_creature():
    # Michael, 29 Nov: "some of the pokemon are huge!"
    shape, mask, box, p, a = _scene(x=0, w=480, h=600)
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=600)
    assert "not_huge" in r["fails"]
    shape, mask, box, p, a = _scene(x=280)
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "not_huge" not in r["fails"]


def test_no_touch_needs_a_gap():
    # Michael, 29 Nov, round 12: "why does it look like it's licking me?"
    shape, mask, box, p, a = _scene(x=320)          # its outline 5 px from his
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "no_touch" in r["fails"]
    shape, mask, box, p, a = _scene(x=250)
    r = C.check(shape, mask, box, p, a, relation="mirror", gaze_as_drawn="camera", feet_seen=False,
                his_height_px=500)
    assert "no_touch" not in r["fails"]

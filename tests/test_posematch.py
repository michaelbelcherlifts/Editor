import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from stylebrain import posematch as pm  # noqa: E402


def body(pts=None):
    """33 landmarks of a man facing the camera, standing at x 200, with any points moved."""
    lm = [(200.0, 100.0, 0.99)] * 33
    base = {0: (200, 100), 11: (260, 160), 12: (140, 160), 13: (265, 230), 14: (135, 230), 15: (265, 300),
            16: (135, 300), 23: (230, 320), 24: (170, 320)}
    base.update(pts or {})
    for i, (x, y) in base.items():
        lm[i] = (float(x), float(y), 0.99)
    return lm


def test_reads_double_biceps():
    lm = body({13: (320, 150), 14: (80, 150), 15: (310, 90), 16: (90, 90)})
    assert pm.classify(lm).kind == "double-biceps"


def test_reads_an_arm_out_and_where_it_points():
    lm = body({13: (340, 162), 15: (420, 165)})
    p = pm.classify(lm)
    assert p.kind == "arm-out" and p.points == "right"


def test_reads_relaxed_and_side():
    assert pm.classify(body()).kind == "relaxed"
    side = body({11: (215, 160), 12: (185, 160)})
    assert pm.classify(side).kind == "side"


def test_every_pose_has_partners():
    for kind in pm.KINDS:
        assert pm.PARTNERS[kind], kind
        for name, pose, relation in pm.PARTNERS[kind]:
            assert relation in ("mirror", "echo", "face-him", "point-to", "back")


def test_silhouette_match_prefers_the_mirror_image():
    his = np.zeros((200, 100), np.float32)
    his[40:200, 30:70] = 1
    his[40:60, 0:30] = 1          # his arm out to the left
    same = his > 0.5
    mirrored = same[:, ::-1]
    assert pm.silhouette_match(mirrored, his, mirror=True) > pm.silhouette_match(same, his, mirror=True)


def test_floor_line_says_whether_his_feet_are_in_the_picture():
    feet = {i: (200, 590) for i in (27, 28, 29, 30, 31, 32)}
    assert pm.floor_line(body(feet), 640) == (590.0, True)
    below = {i: (200, 760) for i in (27, 28, 29, 30, 31, 32)}
    y, seen = pm.floor_line(body(below), 640)
    assert y == 760.0 and not seen              # a close shot: the floor is below the picture


def test_themes_pick_creatures_that_do_the_same():
    assert {n for n, _, _ in pm.THEMES["tongue"]} <= {"lickitung", "lickilicky"}
    assert all(len(v) >= 1 for v in pm.THEMES.values())


def test_partners_are_drawn_2d_art_only():
    """Michael: 'I dont like the 3d sprites' (the home renders)."""
    from stylebrain import summon as sm
    tables = list(pm.PARTNERS.values()) + list(pm.THEMES.values())
    assert all(ps != "home" for t in tables for _, ps, _ in t)
    assert "home" not in sm.AUTO_POSES and "home" not in sm.RESTING_POSES

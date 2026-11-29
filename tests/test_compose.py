import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from stylebrain import compose as cp  # noqa: E402
from stylebrain import summon as sm  # noqa: E402


def blob(colours):
    """A creature made of stripes of the given RGB colours, with the share of rows given for each."""
    img = np.zeros((200, 100, 4), np.uint8)
    y = 0
    for rgb, share in colours:
        h = int(200 * share)
        img[y:y + h, 10:90] = (*rgb, 255)
        y += h
    return img


def test_body_colour_adds_up_shades_of_one_hue():
    # a cream belly is the single biggest patch, but the two blues together are more of it
    rgba = blob([((240, 230, 200), 0.4), ((40, 110, 200), 0.3), ((70, 150, 230), 0.3)])
    body = cp.body_colour(rgba)
    assert 190 < body["hue"] < 230 and body["share"] > 0.5
    r, g, b = cp.glow_from(body)
    assert b > r


def test_harmony_prefers_the_opposite_colour():
    room = {"hue": 30.0, "sat": 0.5, "val": 0.5, "cast": 0.9}           # a warm orange room
    teal = {"hue": 200.0, "sat": 0.6, "val": 0.8}
    orange = {"hue": 35.0, "sat": 0.6, "val": 0.8}
    green = {"hue": 110.0, "sat": 0.6, "val": 0.8}
    assert cp.harmony(teal, room)[0] > cp.harmony(orange, room)[0] > cp.harmony(green, room)[0]


def test_dark_room_pairs_against_his_skin():
    room = {"hue": 250.0, "sat": 0.3, "val": 0.05, "cast": 0.4}
    him = {"hue": 20.0, "sat": 0.55, "val": 0.6, "cast": 0.95}
    cool, why = cp.harmony({"hue": 200.0, "sat": 0.6, "val": 0.8}, room, him)
    warm, _ = cp.harmony({"hue": 25.0, "sat": 0.6, "val": 0.8}, room, him)
    assert cool > warm and "dark room" in why


def test_stage_darkens_the_edges_and_never_adds_colour():
    bg = np.full((200, 120, 3), (60, 140, 200), np.float32)
    mask = np.zeros((200, 120), np.float32)
    out = cp.stage_room(bg, mask, (60, 100, 40, 120), "pop")
    assert out[0, 0].sum() < out[100, 60].sum() <= bg[100, 60].sum()
    sat = lambda p: p.max() - p.min()      # noqa: E731
    assert sat(out[100, 60]) <= sat(bg[100, 60])
    with pytest.raises(Exception):
        cp.stage_room(bg, mask, (60, 100, 40, 120), "neon-burst")


def test_balance_prefers_the_open_side():
    # he stands left of centre: a creature on the right balances the frame better than one further left
    person = (60, 200, 140, 600)
    right = cp.composition(person, (200, 150, 120, 300), (360, 640), "behind")
    left = cp.composition(person, (0, 150, 60, 300), (360, 640), "behind")
    assert right > left


def man():
    mask = np.zeros((640, 360), np.float32)
    cv2.circle(mask, (120, 150), 28, 1, -1)       # head
    mask[180:600, 80:161] = 1                     # body, shoulders at 180
    return mask


def solid(h, w):
    s = np.zeros((h, w, 4), np.uint8)
    s[..., 3] = 255
    return s


def test_nothing_grows_out_of_his_head():
    mask = man()
    _, p = sm.plan(mask, [solid(120, 90)], (360, 640), mode="behind", height_m=2.0)
    # the creature's box stays clear of his head (x 92..148, y 122..178)
    assert p.x >= 148 or p.x + p.w <= 92 or p.y >= 178


def test_small_creature_is_never_blown_up_behind_him():
    mask = man()
    for side in ("left", "right"):
        try:
            _, p = sm.plan(mask, [solid(40, 40)], (360, 640), mode="shoulder", height_m=0.4, side=side)
        except Exception:
            continue
        assert p.mode in ("shoulder", "ground") and p.h < 420 * 0.6


def test_group_puts_the_second_on_the_other_side(tmp_path):
    from test_summon import creature_png
    mask = man()
    img = np.full((640, 360, 3), (90, 100, 110), np.uint8)
    img[mask > 0] = (60, 80, 200)
    cv2.imwrite(str(tmp_path / "p.jpg"), img)
    cv2.imwrite(str(tmp_path / "m.png"), (mask * 255).astype(np.uint8))
    a, b = creature_png(tmp_path / "a.png"), creature_png(tmp_path / "b.png", size=120)
    rs = sm.summon_group(str(tmp_path / "p.jpg"), [str(a), str(b)], str(tmp_path / "g.jpg"),
                         mask_path=str(tmp_path / "m.png"), detail=30, height=1.0, sparks=0)
    assert (tmp_path / "g.jpg").exists() and len(rs) == 2
    assert rs[0]["side"] != rs[1]["side"]
    assert not list(tmp_path.glob("g.part*"))

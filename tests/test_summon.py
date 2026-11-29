import json

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from stylebrain import summon as sm  # noqa: E402
from stylebrain.edl import EditError  # noqa: E402

INDEX = {"results": [{"name": "bulbasaur", "url": "/api/v2/pokemon/1/"},
                     {"name": "charizard", "url": "/api/v2/pokemon/6/"},
                     {"name": "charizard-mega-x", "url": "/api/v2/pokemon/10034/"},
                     {"name": "mr-mime", "url": "/api/v2/pokemon/122/"},
                     {"name": "rayquaza", "url": "/api/v2/pokemon/384/"},
                     {"name": "lucario", "url": "/api/v2/pokemon/448/"}]}


def creature_png(path, size=300, flat=False):
    """A purple blob with a yellow eye: a stand-in character, see-through or on a flat white background."""
    img = np.zeros((size, size, 4), np.uint8)
    if flat:
        img[:] = (255, 255, 255, 255)
    cv2.ellipse(img, (size // 2, size // 2), (size // 3, size // 2 - 10), 0, 0, 360, (200, 60, 150, 255), -1)
    cv2.circle(img, (size // 2, size // 3), size // 12, (40, 220, 250, 255), -1)
    cv2.imwrite(str(path), img)
    return path


def photo_and_mask(tmp_path, w=360, h=640):
    img = np.full((h, w, 3), (90, 100, 110), np.uint8)
    mask = np.zeros((h, w), np.uint8)
    cv2.rectangle(img, (90, 260), (150, 600), (60, 80, 200), -1)    # him, left of centre, feet at 600
    cv2.rectangle(mask, (90, 260), (150, 600), 255, -1)
    cv2.imwrite(str(tmp_path / "photo.jpg"), img)
    cv2.imwrite(str(tmp_path / "mask.png"), mask)
    return tmp_path / "photo.jpg", tmp_path / "mask.png", mask.astype(np.float32) / 255


def test_dex_number_by_name_number_and_close_match(tmp_path):
    assert sm.dex_number("Rayquaza", INDEX) == (384, "rayquaza")
    assert sm.dex_number("6", INDEX) == (6, "charizard")
    assert sm.dex_number("Mr. Mime", INDEX) == (122, "mr-mime")
    assert sm.dex_number("luca", INDEX) == (448, "lucario")
    with pytest.raises(EditError, match="did you mean charizard"):
        sm.dex_number("chariz", INDEX)          # two names start with it
    with pytest.raises(EditError, match="no creature named"):
        sm.dex_number("fakemon", INDEX)         # never made up


def test_fetch_character_uses_cache_and_refuses_gba_past_386(tmp_path):
    (tmp_path / "index.json").write_text(json.dumps(INDEX))
    creature_png(tmp_path / "rayquaza-art.png")
    assert sm.fetch_character("dex:rayquaza", cache=tmp_path) == tmp_path / "rayquaza-art.png"
    with pytest.raises(EditError, match="1 to 386"):
        sm.fetch_character("dex:lucario:gba", cache=tmp_path)
    with pytest.raises(EditError, match="dex pose"):
        sm.fetch_character("dex:lucario:nope", cache=tmp_path)
    with pytest.raises(EditError, match="no character image"):
        sm.fetch_character(str(tmp_path / "missing.png"), cache=tmp_path)


def test_flat_background_is_keyed_out(tmp_path):
    rgba = sm.read_rgba(creature_png(tmp_path / "c.png", flat=True))
    keyed = sm.key_background(rgba)
    assert keyed[0, 0, 3] == 0 and keyed[150, 150, 3] == 255


def test_pixelize_makes_a_small_outlined_sprite_with_few_colours(tmp_path):
    rgba = sm.read_rgba(creature_png(tmp_path / "c.png"))
    sprite = sm.pixelize(rgba, detail=40, colours=6)
    assert sprite.shape[0] == 42                       # 40 tall plus the outline row above and below
    on = sprite[..., 3] > 0
    assert set(np.unique(sprite[..., 3])) <= {0, 255}  # hard edges
    assert len(np.unique(sprite[..., :3][on], axis=0)) <= 6 + 6 * 2   # palette plus outline shades
    # the outline is darker than what it borders
    row = sprite[21]
    first = int(np.argmax(row[:, 3] > 0))
    assert row[first, :3].sum() < row[first + 3, :3].sum()


def test_small_sprite_keeps_its_own_pixels(tmp_path):
    img = np.zeros((64, 64, 4), np.uint8)
    img[10:50, 20:40] = (10, 200, 30, 255)
    cv2.imwrite(str(tmp_path / "s.png"), img)
    sprite = sm.pixelize(sm.read_rgba(tmp_path / "s.png"), detail=84)
    assert sprite.shape[:2] == (40, 20)


def wide(h=120, w=60):
    spr = np.zeros((h, w, 4), np.uint8)
    spr[..., 3] = 255
    return spr


def test_beside_stands_on_his_ground_without_touching_him():
    mask = np.zeros((640, 360), np.float32)
    mask[260:601, 90:151] = 1
    i, p = sm.plan(mask, [wide()], (360, 640), mode="beside", height=1.0)
    assert p.side == "right"                     # more room right of him
    assert p.ground == 600 and p.base == 600 and p.y + p.h == 600
    assert p.x >= 150                            # no overlap with him
    left = sm.plan(mask, [wide()], (360, 640), mode="beside", side="left", height=0.6)[1]
    assert left.side == "left" and left.x + left.w <= 92


def test_behind_never_goes_through_him():
    """A creature wider than him must not show on both his sides (Michael: 'cut through my body')."""
    mask = np.zeros((640, 360), np.float32)
    mask[200:601, 60:121] = 1
    _, p = sm.plan(mask, [wide(100, 80)], (360, 640), mode="behind")
    left_of_him = p.x < 60
    right_of_him = p.x + p.w > 121
    assert not (left_of_him and right_of_him)


def test_pick_mode_from_real_size_and_behaviour():
    assert sm.pick_mode(0.4, ["electric"], shape="quadruped") == "ground"      # a small walker: at his feet
    assert sm.pick_mode(0.3, ["normal", "flying"], shape="wings") == "shoulder"  # a small bird perches
    assert sm.pick_mode(0.8, ["fighting"], shape="humanoid") == "ground"
    assert sm.pick_mode(1.2, ["fighting"], shape="humanoid") == "beside"
    assert sm.pick_mode(2.0, ["psychic"], shape="upright") == "behind"
    assert sm.pick_mode(1.7, ["ice", "flying"], shape="wings") == "air"         # Articuno flies, never stands
    assert sm.pick_mode(7.0, ["dragon", "flying"], shape="squiggle") == "sky"
    assert sm.pick_mode(1.3, ["ghost", "poison"], shape="ball") == "float"
    assert sm.pick_mode(2.5, ["water", "ice"], shape="fish") == "behind"        # Lapras rests on the floor
    assert sm.pick_mode(None, []) == "behind"


def test_further_back_is_smaller_by_perspective():
    mask = np.zeros((640, 360), np.float32)
    mask[200:601, 60:121] = 1                     # him: 400 px tall, feet at 600
    _, p = sm.plan(mask, [wide(100, 60)], (360, 640), mode="behind", height_m=2.0, camera=1.0)
    horizon = 600 - 400 * 1.0 / 1.8
    # feet further back (higher) than his, and its size follows the horizon: (base - horizon) * 2.0 / 1.0
    assert p.base < 600
    assert abs(p.h - (p.base - horizon) * 2.0) < 4


def test_flier_is_off_the_floor():
    mask = np.zeros((640, 360), np.float32)
    mask[200:601, 60:121] = 1
    _, p = sm.plan(mask, [wide(60, 80)], (360, 640), height_m=1.7, types=["ice", "flying"], shape="wings")
    assert p.mode in ("air", "sky") and p.base < 600 - 400 * 0.3


def test_shoulder_sits_on_his_shoulder_not_his_face():
    mask = np.zeros((640, 360), np.float32)
    cv2.circle(mask, (180, 130), 30, 1, -1)        # head
    mask[165:600, 120:241] = 1                     # body, shoulders at 165
    sy, (l, r) = sm.shoulder_line(mask, sm.person_box(mask))
    assert 160 <= sy <= 175 and l == 120 and r == 240
    _, p = sm.plan(mask, [wide(40, 40)], (360, 640), mode="shoulder", height=0.25)
    assert p.base > 160 and p.y + p.h < 260        # on the shoulder line
    assert p.x + p.w <= 165 or p.x >= 195          # beside the head, not over the face (one grid cell of slack)


def test_several_takes_differ():
    mask = np.zeros((640, 360), np.float32)
    mask[260:601, 150:211] = 1
    takes = sm.plan(mask, [wide(), wide(100, 80)], (360, 640), mode="beside", options=3)
    keys = {(i, p.side, p.flip) for i, p in takes}
    assert len(takes) == 3 and len(keys) == 3


def test_place_needs_a_person():
    with pytest.raises(EditError, match="no person"):
        sm.place(np.zeros((100, 100), np.float32), (10, 10), (100, 100))


@pytest.mark.parametrize("name", sm.SCENES)
def test_scenes_are_blocky_and_sized(name):
    img = sm.scene(name, 200, 300, block=10)
    assert img.shape == (300, 200, 3)
    assert (img[0:10, 0:10] == img[0, 0]).all()   # one block, one colour


def test_summon_puts_it_behind_him_with_glow(tmp_path):
    photo, mask_path, mask = photo_and_mask(tmp_path)
    char = creature_png(tmp_path / "c.png")
    out = tmp_path / "out.jpg"
    r = sm.summon(str(photo), str(char), str(out), mask_path=str(mask_path), detail=40, mode="beside")
    res = cv2.cvtColor(cv2.imread(str(out)), cv2.COLOR_BGR2RGB).astype(int)
    src = cv2.cvtColor(cv2.imread(str(photo)), cv2.COLOR_BGR2RGB).astype(int)
    assert r["side"] == "right" and r["ground"] == 600
    x, y, w, h = r["box"]
    # he stays in front: with the light off, inside him is the photo untouched
    sm.summon(str(photo), str(char), str(tmp_path / "flat.jpg"), mask_path=str(mask_path), detail=40,
              glow_amount=0, sparks=0, mode="beside")
    flat = cv2.cvtColor(cv2.imread(str(tmp_path / "flat.jpg")), cv2.COLOR_BGR2RGB).astype(int)
    assert np.abs(flat[400, 120] - src[400, 120]).sum() < 15
    # with it on, he stays clean: no glow on him (Michael: the blue blur bleeding into him)
    assert np.abs(res[400, 120] - src[400, 120]).sum() < 15
    assert np.abs(res[400, 146] - src[400, 146]).sum() < 25
    # the creature shows where he is not
    cx, cy = min(x + w // 2, 355), y + h // 2
    assert np.abs(res[cy, cx] - src[cy, cx]).sum() > 60
    # its colour spills onto the room near it, more than far away
    near = res[max(y - 10, 0), min(x + w // 2, 355)] - src[max(y - 10, 0), min(x + w // 2, 355)]
    assert near[0] + near[2] > 10
    assert r["glow"].startswith("#")


def test_summon_backgrounds(tmp_path):
    photo, mask_path, _ = photo_and_mask(tmp_path)
    char = creature_png(tmp_path / "c.png")
    for bg in ("pixel", "night-city"):
        r = sm.summon(str(photo), str(char), str(tmp_path / f"{bg}.jpg"), mask_path=str(mask_path), background=bg,
                      detail=30, glow_amount=0, sparks=0)
        assert r["background"] == bg
    with pytest.raises(EditError, match="background is one of"):
        sm.summon(str(photo), str(char), str(tmp_path / "x.jpg"), mask_path=str(mask_path), background="moon")


def test_cli_summon_several_characters(tmp_path, monkeypatch, capsys):
    from stylebrain import cli
    photo, mask_path, _ = photo_and_mask(tmp_path)
    a, b = creature_png(tmp_path / "a.png"), creature_png(tmp_path / "b.png", flat=True)
    cli.main(["summon", str(photo), str(a), str(b), "--out", str(tmp_path / "set"), "--mask", str(mask_path),
              "--detail", "30"])
    printed = capsys.readouterr().out
    assert (tmp_path / "set" / "photo-a.jpg").exists() and (tmp_path / "set" / "overview.jpg").exists()
    assert "Personal posts only" in printed


def test_partner_stands_on_his_floor_line():
    """Michael: 'not standing on the ground, just kind of floating'. A partner's feet are on his floor."""
    mask = np.zeros((640, 360), np.float32)
    mask[200:600, 60:121] = 1
    _, p = sm.plan(mask, [wide()], (360, 640), mode="beside", height=0.9, partner=True, feet=(592.0, True))
    assert p.ground >= 598                       # his soles, not the ankle landmarks
    assert p.base >= 590


def test_partner_in_a_close_shot_is_cut_by_the_frame_not_floating():
    mask = np.zeros((640, 360), np.float32)
    mask[100:640, 60:141] = 1
    _, p = sm.plan(mask, [wide(120, 30)], (360, 640), mode="beside", height=0.9, partner=True, feet=(820.0, False))
    assert p.base >= 638                         # its feet are below the picture, like his


def test_widen_room_carries_the_wall_on_the_plain_side():
    """A tight frame gets more of its own room beside him; the side with a sign is left alone."""
    rgb = np.full((200, 160, 3), 60, np.uint8)
    rgb[:, ::6] = 90                                  # a striped wall
    rgb[20:40, 120:158] = 255                         # a sign at the right, with horizontal strokes
    rgb[30:34, 120:158] = 0
    mask = np.zeros((200, 160), np.float32)
    mask[30:200, 50:110] = 1
    wide, wmask, side = sm.widen_room(rgb, mask, 80)
    assert side == "left"
    assert wide.shape == (200, 240, 3) and wmask.shape == (200, 240)
    assert wmask[:, :80].max() == 0 and (wmask[:, 80:] == mask).all()
    assert (wide[:, 80:] == rgb).all()                # the photo itself is untouched
    assert wide[:, :80].max() < 255                   # no copy of the sign


def test_jpeg_keeps_full_colour_resolution():
    params = sm.jpeg_params()
    assert params[:2] == [cv2.IMWRITE_JPEG_QUALITY, 95]


def test_blow_up_keeps_square_pixels():
    spr = np.zeros((10, 8, 4), np.uint8)
    spr[2, 3] = (255, 0, 0, 255)
    big = sm.blow_up(spr, height=100)
    assert big.shape[:2] == (100, 80)
    assert (big[20:30, 30:40, 0] == 255).all() and big[19, 30, 3] == 0   # one pixel became a 10 x 10 block


def test_finishes():
    assert sm.FINISHES == ("pixel", "sprite", "vector")
    assert "bw" in sm.SPRITE_POSES and "home" not in sm.SPRITE_POSES

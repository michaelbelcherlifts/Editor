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
    with pytest.raises(EditError, match="dex style"):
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


def test_place_stands_it_on_his_ground_on_the_open_side():
    mask = np.zeros((640, 360), np.float32)
    mask[260:601, 90:151] = 1
    p = sm.place(mask, (100, 60), (360, 640), height=1.5)
    assert p.side == "right"                     # more room right of him
    assert p.ground == 600 and p.y + p.h == 600
    assert p.x + p.w > 151 and p.x < 151         # beside him, overlapping a little
    left = sm.place(mask, (100, 60), (360, 640), side="left", lift=0.2)
    assert left.side == "left" and left.y + left.h < 600


def test_close_shot_towers_over_him():
    mask = np.zeros((640, 360), np.float32)
    mask[60:640, 60:300] = 1
    p = sm.place(mask, (100, 60), (360, 640))
    assert p.h > 640 and p.y < 40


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
    r = sm.summon(str(photo), str(char), str(out), mask_path=str(mask_path), detail=40)
    res = cv2.cvtColor(cv2.imread(str(out)), cv2.COLOR_BGR2RGB).astype(int)
    src = cv2.cvtColor(cv2.imread(str(photo)), cv2.COLOR_BGR2RGB).astype(int)
    assert r["side"] == "right" and r["ground"] == 600
    x, y, w, h = r["box"]
    # he stays in front: with the light off, inside him is the photo untouched
    sm.summon(str(photo), str(char), str(tmp_path / "flat.jpg"), mask_path=str(mask_path), detail=40,
              glow_amount=0, sparks=0)
    flat = cv2.cvtColor(cv2.imread(str(tmp_path / "flat.jpg")), cv2.COLOR_BGR2RGB).astype(int)
    assert np.abs(flat[400, 120] - src[400, 120]).sum() < 15
    # with it on, his side facing the creature catches its light
    assert res[400, 148].sum() > flat[400, 148].sum()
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

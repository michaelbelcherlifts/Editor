import shutil

import pytest
from fake_resolve import Project, Resolve

np = pytest.importorskip("numpy")

from stylebrain import signature  # noqa: E402
from stylebrain.edl import EditError, EditList  # noqa: E402
from stylebrain.resolve_builder import build_timeline  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def rgb(*vals):
    return np.array([vals], dtype=float)


def hue(px):
    h, _, _ = signature._hsv(np.asarray(px, dtype=float))
    return float(h[0])


@pytest.mark.parametrize("name", list(signature.SIGNATURES))
def test_strength_zero_changes_nothing(name):
    px = np.random.default_rng(1).random((200, 3))
    out = signature.transform(px, signature.get(name), strength=0)
    assert np.allclose(out, px, atol=4e-3)  # the staged look goes to scene light and back


@pytest.mark.parametrize("name", list(signature.SIGNATURES))
def test_skin_keeps_its_hue_and_greys_stay_grey(name):
    sig = signature.get(name)
    skin = rgb(0.78, 0.56, 0.45)
    assert abs(hue(signature.transform(skin, sig)) - hue(skin)) < 6
    grey = signature.transform(rgb(0.5, 0.5, 0.5), sig)[0]
    assert np.ptp(grey) < 0.05


def test_the_looks_are_told_apart_by_their_measurements():
    gold, night, chalk = (signature.get(n) for n in ("iron-gold", "night-ops", "chalk-steel"))
    black, white, mid = rgb(0, 0, 0), rgb(1, 1, 1), rgb(0.45, 0.45, 0.45)
    t = signature.transform
    assert t(chalk_black := black, chalk)[0].mean() > 0.03 > t(black, night)[0].mean()  # matte vs crushed
    assert t(white, night)[0].max() < 0.92 < t(white, gold)[0].min()  # highlights rolled off vs clean white
    assert t(mid, night)[0].mean() < t(mid, gold)[0].mean()  # night-ops sits darker
    green = rgb(0.3, 0.6, 0.3)
    assert hue(t(green, night)) > hue(green) + 8  # greens turned toward teal
    light = rgb(0.75, 0.75, 0.75)
    r, g, b = t(light, gold)[0]
    assert r > b  # golden highlights
    del chalk_black


def test_whites_stay_clean_under_iron_gold():
    r, g, b = signature.transform(rgb(0.97, 0.97, 0.97), signature.get("iron-gold"))[0]
    assert abs(r - b) < 0.02


def test_cube_has_33_cubed_rows(tmp_path):
    path = signature.make("chalk-steel", base=tmp_path)
    rows = [ln for ln in path.read_text().splitlines() if ln[:1].isdigit()]
    assert len(rows) == 33 ** 3 and path.name == "sig-chalk-steel.cube"
    with pytest.raises(EditError):
        signature.get("nope")


def test_assess_softens_hard_light_and_evens_a_mild_cast():
    sig = signature.get("iron-gold")
    rng = np.random.default_rng(2)
    base = rng.random((2000, 3)) * 0.3 + 0.3
    warm = base * np.array([1.12, 1.0, 0.86])
    a = signature.assess_pixels(warm, sig)
    assert a.strength == 1 and a.gains[0] < 1 < a.gains[2]
    led = base.copy()
    led[:600] = [0.85, 0.1, 0.6]  # magenta LED wall
    a = signature.assess_pixels(led, sig)
    assert a.strength == 0.5 and "coloured light" in a.reasons[0] and a.gains == (1.0, 1.0, 1.0)
    dark = base * 0.15
    assert "very dark" in " ".join(signature.assess_pixels(dark, sig).reasons)
    a = signature.assess_pixels(base, sig, hdr=True)
    assert a.strength == 0 and "HDR" in a.line()


def test_finish_filter_has_grain_and_vignette(tmp_path):
    f = signature.finish_filter("night-ops", size=(108, 192), work=tmp_path)
    assert "lut2=" in f and "noise=" in f


def test_edit_list_carries_per_clip_looks_and_finish():
    e = EditList.from_clip("/v/a.mov", 100, 24.0).set_signature({"/v/a.mov": "/l/a.cube"}, "night-ops")
    back = EditList.from_dict(e.to_dict())
    assert back.look_for("/v/a.mov") == "/l/a.cube" and back.finish == "night-ops"
    cleared = back.set_look("/l/warm.cube")
    assert cleared.clip_looks == () and cleared.finish == "" and cleared.look_for("/v/a.mov") == "/l/warm.cube"


def test_builder_puts_each_clip_its_own_lut():
    project = Project()
    e = EditList.from_clip("/v/a.mov", 1000, 24.0).remove_range(100, 300)
    e = e.set_signature({"/v/a.mov": "/l/a.cube"}, "chalk-steel")
    report = build_timeline(Resolve(project), e, "graded")
    assert report.ok and "signature chalk-steel" in report.text() and "by hand" in report.text()
    assert [i.lut for i in project.timelines[0].tracks[1]] == ["/l/a.cube"] * 2


@needs_ffmpeg
def test_export_chain_uses_the_clip_lut_and_finish():
    from stylebrain import export
    e = EditList.from_clip("/v/a.mov", 100, 24.0).set_signature({"/v/a.mov": "/l/a.cube"}, "iron-gold")
    assert "a.cube" in export._look(e, "/v/a.mov") and export._look(e, "/v/other.mov") == ""


@needs_ffmpeg
def test_sign_edit_and_sheet_on_real_frames(tmp_path):
    from stylebrain import media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x568:r=10:d=1", "-pix_fmt",
               "yuv420p", str(clip)])
    e = EditList.from_clip(str(clip), 10, 10.0)
    looks, found = signature.sign_edit(e, "night-ops", tmp_path / "looks")
    assert set(looks) == {str(clip)} and (tmp_path / "looks" / "assessments.json").exists()
    still = tmp_path / "s.png"
    media.run(["ffmpeg", "-v", "error", "-i", str(clip), "-frames:v", "1", str(still)])
    out = signature.sheet([str(still)], ["iron-gold", "night-ops"], tmp_path / "sheet.jpg", width=120)
    assert media.info(str(out)).width == 360


@pytest.mark.parametrize("name", list(signature.SIGNATURES))
def test_contrast_does_not_pile_on_colour(name):
    # Measured on his stills, the first per-channel curve nearly doubled saturation.
    rng = np.random.default_rng(3)
    px = rng.random((3000, 3)) * 0.5 + 0.25
    sig = signature.get(name)
    before = signature._hsv(px)[1].mean()
    after = signature._hsv(signature.transform(px, sig))[1].mean()
    assert after < before * max(sig.saturation, sig.skin_saturation) * 1.3


def test_darkening_a_clip_keeps_white_white():
    out = signature.transform(rgb(1, 1, 1), signature.get("iron-gold"), stops=-0.6)[0]
    assert out.min() > 0.95


def test_blaze_finish_relights_around_the_subject_and_glows(tmp_path):
    f = signature.finish_filter("blaze", 0.3, 0.6, tag="f2", size=(108, 192), work=tmp_path)
    assert "movie=" in f and "lut2=" in f
    assert "[f2a]" in f and "blend=all_mode=screen" in f and "noise=" in f
    assert "vignette" not in f  # ffmpeg's vignette darkened brightness only and cut a hard black edge


@needs_ffmpeg
def test_light_mask_is_soft_and_keeps_the_subject_lit(tmp_path):
    from stylebrain import media
    m = signature.light_mask(tmp_path / "m.png", 120, 214, 0.3, 0.4, relight=1.0, vignette=1.0)
    img = media.read_frame(str(m), 0).astype(float)[:, :, 0] / 255
    assert img[int(214 * 0.4), int(120 * 0.3)] > 0.97  # the subject is not darkened
    assert img.min() > 0.25  # never black
    assert np.abs(np.diff(img, axis=0)).max() < 0.03 and np.abs(np.diff(img, axis=1)).max() < 0.03  # no edge


def test_blaze_keeps_reds_dense_and_shadows_teal():
    sig = signature.get("blaze")
    red = rgb(0.75, 0.12, 0.12)
    out = signature.transform(red, sig)[0]
    assert out[0] > 0.5 and out[1] < 0.12  # still a strong red
    r, g, b = signature.transform(rgb(0.12, 0.12, 0.12), sig)[0]
    assert b > r and g > r  # teal in the shadows


@needs_ffmpeg
def test_blaze_finish_runs_through_ffmpeg(tmp_path):
    from stylebrain import media
    src = tmp_path / "s.png"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x568", "-frames:v", "1", str(src)])
    out = signature.grade_image(src, tmp_path / "o.png", "blaze", width=160, at=(0.4, 0.5))
    assert media.info(str(out)).width == 160


def test_export_puts_the_subject_into_the_finish(tmp_path):
    from stylebrain import export
    lut = tmp_path / "a.cube"
    lut.write_text("")
    (tmp_path / "a.cube.json").write_text('{"x": 0.3, "y": 0.6}')
    e = EditList.from_clip("/v/a.mov", 100, 24.0).set_signature({"/v/a.mov": str(lut)}, "blaze")
    f = export._finish(e, "/v/a.mov", 4, (108, 192), tmp_path)
    assert "light_f4_0.300_0.600.png" in f and "[f4a]" in f


@needs_ffmpeg
def test_blaze_does_not_grey_whites_or_pile_on_colour(tmp_path):
    from stylebrain import media
    src = tmp_path / "s.png"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x568", "-frames:v", "1", str(src)])
    before = media.read_frame(str(src), 0).astype(float) / 255
    out = signature.grade_image(src, tmp_path / "o.png", "blaze", width=320, at=(0.5, 0.45))
    after = media.read_frame(str(out), 0).astype(float) / 255
    sat = lambda a: ((a.max(axis=2) - a.min(axis=2)) / np.maximum(a.max(axis=2), 1e-3)).mean()  # noqa: E731
    assert sat(after) < sat(before) * 1.25
    assert np.percentile(after.max(axis=2), 99) > 0.85


@needs_ffmpeg
def test_blaze_keeps_the_subject_and_lights_bright_while_the_room_falls(tmp_path):
    # His v2 stills: faces at 0.65 of the original, lights greyed, room only a little darker.
    from stylebrain import media
    img = np.full((568, 320, 3), 0.45)
    img[150:300, 120:200] = [0.78, 0.56, 0.45]  # the subject, around (0.5, 0.4)
    img[20:40, 10:60] = 0.98  # a strip light in the corner
    src = tmp_path / "s.png"
    signature.save_image((img * 255).astype(np.uint8), src)
    lut = signature.write(tmp_path / "b.cube", signature.get("blaze"))
    out = media.read_frame(str(signature.grade_image(src, tmp_path / "o.png", "blaze", lut=lut, width=320,
                                                     at=(0.5, 0.4))), 0).astype(float) / 255
    plain = media.read_frame(str(signature.grade_image(src, tmp_path / "p.png", "blaze", lut=lut, width=320,
                                                       finish=False)), 0).astype(float) / 255
    face = lambda a: a[180:280, 140:180].mean()  # noqa: E731
    assert face(out) > 0.9 * face(plain)
    assert out[25:35, 20:50].mean() > 0.85  # the light stays a light
    assert out[520:, :40].mean() < 0.85 * plain[520:, :40].mean()  # the room around him falls


def test_default_look_is_neon():
    # Michael, 28 Nov 2026: "I like the calm neon as the default"
    assert signature.DEFAULT == "neon"
    assert signature.get().name == "neon"
    assert signature.get(None).grade == "neon"

import shutil

import pytest

np = pytest.importorskip("numpy")

from stylebrain import grade, signature  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
FILM = grade.get("film")
GYM = {"skin": (0.78, 0.56, 0.45), "red plate": (0.75, 0.12, 0.12), "blue shirt": (0.15, 0.25, 0.6),
       "green": (0.3, 0.6, 0.3), "dark red pad": (0.3, 0.05, 0.05), "yellow": (0.9, 0.8, 0.1)}


def chroma(px):
    px = np.asarray(px, dtype=float)
    return px.max(axis=-1) - px.min(axis=-1)


def test_a_grade_at_rest_gives_the_picture_back():
    px = np.random.default_rng(0).random((4000, 3))
    assert np.abs(grade.render(px, grade.NEUTRAL) - px).max() < 4e-3


def test_log_cameras_land_grey_on_grey():
    for source, grey in (("slog3", 420 / 1023), ("hlg", 0.38)):
        out = grade.render(np.array([[grey] * 3]), grade.NEUTRAL, source)[0]
        assert abs(out.mean() - 0.383) < 0.01 and np.ptp(out) < 1e-3


@pytest.mark.parametrize("name", list(GYM))
def test_no_gym_colour_comes_out_stronger_than_it_went_in(name):
    # Michael on blaze v3: "crazy oversaturation". Every stage holds colour at or under the source.
    src = np.array([GYM[name]])
    for label, step in grade.staged(FILM):
        assert chroma(grade.render(src, step))[0] <= chroma(src)[0] * 1.03, label
    out = grade.render(src, FILM)
    assert 0.45 < chroma(out)[0] / chroma(src)[0] <= 1.0  # and it is not drained either


def test_a_whole_frame_is_no_more_colourful_at_any_stage_or_exposure():
    px = np.random.default_rng(3).random((6000, 3)) * 0.6 + 0.1
    base = grade.colourfulness(px)
    for stops in (-0.35, 0.0, 0.6):
        for label, step in grade.staged(FILM):
            assert grade.colourfulness(grade.render(px, step, stops=stops)) <= base * 1.05, (label, stops)


def test_reds_get_denser_not_brighter_and_skin_keeps_its_hue():
    red = grade.render(np.array([GYM["red plate"]]), FILM)[0]
    assert red[0] < 0.75 and red[0] > 2.5 * red[1]  # darker, still clearly red
    skin_in = np.array([GYM["skin"]])
    skin = grade.render(skin_in, FILM)
    h = lambda a: float(signature._hsv(a)[0][0])  # noqa: E731
    assert abs(h(skin) - h(skin_in)) < 4
    assert abs(skin[0].mean() - skin_in[0].mean()) < 0.06  # his face stays as bright as it was


def test_greys_stay_grey_whites_near_white_blacks_black():
    ramp = np.linspace(0, 1, 33)[:, None] * np.ones(3)
    out = grade.render(ramp, FILM)
    assert np.ptp(out, axis=1).max() < 0.012  # the split tone is faint
    assert out[0].max() < 0.005 and 0.95 < out[-1].min() <= 0.98
    assert np.all(np.diff(out.mean(axis=1)) > 0)  # no bump, no clip on the way up


def test_darkening_a_clip_keeps_a_white_wall_white():
    out = grade.render(np.array([[1.0, 1.0, 1.0], [0.97, 0.97, 0.97]]), FILM, stops=-0.35)
    assert out.min() > 0.93


def test_softened_look_sits_between_neutral_and_full():
    px = np.random.default_rng(4).random((500, 3))
    full, half = grade.render(px, FILM), grade.render(px, FILM, strength=0.5)
    assert np.allclose(half, (full + grade.render(px, grade.NEUTRAL)) / 2, atol=1e-6)


def test_finish_is_linear_light_one_factor_for_all_channels_and_grain_on_brightness(tmp_path):
    f = grade.finish(FILM, 0.3, 0.6, tag="f2", size=(108, 192), work=tmp_path)
    assert f.startswith("format=gbrp16le,lutrgb=") and "pow(val/65535,2.4)" in f
    assert "blend=all_mode=addition" in f and "blend=all_mode=multiply" in f and "maskedmerge" in f
    assert f.index("pow(val/65535,1/2.4)") < f.index("format=yuv444p,noise=c0s")  # grain last, on Y
    assert "lut2" not in f and "screen" not in f
    assert (tmp_path / "light_f2_0.300_0.600.png").exists()
    assert grade.finish(grade.NEUTRAL) == ""


@needs_ffmpeg
def test_light_mask_is_stops_around_the_subject_with_no_edge(tmp_path):
    from stylebrain import media
    m = grade.light_mask(tmp_path / "m.png", 120, 214, 0.3, 0.4, relight=0.65, vignette=0.2)
    img = media.read_frame(str(m), 0).astype(float)[:, :, 0] / 255
    assert img[int(214 * 0.4), int(120 * 0.3)] > 0.98
    assert 2 ** -0.9 < img.min() < 2 ** -0.5
    assert np.abs(np.diff(img, axis=0)).max() < 0.03 and np.abs(np.diff(img, axis=1)).max() < 0.03


@needs_ffmpeg
def test_finish_on_a_gym_like_frame(tmp_path):
    # The subject keeps his light, the room falls without changing colour, a lamp stays a lamp,
    # nothing without a light source glows, and grain adds no colour.
    from stylebrain import media
    img = np.zeros((568, 320, 3)) + [0.42, 0.44, 0.47]          # grey-blue room
    img[150:300, 120:200] = GYM["skin"]                          # the subject, around (0.5, 0.4)
    img[440:520, 20:120] = GYM["red plate"]                      # a plate in the corner
    img[20:40, 10:60] = 1.0                                      # a strip light
    src = tmp_path / "s.png"
    signature.save_image((img * 255).round().astype(np.uint8), src)
    lut = signature.write(tmp_path / "f.cube", signature.get("film"))
    shot = lambda name, finish: media.read_frame(str(signature.grade_image(  # noqa: E731
        src, tmp_path / name, "film", lut=lut, width=320, at=(0.5, 0.4), finish=finish)), 0).astype(float) / 255
    plain, out = shot("p.png", False), shot("o.png", True)
    face, plate, lamp = (slice(180, 280), slice(140, 180)), (slice(460, 500), slice(40, 100)), (slice(25, 35), slice(20, 50))
    assert abs(out[face].mean() / plain[face].mean() - 1) < 0.04
    assert out[plate].mean() < 0.93 * plain[plate].mean()
    sat = lambda a: float(chroma(a.reshape(-1, 3).mean(axis=0)) / a.reshape(-1, 3).mean(axis=0).max())  # noqa: E731
    assert sat(out[plate]) < sat(plain[plate]) * 1.05            # darker, not more colourful
    assert out[lamp].mean() > 0.93
    assert grade.colourfulness(out) <= grade.colourfulness(plain) * 1.08
    assert grade.colourfulness(out) <= grade.colourfulness(img) * 1.0


@needs_ffmpeg
def test_trace_lists_every_stage_and_none_goes_over(tmp_path):
    from stylebrain import media
    src = tmp_path / "s.png"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x568", "-frames:v", "1", str(src)])
    rows = signature.trace(src, "film", width=160)
    stages = [r["stage"] for r in rows]
    assert stages[0] == "source" and {"contrast", "density", "halation", "relight", "grain"} <= set(stages)
    assert all(r["ratio"] <= 1.1 for r in rows)


def test_log_luts_are_named_for_their_camera(tmp_path):
    path = signature.make("film", base=tmp_path, source="slog3")
    assert path.name == "sig-film-slog3.cube"
    from stylebrain.edl import EditError
    with pytest.raises(EditError):
        signature.make("blaze", base=tmp_path, source="slog3")

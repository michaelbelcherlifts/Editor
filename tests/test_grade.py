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
    assert f.startswith("format=gbrp16le,") and "pow(val/65535,2.4)" in f
    assert "blend=all_mode=addition" in f and "blend=all_mode=multiply" in f
    assert f.count("maskedmerge") == 2 and "skin.cube" in f  # lamps kept; skin takes none of it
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


# ---- neon: a stylised look in the same stages --------------------------------

NEON = grade.get("neon")


def test_neon_tints_blacks_cyan_blue_and_bright_greys_magenta_but_never_skin():
    dark, light = grade.render(np.array([[0.2] * 3, [0.75] * 3]), NEON)
    assert dark[2] > dark[0] + 0.012 and dark[1] >= dark[0]          # cyan-blue in the shadows
    assert light[0] > light[1] + 0.008 and light[2] > light[1]       # magenta-pink up top
    skin_in = np.array([GYM["skin"], (0.55, 0.36, 0.28), (0.9, 0.72, 0.62)])
    skin = grade.render(skin_in, NEON)
    h = signature._hsv
    assert np.abs(h(skin)[0] - h(skin_in)[0]).max() < 5
    assert np.all(chroma(skin) <= chroma(skin_in) * 1.03)


@pytest.mark.parametrize("name", list(GYM))
def test_neon_adds_no_colour_to_things_that_already_have_one(name):
    src = np.array([GYM[name]])
    assert chroma(grade.render(src, NEON))[0] <= chroma(src)[0] * 1.03


def test_neon_finish_has_bloom_coloured_room_light_and_fringing(tmp_path):
    f = grade.finish(NEON, 0.5, 0.4, tag="n", size=(108, 192), work=tmp_path)
    assert f.count("blend=all_mode=addition") == 2 and "rgbashift=rh=-1:bh=1" in f
    assert f.index("rgbashift") < f.index("noise=") and f.index("pow(val/65535,1/2.4)") < f.index("rgbashift")
    assert "rgbashift" not in grade.finish(FILM, size=(108, 192), work=tmp_path)


@needs_ffmpeg
def test_neon_room_goes_cyan_one_side_magenta_the_other_and_he_stays_in_clean_light(tmp_path):
    from stylebrain import media
    m = grade.light_mask(tmp_path / "m.png", 120, 214, 0.5, 0.4, relight=1.0, vignette=0.3, colour=0.9,
                         left=NEON.room_left, right=NEON.room_right)
    img = media.read_frame(str(m), 0).astype(float) / 255
    centre, left, right = img[int(214 * 0.4), 60], img[190, 6], img[190, 113]
    assert centre.min() > 0.98 and np.ptp(centre) < 0.01
    assert left[2] > left[0] * 1.8 and right[0] > right[1] * 1.8
    assert max(np.abs(np.diff(img, axis=a)).max() for a in (0, 1)) < 0.06  # no edge (120 px wide: a ninth of this per pixel at 1080)

    frame = np.zeros((568, 320, 3)) + 0.5
    frame[150:300, 120:200] = GYM["skin"]
    src = tmp_path / "s.png"
    signature.save_image((frame * 255).round().astype(np.uint8), src)
    lut = signature.write(tmp_path / "n.cube", signature.get("neon"))
    shot = lambda name, finish: media.read_frame(str(signature.grade_image(  # noqa: E731
        src, tmp_path / name, "neon", lut=lut, width=320, at=(0.5, 0.4), finish=finish)), 0).astype(float) / 255
    plain, out = shot("p.png", False), shot("o.png", True)
    face = (slice(190, 270), slice(145, 175))
    a, b = out[face].reshape(-1, 3).mean(axis=0), plain[face].reshape(-1, 3).mean(axis=0)
    assert np.abs(a / b - 1).max() < 0.05  # his skin: same brightness, same colour


def test_skin_matte_takes_light_and_dark_skin_and_leaves_walls_and_kit():
    skin = [(0.78, 0.56, 0.45), (0.45, 0.28, 0.2), (0.9, 0.7, 0.58), (0.3, 0.18, 0.13)]
    other = [(0.85, 0.82, 0.76), (0.5, 0.5, 0.5), (0.75, 0.12, 0.12), (0.15, 0.25, 0.6), (0.3, 0.6, 0.3),
             (0.05, 0.03, 0.02)]
    assert grade.skin_weight(np.array(skin)).min() > 0.9
    assert grade.skin_weight(np.array(other)).max() < 0.1


@needs_ffmpeg
def test_coloured_room_light_never_lands_on_skin_wherever_he_stands(tmp_path):
    # The Mac check of neon round 1: cyan on his frame-left arm, magenta on his face, skin 2 to 11
    # degrees pinker. The light is aimed at the middle here and he stands at the edges.
    from stylebrain import media
    frame = np.zeros((568, 320, 3)) + 0.5
    frame[100:260, 10:70] = GYM["skin"]
    frame[300:460, 250:310] = (0.45, 0.28, 0.2)
    src = tmp_path / "s.png"
    signature.save_image((frame * 255).round().astype(np.uint8), src)
    lut = signature.write(tmp_path / "n.cube", signature.get("neon"))
    shot = lambda name, finish: media.read_frame(str(signature.grade_image(  # noqa: E731
        src, tmp_path / name, "neon", lut=lut, width=320, at=(0.5, 0.45), finish=finish)), 0).astype(float) / 255
    plain, out = shot("p.png", False), shot("o.png", True)
    for box in ((slice(120, 240), slice(25, 55)), (slice(320, 440), slice(265, 295))):
        a, b = out[box].reshape(-1, 3).mean(axis=0), plain[box].reshape(-1, 3).mean(axis=0)
        assert np.abs(a / b - 1).max() < 0.05
    wall_left, wall_right = out[480:540, 10:60].reshape(-1, 3).mean(axis=0), out[40:90, 260:310].reshape(-1, 3).mean(axis=0)
    assert wall_left[2] > wall_left[0] * 1.08 and wall_right[0] > wall_right[1] * 1.08  # the room still takes it


# ---- depth: him and the room graded apart ------------------------------------

def _gym(tmp_path):
    """A grey room, a strip light, and a man in a grey shirt (so only a person matte can find him)."""
    frame = np.zeros((568, 320, 3)) + 0.45
    frame[20:40, 10:60] = 1.0
    frame[150:260, 130:190] = GYM["skin"]
    frame[260:480, 110:210] = (0.5, 0.5, 0.52)
    src = tmp_path / "s.png"
    signature.save_image((frame * 255).round().astype(np.uint8), src)
    m = np.zeros((568, 320))
    m[150:480, 110:210] = 1.0
    from stylebrain.people import shape_matte
    matte = signature.save_gray(shape_matte(m), tmp_path / "matte.png")
    return src, matte


@needs_ffmpeg
@pytest.mark.parametrize("name", ["film", "neon"])
def test_with_a_person_matte_he_comes_forward_and_the_look_stays_behind_him(tmp_path, name):
    # Michael: "bring myself and whatever object I'm interacting with forward ... edit myself
    # separately ... the background and everything else has this fake halation".
    pytest.importorskip("cv2")
    from stylebrain import media
    src, matte = _gym(tmp_path)
    lut = signature.write(tmp_path / "l.cube", signature.get(name))
    shot = lambda out, **kw: media.read_frame(str(signature.grade_image(  # noqa: E731
        src, tmp_path / out, name, lut=lut, width=320, at=(0.2, 0.2), **kw)), 0).astype(float) / 255
    plain, flat, deep = shot("p.png", finish=False), shot("f.png"), shot("d.png", matte=matte)
    shirt, face, room = (slice(300, 440), slice(135, 185)), (slice(170, 240), slice(145, 175)), (slice(500, 560), slice(230, 310))
    mean = lambda a, box: a[box].reshape(-1, 3).mean(axis=0)  # noqa: E731
    lift = 2 ** (grade.get(name).subject_lift / 2.4)
    for box in (shirt, face):   # him: the clean grade, a touch brighter, no colour added
        assert np.abs(mean(deep, box) / (mean(plain, box) * lift) - 1).max() < 0.04
    assert mean(flat, shirt).mean() < mean(plain, shirt).mean() * 0.97   # without the matte the room light lands on him
    assert mean(deep, room).mean() < mean(plain, room).mean() * 0.9      # the room still falls
    assert mean(deep, shirt).mean() > mean(deep, room).mean() * 1.2      # so he stands out from it


@needs_ffmpeg
def test_export_lines_the_clip_matte_up_with_each_piece(tmp_path):
    from stylebrain import export, media
    from stylebrain.edl import EditList
    clip, lut = tmp_path / "c.mp4", tmp_path / "a.cube"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=2", "-pix_fmt", "yuv420p",
               str(clip)])
    signature.write(lut, signature.get("neon"))
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=90x160:r=10:d=1", "-pix_fmt", "yuv420p",
               str(lut) + ".matte.mp4"])
    (tmp_path / "a.cube.json").write_text('{"x": 0.5, "y": 0.5, "matte": true, "matte_start": 0.5}')
    e = EditList.from_clip(str(clip), 20, 10.0).set_signature({str(clip): str(lut)}, "neon")
    f = export._finish(e, str(clip), 0, (90, 160), tmp_path, src_in=12, framing="scale=90:160")
    assert "a.cube.matte.mp4" in f and "seek_point=0.7000" in f and "fps=10,setpts=PTS-STARTPTS,scale=90:160" in f
    out = tmp_path / "o.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", str(clip), "-filter_complex",
               f"[0:v]fps=10,trim=end_frame=5,setpts=PTS-STARTPTS,scale=90:160{export._look(e, str(clip))}{f},"
               f"format=yuv420p[v]", "-map", "[v]", str(out)])
    assert media.info(str(out)).duration == pytest.approx(0.5, abs=0.11)
    assert signature.matte_of(tmp_path / "none.cube") == (None, 0.0)


@needs_ffmpeg
def test_sign_edit_without_mediapipe_says_so_and_still_grades(tmp_path, monkeypatch):
    from stylebrain import media, people
    from stylebrain.edl import EditError, EditList

    def no_mask(*a, **k):
        raise EditError("a person mask needs MediaPipe; run `uv sync --extra people`")
    monkeypatch.setattr(people, "person_matte_video", no_mask)
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=1", "-pix_fmt", "yuv420p",
               str(clip)])
    looks, found = signature.sign_edit(EditList.from_clip(str(clip), 10, 10.0), "film", tmp_path / "looks")
    assert "no person mask, skin only" in found[0].line() and signature.matte_of(looks[str(clip)]) == (None, 0.0)


def test_matte_grows_to_take_in_what_he_holds_and_has_no_edge():
    pytest.importorskip("cv2")
    from stylebrain.people import shape_matte
    m = np.zeros((200, 100))
    m[60:140, 40:60] = 1.0
    out = shape_matte(m)
    assert out[100, 50] > 0.99 and out[100, 37] > 0.6 and out[100, 20] < 0.02  # a bar 3 px beside his hand comes too
    assert np.abs(np.diff(out, axis=1)).max() < 0.35

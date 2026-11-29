"""Techniques from the 23 reels Michael saved in Nov 2026 (my-reels/study-dm): band slice,
blackout cuts, the ghost pose stack, hollow text and the arsenal entries that go with them."""
import shutil
from pathlib import Path

import pytest

from stylebrain import arsenal, transitions
from stylebrain.edl import EditError, EditList, Segment

np = pytest.importorskip("numpy")
ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def _stripes(h=48, w=64):
    f = np.zeros((h, w, 3), dtype=np.uint8)
    f[:, : w // 2] = 255
    return f


def test_slice_moves_bands_opposite_ways_and_is_repeatable():
    f = _stripes()
    assert (transitions.blur_frame(f, 0, "slice") == f).all()
    out = transitions.blur_frame(f, 1.0, "slice")
    assert out.shape == f.shape and not (out == f).all()
    # neighbouring bands slide in opposite directions
    offs = transitions.slice_offsets(transitions.SLICE_BANDS)
    assert all(a * b < 0 for a, b in zip(offs, offs[1:]))
    assert offs == transitions.slice_offsets(transitions.SLICE_BANDS)
    # the bands wrap round, so no pixel is lost: each row keeps its colours
    assert (np.sort(out.reshape(-1, 3), axis=0) == np.sort(f.reshape(-1, 3), axis=0)).all()


def test_slice_bakes_through_apply(tmp_path):
    made = []

    def baker(src, start, frames, out, fps, kind, outgoing, direction):
        made.append((kind, outgoing))
        Path(out).write_bytes(b"")
    edit = EditList(30.0, (Segment("a.mp4", 0, 60), Segment("b.mp4", 0, 60)))
    for kind in ("slice",):
        new, lines = transitions.apply(edit, 60, kind, tmp_path, frames=3, baker=baker)
        assert new.duration == edit.duration
    assert made == [("slice", True), ("slice", False)]
    assert "band slice" in lines[0]


def test_dark_runs_find_a_hand_over_the_lens():
    levels = [0.5] * 10 + [0.03] * 4 + [0.5] * 5 + [0.04] + [0.5] * 3
    runs = transitions.dark_runs(levels, fps=10)
    assert runs == [(1.0, 1.4)]          # the one-frame dip is too short to cut on
    assert transitions.dark_runs([0.01] * 3, fps=10) == [(0.0, 0.3)]


@ffmpeg
def test_cover_points_on_real_frames(tmp_path):
    from stylebrain import media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=64x36:r=24:d=1",
               "-f", "lavfi", "-i", "color=c=black:s=64x36:r=24:d=0.25", "-f", "lavfi", "-i",
               "color=c=white:s=64x36:r=24:d=1", "-filter_complex", "[0][1][2]concat=n=3:v=1", "-pix_fmt",
               "yuv420p", str(clip)])
    runs = transitions.cover_points(str(clip))
    assert len(runs) == 1 and abs(runs[0][0] - 1.0) < 0.1 and abs(runs[0][1] - 1.25) < 0.1


def test_outline_is_the_rim_only():
    from stylebrain.people import outline
    a = np.zeros((20, 20), dtype=np.float32)
    a[5:15, 5:15] = 1
    rim = outline(a, 2)
    assert rim[5, 5] == 1 and rim[6, 10] == 1 and rim[10, 10] == 0 and rim[0, 0] == 0
    assert (outline(a, 0) == 0).all()


def test_hollow_draws_the_outline_across_the_person():
    from stylebrain.people import composite
    bg = np.full((20, 20, 3), 40, dtype=np.uint8)
    text = np.zeros((20, 20, 4), dtype=np.uint8)
    text[5:15, 5:15] = (250, 250, 250, 255)
    person = np.zeros((20, 20), dtype=np.float32)
    person[:, 10:] = 1
    plain = composite(bg, text, person)
    hollow = composite(bg, text, person, hollow=2)
    assert plain[10, 7, 0] == 250 and hollow[10, 7, 0] == 250       # solid behind him, left half
    assert plain[10, 12, 0] == 40 and hollow[10, 12, 0] == 40        # inside a letter over him: him
    assert plain[5, 12, 0] == 40 and hollow[5, 12, 0] == 250         # the letter's edge over him: outline


def test_stack_filter_greys_the_ghosts_only():
    from stylebrain.bake import stack_filter
    f = stack_filter(1080, 1920, band=0.3, fade=0.8)
    assert f.count("hue=s=0") == 2 and "fade=t=in:st=0:d=0.8:alpha=1" in f and "overlay=0:1344" in f
    assert "saturation" not in f and "hue=s=0" not in stack_filter(colour=True)
    with pytest.raises(EditError):
        stack_filter(band=0.6)


@ffmpeg
def test_ghost_stack_writes_a_vertical_clip(tmp_path):
    from stylebrain import media
    from stylebrain.bake import ghost_stack
    src = tmp_path / "pose.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x90:r=30:d=3", "-pix_fmt",
               "yuv420p", str(src)])
    out = ghost_stack(str(src), str(tmp_path / "s.mp4"), 1.0, 2.0, width=180, height=320)
    i = media.info(out)
    assert (i.width, i.height) == (180, 320) and abs(i.duration - 1.0) < 0.1


def test_study_entries_are_in_the_arsenal():
    ids = {e["id"] for e in arsenal.load()}
    for want in ("cut-maskflash", "tr-band-slice", "cut-lens-blackout", "tr-camera-flash", "cut-ghost-stack",
                 "text-hollow-behind", "pair-riser-reveal", "pair-shutter-still", "pair-camera-flash",
                 "pair-whoosh-whip", "type-serif-classic", "type-serif-italic-mix"):
        assert want in ids, want
    for e in arsenal.load():
        if "study-dm" in e.get("sources", []):
            assert e.get("creators"), e["id"]


def test_new_sounds_are_made_here():
    from stylebrain.sfx import BASICS
    for name in ("shutter", "flash"):
        assert name in BASICS
    tags = {t for _s, _c, ts in BASICS.values() for t in ts}
    wanted = {s["tag"] for e in arsenal.load() if "study-dm" in e.get("sources", []) for s in e.get("sfx", [])}
    assert wanted <= tags | set(BASICS)


def test_three_questions_read_the_opening():
    from stylebrain import story
    full = story.three_questions("Why your bench stalls: I wasted two years before I learned this")
    assert full["count"] == 3 and full["add"] == []
    none = story.three_questions("Leg day.")
    assert none["count"] == 0 and len(none["add"]) == 3
    long = story.three_questions(" ".join(["you"] * 30) + " why 3")
    assert any("keep it simple" in a for a in long["add"])
    out = story.check_script("Why your squat stalls at 315.\nYou skip one thing.\nI fixed it in 6 weeks.")
    assert out["three_questions"]["count"] == 3

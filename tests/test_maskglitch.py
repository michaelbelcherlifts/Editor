from pathlib import Path

import numpy as np
import pytest

from stylebrain import maskglitch, media
from stylebrain.edl import EditError, EditList, Overlay, Segment


def test_beats_end_on_the_outgoing_shot():
    assert maskglitch.beats(4) == ["silhouette", "outgoing", "colour", "outgoing"]
    assert maskglitch.beats(2) == ["colour", "outgoing"]
    assert maskglitch.beats(6)[-1] == "outgoing"


def test_glitch_frame_draws_the_subject_inside_its_matte_only():
    out = np.full((20, 20, 3), 50, np.uint8)
    inc = np.full((20, 20, 3), 200, np.uint8)
    inc[:, :, 0] = 10
    m = np.zeros((20, 20), np.float32)
    m[5:15, 5:15] = 1
    s = maskglitch.glitch_frame(out, inc, m, "silhouette")
    assert s[10, 10].tolist() == [255, 255, 255] and s[0, 0].tolist() == [50, 50, 50]
    c = maskglitch.glitch_frame(out, inc, m, "colour")
    assert c[10, 10].tolist() == [10, 200, 200] and c[0, 0].tolist() == [50, 50, 50]
    assert (maskglitch.glitch_frame(out, inc, m, "outgoing") == out).all()


def test_centre_matte_finds_a_central_object():
    img = np.full((120, 90, 3), (40, 90, 160), np.uint8)       # blue sky
    img[20:110, 35:55] = (230, 230, 220)                       # a pale tower in the middle
    m = maskglitch.centre_matte(img)
    assert m[60, 45] > 0.8 and m[60, 10] < 0.2


def test_apply_bakes_the_outgoing_tail_with_the_next_shot(tmp_path):
    edit = EditList(30.0, (Segment("a.mp4", 0, 60), Segment("b.mp4", 30, 90)), (Overlay("t", "t.mov", 70, 10),))
    made = []

    def fake(src, start, frames, out, fps, incoming, incoming_at, mask, method):
        made.append((src, round(start, 3), frames, incoming, incoming_at, method))
        Path(out).write_bytes(b"")
    new, lines = maskglitch.apply(edit, 61, tmp_path, frames=4, baker=fake)
    assert made == [("a.mp4", round(56 / 30, 3), 4, "b.mp4", 1.0, "auto")]
    assert [s.duration for s in new.segments] == [56, 4, 60] and new.duration == edit.duration
    assert new.overlays == edit.overlays and "frame 60" in lines[0]
    maskglitch.apply(edit, 60, tmp_path, frames=4, baker=fake)       # reuses the baked file
    assert len(made) == 1
    with pytest.raises(EditError):
        maskglitch.apply(edit, 100, tmp_path, baker=fake)
    with pytest.raises(EditError):
        maskglitch.apply(edit, 60, tmp_path, frames=1, baker=fake)


def test_bake_with_a_mask_picture(tmp_path):
    import cv2
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=64x64:r=10:d=1", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=64x64:r=10:d=1", str(b)])
    mask = np.zeros((64, 64), np.uint8)
    mask[16:48, 16:48] = 255
    cv2.imwrite(str(tmp_path / "m.png"), mask)
    out = maskglitch.bake(str(a), 0.0, 4, tmp_path / "o.mp4", 10, str(b), 0.0, str(tmp_path / "m.png"))
    r = media.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    f = np.frombuffer(r.stdout, np.uint8).reshape(-1, 64, 64, 3).astype(int)
    assert len(f) == 4
    assert f[0, 32, 32].min() > 220 and f[0, 2, 2].max() < 30          # white silhouette, room untouched
    assert f[2, 32, 32, 0] > 180 and f[2, 32, 32, 1] < 60              # the red subject in colour
    assert f[1, 32, 32].max() < 30 and f[3, 32, 32].max() < 30         # the outgoing shot between

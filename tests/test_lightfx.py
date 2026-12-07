import numpy as np
import pytest

from stylebrain import arsenal, lightfx, media
from stylebrain.edl import EditError


def _frame():
    f = np.full((96, 64, 3), 90, np.uint8)
    f[20:30, 20:40] = 255                     # a lamp
    f[50:80, 10:50] = (170, 120, 95)          # skin
    return f


def test_every_preset_runs_and_is_in_the_arsenal():
    f = _frame()
    ids = {e["id"] for e in arsenal.load() if e["kind"] == "light"}
    for name in lightfx.presets():
        out = lightfx.apply_frame(f, lightfx.steps_for(name), n=3)
        assert out.shape == f.shape and out.dtype == np.uint8
        assert f"fx-{name}" in ids
    assert len(lightfx.presets()) >= 50


def test_halation_comes_from_the_lights_only_and_adds_no_saturation():
    f = _frame()
    out = lightfx.apply_frame(f, [["halation", {"strength": 0.6}]]).astype(int)
    assert out[32, 30, 0] > f[32, 30, 0] + 3                 # red glow just below the lamp
    assert abs(out[70, 30] - f[70, 30].astype(int)).max() <= 2   # skin far away untouched
    sat = lambda p: (p.max() - p.min()) / max(1, p.max())    # noqa: E731
    assert sat(out[70, 30]) <= sat(f[70, 30].astype(int)) + 0.01


def test_grain_is_luminance_only_and_changes_every_frame():
    f = np.full((64, 64, 3), 128, np.uint8)
    a = lightfx.apply_frame(f, [["grain", {"strength": 0.1}]], n=1).astype(int)
    b = lightfx.apply_frame(f, [["grain", {"strength": 0.1}]], n=2).astype(int)
    assert (a[..., 0] == a[..., 1]).all() and (a[..., 1] == a[..., 2]).all()   # no colour noise
    assert (a != b).any() and a.std() > 1


def test_vignette_and_leak_and_lens():
    f = np.full((96, 64, 3), 150, np.uint8)
    v = lightfx.apply_frame(f, [["vignette", {"strength": 0.5}]])
    assert v[2, 2, 0] < v[48, 32, 0] - 20
    leak = lightfx.apply_frame(f, [["light_leak", {"edge": "left", "colour": "#ff8a3d"}]])
    assert leak[48, 2, 0] > leak[48, 60, 0] and leak[48, 2, 0] >= leak[48, 2, 2]
    assert lightfx.apply_frame(f, [["lens_distort", {"amount": 0.1}]]).shape == f.shape
    with pytest.raises(EditError):
        lightfx.apply_frame(f, [["light_leak", {"edge": "middle"}]])
    with pytest.raises(EditError):
        lightfx.apply_frame(f, [["grain", {"nope": 1}]])
    with pytest.raises(EditError):
        lightfx.steps_for("no-such-preset")


def test_bake_fx_on_a_clip(tmp_path):
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=1.5", str(clip)])
    out = lightfx.bake_fx(str(clip), str(tmp_path / "o.mp4"), lightfx.steps_for("super8"), 0.3, 1.2, fade=0.2)
    assert media.info(out).duration > 1.3
    photo = tmp_path / "p.png"
    media.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-frames:v", "1", str(photo)])
    assert (tmp_path / "q.png").name in lightfx.still_fx(str(photo), str(tmp_path / "q.png"), lightfx.steps_for("cinema-35"))


def test_previews_for_light_and_grades(tmp_path):
    photo = tmp_path / "p.png"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x568:d=0.1", "-frames:v", "1", str(photo)])
    n = lightfx.draw_previews(str(photo), tmp_path / "fx", width=54, height=96)
    assert n == len(lightfx.presets()) + len(__import__("stylebrain.grades").grades.library())
    assert (tmp_path / "fx" / "fx-super8.jpg").exists() and (tmp_path / "fx" / "look-noir.jpg").exists()
    assert lightfx.draw_previews(str(photo), tmp_path / "fx", width=54, height=96) == 0

import numpy as np
import pytest

from stylebrain import hud, media
from stylebrain.edl import EditError


def test_at_interpolates_and_holds():
    path = [[0.0, 0.1, 0.2], [1.0, 0.3, 0.4]]
    assert hud._at(path, -1) == (0.1, 0.2) and hud._at(path, 5) == (0.3, 0.4)
    x, y = hud._at(path, 0.5)
    assert abs(x - 0.2) < 1e-9 and abs(y - 0.3) < 1e-9


def test_hud_frame_draws_boxes_and_the_zoom_panel():
    frame = np.zeros((400, 240, 3), np.uint8)
    frame[180:220, 100:140] = 200
    out = hud.hud_frame(frame, {"head": (0.5, 0.2), "right_hand": (0.5, 0.5)}, 0.0, inset="right_hand",
                        panel=(0.05, 0.7))
    green = (out[..., 1] > 200) & (out[..., 0] < 120)
    assert green.sum() > 100                                     # boxes, lines and labels in green
    side = int(240 * 0.34)
    panel = out[int(400 * 0.7) + 3:int(400 * 0.7) + side - 3, 15:15 + side - 6]
    assert panel.max() > 150 and (panel[..., 0] == panel[..., 2]).mean() > 0.9   # the grey zoom shows the bright patch
    assert (hud.hud_frame(frame, {"head": (0.5, 0.2)}, 0.0, glitch=1.0, seed=3) != frame).any()


def test_bake_only_touches_its_window(tmp_path):
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x202020:s=120x200:r=10:d=2", str(clip)])
    paths = {"head": [[0, 0.5, 0.3], [1, 0.5, 0.35]], "right_hand": [[0, 0.4, 0.6], [1, 0.45, 0.6]]}
    out = hud.bake(str(clip), str(tmp_path / "h.mp4"), paths, 0.5, 1.5, beats=[1.0], fade=0.01)

    def grab(t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", out, "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "rgb24", "-"])
        return np.frombuffer(r.stdout, np.uint8).reshape(200, 120, 3).astype(int)
    assert grab(0.2).max() < 60 and grab(1.8).max() < 60          # untouched outside
    assert (grab(0.8)[..., 1] > 180).sum() > 30                    # green HUD inside
    with pytest.raises(EditError):
        hud.bake(str(clip), str(tmp_path / "x.mp4"), {})
    with pytest.raises(EditError):
        hud.bake(str(clip), str(tmp_path / "x.mp4"), paths, inset="feet")

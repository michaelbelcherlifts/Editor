import json

import numpy as np
import pytest

from stylebrain import bodypose as bp
from stylebrain.edl import EditError
from stylebrain.follow import anchor_path, follow_label
from stylebrain.templates import TEMPLATES


def _track(n=20, lost=()):
    times, image = [], []
    for i in range(n):
        times.append(i * 0.1)
        if i in lost:
            image.append(None)
            continue
        a = np.zeros((33, 4), np.float32)
        x = 0.3 + 0.02 * i
        a[:, 0], a[:, 1], a[:, 3] = x, 0.5, 1.0
        a[bp.NOSE, 1] = a[bp.L_EAR, 1] = a[bp.R_EAR, 1] = 0.30
        a[bp.L_SHOULDER, 1] = a[bp.R_SHOULDER, 1] = 0.40
        image.append(a)
    return bp.Track("clip.mp4", times, image, [None] * n, 1080, 1920)


def test_path_follows_and_sits_above_the_nose():
    p = anchor_path(_track(), "head", smooth=0)
    assert len(p) == 20 and p[0][0] == 0
    assert p[-1][1] > p[0][1]                       # moves right with him
    assert all(abs(y - (0.30 - 0.075)) < 1e-3 for _, _, y in p)


def test_smoothing_lags_and_gaps_are_bridged():
    raw = anchor_path(_track(), "chest", smooth=0)
    soft = anchor_path(_track(), "chest", smooth=0.6)
    assert soft[-1][1] < raw[-1][1]
    bridged = anchor_path(_track(lost=(5, 6, 7)), "hips", smooth=0)
    assert len(bridged) == 20 and 0.39 < bridged[6][1] < 0.43


def test_window_and_errors():
    p = anchor_path(_track(), "feet", start=0.5, end=1.0)
    assert p[0][0] == 0 and len(p) == 6
    with pytest.raises(EditError):
        anchor_path(_track(), "elbow")
    with pytest.raises(EditError):
        anchor_path(_track(n=20, lost=range(20)), "head")


@pytest.mark.parametrize("style", ["tag", "bubble", "pixel"])
def test_label_styles_build(style, tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps([[0, 0.4, 0.3], [2, 0.6, 0.35]]))
    html, dur = follow_label(str(path), "MICHAEL", "516 DOTS", style, duration=3)
    assert dur == 3 and "window.seek" in html and "[[0.0, 0.4, 0.3]" in html
    assert ("MICHAEL" in html) and ("516 DOTS" in html)
    assert "follow_label" in TEMPLATES


def test_label_rejects_bad_input():
    with pytest.raises(EditError):
        follow_label(style="sticker")
    with pytest.raises(EditError):
        follow_label(text=" ")
    with pytest.raises(EditError):
        follow_label(path="nowhere.json")

import json
import shutil
from pathlib import Path

import pytest

from stylebrain import ps2
from stylebrain.edl import EditError

SCENE = Path(__file__).parents[1] / "library" / "ps2" / "west-point-chem-teacher.json"


def tiny():
    return {"duration": 1.0, "sets": ["classroom"],
            "cast": [{"id": "a", "name": "A", "acts": [{"t": 0, "do": "talk", "expr": "happy"}]}],
            "shots": [{"t": 0, "from": [0, 1.5, 3], "look": [0, 1.2, 0]}],
            "lines": [{"t": 0, "dur": 1, "who": "a", "text": "Hi."}], "pops": [{"t": 0.2, "text": "WOW"}]}


def test_saved_story_scene_is_valid():
    scene = ps2.load_scene(SCENE)
    assert ps2.check_scene(scene) == []
    html = ps2.scene_html(scene)
    assert "window.SCENE" in html and "Press Start 2P" in html


def test_check_scene_names_each_problem():
    bad = tiny()
    bad["cast"][0]["acts"].append({"t": 0.5, "do": "moonwalk", "expr": "bored"})
    bad["lines"].append({"t": 0.1, "who": "ghost", "text": "boo"})
    bad["shots"].append({"t": -1, "from": [0, 0, 1], "look": [0, 0, 0]})
    problems = " | ".join(ps2.check_scene(bad))
    for word in ("moonwalk", "bored", "ghost", "time order"):
        assert word in problems
    with pytest.raises(EditError):
        ps2.scene_html(bad)


def test_sets_expand_into_props_and_unknown_set_is_refused():
    props = ps2.scene_props({"sets": ["gym", {"name": "street", "at": [50, 0]}], "props": [{"size": [1, 1, 1], "at": [0, 0, 0], "color": "#fff"}]})
    assert len(props) > 20
    assert any(abs(p["at"][0] - 50) < 10 for p in props)
    with pytest.raises(EditError):
        ps2.scene_props({"sets": ["moon"]})


def test_sound_bed_has_blips_and_hits(tmp_path):
    np = pytest.importorskip("numpy")
    import wave
    out = ps2.story_sound(tiny(), tmp_path / "bed.wav")
    with wave.open(str(out)) as f:
        assert f.getframerate() == 32000
        a = np.frombuffer(f.readframes(f.getnframes()), np.int16)
    assert len(a) == 32000 and np.abs(a).max() > 10000


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_render_draws_a_lit_low_poly_frame(tmp_path):
    pytest.importorskip("playwright")
    np = pytest.importorskip("numpy")
    from stylebrain import media
    out = ps2.render_story(tiny(), tmp_path / "s.mp4", fps=4)
    raw = media.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(out), "-frames:v", "1",
                     "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]).stdout
    img = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3)
    pic = img[ps2.PIC_TOP:ps2.PIC_TOP + ps2.PIC_H]
    assert pic.mean() > 25 and pic.std() > 10        # a lit room, not a black frame
    assert img[:200].mean() < 5                       # the bars above stay black
    info = json.loads(media.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)]).stdout)
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}

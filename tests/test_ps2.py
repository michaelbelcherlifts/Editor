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


def test_speak_lines_fits_each_line_to_its_audio(tmp_path):
    np = pytest.importorskip("numpy")
    scene = tiny()
    scene["lines"] = [{"t": 0, "dur": 0.5, "who": "a", "text": "You're a skinny b*tch.", "say": "You're a skinny", "bleep": True},
                      {"t": 0.6, "dur": 1, "text": "I was 18."}]
    scene["voices"] = {"a": {"engine": "kokoro", "voice": "am_onyx"}, "me": {"engine": "clone", "ref": "x.wav"}}
    said = []

    def fake(text, spec):
        said.append((text, spec["engine"]))
        return np.full(24000, 0.1, np.float32), 24000          # one second of "speech"

    out = ps2.speak_lines(scene, tmp_path, {"kokoro": fake, "clone": fake})
    assert said == [("You're a skinny", "kokoro"), ("I was 18.", "clone")]   # narrator is him by default
    assert out["lines"][0]["dur"] > 1.3                       # one second plus the bleep plus a breath
    assert set(out["voice_files"]) == {"0", "1"}
    bed = ps2.story_sound({**out, "duration": 3.0}, tmp_path / "bed.wav")
    assert bed.exists()
    with pytest.raises(EditError):
        ps2.speak_lines({**scene, "voices": {"a": {"engine": "robot"}}}, tmp_path, {"kokoro": fake})


def test_word_captions_option_is_in_the_page():
    scene = {**tiny(), "captions": "words"}
    html = ps2.scene_html(scene)
    assert 'id="word"' in html and '"captions": "words"' in html


def test_crowd_and_uniforms_fill_in_the_cast():
    scene = tiny()
    scene["cast"][0]["uniform"] = "camo"
    scene["crowd"] = [{"at": [1, 0, 0], "do": "sit"}, {"at": [2, 0, 0], "uniform": "pt", "acts": [{"t": 0, "do": "cheer"}]}]
    cast = ps2.full_cast(scene)
    assert len(cast) == 3
    assert cast[0]["shirtTex"] == "camo" and cast[0]["hat"] == "patrol" and cast[0]["name"] == "A"
    assert cast[1]["shirtTex"] == "cadet" and cast[1]["acts"][0]["do"] == "sit"
    assert cast[2]["logo"] and cast[2]["acts"][0]["do"] == "cheer"
    assert cast[1]["skin"] != cast[2]["skin"]            # extras don't all look alike
    scene["crowd"].append({"do": "moonwalk", "at": [0, 0, 0]})
    assert any("moonwalk" in p for p in ps2.check_scene(scene))


def test_west_point_set_is_bright_stone_and_grass():
    props = ps2.scene_props({"sets": [{"name": "westpoint", "at": [60, 0]}]})
    kinds = {p["tex"][0] for p in props if p.get("tex")}
    assert {"stone", "grass", "water", "flag", "windows"} <= kinds
    assert len(props) > 60


def test_music_bed_plays_and_ducks_under_a_voice(tmp_path):
    np = pytest.importorskip("numpy")
    import wave
    scene = tiny()
    scene["duration"] = 4.0
    scene["lines"] = [{"t": 2.0, "dur": 1.5, "text": "Hi."}]
    voice = tmp_path / "v.wav"
    with wave.open(str(voice), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(32000)
        f.writeframes(np.zeros(100, np.int16).tobytes())
    scene["voice_files"] = {"0": str(voice)}
    scene["pops"], scene["shots"] = [], scene["shots"][:1]
    scene["music"] = "chip"
    out = ps2.story_sound(scene, tmp_path / "bed.wav")
    with wave.open(str(out)) as f:
        a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(float)
    rms = lambda s, e: np.sqrt(np.mean(a[int(s * 32000):int(e * 32000)] ** 2))   # noqa: E731
    assert rms(0.5, 1.8) > 1000                      # the song plays
    assert rms(2.3, 3.2) < 0.6 * rms(0.5, 1.8)      # and dips under the spoken line


def test_characters_are_a_few_hundred_flat_triangles():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    from stylebrain.render import _browser
    scene = tiny()
    scene["crowd"] = [{"at": [1, 0, 0], "uniform": "camo"}]
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": ps2.W, "height": ps2.H})
        page.set_content(ps2.scene_html(scene), wait_until="load")
        tris = dict(page.evaluate("window.PS2_TRIS"))
        browser.close()
    for n in tris.values():
        assert 200 <= n <= 420, tris


def test_gym_actions_gear_and_shot_light_render():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    from stylebrain.render import _browser
    scene = tiny()
    scene["cast"][0].update({"barbell": "#2a62d8", "beret": "#c9b48a", "acts": [{"t": 0, "do": "bench"}]})
    scene["crowd"] = [{"at": [1, 0, 0], "do": "curl", "dumbbells": True}, {"at": [-1, 0, 0], "do": "march"}]
    scene["shots"][0].update({"sky": "#ffb36b", "light": {"color": "#ffd9a0"}, "fog": [20, 60]})
    scene["vignette"] = 0.2
    scene["props"] = [{"size": [1, 1, 0.1], "at": [0, 1, -2], "color": "#fff", "tex": ["poster", "#fff", "#111", "GO|GYM"], "texFront": True},
                      {"size": [1, 1, 0.1], "at": [2, 1, -2], "color": "#fff", "tex": ["books", "#6b4a2c", "#3a2718"]}]
    assert ps2.check_scene(scene) == []
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": ps2.W, "height": ps2.H})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(ps2.scene_html(scene), wait_until="load")
        page.evaluate("window.seek(0.5)")
        tris = dict(page.evaluate("window.PS2_TRIS"))
        browser.close()
    assert not errors
    assert all(n <= 420 for n in tris.values()), tris     # the bar and plates don't count as the person


def test_full_layout_fills_the_frame_with_hook_and_short_subtitles():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    from stylebrain.render import _browser
    scene = tiny()
    scene.update({"layout": "full", "hook": "pov: test", "duration": 2.0, "internal": [320, 240]})
    scene["lines"] = [{"t": 0, "dur": 2, "who": "a", "text": "Stop doing your chemistry homework."}]
    html = ps2.scene_html(scene)
    assert 'width="1080" height="1920"' in html and "pov: test" in html
    with sync_playwright() as p:
        browser = _browser(p)
        page = browser.new_page(viewport={"width": ps2.W, "height": ps2.H})
        page.set_content(html, wait_until="load")
        seen = []
        for t in (0.1, 0.9, 1.9):
            page.evaluate(f"window.seek({t})")
            seen.append(page.evaluate("[document.getElementById('subs').textContent, getComputedStyle(document.getElementById('subs')).color]"))
        hook_late = page.evaluate("window.seek(1.9) || document.getElementById('hook').style.opacity")
        browser.close()
    words = [s[0] for s in seen]
    assert len(set(words)) == 3 and all(1 <= len(w.split()) <= 3 for w in words), words
    assert seen[0][1] != "rgb(255, 255, 255)"         # a speaker who isn't the narrator gets a colour
    assert hook_late == "1"


def test_gradient_sky_and_scene_actions_render():
    pytest.importorskip("playwright")
    np = pytest.importorskip("numpy")
    scene = tiny()
    scene["sets"] = []
    scene.update({"sky": "#cfe8ff", "skyTop": "#1f5fd0", "layout": "full"})
    scene["cast"][0]["acts"] = [{"t": 0, "do": "salute"}]
    scene["crowd"] = [{"at": [1 + i * 0.6, 0, -1], "do": a} for i, a in enumerate(
        ("raisehand", "desksleep", "lookout", "whisper", "covermouth", "slapdesk", "laughback", "spot", "wipe"))]
    scene["crowd"].append({"at": [-1, 0, -1], "do": "carry", "plate": "#d8262a"})
    scene["shots"] = [{"t": 0, "from": [0, 1.5, 4], "look": [0, 3.5, 0]}]
    assert ps2.check_scene(scene) == []
    from PIL import Image
    path = ps2.stills(scene, [0.5], Path(__import__("tempfile").mkdtemp()))[0]
    img = np.asarray(Image.open(path).convert("RGB")).astype(float)
    top, low = img[40:80].mean(axis=(0, 1)), img[700:740].mean(axis=(0, 1))
    assert top[2] > top[0] + 60 and low[0] > top[0] + 40       # deep blue above, pale toward the horizon


def test_every_library_scene_passes_the_check():
    for path in sorted(SCENE.parent.glob("*.json")):
        scene = ps2.load_scene(path)
        assert ps2.check_scene(scene) == [], path.name
        assert "window.seek" in ps2.scene_html(scene)


def test_overworld_scene_checks_and_draws(tmp_path):
    from stylebrain import overworld
    scene = ps2.load_scene(SCENE.parent / "togi-flower-lady-overworld.json")
    assert scene["engine"] == "overworld" and ps2.check_scene(scene) == []
    bad = json.loads(json.dumps(scene))
    bad["hook"] = "like Pokemon"
    bad["cast"][0]["acts"] = [{"t": 0, "do": "fly"}]
    problems = overworld.check_scene(bad)
    assert any("franchise" in p for p in problems) and any("unknown action" in p for p in problems)
    np = pytest.importorskip("numpy")
    from PIL import Image
    try:
        paths = ps2.stills(scene, [2.0, 14.0], tmp_path)
    except Exception as e:                      # no browser on this machine
        pytest.skip(str(e))
    a, b = (np.asarray(Image.open(p).convert("RGB")).astype(int) for p in paths)
    assert a.shape == (1920, 1080, 3) and a.std() > 30 and abs(a - b).mean() > 10        # two different busy frames
    box = a[1240:1400, 100:980]                                                         # the dialogue box, 63 to 78% down
    assert (box.min(axis=2) > 230).mean() > 0.5


def test_pocket_look_scene_draws_with_its_own_defaults():
    """The pocket look (3DS-era handheld 3D): defaults applied, a talk box, and the library scene passes the check."""
    scene = ps2.load_scene(Path(ps2.__file__).parents[2] / "library" / "ps2" / "togi-flower-lady-pocket.json")
    assert scene["look"] == "pocket" and not ps2.check_scene(scene)
    html = ps2.scene_html(scene)
    assert '"internal": [540, 960]' in html and '"chibi": 1.7' in html and '"captions": "box"' in html
    assert "border-radius:34px" in html                      # the rounded talk box
    lines, shots = scene["lines"], scene["shots"]
    assert lines[0]["t"] == 0                                 # a line from the first frame
    gaps = [b["t"] - (a["t"] + a["dur"]) for a, b in zip(lines, lines[1:])]
    assert max(gaps) >= 3                                     # one wordless stretch, as the reference accounts have
    lengths = sorted(b["t"] - a["t"] for a, b in zip(shots, shots[1:]))
    assert lengths[len(lengths) // 2] <= 1.7                  # shots of about 1.5 s
    assert (lines[-1]["t"] + lines[-1]["dur"]) / scene["duration"] >= 0.85    # the last line lands late

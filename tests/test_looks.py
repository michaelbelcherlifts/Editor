"""House look templates, the two new presets, and the people helpers (no MediaPipe needed; one render test needs ffmpeg)."""
import pytest

from stylebrain import looks, people, presets
from stylebrain.edl import EditError
from stylebrain.pagekit import font_faces, font_stack, with_font
from stylebrain.templates import build

WORDS = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.26} for i, w in
         enumerate("I attempted 315 kilos. And sadly fell just short of 315 one-rep".split())]


def test_fonts_are_embedded_so_pages_never_fall_back_to_arial_black():
    css = font_faces("montserrat", "anton")
    assert css.count("@font-face") == 2 and "base64," in css and "'Montserrat'" in css and "'Anton'" in css
    assert font_stack("montserrat").startswith("'Montserrat'")
    page = with_font("<style></style>", "anton")
    assert "@font-face" in page and "'Anton'" in page and "!important" in page
    assert "'Bebas Neue'" in with_font("<style></style>", "bebas") and "base64," in font_faces("bebas")
    html, _ = build("spaced_title", {"text": "built different", "duration": 2})
    assert "@font-face{font-family:'Bebas Neue'" in html


def test_caption_groups_end_at_a_full_stop_and_stay_short():
    groups = looks.group_words(WORDS)
    texts = [" ".join(w["word"] for w in g) for g in groups]
    assert texts[1].endswith("kilos.")                      # never runs across the end of a sentence
    assert all(len(g) <= 3 and len(t) <= 16 for g, t in zip(groups, texts))


def test_house_captions_use_one_accent_per_group_and_keep_hyphenated_words_together():
    html, seconds = build("house_captions", {"words": WORDS, "accent_words": ["315"], "width": 1080, "height": 1920})
    assert html.count("class='hot'") == 2                   # 315 appears twice, in two groups: once each
    assert "ONE‑REP" in html and "@font-face" in html and seconds >= WORDS[-1]["end"]
    with pytest.raises(EditError):
        looks.house_captions([])


def test_hook_is_on_the_first_frame_and_titles_and_banner_build():
    html, d = build("house_hook", {"lines": ["315 kg beat me", "on stage"], "duration": 3.7, "accent_words": ["315"]})
    assert d == 3.7 and "animation" not in html.split("<body>")[1] and "class='hot'>315<" in html
    html, _ = build("big_title", {"text": "315", "unit": "KG", "duration": 2, "accent": True, "x": 0.3})
    assert looks.ACCENT in html and "'Anton'" in html and "left:30.0%" in html
    html, _ = build("notification", {"app": "Coach", "message": "You sure about 315?", "duration": 4})
    assert "rotateX(16deg)" in html and "You sure about 315?" in html
    with pytest.raises(EditError):
        looks.notification("", "x")


def test_new_presets_exist_and_build():
    assert {"house", "cinematic"} <= set(presets.PRESETS)
    for name in ("house", "cinematic"):
        p = presets.PRESETS[name]
        html, seconds = build(p["template"], {**p["params"], "words": presets.sample_words(), "width": 1080, "height": 1920})
        assert "@font-face" in html and seconds > 2


def test_wide_filter_keeps_the_crop_inside_the_frame():
    f = people.wide_filter(x=0.9, share=0.62, fill="blur", fps=29.97)
    assert r"crop=iw*0.62:ih*1.0000:max(0\,min(iw-iw*0.62\,iw*0.9-iw*0.62/2)):ih*0.0," in f and "boxblur" in f and "fps=29.97" in f
    film = people.wide_filter(fill="film")
    assert "pad=1080:1920" in film and "ih*1.0000" in film and "/2.0" not in film   # never crops the height (plates stay)
    boxed = people.wide_filter(x=0.35, share=0.5, top=0.1, bottom=0.95)
    assert "crop=iw*0.5:ih*0.8500" in boxed and ":ih*0.1," in boxed and "force_original_aspect_ratio=decrease" in boxed
    with pytest.raises(EditError):
        people.wide_filter(top=0.8, bottom=0.7)
    with pytest.raises(EditError):
        people.wide_filter(fill="stretch")
    with pytest.raises(EditError):
        people.wide_filter(share=0.1)


def test_speech_spans_merge_close_words_and_pad_the_edges():
    words = [{"word": "a", "start": 1.0, "end": 1.2}, {"word": "b", "start": 1.4, "end": 1.6},
             {"word": "c", "start": 5.0, "end": 5.3}]
    assert people.speech_spans(words, pad=0.1) == [pytest.approx((0.9, 1.7)), pytest.approx((4.9, 5.4))]


def test_composite_puts_text_behind_the_person():
    np = pytest.importorskip("numpy")
    bg = np.full((2, 2, 3), 100, np.uint8)
    text = np.zeros((2, 2, 4), np.uint8); text[..., :3] = 250; text[..., 3] = 255
    mask = np.array([[1.0, 0.0], [0.0, 0.0]], np.float32)  # person in the top-left pixel only
    out = people.composite(bg, text, mask)
    assert out[0, 0, 0] == 100 and out[0, 1, 0] == 250
    assert (people.composite(bg, None, mask) == bg).all()


def test_react_filter_keeps_the_face_box_above_the_caption_band():
    import re
    f = people.react_filter("bottom-left", size=0.4)
    x, y = map(int, re.search(r"overlay=(\d+):(\d+)", f).groups())
    assert x == 43 and "pad=444:588" in f
    assert y + 588 <= round(1920 * 0.70)
    right = people.react_filter("top-right", size=0.3)
    rx, ry = map(int, re.search(r"overlay=(\d+):(\d+)", right).groups())
    assert rx + 336 <= 1080 and ry == 192
    with pytest.raises(EditError):
        people.react_filter("middle")
    with pytest.raises(EditError):
        people.react_filter(size=0.9)


def test_react_clip_renders_a_vertical_file(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    clip, face, out = tmp_path / "clip.mp4", tmp_path / "face.mp4", tmp_path / "react.mp4"
    for path, colour in ((clip, "blue"), (face, "red")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={colour}:s=1280x720:d=1.5",
                        "-f", "lavfi", "-i", "sine=d=1.5", "-shortest", str(path)], check=True)
    people.react_clip(str(clip), str(face), str(out), sound="both", duration=1.0)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                            "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout
    assert "video,1080,1920" in probe and "audio" in probe
    with pytest.raises(EditError):
        people.react_clip(str(clip), str(face), str(out), sound="loud")


def test_split_filter_places_each_half_with_a_divider():
    f = people.split_filter("stack", gap=8)
    assert "scale=1080:956" in f and "overlay=0:964" in f and "color=c=white:s=1080x1920" in f
    s = people.split_filter("side", gap=10, a_x=0)
    assert "scale=534:1920" in s and "overlay=546:0" in s and "crop=534:1920:(iw-534)*0:" in s
    for bad in ({"layout": "grid"}, {"gap": 99}, {"a_x": 2}):
        with pytest.raises(EditError):
            people.split_filter(**bad)


def test_split_clip_renders_a_vertical_file(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    a, b, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "split.mp4"
    for path, colour in ((a, "blue"), (b, "red")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={colour}:s=1280x720:d=1.5",
                        "-f", "lavfi", "-i", "sine=d=1.5", "-shortest", str(path)], check=True)
    people.split_clip(str(a), str(b), str(out), sound="both", duration=1.0)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                            "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True).stdout
    assert "video,1080,1920" in probe and "audio" in probe
    with pytest.raises(EditError):
        people.split_clip(str(a), str(b), str(out), sound="loud")


def test_caption_windows_close_short_blanks_and_keep_word_starts():
    g = lambda s, e: [{"word": "x", "start": s, "end": e}]  # noqa: E731
    groups = [g(0.0, 0.4), g(1.1, 1.3), g(3.0, 3.2), g(3.25, 3.3)]
    w = looks.caption_windows(groups, total=4.0)
    assert [a for a, _ in w] == [0.0, 1.1, 3.0, 3.25]      # every group appears on its first word
    assert w[0][1] == 1.1                                   # 0.2 s blank before the next: closed
    assert w[1][1] == pytest.approx(1.8)                    # long pause: off 0.5 s after the last word
    assert w[2][1] == 3.25                                  # next starts first: no overlap
    assert w[3][1] == 4.0
    held = looks.caption_windows([g(0.0, 0.05), g(2.0, 2.2)], total=3.0, linger=0.0, close_gap=0.0)
    assert held[0][1] == pytest.approx(0.3)                 # a flash of a word is held 0.3 s

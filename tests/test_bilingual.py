import pytest

from stylebrain.bilingual import bilingual_captions, parse_srt
from stylebrain.edl import EditError
from stylebrain.templates import TEMPLATES

SRT = """1
00:00:00,000 --> 00:00:01,500
a la barra
no le importa

2
00:00:01,600 --> 00:00:03,000
<i>cómo te sientes hoy</i>
"""


def test_parse_srt_joins_rows_and_strips_tags():
    cues = parse_srt(SRT)
    assert cues == [(0.0, 1.5, "a la barra no le importa"), (1.6, 3.0, "cómo te sientes hoy")]


@pytest.mark.parametrize("style", ["stack", "edits", "subtitle"])
def test_styles_build_with_lines_per_group(style):
    html, d = bilingual_captions(text="the bar does not care how you feel today",
                                 second=["a la barra no le importa", "cómo te sientes hoy"],
                                 style=style, lang="es", max_words=5, duration=3.2)
    assert "cómo te sientes hoy" in html and ">ES<" in html and "window.seek" in html and d >= 3.2
    assert "bilingual_captions" in TEMPLATES


def test_timed_and_srt_second_lines_pair_by_time():
    words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate("one two three. four five".split())]
    html, _ = bilingual_captions(words, second=[[0, "uno dos tres"], [1.1, "cuatro cinco"]], max_words=3)
    assert html.index("uno dos tres") < html.index("cuatro cinco")
    html, _ = bilingual_captions(text="the bar does not care how you feel today", second=SRT, max_words=5, duration=3.2)
    assert "a la barra no le importa" in html


def test_bad_input():
    with pytest.raises(EditError):
        bilingual_captions(text="hi there", second=None)
    with pytest.raises(EditError):
        bilingual_captions(text="hi there friend", second=["a", "b", "c"], max_words=3)
    with pytest.raises(EditError):
        bilingual_captions(text="hi", second=["hola"], style="karaoke")
    with pytest.raises(EditError):
        bilingual_captions(text="hi", second="missing.srt")

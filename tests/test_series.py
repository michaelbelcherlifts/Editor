import pytest

from stylebrain.edl import EditError
from stylebrain.series import series_header
from stylebrain.templates import TEMPLATES


@pytest.mark.parametrize("style", ["meme", "native", "pixel"])
def test_header_rolls_the_day_up(style):
    html, d = series_header(53, "day {n} of benching until I hit 405", style=style)
    assert "<i>52</i><i>53</i>" in html and "until I hit 405" in html and d == 3.0
    assert "series_header" in TEMPLATES


def test_header_without_tick_and_bad_input():
    html, _ = series_header(1, "day {n}", tick=False)
    assert "<i>1</i>" in html and "roll" not in html.split("<style")[0]
    for kw in ({"text": "no number here"}, {"day": 0}, {"style": "banner"}, {"family": "comic"}):
        with pytest.raises(EditError):
            series_header(**kw)


def test_digit_roll_rolls_only_the_changed_columns():
    from stylebrain.series import digit_roll
    page, d = digit_roll("2025", "2026")
    assert d == 3.0 and page.count("class='c ch'") == 1 and "data-k='1'" in page
    page, _ = digit_roll("585", "600", spins=1)
    assert page.count("class='c ch'") == 3 and "data-k='15'" in page        # 5 to 6, plus one full turn
    page, _ = digit_roll("99", "100")                                          # padded to the longer one
    assert page.count("class='c ch'") == 3
    with pytest.raises(EditError):
        digit_roll("", "1")
    with pytest.raises(EditError):
        digit_roll("1", "2", spins=9)

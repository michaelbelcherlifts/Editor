import pytest

from stylebrain import arsenal
from stylebrain.edl import EditError
from stylebrain.statcard import parse_stats, stats_card


def test_stats_card_counts_up_each_number_and_highlights_one():
    page, d = stats_card("Meet day", "93 kg", "Squat=272.5 kg;Bench=180 kg;Total=1,762.5 lb;Placing=1st", highlight="Total")
    assert d == 4.0
    assert page.count("class='s'") == 3 and page.count("class='s hero'") == 1
    assert "data-v='272.5' data-d='1'" in page and "data-v='1762.5' data-d='1' data-c='1'" in page
    assert "data-v='1' data-d='0'" in page          # "1st" counts up its number, keeps the suffix
    assert "window.seek" in page and "bottom:" in page


def test_stats_card_refuses_bad_input():
    assert parse_stats([("A", "1")]) == [("A", "1")]
    with pytest.raises(EditError):
        parse_stats("Squat 272")
    with pytest.raises(EditError):
        stats_card(stats="A=1", highlight="Total")
    with pytest.raises(EditError):
        stats_card(style="neon")
    with pytest.raises(EditError):
        stats_card(stats=";".join(f"S{i}={i}" for i in range(9)))


def test_stats_card_is_in_the_arsenal():
    e = arsenal.get("gx-stats-card")
    assert e["template"] == "stats_card"
    stats_card(**e["params"])

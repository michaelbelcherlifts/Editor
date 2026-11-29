import pytest

from stylebrain.edl import EditError
from stylebrain.maproute import map_route
from stylebrain.templates import TEMPLATES


@pytest.mark.parametrize("style", ["atlas", "night"])
def test_route_builds_with_a_pin_per_stop(style):
    html, d = map_route([[0.1, 0.8, "Home"], [0.5, 0.5, "Gym"], [0.9, 0.2, "Meet"]], style=style, title="Saturday",
                        duration=4)
    assert d == 4 and html.count("class='pin'") == 3 and "Saturday" in html and "window.seek" in html
    assert "map_route" in TEMPLATES


def test_route_uses_a_map_image(tmp_path):
    from PIL import Image
    img = tmp_path / "m.png"
    Image.new("RGB", (40, 70), "#88aa88").save(img)
    html, _ = map_route([[0.2, 0.2], [0.8, 0.8]], image=str(img))
    assert "data:image/png;base64," in html


def test_bad_routes():
    for kw in ({"stops": [[0.5, 0.5, "only"]]}, {"stops": [[1.5, 0.2], [0.2, 0.2]]}, {"style": "satellite"},
               {"zoom": 9}, {"at": 3, "travel": 3, "duration": 4}, {"image": "nowhere.png"}):
        with pytest.raises(EditError):
            map_route(**kw)

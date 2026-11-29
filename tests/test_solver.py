"""The placement solver: graphics placed clear of faces, captions, old titles, insets and the apps."""

import pytest

from stylebrain import solver as sv


def _map():
    return {
        "shots": [
            {"start": 0.0, "end": 5.0, "faces": [[0.3, 0.3, 0.7, 0.55]], "person": [0.1, 0.25, 0.9, 1.0],
             "lift": {"likely": False}},
            {"start": 5.0, "end": 10.0, "faces": [], "person": [0.1, 0.3, 0.9, 0.75], "lift": {"likely": True}},
        ],
        "title": [{"text": "OLD TITLE", "start": 0.0, "end": 3.0, "box": [0.1, 0.1, 0.9, 0.24]}],
        "caption_band": {"top": 0.66, "bottom": 0.70, "left": 0.4, "right": 0.6, "words": 30},
        "insets": [{"start": 1.0, "end": 2.0, "box": [0.55, 0.3, 0.95, 0.45]}],
        "labels": [],
    }


def _hits(box, m, src, cover=False):
    return [k for k, b in sv.keep_out(m, src, cover) if sv._overlap(box, b) > 1e-6]


def test_time_maps_from_the_edit_to_the_source():
    pieces = [[4.0, 6.0], [0.0, 2.0]]
    assert sv.timeline_to_source(pieces, 1.0) == 5.0 and sv.timeline_to_source(pieces, 2.5) == 0.5
    assert sv.source_spans(pieces, 1.0, 5.0) == [(0.0, 1.0), (3.0, 4.0)]


def test_a_label_avoids_the_face_the_captions_and_the_old_title():
    m = _map()
    out = sv.place(m, [[0.0, 10.0]], [sv.Request("label", 0.5, 2.0, 0.4, 0.05, "popup")])
    p = out[0]
    assert p.box and _hits(p.box, m, 0.5) == [] and _hits(p.box, m, 1.5) == []
    assert not (p.box[3] > 0.48 and p.box[2] > 0.86)           # not beside the like and share buttons


def test_a_lift_keeps_all_of_him_clear_and_the_title_gets_a_cover_of_its_own_size():
    m = _map()
    out = sv.place(m, [[0.0, 10.0]], [sv.Request("hook", 5.5, 2.0, 0.6, 0.08, "hook")])
    assert out[0].box and sv._overlap(out[0].box, [0.1, 0.3, 0.9, 0.75]) == 0
    covers = sv.covers(m, [[1.0, 10.0]])
    assert covers == [{"at": 0.0, "dur": 2.0, "box": [0.1, 0.1, 0.9, 0.24], "text": "OLD TITLE"}]


def test_a_punch_in_moves_what_to_avoid_and_crops_the_title_out():
    m = _map()
    framing = [{"from": 0.0, "to": 3.0, "zoom": 1.5, "x": 0.5, "y": 0.65}]
    assert sv.covers(m, [[0.0, 10.0]], framing=framing) == []      # cropped out: no cover needed
    face = sv.to_screen([0.3, 0.3, 0.7, 0.55], 1.5, 0.5, 0.65)
    assert face[1] == 0.0 and face[3] == pytest.approx((0.55 - 0.65) * 1.5 + 0.5, abs=1e-6)


def test_a_graphic_with_no_room_is_shortened_then_reported_never_forced():
    m = _map()
    m["shots"][0]["faces"] = [[0.0, 0.08, 1.0, 0.8]]               # a face fills the safe box
    full = sv.place(m, [[0.0, 10.0]], [sv.Request("x", 3.0, 4.0, 0.5, 0.1, "hook", min_dur=1.5)])
    assert full[0].box is None and full[0].where == "no clear box"
    m["shots"][0]["end"], m["shots"][1]["start"] = 3.0, 3.0
    m["shots"][1]["lift"]["likely"] = False
    m["shots"][1]["person"] = None
    later = sv.place(m, [[0.0, 10.0]], [sv.Request("x", 3.0, 4.0, 0.5, 0.1, "hook", min_dur=1.5)])
    assert later[0].box and later[0].dur == 4.0


def test_graphics_do_not_land_on_each_other():
    m = _map()
    reqs = [sv.Request("a", 6.0, 2.0, 0.5, 0.06, "popup"), sv.Request("b", 6.5, 2.0, 0.5, 0.06, "popup")]
    a, b = sv.place(m, [[0.0, 10.0]], reqs)
    assert a.box and b.box and sv._overlap(a.box, b.box) == 0


def test_text_size_grows_with_words_and_font():
    w1, h1 = sv.text_size("SAT: 4x5", 60, "heavy")
    w2, _ = sv.text_size("SAT: 4x5", 60, "tall")
    assert w2 < w1 and 0 < h1 < 0.1


def test_the_hook_keeps_to_its_band_or_is_reported():
    m = _map()
    m["shots"][0]["faces"] = [[0.0, 0.08, 1.0, 0.34]]              # his face fills the hook band
    m["title"] = []
    out = sv.place(m, [[0.0, 10.0]], [sv.Request("hook", 0.0, 2.0, 0.5, 0.08, "hook")])
    assert out[0].box is None or (out[0].box[1] >= 0.10 and out[0].box[3] <= 0.30)

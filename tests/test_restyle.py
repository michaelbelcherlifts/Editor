"""Restyle mode: his cut and hook kept; captions, fonts, transitions and the song change."""

from stylebrain import restyle as rs


def _map():
    return {"video": "/x/reel.mp4", "duration": 20.0, "caption_band": {"top": 0.70, "bottom": 0.73, "left": 0.4,
                                                                      "right": 0.6, "words": 30},
            "title": [{"text": "OLD TITLE", "start": 0.0, "end": 3.0, "box": [0.1, 0.1, 0.9, 0.25]}],
            "shots": [{"start": 0.0, "end": 8.0, "faces": [[0.3, 0.3, 0.6, 0.5]], "person": None, "lift": {}},
                      {"start": 8.0, "end": 12.0, "faces": [], "person": [0.1, 0.2, 0.9, 0.95],
                       "lift": {"likely": True, "reps": [{"start": 8.5, "end": 11.0}]}},
                      {"start": 12.0, "end": 20.0, "faces": [[0.3, 0.3, 0.6, 0.5]], "lift": {}}]}


def _words():
    return [{"word": w, "start": 1.0 + i * 0.5, "end": 1.4 + i * 0.5} for i, w in enumerate("one two three".split())] + \
        [{"word": "later", "start": 14.0, "end": 14.4}]


def test_the_plate_holds_every_old_caption_and_stays_out_of_the_apps():
    boxes = [{"box": [0.45, 0.70, 0.55, 0.73]}, {"box": [0.38, 0.705, 0.66, 0.735]}]
    r = rs.plate_rect(boxes, None)
    assert r[0] <= 0.35 and r[2] >= 0.69 and r[1] <= 0.69 and r[3] >= 0.745 and r[3] <= 0.80
    assert r[2] - r[0] >= 0.56


def test_spans_join_short_pauses_and_zoomed_shots_need_no_plate():
    spans = rs.caption_spans(_words(), 20.0)
    assert len(spans) == 2 and spans[0][0] == 0.9
    fixes = [{"start": 0.0, "end": 2.0, "fix": "zoom"}, {"start": 2.0, "end": 20.0, "fix": "plate"}]
    assert rs.plate_spans(spans, fixes)[0][0] == 2.0


def test_zoom_only_when_modest_and_nothing_important_is_lost():
    m = _map()
    low = [0.3, 0.82, 0.7, 0.86]                      # captions low: 1/0.82 = 1.23x is under the cap
    z = rs.crop_zoom(low, m["shots"][0], [], cap=1.25)
    assert z.get("zoom") and z["zoom"] <= 1.25 and z["y"] == round(0.5 / z["zoom"], 4)
    assert "reason" in rs.crop_zoom([0.3, 0.70, 0.7, 0.75], m["shots"][0], [], cap=1.25)   # 1.44x: plate
    assert "reason" in rs.crop_zoom(low, m["shots"][1], [], cap=1.25)                       # the lift would leave


def test_transitions_only_on_his_own_cuts_and_never_into_a_rep():
    assert rs.transition_points(_map()) == [12.0]       # 8.0 is 0.5 s before a rep: its flash would cover the lift
    m = _map()
    m["shots"][1]["lift"] = {}
    assert rs.transition_points(m) == [8.0, 12.0]


def test_every_version_differs_in_look_font_and_captions_and_keeps_the_cut():
    m = _map()
    s = rs.plan(m, _words(), [], "OLD TITLE", ["a.mp3", "b.mp3"], {"music": True, "floor_db": -30}, n=5)
    vs = s["versions"]
    assert len({v["look"] for v in vs}) == 5 and len({v["caption"]["id"] for v in vs}) >= 4
    assert all(v["song"] is None and v["song_pending"] for v in vs)
    cmds = rs.steps(vs[0], _words(), "out.mp4", None)
    assert not any(c[0] in ("cut", "add-source", "move", "swap") for c in cmds)
    clean = rs.plan(m, _words(), [], "OLD TITLE", ["a.mp3", "b.mp3"], {"music": False, "floor_db": -60}, n=3)
    assert [v["song"]["file"] for v in clean["versions"]] == ["a.mp3", "b.mp3", "a.mp3"]



def test_with_his_voice_pulled_out_every_version_gets_a_new_song():
    voice = {"file": "/x/reel.voice.mp4", "music": True, "music_under_db": -22.0, "voice_change_db": -1.1,
             "pauses_before_db": -20.0, "pauses_after_db": -22.0}
    s = rs.plan(_map(), _words(), [], "OLD TITLE", ["a.mp3", "b.mp3"], voice, n=3)
    assert all(v["song"] and not v["song_pending"] for v in s["versions"])
    assert s["versions"][2]["song"] == {"file": "a.mp3", "start": 12.0}      # more versions than songs
    assert any("not yet heard by ear" in x for x in s["notes"])


def test_with_records_the_looks_follow_look_next():
    recs = [{"id": f"v{i}", "made": f"2026-11-2{i}", "recipe": {"look": look}} for i, look in
            enumerate(["pixel", "cinematic", "editorial"])]
    order = rs.looks(_map(), 5, recs)
    assert len(set(order)) == 5 and order[0] not in ("pixel", "cinematic", "editorial")


def test_minimal_captions_are_given_more_size_so_they_read_as_big_as_the_rest():
    ws = _words()
    rect = [0.2, 0.7, 0.8, 0.76]
    assert rs.caption_size(ws, "serif", rect, 2, style="minimal") > rs.caption_size(ws, "serif", rect, 2) * 1.5

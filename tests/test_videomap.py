"""The video map: shots, the old title, the caption band and insets, on made-up detections and frames."""

import json

import numpy as np
import pytest

from stylebrain import media, videomap as vm


def test_shots_join_cuts_closer_than_a_flash():
    shots = vm.shots_from([2.0, 2.05, 5.0, 9.95], 10.0)
    assert [(s["start"], s["end"]) for s in shots] == [(0.0, 2.0), (2.0, 5.0), (5.0, 10.0)]


def _dets():
    d = []
    for k in range(15):                         # a two-line title for 3 s
        t = k / 5
        d.append(vm.Det(t, "Steal My Bench", 1.0, (0.15, 0.12, 0.85, 0.18)))
        d.append(vm.Det(t, "Program", 1.0, (0.30, 0.18, 0.70, 0.24)))
    words = ["so", "on", "mondays", "you", "bench", "three", "sets"]
    for k, w in enumerate(words):               # one caption word at a time, in a band
        d.append(vm.Det(4 + k * 0.4, w, 1.0, (0.45, 0.66, 0.55, 0.69)))
    for k in range(10):                         # a poster in the room: held, in the middle
        d.append(vm.Det(5 + k / 5, "EVANGELION", 0.9, (0.70, 0.45, 0.95, 0.48)))
    return d, [(4 + k * 0.4, 4 + k * 0.4 + 0.3, w) for k, w in enumerate(words)]


def test_text_becomes_a_title_a_caption_band_and_labels():
    dets, spoken = _dets()
    tracks = vm.merge_lines(vm.track_text(dets, step=0.2))
    out = vm.classify(tracks, 10.0, spoken)
    title = [t for t in tracks if t.kind == "title"]
    assert len(title) == 1 and title[0].text == "Steal My Bench Program"
    assert title[0].start == 0.0 and abs(title[0].end - 3.0) < 1e-6
    band = out["caption_band"]
    assert band and 0.65 <= band["top"] <= 0.67 and 0.68 <= band["bottom"] <= 0.70 and band["words"] == 7
    assert [t.kind for t in tracks if t.text == "EVANGELION"] == ["label"]
    spans = vm.title_spans(tracks, pad=(0.03, 0.02))
    assert spans == [{"text": "Steal My Bench Program", "start": 0.0, "end": 3.0, "box": [0.12, 0.1, 0.88, 0.26]}]


def test_captions_need_the_words_to_be_said():
    dets, spoken = _dets()
    tracks = vm.merge_lines(vm.track_text(dets, step=0.2))
    out = vm.classify(tracks, 10.0, [(0.0, 0.1, "nothing")])
    assert out["caption_band"] is None


def _moving_background(n, h=180, w=100):
    """A textured wall that drifts a pixel a frame, like a phone held in the hand."""
    rng = np.random.default_rng(1)
    base = rng.integers(60, 140, size=(h, w + n + 4), dtype=np.uint8)
    base = np.repeat(np.repeat(base[::6, ::6], 6, axis=0), 6, axis=1)[:h]
    return np.stack([np.stack([base[:, i:i + w]] * 3, axis=2) for i in range(n)])


def test_an_inset_is_found_from_its_arrival_and_ends_when_it_leaves():
    fr = _moving_background(40).copy()
    fr[10:25, 18:60, 55:95] = 240               # a bright picture top-right from frame 10 to 24
    out = vm.find_insets(fr, 10.0, cuts=[])
    assert len(out) == 1
    i = out[0]
    assert i["start"] == 1.0 and i["end"] == 2.5
    assert i["box"][0] == pytest.approx(0.55, abs=0.03) and i["box"][1] == pytest.approx(0.1, abs=0.03)


def test_a_change_that_goes_back_is_not_a_new_inset():
    fr = _moving_background(40).copy()
    fr[10:20, 60:120, 10:90] = 230              # an inset that came in on a cut at 1.0
    out = vm.find_insets(fr, 10.0, cuts=[1.0])
    # its arrival is seen, and its leaving (the picture goes back) does not start a second one
    assert len(out) == 1 and out[0]["start"] == 1.0 and out[0]["end"] == 2.0


def test_the_title_box_grows_to_its_plate_past_an_emoji():
    img = np.full((200, 300, 3), 200, np.uint8)        # light wall
    img[42:68, 64:256] = 20                             # dark pill, a little wider than its words
    img[46:64, 67:77] = (220, 40, 40)                   # a red emoji at its left end
    img[48:62, 80:240] = 250                            # the words (what the text reader boxes)
    box = [80 / 300, 48 / 200, 240 / 300, 62 / 200]
    g = vm.grow_to_plate(img, box)
    assert g[0] == pytest.approx(64 / 300, abs=0.01) and g[2] == pytest.approx(256 / 300, abs=0.01)
    assert g[1] == pytest.approx(42 / 200, abs=0.01) and g[3] == pytest.approx(68 / 200, abs=0.01)


def test_spoken_lines_carry_their_hook_types(tmp_path):
    w = tmp_path / "w.json"
    w.write_text(json.dumps({"segments": [{"start": 0, "end": 2, "text": " Stop doing curls like this.",
                                           "words": [{"word": "Stop", "start": 0.1, "end": 0.3},
                                                     {"word": "this.", "start": 1.5, "end": 1.9}]}]}))
    lines = vm.spoken_lines(w)
    assert lines[0]["start"] == 0.1 and lines[0]["end"] == 1.9 and "mistake" in lines[0]["hook_types"]


def test_build_on_a_clip_with_a_stand_in_text_reader(tmp_path):
    v = tmp_path / "v.mp4"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=30:d=3", "-f", "lavfi", "-i",
               "color=c=black:s=180x320:r=30:d=3", "-filter_complex", "[0][1]concat=n=2:v=1", "-pix_fmt", "yuv420p",
               str(v)])

    def ocr(rgb):
        return [("HOW I BENCH 405", 0.99, (0.1, 0.1, 0.9, 0.16))]

    m = vm.build(str(v), people=False, reps=False, ocr=ocr, fps=2.0)
    assert m["duration"] == pytest.approx(6.0, abs=0.1) and len(m["shots"]) == 2
    assert m["title"] and m["title"][0]["text"] == "HOW I BENCH 405"
    assert m["title"][0]["box"][0] <= 0.1 and m["title"][0]["box"][2] >= 0.9
    assert "colours" in m["shots"][0]
    assert "title" in vm.summary(m)

"""The remix engine's planning: pieces, openings, hook lines, labels, gates and the pick."""

import json

from stylebrain import remix


def _map():
    return {
        "video": "x.mp4", "duration": 20.0,
        "shots": [{"start": 0.0, "end": 6.0, "faces": [[0.3, 0.3, 0.7, 0.55]], "person": None,
                   "lift": {"likely": False}, "colours": [{"hex": "#4a5536", "share": 0.3}]},
                  {"start": 6.0, "end": 9.0, "faces": [], "person": [0.1, 0.3, 0.9, 0.75], "lift": {"likely": True},
                   "colours": [{"hex": "#e3203b", "share": 0.2}]},
                  {"start": 9.0, "end": 20.0, "faces": [[0.3, 0.3, 0.7, 0.55]], "person": None,
                   "lift": {"likely": False}, "colours": []}],
        "title": [], "caption_band": None, "insets": [], "labels": [],
        "lines": [{"start": 0.2, "end": 2.0, "text": "So today we train.", "hook_types": []},
                  {"start": 2.3, "end": 5.0, "text": "I gained 15 pounds back in 2 weeks.", "hook_types": ["result"]},
                  {"start": 5.5, "end": 7.0, "text": "Watch this rep.", "hook_types": []},
                  {"start": 9.5, "end": 14.0, "text": "Do 3 sets of 5 every Monday.", "hook_types": ["number"]},
                  {"start": 18.0, "end": 19.5, "text": "Follow me for more.", "hook_types": ["result"]}],
    }


def test_pieces_are_whole_sentences_and_never_cut_a_lift():
    us = remix.units(_map())
    assert us[2]["out"] == 9.0                     # the line that runs into the lift takes the whole lift
    assert all(u["in"] < u["out"] for u in us)


def test_openings_put_a_result_with_a_number_first_and_never_a_call_to_action():
    m = _map()
    ops = remix.openings(m, remix.units(m))
    assert ops[0]["text"].startswith("I gained 15 pounds")
    assert not any("Follow me" in o["text"] for o in ops)
    assert any(o["kind"] == "lift" for o in ops)


def test_hook_lines_are_his_words_broken_in_two():
    assert remix.hook_line("I gained 15 pounds back in 2 weeks.") == "I GAINED|15 POUNDS BACK"
    assert "|" not in remix.hook_line("Watch this")


def test_labels_come_from_the_numbers_he_says():
    words = [(9.6, 9.8, "Do", "do"), (9.8, 10.0, "3", "3"), (10.0, 10.3, "sets", "sets"), (12.0, 12.2, "5", "5")]
    labels = remix.labels_in(words, 9.0, 14.0)
    assert [lb["text"] for lb in labels] == ["3 SETS", "5"]


def test_a_short_keeps_the_opening_and_the_lines_with_numbers():
    m = _map()
    us = remix.units(m)
    op = remix.openings(m, us)[0]
    pieces = remix.assemble(m, us, op, "short", (5, 12))
    assert pieces[0][0] == op["in"] and remix.length(pieces) <= 12


def test_gates_catch_a_short_that_is_too_short_and_a_house_rule(monkeypatch):
    from stylebrain import knowledge
    c = {"hook": {"line": "BENCH AT WORLDS"}, "graphics": [{"kind": "sign", "text": "BENCH AT WORLDS", "at": 0}],
         "length": 4.0, "pieces": [[0, 4]], "framing": []}
    monkeypatch.setattr(knowledge, "check_text", lambda t, ctx: [{"id": "no-worlds", "rule": "", "found": ["worlds"]}]
                        if "WORLDS" in t else [])
    fails = remix.gates(_map(), c, (11, 30))
    assert any("no-worlds" in f for f in fails) and any("length" in f for f in fails)


def test_the_pick_keeps_the_best_bundle_and_its_single_changes():
    def cand(i, kind, total, parent=None, open_in=0.0, hook="A"):
        return {"id": i, "kind": kind, "parent": parent, "gates": [], "score": {"lens_total": total},
                "opening": {"in": open_in}, "hook": {"line": hook}}
    cs = [cand("b1", "bundle", 60, open_in=1, hook="X"), cand("b2", "bundle", 70, open_in=2, hook="Y"),
          cand("b2-hook", "single", 69, "b2", 2, "Z"), cand("b2-open", "single", 65, "b2", 5, "Y"),
          cand("b3", "bundle", 50, open_in=3, hook="W")]
    picked = [c["id"] for c in remix.pick(cs, 4)]
    assert picked[0] == "b2" and "b2-hook" in picked and "b2-open" in picked and len(picked) == 4


def test_a_cutaway_is_a_whole_rep_from_another_shoot_over_talk_not_a_lift(tmp_path):
    import json
    from stylebrain import reps as rp
    from stylebrain.clipindex import whole_reps
    clips = {"C0040.MP4": ("bench", False, [(10.0, 11.5), (20.0, 26.0)]), "C0042.MP4": ("squat", False, [(5.0, 6.5)]),
             "C0099.MP4": ("bench", True, [(2.0, 3.0)])}
    rows = {"clips": {}}
    for name, (lift, unsure, rs) in clips.items():
        p = rp.path_for(name, tmp_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"video": name, "unsure": unsure, "reps": [{"start": a, "end": b} for a, b in rs]}))
        rows["clips"][name] = {"path": name, "name": name, "seconds": 60.0, "lift": lift,
                               "reps": {"count": len(rs), "unsure": unsure, "lift": lift}}
    pool = whole_reps(rows, "bench", base=tmp_path)
    assert pool == [{"file": "C0040.MP4", "from": 9.8, "to": 11.7, "lift": "bench"}]   # the 6 s grind is too long
    m = _map()
    m["lines"][3]["text"] = "Bench 3 sets of 5 every Monday."
    assert remix.topic_lift(m) == "bench"
    words = [(9.6, 9.9, "Bench", "bench"), (10.0, 10.3, "3", "3")]
    c = {"id": "b1", "pieces": [[0.0, 20.0]], "length": 20.0}
    cut = remix.cutaway(m, words, c, pool)
    assert cut and cut["at"] == 9.6 and cut["file"] == "C0040.MP4" and cut["dur"] == 1.9
    c2 = {"id": "b1", "pieces": [[6.0, 9.0], [9.0, 20.0]], "length": 14.0}
    cut2 = remix.cutaway(m, [(6.5, 6.8, "bench", "bench")], c2, pool)
    assert cut2 is None or not (cut2["at"] < 3.0)      # never on the lift shot or in the first 3 s


def test_numbers_said_as_words_become_labels():
    words = [(1.0, 1.2, "a", "a"), (1.2, 1.4, "three", "three"), (1.4, 1.5, "by", "by"), (1.5, 1.7, "five", "five"),
             (4.0, 4.2, "four", "four"), (4.2, 4.3, "to", "to"), (4.3, 4.5, "five", "five"), (4.5, 4.8, "reps.", "reps")]
    labels = remix.labels_in(words, 0.0, 10.0)
    assert [lb["text"] for lb in labels] == ["3X5", "4-5 REPS"]


def test_a_number_followed_by_a_filler_word_gets_no_label():
    words = [(1.0, 1.2, "three", "three"), (1.2, 1.4, "that", "that"), (5.0, 5.2, "two", "two"),
             (5.2, 5.5, "months", "months")]
    assert [lb["text"] for lb in remix.labels_in(words, 0.0, 10.0)] == ["2 MONTHS"]

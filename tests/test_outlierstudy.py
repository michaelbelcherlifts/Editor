"""Outlier study: the scripted breakdown (no model), the study chain with fake tools, patterns, and his own spin."""
import json
from pathlib import Path

import pytest

from stylebrain import outliers, outlierstudy as st

LINES = [[0.1, "How many pull-ups can you do?", 2.3], [1.3, ">> Like five.", 3.6], [2.3, ">> Okay, well, if you could do five", 5.5],
         [3.6, "pull-ups right now, I'll give you $100.", 6.6], [6.6, ">> Okay.", 7.7], [8.3, ">> How can you only do five pull-ups?", 11.3]]
SEGS = [{"start": a, "end": min(e, LINES[n + 1][0]) if n + 1 < len(LINES) and LINES[n + 1][0] > a else e, "text": t}
        for n, (a, t, e) in enumerate(LINES)]
SOURCE = {"id": "B", "key": "youtube:B", "title": "Testing if Gymbros Lie", "handle": "@LaithMekdad", "seconds": 24,
          "url": "https://www.youtube.com/shorts/B"}
MAP = {"duration": 24.0, "shots": [{"start": 0, "end": 1.5}, {"start": 1.5, "end": 9}, {"start": 9, "end": 24}],
       "title": [{"text": "TESTING GYM BROS", "start": 0.0, "end": 4.0}], "caption_band": {"top": 0.6, "bottom": 0.7, "words": 30},
       "labels": [{"text": "$100", "start": 2.0, "end": 5.0}, {"text": "late label", "start": 12.0, "end": 14.0}]}


def test_measure_reads_the_hook_the_stake_and_the_format_from_words_alone():
    m = st.measure(SOURCE, SEGS)
    assert m["hook_said"].startswith("How many pull-ups can you do?") and ">>" not in m["hook_said"]
    assert m["hook_types"][0] == "test" and "how-many" in m["hook_types"]
    assert m["question_in_hook"] and m["you_in_hook"] and m["number_in_hook"]
    assert m["stake_at"] is not None and m["stake_at"] <= 6 and m["speaker_turns"] == 4
    assert m["format"] == "challenge with a stake" and m["sources"] == ["transcript"] and m["seconds"] == 24


def test_measure_adds_cuts_and_on_screen_words_from_the_map():
    m = st.measure(SOURCE, SEGS, MAP)
    assert m["shots"] == 3 and m["first_cut_at"] == 1.5 and m["cuts_per_10s"] == 0.8
    assert m["hook_shown"] == ["TESTING GYM BROS", "$100"] and m["captions_burned_in"] and m["title_on_screen"]
    text = "\n".join(st.measure_text(m))
    assert "on screen in the first 3 s: TESTING GYM BROS / $100" in text and "first cut at 1.5 s" in text


def test_a_price_said_late_is_not_a_hook_stake_and_silence_is_a_montage():
    late = st.measure({"title": "Order", "seconds": 90}, [{"start": 0, "end": 4, "text": "I have never been this nervous"},
                                                           {"start": 85, "end": 88, "text": "that is $98 for lunch"}])
    assert late["stake_at"] is None and not late["question_in_hook"]
    quiet = st.measure({"title": "PR", "seconds": 20}, [], {"duration": 20, "shots": [{"start": 0, "end": 5}] * 4})
    assert quiet["format"].startswith("no talking") and quiet["hook_said"] == ""


def test_vtt_rolling_captions_are_read_once(tmp_path):
    f = tmp_path / "a.en.vtt"
    f.write_text("WEBVTT\n\n00:00:00.100 --> 00:00:02.300\n \nHow many <c>pull-ups</c>\n\n00:00:02.300 --> 00:00:04.000\nHow many pull-ups\ncan you do\n\n"
                 "00:00:04.000 --> 00:00:06.000\ncan you do\nright now\n")
    assert [s["text"] for s in st.read_vtt(f)] == ["How many pull-ups", "can you do", "right now"]


def test_study_chains_the_tools_keeps_the_text_and_deletes_the_download(tmp_path):
    def fetch(url, dest, max_height=720):
        v = Path(dest) / "B.mp4"
        v.write_bytes(b"x")
        (Path(dest) / "B.info.json").write_text("{}")
        return v

    def transcribe(video, out):
        Path(out).write_text(json.dumps({"segments": [{"start": 0.1, "end": 2.3, "text": " How many pull-ups can you do?",
                                                       "words": [{"word": w, "start": 0.1 + n * 0.3, "end": 0.4 + n * 0.3}
                                                                 for n, w in enumerate("How many pull-ups can you do?".split())]}]}))
    got = st.study(SOURCE, tmp_path, fetch=fetch, transcribe=transcribe, build=lambda video, words, people, reps: MAP)
    assert got["auto"]["hook_said"] == "How many pull-ups can you do?" and got["auto"]["sources"] == ["transcript", "map"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["B.map.json", "B.words.json"]


def test_patterns_count_what_the_studied_ones_share():
    vids = [{"auto": st.measure(SOURCE, SEGS, MAP)}, {"auto": st.measure(SOURCE, SEGS)}, {"title": "not studied"}]
    p = st.patterns(vids)
    assert p["studied"] == 2 and p["hook_types"][0] == ("test", 2) and p["with_picture"] == 1
    assert p["median_first_cut"] == 1.5 and p["question_in_hook"] == 1.0 and p["stake_named"] == 1.0
    assert "2 outliers studied by script" in st.patterns_text(p) and "No outlier" in st.patterns_text(st.patterns([]))


GOOD = {"title": "Side quest from the comments", "hook": "A comment bet I can't hold a dead hang. If I fail, they pick my next stat.",
        "spin": "the audience tests him and picks his next stat", "changed": ["people", "stake", "frame"]}


def test_spin_check_wants_a_spin_enough_changes_and_his_own_words():
    src = {**SOURCE, "auto": st.measure(SOURCE, SEGS)}
    assert st.spin_check(GOOD, src) == []
    assert any("no `spin`" in b for b in st.spin_check({**GOOD, "spin": ""}, src))
    assert any("changes 2 thing" in b for b in st.spin_check({**GOOD, "changed": ["people", "frame"]}, src))
    assert any("changes 1 thing" in b for b in st.spin_check({**GOOD, "changed": ["stake"]}, src))
    assert any("takes stat" in b for b in st.spin_check({**GOOD, "changed": ["vibes", "stake", "people"]}, src))
    copy = {**GOOD, "hook": "How many pull-ups can you do? I'll give you $100."}
    bad = st.spin_check(copy, src)
    assert any("shares the words \"how many pull ups can you do\"" in b for b in bad) and any("words are the original hook's" in b for b in bad)
    assert any("Testing if Gymbros Lie".lower().split()[0] in b for b in st.spin_check({**GOOD, "title": "Testing if gymbros lie about grip"}, src))


def test_every_creator_gets_the_same_rule_three_changes_and_a_new_structure_or_frame():
    src = {**SOURCE, "auto": st.measure(SOURCE, SEGS)}
    assert any("structure or the frame" in b for b in st.spin_check({**GOOD, "changed": ["people", "stake", "stat"]}, src))
    assert st.spin_check(GOOD, src) == []
    assert not hasattr(st, "is_friend") and not any(r.get("friend") for r in outliers.watchlist())


def test_remix_check_runs_the_spin_check_against_the_stored_outlier():
    data = {"videos": {"youtube:B": {**SOURCE, "x": 22.8, "views": 5.2e6, "channel": "Mekluvin", "kind": "short", "platform": "youtube",
                                     "auto": st.measure(SOURCE, SEGS)}}, "channels": {}}
    item = {**outliers.remix_batch(outliers.video(data, "B"), 1)[0], **GOOD, "premise": "A comment sets the quest", "loop1": "the quest is on screen",
            "close": 5, "loop2": "does he clear it?", "rehook": "the stat bar ticks", "length": "25 to 35 s"}
    assert outliers.remix_check([item], data, []) == [(item["title"], [])]
    assert outliers.remix_check([{**item, "changed": ["people", "stake"]}], data, [])[0][1]
    assert any("shares the words" in b for b in outliers.remix_check([{**item, "hook": "How many pull-ups can you do right now? A comment asked."}], data, [])[0][1])


def test_merge_keeps_both_sides(tmp_path):
    a = {"videos": {"youtube:B": {"id": "B", "views": 10, "last_seen": "2026-12-10", "first_seen": "2026-12-10", "history": [["2026-12-10", 10]],
                                  "breakdown": {"why": "x"}}}, "channels": {}}
    b = {"videos": {"youtube:B": {"id": "B", "views": 30, "last_seen": "2026-12-16", "first_seen": "2026-12-16", "history": [["2026-12-16", 30]],
                                  "auto": {"format": "challenge"}},
                    "youtube:C": {"id": "C", "views": 5, "history": []}}, "channels": {"youtube:@x:short": {"scanned": "2026-12-16"}}}
    assert outliers.merge(a, b) == 2
    v = a["videos"]["youtube:B"]
    assert v["views"] == 30 and v["first_seen"] == "2026-12-10" and len(v["history"]) == 2 and v["breakdown"] and v["auto"]
    assert "youtube:C" in a["videos"] and "youtube:@x:short" in a["channels"]
    assert outliers.merge(a, b) == 0


def test_a_failed_download_leaves_no_parts_and_keeps_earlier_study_files(tmp_path):
    (tmp_path / "B.words.json").write_text("{}")

    def fetch(url, dest, max_height=720):
        (Path(dest) / "B.f396.mp4").write_bytes(b"part")
        (Path(dest) / "B.en.vtt").write_text("WEBVTT")
        raise RuntimeError("HTTP Error 403")
    with pytest.raises(RuntimeError):
        st.study(SOURCE, tmp_path, fetch=fetch)
    assert [p.name for p in tmp_path.iterdir()] == ["B.words.json"]


def test_a_captions_rate_limit_does_not_lose_the_download(tmp_path, monkeypatch):
    from stylebrain import reference
    from stylebrain.edl import EditError
    calls = []

    def run(cmd, **kw):
        calls.append("--write-auto-subs" in cmd)
        if calls[-1]:
            raise EditError("Unable to download video subtitles for 'en': HTTP Error 429")
        (tmp_path / "B.mp4").write_bytes(b"x")
        return type("R", (), {"stdout": f"{tmp_path / 'B.mp4'}\n"})()
    monkeypatch.setattr(reference, "run", run)
    assert reference.fetch("u", tmp_path).name == "B.mp4" and calls == [True, False]
    calls.clear()
    assert reference.fetch("u", tmp_path, subs=False).name == "B.mp4" and calls == [False]

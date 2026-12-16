"""The talking-reel checks: where he looks, which take, a clean cut, his head across cuts, the matte.
None of these tests needs MediaPipe, ffmpeg or Resolve: they run on readings and word timings."""

import numpy as np
import pytest

from stylebrain import cutcheck, gaze, mattescan, takes
from stylebrain.edl import EditList, Segment
from stylebrain.transcript import Word

DOC = """Test: word-for-word transcripts

===== C0128.MP4 =====

[0:01.6] Alright.
[0:42.2] Here we go.
[1:02.2] everyone is calling me crazy for wearing height boosters on the platform, but let me tell you why.
[1:29.0] that's why that's why you have all these companies making their barefoot shoes
[1:35.6] so why would I
[1:38.3] so why would I wear high boogers on the platform then the halo effect
[3:05.6] for this case study, we're going to be looking at four elite lifters. For this case study, we're going to be looking at four elite lifters.
[3:16.3] We got Taylor Atwood at 5'7", with a 93% completion rate.

===== C0129.MP4 =====

[0:01.3] we got- we got Taylor Atwood, 5'7", in an 83% white light rate on the platform.
[0:27.3] then we got John Hack 5'9 with a
[0:31.4] then we got John Hack 5'9 with a 79% completion rate and then we got Big Jesus
[1:04.1] And then we got Jesus. Then we got Big Dog Jesus with a 68% white light rate on the platform but at 6'1". And then lastly, we got Gillingham. 6'5 and a 93% completion rate. Maybe something's there.
[1:26.8] So to factor in for correlation, we're going to remove Jesus. Nope.
[1:31.7] So to factor in for correlation, we're going to remove Jesus. Why? Because he's an outlier.
[2:41.4] so my so my study shows that every so my study shows that every additional inch buys you 1.3 percent more white lights
[3:39.5] which means all this means is that the.

===== C0130.MP4 =====

[0:00.0] The optimal amount of hype boosters to have on the platform is 6'11 minus your hype.
[0:18.4] Follow me, nerds.
"""

PICKS = """[1:02.2] everyone is calling me crazy for wearing height boosters on the platform, but let me tell you why.
[1:29.0] that's why that's why you have all these companies making their barefoot shoes
[1:38.3] so why would I wear high boogers on the platform then the halo effect
 For this case study, we're going to be looking at four elite lifters.
we got Taylor Atwood, 5'7", in an 83% white light rate on the platform.
[0:31.4] then we got John Hack 5'9 with a 79% completion rate Then we got Big Dog Jesus with a 68% white light rate on the platform but at 6'1". And then lastly, we got Gillingham.
[1:31.7] So to factor in for correlation, we're going to remove Jesus. Why? Because he's an outlier.
[2:41.4] so my so my study shows that every so my study shows that every additional inch buys you 1.3 percent more white lights
[3:39.5] which means all this means is that the.
===== C0130.MP4 =====
[0:00.0] The optimal amount of hype boosters to have on the platform is 6'11 minus your hype.
[0:18.4] Follow me, nerds.
"""

SCRIPT = """That's why Avancus makes barefoot shoes. So why would I wear height boosters on the platform? The halo effect.
[DATA] (table pops on screen)
I pulled every deadlift attempt for four elite pullers. Atwood, 5'7": 83% good lifts. Haack, 5'9": 79%. Olivares, 6'1": 68%.
So, to factor in for correlation, we removed Olivares. Why? He's an outlier.
Every inch buys you 1.3% more white lights. Follow me, nerds."""


def clips():
    return takes.clips_from_doc(DOC)


# ---------------------------------------------------------------- takes

def test_doc_round_trips():
    again = takes.clips_from_doc(takes.doc(clips(), "Test"))
    assert [c.name for c in again] == ["C0128.MP4", "C0129.MP4", "C0130.MP4"]
    assert [w.text for w in again[2].words][-3:] == ["Follow", "me,", "nerds."]


def test_his_pasted_picks_are_found_in_the_footage():
    plan = takes.from_picks(PICKS, clips())
    said = [ln["said"] for ln in plan["lines"]]
    assert not plan["unmatched"]
    assert said[1] == "that's why you have all these companies making their barefoot shoes"       # the doubled start is gone
    assert said[3].startswith("For this case study")
    # one pasted line that runs across two takes becomes two pieces, the Hack take and the last Jesus take
    hack = next(ln for ln in plan["lines"] if "John Hack" in ln["said"])
    jesus = next(ln for ln in plan["lines"] if "Big Dog Jesus" in ln["said"])
    assert hack["said"].endswith("79% completion rate") and hack["start"] == pytest.approx(31.4, abs=0.1)
    assert jesus["said"].endswith("Gillingham.") and jesus["start"] > 64
    study = next(ln for ln in plan["lines"] if "study shows" in ln["said"])
    assert study["said"].startswith("so my study shows that every additional inch")
    assert any("restart" in n for n in study["notes"])
    assert [ln["source"] for ln in plan["lines"]][-2:] == ["C0130.MP4", "C0130.MP4"]


def test_a_repeated_line_takes_the_last_take_unless_stamped():
    plan = takes.from_picks("for this case study, we're going to be looking at four elite lifters.", clips())
    assert plan["lines"][0]["start"] > 188.5                      # the second time he says it
    plan = takes.from_picks("[1:26.8] So to factor in for correlation, we're going to remove Jesus.", clips())
    assert plan["lines"][0]["start"] == pytest.approx(86.8, abs=0.1)


def test_words_not_in_the_footage_are_reported():
    plan = takes.from_picks("Follow me, nerds. He ruined my correlation.", clips())
    assert plan["unmatched"] and "ruined" in plan["unmatched"][0]["words"]


def test_first_pick_list_keeps_the_last_clean_take():
    plan = takes.propose(clips(), SCRIPT)
    said = " | ".join(ln["said"] for ln in plan["lines"])
    left = " | ".join(d["said"] + " <- " + d["why"] for d in plan["dropped"])
    assert "Alright." in left and "Here we go." in left                     # set-up talk
    assert "so why would I <-" in left                                      # a false start
    assert "remove Jesus. <- he said \"nope\"" in left                      # the take he said nope to
    assert "We got Taylor Atwood at 5'7\", with a 93%" in left              # an earlier take with the wrong number
    assert "we got Taylor Atwood, 5'7\", in an 83%" in said
    assert "then we got John Hack 5'9 with a 79% completion rate" in said   # Hack is not mistaken for a take of Jesus
    assert "then we got John Hack 5'9 with a <-" in left
    assert "everyone is calling me crazy" in said                           # an ad-lib hook is kept
    assert "which means all this means is that the." in said                # the bridge into the next camera file
    assert said.count("for this case study") + said.count("For this case study") == 1


def test_script_lines_leave_out_headings_and_stage_notes():
    lines = takes.script_lines("[DATA] (table pops on screen)\nI pulled every attempt. Science.\n(On screen: r = 0.34)")
    assert lines == ["I pulled every attempt."]


def test_clean_drops_restarts_and_stutters():
    ws = [Word(t, i * 0.3, i * 0.3 + 0.25) for i, t in enumerate("To get to 100%, you need. To get to 100% white light rate".split())]
    kept, notes = takes.clean(ws)
    assert kept == [(6, 13)] and "restart" in notes[0]
    ws = [Word(t, i * 0.3, i * 0.3 + 0.25) for i, t in enumerate("We got Atwood. We got Hack.".split())]
    assert takes.clean(ws)[0] == [(0, 6)]                                    # a list is not a restart


def test_plan_becomes_an_edit_with_air_and_j_cuts():
    cs = clips()
    plan = takes.from_picks(PICKS, cs)
    edit, marks = takes.to_edit(plan, cs, 30.0, jcut=5)
    assert len(marks) == len(plan["lines"]) and marks[0]["frame"] == 0
    assert edit.segments[1].audio_shift == -5 and edit.audio_shifts()[1] == -5
    sound = edit.audio_ranges()
    words = {c.source: list(c.words) for c in cs}
    for (src, a, b), ln in zip(sound, plan["lines"]):
        assert a / 30 <= ln["start"] and b / 30 >= ln["end"] + 0.05         # no word is clipped, air after the last one
    assert not [p for p in cutcheck.check(edit, words) if p["kind"] in ("scrap", "stutter", "repeat", "noise")]


def test_long_pauses_are_shortened_and_short_ones_kept():
    words = [Word("one", 0.0, 0.3), Word("two.", 0.6, 0.9), Word("three", 2.0, 2.3), Word("four.", 2.4, 2.7)]
    c = takes.Clip("a.mp4", tuple(words))
    plan = {"lines": [{"text": "", "source": "a.mp4", "start": 0.0, "end": 2.7, "said": "one two. three four.", "words": [0, 4]}]}
    cut = takes.spans(plan, [c])
    assert len(cut) == 2                                                     # split only at the 1.1 s pause
    assert cut[0]["end"] == pytest.approx(0.9 + takes.PAUSE_TO / 2) and cut[1]["start"] == pytest.approx(2.0 - takes.PAUSE_TO / 2)


def test_line_ends_follow_the_sound_not_the_word_timing():
    level = [-60.0] * 300
    for i in range(100, 160):
        level[i] = -20.0                                                     # he is still audible until 1.60 s
    start, end = takes.quiet_edges(level, 1.05, 1.45)
    assert end == pytest.approx(1.6, abs=0.03) and start == pytest.approx(1.0, abs=0.03)


# ---------------------------------------------------------------- the cut check

def test_cut_check_finds_what_he_heard():
    words = [Word(t, s, e) for t, s, e in [
        ("That's", 0.0, 0.2), ("why", 0.2, 0.4), ("that's", 0.5, 0.7), ("why", 0.7, 0.9), ("you", 0.9, 1.0), ("have", 1.0, 1.2),
        ("shoes.", 1.2, 1.6), ("I", 3.0, 3.1), ("pulled", 3.5, 3.9), ("data.", 3.9, 4.3)]]
    edit = EditList(30.0, (Segment("a.mp4", 0, 46), Segment("a.mp4", 96, 102), Segment("a.mp4", 100, 122)))
    kinds = {p["kind"] for p in cutcheck.check(edit, {"a.mp4": words})}
    assert {"stutter", "clipped", "scrap"} <= kinds
    clean = EditList(30.0, (Segment("a.mp4", 14, 56), Segment("a.mp4", 88, 136)))
    assert [p["kind"] for p in cutcheck.check(clean, {"a.mp4": words})] == []


def test_cut_check_finds_a_repeated_take_and_dead_space():
    line = "so it turns out every inch gives you more white lights".split()
    words = [Word(t, i * 0.3, i * 0.3 + 0.25) for i, t in enumerate(line)]
    words += [Word(t, 5 + i * 0.3, 5 + i * 0.3 + 0.25) for i, t in enumerate(line)]
    found = cutcheck.check_words(words)
    assert [p["kind"] for p in found] == ["repeat", "dead"]
    assert "said at 0.0s and again at 5.0s" in found[0]["why"]
    assert cutcheck.text([]).startswith("The cut reads clean")


# ---------------------------------------------------------------- where he looks

def reading(spans=(), seconds=10.0, cx=0.5, cy=0.45, size=0.2):
    out = []
    for i in range(int(seconds * 10)):
        t = i / 10
        away = any(a <= t < b for a, b in spans)
        out.append(gaze.Sample(t, True, yaw=-14.0 if away else 2.0 + (i % 3) * 0.5, pitch=-4.0, eye_h=-0.5 if away else 0.02,
                               eye_v=-0.1, blink=0.05, cx=cx, cy=cy, size=size))
    return out


def test_look_aways_are_found_against_his_usual_gaze():
    s = reading([(3.0, 3.8), (7.0, 7.1)])
    usual = gaze.usual_gaze(s)
    assert abs(usual[0] - 3) < 2                                             # the camera is where he mostly looks, not zero
    away = gaze.looks_away(s)
    assert [(w.start, w.end) for w in away] == [(3.0, 3.8), (7.0, 7.1)]       # a single far-off frame still counts
    assert gaze.share_on_camera(s, away) == pytest.approx(0.91, abs=0.01)


def test_a_blink_or_a_small_glance_is_not_a_look_away():
    s = reading()
    s[20] = gaze.Sample(2.0, True, 2.0, -4.0, 0.0, -0.9, blink=0.8, cx=0.5, cy=0.45, size=0.2)
    s[40] = gaze.Sample(4.0, True, 8.0, -4.0, 0.05, -0.1, blink=0.05, cx=0.5, cy=0.45, size=0.2)
    assert gaze.looks_away(s) == []


def test_no_face_is_reported_and_setup_does_not_set_the_camera():
    s = reading([(0.0, 6.0)])                                               # six seconds of looking off while setting up
    s[80] = s[81] = s[82] = gaze.Sample(8.0)
    s[81] = gaze.Sample(8.1); s[82] = gaze.Sample(8.2)
    usual = gaze.usual_gaze(s, speech=[(6.0, 10.0)])
    assert abs(usual[0] - 3) < 2
    kinds = [w.kind for w in gaze.looks_away(s, usual)]
    assert kinds == ["away", "no face"]


def test_eye_contact_by_line_says_when_his_eyes_leave():
    s = reading([(3.4, 4.5)])
    words = [Word("Simple", 2.0, 2.4), Word("as", 2.4, 2.6), Word("that.", 2.6, 3.0), Word("I", 5.0, 5.2), Word("pulled.", 5.2, 5.6)]
    rows = gaze.by_line(words, s, gaze.looks_away(s))
    assert rows[0]["eyes_leave"] == pytest.approx(3.4) and rows[0]["on_camera"] == 1.0
    assert rows[1]["eyes_leave"] is None
    assert "eyes leave 0.40s after the last word" in gaze.lines_text(rows)


def test_look_aways_at_piece_ends_are_trimmed_but_never_into_a_word():
    s = reading([(3.4, 4.5)])
    edit = EditList(10.0, (Segment("a.mp4", 20, 42), Segment("a.mp4", 50, 60)))      # piece 1 runs 2.0-4.2 s
    readings = {"a.mp4": (s, gaze.looks_away(s))}
    rows = gaze.in_edit(edit, readings=readings)
    assert rows[0]["away"][0]["edge"] == "end" and not rows[1]["away"]
    assert "piece 1" in gaze.edit_text(rows) and "can be trimmed" in gaze.edit_text(rows)
    cut = gaze.trims(edit, rows, spoken=[(0.0, 1.0)])
    assert [(a, b) for a, b, _ in cut] == [(14, 22)]
    cut = gaze.trims(edit, rows, spoken=[(0.0, 1.6)])                               # his last word runs to 1.6 s: keep 0.2 s after it
    assert [(a, b) for a, b, _ in cut] == [(18, 22)]


def test_head_match_puts_his_head_in_one_place():
    a, b = reading(cx=0.45, cy=0.40, size=0.20), reading(cx=0.56, cy=0.45, size=0.17)
    readings = {"a.mp4": (a, []), "b.mp4": (b, [])}
    sizes = {"a.mp4": (1920, 1080), "b.mp4": (1920, 1080)}
    edit = EditList(10.0, (Segment("a.mp4", 0, 50), Segment("b.mp4", 0, 50)), fill=True)
    before = gaze.head_jumps(edit, sizes, readings=readings)
    assert before[0]["moved"] > gaze.JUMP and "1 jump" in gaze.jumps_text(before)
    new, notes = gaze.head_match(edit, sizes, readings=readings)
    after = gaze.head_jumps(new, sizes, readings=readings)
    assert after[0]["moved"] < 0.005 and after[0]["size"] == pytest.approx(1.0, abs=0.01)
    assert new.segments[1].zoom == pytest.approx(0.20 / 0.17, abs=0.01) and not notes


# ---------------------------------------------------------------- the matte

def matte(n=90):
    f = np.zeros((n, 54, 96), np.float32)
    f[:, 10:50, 30:66] = 1.0
    return f


def test_a_steady_matte_is_clean():
    assert mattescan.find(matte(), 30.0) == []


def test_matte_drop_outs_and_flicker_are_found():
    f = matte()
    f[40:43, 10:50, 30:66] = 0.0                    # he vanishes for three frames
    f[70, 10:20, 30:66] = 0.0                       # one frame with a hole
    found = mattescan.find(f, 30.0)
    assert [(x["kind"], x["frames"]) for x in found] == [("drop", [40, 42]), ("flicker", [70, 70])]
    assert "frames 40-42" in mattescan.text("m.mov", found, 90, 30.0)


def test_a_change_on_a_cut_is_not_a_jump():
    f = matte()
    f[45:, :, :] = 0.0
    f[45:, 5:45, 50:90] = 1.0                       # a new shot from frame 45 on
    assert [x["kind"] for x in mattescan.find(f, 30.0)] == ["jump"]
    assert mattescan.find(f, 30.0, cuts=[1.5]) == []

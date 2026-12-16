"""Lessons from the reels Michael DMs: Story Loop, Desire hook, unslop, pain/value/CTA order."""

import json

import pytest

from stylebrain import story, unslop
from stylebrain.cli import main
from stylebrain.edl import EditError


def test_story_loop_flags_a_line_that_closes_without_opening():
    lines = ["Why your squat stalls at 315.",
             "It stalls because your hips shoot up.",
             "So you brace harder, but that only fixed half of it.",
             "The other half was my feet.",
             "Follow for part two."]
    flags = story.story_loop(lines)
    assert [f["line"] for f in flags] == [2]
    assert flags[0]["closes_with"] == "because" and "new gap" in flags[0]["rewrite"]


def test_story_loop_leaves_the_last_line_and_the_cta_alone():
    assert story.story_loop(["Why my squat moved.", "Comment squat, that's why I share it.", "So that's it."]) == []


def test_story_loop_reaches_the_script_check():
    out = story.check_script("I squat 500.\nI got there because I squatted three times a week.\nThat's the plan.")
    assert out["story_loop"] and any("closes with" in n for n in out["notes"])


@pytest.mark.parametrize("line", ["Here's how Tony went from 200 to 20,000 followers in 6 weeks.",
                                  "How my client went from a 315 to a 405 squat in 12 weeks"])
def test_desire_hook_is_a_type(line):
    assert story.classify_hook(line)[0] == "desire"


def test_coaching_script_on_an_info_hook_gets_a_desire_version():
    info = "3 mistakes killing your squat.\nYour hips rise first.\nFollow for more."
    out = story.check_script(info, intent="coaching")
    assert out["desire"] and "went from" in out["desire"]
    assert story.check_script(info, intent="reach")["desire"] is None
    desire = "How my client went from 315 to 405 in 12 weeks.\nHe fixed one cue.\nDM me coaching."
    assert story.check_script(desire, intent="coaching")["desire"] is None


def test_pain_value_cta_order():
    good = story.pain_value_cta(["Stuck at a 315 squat?", "Brace before you unrack.", "Comment squat for my plan."])
    assert good["ok"] and good["sections"] == ["pain", "value", "cta"]
    bad = story.pain_value_cta(["Follow me for squat tips.", "Brace before you unrack.", "Squats are fun."])
    assert not bad["ok"] and len(bad["problems"]) == 3
    out = story.check_script("Brace before you unrack.\nSquats are fun.", order=True)
    assert any(n.startswith("pain, value, CTA") for n in out["notes"])
    assert "pain_value_cta" not in story.check_script("Brace before you unrack.")


def test_script_check_command_takes_intent_and_order(tmp_path, capsys):
    s = tmp_path / "s.txt"
    s.write_text("3 mistakes killing your squat.\nBrace first.\nComment squat.")
    main(["script-check", str(s), "--intent", "coaching", "--pain-value-cta"])
    out = capsys.readouterr().out
    assert "desire hook" in out
    with pytest.raises(SystemExit):
        main(["script-check", str(s), "--intent", "nope"])


def test_unslop_flags_the_signs_in_a_plan(tmp_path):
    plan = {"overlays": [
        {"text": "*Why* it works", "entry": "pop", "family": "classicitalic", "look": "pill"},
        {"text": "Big 🔥 lift", "entry": "slam", "family": "classicitalic", "look": "pill"},
        {"text": "Third line", "entry": "step_pop", "family": "classicitalic", "look": "pill"},
    ]}
    p = tmp_path / "plan.json"
    p.write_text(json.dumps(plan))
    signs = {f["sign"] for f in unslop.lint(p)["flags"]}
    assert signs == {"emojis and icons", "every word animated", "one italic font everywhere",
                     "everything popping in", "rounded corners on every box"}


def test_unslop_passes_clean_text_and_says_what_it_cannot_check(tmp_path, capsys):
    p = tmp_path / "caps.srt"
    p.write_text("1\n00:00:00,000 --> 00:00:01,000\nI squat 500\n\n2\n00:00:01,000 --> 00:00:02,000\nHere is how\n")
    r = unslop.lint(p)
    assert r["texts"] == 2 and r["flags"] == [] and any("100 ms" in n for n in r["not_checked"])
    main(["unslop", str(p)])
    out = capsys.readouterr().out
    assert "no machine-made signs" in out and "preshow" in out
    with pytest.raises(EditError):
        unslop.lint(tmp_path / "missing.txt")

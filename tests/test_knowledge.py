import json

import pytest

from stylebrain import content, intent, knowledge as kb, rules, score as sc
from stylebrain.cli import main
from stylebrain.edl import EditError
from stylebrain.transcript import Word


def words(text, start=0.2, each=0.3):
    return [Word(w, round(start + i * each, 2), round(start + i * each + 0.25, 2)) for i, w in enumerate(text.split())]


PRIVATE = [{"id": "never-struggling-at-running", "said": "2026-11-29", "who": "michael", "scope": ["brand"], "state": "recorded",
            "rule": "never script him struggling at running",
            "check": {"together": [[r"\b(run|running|mile)\b", r"\b(struggl\w*|suffer\w*|gassed)\b"]]}}]


def test_the_committed_files_are_sound_and_every_built_claim_holds():
    rows = kb.load(private=False)
    assert len(rows) >= 70 and kb.problems(rows) == [] and intent.problems() == []
    assert kb.verify(rows) == {}, "a rule says code holds it and the code does not"
    s = kb.summary(rows)
    assert s["built"] >= 25 and s["total"] == sum(s[k] for k in kb.STATES)
    # nothing private is committed
    text = (kb.ROOT / kb.FILE).read_text().lower()
    assert "worlds" not in text and "two-mile" not in text and "lawyer" not in text
    assert "library/knowledge/private/" in (kb.ROOT.parents[1] / ".gitignore").read_text()


def test_verify_catches_a_claim_the_code_does_not_hold():
    d = {"id": "x", "verify": [{"attr": "stylebrain.signature:DEFAULT", "equals": "blaze"}, {"command": "no-such-command"},
                               {"file": "docs/nope.md"}, {"attr": "stylebrain.gone:THING", "equals": 1},
                               {"attr": "stylebrain.trials:COUNT", "at_most": 3}]}
    bad = kb.verify_one(d)
    assert len(bad) == 5 and "the rule says 'blaze'" in bad[0] and "no command named" in bad[1]
    assert kb.verify_one({"id": "y", "verify": [{"attr": "stylebrain.rules:SETTINGS.pause_min_gap.1", "at_most": 0.6},
                                                 {"command": "rep-check"}]}) == []


def test_the_file_checker_names_what_is_wrong():
    bad = kb.problems([{"id": "Bad Id", "said": "soon", "who": "nobody", "scope": ["cooking"], "rule": "r", "state": "built"},
                       {"id": "a", "said": "2026-11-29", "who": "michael", "scope": ["edit"], "rule": "r", "state": "gap"},
                       {"id": "a", "said": "2026-11-29", "who": "michael", "scope": ["edit"], "rule": "r", "state": "recorded"}])
    joined = " | ".join(bad)
    for part in ("lower-case", "said is a date", "who is one of", "unknown scope", "built needs a verify", "say what is missing", "used twice"):
        assert part in joined


def test_words_are_checked_against_his_rules():
    rows = kb.load(private=False) + PRIVATE
    assert [b["id"] for b in kb.check_text("POKEMON trainer Michael", "on_screen", rows)] == ["no-franchise-on-screen"]
    assert kb.check_text("my pokemonster deadlift", "on_screen", rows) == []          # whole words only
    assert [b["id"] for b in kb.check_text("MICHAEL used DEADLIFT!", "on_screen", rows)] == ["no-parody-lines"]
    assert kb.check_text("MICHAEL used DEADLIFT!", "on_screen", rows, flags={"parody"}) == []
    assert kb.check_text("MICHAEL used DEADLIFT!", "script", rows) == []              # that rule is about the screen
    broke = kb.check_text("Day 1.\nI am suffering through this 2 mile run.\nThen I lift.", "script", rows)
    assert broke[0]["id"] == "never-struggling-at-running" and "suffering" in broke[0]["found"][0]
    assert kb.check_text("I suffer on squats.\nThen I run a fast mile.", "script", rows) == []   # not on the same line
    with pytest.raises(EditError, match="context is one of"):
        kb.check_text("x", "billboard", rows)
    recipe = {"hook": {"line": "A wild PR appeared", "spoken": "So on Mondays"}, "post": {"instagram": "gotta catch this one"}}
    assert {(b["id"], b["context"]) for b in kb.check_recipe(recipe, rows)} == {("no-parody-lines", "on_screen"),
                                                                              ("no-franchise-on-screen", "caption")}
    assert kb.check_recipe({**recipe, "parody": True, "post": {}}, rows) == []


def test_private_rules_are_read_beside_the_public_ones_and_new_ones_are_written_down(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "michael.json").write_text(json.dumps({"directives": PRIVATE}))
    d = kb.add("Never put a countdown sticker over the bar", quote="it covers the plates", scope=["text"], root=tmp_path, said="2026-11-30")
    assert d["id"] == "never-put-a-countdown-sticker" and d["state"] == "gap"
    p = kb.add("His 5K time is private until the race", private=True, root=tmp_path, did="five-k-private")
    rows = kb.load(tmp_path)
    assert [r["id"] for r in rows] == [d["id"], p["id"], "never-struggling-at-running"] and rows[1]["private"] and rows[2]["private"]
    assert [r["id"] for r in kb.load(tmp_path, private=False)] == [d["id"]]
    assert kb.param(d["id"], "missing", 3, tmp_path) == 3 and kb.get(d["id"], tmp_path)["quote"] == "it covers the plates"
    with pytest.raises(EditError, match="already a directive"):
        kb.add("Never put a countdown sticker over the bar", root=tmp_path)
    with pytest.raises(EditError, match="unknown scope"):
        kb.add("x y", scope=["cooking"], root=tmp_path)
    assert "! never-put-a-countdown" in kb.brief("text", directives=rows) and {g["id"] for g in kb.gaps(rows)[:2]} == {d["id"], p["id"]}
    assert kb.brief("ps2", directives=rows) == "No rules recorded for that."


def test_a_lens_reweights_the_same_score_and_gives_a_tier():
    spoken = words("this one cue fixed my bench in a week here is how you set your feet first then squeeze the bar")
    cuts = [1.0, 3.0, 5.5, 8.0, 10.5, 13.0, 15.5]
    strong = {"story": 5, "promise": 5, "payoff": 5, "value": 5, "share": 2, "trend": 3, "text_on_frame_1": True, "captions": True}
    s = sc.score(spoken, 18.0, cuts, {"width": 1080, "height": 1920}, {"loudness_lufs": -14}, strong)
    viral, reach, follows = (intent.lens(s, n, strong) for n in ("viral", "reach", "follows"))
    assert viral["total"] == s.total                      # the default lens is the rubric as it stands
    assert follows["total"] > viral["total"] > reach["total"]   # it teaches and is not very sendable
    assert [r["intent"] for r in intent.all_lenses(s, strong)][0] in ("follows", "coaching", "consistency")
    assert sum(p["out_of"] for p in reach["parts"]) == 100 and reach["edit"]["seconds"] == [11, 15]
    # coaching needs an ask; without it the tier is held at C, with it the gate goes
    assert intent.lens(s, "coaching", strong)["tier"] == "C" and "needs `cta`" in intent.lens(s, "coaching", strong)["gates"][0]
    assert intent.lens(s, "coaching", {**strong, "cta": True})["gates"] == []
    text = intent.format_lens(follows)
    assert "As Follows:" in text and "cut for this intent: 21 to 45 s" in text and "proposal" in text
    with pytest.raises(EditError, match="no intent named"):
        intent.lens(s, "fame", strong)


def test_good_execution_on_a_weak_concept_is_a_b():
    spoken = words("same bench three gyms six days")
    cuts = [1.0, 3.0, 5.0, 7.0, 9.0, 11.0, 13.0]
    polished = {"story": 3, "promise": 5, "payoff": 5, "value": 5, "share": 5, "trend": 5, "text_on_frame_1": True, "captions": True}
    s = sc.score(spoken, 15.0, cuts, {"width": 1080, "height": 1920}, {"loudness_lufs": -14}, polished)
    r = intent.lens(s, "viral", polished)
    assert r["total"] >= 80 and r["tier"] == "B" and "weak concept" in r["gates"][0]
    assert intent.lens(s, "viral", {**polished, "story": 5})["tier"] in ("S", "A")
    # nothing judged: never above B, whatever the measured parts say
    assert intent.lens(sc.score(spoken, 15.0, cuts), "viral")["tier"] not in ("S", "A")
    assert [intent.tier_of(t) for t in (95, 85, 70, 55, 10)] == ["S", "A", "B", "C", "D"]


def test_results_are_weighed_by_intent_and_his_verdicts_are_logged(tmp_path):
    ranks = {"reach": 0.9, "shares": 0.9, "saves": 0.1, "follows": 0.1, "comments": 0.5, "likes": 0.5}
    assert intent.outcome_score(ranks, "reach") > intent.outcome_score(ranks, "viral") > intent.outcome_score(ranks, "follows")
    assert intent.outcome_score({"follows": 1.0}, "viral") == 1.0 and intent.outcome_score({}, "viral") is None
    with pytest.raises(EditError, match="from 0 to 1"):
        intent.outcome_score({"reach": 40}, "reach")
    for f in (intent.FILE, intent.VERDICTS):
        (tmp_path / f).write_text((kb.ROOT / f).read_text())
    assert intent.verdicts(tmp_path)[0]["video"] == "three-gyms-v4" and intent.calibration(tmp_path)["with_score"] == 0
    v = intent.add_verdict("one-cue-1", "a", "that one is good", "follows", {"total": 91, "tier": "S"}, root=tmp_path)
    assert v["tier"] == "A" and v["machine"] == {"total": 91, "tier": "S"}
    c = intent.calibration(tmp_path)
    assert (c["with_score"], c["machine_higher"], c["ready"]) == (1, 1, False) and "machine higher on 1" in intent.format_calibration(c)
    with pytest.raises(EditError, match="a tier is one of"):
        intent.add_verdict("x", "F", root=tmp_path)


def test_the_commands_read_the_knowledge_base(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["know", "--scope", "grade"])
    out = capsys.readouterr().out
    assert "neon-default-grade" in out and "no-saturation-boost" in out and "whole-reps" not in out
    main(["know", "--gaps"])
    assert "not held yet" in capsys.readouterr().out
    main(["know-verify"])
    assert "0 with a claim that does not hold" in capsys.readouterr().out
    main(["know-check", "Same", "bench.", "3", "gyms."])
    assert "No rule broken" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["know-check", "It's", "super", "effective"])
    assert "no-parody-lines" in capsys.readouterr().out
    main(["know-check", "It's", "super", "effective", "--allow", "parody"])
    main(["intents"])
    out = capsys.readouterr().out
    assert "viral (default)" in out and "coaching:" in out and "Tiers: S from 90" in out
    tr = tmp_path / "t.json"
    tr.write_text(json.dumps([{"text": w.text, "start": w.start, "end": w.end} for w in words("this one cue fixed my bench")]))
    main(["score", "--transcript", str(tr), "--seconds", "20", "--intent", "follows", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["lens"]["intent"] == "follows" and data["lens"]["tier"] in intent.TIERS
    main(["score", "--transcript", str(tr), "--seconds", "20", "--all-intents"])
    assert "Through each intent" in capsys.readouterr().out
    script = tmp_path / "s.txt"
    script.write_text("This one cue fixed my bench.\nIt's a wild Pokemon move.\n")
    main(["script-check", str(script)])
    assert "breaks his rule no-franchise-on-screen" in capsys.readouterr().out
    # the house rules a first cut reads now carry the standing rules too
    assert "whole-reps:" in rules.text() and "text-placement:" in rules.text()


def test_weekly_volume_comes_from_the_distribution_policy():
    policy = json.loads((kb.ROOT / "distribution.json").read_text())
    assert content.DEFAULT_SETTINGS["volume"]["reel"] == policy["volume"]["per_week"]["reel"] == 10
    assert content.DEFAULT_SETTINGS["batch"]["day"] == policy["filming"]["day"]
    assert policy["trials"]["versions"] == 5 and policy["trials"]["auto_share"] == "off"

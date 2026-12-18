"""The box checks: loop-chain notes, the idea check, the voice lint and the old-clip ideas."""

from stylebrain import box


def note(**over):
    base = dict(premise="One chess puzzle per rest", loop1="'can he solve one before the timer?' answered on the first rest",
                close_s=4, loop2="'how many of five does he get?'", rehook="solved counter 0/5 on screen", length="40 to 50 s")
    base.update(over)
    return box.loop_note(**base)


def idea(**over):
    base = {"id": "i1", "title": "Rest XP: chess", "hook": "My lifting stat is high. My chess is not.", "note": note(), "shots": []}
    base.update(over)
    return base


def test_loop_note_round_trips():
    parts = box.parse_note(note())
    assert parts["close_s"] == 4 and parts["seconds"] == (40, 50)
    assert all(p.lower() in parts for p in box.PARTS)
    assert parts["premise"].startswith("One chess puzzle per rest.")


def test_notes_written_by_hand_are_read():
    parts = box.parse_note("PREMISE: a. LOOP 1: 'why?' closes at 3 s with the cut. LOOP 2: b. RE-HOOK: c. LENGTH: 12-16 s.")
    assert parts["close_s"] == 3 and parts["seconds"] == (12, 16)
    assert box.parse_note("LOOP 1: closes in 2 to 5 s.")["close_s"] == 5


def test_an_idea_that_fits_passes():
    assert box.check_idea(idea()) == []


def test_missing_loop_chain_and_slow_close():
    bad = box.check_idea(idea(note="A premise only."))
    assert any("no loop chain" in b for b in bad)
    assert any("closes at 9 s" in b for b in box.check_idea(idea(note=note(close_s=9))))
    assert any("does not say when" in b for b in box.check_idea(idea(note=note().replace(" Closes at 4 s.", ""))))


def test_hook_must_not_lead_with_lift_physique_or_knowledge():
    lift = idea(hook="New PR: 600 deadlift")
    assert not any("leads with" in b for b in box.check_idea(lift))      # a lift opening is allowed (hook backtest)
    assert "question or a stake" in box.idea_notes(lift)[0] and box.idea_notes(idea()) == []
    for hook in ("3 cues for a bigger bench", "How to brace on a squat", "As an elite powerlifter, here is my take"):
        assert any("leads with" in b for b in box.check_idea(idea(hook=hook))), hook
    assert any("placeholder" in b for b in box.check_idea(idea(hook="[hook]")))


def test_program_lockpicking_and_coding_are_caught():
    assert any("programmed session" in b for b in box.check_idea(idea(title="Every loss I add extra sets")))
    assert any("lock picking" in b for b in box.check_idea(idea(shots=["Lock pick the padlock on the bar"])))
    assert any("coding twist" in b for b in box.check_idea(idea(hook="I coded a rest timer and it changed my bench")))


class FakePlan:
    def __init__(self, ideas, posts):
        self.ideas, self.posts = ideas, posts

    def idea(self, iid):
        return next(i for i in self.ideas if i["id"] == iid)


def test_check_plan_takes_live_reels_in_the_window():
    ideas = [idea(id="i1", format="reel"), idea(id="i2", format="reel", note="x"), idea(id="i3", format="carousel", note="x"),
             idea(id="i4", format="reel", note="x", hold="later"), idea(id="i5", format="reel", note="x")]
    posts = [{"idea": "i1", "date": "2026-12-16"}, {"idea": "i2", "date": "2026-12-17"}, {"idea": "i3", "date": "2026-12-17"},
             {"idea": "i4", "date": "2026-12-18"}, {"idea": "i5", "date": "2026-12-18", "status": "dropped"}]
    plan = FakePlan(ideas, posts)
    found = box.check_plan(plan, start="2026-12-16", days=7)
    assert list(found) == ["i2"]
    assert "i4" in box.check_plan(plan, start="2026-12-16", days=7, held=True)
    assert "i2" in box.format_plan_check(plan, found)


def test_voice_check_finds_the_tells_he_called_out():
    script = "\n".join([
        "Here's the thing about my deadlift.",
        "It's not about strength. It's about patience.",
        "I pulled six plates on a Tuesday — nobody saw it.",
        "Follow for more.",
        "This is a testament to the work.",
    ])
    tells = {f["tell"] for f in box.voice_check(script)}
    assert {"staged-opener", "not-x-but-y", "dash", "tidy-cta", "stock-word"} <= tells


def test_voice_check_passes_his_own_lines():
    script = "\n".join([
        "Playing X-Bow got me to 516 DOTS. Let me explain.",
        "I also got drug tested at a meet and passed.",
        "The only cycle I've ever been on is 2.9 X-Bow cycle.",
    ])
    assert box.voice_check(script) == []
    assert "No machine-writing tells" in box.format_voice([])


def test_zyloh_ideas_from_the_clip_list(tmp_path):
    tsv = tmp_path / "clips.tsv"
    tsv.write_text("id\tupload_date\ttitle\tviews\tlikes\tduration_s\n"
                   "111\t20210212\tBoxed like a fish \U0001F41F #bedwars #fyp\t12600000\t900000\t14\n"
                   "222\t20201105\tReply to @someone Autoclick.exe\t4800000\t300000\t11\n")
    clips = box.read_clips(tsv)
    assert clips[0]["views"] == 12600000 and clips[0]["title"].startswith("Boxed like a fish")
    ideas = box.zyloh_ideas(clips)
    assert len(ideas) == 2 and ideas[0]["series"] == "zyloh"
    assert "12.6 million" in ideas[0]["title"] and ideas[1]["hook"] == "2020: Autoclick.exe"
    for i in ideas:
        assert box.check_idea(i) == [], box.check_idea(i)


def test_apply_loops_keeps_the_old_note_as_evidence():
    plan = FakePlan([idea(id="i9", note="Seen 5 Dec: 1.4M in 6 days.")], [])
    plan.set_idea = lambda iid, **f: (plan.idea(iid).update(f), plan.idea(iid))[1]
    item = dict(id="i9", premise="p", loop1="q", close=3, loop2="r", rehook="s", length="20 s", hook="New player joined")
    assert box.apply_loops(plan, [item]) == [("i9", [])]
    assert "EVIDENCE: Seen 5 Dec" in plan.idea("i9")["note"]
    box.apply_loops(plan, [item])
    assert plan.idea("i9")["note"].count("EVIDENCE:") == 1


def test_a_machine_written_hook_is_caught():
    bad = box.check_idea(idea(hook="It's not about the weight. It's about the patience."))
    assert any("machine-written" in b for b in bad)


def test_laws_are_tagged_and_counted():
    ideas = [idea(id="i1", format="reel"), idea(id="i2", format="reel")]
    plan = FakePlan(ideas, [{"idea": "i1", "date": "2026-12-20"}, {"idea": "i2", "date": "2026-12-21"}])
    plan.set_idea = lambda iid, **f: (plan.idea(iid).update(f), plan.idea(iid))[1]
    box.tag_laws(plan, {"i1": ["before", "transformation"]})
    box.tag_laws(plan, {"i1": ["before", "gap"]})
    assert box.idea_laws(plan.idea("i1")) == ["before", "gap"] and plan.idea("i1")["note"].count("LAWS:") == 1
    assert box.check_idea(plan.idea("i1")) == []
    c = box.law_cover(plan, start="2026-12-16", days=14)
    assert c["cover"]["before"] == ["i1"] and c["cover"]["enemy"] == [] and c["untagged"] == ["i2"]
    assert "nothing planned serves this" in box.format_law_cover(c)
    import pytest
    with pytest.raises(ValueError):
        box.tag_laws(plan, {"i2": ["vibes"]})


def test_every_line_opens_a_question():
    good = "My brother went missing for 2 days.\n# opens: what happened to him?\nWe found his car at the airport.\n# opens: why the airport?\nHe flew to Vegas to get married."
    assert box.loop_check(good) == [] and "-> why the airport?" in box.format_loops(good)
    assert box.spoken(good).count("\n") == 2 and box.voice_check(box.spoken(good)) == []
    bad = box.loop_check("Line one.\nLine two.\n# opens: he said so\n[his blank]\nLast.")
    assert any("line 1 opens nothing" in b for b in bad) and any("not a question" in b for b in bad) and len(bad) == 2

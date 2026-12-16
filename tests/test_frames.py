"""Script frames from Vince Wilkinson's Shorts (Michael, 16 Dec 2026): data, filling, and the box."""

from stylebrain import box, frames


def test_every_frame_is_whole_and_clean():
    loaded = frames.load("vince")
    assert len(loaded) >= 9
    for fr in loaded:
        assert frames.problems(fr) == [], fr["id"]


def test_ids_are_unique():
    ids = [fr["id"] for fr in frames.load()]
    assert len(ids) == len(set(ids))


def test_fill_keeps_unfilled_slots_and_writes_opens_notes():
    fr = frames.get("same-answer")
    text = frames.fill(fr, {"GOAL_A": "get strong"})
    assert "If you want to get strong," in text
    assert "[GOAL_B]" in text and "[SIGN_OFF]" in text
    spoken = [ln for ln in text.splitlines() if not ln.startswith("#")]
    notes = [ln for ln in text.splitlines() if ln.startswith("# opens:")]
    assert len(notes) == len(spoken) - 1


def test_example_fill_uses_example_values_and_values_win():
    fr = frames.get("two-goals")
    assert "total 900 kilos" in frames.fill(fr, example=True)
    assert "total 1,000 kilos" in frames.fill(fr, {"goal_a".upper(): "total 1,000 kilos"}, example=True)


def test_hooks_fit_the_box():
    """The first line said must not lead with the lift, his physique or his knowledge; where Vince's does,
    the frame carries a box hook line that does not."""
    for fr in frames.load():
        first = frames.fill(fr, example=True).splitlines()[0]
        led = box._hits(box.LIFT_LED, first)
        if led:
            assert fr.get("box_hook"), f"{fr['id']} leads with {led} and has no box_hook"
            assert not box._hits(box.LIFT_LED, fr["box_hook"])


def test_example_scripts_have_no_voice_tells():
    for fr in frames.load():
        tells = [t for t in box.voice_check(frames.fill(fr, example=True)) if t["tell"] != "long-line"]
        assert tells == [], (fr["id"], tells)


def test_problems_catches_carried_over_content():
    fr = {"source": {"id": "x", "views": 1}, "why": "w", "pace": "p", "loop1": "l", "box": "b",
          "lines": [{"say": "Day 3/100.", "opens": "what?"}, {"say": "Life's short, lift heavy."}]}
    found = " ".join(frames.problems(fr))
    assert "Day N/100" in found and "sign-off" in found

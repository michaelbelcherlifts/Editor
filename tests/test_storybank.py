from pathlib import Path

import pytest

from stylebrain import storybank as sb
from stylebrain.content import Plan
from stylebrain.edl import EditError


def test_story_bank_pairs_experiences_and_lessons_into_ideas(tmp_path, monkeypatch):
    monkeypatch.setenv("STYLEBRAIN_STORY_BANK", str(tmp_path / "bank.json"))
    bank = sb.load()
    e1 = sb.add(bank, "Failed my opener at the first meet", "Openers are for nerves", pillar="strength")
    e2 = sb.add(bank, "Ran two miles the day after max squats")
    sb.add_lesson(bank, "Recovery is training too")
    assert sb.add_lesson(bank, "recovery is training too")["id"] == "l2"           # no duplicate lessons
    sb.save(bank)
    bank = sb.load()
    ideas = sb.ideas(bank, count=10)
    assert len(ideas) == 4                                                       # 2 experiences x 2 lessons
    assert "Openers are for nerves" in ideas[0]["title"]                         # its own lesson first
    assert len({i["title"] for i in ideas}) == 4
    for i in ideas:
        assert i["pillar"] in ("strength", "life") and i["format"] == "reel" and i["pace"] == "steady"
    sb.mark_used(bank, [e1["id"]])
    assert all(e2["text"] in i["title"] for i in sb.ideas(bank))
    with pytest.raises(EditError):
        sb.mark_used(bank, ["e99"])
    with pytest.raises(EditError):
        sb.add(bank, "x", pillar="nope")
    made = Plan(tmp_path).import_ideas(ideas, source="story-bank")             # the idea-import format
    assert len(made) == 4 and made[0]["pillar"] == "strength"


def test_story_bank_is_private_by_default(monkeypatch):
    monkeypatch.delenv("STYLEBRAIN_STORY_BANK", raising=False)
    repo = Path(__file__).resolve().parents[1]
    assert repo not in sb.path().parents                                         # never in the public repo

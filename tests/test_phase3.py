import json
import subprocess

import pytest

from stylebrain import clipindex, record as rec
from stylebrain.cli import main
from stylebrain.content import Plan
from stylebrain.edl import EditError


def test_an_idea_carries_an_intent_and_a_week_shows_its_mix(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    plan = Plan()
    a = plan.add_idea("One cue for bench", "strength", intent="follows")
    b = plan.add_idea("Coaching spots open", "strength", cta="coaching")
    c = plan.add_idea("POV: leg day", "humour", goal="reach")
    d = plan.add_idea("Day in the life", "life")
    assert [plan.intent_of(i) for i in (a, b, c, d)] == [("follows", True), ("coaching", False), ("reach", False), ("viral", False)]
    with pytest.raises(EditError):
        plan.add_idea("x", "life", intent="fame")
    plan.set_idea(d["id"], intent="consistency")
    assert plan.intent_of(d) == ("consistency", True)
    plan.save()
    main(["plan-week", "2026-12-07"])
    capsys.readouterr()
    main(["plan-intents", "2026-12-07", "--json"])
    m = json.loads(capsys.readouterr().out)
    assert m["posts"] == sum(m["mix"].values()) > 0
    assert set(m["mix"]) >= {"viral", "reach", "follows", "consistency", "coaching", "community"}
    assert all(r["intent"] in m["mix"] for r in m["rows"])


def row(rid, look, made):
    return {"id": rid, "made": made, "recipe": {"look": {"name": look} if look else None}}


def test_the_next_look_is_not_one_of_the_last_three():
    records = [row("a", "pixel", "2026-12-01"), row("b", "cinematic", "2026-12-02"), row("c", "pixel", "2026-12-03"),
               row("d", "neon-night", "2026-12-04"), row("e", None, "2026-12-05")]
    r = rec.next_look(records)
    assert r["recent"] == ["cinematic", "pixel", "neon-night"]
    assert r["look"] not in r["recent"] and r["look"] == "clean-teaching"      # never used, first in the list
    assert rec.next_look(records, fits=["field-report", "pixel"])["look"] == "field-report"
    assert rec.next_look([])["look"] == "pixel"
    used_all = [row(str(i), n, f"2026-12-{i + 1:02d}") for i, n in enumerate(
        ["pixel", "cinematic", "clean-teaching", "neon-night", "editorial", "field-report"])]
    assert rec.next_look(used_all)["look"] == "pixel"                           # the one used longest ago


def clip(path, w=180, h=320, seconds=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate=10:duration={seconds}",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_the_footage_index_answers_which_clip_to_use(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    shoot = tmp_path / "lib" / "2026" / "2026-11-29-gym"
    shoot.mkdir(parents=True)
    (shoot / "shoot.json").write_text("{}")
    squat, talk, wide = clip(shoot / "squat.mp4"), clip(shoot / "talk.mp4"), clip(shoot / "wide.mp4", 320, 180)
    talk.with_suffix(".words.json").write_text(json.dumps(
        [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.2} for i, w in enumerate("this one cue fixed my bench".split())]))
    reps = tmp_path / ".stylebrain" / "reps"
    reps.mkdir(parents=True)
    (reps / "squat.mp4.json").write_text(json.dumps({"video": str(squat), "unsure": False, "reps": [
        {"start": 0.2 + i * 0.5, "end": 0.6 + i * 0.5, "bottom": 0.4 + i * 0.5, "depth": 0.2} for i in range(3)]}))
    main(["footage-index", str(squat), str(talk), str(wide)])
    main(["footage-index", str(squat), "--lift", "squat", "--tag", "heavy"])
    index = clipindex.load()
    s = index["clips"][clipindex.key(squat)]
    assert s["shoot"] == "2026-11-29-gym" and s["vertical"] and s["reps"]["count"] == 3 and s["lift"] == "squat"
    assert s["seconds"] == 2.0 and s["tags"] == ["heavy"]
    names = lambda **k: [r["name"] for r in clipindex.find(clipindex.load(), **k)]
    assert names(lift="squat", min_reps=3) == ["squat.mp4"] and names(min_reps=4) == []
    assert names(speech=True) == ["talk.mp4"] and names(words="one cue") == ["talk.mp4"]
    assert names(vertical=False) == ["wide.mp4"]
    # a finished video that used the squat clip takes it out of the unused list, and re-indexing keeps the hand tag
    rec.save({"id": "v1", "made": "2026-12-01", "recipe": {"source": {"files": [str(squat)]}}})
    main(["footage-index"])
    assert names(unused=True) == ["talk.mp4", "wide.mp4"] and names()[-1] == "squat.mp4"
    main(["footage-index", str(squat)])
    assert clipindex.load()["clips"][clipindex.key(squat)]["lift"] == "squat"
    # a lift he names out loud names the clip, until a hand tag says otherwise; --reps skips a clip too short to read
    assert clipindex.load()["clips"][clipindex.key(talk)]["lift"] == "bench"
    assert clipindex.load()["clips"][clipindex.key(talk)]["lift_by"] == "speech"
    tiny = clip(shoot / "tiny.mp4", seconds=0.5)
    main(["footage-index", str(tiny), "--reps"])
    assert clipindex.load()["clips"][clipindex.key(tiny)]["reps"] is None
    del_index = clipindex.load(); del del_index["clips"][clipindex.key(tiny)]; clipindex.save(del_index)
    g = clipindex.gaps(clipindex.load())
    assert g["no_reps"] == ["talk.mp4", "wide.mp4"] and g["no_transcript"] == []
    capsys.readouterr()
    main(["footage-find", "--lift", "squat", "--paths"])
    assert capsys.readouterr().out.strip() == clipindex.key(squat)


def test_an_unsure_body_reading_is_kept_as_a_guess(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    a, b = clip(tmp_path / "a.mp4"), clip(tmp_path / "b.mp4")
    readings = {"a.mp4": {"lift": "squat", "unsure": True, "reps": [{}], "note": "UNSURE: the picture cuts 14 times"},
                "b.mp4": {"lift": "bench", "unsure": False, "reps": [{}, {}]}}
    from stylebrain import lifts
    monkeypatch.setattr(lifts, "measure", lambda video, base=".": readings[video.split("/")[-1]])
    main(["footage-index", str(a), str(b), "--read-lift"])
    rows = clipindex.load()["clips"]
    assert rows[clipindex.key(a)]["lift"] is None and rows[clipindex.key(a)]["lift_guess"] == "squat"
    assert rows[clipindex.key(b)]["lift"] == "bench" and rows[clipindex.key(b)]["lift_by"] == "pose"
    assert clipindex.find(clipindex.load(), lift="squat") == []
    assert [r["name"] for r in clipindex.find(clipindex.load(), lift="squat", guesses=True)] == ["a.mp4"]
    main(["footage-index", str(a), "--lift", "squat"])          # his word settles it, and a later index keeps it
    main(["footage-index", str(a)])
    row = clipindex.load()["clips"][clipindex.key(a)]
    assert row["lift"] == "squat" and row["lift_by"] == "hand" and row["lift_guess"] is None

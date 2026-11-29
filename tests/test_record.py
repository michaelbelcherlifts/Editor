import datetime as dt
import json

import pytest

from stylebrain import intent, learn, record as rec
from stylebrain.cli import main
from stylebrain.edl import EditError
from stylebrain.transcript import Word


def words(text, start=0.2, each=0.3):
    return [Word(w, round(start + i * each, 2), round(start + i * each + 0.25, 2)) for i, w in enumerate(text.split())]


def recipe(rid="one-cue-v3", **over):
    r = {"id": rid, "made": "2026-12-01", "project": "one-cue", "version": 3, "template": None, "intent": "follows",
         "series": "one-cue", "look": {"name": "clean-teaching"}, "grade": "neon", "captions": "punchy",
         "hook": {"line": "This cue fixed my bench", "type": "how-to", "clip": "h-bench-405", "mode": "front", "draft": False},
         "song": None, "effects": [{"id": "tx-pop", "at": 0.0}], "sounds": [], "cuts": [1.0, 3.0, 6.0, 9.0, 12.0, 15.0],
         "length": 18.0, "pace": {"shots": 7, "cuts_per_minute": 20.0}, "steps": [["auto"]], "parent": None, "changed": []}
    return {**r, **over}


JUDGE = {"story": 4, "promise": 5, "payoff": 4, "value": 5, "share": 3, "trend": 3, "text_on_frame_1": True, "captions": True}
SPOKEN = "this one cue fixed my bench in a week here is how you set your feet first"


def test_a_record_joins_recipe_intent_measurements_and_score(tmp_path):
    row = rec.from_recipe(recipe(), base=tmp_path)
    assert row["intent"] == "follows" and row["recipe"]["hook"]["clip"] == "h-bench-405" and row["breaks"] == []
    assert set(rec.missing(row)) == {"not measured", "not judged", "not posted"}
    rec.measure(row, words(SPOKEN), 18.0, row["recipe"]["cuts"], {"width": 1080, "height": 1920}, {"loudness_lufs": -14}, JUDGE)
    s = row["score"]
    assert s["intent"] == "follows" and s["tier"] in intent.TIERS and s["judged"] and s["projection"] is None
    assert {p["name"] for p in s["parts"]} >= {"Hook", "Pacing"} and row["map"] is None
    assert row["features"]["cuts_per_minute"] == 20.0 and not any(k.startswith("judge_") for k in row["features"])
    rec.save(row, tmp_path)
    # judgements are made once: measuring again without them reuses the cached ones
    again = rec.from_recipe(recipe(hook={"line": "A wild PR appeared", "type": "how-to", "draft": True}), base=tmp_path)
    rec.measure(again, words(SPOKEN), 18.0, again["recipe"]["cuts"])
    assert again["score"]["judged"] and again["judge"]["values"]["story"] == 4
    assert [b["id"] for b in again["breaks"]] == ["no-parody-lines"]
    assert {"hook line is still a draft", "breaks no-parody-lines"} <= set(rec.missing(again))
    with pytest.raises(EditError, match="no intent named"):
        rec.from_recipe(recipe(), intent="fame", base=tmp_path)
    v = rec.variables(recipe())
    assert v["hook.type"] == "how-to" and v["hook.clip"] is True and v["look"] == "clean-teaching" and v["effects"] == 1 and v["remix"] is False


def test_posts_and_results_at_fixed_ages(tmp_path):
    row = rec.from_recipe(recipe(), base=tmp_path)
    trial = rec.add_post(row, "https://www.instagram.com/reel/AbC123/", trial=True, posted="2026-12-01T18:00", version="v2")
    main_ = rec.add_post(row, "https://www.instagram.com/reel/XyZ789/", posted="2026-12-04T18:00")
    rec.add_post(row, "https://www.youtube.com/shorts/abcdefghijk", posted="2026-12-04T18:05")
    assert trial["shortcode"] == "AbC123" and main_["platform"] == "instagram" and row["posts"][2]["platform"] == "youtube"
    assert len(row["posts"]) == 3 and rec.add_post(row, "https://www.instagram.com/reel/XyZ789/", posted="2026-12-04T19:00") is main_
    with pytest.raises(EditError, match="several posts"):
        rec.add_result(row, {"reach": 1000})
    rec.add_result(row, {"reach": 20000, "shares": 150, "follows": 30}, "24h", "XyZ789")
    rec.add_result(row, {"reach": 50000, "shares": 600, "saves": 400, "follows": 90}, "7d", "XyZ789")
    rec.add_result(row, {"reach": 900}, "24h", "v2")
    assert rec.best_reading(main_)[0] == "7d" and rec.main_post(row) is main_
    now = dt.datetime(2026, 12, 9, 12, 0)
    owed = {(d["post"], d["age"]) for d in rec.due(row, now)}
    assert ("XyZ789", "72h") in owed and ("AbC123", "7d") in owed and ("XyZ789", "24h") not in owed and ("abcdefghijk", "24h") in owed
    for bad, message in [({"plays": 3}, "unknown number"), ({}, "at least one number")]:
        with pytest.raises(EditError, match=message):
            rec.add_result(row, bad, "24h", "XyZ789")
    with pytest.raises(EditError, match="age is one of"):
        rec.add_result(row, {"reach": 1}, "2d", "XyZ789")
    with pytest.raises(EditError, match="cannot tell the platform"):
        rec.add_post(row, "https://example.com/x")


def _posted(tmp_path, n=8):
    rows = []
    for k in range(n):
        r = rec.from_recipe(recipe(f"reel-{k}-v1", intent="reach" if k % 2 else "follows",
                                   hook={"type": "number" if k % 2 else "how-to", "clip": None, "draft": False}), base=tmp_path)
        rec.measure(r, words(SPOKEN), 12.0 + k, [1.0 + j * (1.5 + k / 4) for j in range(6)], judge=JUDGE)
        rec.add_post(r, f"https://www.instagram.com/reel/code{k}/", posted=f"2026-12-{k + 1:02d}T18:00")
        rec.add_result(r, {"reach": 5000 * (k + 1), "shares": 10 * (k + 1) ** 2, "saves": 400 - 40 * k, "follows": 40 - 4 * k,
                           "likes": 300, "comments": 20}, "7d")
        rec.save(r, tmp_path)
        rows.append(r)
    return rows


def test_results_are_ranked_against_nearby_posts_through_the_intent(tmp_path):
    rows = _posted(tmp_path)
    assert rec.outcome(rows[0], rows[:4]) is None                       # too few posts to rank against
    last, first = rec.outcome(rows[7], rows), rec.outcome(rows[0], rows)
    assert last["ranks"]["reach"] == 1.0 and last["ranks"]["follows"] == 0.0 and last["against"] == 7
    # the widest reel wins as a reach bet and loses as a follows bet; the first reel is the opposite
    assert last["intent"] == "reach" and last["score"] > last["viral"] and first["intent"] == "follows" and first["score"] > first["viral"]
    # the same results ranked as totals instead of per 1,000 reached: the widest reel now leads on shares too
    assert rec.outcome(rows[7], rows, basis="per_reach")["basis"] == "per_reach" and last["basis"] == "totals"
    assert rec.outcome(rows[0], rows, basis="totals")["ranks"]["follows"] == 1.0
    flat = rec.row(rows[7], rows)
    assert flat["outcome.pull"] is not None and "pull" in rec.describe(rows[7], rows) and "size" in rec.describe(rows[7], rows)
    assert flat["recipe.hook.type"] == "number" and flat["result.age"] == "7d" and flat["outcome"] == last["score"]
    text = rec.to_csv(rows)
    assert text.splitlines()[0].startswith("id,made,intent,total,lens_total,tier,verdict") and len(text.splitlines()) == 9
    clips = rec.as_clips(rows)
    assert len(clips) == 8 and clips[1]["attributes"]["recipe_hook_type_number"] == 1.0 and clips[1]["attributes"]["recipe_intent_reach"] == 1.0
    assert clips[0]["outcome"]["reach"] == 5000 and "age_days" in clips[0]["attributes"]
    assert learn.target_value(clips[0]["outcome"], "follows") == 8.0


def test_the_record_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.recipe.json").write_text(json.dumps(recipe()))
    tr = tmp_path / "t.json"
    tr.write_text(json.dumps([{"text": w.text, "start": w.start, "end": w.end} for w in words(SPOKEN)]))
    main(["record-add", "a.recipe.json", "--transcript", str(tr), "--judge", json.dumps(JUDGE)])
    out = capsys.readouterr().out
    assert "one-cue-v3" in out and "intent follows" in out and "still needs: not posted" in out
    main(["record-post", "one-cue-v3", "https://www.instagram.com/reel/XyZ789/", "--posted", "2026-11-20T18:00"])
    main(["record-result", "one-cue-v3", "--age", "24h", "--reach", "20000", "--follows", "30", "--skip-rate", "0.4"])
    assert "reach 20000" in capsys.readouterr().out
    main(["records"])
    out = capsys.readouterr().out
    assert "one-cue-v3" in out and "reach 20000 at 24h" in out and "Readings owed" in out
    main(["records", "--due"])
    assert "at 72h" in capsys.readouterr().out
    main(["records", "--csv", "table.csv"])
    assert "result.reach" in (tmp_path / "table.csv").read_text().splitlines()[0]
    capsys.readouterr()
    main(["records", "one-cue-v3", "--json"])
    saved = json.loads(capsys.readouterr().out)
    assert saved["posts"][0]["results"]["24h"]["skip_rate"] == 0.4 and saved["recipe"]["id"] == "one-cue-v3"
    with pytest.raises(EditError, match="no record named"):
        rec.load("nope")

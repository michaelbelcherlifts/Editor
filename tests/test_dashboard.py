import datetime as dt

import pytest

from stylebrain import content, dashboard as dash, ledger, record as rec
from stylebrain.cli import main
from stylebrain.edl import EditError

TODAY = dt.date(2026, 11, 30)        # a Monday


def plan_with(tmp_path, **status):
    plan = content.Plan(tmp_path)
    a = plan.add_idea("Bench cue: feet first", "strength", hook="This cue fixed my bench")
    b = plan.add_idea("Lock picking LV 1", "life", source="trend")
    c = plan.add_idea("His own idea", "strength", source=dash.HIS)
    plan.schedule(a["id"], "2026-12-02")
    plan.schedule(b["id"], "2026-12-09")
    for iid, s in status.items():
        plan.set_idea(iid, status=s)
    plan.save()
    return plan, a, b, c


def reels(n=30, start=dt.date(2026, 1, 1)):
    led = ledger.empty()
    for k in range(n):
        p = ledger.post(led, f"r{k:02d}")
        big = 50 if k == 3 else 1
        p.update(type="reel", posted=(start + dt.timedelta(days=5 * k)).isoformat() + "T10:00", about=f"reel {k}\n#tags",
                 results={"reach": 1000.0 * big + k, "likes": 50.0 * big, "comments": 5.0 * big, "shares": 4.0 * big,
                          "saves": 6.0 * big, "follows": 2.0 * big})
    return led


def test_next_up_lists_what_to_film_edit_and_post(tmp_path):
    plan_with(tmp_path, i2="recorded")
    d = dash.next_up(tmp_path, TODAY)
    assert [i["idea"] for i in d["film"]] == ["i1"]            # i2 is already filmed
    assert [i["idea"] for i in d["edit"]] == ["i2"]
    assert d["post"] == [] and d["read"] == [] and d["repost"] == []


def test_a_finished_video_waits_under_post_and_a_posted_one_owes_readings(tmp_path):
    plan_with(tmp_path)
    row = {"id": "one-cue-v3", "made": "2026-11-20", "intent": "follows", "posts": [], "score": {"tier": "B"}}
    rec.save(row, tmp_path)
    assert [p["idea"] for p in dash.next_up(tmp_path, TODAY)["post"]] == ["one-cue-v3"]
    rec.add_post(row, "https://www.instagram.com/reel/ABC123/", posted="2026-11-28T09:00")
    rec.save(row, tmp_path)
    d = dash.next_up(tmp_path, TODAY)
    assert d["post"] == [] and {r["age"] for r in d["read"]} == {"24h"}
    assert dash.work(tmp_path, TODAY)["videos"][0]["stage"] == "posted"


def test_repost_due_is_old_hits_that_have_rested(tmp_path):
    led = reels()
    due = dash.repost_due(led, TODAY, rest=180)
    assert due and due[0]["id"] == "r03" and due[0]["about"] == "reel 3"
    assert all((TODAY - dt.date.fromisoformat(r["posted"])).days >= 180 for r in due)
    dash.mark_reposted(led, "r03", "2026-11-01")
    assert "r03" not in [r["id"] for r in dash.repost_due(led, TODAY, rest=180)]
    assert "r03" in [r["id"] for r in dash.repost_due(led, dt.date(2027, 6, 1), rest=180)]     # rested again
    with pytest.raises(EditError):
        dash.mark_reposted(led, "nope")


def test_idea_board_puts_his_ideas_first_and_filters(tmp_path):
    plan, *_ = plan_with(tmp_path)
    rows = dash.idea_rows(plan)
    assert rows[0]["id"] == "i3" and rows[0]["his"] and len(rows) == 3
    assert [r["id"] for r in dash.idea_rows(plan, who="claude", pillar="life")] == ["i2"]


def test_adding_an_idea_from_the_page_goes_through_his_rules(tmp_path, monkeypatch):
    plan_with(tmp_path)
    status, body = dash.respond(tmp_path, "POST", "/ideas", {"title": ["Deadlift 300 for reps"], "pillar": ["strength"]}, TODAY)
    assert status == 200 and "Added: Deadlift 300 for reps" in body and "yours · new" in body
    assert len(content.Plan(tmp_path).ideas) == 3                      # the page never writes the plan
    assert [i["title"] for i in dash.inbox(tmp_path)] == ["Deadlift 300 for reps"]
    made = dash.import_inbox(tmp_path)
    assert made[0]["id"] == "i4" and content.Plan(tmp_path).idea("i4")["source"] == dash.HIS
    assert dash.inbox(tmp_path) == [] and dash.import_inbox(tmp_path) == []
    with pytest.raises(EditError, match="pillar"):
        dash.add_idea(tmp_path, "Something", "nope")
    with pytest.raises(EditError):
        dash.add_idea(tmp_path, "  ", "strength")
    rule = {"id": "no-worlds", "rule": "Never frame content around worlds", "who": "michael", "said": "2026-11-29", "scope": ["calendar"],
            "state": "built", "check": {"terms": ["worlds"]}}
    monkeypatch.setattr(dash.kb, "load", lambda *a, **k: [rule])
    with pytest.raises(EditError, match="breaks a rule"):
        dash.add_idea(tmp_path, "My road to worlds", "strength")


def test_every_page_renders_with_nothing_in_the_library(tmp_path):
    for path in ("/", "/ideas", "/work", "/calendar", "/stats", "/viral", "/sounds", "/styles"):
        status, body = dash.respond(tmp_path, "GET", path, today=TODAY)
        assert status == 200 and "<nav>" in body or "Calendar" in body
    assert dash.respond(tmp_path, "GET", "/nope", today=TODAY)[0] == 404
    assert "LIFTING" in dash.respond(tmp_path, "GET", "/", today=TODAY)[1]


def test_stat_sheet_bars(tmp_path):
    sheet = {s["label"]: s for s in dash.stat_sheet()}
    assert sheet["LIFTING"]["share"] == round(760 / 900, 3) and sheet["FPV"]["locked"]
    assert 0 < sheet["RUNNING"]["share"] < 1 and "GOOD" not in sheet["RUNNING"]["level"]


def test_repost_done_command(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    ledger.save(reels(), tmp_path)
    main(["repost-done", "r03", "--date", "2026-11-01"])
    assert ledger.load(tmp_path)["posts"]["r03"]["reposted"] == ["2026-11-01"]
    assert "rests" in capsys.readouterr().out


REPORT = """# Trend report 2026-11-29, session 3
Feed in niche: 9 of 16.

## What's moving
- **GTA framing:** "Real life GTA VI" (https://www.instagram.com/reels/Df8/, 1,338 likes).
- A second thing
  carried over a line.

## Audio
- Pink Floyd "Time" on a run reel.

## Reels noted
| link | creator | views or likes | hook | format | audio | why |
|---|---|---|---|---|---|---|
| https://www.instagram.com/reel/A/ | hybridtg | 217K views | "I can only run a 6:30 mile" | race clip | Pink Floyd, Time | understated brag |
| https://www.instagram.com/reel/B/ | luc | 11.7M views | "If you're gonna invade" | range clip | (not noted) | shareable <b> |
"""


def test_trend_reports_feed_the_viral_and_sounds_pages(tmp_path):
    folder = dash.trends_root(tmp_path)
    folder.mkdir(parents=True)
    (folder / "2026-11-29-s3.md").write_text(REPORT)
    v = dash.viral(tmp_path)
    assert [r["creator"] for r in v["reels"]] == ["luc", "hybridtg"]             # biggest first
    assert v["reports"][0]["date"] == "2026-11-29" and len(v["reports"][0]["parts"][0][1]) == 2
    assert "carried over a line" in v["reports"][0]["parts"][0][1][1]
    s = dash.sounds(tmp_path)
    assert [r["audio"] for r in s["on_reels"]] == ["Pink Floyd, Time"] and s["heard"][0]["notes"]
    body = dash.respond(tmp_path, "GET", "/viral", today=TODAY)[1]
    assert "<b>GTA framing:</b>" in body and "shareable &lt;b&gt;" in body          # report text is escaped
    assert "Pink Floyd" in dash.respond(tmp_path, "GET", "/sounds", today=TODAY)[1]


def test_stats_show_official_numbers_with_our_measures(tmp_path):
    ledger.save(reels(), tmp_path)
    dash.set_account(tmp_path, "instagram", 18000, "2026-11-01")
    dash.set_account(tmp_path, "instagram", 18250, "2026-11-29")
    d = dash.stats(tmp_path, TODAY)
    ig = d["platforms"][0]
    assert ig["name"] == "instagram" and ig["posts"] == 30 and ig["totals"]["reach"] == sum(1000.0 * (50 if k == 3 else 1) + k for k in range(30))
    assert ig["top"][0]["id"] == "r03" and ig["hits"] >= 1 and ig["followers"][-1]["followers"] == 18250
    assert d["platforms"][1]["posts"] == 0
    body = dash.respond(tmp_path, "GET", "/stats", today=TODAY)[1]
    assert "18,250" in body and "+250 since" in body and "No post results imported for Youtube" in body
    with pytest.raises(EditError):
        dash.set_account(tmp_path, "myspace", 1)


def test_sprite_styles_group_stories_and_serve_only_previews(tmp_path):
    scenes = tmp_path / "library" / "ps2"
    scenes.mkdir(parents=True)
    (scenes / "a.json").write_text('{"engine": "overworld", "title": "A", "duration": 34.7, "accent": "#f8d030"}')
    (scenes / "b.json").write_text('{"look": "pocket", "title": "B"}')
    (scenes / "c.json").write_text('{"title": "C"}')
    pics = dash.home(tmp_path) / "previews"
    pics.mkdir(parents=True)
    (pics / "overworld-a.png").write_bytes(b"png")
    (pics / "notes.txt").write_text("no")
    d = dash.styles(tmp_path, repo=tmp_path)
    assert [(s["key"], [x["title"] for x in s["scenes"]]) for s in d["story"]] == [("overworld", ["A"]), ("pocket", ["B"]), ("ps2", ["C"])]
    assert d["story"][0]["previews"] == ["overworld-a.png"] and d["palettes"]
    assert dash.preview(tmp_path, "overworld-a.png") == ("image/png", b"png")
    assert dash.preview(tmp_path, "notes.txt") is None and dash.preview(tmp_path, "../ps2/a.json") is None
    assert "35 s" in dash.respond(tmp_path, "GET", "/styles", today=TODAY)[1]

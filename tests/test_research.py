import datetime as dt

import pytest

from stylebrain import content, research
from stylebrain.cli import main
from stylebrain.edl import EditError

REPORT = """# Burner trend report, 5 Dec 2026, session 2 (15:47 to 16:07 UTC, daily run)

## What's moving
- **December "Day [n]" series are huge right now.** 203K likes.
- Running: a sub 4 miler.

## Ideas
1. A powerlifter's mile
"""
NOW = dt.datetime(2026, 12, 7, 4, 0, tzinfo=dt.timezone.utc)


def test_a_logged_run_is_the_streams_last_run(tmp_path):
    research.log("growth", "GTA stat videos peaking", findings=["394K in 4 days"], videos=["i1"], at="2026-12-06T20:00+00:00", base=tmp_path)
    research.log("growth", "Winter arc is live", at="2026-12-07T02:30+00:00", base=tmp_path)
    s = next(x for x in research.streams(tmp_path, repo=tmp_path, now=NOW) if x["stream"] == "growth")
    assert s["runs"] == 2 and s["last"] == "2026-12-07T02:30+00:00" and s["ago"] == "90 min ago" or s["ago"] == "2 hours ago"
    assert s["latest"][0]["summary"] == "Winter arc is live"
    with pytest.raises(EditError):
        research.log("growth", " ", base=tmp_path)


def test_trend_reports_count_as_runs_of_the_auto_scroller(tmp_path):
    (tmp_path / "library" / "trends").mkdir(parents=True)
    (tmp_path / "library" / "trends" / "2026-12-05-s2.md").write_text(REPORT)
    s = next(x for x in research.streams(tmp_path, repo=tmp_path, now=NOW) if x["stream"] == "burner")
    assert s["last"] == "2026-12-05T16:07+00:00" and s["ago"] == "36 hours ago"
    assert "Day [n]" in s["latest"][0]["summary"] and s["latest"][0]["ideas"] == ["A powerlifter's mile"]
    research.log("burner", "logged by the session itself", report="2026-12-05-s2", at="2026-12-05T16:08+00:00", base=tmp_path)
    assert next(x for x in research.streams(tmp_path, repo=tmp_path, now=NOW) if x["stream"] == "burner")["runs"] == 1     # not counted twice


def test_what_research_says_about_each_video(tmp_path):
    plan = content.Plan(tmp_path)
    own = plan.add_idea("His own idea", "strength", source="michael")
    trend = plan.add_idea("A powerlifter's mile", "run", source="trend")
    plan.set_idea(trend["id"], note="Evidence: sub 4 miler reel, 2.1K likes (5 Dec 2026).")
    soon = plan.add_idea("Advent levels", "life", source="trend")
    plan.set_idea(soon["id"], note="Evidence: Day [n] series, 203K likes.")
    plan.schedule(soon["id"], "2026-12-09")
    plan.save()
    research.log("growth", "Day-count openers beat cold opens", videos=[own["id"]], at="2026-12-06T20:00+00:00", base=tmp_path)
    rows = research.by_video(content.Plan(tmp_path), tmp_path, repo=tmp_path, today=dt.date(2026, 12, 7))
    assert [r["id"] for r in rows] == [soon["id"], own["id"], trend["id"]] or [r["id"] for r in rows] == [soon["id"], trend["id"], own["id"]]
    assert rows[0]["post_on"] == "2026-12-09" and "203K" in rows[0]["note"]
    assert next(r for r in rows if r["id"] == own["id"])["runs"][0]["summary"] == "Day-count openers beat cold opens"
    growth = next(x for x in research.streams(tmp_path, repo=tmp_path) if x["stream"] == "growth")
    assert growth["runs"] == 2          # the logged run, and the day research added ideas


def test_ago_in_words():
    assert research.ago("2026-12-07T03:40+00:00", NOW) == "20 min ago"
    assert research.ago("2026-12-06T16:00+00:00", NOW) == "12 hours ago"
    assert research.ago("2026-12-01T04:00+00:00", NOW) == "6 days ago"
    assert research.ago("2026-12-06", NOW) == "yesterday"


def test_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["research-log", "burner", "38 reels, 33 in niche", "--finding", "Day n series", "--video", "i232", "--report", "2026-12-07-s1"])
    main(["research-runs"])
    out = capsys.readouterr().out
    assert "logged a burner run" in out and "Instagram auto-scroller: last ran" in out and "38 reels" in out


def test_trend_stale_lists_old_trend_ideas_with_their_next_post(tmp_path):
    import datetime as dt
    from stylebrain import plansync
    from stylebrain.content import Plan
    plan = Plan(tmp_path)
    old = plan.add_idea("GTA gym", "humour", source="trend", note="Trend: 394K in 4 days (29 Nov 2026).")
    fresh = plan.add_idea("Glow-up", "strength", source="trend", note="Virlo, 15 Dec 2026: fresh.")
    ever = plan.add_idea("Quiz", "strength", source="trend", note="Nippard quiz 7.6M (13 Nov 2026). Evergreen.")
    own = plan.add_idea("Own idea", "strength", source="own", note="2 Nov 2026")
    month = plan.add_idea("Wrapped", "strength", source="trend", note="Spotify Wrapped lands in Nov 2026.")
    for i in (old, fresh, ever, own, month):
        i["added"] = "2026-11-20"
    plan.schedule(old["id"], "2026-12-20")
    rows = plansync.stale(plan, 14, today=dt.date(2026, 12, 16))
    ids = [r["id"] for r in rows]
    assert old["id"] in ids and month["id"] in ids
    assert fresh["id"] not in ids and ever["id"] not in ids and own["id"] not in ids
    row = next(r for r in rows if r["id"] == old["id"])
    assert row["newest"] == "2026-11-29" and row["age"] == 17 and row["post"] == "2026-12-20"
    assert next(r for r in rows if r["id"] == month["id"])["newest"] == "2026-11-30"
    assert plansync.note_dates("seen 2026-12-07 and 3 Dec 2026") == [dt.date(2026, 12, 3), dt.date(2026, 12, 7)]
    assert "over 14 days old" in plansync.stale_text(plan, 14, today=dt.date(2026, 12, 16))


def test_trend_sources_due_prompt_and_mark(tmp_path):
    import datetime as dt
    import pytest
    from stylebrain import trendsources as ts
    sources = [{"name": "weekly", "url": "https://a.example/", "every": 7, "gives": "w"},
               {"name": "xmas", "url": "https://b.example/", "every": 7, "gives": "x", "season": [12]}]
    state = tmp_path / "read.json"
    today = dt.date(2026, 12, 16)
    assert [r["name"] for r in ts.due(sources, {}, today)] == ["weekly", "xmas"]
    assert [r["name"] for r in ts.due(sources, {}, dt.date(2026, 7, 1))] == ["weekly"]
    ts.mark(["weekly"], sources, today, state)
    dates = ts.read_dates(state)
    assert dates == {"weekly": "2026-12-16"}
    assert [r["name"] for r in ts.due(sources, dates, dt.date(2026, 12, 20))] == ["xmas"]
    assert [r["name"] for r in ts.due(sources, dates, dt.date(2026, 12, 23))] == ["weekly", "xmas"]
    assert "1. https://a.example/" in ts.prompt(ts.due(sources, {}, today))
    with pytest.raises(ValueError):
        ts.mark(["nope"], sources, today, state)
    assert len(ts.load()) >= 5


def test_listicle_plan_reveals_bottom_up_and_feeds_the_countdown(tmp_path):
    import pytest
    from stylebrain import listicle
    from stylebrain.edl import EditError
    items = listicle.parse_items(["Total=760 kg", "Squat", "2-mile=13:25"])
    p = listicle.plan("Every stat ranked", items, secs=2, hook=1.5, last=1.5)
    assert [s["rank"] for s in p["shots"]] == [3, 2, 1]
    assert p["shots"][0]["at"] == 1.5 and p["shots"][-1]["secs"] == 3.0 and p["length"] == 8.5
    g = p["graphic"]
    assert g["template"] == "countdown" and [x["label"] for x in g["params"]["picks"]] == ["2-mile", "Squat", "Total"]
    assert g["params"]["picks"][0]["note"] == "13:25" and "note" not in g["params"]["picks"][1]
    assert not p["warnings"]
    late = listicle.plan("Late", items, hook=7)
    assert any("loop 1" in w for w in late["warnings"])
    tiers = listicle.plan("Tiers", items, tiers="SA")["graphic"]
    assert tiers["template"] == "pixel_tiers" and tiers["params"]["picks"][-1] == ["S", "Total"]
    with pytest.raises(EditError):
        listicle.parse_items(["only one"])
    assert "#1 Total (760 kg)" in listicle.text(p)

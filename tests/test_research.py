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

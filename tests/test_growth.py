"""Growth: fast growers against long-established creators, counted from the creator database."""
import datetime as dt
import json

import pytest

from stylebrain import cli, growth, hookbacktest as hb, universe

TODAY = dt.date(2026, 12, 18)
SD = {"terms": ["day", "ironman", "bench"], "min_share": 0.3, "min_baseline": 100}


@pytest.fixture
def db(tmp_path):
    d = universe.open_db(tmp_path)
    hb.ready(d)
    yield d
    d.close()


def creator(db, n, name, titles, views, *, subs, first, last="2026-12-10", more=False):
    cid = "UC" + f"{n:022d}"
    universe.ingest_channel(db, {"handle": f"@{name}", "channel_id": cid, "title": name, "subs": subs, "tab": "shorts", "more": more,
                                 "items": [{"id": f"{name}{i}", "title": t, "views": v, "pos": i} for i, (t, v) in enumerate(zip(titles, views))]},
                            day=TODAY.isoformat(), sd=SD)
    universe.add_details(db, [{"id": f"{name}{len(titles) - 1}", "published": first}, {"id": f"{name}3", "published": last}, {"id": f"{name}0", "published": last}])
    return f"youtube:{cid}"


def rising(n=30):
    """Newest first: recent videos do 20K, the oldest did 2K."""
    return [20_000] * (n // 2) + [2_000] * (n - n // 2)


def test_a_creator_is_fast_by_a_short_history_with_subscribers_or_by_a_rising_trend(db):
    creator(db, 1, "nirv", [f"Day {i} of Ironman training" for i in range(30)], rising(), subs=400_000, first="2026-01-10")
    creator(db, 2, "oldhand", [f"Bench tip {i}" for i in range(30)], [5000] * 30, subs=900_000, first="2021-03-01", more=True)
    creator(db, 3, "late", [f"Bench {i}" for i in range(30)], rising(), subs=50_000, first="2022-01-01", more=True)
    creator(db, 4, "mid", [f"Bench {i}" for i in range(30)], [3000] * 30, subs=5_000, first="2024-06-01")
    creator(db, 5, "nodate", [f"Bench {i}" for i in range(30)], [3000] * 30, subs=5_000, first="")
    ps = {p["name"]: p for p in growth.profiles(db, TODAY)}
    assert {k: p["group"] for k, p in ps.items()} == {"nirv": "fast", "oldhand": "established", "late": "fast", "mid": "between", "nodate": "unknown"}
    n = ps["nirv"]
    assert n["complete"] and n["months"] == 11.2 and n["trend"] == 10.0 and n["series_share"] == 1.0 and n["subs_per_month"] == 35714 and n["per_week"] == 0.6
    assert not ps["oldhand"]["complete"] and ps["oldhand"]["subs_per_month"] is None and ps["oldhand"]["trend"] == 1.0
    text = growth.profiles_text(list(ps.values()))
    assert "fast (2):" in text and "at least 69.6 months of Shorts" in text and "newest third does 10x the oldest" in text and "no upload date yet" in text


def test_the_dates_a_profile_needs_are_the_oldest_and_the_newest_settled_short(db):
    universe.ingest_channel(db, {"handle": "@a", "channel_id": "UC" + "0" * 22, "title": "A", "tab": "shorts",
                                 "items": [{"id": f"a{i}", "title": f"Bench {i}", "views": 1000, "pos": i} for i in range(12)]}, day=TODAY.isoformat(), sd=SD)
    assert growth.dates_needed(db) == ["a11", "a3"]
    asked = []

    def post(path, body, **kw):
        asked.append(body["videoId"])
        return {"videoDetails": {"lengthSeconds": "40"}, "microformat": {"playerMicroformatRenderer": {"publishDate": "2025-0%d-01" % (1 + len(asked))}}}

    assert growth.dates(db, post=post, pause=0) == 2 and asked == ["a11", "a3"] and growth.dates_needed(db) == []
    assert growth.profiles(db, TODAY)[0]["first_short"] == "2025-02-01"


def test_the_comparison_is_the_median_creator_of_each_group_with_the_counts(db):
    f1 = creator(db, 1, "nirv", [f"Day {i} of Ironman training" for i in range(30)], rising(), subs=400_000, first="2026-01-10")
    f2 = creator(db, 2, "miles", [f"Day {i} until my Ironman" for i in range(30)], rising(), subs=200_000, first="2025-11-10")
    e1 = creator(db, 3, "oldhand", [f"Bench tip {i}" for i in range(30)], [5000] * 29 + [90_000], subs=900_000, first="2021-03-01", more=True)
    for vid, traits in (("nirv0", {"a number said or shown": True}), ("miles1", {"a number said or shown": True, "hook type: countdown": True})):
        db.execute("INSERT INTO hooks VALUES (?, ?, '{}', 'head', '2026-12-18')", (f"youtube:{vid}", json.dumps(traits)))
    db.execute("INSERT INTO hooks VALUES ('youtube:oldhand29', ?, '{}', 'head', '2026-12-18')", (json.dumps({"a number said or shown": False}),))
    db.execute("UPDATE videos SET x=9 WHERE id IN ('nirv0', 'miles1')")
    db.commit()
    cmp = growth.compare(db, growth.profiles(db, TODAY))
    assert cmp["creators"] == {"fast": 2, "established": 1} and cmp["hooks"] == {"fast": 2, "established": 1}
    series = next(m for m in cmp["metrics"] if m["metric"].startswith("share of titles"))
    assert series["fast"] == 1.0 and series["established"] == 0.0 and series["fast_n"] == 2
    num = next(t for t in cmp["traits"] if t["trait"] == "a number said or shown")
    assert (num["fast"], num["fast_n"], num["established"], num["established_n"]) == (2, 2, 0, 1)
    text = growth.compare_text(cmp)
    assert "2 fast-growing creators against 1 long-established" in text and "share of titles in a numbered series" in text and "fast 100% (2 of 2)   established   0% (0 of 1)" in text
    assert "both groups are needed" in growth.compare_text(growth.compare(db, [p for p in growth.profiles(db, TODAY) if p["group"] == "fast"]))
    assert {f1, f2, e1} == {p["key"] for p in growth.profiles(db, TODAY)}


def test_a_card_lists_the_series_the_outliers_with_their_hooks_and_the_winning_title_words(db, tmp_path, monkeypatch, capsys):
    titles = [f"Day {i} of Ironman training" for i in range(20)] + ["I raced a pro for $100", "I raced my coach", "I raced a pro again"] + [f"What I eat {i}" for i in range(7)]
    views = [2000] * 20 + [60_000, 2000, 30_000] + [2000] * 7
    creator(db, 1, "nirv", titles, views, subs=400_000, first="2026-01-10")
    db.execute("INSERT INTO hooks VALUES ('youtube:nirv20', '{}', ?, 'head', '2026-12-18')", (json.dumps({"hook_said": "I bet a pro 100 dollars", "hook_shown": ["ME VS PRO"]}),))
    db.commit()
    assert growth.template("Day 12 of Ironman training #ironman") == "day N of ironman training"
    cd = growth.card(db, "nirv", TODAY)
    assert [(s["template"], s["videos"]) for s in cd["series"]] == [("day N of ironman training", 20), ("what i eat N", 7)]
    assert cd["outliers"][0]["x"] == 30.0 and cd["outliers"][0]["said"] == "I bet a pro 100 dollars" and cd["outliers"][0]["url"].endswith("/shorts/nirv20")
    assert "raced" in cd["terms"][0]["phrase"] and cd["terms"][0]["outliers"] == 2
    text = growth.card_text(cd)
    assert "nirv (@nirv): fast." in text and "20 videos, usual 1x" in text and 'hook said: "I bet a pro 100 dollars"  shown: ME VS PRO' in text
    with pytest.raises(universe.EditError):
        growth.card(db, "@nobody")
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path))
    cli.main(["growth"])
    cli.main(["creator-card", "@nirv"])
    out = capsys.readouterr().out
    assert "fast (1):" in out and "both groups are needed" in out and "Series (titles that repeat" in out


def test_a_scan_that_reaches_the_end_marks_the_channel_complete_and_a_refresh_does_not_undo_it(db):
    ch = {"handle": "@a", "channel_id": "UC" + "0" * 22, "title": "A", "tab": "shorts", "items": [{"id": f"a{i}", "title": f"Bench {i}", "views": 1000, "pos": i} for i in range(12)]}
    universe.ingest_channel(db, {**ch, "more": False}, day="2026-12-17", sd=SD)
    universe.ingest_channel(db, {**ch, "more": True}, day="2026-12-18", sd=SD, deep=False)
    assert universe.find_creator(db, "youtube", "@a")["complete"] == 1
    universe.ingest_channel(db, {**ch, "handle": "@b", "channel_id": "UC" + "1" * 22, "more": True}, day="2026-12-18", sd=SD)
    assert universe.find_creator(db, "youtube", "@b")["complete"] == 0

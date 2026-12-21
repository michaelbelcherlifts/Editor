"""The idea view and the idea virality read: what an idea is, reels like it, hooks the test backs, and a
number only where the data stands behind one. No shots, no hook line, no script."""
import datetime as dt
import random

import pytest

from stylebrain import content, dashboard as dash, ideascore, ideaview, universe

TODAY = dt.date(2026, 12, 21)


def fill(where, creators=10, each=60, seed=3):
    """Ten creators whose 'cheat day' videos beat their usual far more often than their 'leg day' ones."""
    db = universe.open_db(where)
    rng = random.Random(seed)
    for c in range(creators):
        key = f"youtube:@c{c}"
        db.execute("INSERT INTO creators (key, platform, handle, name, status) VALUES (?,?,?,?,?)", (key, "youtube", f"@c{c}", f"Creator {c}", "watched"))
        for n in range(each):
            kind = n % 3
            title = ("Eating a cheat day with strangers", "Leg day routine explained", "Morning walk thoughts")[kind] + f" part {rng.randint(1, 9)}"
            hit = rng.random() < (0.6, 0.05, 0.2)[kind]
            x = rng.uniform(3.5, 20) if hit else rng.uniform(0.4, 1.5)
            db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, baseline, x, first_seen) VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (f"youtube:v{c}_{n}", "youtube", f"v{c}_{n}", key, "short", title, x * 1000, 1000, x, "2026-12-01"))
    db.commit()
    db.close()


@pytest.fixture
def base(tmp_path, monkeypatch):
    where = tmp_path / "outliers"
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(where))
    where.mkdir()
    fill(where)
    plan = content.Plan(tmp_path)
    a = plan.add_idea("Cheat day with strangers at the gym", "life", hook="A line he never asked for")
    plan.set_idea(a["id"], shots=["wide shot", "close shot"], note="BOX: x. PREMISE: He eats a cheat day with strangers he meets lifting. LOOP 1: scripted.",
                  hook_type="test", topic="cheat day")
    b = plan.add_idea("Leg day routine", "strength")
    c = plan.add_idea("Quantum chess opening", "life")
    plan.schedule(a["id"], "2026-12-23")
    plan.schedule(b["id"], "2026-12-24")
    plan.save()
    return tmp_path


def test_the_model_learns_inside_creators_and_is_tested_on_unseen_ones(base):
    db = ideascore.inspiration._db(ideascore.outliers.root(base))
    m = ideascore.train(db, TODAY)
    db.close()
    assert m["videos"] == 600 and m["creators"] == 10 and m["weights"]["cheat"] > 0.5 and m["weights"]["leg"] < -0.5
    assert m["test"]["auc"] > 0.7 and ideascore.skilled(m) and len(m["test"]["bands"]) == 5
    assert m["test"]["bands"][-1]["rate"] > m["test"]["bands"][0]["rate"]
    ideascore.save(base, m)
    up, down = ideascore.score(m, "cheat day with strangers"), ideascore.score(m, "leg day routine")
    assert up["state"] == down["state"] == "scored" and up["times"] > 1 > down["times"]
    assert ideascore.score(m, "quantum chess opening")["state"] == "no known words"          # nothing like it: no number, not a guess
    assert ideascore.score(None, "cheat day")["state"] == "no model"
    weak = {**m, "test": {**m["test"], "auc": 0.51}}
    assert ideascore.score(weak, "cheat day")["state"] == "no skill" and ideascore.score(weak, "cheat day")["times"] is None
    assert "enough to act on" in ideascore.model_text(m) and "no number" in ideascore.model_text(weak)


def test_an_idea_is_backtested_on_the_closest_videos_hits_and_flops_alike(base):
    data = ideascore.videos(base)
    up, down = ideascore.backtest(data, "cheat day with strangers"), ideascore.backtest(data, "leg day routine explained")
    assert up["state"] == "tested" and up["videos"] == ideascore.NEAR and up["times"] > 1.5 and up["low"] > 1 and up["creators"] >= 1
    assert down["times"] < 0.6 and down["high"] < 1 and len(up["top"]) == 3 and up["top"][0]["url"].startswith("https://")
    none = ideascore.backtest(data, "quantum chess opening")
    assert none["state"] == "too few" and none["times"] is None
    plan = content.Plan(base)
    r = ideascore.read(base, plan.idea("i1"), data)
    assert r["verdict"]["from"] == "backtest" and r["verdict"]["lean"] == "above"
    assert ideascore.read(base, plan.idea("i3"), data)["verdict"]["text"] == "no model yet"
    board = ideascore.board(base, ["i1", "i2"])
    assert set(board) == {"i1", "i2"} and board["i2"]["lean"] == "below"
    assert "backtest:" in ideascore.read_text(plan.idea("i1"), r)


def test_the_idea_is_its_title_premise_and_topic_never_the_script(base):
    idea = content.Plan(base).idea("i1")
    assert ideaview.premise(idea) == "He eats a cheat day with strangers he meets lifting."
    assert "line he never asked" not in ideascore.idea_text(idea) and "scripted" not in ideascore.idea_text(idea)
    v = ideaview.view(base, "i1", TODAY)
    assert v["idea"]["premise"].startswith("He eats") and v["virality"]["verdict"]["times"] > 1
    assert v["similar"] and all("cheat" in r["title"].lower() for r in v["similar"]) and all(r["x"] >= 3 for r in v["similar"])
    assert max(sum(1 for r in v["similar"] if r["channel"] == c) for c in {r["channel"] for r in v["similar"]}) <= 2
    assert v["rules"] == {"clear": [], "leans": [], "flat": [], "videos": 0, "creators": 0}      # no hooks studied here: nothing is claimed
    with pytest.raises(content.EditError):
        ideaview.view(base, "i99", TODAY)
    assert "Similar reels" in ideaview.text(v)


def test_rules_come_only_from_the_backtest_and_say_what_stands_behind_them():
    row = lambda trait, odds, low, high, solid=True: {"trait": trait, "odds": odds, "low": low, "high": high, "solid": solid,      # noqa: E731
                                                      "clear": solid and (low > 1 or high < 1), "outliers_with": 60, "ordinary_with": 90, "creators": 30,
                                                      "outliers": 260, "ordinary": 262}
    bt = {"videos": 522, "creators": 39, "traits": [row("no cut in the first 3 s", 0.57, 0.42, 0.77), row("first cut by 1.5 s", 1.02, 0.8, 1.3),
                                                    row("a number said or shown", 1.23, 0.9, 1.7), row("says you", 1.0, 0.8, 1.2),
                                                    row("hook type: test", 1.89, 0.8, 4.1, solid=False)]}
    r = ideaview.rules(bt)
    assert [x["do"] for x in r["clear"]] == ["Cut inside the first 3 seconds"] and "1.8x the odds of an outlier without it" in r["clear"][0]["basis"]
    assert "150 of 522 hooks" in r["clear"][0]["basis"] and [x["do"] for x in r["leans"]] == ["Put a number in the first 3 seconds"]
    assert r["flat"] == ["first cut by 1.5 s", "says you"]                                # thin traits are not shown as rules at all
    assert ideaview.rules(None)["clear"] == []


def test_the_calendar_wears_the_dashboard_look_and_a_post_opens_its_idea(base):
    status, html = dash.respond(base, "GET", "/calendar", today=TODAY)
    assert status == 200 and "STAT MAXING" in html and 'class="cal"' in html and '/idea?id=i1' in html and ">viral " in html
    assert "A line he never asked for" not in html and "wide shot" not in html
    status, html = dash.respond(base, "GET", "/idea?id=i1", today=TODAY)
    assert status == 200 and "What it is" in html and "He eats a cheat day" in html and "Virality of the idea" in html and "Backtest:" in html
    assert "Reels like this that worked" in html and "youtube.com/shorts/" in html and "What the hook test backs" in html
    for scripted in ("A line he never asked for", "wide shot", "LOOP 1", "scripted"):
        assert scripted not in html
    assert dash.respond(base, "GET", "/idea?id=i99", today=TODAY)[0] == 404
    home = dash.respond(base, "GET", "/", today=TODAY)[1]
    assert '/idea?id=i1' in home and "A line he never asked for" not in home


def test_fields_the_calendar_wrote_on_an_idea_come_first(base):
    plan = content.Plan(base)
    plan.idea("i3").update(what="He plays a chess opening between sets.",
                  similar=[{"title": "Chess between sets", "channel": "Someone", "views": 900000, "x": 7.5, "url": "https://www.youtube.com/shorts/zzz", "published": "2026-11-01"}],
                  backtest={"videos": 40, "creators": 9, "outliers": 14, "rate": 0.35, "base": 0.2, "lift": 1.75, "median_x": 1.4, "solid": True,
                            "reading": "14 of 40 videos of this kind beat their creator's usual, 1.75x the usual rate."},
                  hooks=[{"text": "Open on the board, not the bar", "type": "test", "odds": 1.4, "basis": "60 of 522 hooks"}])
    plan.schedule("i3", "2026-12-25")
    plan.save()
    v = ideaview.view(base, "i3", TODAY)
    assert v["idea"]["premise"] == "He plays a chess opening between sets." and v["similar"][0]["url"].endswith("/zzz")
    assert v["virality"]["verdict"] == {"times": 1.75, "lean": "above", "from": "backtest", "text": "1.75x"} and v["options"][0]["odds"] == 1.4
    assert ideascore.board(base, ["i3"])["i3"]["text"] == "1.75x"
    html = dash.respond(base, "GET", "/idea?id=i3", today=TODAY)[1]
    assert "14 of 40 videos of this kind" in html and "Possible hooks" in html and "Open on the board" in html and "shorts/zzz" in html

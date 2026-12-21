import datetime as dt

from stylebrain import ideatest, universe


def make_db(tmp_path):
    db = universe.open_db(tmp_path)
    n = 0
    for c in range(6):
        db.execute("INSERT INTO creators (key, platform, handle, name, status) VALUES (?, 'youtube', ?, ?, 'watched')", (f"c{c}", f"h{c}", f"Creator {c}"))
        for j in range(10):
            n += 1
            eating = j < 3
            x = 5.0 if (eating and j < 2) else (4.0 if j == 9 and c == 0 else 1.0)
            title = f"full day of eating number {n}" if eating else f"leg day vlog {n}"
            db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, x) VALUES (?, 'youtube', ?, ?, 'short', ?, ?, ?)",
                       (f"v{n}", f"id{n}", f"c{c}", title, 1000 * x, x))
            universe._set_words(db, f"v{n}", "title", title)
    db.execute("INSERT INTO creators (key, platform, handle, name, status) VALUES ('off', 'youtube', 'off', 'Movie facts', 'off-niche')")
    db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, x) VALUES ('voff', 'youtube', 'idoff', 'off', 'short', 'full day of eating in the movie', 9e6, 90.0)")
    universe._set_words(db, "voff", "title", "full day of eating in the movie")
    universe._set_words(db, "v60", "said", "this was my full day of eating")       # said, not in the title: not counted
    db.commit()
    return db


def test_an_idea_is_read_against_past_videos_of_its_kind(tmp_path):
    db = make_db(tmp_path)
    bt = ideatest.backtest(db, ["full day of eating"], today=dt.date(2026, 12, 21))
    assert bt["videos"] == 18 and bt["creators"] == 6 and bt["outliers"] == 12 and bt["solid"]
    assert bt["base"] == round(13 / 60, 3) and bt["lift"] == round((12 / 18) / (13 / 60), 2)
    assert len(bt["similar"]) == ideatest.SIMILAR and bt["similar"][0]["x"] == 5.0 and bt["similar"][0]["url"].startswith("https://")
    assert "solid" in ideatest.reading(bt) and "12 of 18" in ideatest.reading(bt)
    assert all(s["channel"] != "Movie facts" for s in bt["similar"])                 # off-niche channels are not evidence
    assert ideatest.backtest(db, ["day full eating"])["videos"] == 0                # a phrase, not loose words


def test_thin_and_untested_are_said_plainly(tmp_path):
    db = make_db(tmp_path)
    thin = ideatest.backtest(db, ["number 1"])
    assert not thin["solid"] and "thin" in ideatest.reading(thin)
    none = ideatest.backtest(db, ["underwater chess"])
    assert none["videos"] == 0 and none["lift"] is None and "untested" in ideatest.reading(none)


def test_apply_writes_what_the_idea_view_reads(tmp_path):
    db = make_db(tmp_path)
    idea = ideatest.apply({"id": "i1", "title": "t"}, ideatest.backtest(db, ["full day of eating", "leg day"]))
    assert idea["like"] == ["full day of eating", "leg day"] and idea["similar"] and idea["backtest"]["reading"]
    assert idea["backtest"]["videos"] == 60

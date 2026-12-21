"""The inspiration feed: viral niche reels with their numbers and what is said when; the read of the story is his."""
import datetime as dt
import json

import pytest

from stylebrain import dashboard as dash, inspiration, outliers, universe
from stylebrain.edl import EditError

TODAY = dt.date(2026, 12, 21)


@pytest.fixture
def base(tmp_path, monkeypatch):
    where = tmp_path / "outliers"
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(where))
    (where / "study").mkdir(parents=True)
    segs = [{"start": 0.1, "end": 1.3, "text": "How many pull-ups can you do?"}, {"start": 3.6, "end": 5.5, "text": "I'll give you $100."},
            {"start": 9.0, "end": 12.0, "text": "He starts strong."}, {"start": 21.0, "end": 23.5, "text": "Five. Pay the man."}]
    (where / "study" / "aaa.words.json").write_text(json.dumps(segs))
    auto = {"seconds": 24.0, "hook_said": "How many pull-ups can you do?", "opening": "How many pull-ups can you do? I'll give you $100.", "hook_shown": ["5 PULL-UPS = $100"],
            "hook_types": ["how-many", "test"], "format": "challenge with a stake", "first_cut_at": 1.3, "cuts_per_10s": 4.2, "words_per_min": 170, "talk_share": 0.74,
            "first_word_at": 0.1, "stake_at": 3.6, "captions_burned_in": True, "title_on_screen": False}
    data = {"videos": {
        "youtube:aaa": {"platform": "youtube", "id": "aaa", "handle": "@mek", "channel": "Mekluvin", "title": "Testing if Gymbros Lie", "kind": "short",
                        "url": "https://www.youtube.com/shorts/aaa", "published": "2026-11-11", "seconds": 24, "views": 5200000.0, "baseline": 228000.0, "x": 22.8,
                        "history": [["2026-12-06", 4000000.0], ["2026-12-16", 5200000.0]], "auto": auto, "study": {"words": "/Users/someone/else/aaa.words.json", "map": None}},
        "youtube:bbb": {"platform": "youtube", "id": "bbb", "handle": "@solid", "channel": "Solid Heaston", "title": "Weighted vest log", "kind": "short",
                        "url": "https://www.youtube.com/shorts/bbb", "published": "2026-12-11", "seconds": 163, "views": 3400000.0, "baseline": 136000.0, "x": 25.0},
        "youtube:ccc": {"platform": "youtube", "id": "ccc", "handle": "@solid", "channel": "Solid Heaston", "title": "An ordinary day", "kind": "short",
                        "url": "https://www.youtube.com/shorts/ccc", "published": "2026-12-01", "seconds": 30, "views": 150000.0, "baseline": 136000.0, "x": 1.1}},
        "channels": {}, "breakdowns": {}}
    outliers.save(where, data)
    return tmp_path


def test_the_feed_is_the_reels_that_beat_their_creators_usual(base):
    d = inspiration.feed(base, today=TODAY)
    assert [r["id"] for r in d["rows"]] == ["bbb", "aaa"] and d["counts"] == {"all": 2, "saved": 0, "studied": 1}       # the ordinary one is not inspiration
    a = d["rows"][1]
    assert a["age"] == 40 and a["pace"] == 120000 and a["format"] == "challenge with a stake" and a["studied"]
    assert d["rows"][0]["pace"] == 340000 and not d["rows"][0]["studied"]                                             # one reading: views over its life
    assert d["formats"] == [("challenge with a stake", 1)] and dict(d["hooks"]) == {"how-many": 1, "test": 1}
    assert [r["id"] for r in inspiration.feed(base, sort="views", today=TODAY)["rows"]] == ["aaa", "bbb"]
    assert [r["id"] for r in inspiration.feed(base, sort="new", today=TODAY)["rows"]] == ["bbb", "aaa"]
    for kw, want in (({"length": "20 to 40 s"}, ["aaa"]), ({"days": 30}, ["bbb"]), ({"hook": "test"}, ["aaa"]), ({"studied": True}, ["aaa"]),
                     ({"q": "pay the man"}, []), ({"q": "vest solid"}, ["bbb"]), ({"creator": "Mekluvin"}, ["aaa"]), ({"fmt": "challenge with a stake"}, ["aaa"])):
        assert [r["id"] for r in inspiration.feed(base, today=TODAY, **kw)["rows"]] == want, kw


def test_what_is_said_is_laid_out_by_the_clock_only(base):
    a = inspiration.find(base, "aaa")
    sk = a["skeleton"]                                           # the words file is found by name though its path is another computer's
    assert [(b["beat"], b["from"], b["to"], len(b["lines"])) for b in sk] == [("Hook", 0.0, 3.0, 1), ("First loop", 3.0, 6.0, 1), ("Middle", 6.0, 19.0, 1), ("Ending", 19.0, 24.0, 1)]
    assert sk[0]["lines"][0] == {"at": 0.1, "text": "How many pull-ups can you do?"}
    assert inspiration.skeleton([], 20) == [] and inspiration.find(base, "youtube:bbb")["skeleton"] == []
    facts = dict(inspiration.facts(a))
    assert facts["Views"] == "5.2M" and facts["First cut"] == "1.3 s" and facts["Stake named at"] == "3.6 s" and facts["Burned in"] == "captions"
    assert "First cut" not in dict(inspiration.facts(inspiration.find(base, "bbb")))                                  # nothing is guessed for an unstudied reel
    with pytest.raises(EditError):
        inspiration.find(base, "nope")


def test_his_saves_and_notes_are_kept_with_the_reel(base):
    inspiration.save(base, "youtube:aaa", today=TODAY)
    inspiration.note(base, "youtube:aaa", "  Bet first, proof last. The stake is the hook.  ", today=TODAY)
    assert inspiration.saves(base) == {"youtube:aaa": {"saved": "2026-12-21", "note": "Bet first, proof last. The stake is the hook.", "noted": "2026-12-21"}}
    d = inspiration.feed(base, saved=True, today=TODAY)
    assert [r["id"] for r in d["rows"]] == ["aaa"] and d["counts"]["saved"] == 1
    assert [r["id"] for r in inspiration.feed(base, q="stake is the hook", today=TODAY)["rows"]] == ["aaa"]           # his notes are searched too
    assert "HIS NOTE: Bet first" in inspiration.text(d["rows"])
    inspiration.save(base, "youtube:aaa", on=False)
    assert inspiration.saves(base)["youtube:aaa"] == {"note": "Bet first, proof last. The stake is the hook.", "noted": "2026-12-21"}   # the note outlives the save
    inspiration.note(base, "youtube:aaa", "")
    assert inspiration.saves(base) == {}
    from stylebrain import dashdata
    inspiration.save(base, "youtube:bbb", today=TODAY)
    assert "library/dashboard/inspiration.json" in dashdata.carried(base)                                             # so it never lives on one computer only


def test_the_creator_database_adds_watched_creators_reels_and_studies(base):
    where = outliers.root(base)
    db = universe.open_db(where)
    universe.from_store(db, outliers.load(where), today=TODAY)
    universe.add_creator(db, "youtube", "@cook", name="A cook", source="search", status="off-niche")
    c = universe.find_creator(db, "youtube", "@cook")
    db.execute("INSERT INTO videos (key, platform, id, creator, kind, title, views, baseline, x, first_seen, last_seen) VALUES "
               "('youtube:zzz', 'youtube', 'zzz', ?, 'short', 'Pasta', 9000000, 1000, 9000, '2026-12-01', '2026-12-01')", (c["key"],))
    db.execute("CREATE TABLE IF NOT EXISTS hooks (video TEXT PRIMARY KEY, traits TEXT, auto TEXT, source TEXT, at TEXT)")
    db.execute("INSERT INTO hooks VALUES ('youtube:aaa', ?, '{}', 'head', '2026-12-18')", (json.dumps({"a number": True, "no cut in the first 3 s": False}),))
    db.commit()
    db.close()
    outliers.save(where, {"videos": {}, "channels": {}, "breakdowns": {}})          # the store emptied: the database alone feeds the page
    d = inspiration.feed(base, today=TODAY)
    assert [r["id"] for r in d["rows"]] == ["bbb", "aaa"]                           # the off-niche creator's hit is not in his feed
    a = d["rows"][1]
    assert a["traits"] == ["a number"] and a["studied"] and a["channel"] == "Mekluvin" and "pull-ups" in a["said"] and len(a["skeleton"]) == 4


def test_the_page_scrolls_reels_with_numbers_and_takes_his_note(base):
    code, body = dash.respond(base, "GET", "/inspiration", today=TODAY)
    assert code == 200 and body.count('class="reel"') == 2 and 'class="feed"' in body and "scroll-snap-type" in body
    for words in ("22.8x", "Testing if Gymbros Lie", "youtube.com/embed/aaa", "What is said, by the clock", "First loop", "I&#x27;ll give you $100.",
                  "5 PULL-UPS = $100", "Your read of its structure", "Not studied yet"):
        assert words in body, words
    assert dash.PAGES[-1] == ("/inspiration", "Inspiration") and "/inspiration" in dash.MASCOTS
    form = {"token": [dash.TOKEN], "key": ["youtube:aaa"], "do": ["note"], "note": ["Stake by 4 s, payoff held to the last line"]}
    code, body = dash.respond(base, "POST", "/inspiration?studied=1", form, today=TODAY)
    assert code == 200 and "Note kept with the reel." in body and "Stake by 4 s, payoff held to the last line</textarea>" in body and body.count('class="reel"') == 1
    assert 'data-at="r-youtube-aaa"' in body                                         # the page comes back at the reel he was on
    dash.respond(base, "POST", "/inspiration", {"token": [dash.TOKEN], "key": ["youtube:bbb"], "do": ["save"]}, today=TODAY)
    assert inspiration.saves(base)["youtube:bbb"] == {"saved": "2026-12-21"}
    assert dash.respond(base, "POST", "/inspiration", {"token": ["wrong"], "key": ["youtube:bbb"], "do": ["unsave"]}, today=TODAY)[0] == 403
    assert "saved" in inspiration.saves(base)["youtube:bbb"]


def test_an_empty_feed_says_how_it_fills(tmp_path, monkeypatch):
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path / "none"))
    assert "No reels on this computer yet" in dash.respond(tmp_path, "GET", "/inspiration", today=TODAY)[1]
    assert inspiration.text([]).startswith("No reels in the feed")

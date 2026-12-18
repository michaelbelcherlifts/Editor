"""Creators: the outlier scripts at the size of every creator. YouTube is a stand-in here (the same JSON shapes
`test_outliers.py` uses), so the database, the crawl's budget and resume, discovery, the niche judge, the
shortlist and the counts are all tested with no network and no model."""
import datetime as dt
import json
import urllib.error

import pytest

from stylebrain import cli, machine, outliers
from stylebrain import universe as creators
from stylebrain.edl import EditError

TODAY = dt.date(2026, 12, 16)
SEEDS = {"queries": ["powerlifting shorts", "gym bet"], "hashtags": ["powerlifting"], "terms": ["bench", "squat", "deadlift", "gym", "#powerlifting"],
         "min_share": 0.3, "min_baseline": 1000}


def cid(n: int) -> str:
    return "UC" + f"{n:022d}"


def _short(vid, title, views):
    return {"shortsLockupViewModel": {"entityId": f"shorts-shelf-item-{vid}", "onTap": {"innertubeCommand": {"reelWatchEndpoint": {"videoId": vid}}},
                                      "overlayMetadata": {"primaryText": {"content": title}, "secondaryText": {"content": f"{views} views"}}}}


class Tube:
    """A stand-in for YouTube's page API: channels by handle or id, each a list of (id, title, views), newest first."""

    def __init__(self, channels: dict, search: dict | None = None):
        self.channels, self.results, self.calls, self.refuse = channels, search or {}, [], False

    def post(self, path, body, **kw):
        self.calls.append((path, body))
        if self.refuse:
            raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
        if path == "navigation/resolve_url":
            ref = body["url"].split("youtube.com/")[1].rsplit("/", 1)[0]
            if ref.startswith("hashtag"):
                return {"endpoint": {"browseEndpoint": {"browseId": "FEhashtag", "params": body["url"].rsplit("/", 1)[1]}}}
            for c in self.channels.values():
                if ref in (c["handle"], f"channel/{c['id']}"):
                    return {"endpoint": {"browseEndpoint": {"browseId": c["id"], "params": "shorts"}}}
            return {}
        if path == "browse" and body.get("browseId") == "FEhashtag":
            return self.results.get("#" + body["params"], {})
        if path == "browse":
            c = next(c for c in self.channels.values() if c["id"] == body["browseId"])
            return {"metadata": {"channelMetadataRenderer": {"title": c["name"], "vanityChannelUrl": f"http://www.youtube.com/{c['handle']}"}},
                    "contents": [_short(*v) for v in c["videos"]]}
        if path == "search":
            return self.results.get(body["query"], {})
        if path == "next":
            return self.results.get("next:" + body["videoId"], {})
        if path == "player":
            for c in self.channels.values():
                if any(v[0] == body["videoId"] for v in c["videos"]):
                    return {"videoDetails": {"channelId": c["id"], "author": c["name"], "viewCount": "5", "lengthSeconds": "30"},
                            "microformat": {"playerMicroformatRenderer": {"publishDate": "2026-12-10"}}}
            return {}
        raise AssertionError(path)


def chan(n, handle, name, titles, views=None, big=None):
    views = views or [1000 + 10 * i for i in range(len(titles))]
    vids = [(f"{handle[1:]}{i}", t, (big or {}).get(i, views[i])) for i, t in enumerate(titles)]
    return {"id": cid(n), "handle": handle, "name": name, "videos": vids}


LIFT = [f"Bench day {i} #powerlifting" for i in range(12)]
GAME = [f"Minecraft bedwars clip {i}" for i in range(12)]


@pytest.fixture
def db(tmp_path):
    d = creators.open_db(tmp_path)
    yield d
    d.close()


def crawl(db, tube, **kw):
    return creators.crawl(db, SEEDS, today=kw.pop("today", TODAY), post=tube.post, pause=0, say=lambda *_: None, **kw)


def test_his_watch_list_goes_in_pinned_and_a_second_seeding_adds_nothing(db):
    rows = [{"platform": "youtube", "handle": "@lifter", "name": "Lifter", "niche": "gym"}]
    assert creators.seed_watchlist(db, rows, TODAY) == 1 and creators.seed_watchlist(db, rows, TODAY) == 0
    c = creators.find_creator(db, "youtube", "@Lifter")
    assert c["pinned"] and c["status"] == "watched" and [creators.scan_ref(r) for r in creators.due(db, TODAY)] == ["@lifter"]


def test_a_crawl_scores_every_video_against_its_creators_usual_and_schedules_the_next_scan(db):
    tube = Tube({"a": chan(1, "@lifter", "Lifter", LIFT, big={1: 40_000}), "b": chan(2, "@quiet", "Quiet", LIFT)})
    creators.seed_watchlist(db, [{"platform": "youtube", "handle": "@lifter"}], TODAY)
    creators.add_creator(db, "youtube", "@quiet", today=TODAY)
    rep = crawl(db, tube)
    assert rep["channels"] == 2 and rep["videos"] == 24 and rep["new"] == 24 and rep["left"] == 0 and rep["dated"] == 1
    v = db.execute("SELECT * FROM videos WHERE id='lifter1'").fetchone()
    assert v["x"] == pytest.approx(40_000 / v["baseline"], abs=0.06) and v["x"] > 30 and v["published"] == "2026-12-10"
    quiet = creators.find_creator(db, "youtube", "@quiet")
    assert quiet["status"] == "watched" and quiet["share"] == 1.0 and quiet["channel_id"] == cid(2)
    assert quiet["next_due"] == "2026-12-19"                       # posting, no outlier: every 3 days
    assert creators.find_creator(db, "youtube", "@lifter")["next_due"] == "2026-12-17"      # his own list: daily
    assert creators.due(db, TODAY) == [] and len(creators.due(db, TODAY + dt.timedelta(days=1))) == 1


def test_a_candidate_is_judged_by_its_titles_and_its_size_with_no_model(db):
    tube = Tube({"g": chan(1, "@gamer", "Gamer", GAME), "s": chan(2, "@tiny", "Tiny", LIFT, views=[50] * 12), "n": chan(3, "@new", "New", LIFT[:4])})
    for h in ("@gamer", "@tiny", "@new"):
        creators.add_creator(db, "youtube", h, today=TODAY)
    rep = crawl(db, tube)
    got = {r["handle"]: r["status"] for r in db.execute("SELECT * FROM creators")}
    assert got == {"@gamer": "off-niche", "@tiny": "small", "@new": "small"} and rep["off-niche"] == 1 and rep["small"] == 2
    assert creators.due(db, TODAY + dt.timedelta(days=29)) == []
    again = {r["handle"] for r in creators.due(db, TODAY + dt.timedelta(days=30))}
    assert again == {"@tiny", "@new"}                       # small ones are judged again in a month; far off-niche never
    tube.channels["n"] = chan(3, "@new", "New", LIFT)       # by then it has posted enough to have a usual
    crawl(db, tube, today=TODAY + dt.timedelta(days=30))
    assert creators.find_creator(db, "youtube", "@new")["status"] == "watched"


def test_a_near_miss_is_judged_again_and_a_candidate_is_read_deep_only_once_kept(db):
    near = [f"Bench {i}" for i in range(3)] + [f"vlog {i}" for i in range(9)]             # 25% on-niche against the 30% bar
    tube = Tube({"a": chan(1, "@near", "Near", near), "b": chan(2, "@keep", "Keep", LIFT)})
    creators.add_creator(db, "youtube", "@near", today=TODAY)
    creators.add_creator(db, "youtube", "@keep", today=TODAY)
    crawl(db, tube, details=0)
    n, k = creators.find_creator(db, "youtube", "@near"), creators.find_creator(db, "youtube", "@keep")
    assert n["status"] == "off-niche" and n["share"] == 0.25 and n["next_due"] == "2027-01-15"
    assert k["status"] == "watched" and not k["backfilled"]             # judged on a short scan
    crawl(db, tube, today=TODAY + dt.timedelta(days=3), details=0)
    assert creators.find_creator(db, "youtube", "@keep")["backfilled"]  # kept: its next scan reads the back catalogue


def test_candidates_found_beside_an_outlier_wait_behind_searched_ones_and_places_take_turns(db):
    for _ in range(5):
        creators.add_creator(db, "youtube", "@mrbig", source="related:abc", today=TODAY)       # sighted five times
    creators.add_creator(db, "youtube", "@lifter", source="search:squat pr", today=TODAY)
    assert [creators.scan_ref(r) for r in creators.due(db, TODAY)] == ["@lifter", "@mrbig"]
    assert creators._sources(db, SEEDS, 3, 0) == [("search", "powerlifting shorts"), ("hashtag", "powerlifting"), ("search", "gym bet")]
    assert creators.relevance(["Squat PR", "my dog", "#powerlifting meet"], SEEDS["terms"]) == 0.67


def test_a_round_keeps_to_its_budget_and_the_next_round_picks_up_the_rest(db):
    tube = Tube({str(n): chan(n, f"@c{n}", f"C{n}", LIFT) for n in range(5)})
    for n in range(5):
        creators.add_creator(db, "youtube", f"@c{n}", today=TODAY)
    first = crawl(db, tube, max_channels=2, details=0)
    assert first["channels"] == 2 and first["left"] == 3
    ticks = iter(range(0, 10_000, 600))                # each look at the clock is 10 minutes on
    timed = crawl(db, tube, minutes=15, details=0, clock=lambda: next(ticks))
    assert timed["channels"] == 1 and timed["stopped"] == "out of time" and timed["left"] == 2
    assert crawl(db, tube, details=0)["channels"] == 2 and db.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 60


def test_three_refusals_end_the_round_and_nobody_is_marked_failed(db):
    tube = Tube({str(n): chan(n, f"@c{n}", f"C{n}", LIFT) for n in range(6)})
    for n in range(6):
        creators.add_creator(db, "youtube", f"@c{n}", today=TODAY)
    tube.refuse = True
    rep = crawl(db, tube)
    assert "refused 3 requests in a row" in rep["stopped"] and len(tube.calls) == 3 and rep.get("channels", 0) == 0
    assert db.execute("SELECT SUM(fails) FROM creators").fetchone()[0] == 0 and rep["left"] == 6


def test_a_channel_that_is_gone_backs_off_and_is_dropped_after_five_tries(db):
    creators.add_creator(db, "youtube", "@ghost", today=TODAY)
    tube, day = Tube({}), TODAY
    for n in range(creators.MAX_FAILS):
        assert crawl(db, tube, today=day)["failed"] == 1
        c = creators.find_creator(db, "youtube", "@ghost")
        day = dt.date.fromisoformat(c["next_due"])
    assert c["status"] == "gone" and c["fails"] == 5 and day == TODAY + dt.timedelta(days=2 + 4 + 8 + 16 + 30)


def test_a_refresh_reads_the_top_of_the_channel_and_the_usual_still_counts_the_older_videos(db):
    c = chan(1, "@lifter", "Lifter", LIFT)
    tube = Tube({"a": c})
    creators.add_creator(db, "youtube", "@lifter", today=TODAY)
    crawl(db, tube, details=0)
    c["videos"] = [("fresh", "Squat 600 #powerlifting", 90_000)] + c["videos"][:5]       # a new video; the refresh sees only six
    crawl(db, tube, today=TODAY + dt.timedelta(days=3), details=0)
    v = db.execute("SELECT * FROM videos WHERE id='fresh'").fetchone()
    assert v["x"] > 50 and v["first_seen"] == "2026-12-19" and db.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 13
    assert db.execute("SELECT COUNT(*) FROM views WHERE video='youtube:lifter0'").fetchone()[0] == 2        # a reading a day
    assert creators.find_creator(db, "youtube", "@lifter")["next_due"] == "2026-12-20"      # a fresh outlier: daily


def test_discovery_finds_channels_on_any_page_and_counts_sightings(db):
    link = lambda n, h="": {"x": {"browseEndpoint": {"browseId": cid(n), **({"canonicalBaseUrl": "/" + h} if h else {})}}}     # noqa: E731
    lifter = chan(7, "@loose", "Loose", LIFT)
    tube = Tube({"l": lifter}, {"powerlifting shorts": {"a": [link(1, "@one"), link(2), {"browseEndpoint": {"browseId": "FEwhat_to_watch"}}], "b": _short("loose3", "t", 5)},
                              "gym bet": [link(1, "@one")], "#powerlifting": {"deep": {"er": [link(3, "@three")]}}})
    rep = creators.discover(db, SEEDS, today=TODAY, post=tube.post, pause=0, say=lambda *_: None)
    assert rep["sources"] == 3 and rep["new"] == 4
    got = {r["channel_id"]: r for r in db.execute("SELECT * FROM creators")}
    assert set(got) == {cid(1), cid(2), cid(3), cid(7)} and got[cid(1)]["hits"] == 2 and got[cid(1)]["handle"] == "@one"
    assert got[cid(7)]["source"] == "short" and got[cid(7)]["name"] == "Loose" and got[cid(2)]["status"] == "candidate"
    assert creators.scan_ref(creators.due(db, TODAY)[0]) == "@one"                # most sighted first
    assert creators.scan_ref(got[cid(2)]) == f"channel/{cid(2)}" and outliers._handle(cid(2)) == f"channel/{cid(2)}"


def test_a_channel_found_by_id_is_scanned_by_id_and_merges_with_his_own_row(db):
    tube = Tube({"a": chan(1, "@lifter", "Lifter", LIFT)})
    creators.seed_watchlist(db, [{"platform": "youtube", "handle": "@lifter"}], TODAY)
    creators.add_found(db, [{"channel_id": cid(1)}], today=TODAY)
    assert db.execute("SELECT COUNT(*) FROM creators").fetchone()[0] == 2
    crawl(db, tube, details=0)
    rows = db.execute("SELECT * FROM creators").fetchall()
    assert len(rows) == 1 and rows[0]["pinned"] and rows[0]["channel_id"] == cid(1) and rows[0]["handle"] == "@lifter"
    assert db.execute("SELECT COUNT(DISTINCT creator) FROM videos").fetchone()[0] == 1


def test_discovery_rotates_its_searches_so_each_round_looks_somewhere_new(db):
    tube = Tube({}, {})
    creators.discover(db, SEEDS, today=TODAY, queries=1, post=tube.post, pause=0, say=lambda *_: None)
    for n in (1, 2):
        creators.discover(db, SEEDS, today=TODAY + dt.timedelta(days=n), queries=1, post=tube.post, pause=0, say=lambda *_: None)
    assert [b.get("query") or b.get("url", "").rsplit("/", 1)[-1] for p, b in tube.calls if p in ("search", "navigation/resolve_url")] == [
        "powerlifting shorts", "powerlifting", "gym bet"]                 # a search, then a hashtag, then the next search


def test_the_shortlist_goes_to_the_store_and_studies_come_back_into_the_search_index(db, tmp_path):
    tube = Tube({"a": chan(1, "@lifter", "Lifter", LIFT, big={1: 40_000, 11: 50_000}), "g": chan(2, "@gamer", "Gamer", GAME, big={0: 90_000})})
    for h in ("@lifter", "@gamer"):
        creators.add_creator(db, "youtube", h, today=TODAY)
    crawl(db, tube)
    data = {"videos": {}, "channels": {}}
    assert creators.to_store(db, data, today=TODAY) == 2          # the off-niche channel's outlier is not shortlisted
    v = data["videos"]["youtube:lifter1"]
    assert v["handle"] == "@lifter" and v["url"].endswith("/shorts/lifter1") and v["history"] == [["2026-12-16", 40_000.0]] and v["x"] > 30
    assert outliers.ranked(data, days=60, today=TODAY)[0]["id"] == "lifter11"
    words = tmp_path / "w.json"
    words.write_text(json.dumps([{"start": 0, "end": 2, "text": "How many pull-ups can you do"}, {"start": 2, "end": 9, "text": "for a hundred dollars"}]))
    v["auto"], v["study"] = {"opening": "How many", "hook_shown": ["TESTING GYM BROS"], "format": "challenge"}, {"words": str(words), "map": None}
    data["videos"]["youtube:old1"] = {"platform": "youtube", "id": "old1", "handle": "@elder", "channel": "Elder", "title": "Deadlift bet", "kind": "short",
                                      "views": 9000, "baseline": 1000, "x": 9.0, "history": [["2026-12-10", 8000]]}
    assert creators.from_store(db, data, TODAY) == {"videos": 1, "studies": 1} and creators.from_store(db, data, TODAY) == {}
    hit = creators.search(db, "hundred dollars")
    assert [h["key"] for h in hit] == ["youtube:lifter1"] and "said:" in hit[0]["where"][0] and "pull-ups" in creators.search_text(hit)
    assert creators.search(db, "testing gym", part="shown")[0]["key"] == "youtube:lifter1"
    assert [h["key"] for h in creators.search(db, "deadlift bet")] == ["youtube:old1"] and creators.search(db, "bench", min_x=20, top=5)
    assert creators.search(db, "nothing like this") == [] and "Nothing found" in creators.search_text([])
    s = creators.status(db, TODAY)
    assert s["creators"] == {"off-niche": 1, "watched": 2} and s["studied"] == 1 and "2 watched" in creators.status_text(s)


def test_terms_are_phrases_outliers_carry_more_often_across_creators(db):
    chans = {}
    for n in range(4):
        titles = [f"Bench day {i}" for i in range(10)] + ["I bet a stranger $100", "I bet a stranger lunch"]
        chans[str(n)] = chan(n, f"@c{n}", f"C{n}", titles, big={10: 30_000, 11: 20_000})
        creators.add_creator(db, "youtube", f"@c{n}", today=TODAY)
    chans["solo"] = chan(9, "@solo", "Solo", [f"Squat {i}" for i in range(10)] + ["my catchphrase", "my catchphrase again"], big={10: 50_000, 11: 50_000})
    creators.add_creator(db, "youtube", "@solo", today=TODAY)
    crawl(db, Tube(chans), details=0)
    t = creators.terms(db, today=TODAY)
    phrases = [r["phrase"] for r in t["rows"]]
    assert t["videos"] == 60 and t["outliers"] == 10 and phrases[0] == "bet a stranger" and t["rows"][0] == {
        "phrase": "bet a stranger", "videos": 8, "outliers": 8, "creators": 3, "lift": 6.0}
    assert not any("catchphrase" in p for p in phrases) and "bet" not in phrases and "bench" not in phrases      # one creator; folded into the phrase; never an outlier
    assert "6.0x as likely  bet a stranger" in creators.terms_text(t) and "No scored videos" in creators.terms_text({"videos": 0, "rows": []})


def test_scan_files_from_the_browser_pane_go_in_the_same_way(db):
    scan = {"platform": "youtube", "at": "2026-12-16T20:00:00Z", "channels": [
        {"handle": "@lifter", "channel_id": cid(1), "title": "Lifter", "subs": 12000, "tab": "shorts",
         "items": [{"id": f"v{i}", "title": f"Gym day {i}", "views": "40K views" if i == 4 else "1.2K views", "pos": i} for i in range(12)]},
        {"handle": "@gone", "error": "no such channel"}]}
    seen = creators.ingest_scan(db, scan, SEEDS)
    assert seen["channels"] == 2 and seen["videos"] == 12 and seen["outliers"] == 1 and seen["failed"] == 1
    assert creators.find_creator(db, "youtube", "@lifter")["subs"] == 12000 and creators.find_creator(db, "youtube", "@gone")["fails"] == 1
    assert creators.add_details(db, [{"id": "v4", "published": "2026-12-01", "seconds": 31, "description": "a bet with my coach"}]) == 1
    assert creators.search(db, "coach")[0]["key"] == "youtube:v4" and "1 creators" not in creators.listing(db) and "@lifter" in creators.listing(db, "watched")


def test_the_round_command_runs_end_to_end_and_the_seed_file_is_usable(tmp_path, monkeypatch, capsys):
    sd = creators.seeds(".")
    assert len(sd["queries"]) >= 20 and len(sd["hashtags"]) >= 10 and "powerlift" in sd["terms"] and sd["min_share"] == 0.3
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path))
    names = [r["handle"] for r in outliers.watchlist(".") if r["platform"] == "youtube"]
    tube = Tube({h: chan(n, h, h[1:], LIFT, big={2: 60_000}) for n, h in enumerate(names)})
    monkeypatch.setattr(outliers, "_post", tube.post)
    cli.main(["creator-round", "--study", "0", "--queries", "2", "--related", "0", "--pause", "0"])
    out = capsys.readouterr().out
    assert f"{len(names)} creators scanned" in out and "current outliers are on the shortlist" in out and "from his own list" in out
    store = outliers.load(tmp_path)
    assert len(store["videos"]) == len(names) and all(v["x"] > 30 for v in store["videos"].values())
    cli.main(["creators", "--list", "watched"])
    cli.main(["outlier-search", "bench", "--min", "3"])
    out = capsys.readouterr().out
    assert "his list" in out and "/shorts/" in out


def test_reading_outliers_waits_while_an_edit_holds_his_machine(monkeypatch, tmp_path):
    monkeypatch.delenv("STYLEBRAIN_NO_LOCK")
    machine.take("squat-reel")
    with pytest.raises(EditError, match="one job at a time: 'squat-reel'"):
        with cli._study_slot():
            pass
    machine.release("squat-reel")
    with cli._study_slot():
        assert machine.read_lock()["edit"] == cli.STUDY_LOCK
    assert machine.read_lock() is None
    monkeypatch.setattr(machine, "memory", lambda: {"total_mb": 64000, "free_mb": 500, "swap_mb": 0})
    with pytest.raises(machine.MemoryStop):
        cli._study_room(tmp_path)

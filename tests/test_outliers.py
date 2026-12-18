"""The free outlier studio: watch list, scan parsing, the x-its-usual score, breakdowns and remixes held to the box."""
import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from stylebrain import dashboard, outliers
from stylebrain.edl import EditError

TODAY = dt.date(2026, 12, 16)
JS = Path(__file__).resolve().parent.parent / "data" / "outliers" / "youtube_outliers.js"


def _short(vid, title, views):
    """One Shorts grid item in the shape YouTube's page API sent on 16 Dec 2026."""
    return {"shortsLockupViewModel": {"entityId": f"shorts-shelf-item-{vid}", "accessibilityText": f"{title}, {views} - play Short",
                                      "onTap": {"innertubeCommand": {"reelWatchEndpoint": {"videoId": vid}}},
                                      "overlayMetadata": {"primaryText": {"content": title}, "secondaryText": {"content": views}}}}


def _scan(views: list[int], handle="@lifter", at="2026-12-16T20:00:00Z"):
    return {"platform": "youtube", "at": at, "channels": [
        {"handle": handle, "title": "Lifter", "tab": "shorts",
         "items": [[f"v{n}", f"video {n}", f"{v} views", n] for n, v in enumerate(views)]}]}


def test_count_reads_every_way_a_page_writes_views():
    assert outliers.count("926 thousand views") == 926_000
    assert outliers.count("8.8 million views") == 8_800_000
    assert outliers.count("1.2M") == 1_200_000
    assert outliers.count("8,412 views") == 8412
    assert outliers.count("12K") == 12_000
    assert outliers.count("") == 0 and outliers.count(None) == 0
    assert outliers.count(5) == 5


def test_baseline_is_the_median_without_the_newest_three():
    items = [{"views": v, "pos": n} for n, v in enumerate([9e9, 9e9, 9e9, 10, 20, 30, 40, 50])]
    assert outliers.baseline(items) == 30           # the three still-growing newest ones are left out
    assert outliers.baseline(items[:6]) is None     # too few to say what is usual


def test_ingest_scores_each_video_against_its_own_channel():
    data = {"videos": {}, "channels": {}}
    seen = outliers.ingest(data, _scan([100, 100, 100] + [1000] * 9 + [20000]))
    assert seen == {"channels": 1, "videos": 13, "outliers": 1}
    v = data["videos"]["youtube:v12"]
    assert v["x"] == 20.0 and v["baseline"] == 1000 and v["url"] == "https://www.youtube.com/shorts/v12"
    assert data["channels"]["youtube:@lifter:short"]["baseline"] == 1000


def test_a_second_scan_keeps_history_and_gives_views_a_day():
    data = {"videos": {}, "channels": {}}
    outliers.ingest(data, _scan([100] * 12 + [20000], at="2026-12-10T00:00:00Z"))
    outliers.ingest(data, _scan([100] * 12 + [26000], at="2026-12-16T00:00:00Z"))
    v = data["videos"]["youtube:v12"]
    assert v["history"] == [["2026-12-10", 20000], ["2026-12-16", 26000]] and v["first_seen"] == "2026-12-10"
    assert outliers.per_day(v) == 1000


def test_a_packed_scan_brings_its_own_baseline():
    data = {"videos": {}, "channels": {}}
    packed = {"platform": "youtube", "at": "2026-12-16", "packed": 1, "channels": [
        {"handle": "@x", "title": "X", "tab": "shorts", "baseline": 1000, "videos": 96,
         "items": [{"id": "a", "title": "A", "views": 9000, "pos": 40, "published": "2026-12-01", "seconds": 20}]}]}
    outliers.ingest(data, packed)
    v = data["videos"]["youtube:a"]
    assert v["x"] == 9.0 and v["published"] == "2026-12-01" and data["channels"]["youtube:@x:short"]["videos"] == 96


def test_ranked_keeps_what_is_current():
    data = {"videos": {}, "channels": {}}
    outliers.ingest(data, _scan([100] * 30 + [5000, 9000]))
    outliers.add_details(data, [{"id": "v30", "published": "2026-12-01"}, {"id": "v31", "published": "2024-01-01"}])
    assert [r["id"] for r in outliers.ranked(data, today=TODAY)] == ["v31", "v30"]
    assert [r["id"] for r in outliers.ranked(data, days=60, today=TODAY)] == ["v30"]
    assert outliers.ranked(data, min_x=100, today=TODAY) == []


def test_breakdown_is_saved_and_the_hook_type_is_checked():
    data = {"videos": {}, "channels": {}}
    outliers.ingest(data, _scan([100] * 12 + [5000]))
    bd = outliers.save_breakdown(data, "https://www.youtube.com/shorts/v12", {"hook": "How many pull-ups can you do?", "hook_type": "test",
                                                                              "why": "a stake by second 4"})
    assert bd["hook_type"] == "test" and "youtube:v12" in data["breakdowns"]
    with pytest.raises(EditError):
        outliers.save_breakdown(data, "v12", {"hook_type": "vibes"})
    card = outliers.break_card(outliers.video(data, "v12"), TODAY)
    assert "50.0x" in card and "why: a stake by second 4" in card
    with pytest.raises(EditError):
        outliers.video(data, "nope")


def test_remix_batch_is_what_idea_loop_reads_and_remix_check_holds_the_box():
    data = {"videos": {}, "channels": {}}
    outliers.ingest(data, _scan([100] * 12 + [5000]))
    outliers.save_breakdown(data, "v12", {"hook_type": "test", "why": "a stake by second 4"})
    batch = outliers.remix_batch(outliers.video(data, "v12"), n=2)
    assert len(batch) == 2 and batch[0]["source"] == "outlier" and batch[0]["hook_type"] == "test"
    assert batch[0]["extra"].startswith("EVIDENCE: remix of https://www.youtube.com/shorts/v12") and "a stake by second 4" in batch[0]["extra"]
    assert any("blank" in b for b in outliers.remix_check(batch)[0][1])
    good = {**batch[0], "title": "Beat my dead hang, I buy your pre-workout",
            "hook": "How long do you think you can hang from this bar? Beat my time and your pre-workout is on me.",
            "premise": "Between his sets he bets gym-goers they cannot outhang him", "loop1": "the stranger names a number",
            "close": 4, "loop2": "does the claim hold?", "rehook": "stopwatch on screen", "length": "25 to 35 s",
            "spin": "grip is the stat, and the prize is a tub", "changed": ["stat", "stake", "frame"]}
    assert outliers.remix_check([good]) == [(good["title"], [])]
    lift_led = {**good, "hook": "PR: 760 kg total, and here is how I did it."}
    assert not any("hook leads with" in b for b in outliers.remix_check([lift_led])[0][1])   # a lift opening is allowed (18 Dec)
    knowledge_led = {**good, "hook": "3 cues for a longer dead hang"}
    assert any("hook leads with his physique or his knowledge" in b for b in outliers.remix_check([knowledge_led])[0][1])
    slow = {**good, "close": 9}
    assert any("closes at 9 s" in b for b in outliers.remix_check([slow])[0][1])


def test_scan_channel_reads_pages_through_a_fake_youtube():
    first = {"metadata": {"channelMetadataRenderer": {"title": "Lifter"}},
             "contents": [_short("a", "One", "926 thousand views"), _short("b", "Two", "1.2 million views"),
                          {"continuationItemRenderer": {"continuationEndpoint": {"continuationCommand": {"token": "T2"}}}}]}
    second = {"contents": [_short("b", "Two", "1.2 million views"), _short("c", "Three", "3 thousand views")]}
    calls = []

    def post(path, body):
        calls.append((path, body))
        if path == "navigation/resolve_url":
            return {"endpoint": {"browseEndpoint": {"browseId": "UC1", "params": "P"}}} if "@lifter" in body["url"] else {}
        return second if body.get("continuation") == "T2" else first
    got = outliers.scan_channel("lifter", "shorts", 2, post)
    assert [i["id"] for i in got["items"]] == ["a", "b", "c"] and [i["pos"] for i in got["items"]] == [0, 1, 2]
    assert got["title"] == "Lifter" and got["channel_id"] == "UC1" and got["items"][0]["views"] == "926 thousand views"
    assert outliers.scan_channel("@ghost", post=post)["error"] == "no such channel"
    full = outliers.scan(["@lifter", "@ghost"], post=post)
    data = {"videos": {}, "channels": {}}
    assert outliers.ingest(data, full)["channels"] == 1


def test_long_video_grid_reads_both_shapes():
    page = {"a": {"videoRenderer": {"videoId": "x", "title": {"runs": [{"text": "Old shape"}]}, "viewCountText": {"simpleText": "5,000 views"},
                                    "publishedTimeText": {"simpleText": "2 weeks ago"}}},
            "b": {"lockupViewModel": {"contentId": "y", "metadata": {"lockupMetadataViewModel": {
                "title": {"content": "New shape"},
                "metadata": {"contentMetadataViewModel": {"metadataRows": [{"metadataParts": [{"text": {"content": "12K views"}},
                                                                                                {"text": {"content": "3 days ago"}}]}]}}}}}}}
    got = outliers.grid_items(page, short=False)
    assert {(g["id"], g["views"]) for g in got} == {("x", "5,000 views"), ("y", "12K views")}


def test_watch_list_add_and_drop(tmp_path):
    outliers.watch_add(tmp_path, "youtube", "https://www.youtube.com/@RusselOrhii", "powerlifting", "elite lifter")
    with pytest.raises(EditError):
        outliers.watch_add(tmp_path, "youtube", "@russelorhii")
    with pytest.raises(EditError):
        outliers.watch_add(tmp_path, "myspace", "@x")
    assert outliers.watchlist(tmp_path)[0]["handle"] == "@RusselOrhii"
    outliers.watch_drop(tmp_path, "youtube", "RusselOrhii")
    assert outliers.watchlist(tmp_path) == []


def test_the_repo_watch_list_is_well_formed():
    rows = outliers.watchlist(Path(__file__).resolve().parent.parent)
    assert rows and all(r["platform"] in outliers.PLATFORMS and r["handle"].startswith("@") for r in rows)
    assert len({(r["platform"], r["handle"].lower()) for r in rows}) == len(rows)


def test_store_round_trip_and_root(tmp_path, monkeypatch):
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path / "o"))
    where = outliers.root(".")
    data = outliers.load(where)
    outliers.ingest(data, _scan([100] * 12 + [5000]))
    outliers.save(where, data)
    assert outliers.load(where)["videos"]["youtube:v12"]["x"] == 50.0


def test_dashboard_outliers_page(tmp_path, monkeypatch):
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path / "o"))
    data = outliers.load(tmp_path / "o")
    outliers.ingest(data, _scan([100] * 12 + [5000]))
    outliers.add_details(data, [{"id": "v12", "published": "2026-12-10", "seconds": 24}])
    outliers.save_breakdown(data, "v12", {"why": "a cash stake by second 4"})
    outliers.save(tmp_path / "o", data)
    status, html = dashboard.respond(tmp_path, "GET", "/outliers", today=TODAY)
    assert status == 200 and "50x" in html and "a cash stake by second 4" in html and "6 days ago" in html
    status, empty = dashboard.respond(tmp_path, "GET", "/outliers?days=1", today=TODAY)
    assert "No outliers stored yet" in empty


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_pane_script_packs_with_the_same_baseline():
    script = f"""
global.window = global; global.ytcfg = {{get: () => ({{}})}};
require({json.dumps(str(JS))});
const items = [9e9, 9e9, 9e9, 10, 20, 30, 40, 50, 300].map((v, pos) => ({{id: 'v' + pos, title: 't', views: v + ' views', pos}}));
const p = OF.pack({{platform: 'youtube', channels: [{{handle: '@x', tab: 'shorts', items}}]}});
console.log(JSON.stringify({{base: p.channels[0].baseline, ids: p.channels[0].items.map(i => i[0]), c: OF.count('8.8 million views')}}));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    r = json.loads(out.stdout)
    py = outliers.baseline([{"views": v, "pos": n} for n, v in enumerate([9e9, 9e9, 9e9, 10, 20, 30, 40, 50, 300])])
    assert r["base"] == py == 35 and r["c"] == 8_800_000
    assert r["ids"] == ["v0", "v1", "v2", "v8"]

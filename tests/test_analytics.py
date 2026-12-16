"""The Analytics page: his reels beside niche and near-niche creators."""
import datetime as dt
import json

from stylebrain import analytics, dashboard as dash, ledger

TODAY = dt.date(2026, 12, 7)
HEAD = "creator,format,id,title,views,subscribers,published,seconds,cuts_per_minute,words_per_minute,text_on_frame_1,first_cut_at,reach_vs_creator_median\n"


def base_with(tmp_path, reels=((1000, 12), (3000, 20), (9000, 40))):
    led = ledger.empty()
    for k, (views, seconds) in enumerate(reels):
        led["posts"][f"R{k}"] = {"about": f"Reel {k}\nmore", "posted": f"2026-11-{k + 1:02d}T06:00", "seconds": seconds, "type": "reel", "uses": [],
                                 "results": {"views": views, "reach": views / 2, "likes": 10, "shares": 2, "saves": 1, "follows": 0, "comments": 0}}
    led["posts"]["unread"] = {"about": "no numbers", "posted": "2026-11-20T06:00", "type": "reel", "uses": []}
    ledger.save(led, tmp_path)
    repo = tmp_path / "repo"
    (repo / "data" / "creator-study").mkdir(parents=True)
    rows = ["vince,short,v1,Strongman,20000,100000,2026-11-01T00:00:00,25,10,150,1,2.0,0.8", "vince,short,v2,Deadlift,80000,100000,2026-11-05T00:00:00,45,20,200,1,1.0,3.2",
            "vince,short,v3,Log,40000,100000,2026-11-06T00:00:00,70,12,160,1,3.0,1.0", "vince,short,v4,Yoke,30000,100000,2026-11-07T00:00:00,35,11,150,0,4.0,0.9",
            "noah,short,n1,Story,500000,2000000,2026-10-01T00:00:00,50,5,180,0,5.0,1.0", "chef,short,c1,Pasta,9000000,1000,2026-10-01T00:00:00,30,5,100,0,5.0,1.0"]
    (repo / "data" / "creator-study" / "clips.csv").write_text(HEAD + "\n".join(rows) + "\n", encoding="utf-8")
    return repo


def test_his_reels_come_from_the_ledger_and_only_ones_with_results(tmp_path):
    base_with(tmp_path)
    mine = analytics.mine(tmp_path)
    assert [m["id"] for m in mine] == ["R0", "R1", "R2"] and mine[0]["title"] == "Reel 0"
    assert mine[2]["views"] == 9000 and mine[2]["link"].endswith("/reel/R2/")


def test_only_niche_and_near_niche_creators_are_read(tmp_path):
    repo = base_with(tmp_path)
    them = analytics.theirs(tmp_path, repo)
    assert {t["creator"] for t in them} == {"vince", "noah"}                    # the cooking channel is not his niche
    assert {t["group"] for t in them if t["creator"] == "vince"} == {"niche"} and them[-1]["group"] == "near"
    (tmp_path / "library" / "dashboard").mkdir(parents=True, exist_ok=True)
    (tmp_path / "library" / "dashboard" / "niche.json").write_text(json.dumps({"chef": ["Chef", "near"]}))
    assert "chef" in {t["creator"] for t in analytics.theirs(tmp_path, repo)}   # he can add one


def test_the_view_ranks_him_among_the_creators_and_says_what_is_missing(tmp_path):
    repo = base_with(tmp_path)
    d = analytics.view(tmp_path, repo, today=TODAY)
    assert [r["slug"] for r in d["creators"]] == ["noah", "vince", "you"]
    you = d["creators"][-1]
    assert you["median"] == 3000 and you["n"] == 3 and you["per_follower"] is None
    assert d["niche_median"] == 35000 and d["hits"] == 1 and d["rest"] == 3
    assert [b["you"] for b in d["buckets"]] == [1, 1, 1, 0] and [b["niche"] for b in d["buckets"]] == [0, 1, 2, 1]
    assert d["months"] == [{"month": "2026-11", "n": 3, "median": 3000}]
    assert any("follower count" in m for m in d["missing"]) and any("YouTube Shorts" in m for m in d["missing"])
    assert any("newest reel" in m for m in d["missing"])                        # 3 Nov is more than two weeks before today
    dash.set_account(tmp_path, "instagram", 1500, "2026-12-01")
    d = analytics.view(tmp_path, repo, today=TODAY)
    assert d["creators"][-1]["per_follower"] == 2.0 and not any("follower count" in m for m in d["missing"])


def test_trending_reels_outside_the_niche_are_left_out(tmp_path):
    reels = [{"creator": "hybridtg", "hook": "I can only run a 6:30 mile", "numbers": "217K views", "link": "", "seen": "2026-11-29"},
             {"creator": "mugs", "hook": "Alphabet of Mugs", "numbers": "2.1M likes", "link": "", "seen": "2026-12-03"}]
    assert [r["creator"] for r in analytics.view(tmp_path, tmp_path, trending=reels, today=TODAY)["trending"]] == ["hybridtg"]


def test_numbers_read_short():
    assert [analytics.short(v) for v in (None, 950, 1200, 16695, 225119, 3188026, 0.27, 0.004)] == ["-", "950", "1.2K", "16.7K", "225K", "3.2M", "0.27", "0.004"]


def test_charts_draw_one_mark_per_thing_and_nothing_from_nothing(tmp_path):
    repo = base_with(tmp_path)
    d = analytics.view(tmp_path, repo, today=TODAY)
    chart = analytics.range_chart(d["creators"])
    assert chart.count("<circle") == 3 and "You (Instagram)" in chart and analytics.GROUPS["you"][1] in chart
    assert analytics.scatter_chart(d["mine"], d["theirs"]).count("<circle") == 8
    assert analytics.timeline_chart(d["mine"], d["niche_median"]).count("<circle") == 3
    assert analytics.bucket_chart(d["buckets"]).count("<path") == 6 and analytics.month_chart(d["months"]).count("<path") == 1
    assert analytics.range_chart([]) == analytics.scatter_chart([], []) == analytics.timeline_chart([]) == analytics.month_chart([]) == ""


def test_the_page_charts_him_against_niche_creators_only(tmp_path, monkeypatch):
    repo = base_with(tmp_path)
    monkeypatch.setattr(analytics, "REPO", repo)
    code, body = dash.respond(tmp_path, "GET", "/analytics", today=TODAY)
    assert code == 200 and body.count("<svg") >= 5
    for words in ("Views per video", "Length against views", "Your reels over the year", "What niche hits have in common", "What these charts cannot show yet",
                  "Vince Wilkinson", "Noah Anderson"):
        assert words in body
    assert "Pasta" not in body and dash.PAGES[14] == ("/analytics", "Analytics")
    empty = tmp_path / "empty"
    monkeypatch.setattr(analytics, "REPO", empty)
    assert "Nothing to chart" in dash.respond(empty, "GET", "/analytics", today=TODAY)[1]


def test_his_reels_are_measured_from_the_files_and_shown(tmp_path):
    repo = base_with(tmp_path)

    class Out:
        def __init__(self, stdout="", stderr=""):
            self.stdout, self.stderr = stdout, stderr

    def run(cmd):
        if cmd[0] == "ffprobe":
            return Out(stdout="20.0\n")
        return Out(stderr="[Parsed_showinfo] n:0 pts_time:0.05 x\n[Parsed_showinfo] n:1 pts_time:2.5 x\n[Parsed_showinfo] n:2 pts_time:9.0 x\n pts_time:19.95\n")

    r = analytics.measure_all([tmp_path / "2026-11-02_R1.mp4", tmp_path / "holiday.mp4"], tmp_path, run=run)
    assert r["made"] == ["R1"] and r["unknown"] == ["holiday.mp4"] and r["total"] == 1
    m = analytics.measures(tmp_path)["R1"]
    assert (m["seconds"], m["cuts"], m["cuts_per_minute"], m["first_cut_at"]) == (20.0, 2, 6.0, 2.5)       # cuts on the first and last frames are not cuts
    assert analytics.measure_all([tmp_path / "R1.mp4"], tmp_path, run=run)["made"] == []                   # measured once
    assert analytics.measure_all([tmp_path / "x.mp4"], tmp_path, post="R0", run=run)["made"] == ["R0"]
    d = analytics.view(tmp_path, repo, today=TODAY)
    cuts = next(t for t in d["traits"] if t["what"] == "Cuts a minute")
    assert cuts["you"] == 6.0 and any("2 of your 3 reels" in x for x in d["missing"])
    assert analytics.post_for("reel_DdnMeQgxD2e_v2.mp4", ["DdnMeQ", "DdnMeQgxD2e", "zzz"]) == "DdnMeQgxD2e"


def test_view_counts_read_again_show_which_videos_are_moving(tmp_path, monkeypatch):
    repo = base_with(tmp_path)
    assert analytics.moving(tmp_path, repo) == [] and any("read once only" in m for m in analytics.view(tmp_path, repo, today=TODAY)["missing"])
    pages = {"v1": 'x"viewCount":"26000"y', "v2": '"viewCount":"480000"', "n1": "nothing here"}

    def get(url):
        vid = url.split("v=")[1]
        if vid not in pages:
            raise OSError("gone")
        return pages[vid]

    rows, failed = analytics.fetch_views(["v1", "v2", "n1", "v3"], get=get, pause=0)
    assert rows == [{"id": "v1", "views": 26000}, {"id": "v2", "views": 480000}] and failed == ["n1", "v3"]
    assert analytics.add_readings(rows, "2026-12-16", repo) == 2 and analytics.add_readings(rows, "2026-12-16", repo) == 2
    assert [len(v) for v in analytics.readings(repo).values()] == [1, 1]                       # one reading a day
    now = analytics.moving(tmp_path, repo)
    assert [(r["title"], r["gained"], r["days"]) for r in now] == [("Deadlift", 400000, 20), ("Strongman", 6000, 20)]
    assert now[0]["per_day"] == 20000
    d = analytics.view(tmp_path, repo, today=TODAY)
    assert any("2 of the 5 videos" in m for m in d["missing"])
    chart = analytics.bar_rows(now, "per_day", "views a day")
    assert chart.count("<path") == 2 and "Vince Wilkinson: Deadlift" in chart
    monkeypatch.setattr(analytics, "REPO", repo)
    assert "Moving now: views gained a day" in dash.respond(tmp_path, "GET", "/analytics", today=TODAY)[1]


def test_reading_views_gives_up_when_nothing_gets_through():
    asked = []

    def get(url):
        asked.append(url)
        raise OSError("no network")

    rows, failed = analytics.fetch_views([f"v{k}" for k in range(40)], get=get, pause=0)
    assert rows == [] and len(failed) == 40 and len(asked) == 5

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
    assert "18,250" in body and "+250 since" in body and "No post results imported for YouTube" in body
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


def prepared_reel(tmp_path, monkeypatch):
    """A reel on the calendar with its cross-post folder made and Instagram signed in."""
    from stylebrain import publish as pub
    plan, a, _, _ = plan_with(tmp_path)
    post = next(p for p in plan.posts if p["idea"] == a["id"])
    plan.set_post(post["id"], platforms=["instagram", "tiktok"])
    folder = tmp_path / "out" / post["id"]
    folder.mkdir(parents=True)
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"x")
    (folder / "crosspost.json").write_text("{}")
    for p in ("instagram", "tiktok"):
        (folder / f"{p}.txt").write_text(f"{p}\n====\nVideo: {video}\n\nCAPTION\nFeet first. #bench\n")
    post["crosspost"] = str(folder)
    plan.save()
    pub.save_account("instagram", {"token": "t"}, tmp_path)
    monkeypatch.setattr(pub, "recheck", lambda platform, text, video: [])
    sent = []
    monkeypatch.setattr(pub, "post_instagram", lambda video, text, acct, trial=False: sent.append(video) or
                        {"id": "1", "url": "https://instagram.com/reel/1", "privacy": "public"})
    return post["id"], sent


def test_upload_page_posts_only_on_his_confirmed_click_and_never_twice(tmp_path, monkeypatch):
    pid, sent = prepared_reel(tmp_path, monkeypatch)
    row = next(r for r in dash.uploads(tmp_path, TODAY) if r["post"] == pid)
    assert row["platforms"]["instagram"]["state"] == "ready" and row["platforms"]["tiktok"]["state"] == "not connected"
    form = {"post": [pid], "token": [dash.TOKEN]}
    assert dash.respond(tmp_path, "GET", "/upload", today=TODAY)[0] == 200 and not sent       # looking posts nothing
    status, _ = dash.respond(tmp_path, "POST", "/upload", form | {"step": ["post"], "token": ["guess"]}, TODAY)
    assert status == 403 and not sent                                                          # another site's form
    _, html = dash.respond(tmp_path, "POST", "/upload", form | {"step": ["check"]}, TODAY)
    assert "nothing was sent" in html and not sent
    _, html = dash.respond(tmp_path, "POST", "/upload", form | {"step": ["confirm"]}, TODAY)
    assert "Yes, post it now" in html and not sent                                             # the first press only asks
    _, html = dash.respond(tmp_path, "POST", "/upload", form | {"step": ["post"]}, TODAY)
    assert len(sent) == 1 and "instagram.com/reel/1" in html
    assert [(x["post"], x["platform"]) for x in dash.posted_log(tmp_path)] == [(pid, "instagram")]
    plan = content.Plan(tmp_path)                      # a refresh puts back a plan that never heard of the upload
    plan.post(pid)["urls"] = {}
    plan.save()
    dash.respond(tmp_path, "POST", "/upload", form | {"step": ["post"]}, TODAY)
    assert len(sent) == 1
    assert dash.uploads(tmp_path, TODAY)[0]["platforms"]["instagram"]["state"] == "posted"


def test_resolve_view_shows_the_edit_and_survives_no_resolve(tmp_path):
    from stylebrain import store as st
    from stylebrain.edl import EditList

    def no_resolve():
        raise EditError("could not reach Resolve")

    assert dash.resolve_view(tmp_path, connect=no_resolve) == {"live": {"problem": "could not reach Resolve"}, "edits": []}
    s = st.Store("bench", tmp_path / ".stylebrain")
    s.commit(EditList.from_clip("a.mp4", 900, 30.0), "start")
    s.commit(EditList.from_clip("a.mp4", 600, 30.0), "cut the walk-off")
    st.set_current_project("bench", tmp_path / ".stylebrain")
    d = dash.resolve_view(tmp_path, connect=no_resolve)
    x = d["edits"][0]
    assert (x["project"], x["current"], x["version"], x["length"], x["last"]) == ("bench", True, 2, "0:20.0", "cut the walk-off")
    assert "cut the walk-off" in dash.resolve_page(d)


def test_notes_to_claude_and_the_answer(tmp_path, monkeypatch):
    form = {"text": ["Make the <b> stat sheet bigger"], "token": [dash.TOKEN]}
    assert dash.respond(tmp_path, "POST", "/chat", {"text": ["x"]})[0] == 403
    _, html = dash.respond(tmp_path, "POST", "/chat", form)
    assert "&lt;b&gt;" in html and "not read yet" in html
    monkeypatch.chdir(tmp_path)
    main(["note-reply", "n1", "Done, it is bigger now."])
    assert dash.notes(tmp_path)[0]["reply"]["text"] == "Done, it is bigger now."
    assert "Done, it is bigger now." in dash.respond(tmp_path, "GET", "/chat")[1]
    with pytest.raises(EditError):
        dash.reply_note(tmp_path, "n9", "x")


# Effects, media library, research and the game look (7 Dec 2026) ------------------------------------

def _png(path, fill=b"\x00"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + fill * 40)
    return path


def test_every_page_from_before_is_still_there_with_the_new_ones_after():
    names = [n for _, n in dash.PAGES]
    assert names[:11] == ["Next up", "Idea board", "Work in progress", "Calendar", "Stats", "Going viral", "Sounds", "Sprite styles",
                          "Upload", "Resolve", "Notes to Claude"]
    assert names[11:] == ["Effects", "Media library", "Research", "Analytics", "Outliers", "Inspiration"]


def test_effects_page_shows_the_library_and_what_past_videos_used(tmp_path):
    from stylebrain import assets
    assets.use("hook-slam", "height-boosters", "the hook line", at=0.0, when="2026-12-07", base=tmp_path)
    assets.use("fx:typing-captions", "height-boosters", "captions that re-centre", when="2026-12-07", base=tmp_path)
    recipe = {"id": "squat-v3", "made": "2026-12-01", "project": "squat", "effects": [{"id": "px-fainted@3.0", "at": 3.0}],
              "steps": [["transition", "--at", "5", "--kind", "slice"], ["effect-place", "hook-slam", "--at", "0"]]}
    rec.save(rec.from_recipe(recipe, base=tmp_path), tmp_path)
    d = dash.effects_view(tmp_path)
    assert d["total"] > 400 and d["counts"]["transition"] > 40 and d["used"] == 3
    assert d["rows"][0]["id"] == "hook-slam" and [u["video"] for u in d["rows"][0]["uses"]] == ["height-boosters", "squat"]
    assert {u["id"] for v in d["videos"] for u in v["used"]} == {"hook-slam", "fx:typing-captions", "px-text-box", "tr-band-slice"}   # px-fainted is now an example of the text box
    only = dash.effects_view(tmp_path, kind="transition", q="swipe")
    assert only["rows"] and all(r["kind"] == "transition" for r in only["rows"])
    status, body = dash.respond(tmp_path, "GET", "/effects?used=1")
    assert status == 200 and "What past videos used" in body and "made for this video" in body and "Hook slam" in body


def test_media_library_page_lists_assets_songs_and_uses(tmp_path):
    from stylebrain import assets, songs
    a = assets.add(_png(tmp_path / "dl" / "shoe.png"), "still", "Booster shoes", type="shoe", base=tmp_path)
    assets.add(None, "background", "Snow biome", type="minecraft", origin="/Users/michael/snow.mp4", on="mac", base=tmp_path)
    s = songs.add("https://youtu.be/moog", "Moog City", base=tmp_path)
    assets.use(a["id"], "height-boosters", "beside the chart", at=9.0, when="2026-12-07", base=tmp_path)
    assets.use(s["id"], "height-boosters", "first third", when="2026-12-07", base=tmp_path)
    d = dash.assets_view(tmp_path)
    assert d["counts"] == {"still": 1, "broll": 0, "background": 1, "sound": 0, "song": 1}
    assert d["songs"][0]["last_used"] == "2026-12-07" and d["videos"][0]["video"] == "height-boosters"
    status, body = dash.respond(tmp_path, "GET", "/assets")
    assert status == 200 and "Booster shoes" in body and "beside the chart" in body and "file on the mac" in body and "Moog City" in body
    assert "<h3>Booster shoes</h3>" not in dash.respond(tmp_path, "GET", "/assets?kind=background")[1]
    assert "<h3>Booster shoes</h3>" not in dash.respond(tmp_path, "GET", "/assets?unused=1")[1]
    kind, path = dash.static_file(tmp_path, f"/thumb/{a['id']}")           # a still is its own picture when no thumbnail was made
    assert kind in ("image/png", "image/jpeg") and path.exists()
    assert dash.static_file(tmp_path, "/file/st-nothing") is None and dash.static_file(tmp_path, "/thumb/..%2F..%2Fx") is None


def test_research_page_says_when_each_stream_last_ran(tmp_path):
    from stylebrain import research
    plan_with(tmp_path)
    research.log("burner", "38 reels, 33 in niche", videos=["i2"], at="2026-11-30T15:00+00:00", base=tmp_path)
    d = dash.research_view(tmp_path, repo=tmp_path, today=TODAY)
    assert next(s for s in d["streams"] if s["stream"] == "burner")["runs"] == 1
    assert [v["id"] for v in d["videos"]] == ["i2"] and d["scout"]["summary"] == "38 reels, 33 in niche"
    status, body = dash.respond(tmp_path, "GET", "/research")
    assert status == 200 and "Instagram auto-scroller" in body and "38 reels, 33 in niche" in body and "Lock picking LV 1" in body
    home = dash.respond(tmp_path, "GET", "/", today=TODAY)[1]
    assert "Research last ran" in home and "Bag" in home


def test_sprites_are_fetched_once_and_served_only_from_their_folder(tmp_path):
    asked = []

    def get(url):
        asked.append(url)
        return b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
    made = dash.fetch_sprites(tmp_path, get)
    assert made == len(asked) == len({*dash.MASCOTS.values(), *dash.PARTY}) + len(dash.ITEMS)
    assert dash.fetch_sprites(tmp_path, get) == 0 and (dash.sprites_dir(tmp_path) / "25.png").exists()
    assert dash.static_file(tmp_path, "/sprite/25.png")[0] == "image/png"
    assert dash.static_file(tmp_path, "/sprite/..%2Faccounts.json") is None and dash.static_file(tmp_path, "/font/Inter.ttf") is None
    assert dash.static_file(tmp_path, "/font/PressStart2P.ttf")[0] == "font/ttf"
    assert set(dash.MASCOTS) == {u for u, _ in dash.PAGES}                # every page has its partner
    body = dash.respond(tmp_path, "GET", "/effects")[1]
    assert '/sprite/132.png' in body and "/sprite/poke-ball.png" in body
    assert dash.fetch_sprites(tmp_path / "offline", lambda url: (_ for _ in ()).throw(OSError("offline"))) == 0


def test_hovering_an_effect_plays_its_clip(tmp_path):
    fx = dash.home(tmp_path) / "effects"
    fx.mkdir(parents=True)
    rows = dash.effects_view(tmp_path)["rows"]
    eid = rows[0]["id"]
    assert rows[0]["clip"] is None and dash.effect_clips(tmp_path) == set()
    (fx / f"{eid}.mp4").write_bytes(b"\x00" * 64)
    (fx / "_stand-in-example-a.mp4").write_bytes(b"\x00" * 8)
    assert eid in dash.effect_clips(tmp_path)
    body = dash.respond(tmp_path, "GET", "/effects")[1]
    assert f'data-clip="/fx/{eid}.mp4"' in body and "mouseenter" in body         # the clip is fetched and played only on hover
    assert dash.static_file(tmp_path, f"/fx/{eid}.mp4")[0] == "video/mp4"
    assert dash.static_file(tmp_path, "/fx/_stand-in-example-a.mp4") is None


def test_a_video_can_be_asked_for_in_pieces():
    assert dash.byte_range(None, 100) == (0, 99) and dash.byte_range("bytes=0-", 100) == (0, 99)
    assert dash.byte_range("bytes=10-19", 100) == (10, 19) and dash.byte_range("bytes=90-500", 100) == (90, 99)
    assert dash.byte_range("bytes=-10", 100) == (90, 99) and dash.byte_range("nonsense", 100) == (0, 99)


def test_the_blank_frame_is_a_real_picture():
    import struct
    import zlib
    png = dash._BLANK_PNG
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR"
    assert struct.unpack(">I", png[29:33])[0] == zlib.crc32(png[12:29])


def test_a_media_library_clip_plays_on_hover(tmp_path):
    from stylebrain import assets
    clip = tmp_path / "snow.mp4"
    clip.write_bytes(b"video")
    a = assets.add(clip, kind="background", type="minecraft", title="Snow biome", base=tmp_path)
    assert "data-clip" not in dash.respond(tmp_path, "GET", "/assets")[1].split("<script>")[0]
    thumbs = assets.root(tmp_path) / "thumbs"
    thumbs.mkdir(exist_ok=True)
    (thumbs / f"{a['id']}.jpg").write_bytes(b"jpg")
    (thumbs / f"{a['id']}.mp4").write_bytes(b"small")
    body = dash.respond(tmp_path, "GET", "/assets")[1]
    assert f'data-clip="/clip/{a["id"]}"' in body and "mouseenter" in body
    assert dash.static_file(tmp_path, f"/clip/{a['id']}")[0] == "video/mp4" and dash.static_file(tmp_path, "/clip/nothing") is None

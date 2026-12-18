"""Hook backtest: traits of the first three seconds, outliers against the same creator's ordinary videos."""
import datetime as dt
import json
from pathlib import Path

import pytest

from stylebrain import cli, hookbacktest as hb, outlierstudy, reference, universe

TODAY = dt.date(2026, 12, 18)


@pytest.fixture
def db(tmp_path):
    d = universe.open_db(tmp_path)
    hb.ready(d)
    yield d
    d.close()


def creator(db, n, views, name=None):
    """A watched creator whose videos, newest first, have these views."""
    h = f"@c{n}"
    universe.ingest_channel(db, {"handle": h, "channel_id": "UC" + f"{n:022d}", "title": name or f"C{n}", "tab": "shorts",
                                 "items": [{"id": f"c{n}v{i}", "title": f"Bench day {i}", "views": v, "pos": i} for i, v in enumerate(views)]},
                            day=TODAY.isoformat(), sd={"terms": ["bench"], "min_share": 0.3, "min_baseline": 100})
    db.commit()
    return f"youtube:{'UC' + f'{n:022d}'}"


def put(db, vid, **t):
    db.execute("INSERT OR REPLACE INTO hooks VALUES (?, ?, '{}', 'head', ?)", (f"youtube:{vid}", json.dumps(t), TODAY.isoformat()))


def test_traits_come_from_the_words_the_picture_and_the_loop():
    segs = [{"start": 0.2, "end": 2.4, "text": "How many pull-ups can you do?"}, {"start": 3.4, "end": 5.5, "text": ">> Like five."}]
    vmap = {"duration": 12, "shots": [{"start": 0, "end": 1.2, "lift": {"likely": True}}, {"start": 1.2, "end": 12, "lift": {"likely": False}}],
            "title": [{"text": "TESTING GYM BROS", "start": 0.0, "end": 3.0}], "labels": []}
    t = hb.traits(outlierstudy.measure({"title": ""}, segs, vmap), segs, vmap)
    for name in ("speaks in the first second", "a question in the hook", "says you", "text on screen in the first 3 s", "first cut by 1.5 s",
                 "opens on the lift", "loop 1 closes by 6 s", "6 words or fewer said in 3 s"):
        assert t[name] is True, name
    assert t["nothing said in the first 3 s"] is False and t["no cut in the first 3 s"] is False and t["hook type: how-many"]
    words_only = hb.traits(outlierstudy.measure({"title": ""}, segs), segs)
    assert words_only["first cut by 1.5 s"] is None and words_only["opens on the lift"] is None and words_only["a question in the hook"]
    assert hb.loop_closes([{"start": 0.2, "end": 2.5, "text": "Can I squat 600?"}, {"start": 7, "end": 9, "text": "yes 600"}]) is False
    assert hb.loop_closes([{"start": 0.2, "end": 2.5, "text": "This is my morning."}]) is None


def test_the_sample_pairs_each_outlier_with_the_ordinary_video_posted_nearest_to_it(db):
    views = [1000] * 3 + [1000, 900, 50_000, 1100, 1000, 950, 9000, 1000, 1050, 400, 1000]
    creator(db, 1, views)
    got = hb.sample(db, per_creator=2)
    assert [(g["role"], g["id"]) for g in got] == [("outlier", "c1v5"), ("ordinary", "c1v4"), ("outlier", "c1v9"), ("ordinary", "c1v8")]
    assert got[0]["url"].endswith("/shorts/c1v5") and got[0]["x"] == 50.0
    put(db, "c1v5", **{"says you": True})
    put(db, "c1v4", **{"says you": False})
    db.commit()
    assert [g["id"] for g in hb.sample(db, per_creator=2)] == ["c1v9", "c1v8"]         # studied ones are not asked for again


def test_study_reads_only_the_head_stores_traits_and_leaves_no_files(db, tmp_path, monkeypatch):
    creator(db, 1, [1000] * 6 + [40_000] + [1000] * 6)
    v = hb.sample(db)[0]
    seen = {}

    def fetch(url, dest, max_height=720):
        seen["url"] = url
        f = Path(dest) / "c1v6.mp4"
        f.write_bytes(b"x")
        return f

    def transcribe(video, out):
        Path(out).write_text(json.dumps({"segments": [{"start": 0.1, "end": 2.0, "text": "I bet you $100", "words": []}]}))

    got = hb.study_one(db, v, tmp_path / "hooks", fetch=fetch, transcribe=transcribe, today=TODAY,
                       build=lambda video, words=None, people=True, reps=True: {"duration": 12, "shots": [{"start": 0, "end": 12, "lift": {"likely": False}}]})
    assert seen["url"].endswith("c1v6") and got["traits"]["a stake named by 10 s"] and got["traits"]["opens on the lift"] is False
    assert list((tmp_path / "hooks").iterdir()) == []
    assert hb.studied(db)[0]["group"] == "outlier" and universe.search(db, "bet", part="hook")[0]["key"] == "youtube:c1v6"
    assert "--download-sections" in reference.fetch_command("u", tmp_path, 720, False, 12) and "*0-12" in reference.fetch_command("u", tmp_path, 720, False, 12)
    assert "--download-sections" not in reference.fetch_command("u", tmp_path, 720, False)
    monkeypatch.setattr(reference, "CERTS", tmp_path)            # a Mac: ffmpeg is told where the certificates are
    cmd = reference.fetch_command("u", tmp_path, 720, False, 12)
    assert cmd[cmd.index("--downloader-args") + 1] == f"ffmpeg_i:-ca_file {tmp_path}"
    monkeypatch.setattr(reference, "CERTS", tmp_path / "none")
    assert "--downloader-args" not in reference.fetch_command("u", tmp_path, 720, False, 12)


def filled(db, creators_n=6, pairs=4):
    """`creators_n` creators with `pairs` outliers and `pairs` ordinary videos each. Outliers carry a number
    three times in four; ordinary ones once in four. 'says you' is on half of each."""
    for n in range(creators_n):
        creator(db, n, [1000] * 3 + [30_000] * pairs + [1000] * (pairs + 4))
        for i in range(pairs):
            put(db, f"c{n}v{3 + i}", **{"a number said or shown": i != 0, "says you": i % 2 == 0, "opens on the lift": None, "hook type: bet": i == 1})
            put(db, f"c{n}v{3 + pairs + i}", **{"a number said or shown": i == 0, "says you": i % 2 == 0, "opens on the lift": None})
    db.commit()


def test_the_backtest_finds_the_trait_that_sits_on_outliers_and_not_the_one_on_both(db):
    filled(db)
    bt = hb.backtest(hb.studied(db))
    assert (bt["videos"], bt["outliers"], bt["ordinary"], bt["creators"]) == (48, 24, 24, 6)
    by = {r["trait"]: r for r in bt["traits"]}
    num, you = by["a number said or shown"], by["says you"]
    assert num["odds"] == 9.0 and num["solid"] and num["clear"] and num["low"] > 1 and (num["outliers_with"], num["ordinary_with"], num["creators"]) == (18, 6, 6)
    assert you["odds"] == 1.0 and you["solid"] and not you["clear"]
    assert not by["hook type: bet"]["solid"] and "opens on the lift" not in by          # too few; unknown everywhere
    text = hb.backtest_text(bt)
    assert " 9.00x" in text and "on 75% of outliers, 25% of ordinary; 24 videos, 6 creators  helps" in text and "(thin)" in text
    assert "(thin)" not in hb.backtest_text(bt, thin=False) and "No hooks studied" in hb.backtest_text(hb.backtest([]))


def test_a_big_channel_does_not_make_its_habit_look_like_a_winning_trait(db):
    # one creator says "you" in everything and has many outliers; inside that creator the trait tells nothing
    creator(db, 0, [1000] * 3 + [30_000] * 8 + [1000] * 12)
    for i in range(8):
        put(db, f"c0v{3 + i}", **{"says you": True})
    put(db, "c0v11", **{"says you": True})
    for n in range(1, 7):
        creator(db, n, [1000] * 3 + [30_000] + [1000] * 9)
        put(db, f"c{n}v3", **{"says you": n % 2 == 0})
        for i in (4, 5, 6):
            put(db, f"c{n}v{i}", **{"says you": i == 4})
    db.commit()
    you = hb.backtest(hb.studied(db))["traits"][0]
    assert you["outliers_with"] == 11 and you["ordinary_with"] == 7 and you["odds"] == 2.0       # all videos pooled would say 10x


def test_a_new_hook_is_scored_by_the_solid_traits_it_has_and_lacks(db):
    filled(db)
    bt = hb.backtest(hb.studied(db))
    good = hb.new_hook("I bet you 100 dollars I out-bench you", "", first_cut=1.0, lift_first=False)
    plain = hb.new_hook("This is my morning", "")
    assert good["a number said or shown"] and good["says you"] and good["first cut by 1.5 s"] and good["opens on the lift"] is False
    sg, sp = hb.score({**good, "hook type: bet": True}, bt), hb.score(plain, bt)
    assert sg["odds"] > 2.5 and sp["odds"] < 0.4 and sg["parts"][0]["trait"] == "a number said or shown" and "hook type: bet" in sg["thin"]
    text = hb.score_text(sg)
    assert "has: a number said or shown" in text and "48 hooks, 6 creators" in text and "not counted, too few videos yet" in text
    assert "lacks: a number said or shown" in hb.score_text(sp)
    assert "No score yet" in hb.score_text(hb.score(good, hb.backtest([])))
    closes = hb.new_hook("How many plates can I lift?", "", then="Six. Watch.")
    assert closes["loop 1 closes by 6 s"] is True and hb.new_hook("How many plates can I lift?", "")["loop 1 closes by 6 s"] is False


def test_outliers_read_in_full_give_their_hooks_for_free_and_the_commands_run(db, tmp_path, monkeypatch, capsys):
    creator(db, 1, [1000] * 6 + [40_000] + [1000] * 6)
    auto = outlierstudy.measure({"title": ""}, [{"start": 0.2, "end": 2, "text": "Can you beat me?"}])
    db.execute("INSERT INTO study VALUES ('youtube:c1v6', ?, NULL, NULL, ?)", (json.dumps(auto), TODAY.isoformat()))
    db.commit()
    assert hb.from_studies(db) == 1 and hb.from_studies(db) == 0
    assert hb.studied(db) == []                    # an outlier with no ordinary twin stays out of the backtest
    full = hb.studied(db, paired=False)
    assert full[0]["traits"]["a question in the hook"] and full[0]["traits"]["loop 1 closes by 6 s"] is None
    assert [v["id"] for v in hb.sample(db)][0] == "c1v6"          # no lift reading from a full study: its head is read again
    (tmp_path / "study").mkdir()
    (tmp_path / "study" / "w.json").write_text(json.dumps([{"start": 0.2, "end": 2, "text": "Can you beat me?"}, {"start": 4, "end": 5, "text": "Five reps."}]))
    assert hb._find("some/other/checkout/w.json", tmp_path) == tmp_path / "study" / "w.json" and hb._find("gone.json", tmp_path) is None
    monkeypatch.setenv("STYLEBRAIN_OUTLIERS", str(tmp_path))
    cli.main(["hook-backtest"])
    cli.main(["hook-backtest", "--unpaired"])
    cli.main(["hook-score", "--said", "Can you beat me?", "--first-cut", "1.2"])
    cli.main(["hook-study", "--dry"])
    out = capsys.readouterr().out
    assert "No hooks studied yet" in out and "1 hooks studied: 1 outliers and 0 ordinary" in out and "This hook: " in out and "No score yet" in out and "hooks to study" in out


def test_music_is_not_speech_and_old_rows_are_repaired_without_a_second_download(db):
    assert hb.spoken("!") == "" and hb.spoken("[Music]") == "" and hb.spoken("♪ Music ♪") == "" and hb.spoken("*laughs* Let's go, Lucy!") == "Let's go Lucy"
    assert hb.speech_traits("Music", 0.1) == {"speaks in the first second": False, "nothing said in the first 3 s": True, "6 words or fewer said in 3 s": False}
    assert hb.speech_traits("How many pull-ups can you do?", 0.2)["6 words or fewer said in 3 s"]
    creator(db, 1, [1000] * 6 + [40_000] + [1000] * 6)
    old = {"speaks in the first second": True, "nothing said in the first 3 s": False, "6 words or fewer said in 3 s": True, "says you": False}
    db.execute("INSERT INTO hooks VALUES ('youtube:c1v6', ?, ?, 'head', ?)", (json.dumps(old), json.dumps({"hook_said": "!", "first_word_at": 0.0}), TODAY.isoformat()))
    db.commit()
    assert hb.repair(db) == 1 and hb.repair(db) == 0
    t = hb.studied(db)[0]["traits"]
    assert t["nothing said in the first 3 s"] is True and t["speaks in the first second"] is False and t["says you"] is False


def test_the_score_counts_only_clear_traits_and_one_of_two_names_for_the_same_fact():
    row = lambda name, a, c, clear=True: {"trait": name, "solid": True, "clear": clear, "outliers_with": a, "outliers": 40, "ordinary_with": c, "ordinary": 40}   # noqa: E731
    bt = {"videos": 80, "creators": 10, "traits": [row("first cut by 1.5 s", 30, 10), row("no cut in the first 3 s", 12, 28), row("says you", 22, 18, clear=False)]}
    s = hb.score({"first cut by 1.5 s": True, "no cut in the first 3 s": False, "says you": True}, bt)
    assert [p["trait"] for p in s["parts"]] == ["first cut by 1.5 s"] and s["odds"] == s["parts"][0]["ratio"]


def test_a_failed_read_leaves_no_files_and_a_failed_download_is_tried_once_more(db, tmp_path, monkeypatch):
    from stylebrain import reference
    creator(db, 1, [1000] * 6 + [40_000] + [1000] * 6)
    v = {"key": "youtube:c1v6", "id": "c1v6", "url": "u", "title": "t"}

    def fetch(url, dest, **kw):
        f = tmp_path / "work" / "c1v6.mp4"
        f.write_bytes(b"x")
        return f

    def transcribe(video, out):
        out.write_text(json.dumps([{"word": "Go", "start": 0.1, "end": 0.3}]))

    def build(video, **kw):
        raise hb.universe.EditError("no frame at 11.98s")

    with pytest.raises(hb.universe.EditError):
        hb.study_one(db, v, tmp_path / "work", fetch=fetch, transcribe=transcribe, build=build)
    assert list((tmp_path / "work").iterdir()) == []
    calls = []

    def flaky(url, dest, **kw):
        calls.append(kw.get("seconds"))
        if len(calls) == 1:
            raise hb.universe.EditError("ffmpeg exited with code 8")
        return "ok.mp4"

    monkeypatch.setattr(reference, "fetch", flaky)
    monkeypatch.setattr(hb, "RETRY_PAUSE", 0)
    assert hb.head_fetch("u", tmp_path) == "ok.mp4" and calls == [hb.HEAD_S, hb.HEAD_S]

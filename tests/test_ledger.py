import json
import shutil
import subprocess

import pytest

np = pytest.importorskip("numpy")

from stylebrain import ledger, trials  # noqa: E402
from stylebrain.cli import main  # noqa: E402


def _post(led, pid, day, reach, **extra):
    p = ledger.post(led, pid)
    p.update({"type": "reel", "posted": f"2026-{day[:2]}-{day[2:]}T12:00"})
    p["results"].update({"reach": reach, "views": reach * 1.2, "shares": reach / 100, **extra})
    return p


@pytest.fixture
def led():
    """30 reels over a month. The ones with the clavicle hook (every sixth) are the biggest."""
    led = ledger.empty()
    ledger.add_asset(led, "hook_clip", "narrow clavicles", aid="h-clav")
    ledger.add_asset(led, "broll", "405 bench", aid="b-405")
    for n in range(30):
        pid = f"P{n:02d}"
        clav = n % 6 == 0
        _post(led, pid, f"10{n + 1:02d}", 100_000 + n if clav else 5_000 + 37 * ((n * 7) % 11))
        if clav:
            ledger.add_use(led, pid, "h-clav", at=0.0)
        if n % 2:
            ledger.add_use(led, pid, "b-405", at=6.0)
    return led


def test_add_use_sets_role_by_time(led):
    assert led["posts"]["P00"]["uses"][0]["role"] == "hook"
    assert led["posts"]["P01"]["uses"][0]["role"] == "body"
    with pytest.raises(ledger.LedgerError):
        ledger.add_use(led, "P01", "h-missing")


def test_standings_are_against_nearby_posts(led):
    st = ledger.standings(led, "reach")
    assert len(st) == 30
    assert st["P06"]["hit"] and st["P06"]["pct"] > 0.8
    assert not st["P01"]["hit"]
    assert sum(s["hit"] for s in st.values()) == 5


def test_record_shrinks_and_reports_luck(led):
    st = ledger.standings(led)
    r = ledger.asset_record(led, "h-clav", st, "hook")
    assert (r["uses"], r["hits"]) == (5, 5)
    assert r["hit_chance"] == 0.6               # shrunk: 6/10, not 100%
    assert r["luck"] < 0.001
    body = ledger.asset_record(led, "b-405", st, "body")
    assert body["hits"] == 0 and body["luck"] == 1


def test_one_lucky_use_is_not_a_rule(led):
    ledger.add_asset(led, "hook_text", "one shot wonder", aid="t-one")
    ledger.add_use(led, "P06", "t-one")
    r = ledger.asset_record(led, "t-one", ledger.standings(led), "hook")
    assert r["hit_chance"] < 0.4 and r["interval"][1] < 0.75


def test_predict_and_prescribe(led):
    p = ledger.predict(led, [("h-clav", "hook")])
    assert p["hit_chance"] > 0.5 and p["sure"] == "a hint"
    q = ledger.predict(led, [("b-405", "body")])
    assert q["hit_chance"] < p["hit_chance"]
    rx = ledger.prescribe(led)
    assert rx["use"][0]["asset"] == "h-clav"
    assert "Use" in ledger.format_prescribe(rx) and "h-clav" in ledger.format_report(ledger.report(led))


def test_fatigue_shows_as_a_falling_trend():
    led = ledger.empty()
    ledger.add_asset(led, "hook_clip", "tired", aid="h-tired")
    for n in range(40):
        _post(led, f"Q{n:02d}", f"10{n % 28 + 1:02d}" if n < 28 else f"11{n - 27:02d}", 1000 + n * 10)
    for k, n in enumerate(range(0, 40, 5)):     # used 8 times, each time on a weaker post
        led["posts"][f"Q{n:02d}"]["results"]["reach"] = 50_000 / (k + 1) ** 3
        ledger.add_use(led, f"Q{n:02d}", "h-tired")
    r = ledger.asset_record(led, "h-tired", ledger.standings(led), "hook")
    assert r["trend"] <= -0.05, r
    assert ledger.prescribe(led)["tired"]


def test_import_export_reads_instagram_columns(tmp_path):
    csv = tmp_path / "ig.csv"
    csv.write_text('"Post ID",Description,"Duration (sec)","Publish time",Permalink,"Post type",Views,Reach,Likes,'
                   'Shares,Follows,Comments,Saves\n'
                   '1,"two\nlines",15,"01/16/2026 06:20",https://www.instagram.com/reel/AbC123x/,"IG reel",'
                   '2000,1500,40,4,1,2,3\n'
                   '2,photo,0,"01/17/2026 06:20",https://www.instagram.com/p/PhOto12/,"IG carousel",9,9,9,9,9,9,9\n')
    led = ledger.empty()
    assert ledger.import_export(led, csv) == ["AbC123x"]
    p = led["posts"]["AbC123x"]
    assert p["results"]["reach"] == 1500 and p["posted"] == "2026-01-16T06:20" and p["seconds"] == 15


def test_trials_become_posts_with_inherited_assets():
    led = ledger.empty()
    ledger.add_asset(led, "hook_clip", "clavicles", aid="h-clav")
    ledger.add_asset(led, "broll", "bench", aid="b-bench")
    rec = {"reel": "bench", "assets": {"hook": "h-old", "body": "b-bench"}, "variants": [
        {"id": "v1", "kind": "control", "assets": {}, "results": {"views": 900}, "seconds": 20,
         "url": "https://www.instagram.com/reel/XyZ987/"},
        {"id": "v2", "kind": "hook_clip", "assets": {"hook": "h-clav"}, "results": {"views": 3000}, "seconds": 21},
        {"id": "v3", "kind": "hook_text", "settings": {"text": "BENCH|405"}, "results": {}, "seconds": 20}]}
    with pytest.raises(ledger.LedgerError, match="h-old"):
        ledger.import_trials(led, [rec])
    ledger.add_asset(led, "hook_clip", "old hook", aid="h-old")
    got = ledger.import_trials(led, [rec])
    assert got == ["XyZ987", "bench/v2", "bench/v3"]
    v2 = {(u["asset"], u["role"]) for u in led["posts"]["bench/v2"]["uses"]}
    assert v2 == {("h-clav", "hook"), ("b-bench", "body")}
    assert "t-bench-405" in led["assets"]
    assert led["posts"]["bench/v2"]["type"] == "trial"
    pairs = ledger.trial_pairs(led, "views")
    assert pairs and pairs[0]["winner"] == "bench/v2"


# ---------------------------------------------------------------- fingerprints

def _frames(seed, n):
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 255, (ledger.H, ledger.W)).astype(float)
    return np.stack([np.clip(np.roll(base, k, axis=1) + rng.normal(0, 3, base.shape), 0, 255)
                     for k in range(n)]).astype(np.uint8)


def test_find_repeats_and_locate():
    hook = _frames(1, 8)                 # 2 s of a moving shot
    a = np.concatenate([hook, _frames(2, 20)])
    b = np.concatenate([_frames(3, 12), hook, _frames(4, 8)])
    c = np.concatenate([hook, _frames(5, 16)])
    d = _frames(6, 30)
    prints = {"A": a, "B": b, "C": c, "D": d}
    groups = ledger.find_repeats(prints)
    assert groups and groups[0]["posts"] == 3 and groups[0]["front"] == 2
    at = {u["post"]: u["at"] for u in groups[0]["uses"]}
    assert at == {"A": 0.0, "B": 3.0, "C": 0.0}
    found = {h["post"]: h["at"] for h in ledger.locate(hook, prints)}
    assert found == {"A": 0.0, "B": 3.0, "C": 0.0}


def test_a_still_room_is_not_a_reused_shot():
    still = np.repeat(_frames(7, 1), 12, axis=0)
    prints = {"A": np.concatenate([still, _frames(8, 8)]), "B": np.concatenate([_frames(9, 4), still])}
    assert ledger.find_repeats(prints) == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_cli_round_trip(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    clip = tmp_path / "AbC123x.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=108x192:r=30:d=3",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    main(["ledger-print", str(clip)])
    assert ledger.load_prints()["AbC123x"].shape[1:] == (ledger.H, ledger.W)
    main(["ledger-asset", "hook_clip", "test pattern", "--id", "h-test", "--video", str(clip), "--start", "0",
          "--end", "2"])
    main(["ledger-scan"])
    assert "AbC123x" in capsys.readouterr().out
    assert json.loads((tmp_path / "library/ledger/ledger.json").read_text())["posts"]["AbC123x"]["uses"]
    main(["ledger-report"])
    assert "Hook ledger" in capsys.readouterr().out


# ---------------------------------------------------------------- trial versions with a hook clip

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_hook_clip_version_renders_and_resolves_asset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def clip(name, colour, secs, size="108x192"):
        out = tmp_path / name
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s={size}:r=30:d={secs}",
                        "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}", "-pix_fmt", "yuv420p", "-shortest",
                        str(out)], check=True)
        return out

    reel, hook = clip("reel.mp4", "blue", 4), clip("hook.mp4", "red", 3, "216x384")
    led = ledger.empty()
    ledger.add_asset(led, "hook_clip", "red hook", aid="h-red", video=str(hook), start=0.5, end=1.5)
    ledger.save(led)
    spec = {"reel": "r", "video": str(reel), "assets": {"hook": "h-blue"}, "variants": [
        {"kind": "control"}, {"kind": "hook_clip", "clip": "h-red"},
        {"kind": "hook_clip", "clip": str(hook), "clip_end": 1.0, "mode": "over"}]}
    assert not trials.check_spec(trials.resolve_assets(spec))
    rec = trials.make(spec, log=lambda *_: None)
    v2, v3 = rec["variants"][1], rec["variants"][2]
    assert abs(v2["seconds"] - 5.0) < 0.15 and v2["assets"] == {"hook": "h-red"}
    assert abs(v3["seconds"] - 4.0) < 0.15
    from stylebrain import media
    r, g, b = media.read_frame(v2["file"], 0.3, width=16).reshape(-1, 3).mean(axis=0)
    assert r > 150 and b < 90
    r, g, b = media.read_frame(v2["file"], 2.0, width=16).reshape(-1, 3).mean(axis=0)
    assert b > 150 and r < 90
    assert rec["assets"] == {"hook": "h-blue"}


# ---- recipes in, every metric together, formulas

def _recipe(rid, **extra):
    return {"id": rid, "made": "2026-11-29", "template": "one-cue", "series": "one-cue", "length": 21.0, "steps": [["new"]],
            "hook": {"line": "STOP DOING / THIS", "type": "mistake", "clip": "footage/bench_405.mp4", "spoken": "So on Mondays"},
            "song": {"id": "s-night-drive", "url": "https://youtu.be/x"}, "assets": {}, **extra}


def test_a_recipe_becomes_a_post_with_its_hook_and_song():
    led = ledger.empty()
    assert ledger.import_recipes(led, [_recipe("cue-1-v3")]) == ["cue-1-v3"]
    p = led["posts"]["cue-1-v3"]
    assert p["template"] == "one-cue" and p["hook_type"] == "mistake" and p["seconds"] == 21.0
    assert {(u["asset"], u["role"]) for u in p["uses"]} == {
        ("h-bench-405", "hook"), ("t-stop-doing-this", "hook"), ("l-so-on-mondays", "hook"), ("a-night-drive", "body")}
    ledger.import_recipes(led, [_recipe("cue-1-v3")])            # again: nothing doubles
    assert len(led["posts"]["cue-1-v3"]["uses"]) == 4


def test_a_recipe_with_asset_ids_uses_them():
    led = ledger.empty()
    ledger.add_asset(led, "hook_clip", "narrow clavicles", aid="h-clav")
    r = _recipe("bench-v4", assets={"hook": ["t-steal-my-bench-program", "h-clav"], "spoken": "l-so-on-mondays",
                                    "body": "b-original-body", "sound": "a-deathmatch"})
    ledger.import_recipes(led, [r])
    uses = {(u["asset"], u["role"]) for u in led["posts"]["bench-v4"]["uses"]}
    assert uses == {("t-steal-my-bench-program", "hook"), ("h-clav", "hook"), ("l-so-on-mondays", "hook"),
                    ("b-original-body", "body"), ("a-deathmatch", "body")}
    assert led["assets"]["h-clav"]["about"] == "narrow clavicles" and led["assets"]["b-original-body"]["kind"] == "broll"


def test_posted_files_the_recipe_under_its_shortcode_and_keeps_results():
    led = ledger.empty()
    ledger.import_recipes(led, [_recipe("cue-1-v3")])
    ledger.post(led, "DdTBfWlJ_hQ")["results"]["reach"] = 9000      # the export came first
    assert ledger.posted(led, "cue-1-v3", "https://www.instagram.com/reel/DdTBfWlJ_hQ/", when="2026-11-30T18:00") == "DdTBfWlJ_hQ"
    p = led["posts"]["DdTBfWlJ_hQ"]
    assert "cue-1-v3" not in led["posts"] and p["recipe"] == "cue-1-v3" and p["results"]["reach"] == 9000 and len(p["uses"]) == 4
    ledger.import_recipes(led, [_recipe("cue-1-v3", angle="short")])   # a later save lands on the same post
    assert led["posts"]["DdTBfWlJ_hQ"]["angle"] == "short" and "cue-1-v3" not in led["posts"]
    with pytest.raises(ledger.LedgerError):
        ledger.posted(led, "nope", "https://www.instagram.com/reel/AAAAAAA/")


def test_viral_is_every_metric_together(led):
    for n, (pid, p) in enumerate(sorted(led["posts"].items())):
        p["results"].update({"likes": 10, "comments": 1, "saves": 1, "follows": 0})
    star = sorted(led["posts"])[3]                      # ordinary reach, but everyone follows and comments
    led["posts"][star]["results"].update({"likes": 900, "comments": 90, "saves": 90, "follows": 60})
    stand = ledger.standings(led, "viral")
    assert stand[star]["hit"] and stand[star]["pct"] > 0.9
    assert len(stand) == len(ledger.standings(led, "reach"))


def test_formulas_count_hits_by_template(led):
    for n, pid in enumerate(sorted(led["posts"])):
        led["posts"][pid]["template"] = "clav-front" if n % 6 == 0 else "plain"
    ledger.post(led, "not-posted-yet")["template"] = "clav-front"
    g = ledger.group_records(led, "template", "reach")
    top = g["groups"][0]
    assert top["name"] == "clav-front" and top["hits"] == top["posts"] == 5 and top["waiting"] == 1 and not top["enough"]
    plain = g["groups"][1]
    assert plain["name"] == "plain" and plain["hits"] < plain["posts"] / 2
    assert "clav-front" in ledger.format_groups(g)


def test_ledger_recipes_command(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "exports").mkdir()
    (tmp_path / "exports" / "cue-1-v3.recipe.json").write_text(json.dumps(_recipe("cue-1-v3")))
    (tmp_path / "exports" / "set.json").write_text(json.dumps({"reel": "bench", "recipes": [_recipe("bench-v1"), _recipe("bench-v2")]}))
    (tmp_path / "exports" / "other.json").write_text("{}")
    main(["ledger-recipes"])
    assert "3 recipes in the ledger" in capsys.readouterr().out
    main(["ledger-posted", "bench-v2", "https://www.instagram.com/reel/DdTBfWlJ_hQ/", "--trial"])
    assert ledger.load()["posts"]["DdTBfWlJ_hQ"]["type"] == "trial"
    main(["ledger-formulas", "--by", "series"])
    assert "one-cue" in capsys.readouterr().out


def test_posted_link_reaches_the_video_record_and_weights_come_from_the_viral_lens(tmp_path, monkeypatch):
    from stylebrain import intent, record
    assert ledger.viral_weights() == {m: float(w) for m, w in intent.get("viral")["outcome"].items()}
    assert "views" not in ledger.viral_weights()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "exports").mkdir()
    (tmp_path / "exports" / "cue-1-v3.recipe.json").write_text(json.dumps(_recipe("cue-1-v3")))
    record.save(record.from_recipe(_recipe("cue-1-v3")))
    main(["ledger-recipes"])
    main(["ledger-posted", "cue-1-v3", "https://www.instagram.com/reel/DdTBfWlJ_hQ/", "--when", "2026-11-30T18:00"])
    posts = record.load("cue-1-v3")["posts"]
    assert len(posts) == 1 and posts[0]["shortcode"] == "DdTBfWlJ_hQ" and posts[0]["posted"] == "2026-11-30T18:00"


def test_viral_ranks_totals_and_pull_ranks_per_viewer(led):
    """His choice (29 Nov 2026): size is the main score, pull is shown beside it."""
    from stylebrain import intent
    assert intent.basis() == "totals" and ledger.viral_basis() == "totals"
    for p in led["posts"].values():
        p["results"].update({"likes": p["results"]["reach"] * 0.03, "comments": 2, "saves": 3, "follows": 1})
    big, small = "P00", "P03"                           # P00: 100k reach, shallow. P03: small, lands hard
    led["posts"][big]["results"].update({"likes": 2000, "comments": 40, "saves": 60, "follows": 30, "shares": 900})
    led["posts"][small]["results"].update({"likes": 900, "comments": 30, "saves": 50, "follows": 20, "shares": 60})
    size, pull = ledger.standings(led, "viral"), ledger.standings(led, "pull")
    assert size[big]["pct"] > size[small]["pct"] and size[big]["hit"]
    assert pull[small]["pct"] > pull[big]["pct"] and pull[small]["hit"]
    for pid in led["posts"]:
        led["posts"][pid]["template"] = "t"
    row = ledger.group_records(led, "template", "viral")["groups"][0]
    assert row["pull_hits"] is not None and "pull" in ledger.format_groups(ledger.group_records(led, "template", "viral"))

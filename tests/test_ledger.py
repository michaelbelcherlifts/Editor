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

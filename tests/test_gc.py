import os
import time

from stylebrain import gc, machine

OLD = time.time() - 30 * gc.DAY


def _file(path, size=10, age=OLD):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    os.utime(path, (age, age))
    return path


def _settings(tmp_path):
    return gc.Settings(roots=[str(tmp_path / "my-reels")])


def _paths(found):
    return {os.path.basename(v.path) for v in found}


def test_in_progress_reel_loses_only_check_stills_and_old_versions(tmp_path):
    reel = tmp_path / "my-reels" / "squat"
    keep = [_file(reel / "C0162.MP4"), _file(reel / "plan_v4.json"), _file(reel / "layers" / "bg_v2.mov"),
            _file(reel / "him.mp4"), _file(reel / "words" / "C0162.words.json")]
    go = [_file(reel / "chk" / "a.jpg"), _file(reel / "comp_12.jpg"), _file(reel / "layers" / "bg_v1.mov"),
          _file(reel / "mattes.npy")]
    found = gc.garbage(gc.sweep(_settings(tmp_path)))
    assert _paths(found) == {p.name for p in go}
    assert not _paths(found) & {p.name for p in keep}


def test_finished_reel_keeps_export_footage_and_text(tmp_path):
    reel = tmp_path / "my-reels" / "xbow"
    keep = [_file(reel / "export" / "XBow 4K Instagram.mp4"), _file(reel / "C0145.MP4"), _file(reel / "plan.json"),
            _file(reel / "library" / "card.png"), _file(reel / "song" / "track-final.mp4"),
            _file(reel / "dl" / "MHtJ04mBTNw.mp4"), _file(reel / "bgsrc" / "snow.mp4")]
    go = [_file(reel / "him.mp4"), _file(reel / "layers" / "s4k_bg.mov"), _file(reel / "voice.wav")]
    report = gc.sweep(_settings(tmp_path))
    assert report["reels"]["xbow"]["finished"]
    assert _paths(gc.garbage(report)) == {p.name for p in go}
    assert all(p.exists() for p in keep)


def test_new_files_and_drt_media_are_kept(tmp_path):
    reel = tmp_path / "my-reels" / "595"
    used = _file(reel / "steady" / "p1_v1.mov")
    _file(reel / "steady" / "p1_v2.mov")
    _file(reel / "chk" / "fresh.jpg", age=time.time())
    (reel / "tl.drt").write_text(f"<Media>{used.resolve()}</Media>")
    assert gc.garbage(gc.sweep(_settings(tmp_path))) == []


def test_locked_and_held_reels_are_left_alone(tmp_path):
    _file(tmp_path / "my-reels" / "talking-head" / "chk" / "a.jpg")
    _file(tmp_path / "my-reels" / "other" / "chk" / "a.jpg")
    machine._write({"edit": "talking-head", "since": machine._now()})
    s = _settings(tmp_path)
    s.hold = ["other"]
    report = gc.sweep(s)
    assert set(report["skipped"]) == {"talking-head", "other"}
    assert gc.garbage(report) == []


def test_delete_stays_inside_roots_and_logs(tmp_path):
    reel = tmp_path / "my-reels" / "r"
    _file(reel / "chk" / "a.jpg", size=100)
    outside = _file(tmp_path / "elsewhere.jpg")
    s = _settings(tmp_path)
    found = gc.garbage(gc.sweep(s)) + [gc.Verdict(str(outside), 10, "test", True)]
    assert gc.delete(found, s.roots) == 100
    assert outside.exists() and not (reel / "chk").exists() and reel.exists()
    assert "check still" in gc.log_path().read_text()


def test_auto_off_by_default_deletes_nothing_on_release(tmp_path):
    assert gc.after_release("anything") == ""


def test_release_never_deletes_even_with_auto_on(tmp_path, monkeypatch):
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"x" * 10)
    monkeypatch.setattr(gc, "load", lambda: gc.Settings(roots=[str(tmp_path)], auto=True))
    monkeypatch.setattr(gc, "sweep", lambda s, only=None: {"reels": {}, "skipped": {}})
    monkeypatch.setattr(gc, "garbage", lambda report: [gc.Verdict(str(junk), 10, "check still", True)])
    monkeypatch.setattr(gc, "delete", lambda *a, **k: (_ for _ in ()).throw(AssertionError("deleted on release")))
    said = gc.after_release("anything")
    assert "Nothing was deleted" in said and "his yes" in said and junk.exists()

"""Dashboard data carried between a computer and the shared folder: nothing lives on one computer only."""
import json
import os

import pytest

from stylebrain import assets, dashdata, research
from stylebrain.edl import EditError


def put(base, rel, text, age=0):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if age:
        t = p.stat().st_mtime - age
        os.utime(p, (t, t))
    return p


def test_push_then_pull_gives_another_computer_everything(tmp_path):
    a, b, shared = tmp_path / "a", tmp_path / "b", tmp_path / "shared"
    put(a, "library/dashboard/accounts.json", '{"instagram": []}')
    put(a, "library/dashboard/effects/hook-slam.mp4", "clip")
    put(a, "library/dashboard/effects/_stand-in-example-a.mp4", "scratch")
    put(a, "library/dashboard/sprites/25.png", "sprite")                   # fetched again at start, never carried
    put(a, "library/trends/2026-12-05-s1.md", "# report")
    put(a, "library/ledger/ledger.json", "{}")
    put(a, "library/content/plan.json", "{}")                               # plan-sync owns the plan
    r = dashdata.push(shared, a)
    assert sorted(r["sent"]) == ["library/dashboard/accounts.json", "library/dashboard/effects/hook-slam.mp4", "library/ledger/ledger.json",
                                 "library/trends/2026-12-05-s1.md"]
    assert dashdata.push(shared, a) == {"sent": [], "same": 4, "kept": []}
    got = dashdata.pull(shared, b)
    assert len(got["new"]) == 4 and (b / "library/dashboard/effects/hook-slam.mp4").read_text() == "clip"
    assert not (b / "library/dashboard/sprites").exists() and not (b / "library/content").exists()
    assert dashdata.pull(shared, b)["same"] == 4
    assert dashdata.status(shared, b) == {"only_here": [], "only_there": [], "differ": [], "same": 4, "bytes": dashdata.status(shared, b)["bytes"]}


def test_the_newer_copy_wins_and_the_replaced_one_is_kept(tmp_path):
    a, b, shared = tmp_path / "a", tmp_path / "b", tmp_path / "shared"
    put(a, "library/dashboard/accounts.json", "new")
    put(b, "library/dashboard/accounts.json", "old", age=3600)
    put(b, "library/dashboard/posted.json", "mine")
    dashdata.push(shared, a)
    assert dashdata.pull(shared, b, dry=True)["replaced"] == ["library/dashboard/accounts.json"]
    assert (b / "library/dashboard/accounts.json").read_text() == "old"
    r = dashdata.pull(shared, b)
    assert (b / "library/dashboard/accounts.json").read_text() == "new"
    kept = list((b / "library/dashboard/replaced").rglob("accounts.json"))
    assert len(kept) == 1 and kept[0].read_text() == "old" and r["aside"]
    put(b, "library/dashboard/accounts.json", "newest")
    assert dashdata.pull(shared, b)["mine_newer"] == ["library/dashboard/accounts.json"]
    put(a, "library/dashboard/accounts.json", "stale", age=7200)
    dashdata.push(shared, b)
    assert dashdata.push(shared, a)["kept"] == ["library/dashboard/accounts.json"]            # a must pull first
    assert (shared / "library/dashboard/accounts.json").read_text() == "newest"


def test_logs_are_joined_and_the_media_library_is_merged(tmp_path):
    a, b, shared = tmp_path / "a", tmp_path / "b", tmp_path / "shared"
    research.log("growth", "found a", at="2026-12-01T10:00+00:00", base=a)
    research.log("burner", "found b", at="2026-12-02T10:00+00:00", base=b)
    photo = put(a, "shoe.jpg", "picture")
    assets.add(photo, kind="still", type="shoes", title="Lifting shoe", base=a)
    dashdata.push(shared, a)
    r = dashdata.pull(shared, b)
    assert [x["summary"] for x in research.load(b)] == ["found a", "found b"]
    assert r["assets"]["assets"] == 1 and [x["title"] for x in assets.load(b)] == ["Lifting shoe"]
    dashdata.push(shared, b)
    assert [x["summary"] for x in json.loads((shared / "library/research/runs.json").read_text())] == ["found a", "found b"]
    assert dashdata.pull(shared, a)["replaced"] == ["library/research/runs.json"] and len(research.load(a)) == 2


def test_zips_carry_the_shared_folder_in_small_parts(tmp_path):
    a, shared, back = tmp_path / "a", tmp_path / "shared", tmp_path / "back"
    for k in range(4):
        put(a, f"library/dashboard/effects/fx-{k}.mp4", "x" * 400_000)
    dashdata.push(shared, a)
    zips = dashdata.pack(shared, tmp_path / "zips", max_mb=1.0)
    assert len(zips) == 2 and all(z.stat().st_size < 1.1e6 for z in zips)
    assert dashdata.unpack(zips, back) == 5 and len(dashdata.pull(back, tmp_path / "b")["new"]) == 4
    with pytest.raises(EditError):
        dashdata.pull(tmp_path / "nothing", a)
    with pytest.raises(EditError):
        dashdata.pack(tmp_path / "nothing", tmp_path / "zips")


def test_a_manifest_cannot_write_outside_the_carried_folders(tmp_path):
    shared, b = tmp_path / "shared", tmp_path / "b"
    put(shared, "library/dashboard/accounts.json", "ok")
    put(shared, "src/evil.py", "bad")
    row = {"sha1": "x", "at": "2026-12-01T00:00:00+00:00", "size": 2}
    put(shared, "manifest.json", json.dumps({"files": {"library/dashboard/accounts.json": row, "src/evil.py": row, "../out.json": row}}))
    assert dashdata.pull(shared, b)["new"] == ["library/dashboard/accounts.json"] and not (b / "src").exists()

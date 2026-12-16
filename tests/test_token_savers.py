"""glance (a render checked by script) and plansync (the plan without the whole file)."""

import datetime as dt
import json
import zipfile

import numpy as np
import pytest

from stylebrain import glance, plansync
from stylebrain.content import Plan
from stylebrain.edl import EditError


def video(shots):
    """Thumbnails of a made-up video: (grey level, frames) per shot, with a little texture."""
    out = []
    for level, n in shots:
        f = np.full((n, 64, 36), level, np.float32)
        f[:, ::8, :] += 0.05
        out.append(f)
    return np.concatenate(out)


def test_shots_are_found_with_their_brightness():
    found = glance.shots(video([(0.2, 10), (0.7, 15), (0.02, 5)]))
    assert [(s["start"], s["end"]) for s in found] == [(0.0, 2.0), (2.0, 5.0), (5.0, 6.0)]
    assert found[2]["bright"] < 0.06 < found[0]["bright"]


def test_only_the_changed_stretch_is_named():
    old = video([(0.2, 20), (0.7, 20)])
    new = old.copy()
    new[12:15, 40:60, :] = 1.0                       # a caption fixed between 2.4 and 3.0 s
    d = glance.changed(old, new)
    assert d["spans"] == [(2.4, 3.0)] and d["length_change"] == 0 and d["moved_at"] is None
    assert glance.changed(old, old.copy())["spans"] == []


def test_a_trim_does_not_make_everything_after_it_read_as_changed():
    old = video([(0.2, 20), (0.5, 10), (0.8, 20)])
    new = np.concatenate([old[:20], old[25:]])       # one second cut out at 4.0 s
    d = glance.changed(old, new)
    assert d["length_change"] == -1.0 and 4.0 <= d["moved_at"] <= 5.0     # the cut is inside a still shot, so it shows where the shot ends
    assert d["changed_share"] < 0.05
    r = {"file": "v2.mp4", "seconds": 9.0, "shots": glance.shots(new), "dark": [], "against": {"file": "v1.mp4", **d}}
    assert "no frame differs" in glance.text(r) or "shorter" in glance.text(r)


def plan_in(tmp_path):
    p = Plan(tmp_path)
    p.add_idea("Day 1 of stat maxing: the drug test", "strength", hook="I got drug tested at 6 AM", source="own")
    p.add_idea("What I eat to bulk to 90 kg", "life", note="meal prep, calories")
    p.add_idea("Lock picking in under a minute", "life", source="trend")
    p.save()
    return p


def test_idea_find_names_a_near_duplicate(tmp_path):
    p = plan_in(tmp_path)
    assert "i2" in plansync.find_text(p, "what I eat on a bulk") and "is close" in plansync.find_text(p, "what I eat bulk 90")
    assert plansync.find_text(p, "FPV drone crash").startswith("Nothing in the 3 ideas")
    with pytest.raises(EditError):
        plansync.find(p, "a")


def test_plan_brief_is_short_and_names_no_file_to_open(tmp_path):
    p = plan_in(tmp_path)
    text = plansync.brief(p, today=dt.date(2026, 12, 7))
    assert "3 ideas (last id i3)" in text and "Next 14 days: 0 posts." in text and "Do not open plan.json" in text
    assert len(text.splitlines()) < 20


def test_push_backs_up_into_one_zip_and_refuses_a_plan_someone_else_changed(tmp_path):
    shared, base = tmp_path / "shared", tmp_path / "work"
    shared.mkdir(); base.mkdir()
    (shared / "plan.json").write_text(json.dumps({"ideas": [1]}))
    local = base / "plan.json"
    plansync.pull(local, shared, base)
    local.write_text(json.dumps({"ideas": [1, 2]}))
    assert "pushed the plan" in plansync.push(local, shared, base, label="growth r70")
    assert json.loads((shared / "plan.json").read_text()) == {"ideas": [1, 2]}
    with zipfile.ZipFile(shared / plansync.ZIP) as z:
        (name,) = z.namelist()
        assert "growth-r70" in name and json.loads(z.read(name)) == {"ideas": [1]}
    (shared / "plan.json").write_text(json.dumps({"ideas": [1, 2, 99]}))          # another round wrote to it
    local.write_text(json.dumps({"ideas": [1, 2, 3]}))
    with pytest.raises(EditError, match="changed since this copy was pulled"):
        plansync.push(local, shared, base)
    assert json.loads((shared / "plan.json").read_text()) == {"ideas": [1, 2, 99]}
    assert "nothing to push" in plansync.push(shared / "plan.json", shared, base)


def test_pack_moves_loose_backups_into_the_zip_only_after_reading_them_back(tmp_path):
    for n in range(3):
        (tmp_path / f"plan.before-r{n}.json").write_text(json.dumps({"round": n}) * 50)
    (tmp_path / "plan.json").write_text("{}")
    said = plansync.pack(tmp_path)
    assert "packed 3 loose backups" in said and "removed 3" in said
    assert sorted(p.name for p in tmp_path.iterdir()) == ["plan-backups.zip", "plan.json"]
    with zipfile.ZipFile(tmp_path / plansync.ZIP) as z:
        assert sorted(z.namelist()) == ["plan.before-r0.json", "plan.before-r1.json", "plan.before-r2.json"]
        assert z.read("plan.before-r2.json").decode() == json.dumps({"round": 2}) * 50
    assert plansync.pack(tmp_path) == "no loose plan.before files to pack"


def test_old_backups_are_pruned_from_the_zip(tmp_path):
    for n in range(5):
        plansync.backup(tmp_path, b"{}", f"r{n}", keep=3, name=f"plan.{n}.json")
    with zipfile.ZipFile(tmp_path / plansync.ZIP) as z:
        assert len(z.namelist()) == 3

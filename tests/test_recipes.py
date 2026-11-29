import json

import pytest

from stylebrain import recipes
from stylebrain.cli import main
from stylebrain.edl import EditError
from stylebrain.store import Store


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["new", "demo", "--source", "/v/a.mov", "--fps", "30", "--frames", "600"])
    main(["cut", "2", "4"])
    main(["cut", "10", "12"])
    return Store("demo")


def test_steps_are_the_commands_that_were_run(project):
    assert recipes.steps(project) == [["new", "{project}", "--source", "/v/a.mov", "--fps", "30", "--frames", "600"],
                                      ["cut", "2", "4"], ["cut", "10", "12"]]


def test_an_undone_command_is_left_out(project):
    main(["undo"])
    main(["cut", "5", "6"])
    assert [s[:3] for s in recipes.steps(project)][1:] == [["cut", "2", "4"], ["cut", "5", "6"]]


def test_the_project_flag_is_not_part_of_a_step(project):
    main(["-p", "demo", "cut", "0", "1"])
    assert recipes.steps(project)[-1] == ["cut", "0", "1"]


def test_build_reads_the_edit(project):
    recipes.set_meta(project, goal="follows", intent="follows", hook_line="THIS ONE CUE", hook_type="how-to", hook_clip="h-bench-405")
    r = recipes.build(project, today="2026-11-29")
    assert r["id"] == "demo-v3" and r["made"] == "2026-11-29"
    assert r["source"]["files"] == ["/v/a.mov"] and r["length"] == 16.0
    assert [b["source_in"] for b in r["structure"]] == [0.0, 4.0, 14.0] and r["cuts"] == [2.0, 10.0]
    assert r["opening"] == {"source": "/v/a.mov", "in": 0.0, "out": 2.0}
    assert r["pace"] == {"shots": 3, "cuts_per_minute": 7.5}
    assert r["goal"] == "follows" and r["intent"] == "follows" and r["hook"]["line"] == "THIS ONE CUE" and r["assets"] == {"hook": ["h-bench-405"]}
    assert len(r["steps"]) == 3 and r["song"] is None
    with pytest.raises(EditError, match="no field"):
        recipes.set_meta(project, colour="red")


def test_save_says_what_a_remix_changed(project, tmp_path):
    first = recipes.save(project, out=tmp_path / "exports" / "a.recipe.json")
    parent = json.loads(first.read_text())
    main(["cut", "0", "1"])
    recipes.set_meta(project, parent=parent["id"], angle="short")
    child = json.loads(recipes.save(project, out=tmp_path / "exports" / "b.recipe.json").read_text())
    assert child["parent"] == "demo-v3"
    assert set(child["changed"]) == {"angle", "opening", "structure", "cuts", "length", "pace"}


def test_replay_rebuilds_the_same_edit_with_new_footage(project, tmp_path, capsys):
    path = recipes.save(project, out=tmp_path / "r.recipe.json")
    main(["recipe-run", str(path), "again", "--swap", "/v/a.mov=/v/b.mov"])
    old, new = Store("demo").load(), Store("again").load()
    assert [(s.src_in, s.src_out) for s in new.segments] == [(s.src_in, s.src_out) for s in old.segments]
    assert {s.source for s in new.segments} == {"/v/b.mov"}
    assert recipes.meta(Store("again"))["parent"] == "demo-v3"
    assert "rebuilt from demo-v3 in 3 steps" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["recipe-run", str(path), "again"])


def test_replay_fills_the_end_of_the_edit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    recipe = {"id": "repost-v4", "steps": [["new", "{project}", "--source", "/v/a.mov", "--fps", "30", "--frames", "600"],
                                           ["cut", 8.2, "{source_end}"], ["cut", 0, 4.5], ["placement-check"],
                                           ["export", "out.mp4"]]}
    ran = []

    def run(argv):
        ran.append(argv)
        main(argv)
    assert recipes.replay(recipe, "p2", run, log=lambda line: None) == 3
    assert ran[1] == ["-p", "p2", "cut", "8.2", "20.000"]
    edit = Store("p2").load()
    assert edit.duration / edit.fps == pytest.approx(3.7, abs=0.04)


def test_reads_a_reels_set_of_recipes(tmp_path):
    f = tmp_path / "recipe.json"
    f.write_text(json.dumps({"reel": "bench", "recipes": [{"id": "v1", "steps": []}, {"id": "v2", "steps": [["cut", 0, 1]]}]}))
    assert [r["id"] for r in recipes.read(f)] == ["v1", "v2"]
    assert recipes.find("v2", [tmp_path])["steps"] == [["cut", 0, 1]]
    (tmp_path / "x.json").write_text("{}")
    with pytest.raises(EditError, match="not a recipe"):
        recipes.read(tmp_path / "x.json")


def test_commands(project, tmp_path, capsys):
    main(["recipe-set", "--goal", "reach", "--hook-line", "405 FOR REPS", "--hypothesis", "the number stops the scroll"])
    main(["recipe-save", "--out", str(tmp_path / "x.recipe.json")])
    out = capsys.readouterr().out
    assert "hook: 405 FOR REPS" in out and "3 steps" in out
    main(["recipe-show", str(tmp_path / "x.recipe.json"), "--steps"])
    assert "cut 2 4" in capsys.readouterr().out

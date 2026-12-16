import json
import sys

import pytest
from fake_resolve import Project, Resolve

from stylebrain import resolve_builder, resolve_health, stages
from stylebrain.cli import main
from stylebrain.edl import EditError
from stylebrain.store import Store

LINES = [
    {"text": "I gained two inches for my deadlift", "source": "/v/C0128.MP4", "start": 2.0, "end": 4.0, "section": "hook"},
    {"text": "let me tell you why", "source": "/v/C0128.MP4", "start": 10.0, "end": 11.5},
    {"text": "this is science", "source": "/v/C0129.MP4", "start": 1.0, "end": 2.0},
    {"text": "absolutely", "source": "/v/C0129.MP4", "start": 2.5, "end": 3.0},          # half a second on: one clip
    {"text": "trust me", "source": "/v/C0129.MP4", "start": 20.0, "end": 21.0, "join": True},
]


@pytest.fixture
def reel(tmp_path, monkeypatch):
    """A takes plan, and Resolve reachable from the commands."""
    monkeypatch.chdir(tmp_path)
    project = Project(fps="30")
    monkeypatch.setattr(resolve_builder, "connect", lambda *a, **k: Resolve(project))
    (tmp_path / "plan.json").write_text(json.dumps({"name": "boosters", "fps": 30, "lines": LINES,
                                                    "unmatched": ["oh, but"]}))
    return project


def layer(tmp_path, name, data=b"x" * 10):
    path = tmp_path / name
    path.write_bytes(data)
    return str(path)


# ---------------------------------------------------------------- stage 1

def test_plan_becomes_a_raw_cut_with_j_cuts_and_close_pieces_joined():
    edit = stages.edit_from_plan({"lines": LINES}, 30.0)
    assert [(s.src_in, s.src_out) for s in edit.segments] == [(60, 120), (300, 345), (30, 90), (600, 630)]
    assert [s.audio_shift for s in edit.segments] == [0, -5, -5, -3]      # 5 between lines, 3 inside a line
    assert stages.line_times(edit, LINES) == [(0, 60), (60, 105), (105, 135), (150, 165), (165, 195)]
    assert stages.line_at(edit, LINES, 140) == 3 and stages.line_at(edit, LINES, 151) == 4


def test_a_j_cut_never_asks_for_sound_before_the_start_of_a_clip():
    plan = {"lines": [dict(LINES[0]), {"text": "b", "source": "/v/x.mov", "start": 0.1, "end": 2}]}
    assert stages.edit_from_plan(plan, 30.0).segments[1].audio_shift == -3


def test_stage_takes_builds_a_timeline_with_a_marker_on_every_line(reel, capsys):
    main(["stage-takes", "plan.json"])
    out = capsys.readouterr().out
    assert "5 lines in 4 clips, 0:06.50 long" in out and "no clean take: oh, but" in out
    assert "5 line markers" in out and "3 J-cuts" in out and "all checked" in out
    assert "look-away check (gaze) is not installed" in out or "check " in out
    t = reel.current
    assert t.name == "boosters v1 stage 1 raw takes"
    assert t.GetTrackName("video", 1) == "Raw takes" and t.GetTrackName("audio", 1) == "Voice"
    marks = t.GetMarkers()
    assert sorted(marks) == [0, 60, 105, 150, 165]
    assert marks[0]["color"] == "Green" and marks[0]["name"] == "line 1: hook"
    assert marks[60]["note"] == "let me tell you why" and marks[60]["customData"] == stages.LINE
    assert sorted(i.GetStart() - 86400 for i in t.audio[1]) == [0, 55, 100, 162]     # the sound leads the picture
    assert Store("boosters").head() == 1 and stages.built(Store("boosters"))[t.name]["stage"] == 1


def test_stage_takes_builds_the_project_the_takes_command_made(reel, capsys):
    main(["stage-takes", "plan.json", "--no-build", "--name", "made"])
    store = Store("made")
    (stages.stage_dir(store) / "lines.json").unlink()
    # the marks `takes --new` writes: where each line is first heard, a J-cut's lead before its picture
    marks = [{"frame": 0, "text": "one"}, {"frame": 55, "text": "two"}, {"frame": 100, "text": "three"},
             {"frame": 162, "text": "four"}]
    (store.dir / "lines.json").write_text(json.dumps(marks))
    main(["stage-takes"])
    assert "4 lines in 4 clips" in capsys.readouterr().out
    t = reel.current
    assert sorted(t.GetMarkers()) == [0, 60, 105, 165] and t.GetMarkers()[105]["note"] == "three"
    assert t.name == "made v1 stage 1 raw takes"


def test_stage_takes_can_skip_resolve(reel, capsys):
    main(["stage-takes", "plan.json", "--no-build", "--name", "other"])
    assert "not built in Resolve" in capsys.readouterr().out
    assert reel.timelines == [] and Store("other").exists()


def test_a_plan_with_a_missing_time_is_refused(reel, tmp_path):
    (tmp_path / "bad.json").write_text(json.dumps({"lines": [{"text": "a", "source": "a.mov", "start": 1}]}))
    with pytest.raises(EditError, match="line 1"):
        stages.read_plan(tmp_path / "bad.json")
    (tmp_path / "rel.json").write_text(json.dumps([{"text": "a", "source": "a.mov", "in": 1, "out": 2}]))
    assert stages.read_plan(tmp_path / "rel.json")["lines"][0]["source"] == str(tmp_path / "a.mov")


# ----------------------------------------------------- layers and versions

def test_layers_are_copied_into_their_versions_folder_and_never_overwritten(reel, tmp_path, capsys):
    main(["stage-takes", "plan.json"])
    main(["stage-layer", "background", layer(tmp_path, "snow.mov", b"one"), "--length", "6.5"])
    main(["stage-layer", "cutout", layer(tmp_path, "line2.mov"), "--line", "2", "--length", "1.5", "--no-scan"])
    store = Store("boosters")
    kept = stages.stage_dir(store) / "v1" / "background" / "snow.mov"
    assert kept.read_bytes() == b"one" and not (kept.stat().st_mode & 0o222)        # read-only
    main(["stage-build", "2"])
    out = capsys.readouterr().out
    assert "boosters v1 stage 2 background and cut-out" in out and "all checked" in out
    # the same render path is overwritten with a new background: v1 keeps its file, v2 gets the new one
    main(["stage-layer", "background", layer(tmp_path, "snow.mov", b"two!"), "--length", "6.5"])
    out = capsys.readouterr().out
    assert "v1 is already built in Resolve, so this starts v2" in out
    assert kept.read_bytes() == b"one"
    m = stages.manifest(store)
    assert m["version"] == 2 and m["built"] == []
    assert sorted(x["file"] for x in m["layers"]) == ["v1/michael/line2.mov", "v2/background/snow.mov"]
    main(["stage-status"])
    out = capsys.readouterr().out
    assert "file from v1" in out and "not built yet" in out


def test_a_layer_changed_on_disk_stops_the_build(reel, tmp_path):
    main(["stage-takes", "plan.json"])
    main(["stage-layer", "background", layer(tmp_path, "snow.mov"), "--length", "6.5"])
    kept = stages.stage_dir(Store("boosters")) / "v1" / "background" / "snow.mov"
    kept.chmod(0o644)
    kept.write_bytes(b"something else entirely")
    with pytest.raises(SystemExit):
        main(["stage-build", "2"])
    assert len(reel.timelines) == 1                      # only the raw takes timeline


def test_an_unbuilt_layer_is_replaced_in_place_and_stills_need_a_length(reel, tmp_path):
    main(["stage-takes", "plan.json", "--no-build"])
    main(["stage-layer", "captions", layer(tmp_path, "caps.mov", b"a"), "--length", "2"])
    main(["stage-layer", "captions", layer(tmp_path, "caps.mov", b"bb"), "--length", "2"])
    m = stages.manifest(Store("boosters"))
    assert m["version"] == 1 and len(m["layers"]) == 1 and m["layers"][0]["size"] == 2
    with pytest.raises(EditError, match="still"):
        stages.add_layer(Store("boosters"), "cards", layer(tmp_path, "shoe.png"), 30.0)
    with pytest.raises(EditError, match="no 'lasers' track"):
        stages.add_layer(Store("boosters"), "lasers", layer(tmp_path, "z.mov"), 30.0, frames=3)


# ----------------------------------------------------------- stages 2 and 3

def test_stage_2_then_3_put_every_layer_on_its_own_named_track(reel, tmp_path, capsys):
    main(["stage-takes", "plan.json"])
    main(["stage-layer", "background", layer(tmp_path, "snow.mov"), "--length", "6.5"])
    main(["stage-layer", "captions", layer(tmp_path, "caps.mov"), "--length", "6.5"])
    main(["stage-layer", "music", layer(tmp_path, "moog.wav"), "--length", "6.5"])
    capsys.readouterr()
    main(["stage-build", "2"])
    out = capsys.readouterr().out
    assert "raw takes stand in on the Michael track" in out and "2 stage 3 layer(s) are waiting" in out
    t = reel.current
    assert t.GetTrackCount("video") == 5 and t.GetTrackName("video", 4) == "Michael (raw takes)"
    assert len(t.tracks[1]) == 1 and len(t.tracks[4]) == 4 and len(t.audio[1]) == 4
    assert sorted(t.GetMarkers()) == [0, 60, 105, 150, 165]

    main(["stage-layer", "cutout", layer(tmp_path, "l3.mov"), "--line", "3", "--length", "1", "--no-scan"])
    main(["stage-build", "3"])
    out = capsys.readouterr().out
    assert "all checked" in out and "starts v2" in out
    t = reel.current
    assert t.name == "boosters v2 stage 3 graphics and captions"
    assert t.GetTrackCount("video") == 9
    assert [t.GetTrackName("video", n) for n in (1, 4, 8, 9)] == ["Background", "Michael cut out", "Captions",
                                                                 "Pixel transitions"]
    assert [i.GetStart() - 86400 for i in t.tracks[4]] == [105]          # the cut-out sits on line 3
    assert len(t.tracks[8]) == 1 and len(t.audio[3]) == 1 and t.GetTrackName("audio", 3) == "Music"
    assert t.GetTrackName("audio", 2) == "Sound effects"
    assert len(reel.timelines) == 3                                       # nothing was replaced or deleted


def test_stage_build_works_out_whether_end_frames_are_inclusive(reel, tmp_path, monkeypatch):
    project = Project(fps="30", end_inclusive=False)
    monkeypatch.setattr(resolve_builder, "connect", lambda *a, **k: Resolve(project))
    main(["stage-takes", "plan.json"])
    main(["stage-layer", "background", layer(tmp_path, "snow.mov"), "--length", "6.5"])
    main(["stage-build", "2"])
    assert project.current.tracks[1][0].GetDuration() == 195 and len(project.pool.deleted) == 2


# ------------------------------------------------------------- his fix notes

def test_marker_notes_come_back_as_a_fix_list_by_line_and_source(reel, capsys):
    main(["stage-takes", "plan.json"])
    t = reel.current
    t.AddMarker(70, "Red", "Marker 1", "I look away here, cut it", 1)
    t.AddMarker(110, "Blue", "Marker 2", "music too loud", 20)
    t.AddMarker(170, "Blue", "Marker 3", "", 1)
    clip = t.tracks[1][2]
    clip.markers = {40: {"color": "Pink", "name": "Marker 9", "note": "captions off centre", "duration": 1}}
    capsys.readouterr()
    main(["stage-fixes"])
    out = capsys.readouterr().out
    assert "4 note(s)" in out and "Stage 1, the cut (1)" in out
    assert "0:02.33  [cut]  I look away here, cut it" in out
    assert 'line 2 "let me tell you why"; C0128.MP4 at 10.333 s' in out
    assert "his exact range" in out and "[sound]  music too loud" in out
    assert "(no words: ask him)" in out and "on V1 Raw takes, clip C0129.MP4" in out
    main(["stage-fixes", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert [f["frame"] for f in data["fixes"]] == [70, 110, 115, 170]      # the clip marker: 105 + (40 - 30)
    assert data["fixes"][1]["exact"] == [3.667, 4.333] and data["known"] is True
    assert [f["line"] for f in data["fixes"]] == [2, 3, 3, 5]
    saved = stages.stage_dir(Store("boosters")) / "fixes" / "boosters-v1-stage-1-raw-takes.json"
    assert len(json.loads(saved.read_text())["fixes"]) == 4


def test_notes_are_sorted_into_the_stage_they_belong_to():
    assert stages.sort_note("dead space before this line") == ("cut", 1)
    assert stages.sort_note("black flicker on my edge") == ("background", 2)
    assert stages.sort_note("caption runs off the safe area") == ("captions", 3)
    assert stages.sort_note("song change is harsh") == ("sound", 3)
    assert stages.sort_note("hmm") == ("unsorted", 0)


# --------------------------------------------------------------- health check

def test_a_resolve_that_never_answers_costs_the_timeout_not_minutes(monkeypatch):
    found = resolve_health.check(0.5, cmd=[sys.executable, "-c", "import time; time.sleep(30)"])
    assert found["state"] == "hung" and "Deliver page" in resolve_health.text(found)
    found = resolve_health.check(5, cmd=[sys.executable, "-c", "print('boom')"])
    assert found["state"] == "unreachable"


def test_health_moves_resolve_off_the_deliver_page_but_never_mid_render():
    resolve = Resolve(Project())
    resolve.page = "deliver"
    assert resolve_health.probe(resolve)["state"] == "deliver"
    found = resolve_health.probe(resolve, fix=True)
    assert found["state"] == "ok" and found["page"] == "edit" and "Edit page" in found["fixed"][0]
    resolve.page, resolve.project.rendering = "deliver", True
    found = resolve_health.probe(resolve, fix=True)
    assert found["state"] == "rendering" and resolve.page == "deliver"
    assert resolve_health.probe(Resolve(None))["state"] == "no-project"


def test_stage_commands_stop_with_plain_words_when_resolve_is_stuck(reel, monkeypatch, capsys):
    monkeypatch.delenv("STYLEBRAIN_NO_HEALTH")
    monkeypatch.setattr(resolve_health, "check", lambda timeout, fix=False: {"state": "hung", "seconds": timeout})
    with pytest.raises(SystemExit):
        main(["stage-takes", "plan.json", "--timeout", "2"])
    err = capsys.readouterr().err
    assert "no answer in 2 s" in err and "Nothing was changed" in err
    assert reel.timelines == []
    with pytest.raises(SystemExit):
        main(["resolve-health"])

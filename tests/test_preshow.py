"""The review that runs before Michael sees a render: each check is one of the faults he found on 14 Dec 2026."""

import json
import subprocess

import pytest

from stylebrain import preshow

SIZE = "270x480"


def _make(path, video, audio="sine=frequency=440:duration=3", extra=()):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", video]
    cmd += (["-f", "lavfi", "-i", audio] if audio else []) + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "1", *extra]
    cmd += (["-c:a", "aac"] if audio else []) + [str(path)]
    subprocess.run(cmd, check=True)
    return str(path)


STEADY = f"testsrc2=s={SIZE}:r=30:d=3"


def _state(report, check):
    return next(r for r in report["rows"] if r["check"] == check)


def _review(video, **kw):
    kw = {"no_grade": True, "no_overlays": True, "reviewer": "second thread watched the frame sheet against the source: clean", **kw}
    return preshow.review(video, **kw)


def test_a_clean_video_passes_and_gets_a_receipt(tmp_path):
    video = _make(tmp_path / "clean.mp4", STEADY)
    report = _review(video)
    assert report["passed"], preshow.text(report)
    assert preshow.receipt_ok(video) == (True, f"reviewed {report['when']} and passed")
    assert "PASSED: it may be shown to him." in preshow.text(report)


def test_a_one_frame_flash_is_a_blip(tmp_path):
    """The sped-up pause pieces were one frame long: 'bouncing between different clips'."""
    flash = f"color=c=gray:s={SIZE}:r=30:d=3,drawbox=enable='eq(n,45)':color=white:t=fill"
    report = _review(_make(tmp_path / "flash.mp4", flash))
    row = _state(report, "blips")
    assert row["state"] == "fail" and "1.50 s" in row["detail"] and not report["passed"]


def test_a_one_frame_bounce_of_the_subject_is_a_blip(tmp_path):
    bounce = (f"color=c=gray:s={SIZE}:r=30:d=3,drawbox=x=80:y=140:w=110:h=200:color=black:t=fill:enable='not(eq(n,45))',"
              "drawbox=x=120:y=150:w=110:h=200:color=black:t=fill:enable='eq(n,45)'")
    assert _state(_review(_make(tmp_path / "bounce.mp4", bounce)), "blips")["state"] == "fail"


def test_ordinary_cuts_are_not_blips():
    assert preshow.blips([1.0, 2.4, 3.1]) == [] and preshow.blips([1.0, 1.033, 3.0]) == [(1.0, 1.033)]
    quiet = [(i / 30, 0.2) for i in range(60)]
    cut = quiet[:30] + [(1.0, 30.0)] + quiet[31:]
    assert preshow.jumps(cut) == [1.0] and preshow.jumps(quiet) == []


def test_a_pause_in_his_speech_fails(tmp_path):
    gap = "aevalsrc='if(between(t,1,2.2),0,0.3*sin(440*2*PI*t))':d=3"
    report = _review(_make(tmp_path / "pause.mp4", STEADY, gap))
    row = _state(report, "pauses")
    assert row["state"] == "fail" and "1 pause(s)" in row["detail"]
    assert all(r["check"] != "pauses" for r in _review(_make(tmp_path / "lift.mp4", STEADY, gap), kind="lift")["rows"])


def test_picture_shorter_than_sound_fails_sync(tmp_path):
    """v5 of the talking head: 'picture 11 frames short by the end'."""
    video = _make(tmp_path / "drift.mp4", f"testsrc2=s={SIZE}:r=30:d=2.6")
    row = _state(_review(video), "sync")
    assert row["state"] == "fail" and "frames apart" in row["detail"]


def test_a_squeezed_encode_and_a_wrong_shape_fail(tmp_path):
    squeezed = _make(tmp_path / "sar.mp4", STEADY, extra=["-vf", "setsar=4/3"])
    assert _state(_review(squeezed), "frame")["state"] == "fail"
    wide = _make(tmp_path / "wide.mp4", "testsrc2=s=480x270:r=30:d=3")
    assert _state(_review(wide), "frame")["state"] == "fail"
    assert _state(_review(wide, frame=None), "frame")["state"] == "pass"


def test_black_frames_inside_fail(tmp_path):
    gap = f"testsrc2=s={SIZE}:r=30:d=3,drawbox=enable='between(n,40,44)':color=black:t=fill"
    assert _state(_review(_make(tmp_path / "gap.mp4", gap)), "black")["state"] == "fail"


def test_the_grade_is_judged_against_the_source():
    """'The lighting is not consistent. The colors actually look worse than the original footage.'"""
    source = [(110.0, 40.0)] * 20
    ok = lambda rows, **kw: preshow.grade_compare(rows, source, **kw)[0]  # noqa: E731
    assert ok([(112.0, 41.0)] * 20)["state"] == "pass"
    assert "darker than the original" in ok([(95.0, 40.0)] * 20)["detail"]
    assert "greyer than the original" in ok([(110.0, 30.0)] * 20)["detail"]
    assert "saturation boosted" in ok([(110.0, 48.0)] * 20)["detail"]
    uneven = [(100.0, 40.0)] * 10 + [(124.0, 40.0)] * 10
    assert "less even" in ok(uneven)["detail"]
    assert ok([(110.0, 40.0)] * 9)["state"] == "unchecked"                  # not the same cut


def test_one_room_must_hold_one_brightness():
    drifting = [(100.0 + i, 40.0) for i in range(20)]                       # the camera's auto-exposure, carried through
    assert preshow.grade_compare(drifting, drifting)[0]["state"] == "pass"
    assert "match the clips to each other first" in preshow.grade_compare(drifting, drifting, same_light=True)[0]["detail"]


def test_real_files_a_darkened_greyed_grade_fails(tmp_path):
    source = _make(tmp_path / "src.mp4", STEADY)
    graded = _make(tmp_path / "graded.mp4", STEADY + ",eq=brightness=-0.12:saturation=0.6")
    row = _state(_review(graded, no_grade=False, source=source), "grade")
    assert row["state"] == "fail" and "darker" in row["detail"] and "greyer" in row["detail"]
    assert _state(_review(source, no_grade=False, source=source), "grade")["state"] == "pass"


def test_single_leg_words_need_a_single_leg_picture():
    """He said isolated, one leg at a time; the pop-up was a two-leg extension."""
    assert "one and two" in preshow.says_shows("single-leg quad extension, one leg is weaker", "leg extension machine, both legs")
    assert "one and two" in preshow.says_shows("do them one leg at a time", "double leg extension")
    assert preshow.says_shows("single-leg quad extension", "single-leg extension on the machine") == ""
    assert "left and right" in preshow.says_shows("my left quad is smaller", "right leg flexed")
    assert preshow.says_shows("small legs", "his legs from the front") == ""


def test_he_is_in_the_middle_of_a_crop_not_his_legs():
    assert preshow.centred(0.5, 0.25) == ""
    assert "left of centre" in preshow.centred(0.28, 0.25)
    assert "on his legs or body" in preshow.centred(0.5, 0.9)
    assert "on his legs or body" in preshow.centred(0.5, -0.3)             # his head is above the crop altogether


def test_overlays_are_checked_one_by_one(tmp_path):
    wide = tmp_path / "ext.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=400x300", "-frames:v", "1", str(wide)], check=True)
    rows = preshow.overlay_rows([
        {"name": "extension", "file": str(wide), "box": [300, 300], "says": "single-leg extension", "shows": "two legs on the machine", "looked": True},
        {"name": "good", "file": str(wide), "box": [800, 600], "says": "leg press", "shows": "a leg press", "looked": True},
        {"name": "his squat", "file": str(wide), "box": [400, 300], "says": "my 650", "shows": "his 650 squat", "looked": True, "him": True},
        {"name": "unseen", "box": [400, 300], "says": "cns", "shows": "a brain"},
    ], measure=lambda f: (0.5, 0.92))
    by = {r["check"]: r for r in rows}
    assert "stretched or squeezed" in by["overlay extension"]["detail"] and "one and two" in by["overlay extension"]["detail"]
    assert by["overlay good"]["state"] == "pass"
    assert "on his legs or body" in by["overlay his squat"]["detail"]
    assert "nobody looked" in by["overlay unseen"]["detail"]


def test_not_checked_is_not_a_pass(tmp_path):
    video = _make(tmp_path / "bare.mp4", STEADY)
    report = preshow.review(video)                                          # no source, no overlay list, no second look
    states = {r["check"]: r["state"] for r in report["rows"]}
    assert states["grade"] == states["overlays"] == states["reviewer"] == "unchecked" and not report["passed"]
    assert "DO NOT SHOW HIM" in preshow.text(report)
    ok, why = preshow.receipt_ok(video)
    assert not ok and "grade" in why and "reviewer" in why


def test_a_new_render_needs_a_new_review(tmp_path):
    video = _make(tmp_path / "v1.mp4", STEADY)
    assert _review(video)["passed"]
    _make(tmp_path / "v1.mp4", STEADY + ",hue=s=0")                         # rendered again over the same name
    assert preshow.receipt_ok(video) == (False, "the file changed after its review: review the new render")
    assert preshow.receipt_ok(str(tmp_path / "never.mp4"))[0] is False


def test_the_command_exits_nonzero_until_it_passes(tmp_path, capsys):
    from stylebrain.cli import main
    video = _make(tmp_path / "c.mp4", STEADY)
    with pytest.raises(SystemExit):
        main(["preshow", video])
    with pytest.raises(SystemExit):
        main(["preshow", video, "--status"])
    main(["preshow", video, "--no-grade", "--no-overlays", "--reviewer", "a fresh reviewer watched every cut against the source"])
    main(["preshow", video, "--status"])
    assert "may be shown" in capsys.readouterr().out
    assert json.loads((tmp_path / "c.mp4.preshow.json").read_text())["passed"] is True

import shutil

import pytest

from stylebrain import placement, pixel
from stylebrain.cli import main
from stylebrain.edl import EditError, EditList, Overlay
from stylebrain.pagekit import CAPTION_BAND, keep_clear_box

ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def test_safe_box_clears_every_app():
    assert placement.safe_box() == (0.06, 0.08, 0.94, 0.80)
    assert placement.safe_box(soft=True) == (0.06, 0.14, 0.94, 0.65)
    assert placement.safe_box("tiktok") == (0.06, 0.07, 0.94, 0.83)
    assert placement.rail() == 0.86 and placement.rail("tiktok") == 0.88
    hard = placement.safe_box()
    for s in placement.SLOTS.values():                   # every slot is inside what all three apps leave clear
        assert hard[1] <= s.y[0] < s.y[1] <= hard[3], s.name
    with pytest.raises(EditError):
        placement.zones("myspace")
    text = placement.describe()
    assert "dialogue" in text and "Instagram" in text and "Shorts" in text


def test_house_text_box_sits_above_the_apps_caption_line_on_a_vertical_frame():
    assert placement.dialogue_y(1080, 1920) == pytest.approx(0.705)
    assert placement.dialogue_y(1920, 1080) == 0.80
    tall, _ = pixel.pixel_dialogue("ROUND ONE", width=1080, height=1920)
    wide, _ = pixel.pixel_dialogue("ROUND ONE", width=1920, height=1080)
    assert "top:70.5%" in tall and "top:80.0%" in wide
    assert "top:70.5%" in pixel.pixel_menu(width=1080, height=1920)[0]
    assert "top:60.0%" in pixel.pixel_dialogue("x", y=0.6, width=1080, height=1920)[0]


def test_cards_on_a_vertical_frame_keep_above_the_captions_and_below_the_top_bar():
    top, h = keep_clear_box(1920, 940, CAPTION_BAND, width_px=1080)
    assert top >= 0.08 * 1920 and top + h <= 0.56 * 1920
    assert keep_clear_box(1080, 940, CAPTION_BAND, width_px=1920) == keep_clear_box(1080, 940, CAPTION_BAND)


def _edit(tmp_path, *overlays):
    edit = EditList.from_clip("/v/a.mov", 300, 30.0)
    for name, at, dur in overlays:
        f = tmp_path / f"{name}.mov"
        f.write_bytes(b"x")
        edit = edit.add_overlay(Overlay(name, str(f), at, dur))
    return edit


def test_check_finds_text_under_the_buttons_and_overlays_on_each_other(tmp_path):
    boxes = {"hook": (0.1, 0.12, 0.9, 0.28), "captions": (0.15, 0.82, 0.85, 0.9),
             "card": (0.1, 0.4, 0.9, 0.6), "chart": (0.2, 0.45, 0.8, 0.58), "lower": (0.1, 0.68, 0.9, 0.76)}
    edit = _edit(tmp_path, ("hook", 0, 90), ("captions", 0, 300), ("card", 100, 60), ("chart", 120, 60), ("lower", 200, 60))
    edit = edit.add_overlay(Overlay("gone", "/nowhere/x.mov", 0, 30))          # missing files are skipped
    rep = placement.check(edit, box_of=lambda path, t: boxes[path.rsplit("/", 1)[1][:-4]])
    text = "\n".join(rep.problems)
    assert "'captions'" in text and "name, caption and audio line on Instagram" in text
    assert "'card' and 'chart' cover each other from 4.00s" in text
    assert not any("'hook'" in p for p in rep.problems)
    assert any("'lower'" in n and "can cover it" in n for n in rep.notes)
    assert "gone" not in rep.boxes
    # A transition covers the whole frame for a moment on purpose: it is not text under a button.
    wipe = _edit(tmp_path, ("bars", 100, 11), ("hook", 0, 90))
    rep = placement.check(wipe, box_of=lambda path, t: (0, 0, 1, 1) if "bars" in path else boxes["hook"])
    assert rep.problems == [] and "bars" not in rep.boxes
    late = _edit(tmp_path, ("hook", 45, 60))
    notes = placement.check(late, box_of=lambda p, t: boxes["hook"]).notes
    assert any("appears at 1.50s" in n and "frame 1" in n for n in notes)


@ffmpeg
def test_content_box_reads_an_overlays_alpha_and_the_guide_is_drawn(tmp_path):
    from stylebrain.media import run
    mov = tmp_path / "cap.mov"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         "color=c=black@0.0:s=216x384:d=1:r=10,format=yuva444p10le,"
         "drawbox=x=20:y=320:w=170:h=40:color=white@1.0:t=fill:replace=1",
         "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(mov)])
    box = placement.content_box(mov, 0.5)
    assert box == pytest.approx((20 / 216, 320 / 384, 190 / 216, 360 / 384), abs=0.02)
    edit = EditList.from_clip("/v/a.mov", 300, 30.0).add_overlay(Overlay("captions low", str(mov), 0, 30))
    assert placement.check(edit).problems                        # 83 to 94% down: under every app's caption line
    out = placement.guide(tmp_path / "g.png", width=216, height=384)
    probe = run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,pix_fmt", "-of", "csv=p=0", str(out)],
                text=True).stdout
    assert probe.strip().startswith("216,384,rgba")


@ffmpeg
def test_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["placement", "--platform", "reels"])
    assert "safe box (reels)" in capsys.readouterr().out
    main(["placement-guide", "--out", "g.png", "--size", "540x960"])
    assert (tmp_path / "g.png").exists()
    main(["new", "p", "--source", "/v/a.mov", "--fps", "30", "--frames", "300"])
    main(["placement-check"])
    assert "clear of the apps' buttons" in capsys.readouterr().out


def test_house_text_box_stops_short_of_the_buttons_on_a_vertical_frame():
    import re
    tall, _ = pixel.pixel_dialogue("ROUND ONE", width=1080, height=1920)
    left, w = map(float, re.search(r"\.bx\{position:absolute;left:(\d+)px;width:(\d+)px", tall).groups())
    assert left == 54 and left + w <= placement.rail() * 1080
    wide, _ = pixel.pixel_dialogue("ROUND ONE", width=1920, height=1080)
    assert "left:77px;width:1766px" in wide                      # landscape as before: 92% wide, centred
    menu, _ = pixel.pixel_menu(width=1080, height=1920)
    right = float(re.search(r"\.mn\{position:absolute;left:\d+px;right:(\d+)px", menu).group(1))
    assert 1080 - right <= placement.rail() * 1080


def test_captions_on_the_plate_made_for_them_are_not_a_clash(tmp_path):
    boxes = {"plate0": (0.28, 0.64, 0.72, 0.71), "captions0": (0.38, 0.65, 0.62, 0.70), "pop": (0.3, 0.62, 0.7, 0.7)}
    edit = EditList.from_clip("/v/a.mov", 300, 30.0)
    for name, track in (("plate0", 2), ("captions0", 3), ("pop", 4)):
        f = tmp_path / f"{name}.mov"
        f.write_bytes(b"x")
        edit = edit.add_overlay(Overlay(name, str(f), 0, 90, track))
    rep = placement.check(edit, box_of=lambda path, t: boxes[path.rsplit("/", 1)[1][:-4]])
    text = "\n".join(rep.problems)
    assert "'plate0' and 'captions0'" not in text
    assert "'captions0' and 'pop' cover each other" in text          # anything else on them still clashes


def test_title_slot_is_held_high_in_the_safe_box():
    s = placement.SLOTS["title"]
    assert 0.08 <= s.y[0] < s.y[1] <= 0.30

"""The effects arsenal: catalogue integrity, search, and that every graphic builds."""

import json

import pytest

from stylebrain import arsenal, effects
from stylebrain.edl import EditError
from stylebrain.templates import TEMPLATES, build
from stylebrain.textfx import CAPTION_STYLES, ENTRIES, EXITS, LOOKS, WIPES

ALL = arsenal.load()


def test_catalogue_is_well_formed():
    assert len(ALL) >= 90
    for e in ALL:
        assert e["kind"] in arsenal.KINDS, e["id"]
        assert 1 <= e["energy"] <= 5 and e["beats"], e["id"]
        assert ("template" in e) or e.get("how"), e["id"]
        for s in e.get("sfx", []):
            assert s["tag"] and isinstance(s["at"], (int, float)), e["id"]


@pytest.mark.parametrize("entry", [e for e in ALL if "template" in e], ids=lambda e: e["id"])
def test_every_graphic_builds(entry):
    assert entry["template"] in TEMPLATES
    html, seconds = build(entry["template"], {**entry["params"], "width": 540, "height": 960})
    assert seconds > 0 and "<!DOCTYPE html>" in html


def test_search_filters():
    hooks = arsenal.search(beat="hook")
    assert hooks and all("hook" in e["beats"] for e in hooks)
    calm = arsenal.search(energy="1-2")
    assert calm and all(e["energy"] <= 2 for e in calm)
    assert all(e["kind"] == "transition" for e in arsenal.search(kind="transition"))
    assert [e["id"] for e in arsenal.search(creator="togi", kind="text")]
    with pytest.raises(EditError):
        arsenal.search(energy="loud")


def test_entries_place_like_effects_and_list_their_sounds():
    recipe = effects.load("hook-slam")
    assert recipe["template"] == "text_fx"
    steps = arsenal.sound_steps(arsenal.get("hook-zoom-through"), 2.0)
    assert steps[0] == "stylebrain sfx-place whoosh --at 1.85"
    with pytest.raises(EditError):
        arsenal.as_recipe(arsenal.get("cut-j"))
    with pytest.raises(EditError):
        arsenal.get("nope")


def test_duplicate_ids_are_refused(tmp_path):
    e = {"id": "x", "kind": "cut", "name": "x", "beats": ["hook"], "energy": 1, "about": "", "how": ["y"]}
    (tmp_path / "a.json").write_text(json.dumps([e, e]))
    with pytest.raises(EditError):
        arsenal.load(tmp_path)


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_every_text_entry_builds(entry):
    html, _ = build("text_fx", {"text": "big lift day", "entry": entry})
    assert "@keyframes in" in html


def test_text_fx_options_and_errors():
    for look in LOOKS:
        build("text_fx", {"text": "x", "look": look})
    for ex in EXITS:
        build("text_fx", {"text": "x", "exit": ex})
    for bad in ({"text": " "}, {"text": "x", "entry": "nope"}, {"text": "x", "look": "nope"},
                {"text": "x", "family": "comic"}):
        with pytest.raises(EditError):
            build("text_fx", bad)
    html, _ = build("text_fx", {"text": "<b>", "entry": "decode"})
    assert "<B>" not in html and "window.seek" in html


def test_caption_styles_and_wipes():
    words = [{"word": w, "start": i * 0.3, "end": i * 0.3 + 0.25} for i, w in enumerate("add sixty pounds now".split())]
    for style in CAPTION_STYLES:
        html, seconds = build("caption_style", {"words": words, "style": style})
        assert seconds >= 1.2
    for kind in WIPES:
        html, seconds = build("wipe", {"kind": kind, "text": "later"})
        assert seconds == 0.5
    with pytest.raises(EditError):
        build("wipe", {"kind": "word"})
    with pytest.raises(EditError):
        build("caption_style", {"words": words, "style": "nope"})


def test_wipe_covers_the_frame_at_the_cut_and_mask_rise_shows(tmp_path):
    pytest.importorskip("playwright")
    np = pytest.importorskip("numpy")
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    from stylebrain import media
    from stylebrain.render import render_html

    def alpha(path, t):
        raw = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                         "-f", "rawvideo", "-pix_fmt", "rgba", "-"]).stdout
        return np.frombuffer(raw, np.uint8).reshape(180, 320, 4)[..., 3]

    for kind in ("swipe", "iris", "shutter", "blinds"):
        html, d = build("wipe", {"kind": kind, "duration": 1.0, "width": 320, "height": 180})
        r = render_html(html, tmp_path / f"{kind}.mov", d, fps=10, width=320, height=180)
        assert alpha(r.path, 0.5).min() > 200, kind      # fully covered on the cut
        assert alpha(r.path, 0.0).mean() < 60, kind       # clear at the start
    html, d = build("text_fx", {"text": "THE PLAN", "entry": "mask_rise", "size": 60, "width": 320, "height": 180})
    r = render_html(html, tmp_path / "m.mov", d, fps=10, width=320, height=180)
    assert alpha(r.path, 1.0).max() > 200


def test_pixel_house_style():
    from stylebrain import pixel
    house = arsenal.search(style="pixel")
    assert len(house) >= 45 and all(e["style"] == "pixel" for e in house)
    looks = {e.get("style") or "general" for e in arsenal.search(beat="payoff")}
    assert {"pixel", "general"} <= looks                                  # pixel is one look among many
    assert all(e.get("style") != "pixel" for e in arsenal.search(style="general"))
    for name in pixel.PALETTES:
        build("pixel_dialogue", {"text": "Hi | there", "palette": name})
    for kind in pixel.TRANSITIONS:
        html, d = build("pixel_transition", {"kind": kind})
        assert d == 1.2
    for sprite in pixel.SPRITES:
        rows = pixel.SPRITES[sprite]
        assert len({len(r) for r in rows}) == 1, sprite                # every row the same width
        build("pixel_sprite", {"sprite": sprite})
    html, _ = build("pixel_dialogue", {"text": "<b>", "speaker": "COACH"})
    assert "<b>" not in html.split("<body>")[1].split("<script>")[0]
    for bad in [("pixel_dialogue", {"text": " "}), ("pixel_dialogue", {"text": "x", "palette": "neon"}),
                ("pixel_hud", {"name": "x", "hp_from": 200}), ("pixel_hud", {"name": "x", "side": "left"}),
                ("pixel_sprite", {"sprite": "dragon"}), ("pixel_emote", {"kind": "wave"}),
                ("pixel_transition", {"kind": "wobble"}), ("pixel_banner", {"text": ""})]:
        with pytest.raises(EditError):
            build(*bad)
    assert pixel._spiral(3, 3)[-1] == (1, 1) and len(pixel._spiral(4, 7)) == 28


def test_parody_lines_are_opt_in():
    ids = {e["id"] for e in arsenal.search(style="pixel")}
    assert "px-text-box" in ids and "px-used-move" not in ids
    assert "px-used-move" in arsenal.known_ids()            # a catchphrase example inside the text box effect
    assert arsenal.get("px-used-move")["parody"] is True
    html, _ = build("pixel_levelup", {})
    assert "NEW PR!" in html and "grew to" not in html


def test_the_sign_sits_below_the_top_bar_and_can_be_moved():
    html, _ = build("pixel_banner", {"text": "DEC 29"})
    assert "top:288px" in html and "left:65px" in html            # 15% down a 1920 frame, clear of the first 14%
    moved, _ = build("pixel_banner", {"text": "DEC 29", "x": 0.5, "y": 0.3})
    assert "top:576px" in moved and "left:540px" in moved
    with pytest.raises(Exception, match="shares of the frame"):
        build("pixel_banner", {"text": "DEC 29", "y": 15})


def test_the_hook_box_shows_its_whole_line_on_frame_one():
    import json
    import re
    from stylebrain import arsenal
    hook = next(e for e in arsenal.load() if e["id"] == "px-text-box-hook")
    assert hook["params"]["instant"] is True
    html, d = build("pixel_dialogue", {"text": "Same bench. 3 gyms. 6 days. | Watch.", "cps": 60, "instant": True})
    pages = json.loads(re.search(r"const PAGES=(\[.*?\]);", html).group(1))
    first, second = pages
    assert (0 - first["start"]) * first["cps"] >= len(first["text"])      # all of it is there at time 0
    assert second["start"] == 1.0 and "animation:bi" not in html.split("@keyframes")[0]
    typed, _ = build("pixel_dialogue", {"text": "Hi", "cps": 60})
    assert "animation:bi" in typed.split("@keyframes")[0]


def test_pixel_dialogue_types_on_and_transition_covers(tmp_path):
    pytest.importorskip("playwright")
    np = pytest.importorskip("numpy")
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    from stylebrain import media
    from stylebrain.render import render_html

    def frame(path, t):
        raw = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
                         "-f", "rawvideo", "-pix_fmt", "rgba", "-"]).stdout
        return np.frombuffer(raw, np.uint8).reshape(320, 180, 4)

    html, d = build("pixel_dialogue", {"text": "MICHAEL used DEADLIFT!", "cps": 20, "width": 180, "height": 320})
    r = render_html(html, tmp_path / "d.mov", d, fps=10, width=180, height=320)
    dark = [int((frame(r.path, t)[..., :3].sum(axis=2) < 250).sum()) for t in (0.3, 0.7, 1.3)]
    assert dark[0] < dark[1] < dark[2]                                 # more letters on each frame
    for kind in ("bars", "grid", "ball", "flashes"):
        html, d = build("pixel_transition", {"kind": kind, "duration": 1.0, "width": 180, "height": 320})
        r = render_html(html, tmp_path / f"{kind}.mov", d, fps=10, width=180, height=320)
        assert frame(r.path, 0.5)[..., 3].min() > 200, kind


def test_transition_peak_lands_on_the_hit(tmp_path):
    from stylebrain import effects
    assert arsenal.as_recipe(arsenal.get("px-tr-flashes"))["peak"] == 0.5
    lib = tmp_path / "fx"; lib.mkdir()
    (lib / "w.json").write_text(json.dumps({"name": "w", "template": "wipe", "params": {}, "peak": 0.5}))
    # a 30-frame wipe with its covered frame on frame 100 starts at 85; one frame early, 84
    assert effects.start_frame("w", 100, 30, library=lib) == 100
    assert effects.start_frame("w", 100, 30, hit=True, library=lib) == 85
    assert effects.start_frame("w", 100, 30, hit=True, early=1, library=lib) == 84
    with pytest.raises(EditError):
        effects.start_frame("w", 10, 30, hit=True, library=lib)


def test_round3_pixel_explainers_build_and_keep_clear():
    from stylebrain.pixel import BADGE_COLOURS, SPRITES
    for name, rows in SPRITES.items():
        assert len({len(r) for r in rows}) == 1, name
    for t, params in [("pixel_movecard", {}), ("pixel_checklist", {}), ("pixel_counter", {"times": [1, 2, 3, 4, 5]}),
                      ("pixel_bag", {}), ("pixel_bag", {"line": "Full plan is in my bio."}),
                      ("pixel_trainer_card", {}), ("pixel_badge", {"colour": "blue"})]:
        html, d = build(t, params)
        assert d > 0 and "Pixelify Sans" in html, t
    html, _ = build("pixel_bag", {"line": "My words"})
    assert "My words" not in html or "class='bgn'" in html   # bag names don't clash with the speaker tab
    assert "BADGE" in build("pixel_badge", {"name": "squat"})[0]
    assert len(BADGE_COLOURS) >= 6
    for t, params in [("pixel_movecard", {"stats": [["x"]]}), ("pixel_checklist", {"items": ["a"], "ticks": [1, 2]}),
                      ("pixel_counter", {"start": 3, "end": 3}), ("pixel_bag", {"items": [["a"]]}),
                      ("pixel_trainer_card", {"earned": 9, "badges": 8}), ("pixel_badge", {"colour": "pink"})]:
        with pytest.raises(EditError):
            build(t, params)


def test_pixel_dissolve_and_pixelate(tmp_path):
    import subprocess
    import numpy as np
    from stylebrain import bake, transitions
    f = np.random.default_rng(1).integers(0, 255, (120, 200, 3), dtype=np.uint8)
    m = transitions.mosaic(f, 10)
    assert m.shape == f.shape and (m[:10, :10] == m[0, 0]).all() and not (m[:10, 10:20] == m[0, 0]).all()
    assert (transitions.blur_frame(f, 0, "pixel") == f).all()
    hard = transitions.blur_frame(f, 1.0, "pixel")
    assert len(np.unique(hard.reshape(-1, 3), axis=0)) < len(np.unique(f.reshape(-1, 3), axis=0)) / 10
    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1", str(src)], check=True)
    out = bake.pixelate(str(src), str(tmp_path / "b.mp4"), 0.2, 0.6, block=40)
    from stylebrain.media import info
    assert info(out).width == 320
    with pytest.raises(EditError):
        bake.pixelate(str(src), str(tmp_path / "c.mp4"), 0.6, 0.2)


def test_round4_dialogue_bubbles_name_tag_progress_and_shake(tmp_path):
    import subprocess
    from stylebrain import bake
    from stylebrain.media import info
    html, d = build("pixel_talk", {"lines": [{"who": "A", "text": "One", "start": 0.0, "end": 1.0},
                                             {"who": "B", "text": "Two", "start": 1.6, "end": 2.0}]})
    assert "tb l" in html and "tb r" in html and d == pytest.approx(2.6)
    # a short blank between two lines is closed so the bubbles don't flicker
    html, _ = build("pixel_talk", {"lines": [{"who": "A", "text": "One", "start": 0.0, "end": 1.0},
                                             {"who": "A", "text": "Two", "start": 1.2, "end": 2.0}]})
    assert '"b": 1.2' in html
    for t, params in [("pixel_nametag", {}), ("pixel_progress", {"step": 5, "steps": 10})]:
        html, d = build(t, params)
        assert d > 0 and "Pixelify Sans" in html
    for t, params in [("pixel_talk", {"lines": [{"who": "A", "text": "x", "start": 1, "end": 0.5}]}),
                      ("pixel_talk", {"lines": [{"who": "A", "text": "x", "start": 0, "end": 1}], "speakers": {"A": "up"}}),
                      ("pixel_nametag", {"name": " "}), ("pixel_progress", {"step": 13, "steps": 12})]:
        with pytest.raises(EditError):
            build(t, params)
    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1", str(src)], check=True)
    assert info(bake.shake(str(src), str(tmp_path / "s.mp4"), 0.3)).width == 320
    with pytest.raises(EditError):
        bake.shake(str(src), str(tmp_path / "t.mp4"), 0.3, amount=0.5)


def test_round5_compare_timer_map_episode_and_few_colours(tmp_path):
    import subprocess
    from stylebrain import bake
    html, d = build("pixel_compare", {"rows": [["5K", 24.5, 21.0, "24:30", "21:00", True], ["SQUAT", 260, 140]]})
    assert "24:30" in html and d > 1
    assert "class='w' data-f='1.000'" in html   # the faster 5K and the bigger squat each get the full, coloured bar
    html, d = build("pixel_timer", {"seconds": 180, "speed": 45})
    assert d == pytest.approx(4.5)
    html, d = build("pixel_map", {"stops": ["GYM 1", "GYM 2", "GYM 3"], "at_stop": 2})
    assert "GYM 3" in html and "st cur" in html
    assert "EP. 7" in build("pixel_episode", {"number": 7, "line": "Same line every week."})[0]
    for t, params in [("pixel_compare", {"rows": [["x", 0, 0]]}), ("pixel_timer", {"seconds": 0}),
                      ("pixel_map", {"stops": ["one"]}), ("pixel_map", {"at_stop": 9}), ("pixel_episode", {"series": ""})]:
        with pytest.raises(EditError):
            build(t, params)
    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1", str(src)], check=True)
    out = bake.pixelate(str(src), str(tmp_path / "b.mp4"), block=8, colours=8)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    assert len(raw) == 320 * 180 * 3
    with pytest.raises(EditError):
        bake.pixelate(str(src), str(tmp_path / "c.mp4"), colours=2)


def test_round6_clock_quest_reward_and_house_grade(tmp_path):
    from stylebrain import look
    from stylebrain.pixel import sprite_svg
    moon, sun = sprite_svg("moon", 60 * 0.16), sprite_svg("sun", 60 * 0.16)
    assert moon in build("pixel_clock", {"time": "4:30 AM"})[0]
    assert sun in build("pixel_clock", {"time": "7:15 PM"})[0]
    assert moon in build("pixel_clock", {"time": "9 PM"})[0]
    html, d = build("pixel_checklist", {"items": ["A", "B"], "ticks": [0.5, 1.0], "reward": "REWARD: MEET DAY"})
    assert "REWARD: MEET DAY" in html and d == pytest.approx(3.0)
    with pytest.raises(EditError):
        build("pixel_clock", {"time": " "})
    path = look.from_palette("t", "fire", base=tmp_path)
    rows = [l for l in path.read_text().splitlines() if l[:1].isdigit()]
    assert len(rows) == 17 ** 3
    vals = [float(v) for r in rows for v in r.split()]
    assert min(vals) >= 0 and max(vals) <= 1
    with pytest.raises(EditError):
        look.from_palette("t", "pink", base=tmp_path)


def test_arsenal_plan_offers_options_per_beat_without_repeats():
    beats = [{"label": "hook", "start": 0}, {"label": "setup", "start": 2.5}, {"label": "value", "start": 6},
             {"label": "lift", "start": 12}, {"label": "payoff", "start": 16}, {"label": "next loop", "start": 20}]
    rows = arsenal.plan(beats, 23, style="pixel")
    assert [r["label"] for r in rows] == [b["label"] for b in beats]
    ids = [o["id"] for r in rows for o in r["options"]]
    assert len(ids) == len(set(ids)) and all(len(r["options"]) <= 3 for r in rows)
    assert rows[0]["options"][0]["id"] == "px-text-box-hook"
    assert not any(arsenal.get(i).get("parody") for i in ids)
    assert all(arsenal.get(i).get("style") == "pixel" for i in ids)
    trs = [r["start"] for r in rows if r.get("transition")]
    assert trs and all(b - a >= 8 for a, b in zip([0.0, *trs], trs))
    assert "--hit" in rows[3]["transition"]["place"]
    assert "--frame1" in rows[0]["options"][0]["place"]          # the hook graphic is up on frame 1
    assert all("--frame1" not in o["place"] for r in rows[1:] for o in r["options"])
    assert rows[-1]["end"] == 23
    assert "effect-place" in arsenal.plan_text(rows)
    with pytest.raises(EditError):
        arsenal.plan([{"label": "intro", "start": 0}])
    with pytest.raises(EditError):
        arsenal.plan([])


def test_round8_next_episode_weather_low_hp_and_menu_fit():
    html, _ = build("pixel_next", {"number": 4, "title": "Meet day", "line": "Follow so you don't miss it."})
    assert "EP. 4: MEET DAY" in html and "Follow so you" in html
    for kind in ("rain", "snow"):
        html, d = build("pixel_weather", {"kind": kind, "amount": 20})
        assert html.count("<i ") == 20 and d > 0
    html, _ = build("pixel_hud", {"name": "X", "hp_from": 50, "hp_to": 10})
    assert "f<=.2" in html                       # the bar blinks when nearly out
    short, _ = build("pixel_menu", {"options": ["A", "B"], "size": 60})
    long, _ = build("pixel_menu", {"options": ["DEADLIFT", "BENCH PRESS", "SQUAT", "MILE"], "size": 60})
    assert "font-size:60px" in short and "font-size:60px" not in long   # long options shrink to fit
    for t, params in [("pixel_next", {"title": " "}), ("pixel_weather", {"kind": "hail"}),
                      ("pixel_weather", {"amount": 1})]:
        with pytest.raises(EditError):
            build(t, params)
    plan = arsenal.plan([{"label": "next loop", "start": 0}], 3)
    assert {o["id"] for o in plan[0]["options"]} & {"px-next-episode", "px-comment-prompt"}


def test_arsenal_check_flags_text_under_the_buttons_and_passes_the_library():
    pytest.importorskip("playwright")
    from stylebrain import arsenal
    bad = {"id": "low-line", "kind": "text", "template": "text_fx",
           "params": {"text": "FOLLOW FOR PART 2", "look": "pill", "size": 76, "y": 0.86, "duration": 2}}
    good = {"id": "mid-line", "kind": "text", "template": "text_fx",
            "params": {"text": "PR", "size": 90, "y": 0.4, "duration": 2}}
    rows = {r["id"]: r for r in arsenal.check([bad, good])}
    assert rows["low-line"]["problems"] and not rows["mid-line"]["problems"]
    # every graphic in the house look stays clear of the apps on a vertical frame
    pixel = [e for e in arsenal.load() if e.get("style") == "pixel"]
    assert [r["id"] for r in arsenal.check(pixel) if r["problems"]] == []


def test_round10_hit_effects_build_and_are_in_the_arsenal():
    from stylebrain import arsenal
    from stylebrain.templates import build
    html, d = build("pixel_damage", {"text": "+5 KG", "at": 0.1, "duration": 1.4})
    assert "+5 KG" in html and d == 1.4
    html, d = build("pixel_flash", {"times": 2, "at": 0.0})
    assert "window.seek" in html and d > 0.1
    html, d = build("pixel_sparkle", {"count": 6})
    assert html.count("<i style=") == 6
    with pytest.raises(EditError):
        build("pixel_flash", {"times": 9})
    with pytest.raises(EditError):
        build("pixel_damage", {"text": " "})
    ids = [e["id"] for e in arsenal.load()]
    assert len(ids) == len(set(ids))
    for i in ("px-damage-number", "px-damage-stack", "px-hit-flash", "px-hit-flash-red", "px-sparkle-burst",
              "px-pair-pr-hit"):
        assert i in ids


def test_pixel_captions_kinds_and_entries():
    from stylebrain import arsenal
    from stylebrain.pixel import CAPTION_KINDS
    words = [{"word": "Five", "start": 0.2, "end": 0.6}, {"word": "more", "start": 0.6, "end": 1.0},
             {"word": "kilos", "start": 1.0, "end": 1.5}, {"word": "today", "start": 1.6, "end": 2.0}]
    for kind in CAPTION_KINDS:
        html, d = build("pixel_captions", {"words": words, "kind": kind, "max_words": 2, "accent_words": ["kilos"]})
        assert html.count("class='ln'") == 2 and d == pytest.approx(2.3)
    html, _ = build("pixel_captions", {"words": words, "kind": "typed"})
    assert html.count("<i data-t=") == len("fivemorekilostoday")
    with pytest.raises(EditError):
        build("pixel_captions", {"text": "hi", "kind": "wobble"})
    ids = {e["id"] for e in arsenal.load()}
    assert {"px-cap-typed", "px-cap-cursor", "px-cap-tag", "px-cap-drop"} <= ids


def test_stepped_entrances_and_exits_build():
    from stylebrain.textfx import ENTRIES, EXITS
    for entry in ("step_pop", "step_drop", "step_slide", "step_grow", "blink_in", "dither_in"):
        assert entry in ENTRIES and "steps(" in ENTRIES[entry][3]
        html, _ = build("text_fx", {"text": "NEW PR", "entry": entry, "exit": "step_out", "look": "pixel", "family": "pixel"})
        assert "steps(" in html
    for out in ("step_out", "blink_out", "step_slide_out"):
        assert out in EXITS
    ids = {e["id"] for e in arsenal.load()}
    assert {"px-tx-step-pop", "px-tx-step-drop", "px-tx-step-slide", "px-tx-step-grow", "px-tx-blink", "px-tx-dither"} <= ids


def test_line_entrances_move_the_line():
    # transforms do nothing on an inline element, so a line entrance needs an inline block
    for look in ("pixel", "pixelbox"):
        html, _ = build("text_fx", {"text": "LEG DAY", "entry": "slide_left", "look": look})
        assert ".t{display:inline-block" in html
        assert ".t{display:inline;" not in html


def test_new_pixel_transitions_cover_the_cut():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright
    from stylebrain.render import _SEEK, _browser
    covered = {   # is every part of the frame covered, read from the page itself
        "fade": "()=>getComputedStyle(document.getElementById('f')).backgroundColor==='rgb(255, 0, 0)'",
        "doors": "()=>[...document.querySelectorAll('.dr')].every(e=>e.style.transform==='translateX(0%)')",
        "drip": "()=>[...document.querySelectorAll('i')].every(e=>parseFloat(e.style.height)>=100)",
    }
    with sync_playwright() as p:
        b = _browser(p)
        page = b.new_page(viewport={"width": 90, "height": 160})
        for kind, test in covered.items():
            html, d = build("pixel_transition", {"kind": kind, "duration": 0.9, "width": 90, "height": 160,
                                                  "colour": "#ff0000"})
            page.set_content(html)
            for t in (d * 0.46, d * 0.5, d * 0.54):          # the frames either side of the cut are covered
                page.evaluate(_SEEK, t * 1000)
                assert page.evaluate(test), (kind, t)
            page.evaluate(_SEEK, 0)
            assert not page.evaluate(test), kind              # and the frame is clear at the start
        b.close()


def test_every_recipe_places_effects_that_exist():
    import re
    entries = arsenal.load()
    ids = {e["id"] for e in entries}
    missing = [(e["id"], ref) for e in entries for h in e.get("how", [])
               for ref in re.findall(r"effect-place ([a-z0-9]+-[\w-]+)", h) if ref not in ids]
    assert missing == []


def test_pixel_party():
    html, d = build("pixel_party", {"pick": 1, "title": "My party"})
    assert html.count("class='rw") == 4 and "MY PARTY" in html and d == 3.5
    for bad in ({"members": []}, {"pick": 9}, {"members": [{"name": "X", "hp": 2}]},
                {"members": [{"name": "X", "sprite": "dragon"}]}):
        with pytest.raises(EditError):
            build("pixel_party", bad)


def test_pixel_quiz_and_guide():
    html, d = build("pixel_quiz", {"answer": 1, "reveal_at": 2.0})
    assert html.count("class='qo'") == 4 and d == 4.0
    for bad in ({"options": ["A"]}, {"answer": 7}, {"question": " "}, {"reveal_at": 9}):
        with pytest.raises(EditError):
            build("pixel_quiz", bad)
    html, d = build("pixel_guide", {"name": "Rice", "number": 12, "stats": [["KCAL", 200]]})
    assert "No.012" in html and "RICE" in html and d >= 4.0
    for bad in ({"name": ""}, {"sprite": "dragon"}, {"stats": [["a"]]}):
        with pytest.raises(EditError):
            build("pixel_guide", bad)


def test_try_on_lays_a_combo_over_a_clip(tmp_path):
    pytest.importorskip("playwright")
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    from stylebrain.media import info
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=10:d=4", str(clip)], check=True)
    steps = arsenal._try_steps(arsenal.get("px-pair-failed-lift"))
    assert steps[0] == ("px-hit-flash-red", True, False) and ("px-rain", False, True) in steps
    out, notes = arsenal.try_on("px-hit-flash", clip, 2.0, tmp_path / "try.mp4", before=1.0, after=1.0)
    assert out.exists() and len(notes) == 1 and "peak on the hit" in notes[0]
    assert abs(info(str(out)).duration - 2.0) < 0.25
    with pytest.raises(EditError):
        arsenal.try_on("px-hit-flash", clip, 9.0, tmp_path / "x.mp4")


def test_pixel_shop_and_transform():
    html, d = build("pixel_shop", {"money": 300, "items": [["BELT", 120], ["FEE", 150]]})
    assert html.count("class='it'") == 2 and d >= 4.0
    for bad in ({"items": []}, {"items": [["X", "lots"]]}, {"items": [["X"]]}):
        with pytest.raises(EditError):
            build("pixel_shop", bad)
    html, d = build("pixel_transform", {"before": "Day 1", "after": "Day 90", "swaps": 6})
    assert "DAY 90" in html and d == 4.0
    for bad in ({"after": " "}, {"swaps": 1}, {"burst_at": 9}):
        with pytest.raises(EditError):
            build("pixel_transform", bad)


def test_house_look_sounds_are_all_made_here():
    # every sound a house-look entry asks for comes from `stylebrain sfx-basics`, so nothing has to be downloaded
    from stylebrain.sfx import BASICS
    made = {t for _src, _chain, tags in BASICS.values() for t in tags} | set(BASICS)
    wanted = {s["tag"] for e in arsenal.search(style="pixel") for s in e.get("sfx", [])}
    assert wanted - made == set()
    for chip in ("coin", "jump", "hit8", "lowhp", "miss", "fanfare", "tick"):
        assert chip in BASICS


def test_frame1_settle_and_skip(tmp_path):
    pytest.importorskip("playwright")
    from stylebrain.effects import render_template
    from stylebrain.media import info
    params = {"text": "NEW PR", "entry": "step_pop", "exit": "none", "look": "pixel", "family": "pixel",
              "at": 0.2, "duration": 1.5}
    t = arsenal.settle_time("text_fx", params, width=90, height=160)
    assert 0.2 <= t <= 0.8
    full = render_template("text_fx", params, tmp_path / "a.mov", 10, 90, 160)
    cut = render_template("text_fx", params, tmp_path / "b.mov", 10, 90, 160, skip=t)
    assert full.frames - cut.frames == round(t * 10)
    assert info(cut.path).frames == cut.frames
    row = arsenal.frame1([{"id": "late", "kind": "text", "template": "text_fx", "params": params}], 90, 160)[0]
    assert row == {"id": "late", "on_frame_1": False, "settle": pytest.approx(t)}


def test_round20_gaps_and_cta_lift_templates():
    rows = arsenal.gaps()
    assert {r["beat"] for r in rows} == set(arsenal.BEAT_PICKS)
    assert [r["total"] for r in rows] == sorted(r["total"] for r in rows)
    assert all(r["total"] >= 10 for r in rows)                  # round 20 filled next loop and cta
    assert "beat" in arsenal.gaps_text(rows)
    html, d = build("pixel_save", {"line": "Save this for leg day?", "done": "SAVED!"})
    assert "SAVED!" in html and d > 0
    html, d = build("pixel_continue", {"start": 5, "per": 0.4})
    assert "CONTINUE?" in html and d >= 5 * 0.4
    html, d = build("pixel_charge", {"label": "POWER", "at": 0.2, "full_at": 1.5})
    assert "MAX!" in html and d > 1.5
    for t, bad in (("pixel_save", {"done": ""}), ("pixel_continue", {"start": 0}),
                   ("pixel_charge", {"at": 2, "full_at": 1})):
        with pytest.raises(EditError):
            build(t, bad)
    for i in ("px-save-screen", "px-follow-yesno", "px-continue", "px-charge"):
        assert arsenal.get(i)


def test_round21_low_point_and_lift_templates():
    html, d = build("pixel_status", {"name": "Michael", "status": "sore", "tone": "purple"})
    assert "MICHAEL" in html and "SORE" in html and d > 0
    html, d = build("pixel_dots", {"line": "Not today.", "dots": 3, "at": 0.3, "per": 0.5})
    assert "Not today." in html and d >= 0.3 + 1.5 + 1.0
    html, d = build("pixel_timing", {"word": "good lift", "at": 1.4, "zone": [0.6, 0.8]})
    assert "GOOD LIFT" in html and "Z=0.7000" in html and d > 1.4
    html, d = build("pixel_plates", {"plates": [25, 20], "bar": 20})
    assert '"110"' in html and html.count("class='pl'") == 4      # bar + 2 x (25 + 20), a plate each side
    for t, bad in (("pixel_status", {"tone": "pink"}), ("pixel_dots", {"dots": 0}),
                   ("pixel_timing", {"zone": [0.8, 0.6]}), ("pixel_plates", {"plates": []})):
        with pytest.raises(EditError):
            build(t, bad)
    rows = {r["beat"]: r["total"] for r in arsenal.gaps()}
    assert rows["low point"] >= 18 and rows["lift"] >= 19      # round 21 filled these


def test_round22_rewind_and_ending_entries():
    html, d = build("pixel_rewind", {"start": "1:05", "per": 0.02, "line": "Again."})
    assert "N=65" in html and "REWIND" in html and "Again." in html and d >= 65 * 0.02
    for bad in ({"start": "abc"}, {"start": "0:00"}, {"start": "0:75"}, {"word": " "}):
        with pytest.raises(EditError):
            build("pixel_rewind", bad)
    for i in ("px-rewind", "px-tr-loop", "px-cap-cta", "px-cap-cta-tag", "px-pair-save-cta",
              "px-pair-loop-back", "px-pair-follow-next"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["cta"]["caption"] >= 1 and rows["next loop"]["pairing"] >= 3


def test_round23_record_table_and_payoff_hook_entries():
    html, d = build("pixel_record", {"scores": [["2025", "780 KG"]], "new": ["2026", "811 KG"], "at": 0.5})
    assert "BEST TOTAL" in html and "811 KG" in html and "N=1" in html and d > 0.5
    for bad in ({"scores": []}, {"new": ["x"]}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_record", bad)
    for i in ("px-record", "px-cap-payoff-number", "px-cap-hook-drop", "px-cut-cold-open", "px-cut-payoff-ramp"):
        assert arsenal.get(i)["style"] == "pixel"
    assert min(r["total"] for r in arsenal.gaps()) >= 17


def test_round24_goes_with_index_and_quest_card():
    mates = {m["pairing"]: m["with"] for m in arsenal.goes_with("px-plates")}
    assert mates["px-pair-weight-reveal"] == ["px-timing"]
    assert "goes with: px-plates" in arsenal.describe(arsenal.get("px-timing"))
    assert "--hit (its peak" in arsenal.describe(arsenal.get("px-charge"))
    assert arsenal.goes_with("no-such-id") == []
    html, _ = build("pixel_quest", {"goal": "Run a 6 minute mile", "by": "Day 30", "reward": ""})
    assert "Run a 6 minute mile" in html and "Day 30" in html and "REWARD" not in html
    with pytest.raises(EditError):
        build("pixel_quest", {"goal": " "})
    assert arsenal.settle_time("pixel_quest", {}) <= 0.3          # readable on frame 1


def test_round25_stakes_value_cta_entries():
    for i in ("px-tx-stakes", "px-tx-value-step", "px-tr-walkup", "px-cut-value-punch", "px-cut-cta-punch",
              "px-pair-value-list"):
        e = arsenal.get(i)
        assert e["style"] == "pixel"
        if "template" in e:
            html, d = build(e["template"], e["params"])
            assert d > 0
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["cta"]["cut"] >= 1 and rows["value"]["cut"] >= 1 and rows["lift"]["transition"] >= 1
    assert "px-pair-value-list" in {m["pairing"] for m in arsenal.goes_with("px-tx-value-step")}


def test_round26_pause_screen_and_joke_low_stakes_entries():
    html, d = build("pixel_freeze", {"label": "Yep. That's me.", "at": 0.2})
    assert "PAUSE" in html and "That" in html and d > 0.2
    with pytest.raises(EditError):
        build("pixel_freeze", {"label": ""})
    for i in ("px-freeze", "px-tr-joke-cut", "px-cap-low", "px-cap-payoff-tag", "px-pair-stakes-set",
              "px-pair-joke-pause"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["joke"]["transition"] >= 1 and rows["low point"]["caption"] >= 2 and rows["stakes"]["pairing"] >= 2


def test_round27_trade_screen_and_loop_cta_entries():
    html, d = build("pixel_trade", {"line": "Send this to him.", "give": "you", "get": "partner"})
    assert "PARTNER" in html and "Send this to him." in html and d >= 0.4 + 0.8
    for bad in ({"sprite": "nope"}, {"line": ""}, {"travel": 0}):
        with pytest.raises(EditError):
            build("pixel_trade", bad)
    for i in ("px-trade-share", "px-tx-part2", "px-cap-loop-line", "px-pair-deadpan-loop", "px-pair-share-cta"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r["total"] for r in arsenal.gaps()}
    assert rows["cta"] >= 22 and rows["next loop"] >= 22


def test_round28_stamp_and_payoff_low_point_entries():
    html, d = build("pixel_stamp", {"word": "cleared", "at": 0.3, "tilt": -8})
    assert "CLEARED" in html and "R=-8" in html and d > 0.3
    for bad in ({"word": ""}, {"tilt": 45}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_stamp", bad)
    for i in ("px-stamp", "px-stamp-missed", "px-tr-reveal-grid", "px-cut-hook-midline",
              "px-pair-goal-fail-win", "px-pair-bad-day"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r["total"] for r in arsenal.gaps()}
    assert rows["low point"] >= 24 and rows["payoff"] >= 25


def test_round29_attempt_card_and_lift_cta_loop_entries():
    html, _ = build("pixel_attempt", {"lift": "bench", "attempt": 2, "weight": "150 kg", "note": "opener"})
    assert "BENCH" in html and "2ND ATTEMPT" in html and "150 KG" in html and "OPENER" in html
    for bad in ({"attempt": 5}, {"weight": ""}):
        with pytest.raises(EditError):
            build("pixel_attempt", bad)
    assert arsenal.settle_time("pixel_attempt", {}) <= 0.3
    for i in ("px-attempt", "px-tx-rep-call", "px-tx-lockout", "px-tr-cta-shrink", "px-cut-loop-trim"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["lift"]["text"] >= 4 and rows["cta"]["transition"] >= 2 and rows["next loop"]["cut"] >= 2


def test_round30_interrupt_and_turn_entries():
    html, d = build("pixel_interrupt", {"first": "I was ready", "then": "Then it broke.", "cut": 1.0})
    assert "I was ready" in html and "Then it broke." in html and d > 1.0 + 0.5
    for bad in ({"first": ""}, {"cut": 0}):
        with pytest.raises(EditError):
            build("pixel_interrupt", bad)
    for i in ("px-interrupt", "px-tx-but", "px-cap-turn", "px-tr-value-fade", "px-pair-turn"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["turn"]["text"] >= 4 and rows["value"]["transition"] >= 2


def test_round31_toast_and_joke_cta_value_entries():
    html, d = build("pixel_toast", {"title": "achievement", "line": "Third coffee", "sprite": "star"})
    assert "ACHIEVEMENT" in html and "Third coffee" in html and d > 0
    for bad in ({"sprite": "nope"}, {"line": ""}, {"at": 2.8}):
        with pytest.raises(EditError):
            build("pixel_toast", bad)
    for i in ("px-toast-joke", "px-toast-cta", "px-tx-me", "px-cap-joke-drop", "px-cut-value-broll"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["joke"]["text"] >= 3 and rows["value"]["cut"] >= 2 and rows["cta"]["total"] >= 24


def test_round32_scan_and_hook_cta_lift_entries():
    html, d = build("pixel_scan", {"readout": "Form check", "x": 0.4, "y": 0.5, "w": 0.3, "h": 0.2})
    assert "FORM CHECK" in html and html.count("class='c ") == 4 and d > 0.9
    for bad in ({"readout": ""}, {"w": 0.9}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_scan", bad)
    for i in ("px-scan", "px-scan-gear", "px-tr-lift-bars", "px-cap-payoff-box", "px-pair-hook-scan", "px-pair-cta-unlock"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["hook"]["pairing"] >= 4 and rows["lift"]["transition"] >= 2 and rows["cta"]["pairing"] >= 4


def test_round33_name_entry_and_cta_loop_value_entries():
    html, d = build("pixel_name_entry", {"word": "program", "prompt": "comment", "at": 0.3, "per": 0.25})
    assert '"PROGRAM"' in html and "COMMENT" in html and html.count("class='sl'") == 7 and d >= 0.3 + 7 * 0.25
    for bad in ({"word": ""}, {"word": "TOO LONG WORD"}, {"per": 0}):
        with pytest.raises(EditError):
            build("pixel_name_entry", bad)
    for i in ("px-name-entry", "px-tx-follow", "px-tx-again", "px-tr-low-drip", "px-pair-value-scan", "px-cut-cta-hold"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["cta"]["cut"] >= 2 and rows["next loop"]["text"] >= 3 and rows["value"]["pairing"] >= 4


def test_round34_warning_banner_and_hook_joke_lift_entries():
    html, d = build("pixel_warning", {"line": "This will fix it.", "word": "warning"})
    assert "WARNING" in html and "This will fix it." in html and d > 0
    for bad in ({"line": ""}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_warning", bad)
    assert arsenal.settle_time("pixel_warning", {}) <= 0.3
    for i in ("px-warning", "px-warning-joke", "px-tr-joke-swirl", "px-cap-lift-tag", "px-cut-lift-angle"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["joke"]["transition"] >= 2 and rows["lift"]["caption"] >= 4 and rows["hook"]["total"] >= 29


def test_pages_turn_ligatures_off():
    from stylebrain.pagekit import _page
    assert "font-variant-ligatures:none" in _page("<p>fix</p>", "", 1080, 1920)


def test_pixel_sign_covers_an_exact_box():
    html, d = build("pixel_sign", {"text": "405 AT|175 LB", "rect": [0.1, 0.1, 0.9, 0.25], "duration": 2.7})
    assert d == 2.7 and "405 AT" in html and "175 LB" in html
    # the box sits at the rect on a 1080x1920 frame, opaque fill, and press for short lines
    assert "left:108px;top:192px;width:864px;height:288px" in html
    assert "Press Start 2P','Pixelify" in html
    long_html, _ = build("pixel_sign", {"text": "MY FOUR DAY BENCH BLOCK"})
    assert "font-family:'Pixelify Sans'" in long_html
    for bad in ({"text": ""}, {"rect": [0.9, 0.1, 0.1, 0.2]}, {"rect": [0.1, 0.1]}, {"exit": "fade"},
                {"at": 5, "duration": 3}, {"text": "A|B|C|D"}, {"family": "comic"}):
        with pytest.raises(EditError):
            build("pixel_sign", bad)
    entry = arsenal.get("px-sign-cover")
    assert entry["style"] == "pixel" and entry["template"] == "pixel_sign" and "hook" in entry["beats"]


def test_pixel_menu_can_use_press_start_for_words_with_c():
    html, _ = build("pixel_menu", {"options": ["NECK", "FEET", "DRIVE"], "columns": 3, "family": "press"})
    assert "font-family:'Press Start 2P'" in html
    plain, _ = build("pixel_menu", {"options": ["NECK"]})
    assert "font-family:'Pixelify Sans'" in plain
    with pytest.raises(EditError):
        build("pixel_menu", {"family": "comic"})


def test_pixel_hud_can_use_press_start_so_lv5_reads_as_5():
    html, _ = build("pixel_hud", {"name": "FATIGUE", "level": 5, "family": "press"})
    assert "font-family:'Press Start 2P'" in html and "Lv5" in html
    with pytest.raises(EditError):
        build("pixel_hud", {"name": "X", "family": "comic"})


def test_sign_card_matches_a_videos_own_look():
    html, d = build("sign_card", {"text": "how i cheat|on bench", "rect": [0.1, 0.1, 0.9, 0.25], "family": "condensed",
                                  "fill": "#e3203b", "accent": "#ffc2dc", "tilt": -3, "entry": "slam", "duration": 2})
    assert d == 2 and "HOW I CHEAT" in html and "ON BENCH" in html
    assert "left:108px;top:192px;width:864px;height:288px" in html and "background:#e3203b" in html
    assert "'Anton'" in html and ".sg div+div{color:#ffc2dc}" in html
    striped, _ = build("sign_card", {"text": "I HERNIATED A DISC", "stripe": "#f5c518", "family": "tall"})
    assert "repeating-linear-gradient(-45deg,#f5c518" in striped and "'Bebas Neue'" in striped
    for bad in ({"text": ""}, {"rect": [0.5, 0.1, 0.2, 0.3]}, {"entry": "spin"}, {"exit": "fade"}, {"tilt": 40},
                {"radius": 0.9}, {"family": "comic"}, {"at": 4, "duration": 3}):
        with pytest.raises(EditError):
            build("sign_card", bad)
    assert arsenal.get("tx-sign-card")["template"] == "sign_card"


def test_a_number_given_as_on_screen_text_is_drawn_as_text():
    # effect-place --set text=405 reads 405 as a number
    html, _ = build("wipe", {"kind": "word", "text": 405, "duration": 0.7})
    assert "405" in html
    html, _ = build("text_fx", {"text": 2.5})
    assert "2.5" in html


def test_a_boxed_label_comes_in_whole_so_the_box_is_never_empty():
    html, _ = build("text_fx", {"text": "MAX PR +20%", "entry": "drop", "look": "box"})
    assert ".t{display:inline-block" in html and "animation:in" in html.split(".t{", 1)[1].split("}", 1)[0]
    plain, _ = build("text_fx", {"text": "MAX PR", "entry": "drop", "look": "outline"})
    assert "class='u'" in plain


def test_round35_mail_and_cta_low_stakes_entries():
    html, d = build("pixel_mail", {"line": "Comment PLAN.", "sender": "coach"})
    assert "NEW MESSAGE" in html and "FROM: COACH" in html and "Comment PLAN." in html and d > 0
    for bad in ({"line": ""}, {"sender": " "}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_mail", bad)
    for i in ("px-mail", "px-mail-low", "px-cap-cta-drop", "px-tr-cta-doors", "px-cap-low-cursor",
              "px-cut-stakes-walkup"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["cta"]["total"] >= 25 and rows["stakes"]["cut"] >= 1 and rows["low point"]["caption"] >= 4


def test_round36_loading_bar_and_hook_lift_value_entries():
    html, d = build("pixel_loading", {"label": "loading squat", "done": "go"})
    assert "LOADING SQUAT" in html and '"GO"' in html and d > 0
    for bad in ({"label": ""}, {"fill": 0}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_loading", bad)
    for i in ("px-loading", "px-tx-lift-name", "px-tr-lift-checker", "px-cap-hook-cursor", "px-cap-value-tag",
              "px-tr-value-drip", "px-cut-hook-punch"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["hook"]["total"] >= 32 and rows["lift"]["total"] >= 33 and rows["value"]["total"] >= 29


def test_round37_chest_and_payoff_cta_low_entries():
    html, d = build("pixel_chest", {"item": "600 lb squat", "title": "you got"})
    assert "YOU GOT" in html and "600 LB SQUAT" in html and d > 0
    for bad in ({"item": ""}, {"title": " "}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_chest", bad)
    for i in ("px-chest", "px-chest-cta", "px-cap-payoff-drop", "px-tr-payoff-ball", "px-tx-cta-save",
              "px-tr-low-fade"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["payoff"]["total"] >= 34 and rows["cta"]["total"] >= 25 and rows["low point"]["total"] >= 29


def test_round38_thought_bubble_and_joke_hook_value_entries():
    html, d = build("pixel_thought", {"line": "One more set."})
    assert "One more set." in html and html.count("class='dt'") == 3 and d > 0
    for bad in ({"line": ""}, {"at": 9}, {"x": 1.2}):
        with pytest.raises(EditError):
            build("pixel_thought", bad)
    for i in ("px-thought", "px-tx-joke-shake", "px-tx-joke-blink", "px-tr-joke-flash", "px-tr-hook-bars",
              "px-cut-value-slow"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["joke"]["total"] >= 34 and rows["hook"]["total"] >= 33 and rows["value"]["cut"] >= 3


def test_round39_tier_list_and_value_low_entries():
    html, d = build("pixel_tiers", {"picks": [["s", "Pause squat"], ["c", "Leg ext"]], "title": "ranking"})
    assert "RANKING" in html and "Pause squat" in html and d >= 0.6 * 2 + 1.5
    for bad in ({"picks": []}, {"picks": [["Z", "x"]]}, {"tiers": "SQ"}, {"step": 0}):
        with pytest.raises(EditError):
            build("pixel_tiers", bad)
    for i in ("px-tiers", "px-tiers-joke", "px-pair-hook-tiers", "px-pair-value-save", "px-cap-low-box",
              "px-cut-low-linger"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["low point"]["total"] >= 29 and rows["value"]["total"] >= 29 and rows["hook"]["pairing"] >= 5


def test_round40_judging_lights_and_lift_payoff_entries():
    html, d = build("pixel_lights", {"lights": "wwr"})
    assert "GOOD LIFT" in html and html.count("class='lp'") == 3 and d > 0
    assert "NO LIFT" in build("pixel_lights", {"lights": "RRW"})[0]
    for bad in ({"lights": "WW"}, {"lights": "WWX"}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_lights", bad)
    for i in ("px-lights", "px-lights-miss", "px-tr-lift-shrink", "px-tx-lift-depth", "px-cap-lift-cursor"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["lift"]["total"] >= 39 and rows["payoff"]["total"] >= 35


def test_round41_odds_roll_and_stakes_cta_entries():
    html, d = build("pixel_odds", {"label": "odds", "value": 80})
    assert "ODDS" in html and "V=80" in html and "#38a050" in html and d > 0
    for bad in ({"label": ""}, {"value": 101}, {"roll": 0}, {"at": 9}):
        with pytest.raises(EditError):
            build("pixel_odds", bad)
    for i in ("px-odds", "px-tx-stakes-last", "px-cap-stakes-tag", "px-pair-stakes-odds", "px-cap-cta-cursor",
              "px-tr-cta-grid"):
        assert arsenal.get(i)["style"] == "pixel"
    rows = {r["beat"]: r for r in arsenal.gaps()}
    assert rows["stakes"]["total"] >= 40 and rows["cta"]["total"] >= 25


def test_round42_any_look_plan_tint_and_general_entries():
    from stylebrain import pixel
    beats = [{"label": "hook", "start": 0}, {"label": "value", "start": 4}, {"label": "lift", "start": 9},
             {"label": "payoff", "start": 13}, {"label": "cta", "start": 17}]
    rows = arsenal.plan(beats, 20)                                       # default: any look
    for r in rows:
        looks = [arsenal.get(o["id"]).get("style") or "general" for o in r["options"]]
        assert len(set(looks)) >= 2, (r["label"], looks)                  # options alternate between looks
    pal = pixel.palette_from("#2f8fa0")
    assert pal["accent"] == "#2f8fa0" and pal["fill"] == "#f8f8f8"
    assert pixel.palette_from("#2f8fa0", dark=True)["fill"] != "#f8f8f8"
    html, _ = build("pixel_chest", {"palette": "#2f8fa0/dark"})
    assert "#2f8fa0" in html
    with pytest.raises(EditError):
        build("pixel_chest", {"palette": "teal"})
    cols = [{"hex": "#0c0c0c", "share": 0.6}, {"hex": "#f4f4f4", "share": 0.2}, {"hex": "#2f8fa0", "share": 0.1},
            {"hex": "#8a8a8a", "share": 0.1}]
    assert arsenal.pick_accent(cols) == "#2f8fa0"
    assert arsenal.pick_accent([{"hex": "#777777", "share": 1}]) == "#5a7a9a"
    assert arsenal.tint("px-chest", cols) == {"palette": "#2f8fa0"}
    assert arsenal.tint("px-chest", cols, dark=True) == {"palette": "#2f8fa0/dark"}
    assert arsenal.tint("hook-slam", cols) == {"accent": "#2f8fa0"}
    assert arsenal.tint("px-cut-hook-punch", cols) == {}
    new = ["gx-meet-lights", "gx-weight-tag", "gx-checklist", "gx-rep-counter", "tx-cta-tall", "tx-stakes-serif",
           "tx-pr-neon", "tx-value-mono", "cap-cta-underline", "cap-lift-tall"]
    for i in new:
        e = arsenal.get(i)
        assert (e.get("style") or "general") == "general"
        build(e["template"], e["params"])
    fams = {arsenal.get(i)["params"].get("family") for i in new} - {None}
    assert {"tall", "serif", "condensed", "mono", "clean"} <= fams
    rows = {r["beat"]: r for r in arsenal.gaps("general")}
    assert rows["cta"]["total"] >= 5 and rows["lift"]["total"] >= 10 and rows["value"]["graphic"] >= 1


def test_round43_named_looks():
    assert {"pixel", "cinematic", "clean-teaching", "neon-night", "editorial"} <= set(arsenal.LOOKS)
    for name in arsenal.LOOKS:
        found = arsenal.search(look=name)
        assert len(found) >= 10, name
        assert all(name in arsenal.entry_looks(e) for e in found)
    assert all(e.get("style") == "pixel" for e in arsenal.search(look="pixel"))
    assert not any(e.get("style") == "pixel" for e in arsenal.search(look="cinematic"))
    with pytest.raises(EditError):
        arsenal.search(look="vaporwave")
    beats = [{"label": "hook", "start": 0}, {"label": "stakes", "start": 3}, {"label": "payoff", "start": 9},
             {"label": "cta", "start": 13}]
    rows = arsenal.plan(beats, 16, look="cinematic")
    ids = [o["id"] for r in rows for o in r["options"]] + [r["transition"]["id"] for r in rows if r.get("transition")]
    assert ids and all("cinematic" in arsenal.entry_looks(arsenal.get(i)) for i in ids)
    for i in ("tr-cine-dip", "tr-cine-leak", "tr-teach-swipe", "tr-neon-glitch", "tx-cine-loop", "tx-neon-follow",
              "tx-ed-stakes", "tx-ed-cta-box", "cap-value-boxed", "gx-teach-label", "gx-ed-checklist"):
        e = arsenal.get(i)
        assert e.get("looks") and (e.get("style") or "general") == "general"
        build(e["template"], e["params"])
    assert "cinematic" in arsenal.looks_text()
    rows = {r["beat"]: r for r in arsenal.gaps("general")}
    assert rows["cta"]["total"] >= 9 and rows["stakes"]["transition"] >= 2


def test_round44_cinematic_and_neon_cover_every_beat():
    new = ["tx-cine-hook", "tx-cine-lift", "tx-cine-joke", "tx-cine-value", "tx-cine-cta", "tx-neon-hook",
           "tx-neon-joke", "tx-neon-value", "cap-cine-subtitle", "cap-neon-value", "cap-neon-cta"]
    for i in new:
        e = arsenal.get(i)
        build(e["template"], e["params"])
    for look in ("cinematic", "neon-night"):
        found = arsenal.search(look=look)
        for beat, (serves, _) in arsenal.BEAT_PICKS.items():
            assert any(set(serves) & {b.lower() for b in e["beats"]} for e in found), (look, beat)
    assert all(arsenal.get(i)["params"].get("family") in ("serif", None) or "cine" not in i or
               arsenal.get(i)["template"] == "spaced_title" for i in new)


def test_round45_every_named_look_covers_every_beat_and_field_report():
    assert "field-report" in arsenal.LOOKS
    for look in arsenal.LOOKS:
        found = arsenal.search(look=look)
        for beat, (serves, _) in arsenal.BEAT_PICKS.items():
            assert any(set(serves) & {b.lower() for b in e["beats"]} for e in found), (look, beat)
    for i in ("tx-field-hook", "tx-field-stakes", "tx-field-payoff", "tx-field-lift", "tx-field-joke",
              "tx-field-value", "tx-field-low", "tx-field-cta", "cap-field-talk", "tr-field-shutter",
              "tx-teach-hook", "tx-ed-hook"):
        e = arsenal.get(i)
        build(e["template"], e["params"])
    rows = arsenal.plan([{"label": "hook", "start": 0}, {"label": "stakes", "start": 3},
                         {"label": "payoff", "start": 10}], 14, look="field-report")
    assert all("field-report" in arsenal.entry_looks(arsenal.get(o["id"])) for r in rows for o in r["options"])


def test_round46_volume_slider_follows_the_song(tmp_path):
    from stylebrain import media, music
    song = tmp_path / "song.wav"                      # a hit every half second (120 BPM)
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
               "aevalsrc='sin(2*PI*80*t)*exp(-12*mod(t,0.5))':d=4:s=22050", str(song)])
    loud = music.loudness(song, 0, 4)
    assert len(loud) in (119, 120) and max(loud) == pytest.approx(1, abs=0.01)
    assert loud[1] > loud[12]                          # loud on the hit, quiet before the next
    lv = music.volume_levels(song, 0, 4)
    first, last = [v for t, v in lv if t < 1], [v for t, v in lv if t > 3]
    assert max(last) > max(first) + 0.4 and max(last) > 0.85  # builds toward full
    assert max(last) - min(last) > 0.1                         # and pulses between hits
    follow = music.volume_levels(song, 0, 4, mode="follow", react=0)
    assert max(v for _, v in follow) > 0.9 and min(v for t, v in follow if t > 0.5) < 0.6
    assert music.slider_levels(2, [0.1, 0.5, 0.9]) == [[0.0, 0.1], [1.0, 0.5], [2.0, 0.9]]
    for bad in ([0.5], [[0, 2], [1, 1]], "loud"):
        with pytest.raises(EditError):
            music.slider_levels(2, bad)
    with pytest.raises(EditError):
        music.level_track([0.5, 0.5], mode="wobble")
    html, d = build("volume_slider", {"audio": str(song), "duration": 3})
    assert "const L=[[0.0," in html and d == 3
    assert "translateX" in build("volume_slider", {"kind": "hud"})[0]
    for bad in ({"kind": "dial"}, {"at": 2.8}, {"size": 4}, {"audio": str(tmp_path / "none.wav")}):
        with pytest.raises(EditError):
            build("volume_slider", bad)
    html, _ = build("pixel_volume", {"levels": [[0, 0.2], [1, 1]], "segments": 8, "label": "vol"})
    assert html.count("class='sg'") == 8 and "VOL" in html and "#e83828" in html
    with pytest.raises(EditError):
        build("pixel_volume", {"segments": 2})
    for i in ("gx-volume-build", "gx-volume-follow", "gx-volume-hud", "px-volume", "px-volume-follow"):
        e = arsenal.get(i)
        build(e["template"], e["params"])
    assert arsenal.get("px-volume")["style"] == "pixel" and "cinematic" in arsenal.entry_looks(arsenal.get("gx-volume-build"))
    assert arsenal.tint("gx-volume-build", [{"hex": "#2f8fa0", "share": 1}]) == {"accent": "#2f8fa0"}
    assert arsenal.get("pair-volume-drop")["kind"] == "pairing"


def test_round47_every_look_has_a_transition_for_every_beat():
    for look in [k for k in arsenal.LOOKS if k != "pixel"]:
        found = arsenal.search(look=look, kind="transition")
        for beat, (tags, _) in arsenal.BEAT_PICKS.items():
            assert any(set(e["beats"]) & set(tags) for e in found), (look, beat)
    for e in arsenal.search(kind="transition"):          # every colour an entry sets shows on screen
        if e.get("template") != "wipe":
            continue
        html, _ = build("wipe", e["params"])
        for key in ("color", "color2"):
            if key in e["params"]:
                assert e["params"][key] in html, (e["id"], key)


def test_round48_control_center_and_brightness(tmp_path):
    from stylebrain import bake, media
    song = tmp_path / "song.m4a"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "aevalsrc='sin(2*PI*80*t)*exp(-12*mod(t,0.5))':d=4",
               "-metadata", "title=Test Song", "-metadata", "artist=Test Artist", str(song)])
    html, d = build("control_center", {"audio": str(song), "focus_at": 1.0, "duration": 4})
    assert "Test Song" in html and "Test Artist" in html and "Do Not Disturb" in html and d == 4
    assert "Lock In" in build("control_center", {"title": "x", "focus": "Lock In", "focus_at": 1.0})[0]
    for bad in ({"at": 3.5}, {"tilt": 60}, {"close": 0.2}, {"focus_at": 3.5}, {"art": str(tmp_path / "none.jpg")}):
        with pytest.raises(EditError):
            build("control_center", bad)
    html, _ = build("brightness_slider", {"levels": [[0, 0.6], [1, 0.1]]})
    assert "class='dm'" in html and "B0=0.6" in html and "<circle" in html
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x112:r=10:d=2", str(clip)])
    out = bake.brightness(str(clip), str(tmp_path / "b.mp4"), [[0, 0.5], [1, 0.0], [1.5, 1.0]])

    def luma(t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", out, "-frames:v", "1", "-vf", "scale=1:1",
                       "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        return r.stdout[0]
    assert luma(0.95) < luma(0.05) - 15 and luma(1.8) > luma(0.05) + 15
    with pytest.raises(EditError):
        bake.brightness(str(clip), str(tmp_path / "x.mp4"), [[0, 0.5]])
    for i in ("gx-control-center", "gx-control-center-focus", "gx-control-center-wall", "gx-brightness-dim",
              "gx-brightness-up"):
        e = arsenal.get(i)
        build(e["template"], e["params"])
    assert arsenal.get("pair-phone-swipe-drop")["kind"] == "pairing"


def test_round49_more_fonts_any_template_can_take(tmp_path):
    from pathlib import Path
    from stylebrain import pagekit
    from stylebrain.textfx import FAMILIES
    fonts = Path(pagekit.__file__).parent / "fonts"
    for key, (family, file) in pagekit.EMBEDDED.items():
        assert (fonts / file).stat().st_size > 10_000, key
        assert (fonts / f"OFL-{Path(file).stem}.txt").exists(), key
    assert {"simple", "bold", "handwritten", "condensed", "serif", "mono"} <= set(pagekit.FONT_GROUPS)
    assert all(k in pagekit.EMBEDDED for g in pagekit.FONT_GROUPS.values() for k in g)
    for name in ("caveat", "archivo", "dmserif", "barlow"):
        html, _ = build("pixel_odds", {"font": name})            # any template takes any font
        assert pagekit.EMBEDDED[name][0] in html and "@font-face" in html
    for fam in ("hand", "marker", "black", "narrow", "oswald", "round", "serif", "mono"):
        html, _ = build("text_fx", {"text": "test", "family": fam})
        assert FAMILIES[fam][2] and pagekit.EMBEDDED[FAMILIES[fam][2]][0] in html
    assert "handwritten" in pagekit.fonts_text()
    page, h = pagekit.font_sheet_page("Bench 405")
    assert page.count("class='r'") == len({k for g in pagekit.FONT_GROUPS.values() for k in g}) and h > 1000
    for i in ("tx-hand-note", "tx-hand-diary", "tx-black-hook", "tx-narrow-stakes", "tx-serif-payoff",
              "tx-round-value", "cap-hand-talk", "cap-narrow-hype"):
        e = arsenal.get(i)
        assert e.get("looks")
        build(e["template"], e["params"])


def test_round50_spin_stretch_ripple_fisheye_bounce(tmp_path):
    import numpy as np
    from stylebrain import bake, media, transitions
    yy, xx = np.mgrid[0:96, 0:54]
    frame = np.stack([(xx * 4) % 256, (yy * 2) % 256, ((xx + yy) * 3) % 256], -1).astype(np.uint8)
    for kind in ("spin", "stretch", "ripple"):
        assert kind in transitions.KINDS
        assert (transitions.blur_frame(frame, 0, kind) == frame).all()
        moved = transitions.blur_frame(frame, 0.8, kind)
        assert moved.shape == frame.shape and np.abs(moved.astype(int) - frame).mean() > 5, kind
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).astype(int)
    fe = bake.fisheye(str(clip), str(tmp_path / "fe.mp4"), 0.5, 1.5, 0.8)
    assert np.abs(grab(fe, 1.0) - grab(clip, 1.0)).mean() > 5 and np.abs(grab(fe, 0.1) - grab(clip, 0.1)).mean() < 3
    bo = bake.bounce(str(clip), str(tmp_path / "bo.mp4"), 1.0, 0.2, 0.5)
    assert np.abs(grab(bo, 1.05) - grab(clip, 1.05)).mean() > 5 and np.abs(grab(bo, 1.8) - grab(clip, 1.8)).mean() < 3
    for bad in ({"strength": 2}, {"start": 1.5, "end": 1.0}):
        with pytest.raises(EditError):
            bake.fisheye(str(clip), str(tmp_path / "x.mp4"), **bad)
    with pytest.raises(EditError):
        bake.bounce(str(clip), str(tmp_path / "x.mp4"), 1.0, amount=0.5)
    for i in ("cut-spin", "cut-stretch", "cut-ripple", "cut-fisheye", "cut-bounce"):
        e = arsenal.get(i)
        assert e["kind"] == "cut" and e.get("looks") and "offer it" in e["about"]


def test_text_always_holds_whole_and_still_long_enough_to_read():
    import re
    from stylebrain import textfx
    # a long letter-by-letter line on a short duration: the exit used to start the moment it assembled
    line = "the bar moved faster on rep five"
    html, total = textfx.text_fx(line, entry="letters", exit="fade", duration=1.0)
    out_at = float(re.search(r"animation:out [\d.]+s ease-in ([\d.]+)s", html).group(1))
    landed = textfx.assembled_at(line, "letters")
    assert out_at - landed >= textfx.MIN_STABLE - 1e-3   # times are written to the ms
    assert total >= out_at + 0.3 - 1e-3
    # a short pop that already holds long enough keeps the length asked for
    _, total = textfx.text_fx("PR", entry="pop", duration=2.0)
    assert total == 2.0


def test_long_text_holds_long_enough_to_read_at_17_characters_a_second():
    import re
    from stylebrain import textfx
    line = "three plates on the bar and I still have two reps left in me"   # 60 characters
    assert abs(textfx.read_hold(line) - 60 / 17) < 1e-9
    assert textfx.read_hold("PR") == textfx.MIN_STABLE
    html, total = textfx.text_fx(line, entry="pop", exit="fade", duration=2.0)
    out_at = float(re.search(r"animation:out [\d.]+s ease-in ([\d.]+)s", html).group(1))
    assert out_at - textfx.assembled_at(line, "pop") >= 60 / 17 - 1e-3
    assert total >= out_at + 0.3 - 1e-3

def test_round51_lyric_captions_follow_the_song(tmp_path):
    from stylebrain import lyrics
    from stylebrain.transcript import Word
    lrc = "[ar:Someone]\n[00:10.00] first line here\n[00:12.50][00:20.00] chorus line\n[00:15.00]\n[00:16.2] <00:16.2>last <00:16.8>one\n"
    assert lyrics.parse_lrc(lrc) == [(10.0, "first line here"), (12.5, "chorus line"), (16.2, "last one"),
                                     (20.0, "chorus line")]
    tl = lyrics.timed_lines(lrc=lrc, start=11.0, duration=8.0)
    assert tl[0] == {"text": "first line here", "at": 0.0, "end": 1.5, "sung": -1.0}
    assert [r["text"] for r in tl] == ["first line here", "chorus line", "last one"]
    f = tmp_path / "s.lrc"
    f.write_text(lrc)
    assert lyrics.timed_lines(lrc=str(f), start=11.0, duration=8.0) == tl
    for bad in ({"lrc": str(tmp_path / "none.lrc")}, {"lines": [[1, "x"]], "start": 30}, {}):
        with pytest.raises(EditError):
            lyrics.timed_lines(duration=5, **bad)
    words = [Word("one", 0.0, 0.3), Word("two", 0.35, 0.6), Word("three", 1.6, 1.9)]
    assert lyrics.lrc_from_words(words) == "[00:00.00] one two\n[00:01.60] three\n"
    for style in lyrics.STYLES:
        html, d = build("lyric_captions", {"lrc": lrc, "start": 11.0, "style": style, "duration": 8})
        assert ("chorus" if style == "bigword" else "chorus line") in html.lower() and d == 8   # bigword: a word at a time
    with pytest.raises(EditError):
        build("lyric_captions", {"lrc": lrc, "style": "scroll"})
    html, _ = build("pixel_lyrics", {"lines": [[0, "Go up"]], "duration": 3})
    assert "<span>G</span>" in html
    for i in ("cap-lyrics-karaoke", "cap-lyrics-apple", "cap-lyrics-pop", "px-lyrics"):
        e = arsenal.get(i)
        build(e["template"], e["params"])


def test_round54_flip_glitch_displace_particles():
    import numpy as np
    from stylebrain import transitions
    yy, xx = np.mgrid[0:96, 0:54]
    frame = np.stack([(xx * 4) % 256, (yy * 2) % 256, ((xx + yy) * 3) % 256], -1).astype(np.uint8)
    for kind in ("flip", "glitch", "displace", "particles"):
        assert kind in transitions.KINDS
        assert (transitions.blur_frame(frame, 0, kind) == frame).all()
        for out in (True, False):
            moved = transitions.blur_frame(frame, 0.8, kind, outgoing=out)
            assert moved.shape == frame.shape and np.abs(moved.astype(int) - frame).mean() > 5, kind
    # the flip turns the other way coming in
    a = transitions.blur_frame(frame, 0.7, "flip", outgoing=True).astype(int)
    b = transitions.blur_frame(frame, 0.7, "flip", outgoing=False).astype(int)
    assert np.abs(a - b).mean() > 5
    # glitch and particles are the same on a re-bake (seeded), so a cached piece matches a fresh one
    assert (transitions.blur_frame(frame, 0.5, "glitch") == transitions.blur_frame(frame, 0.5, "glitch")).all()
    for i in ("cut-flip", "cut-glitch", "cut-displace", "cut-particles"):
        e = arsenal.get(i)
        assert e["kind"] == "cut" and e.get("looks") and "offer it" in e["about"]


def test_round55_blackout_and_light_rays(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).astype(int)
    bo = bake.blackout(str(clip), str(tmp_path / "bo.mp4"), 0.8, hold=0.6, blinks=1)
    assert grab(bo, 1.25).mean() < 8 and grab(bo, 0.5).mean() > 30 and grab(bo, 1.7).mean() > 30
    with pytest.raises(EditError):
        bake.blackout(str(clip), str(tmp_path / "x.mp4"), 5.0)
    # rays brighten the dark around a bright spot, away from the light
    frame = np.zeros((120, 80, 3), np.uint8)
    frame[20:30, 35:45] = 255
    rays = bake.ray_frame(frame, 1.0, x=0.5, y=0.0, threshold=0.5)
    assert rays[34:40, 35:45].mean() > 10 and rays[100:, :].mean() < rays[34:40, 35:45].mean()
    assert (bake.ray_frame(frame, 0) == frame).all()
    lr = bake.light_rays(str(clip), str(tmp_path / "lr.mp4"), 0.5, 1.5, strength=1.0, threshold=0.5)
    assert np.abs(grab(lr, 1.0) - grab(clip, 1.0)).mean() > 2 and np.abs(grab(lr, 0.1) - grab(clip, 0.1)).mean() < 3
    for i in ("cut-blackout", "cut-light-rays"):
        e = arsenal.get(i)
        assert e["kind"] == "cut" and e.get("looks") and "offer it" in e["about"]


def test_round56_paper_scraps_and_spinning_letters():
    from stylebrain.templates import build
    html, d = build("text_fx", {"text": "Brace first", "entry": "tear_in", "exit": "tear_out", "look": "paper",
                                "uppercase": False})
    assert "clip-path:polygon(" in html and "#18181b" in html and d >= 2.0     # ink on the paper, ragged edge
    html, _ = build("text_fx", {"text": "DAY 53", "entry": "spin_letters"})
    assert html.count("class='u'") == 5 and "rotate(-240deg)" in html          # one spinning span per letter
    html, _ = build("text_fx", {"text": "PART TWO", "entry": "flip_letters"})
    assert "rotateY(-100deg)" in html
    for i in ("tx-paper-tip", "tx-paper-note", "tx-spin-letters", "tx-flip-letters"):
        assert arsenal.get(i)["looks"]


def test_round58_mask_flash_and_dream(tmp_path):
    import numpy as np
    from stylebrain import bake, media, transitions
    frame = np.full((40, 30, 3), 90, np.uint8)
    matte = np.zeros((40, 30), np.float32)
    matte[10:30, 10:20] = 1.0
    out = transitions.blur_frame(frame, 1.0, "maskflash", matte=matte)
    assert out[20, 15].tolist() == [90, 90, 90] and out[2, 2].min() > 250       # he stays, the room flashes
    assert transitions.blur_frame(frame, 1.0, "maskflash").min() > 250          # no matte: a plain flash
    assert (transitions.blur_frame(frame, 0, "maskflash", matte=matte) == frame).all()
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).astype(int)
    dr = bake.dream(str(clip), str(tmp_path / "dr.mp4"), 0.5, 1.5, 0.8)
    assert np.abs(grab(dr, 1.0) - grab(clip, 1.0)).mean() > 5 and np.abs(grab(dr, 0.1) - grab(clip, 0.1)).mean() < 3
    with pytest.raises(EditError):
        bake.dream(str(clip), str(tmp_path / "x.mp4"), strength=2)
    for i in ("cut-maskflash", "cut-dream"):
        e = arsenal.get(i)
        assert e["kind"] == "cut" and e.get("looks") and "offer it" in e["about"]


def test_round60_muffle(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=3", "-f", "lavfi",
               "-i", "anoisesrc=d=3:c=white:a=0.3", "-shortest", str(clip)])

    def highs(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-t", "0.5", "-i", str(path), "-af", "highpass=f=3000",
                       "-f", "s16le", "-ac", "1", "-ar", "16000", "-"])
        return float(np.abs(np.frombuffer(r.stdout, np.int16).astype(float)).mean())

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).reshape(224, 128).astype(int)
    out = bake.muffle(str(clip), str(tmp_path / "m.mp4"), 1.0, 2.6, cutoff=400, ring=0.5, ease=0.2)
    assert highs(out, 1.6) < 0.3 * highs(clip, 1.6)                          # muffled inside
    assert highs(out, 0.2) > 0.7 * highs(clip, 0.2)                          # untouched before
    assert grab(out, 1.6)[:8, :8].mean() < grab(clip, 1.6)[:8, :8].mean() - 5  # the corners darken
    with pytest.raises(EditError):
        bake.muffle(str(clip), str(tmp_path / "x.mp4"), cutoff=50)
    with pytest.raises(EditError):
        bake.muffle(str(clip), str(tmp_path / "x.mp4"), 2, 1)


def test_round61_horror(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "rgb24", "-"])
        return np.frombuffer(r.stdout, np.uint8).reshape(224, 128, 3).astype(int)

    def sat(img):
        return (img.max(axis=2) - img.min(axis=2)).mean()
    out = bake.horror(str(clip), str(tmp_path / "h.mp4"), 0.5, 1.6, strength=1.0, flicker=0)
    assert sat(grab(out, 1.0)) < 0.6 * sat(grab(clip, 1.0))                  # colour drained inside
    assert abs(sat(grab(out, 0.1)) - sat(grab(clip, 0.1))) < 0.15 * sat(grab(clip, 0.1))  # untouched before
    with pytest.raises(EditError):
        bake.horror(str(clip), str(tmp_path / "x.mp4"), strength=0)
    with pytest.raises(EditError):
        bake.horror(str(clip), str(tmp_path / "x.mp4"), 1.5, 1.0)


def test_round62_bakes_filter_only_their_window(tmp_path, monkeypatch):
    from stylebrain import bake, media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=64x112:r=10:d=1", str(clip)])
    seen = []
    monkeypatch.setattr(bake, "run", lambda cmd, *a, **k: seen.append(" ".join(cmd)))
    bake.dream(str(clip), str(tmp_path / "d.mp4"), 0.2, 0.6)
    bake.horror(str(clip), str(tmp_path / "h.mp4"), 0.2, 0.6)
    bake.fisheye(str(clip), str(tmp_path / "f.mp4"), 0.2, 0.6)
    for cmd in seen:     # the heavy filters and the blend are switched off outside the effect's stretch
        assert "blend=all_expr" in cmd and cmd.count("enable='between(t,0.200,0.600)'") >= 2


def test_round63_shutter(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    clip = tmp_path / "c.mp4"     # a white bar sweeping across black at 60 fps, sharp in every frame
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=60:d=1", "-f", "lavfi",
               "-i", "color=white:s=6x90:r=60:d=1", "-filter_complex", "[0][1]overlay=x='mod(t*360,160)':y=0",
               "-pix_fmt", "yuv420p", str(clip)])
    out = bake.shutter(str(clip), str(tmp_path / "s.mp4"), fps=24, angle=360)
    assert abs(media.info(out).fps - 24) < 0.01

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).reshape(90, 160).astype(int)[45]
    lit = lambda row: int((row > 40).sum())
    assert lit(grab(out, 0.5)) > 1.5 * lit(grab(clip, 0.5))     # the bar is smeared along its path
    with pytest.raises(EditError):
        bake.shutter(str(clip), str(tmp_path / "x.mp4"), fps=24, angle=10)
    slow = tmp_path / "slow.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=64x64:r=15:d=1", str(slow)])
    with pytest.raises(EditError):
        bake.shutter(str(slow), str(tmp_path / "x.mp4"), fps=24)


def test_round66_screen_overlay(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    base, rec = tmp_path / "b.mp4", tmp_path / "r.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x404040:s=120x200:r=10:d=2", str(base)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=60x100:r=10:d=1", "-vf",
               "drawbox=x=15:y=25:w=30:h=50:c=white:t=fill", str(rec)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).reshape(200, 120).astype(int)
    for mode in ("screen", "key"):
        out = bake.screen_overlay(str(base), str(rec), str(tmp_path / f"{mode}.mp4"), at=0.5, length=1.0,
                                  x=0.5, y=0.5, width=0.5, mode=mode, fade=0.05)
        g = grab(out, 1.0)
        assert g[100, 60] > 200 and abs(g[10, 10] - 64) < 12        # the white panel shows, black vanished
        assert abs(grab(out, 0.2)[100, 60] - 64) < 12               # not there before `at`
    with pytest.raises(EditError):
        bake.screen_overlay(str(base), str(rec), str(tmp_path / "x.mp4"), mode="add")
    with pytest.raises(EditError):
        bake.screen_overlay(str(base), str(rec), str(tmp_path / "x.mp4"), crop=[0.5, 0, 0.8, 1])


def test_pixel_skills_save_screen_fills_rows_and_greys_locked_skills():
    html, d = build("pixel_skills", {"day": 3, "skills": [
        {"label": "Lifting", "level": "max", "value": 800, "target": 900, "unit": "kg", "gain": "2.5 KG"},
        {"label": "Running", "value": 805, "target": 720, "text": "13:25 2-mile"},
        {"label": "FPV", "locked": True}]})
    assert "LIFTING" in html and "800 / 900 KG" in html and "+2.5 KG" in html and "13:25 2-MILE" in html
    assert "DAY 3 OF STAT MAXING" in html and html.count("class='sk") == 3 and "sk lk" in html and "LOCKED" in html
    assert "data-f='0.8889'" in html and "data-f='0.8944'" in html  # 805 s toward 720 s still fills
    assert d >= 4.5
    html, _ = build("pixel_skills", {})
    assert "760 / 900 KG" in html and "13:25 2-MILE" in html and "NIGHT VISION" in html and ">MAX<" not in html
    assert "DAY 1 OF STAT MAXING" in html and "FIGHTING" in html and "LV 3" in html and ">GOOD<" not in html
    for bad in ({"skills": []}, {"skills": [{"level": "LV 1"}]}, {"skills": [{"label": "x", "value": 1, "target": 0}]},
                {"skills": [{"label": str(i)} for i in range(9)]}, {"cells": 2}):
        with pytest.raises(EditError):
            build("pixel_skills", bad)
    assert any(e["id"] == "px-skill-sheet" for e in json.load(open("library/arsenal/pixel.json")))


def test_pixel_area_unlocks_a_new_area_with_its_name_typed_in():
    html, d = build("pixel_area", {"area": "Shooting range", "line": "Shooting lv 1", "at": 0.3})
    assert "NEW AREA UNLOCKED!" in html and '"SHOOTING RANGE"' in html and "SHOOTING LV 1" in html
    assert "class='c'" in html and "class='o'" in html and html.count("class='sp'") == 8 and d == 3.6
    for bad in ({"area": " "}, {"head": ""}, {"at": 3.0}):
        with pytest.raises(EditError):
            build("pixel_area", bad)
    assert any(e["id"] == "px-area-unlock" and e["template"] == "pixel_area"
               for e in json.load(open("library/arsenal/pixel.json")))


def test_round68_rolling_shutter(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.zeros((60, 80, 3), np.uint8)
    frame[:, 38:42] = 255                     # a white upright bar: the wobble bends it into a wave
    out = bake.jello_frame(frame, 0.1, waves=1.0)
    cols = [int(np.argmax(out[y, :, 1])) for y in (0, 15, 45)]
    assert cols[1] != cols[2] and abs(cols[0] - 38) <= 2
    assert (bake.jello_frame(frame, 0) == frame).all()
    split = bake.jello_frame(frame, 0.1, waves=1.0, rgb=1.0)
    assert not (split[15, :, 0] == split[15, :, 2]).all()
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).astype(int)
    rs = bake.rolling_shutter(str(clip), str(tmp_path / "rs.mp4"), hits=[1.0], amount=0.1)
    assert np.abs(grab(rs, 1.05) - grab(clip, 1.05)).mean() > 5
    assert np.abs(grab(rs, 0.5) - grab(clip, 0.5)).mean() < 3 and np.abs(grab(rs, 1.8) - grab(clip, 1.8)).mean() < 3
    with pytest.raises(EditError):
        bake.rolling_shutter(str(clip), str(tmp_path / "x.mp4"), amount=0.5)
    e = arsenal.get("cut-rolling-shutter")
    assert e["kind"] == "cut" and "offer it" in e["about"]


def test_pixel_ladder_marks_his_level_and_locks_the_ones_above():
    html, d = build("pixel_ladder", {"title": "Levels of the 2-mile", "you": 2,
                                     "levels": ["20:00", {"label": "13:25", "note": "me"}, {"label": "12:00", "locked": True}]})
    assert "LEVELS OF THE 2-MILE" in html and html.count("class='rg") == 3 and "rg me" in html and "rg lk" in html
    assert html.index("12:00") < html.index("13:25") < html.index("20:00") and "YOU" in html and d >= 4.0
    html, _ = build("pixel_ladder", {})
    assert "900 KG TOTAL" in html and "760 KG TOTAL" in html and "LV 9" in html
    for bad in ({"levels": ["a"]}, {"you": 12}, {"levels": [{"note": "x"}, "b"]}):
        with pytest.raises(EditError):
            build("pixel_ladder", bad)
    assert any(e["id"] == "px-level-ladder" for e in json.load(open("library/arsenal/pixel.json")))


def test_round69_invert_subject(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((40, 30, 3), 50, np.uint8)
    matte = np.zeros((40, 30), np.float32)
    matte[10:30, 10:20] = 1.0
    out = bake.invert_frame(frame, matte, "subject")
    assert out[20, 15, 0] == 205 and out[0, 0, 0] == 50
    out = bake.invert_frame(frame, matte, "background")
    assert out[20, 15, 0] == 50 and out[0, 0, 0] == 205
    assert (bake.invert_frame(frame, None, "all") == 205).all()
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])

    def grab(path, t):
        r = media.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "gray", "-"])
        return np.frombuffer(r.stdout, np.uint8).astype(int).reshape(224, 128)
    half = lambda f, n: np.pad(np.ones((f.shape[0], f.shape[1] // 2), np.float32), ((0, 0), (0, f.shape[1] // 2)))
    inv = bake.invert(str(clip), str(tmp_path / "i.mp4"), hits=[1.0], hold=0.3, matter=half)
    a, b = grab(inv, 1.1), grab(clip, 1.1)
    assert np.abs(a[:, :50] - (255 - b[:, :50])).mean() < 12 and np.abs(a[:, 80:] - b[:, 80:]).mean() < 4
    assert np.abs(grab(inv, 0.5) - grab(clip, 0.5)).mean() < 3
    with pytest.raises(EditError):
        bake.invert(str(clip), str(tmp_path / "x.mp4"), target="sky")
    e = arsenal.get("cut-invert-subject")
    assert e["kind"] == "cut" and "offer it" in e["about"]


def test_round71_film_burn():
    import numpy as np
    from stylebrain import transitions
    frame = np.full((90, 60, 3), 60, np.uint8)
    assert (transitions.blur_frame(frame, 0, "burn") == frame).all()
    soft = transitions.burn_frame(frame, 0.3, 1)
    peak = transitions.burn_frame(frame, 1.0, 1)
    assert (soft >= frame).all() and (peak >= frame).all()             # screen blend only lightens
    assert soft[45, 2].mean() > soft[45, -3].mean()                     # the light comes in from the left edge
    assert soft[45, 2, 0] > soft[45, 2, 2] + 30                         # warm: red over blue at the fringe
    assert peak.mean() > 200 and peak.mean() > soft.mean()              # near white on the cut
    right = transitions.burn_frame(frame, 0.3, -1)
    assert right[45, -3].mean() > right[45, 2].mean()
    assert "burn" in transitions.KINDS
    e = arsenal.get("tr-film-burn")
    assert "--kind burn" in e["how"][0] and "Offer it" in e["about"]


def test_round72_invert_glitch_and_slowmo_flash():
    import numpy as np
    from stylebrain import transitions
    frame = np.zeros((60, 80, 3), np.uint8)
    frame[:, :40] = 200
    hit = transitions.blur_frame(frame, 1.0, "invertglitch")
    light = transitions.blur_frame(frame, 0.3, "invertglitch")
    assert hit.mean() > 255 - frame.mean() - 30                  # negative on the cut: the dark half turns light
    assert abs(light.mean() - frame.mean()) < 30                 # either side: shaken, not inverted
    assert not (light == frame).all()
    assert (transitions.blur_frame(frame, 0, "invertglitch") == frame).all()
    assert "invertglitch" in transitions.KINDS
    assert "--frames 2" in arsenal.get("tr-invert-glitch")["how"][0]
    dip = arsenal.get("cut-flash-slowmo-dip")
    assert "--speed 0.3" in dip["how"][0] and "maskflash" in dip["how"][1]


def test_round73_anamorphic_streaks(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((120, 200, 3), 20, np.uint8)
    frame[58:62, 98:102] = 255                       # a small lamp: streaks sideways
    frame[90:120, 0:200] = 250                       # a wide white surface: no streak
    out = bake.flare_frame(frame, 1.0, threshold=0.85)
    assert (out >= frame).all()
    assert out[60, 60].astype(int).sum() > frame[60, 60].astype(int).sum() + 40      # the streak reaches sideways
    assert out[40, 100].astype(int).sum() < out[60, 60].astype(int).sum() - 40        # thin: not up and down
    assert out[60, 60, 2] > out[60, 60, 0] + 15                                       # blue by default
    assert abs(int(out[75, 60].sum()) - int(frame[75, 60].sum())) < 15                # the white band does not throw one
    assert (bake.flare_frame(frame, 0) == frame).all()
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x141414:s=160x96:r=10:d=1", "-vf",
               "drawbox=x=78:y=46:w=4:h=4:color=white:t=fill", str(clip)])
    a = bake.anamorphic(str(clip), str(tmp_path / "a.mp4"), 0.2, 0.8, flare=1.0, ease=0.1)
    assert media.info(a).duration > 0.8
    with pytest.raises(EditError):
        bake.anamorphic(str(clip), str(tmp_path / "x.mp4"), tint="blue")
    assert "anamorphic" in arsenal.get("cut-anamorphic")["how"][0]
    assert "--fill film" in arsenal.get("cut-widescreen-montage")["how"][0]


def test_round75_rack_focus(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    rng = np.random.default_rng(3)
    frame = rng.integers(0, 255, (80, 60, 3), dtype=np.uint8)          # detail everywhere
    matte = np.zeros((80, 60), np.float32)
    matte[20:60, 20:40] = 1.0
    sharp = lambda f, ys, xs: float(np.abs(np.diff(f[ys, xs].astype(float), axis=1)).mean())
    on_room = bake.focus_frame(frame, matte, 0.0, blur=0.05)
    on_him = bake.focus_frame(frame, matte, 1.0, blur=0.05)
    him, room = (slice(30, 50), slice(25, 35)), (slice(0, 15), slice(0, 60))
    assert sharp(on_room, *room) > sharp(on_room, *him) * 2               # room sharp, him soft
    assert sharp(on_him, *him) > sharp(on_him, *room) * 2                 # him sharp, room soft
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 64), np.float32), ((56, 56), (32, 32)))
    out = bake.rack_focus(str(clip), str(tmp_path / "r.mp4"), 0.5, 1.8, pull=0.5, blur=0.03, matter=box)
    assert media.info(out).duration > 1.8
    with pytest.raises(EditError):
        bake.rack_focus(str(clip), str(tmp_path / "x.mp4"), to="sky", matter=box)
    assert "rack-focus" in arsenal.get("cut-rack-focus")["how"][0]


def test_round76_dolly_zoom(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.zeros((80, 60, 3), np.uint8)
    frame[:, :, 1] = np.arange(60, dtype=np.uint8)[None, :] * 4            # room: a left-to-right ramp
    frame[30:50, 25:35] = (250, 0, 0)                                       # him: a red block
    matte = np.zeros((80, 60), np.float32)
    matte[30:50, 25:35] = 1.0
    still = bake.dolly_frame(frame, matte, 1.0)
    grown = bake.dolly_frame(frame, matte, 1.5)
    assert (grown[30:50, 25:35] == frame[30:50, 25:35]).all()              # he keeps his size and place
    assert abs(int(still[5, 5, 1]) - int(frame[5, 5, 1])) <= 1              # scale 1 leaves the room alone
    assert int(grown[5, 5, 1]) > int(frame[5, 5, 1]) + 6                   # the room swells out from the middle
    assert grown[40, 22, 0] < 120 and grown[40, 38, 0] < 120               # no red ghost of him beside him
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 64), np.float32), ((56, 56), (32, 32)))
    out = bake.dolly_zoom(str(clip), str(tmp_path / "d.mp4"), 0.5, 1.8, way="out", matter=box)
    assert media.info(out).duration > 1.8
    with pytest.raises(EditError):
        bake.dolly_zoom(str(clip), str(tmp_path / "x.mp4"), way="sideways", matter=box)
    assert "dolly-zoom" in arsenal.get("cut-dolly-zoom")["how"][0]


def test_round77_parallax(tmp_path):
    import cv2
    import numpy as np
    from stylebrain import bake, media
    img = np.zeros((120, 80, 3), np.uint8)
    img[:, :, 1] = np.arange(80, dtype=np.uint8)[None, :] * 3              # room: a ramp
    img[40:80, 30:50] = (250, 0, 0)                                         # him: a red block
    matte = np.zeros((120, 80), np.float32)
    matte[40:80, 30:50] = 1.0
    plate = bake.clean_plate(img, matte)
    a = bake.parallax_frame(img, matte, plate, 0.0, push=0.2, drift=0.1, centre=(40, 60))
    b = bake.parallax_frame(img, matte, plate, 1.0, push=0.2, drift=0.1, centre=(40, 60))
    red = lambda f: np.nonzero(f[:, :, 0] > 200)
    assert len(red(b)[0]) > len(red(a)[0]) * 1.2                             # he comes forward
    assert red(b)[1].mean() > red(a)[1].mean()                              # and slides right
    assert int(b[5, 5, 1]) > int(a[5, 5, 1])                                # while the room slides left
    photo = tmp_path / "p.png"
    cv2.imwrite(str(photo), img)
    out = bake.parallax(str(photo), str(tmp_path / "x.mp4"), duration=1, fps=10, matte=matte)
    assert media.info(out).duration >= 0.9
    with pytest.raises(EditError):
        bake.parallax(str(photo), str(tmp_path / "y.mp4"), way="up", matte=matte)
    assert "parallax" in arsenal.get("cut-parallax-photo")["how"][0]


def test_round78_silhouette(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((120, 80, 3), 200, np.uint8)                            # a bright room
    frame[30:110, 25:55] = (180, 60, 60)                                    # him
    matte = np.zeros((120, 80), np.float32)
    matte[30:110, 25:55] = 1.0
    out = bake.silhouette_frame(frame, matte, amount=0.9, rim=1.0)
    assert out[70, 40].mean() < 40                                          # he goes dark
    assert out[70, 26].mean() > out[70, 40].mean() + 30                     # with light on his edge
    assert abs(int(out[5, 5, 0]) - 200) <= 1                                # the room is left alone
    assert not (out[70, 2].astype(int) - 200).any()
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 64), np.float32), ((56, 56), (32, 32)))
    res = bake.silhouette(str(clip), str(tmp_path / "s.mp4"), 0.5, 1.8, matter=box)
    assert media.info(res).duration > 1.8
    with pytest.raises(EditError):
        bake.silhouette(str(clip), str(tmp_path / "x.mp4"), amount=2, matter=box)
    assert "silhouette" in arsenal.get("cut-silhouette")["how"][0]


def test_round79_camera_float(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    path = bake.handheld_path(90, 30, amount=0.01, roll=0.5, speed=0.35)
    assert path.shape == (90, 3)
    assert np.abs(path[:, 0]).max() <= 0.01 + 1e-9 and np.abs(path[:, 2]).max() <= 0.5 + 1e-9
    assert np.abs(np.diff(path[:, 0])).max() < 0.002                       # it drifts, never jerks
    assert path[:, 0].std() > 0.001                                         # but it does move
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    out = bake.camera_float(str(clip), str(tmp_path / "f.mp4"), 0.2, 1.8)
    assert media.info(out).duration > 1.8
    with pytest.raises(EditError):
        bake.camera_float(str(clip), str(tmp_path / "x.mp4"), roll=10)
    assert "camera-float" in arsenal.get("cut-camera-float")["how"][0]


def test_round80_match_find(tmp_path):
    import numpy as np
    from stylebrain import cutflow, media
    rng = np.random.default_rng(5)

    def shot(x, y, bright=1.0):
        f = np.full((64, 36), 40, np.float32)
        f[y:y + 30, x:x + 10] = 220                                          # him: a bright block
        return np.clip(f * bright + rng.normal(0, 4, f.shape), 0, 255).astype(np.uint8)

    a = np.stack([shot(4, 10), shot(13, 20), shot(22, 5)])
    b = np.stack([shot(22, 30), shot(13, 20, bright=0.7), shot(4, 30)])
    found = cutflow.frame_matches("", "", step=0.5, top=2, gap=0.3, frames_a=a, frames_b=b)
    assert (found[0].a, found[0].b) == (0.5, 0.5)                           # same place, darker shot, still matches
    assert found[0].score > 0.8 and found[0].score > found[1].score
    assert found[0].over > cutflow.MATCH_OVER                               # stands out from the other pairs
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    real = cutflow.frame_matches(str(clip), str(clip), step=0.5, top=2)
    assert real and real[0].score > 0.95
    sheet = cutflow.match_sheet(str(clip), str(clip), real, str(tmp_path / "s.jpg"), width=90)
    assert (tmp_path / "s.jpg").exists() and sheet.endswith("s.jpg")
    assert "match-find" in arsenal.get("tr-frame-match")["how"][0]


def test_round85_match_over_shared_layout():
    import numpy as np
    from stylebrain import cutflow
    rng = np.random.default_rng(7)

    def boxed(x):                                                           # heavy bars and a fixed title
        f = np.full((64, 36), 90, np.float32)
        f[:14] = 0; f[50:] = 0; f[16:20, 4:32] = 255
        f[24:44, x:x + 6] = 200
        return np.clip(f + rng.normal(0, 3, f.shape), 0, 255).astype(np.uint8)

    a = np.stack([boxed(x) for x in (2, 8, 14, 20, 26)])
    b = np.stack([boxed(x) for x in (5, 11, 17, 23, 29)])
    found = cutflow.frame_matches("", "", step=0.5, top=3, gap=0.3, frames_a=a, frames_b=b)
    assert found[0].score > cutflow.MATCH_WEAK                              # high on its own ...
    assert found[0].over < cutflow.MATCH_OVER                               # ... but not above every other pair


def test_round86_match_find_leaves_out_shared_bars():
    import numpy as np
    from stylebrain import cutflow
    rng = np.random.default_rng(3)

    def barred(x, y):                                                       # bars and a title on every frame
        f = rng.normal(90, 6, (64, 36)).astype(np.float32)
        f[:14] = 0; f[50:] = 0; f[16:20, 4:32] = 255
        f[y:y + 14, x:x + 8] = 220
        return np.clip(f, 0, 255).astype(np.uint8)

    a = np.stack([barred(x, 22) for x in range(0, 28, 3)])                   # him moving across a row
    b = np.stack([barred(x, 34) for x in range(1, 28, 3)][:9] + [barred(12, 22)])  # lower, then once level
    found = cutflow.frame_matches("", "", step=0.5, top=3, gap=0.3, frames_a=a, frames_b=b)
    assert (found[0].a, found[0].b) == (2.0, 4.5)                           # the one place they line up
    assert found[0].over > cutflow.MATCH_OVER
    old, cutflow.MATCH_MIN_MOVING = cutflow.MATCH_MIN_MOVING, 2.0            # the same with nothing left out
    try:
        plain = cutflow.frame_matches("", "", step=0.5, top=1, gap=0.3, frames_a=a, frames_b=b)
    finally:
        cutflow.MATCH_MIN_MOVING = old
    assert found[0].over > plain[0].over + 0.1                              # the bars were hiding the match
    keep = np.ones((64, 36), bool); keep[:14] = False
    v = cutflow.layout(a[0], keep).reshape(2, 64, 36)
    assert (v[:, :14] == 0).all()                                            # left-out pixels count as zero


def test_round88_middle_vs_rim():
    import numpy as np
    from stylebrain import style
    h, w = 128, 72
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx + 0.5 - w / 2) / (w / 2), (yy + 0.5 - h / 2) / (h / 2))
    f = np.full((h, w, 3), 60, np.float32)
    f[r < 0.5] = 120                                                        # a lit middle, one stop up
    stops, sat = style.middle_vs_rim(f[None])
    assert abs(stops - 1.0) < 0.05 and abs(sat) < 0.01
    g = np.full((h, w, 3), 100, np.float32)
    g[r < 0.5] = (150, 100, 80)                                             # skin in the middle, grey room
    g[r > 0.9] = (70, 100, 120)                                             # cyan room light on the edges
    tinted = style.middle_vs_rim(g[None])[1]
    g[r > 0.9] = 100
    grey = style.middle_vs_rim(g[None])[1]
    assert grey > 0.4 and tinted < grey - 0.3                                # coloured edges take the pop away
    barred = np.concatenate([np.zeros((30, w, 3)), f, np.zeros((30, w, 3))])
    assert abs(style.middle_vs_rim(barred[None])[0] - 1.0) < 0.15           # black bars are left out of the rim


def test_round81_tilt_shift(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    rng = np.random.default_rng(9)
    frame = rng.integers(0, 255, (100, 60, 3), dtype=np.uint8)
    out = bake.tilt_shift_frame(frame, focus=0.5, band=0.2, blur=0.05, fall=0.2)
    sharp = lambda f, ys: float(np.abs(np.diff(f[ys].astype(float), axis=1)).mean())
    assert (out[45:55] == frame[45:55]).all()                               # the band stays sharp
    assert sharp(out, slice(0, 10)) < sharp(frame, slice(0, 10)) * 0.5      # the top goes soft
    assert sharp(out, slice(90, 100)) < sharp(frame, slice(90, 100)) * 0.5  # and the bottom
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    res = bake.tilt_shift(str(clip), str(tmp_path / "t.mp4"), 0.5, 1.8)
    assert media.info(res).duration > 1.8
    with pytest.raises(EditError):
        bake.tilt_shift(str(clip), str(tmp_path / "x.mp4"), focus=2)
    assert "tilt-shift" in arsenal.get("cut-tilt-shift")["how"][0]


def test_round82_whip_settings(tmp_path):
    import numpy as np
    from stylebrain import transitions as T
    frame = np.zeros((90, 60, 3), np.uint8)
    frame[40:50, 25:35] = 255
    old = T.blur_frame(frame, 0.8, "whip", 1, samples=9)
    same = T.blur_frame(frame, 0.8, "whip", 1, samples=9, distance=1.0, smear=1.0)
    assert (old == same).all()                                              # 1 and 1 are the old whip
    up = T.blur_frame(frame, 0.8, "whip", -1, samples=9, axis="y")
    assert up[:, 10].max() == 0 and up[20:70, 30].max() > 0                 # it smears up and down only
    far = T.blur_frame(frame, 0.8, "whip", 1, samples=9, distance=3.0)
    centre = lambda f: float((f[:, :, 0].sum(0) * np.arange(60)).sum() / max(f[:, :, 0].sum(), 1))
    assert centre(far) > centre(old) + 1                                    # distance throws it further
    wide = T.blur_frame(frame, 0.8, "whip", 1, samples=9, smear=2.5)
    assert (wide[45] > 0).sum() > (old[45] > 0).sum()                       # smear spreads it wider
    with pytest.raises(EditError):
        T.apply(None, 0, "zoom", tmp_path, whip={"distance": 2})
    assert "--direction" in arsenal.get("tr-camera-whip")["how"][0]


def test_round83_pop_out(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((120, 80, 3), 60, np.uint8)
    frame[40:80, 30:50] = (240, 20, 20)                                     # him
    matte = np.zeros((120, 80), np.float32)
    matte[40:80, 30:50] = 1.0
    out = bake.pop_out_frame(frame, matte, zoom=1.3, shadow=0.0, centre=(40, 60))
    red = lambda f: int((f[:, :, 0] > 200).sum())
    assert red(out) > red(frame) * 1.4                                      # the copy is bigger
    assert (out[5:20, 5:20] == frame[5:20, 5:20]).all()                     # the room is left alone
    stick = bake.pop_out_frame(frame, matte, zoom=1.0, shadow=0.0, outline=0.05, centre=(40, 60))
    assert stick[60, 28].min() > 180                                        # a white edge round him
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 64), np.float32), ((56, 56), (32, 32)))
    res = bake.pop_out(str(clip), str(tmp_path / "p.mp4"), 0.5, 1.8, matter=box)
    assert media.info(res).duration > 1.8
    with pytest.raises(EditError):
        bake.pop_out(str(clip), str(tmp_path / "x.mp4"), zoom=3, matter=box)
    assert "pop-out" in arsenal.get("cut-pop-out")["how"][0]


def test_round84_blast_off():
    import numpy as np
    from stylebrain import transitions as T
    frame = np.full((160, 90, 3), 200, np.uint8)
    early = T.blast_off(frame, 0.2, 1, outgoing=True)
    late = T.blast_off(frame, 1.0, 1, outgoing=True)
    near = lambda f: int((np.abs(f.astype(int) - 200).sum(2) < 10).sum())
    assert near(late) < near(early) * 0.2                                   # the picture flies away, shrinking
    assert late[:40, 50:].max() >= 250                                      # a twinkle up to the right
    start = T.blast_off(frame, 1.0, 1, outgoing=False)
    end = T.blast_off(frame, 0.05, 1, outgoing=False)
    assert tuple(start[80, 45]) != (200, 200, 200)                          # the crest covers the middle
    assert near(end) > near(start) * 3                                      # the new shot opens out
    assert "blastoff" in T.KINDS
    assert "--kind blastoff" in arsenal.get("tr-blast-off")["how"][0]
    assert "rocket" not in json.dumps(arsenal.get("tr-blast-off")).lower()


def test_effects85_clone_and_mirror(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((60, 100, 3), 30, np.uint8)
    frame[20:50, 45:55] = (240, 20, 20)
    m = np.zeros((60, 100), np.float32)
    m[20:50, 45:55] = 1.0
    out = bake.clone_frame(frame, [m, m, m], [0.0, 0.3, -0.3])
    assert out[30, 80, 0] > 200 and out[30, 20, 0] > 200                   # a clone either side
    assert (out[30, 45:55] == frame[30, 45:55]).all()                       # he stays where he is
    assert out[5, 5, 0] == 30                                               # the room is left alone
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 32), np.float32), ((56, 56), (48, 48)))
    res = bake.clone(str(clip), str(tmp_path / "k.mp4"), 0.2, 1.8, delay=0.3, matter=box)
    assert media.info(res).duration > 1.8
    mir = bake.mirror(str(clip), str(tmp_path / "m.mp4"), 0.5, 1.5)
    import subprocess
    g = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.0", "-i", mir, "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "gray", "-"], capture_output=True).stdout
    img = np.frombuffer(g, np.uint8)[:128 * 224].reshape(224, 128).astype(int)
    assert np.abs(img[:, :60] - img[:, ::-1][:, :60]).mean() < 12          # left and right halves reflect
    with pytest.raises(EditError):
        bake.clone(str(clip), str(tmp_path / "x.mp4"), copies=9, matter=box)
    assert "clone" in arsenal.get("cut-clone")["how"][0] and "mirror" in arsenal.get("cut-mirror")["how"][0]


def test_effects86_flicker(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.full((80, 60, 3), 120, np.uint8)
    m = np.zeros((80, 60), np.float32)
    m[30:70, 25:35] = 1.0
    lit = bake.glow_frame(frame, m, 1.0, room=0.5)
    dark = bake.glow_frame(frame, m, 0.0, room=0.5)
    assert lit[50, 30].min() > 240 and dark[50, 30].max() < 70             # he lights up, or not
    assert lit[5, 5].max() < 70                                             # the room goes dark
    pat = bake.flicker_pattern(60, 30, rate=8)
    assert len(pat) == 60 and pat[-1] == 1.0 and 0.0 in pat and 1.0 in pat[:-3]
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=128x224:r=10:d=2", str(clip)])
    box = lambda f, n: np.pad(np.ones((112, 64), np.float32), ((56, 56), (32, 32)))
    res = bake.flicker_silhouette(str(clip), str(tmp_path / "f.mp4"), 0.3, 1.8, matter=box)
    assert media.info(res).duration > 1.8
    with pytest.raises(EditError):
        bake.flicker_silhouette(str(clip), str(tmp_path / "x.mp4"), colour="red", matter=box)
    assert "flicker" in arsenal.get("cut-flicker-silhouette")["how"][0]


def test_effects87_strip_collage(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    a = np.full((80, 60, 3), 50, np.uint8)
    b = np.full((80, 60, 3), 200, np.uint8)
    final = np.full((80, 60, 3), 120, np.uint8)
    assert bake.strip_frame([a, b], final, 0.0, strips=4).max() == 0       # strips start off frame
    mid = bake.strip_frame([a, b], final, 0.38, strips=4, gap=4)
    assert mid[40, 5, 0] == 50 and mid[40, 20, 0] == 200 and mid[40, 15, 0] == 0   # strips, with gaps
    bands = bake.strip_frame([a, b], final, 0.69, strips=4, gap=4)
    assert bands[10, 30, 0] == 200 and bands[30, 30, 0] == 50                # bands over them
    assert (bake.strip_frame([a, b], final, 1.0, strips=4) == 120).all()    # settles on the last shot
    clips = []
    for k, src in enumerate(["testsrc2", "smptebars", "testsrc2"]):
        c = tmp_path / f"c{k}.mp4"
        media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}=s=128x224:r=10:d=1.5", str(c)])
        clips.append(str(c))
    res = bake.strip_collage(clips, str(tmp_path / "s.mp4"), duration=1.0, strips=4, tail=0.5)
    assert 1.3 < media.info(res).duration < 1.7
    with pytest.raises(EditError):
        bake.strip_collage(clips[:1], str(tmp_path / "x.mp4"))
    assert "strip-collage" in arsenal.get("tr-strip-collage")["how"][0]


def test_effects88_camcorder():
    from stylebrain import templates
    from stylebrain.camcorder import camcorder
    page, d = camcorder(label="Clone effect", start_tc="00:12:04", grain=True, duration=5)
    assert d == 5.0 and "REC" in page and "Clone effect" in page and "T0=724" in page
    assert page.count("class='c'") == 4 and "class='scan'" in page and "window.seek" in page
    for bad in (dict(tag="SONY ZV-E1"), dict(start_tc="12:04"), dict(battery=5), dict(top=0.8, bottom=0.7),
                dict(family="nope")):
        with pytest.raises(EditError):
            camcorder(**bad)
    e = arsenal.get("gx-camcorder")
    assert templates.TEMPLATES[e["template"]] is camcorder
    camcorder(**e["params"])


def test_effects89_bigword_lyrics():
    from stylebrain.lyrics import lyric_captions
    page, d = lyric_captions(lines=[[0.0, "save me"], [1.0, "monster"]], style="bigword", uppercase=True,
                             duration=3.0)
    assert page.count("class='bw") == 3 and page.count("bw soft") == 1      # word by word, every third soft
    assert "MONSTER" in page and '"at": 0.5' in page                         # a line's words share its time
    e = arsenal.get("cap-lyrics-bigword")
    assert e["params"]["style"] == "bigword"
    lyric_captions(**e["params"])


def test_effects90_breakdown_card_and_drawn_marks(tmp_path):
    from stylebrain import media, people, templates
    from stylebrain.marks import drawn_marks, parse_marks
    ms = parse_marks("arrow 0.2,0.3 0.5,0.6 @0.5; circle 0.5,0.6 0.1 @1; underline 0.1,0.8 0.4 @2")
    assert [m["kind"] for m in ms] == ["arrow", "circle", "underline"] and ms[1]["at"] == 1.0
    page, d = drawn_marks("arrow 0.2,0.3 0.5,0.6 @0.5;circle 0.5,0.6 0.1 @1", duration=3)
    assert page.count("<path") == 4 and "getTotalLength" in page               # shaft, two head strokes, loop
    for bad in ("star 0.1,0.1 @1", "arrow 0.1,0.1 @1", "circle 5,5 0.1 @1", ""):
        with pytest.raises(EditError):
            parse_marks(bad)
    assert templates.TEMPLATES["drawn_marks"] is drawn_marks
    drawn_marks(**arsenal.get("gx-drawn-marks")["params"])
    assert "overlay=(W-w)/2:0.64*H-h/2" in people.card_filter()
    with pytest.raises(EditError):
        people.card_filter(size=1.5)
    face, card = tmp_path / "f.mp4", tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=10:d=1", str(face)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "smptebars=s=160x90:r=10:d=1", str(card)])
    res = people.card_clip(str(face), str(card), str(tmp_path / "o.mp4"), fps=10)
    i = media.info(str(res))
    assert (i.width, i.height) == (1080, 1920) and i.duration > 0.8
    assert "stylebrain card" in arsenal.get("cut-breakdown-card")["how"][0]


def test_effects91_vortex():
    import numpy as np
    from stylebrain import transitions as T
    frame = np.zeros((160, 90, 3), np.uint8)
    frame[:, 40:50] = 255                                                   # a vertical white bar
    out = T.blur_frame(frame, 1.0, "vortex")
    assert out[50:110, :36].max() > 60                                      # the middle twists the bar round
    assert out[2, 38:56].max() > 200 and out[2, :10].max() < 30              # the edges hardly move
    assert "vortex" in T.KINDS and "--kind vortex" in arsenal.get("tr-vortex")["how"][0]


def test_effects93_keyframe_engine_eases_and_tracks():
    from stylebrain import moves
    assert moves.ease("out", 0.5) > 0.5 > moves.ease("in", 0.5)
    assert moves.ease("hold", 0.99) == 0 and moves.ease("hold", 1) == 1
    assert max(moves.ease("back", u / 20) for u in range(21)) > 1.0          # overshoots, then settles on 1
    assert abs(moves.ease("bezier:0.25,0.1,0.25,1", 0.5) - 0.8) < 0.05      # CSS "ease" at its middle
    assert moves.secs("4f", 30) == 4 / 30
    keys = [[0, 1.0, "linear"], [1, 2.0, "linear"]]
    assert moves.sample(keys, 0.5) == 1.5 and moves.sample(keys, 3) == 2.0
    with pytest.raises(EditError):
        moves.load(keys='{"sat": [[0, 1], [1, 1.4]]}') and moves.Plan(moves.load(keys='{"sat": [[0, 1], [1, 1.4]]}'), 30)
    with pytest.raises(EditError):
        moves.load(keys='{"wobble": [[0, 1]]}')
    with pytest.raises(EditError):
        moves.Plan(moves.load("beat-pulse"), 30)                         # pulses need beats
    p = moves.Plan(moves.load("beat-pulse"), 30, beats=[1.0], at=0.5)
    assert p.params(0.5)["scale"] > 1.03 and p.params(0.2)["scale"] == 1.0
    shake = moves.Plan(moves.load("impact-shake"), 30)
    assert abs(shake.params(0.05)["x"]) > 0 and shake.params(1.0)["x"] == 0


def test_effects93_retiming_freeze_reverse_stutter():
    from stylebrain import moves
    freeze = moves.Plan(moves.load("freeze-hold"), 30, at=1.0)
    t = freeze.source_times(3.0, 90)
    assert len(t) == 120 and t[30] == t[55] == 1.0 and abs(t[-1] - (3.0 - 1 / 30)) < 0.02
    rev = moves.Plan(moves.load("reverse"), 30, at=1.0)
    t = rev.source_times(3.0, 90)
    assert t[45] < t[30] and min(t) == 0.0
    st = moves.Plan(moves.load("stutter"), 30, at=0.5)
    t = st.source_times(2.0, 60)
    assert len(t) > 60 and t[15] == t[18]                                  # each 3-frame chunk plays twice


def test_effects93_bake_moves_and_transitions(tmp_path):
    import numpy as np

    from stylebrain import media, moves
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=96x160:r=10:d=2", "-f", "lavfi", "-i",
               "sine=f=440:d=2", "-shortest", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=96x160:r=10:d=2", str(b)])
    r = moves.bake(str(a), str(tmp_path / "crash.mp4"), moves.load("crash-zoom"), at=0.5)
    assert r["frames"] == 20 and not r["retimed"]
    r = moves.bake(str(a), str(tmp_path / "freeze.mp4"), moves.load("freeze-hold"), at=0.5)
    assert r["retimed"] and abs(r["length"] - 3.0) < 0.15
    assert abs(media.info(str(tmp_path / "freeze.mp4")).duration - r["length"]) < 0.15    # the sound fills the frozen second
    r = moves.bake(str(a), str(tmp_path / "slide.mp4"), moves.load("slide-in-left"), at=1.0, next_clip=str(b))
    assert abs(r["length"] - 3.0) < 0.15                                   # 1 s of a, then all of b
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "2.5", "-i", str(tmp_path / "slide.mp4"), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(160, 96, 3)
    assert px[..., 0].mean() > 180 and px[..., 1].mean() < 60              # the next clip carries on after the move
    with pytest.raises(EditError):
        moves.bake(str(a), str(tmp_path / "x.mp4"), moves.load("whip-in-right"), at=1.0)     # needs --next


def test_effects93_fusion_and_arsenal(tmp_path):
    from stylebrain import moves
    f = moves.fusion(moves.load("crash-zoom"), str(tmp_path / "c.setting"), 30, at=1.0)
    text = (tmp_path / "c.setting").read_text()
    assert text.startswith("{") and "MoveTransform = Transform" in text and "MotionBlur" in text
    assert text.count("{") == text.count("}") and "[30] = { 1," in text and "[34] = { 3," in text
    t = (tmp_path / "t.setting")
    moves.fusion(moves.load("freeze-hold"), str(t), 30, at=1.0)
    assert "TimeStretcher" in t.read_text()
    ids = {e["id"] for e in arsenal.load() if e["kind"] == "move"}
    assert {f"mv-{name}" for name in moves.presets()} <= ids and len(ids) >= 40
    for e in arsenal.load():
        if e["kind"] == "move":
            assert e["about"].endswith("Offer it.") and e["how"][0].startswith("stylebrain ") and " CLIP --out OUT" in e["how"][0]


def test_effects94_shaped_reveals_into_the_next_clip(tmp_path):
    import subprocess

    import numpy as np

    from stylebrain import media, moves
    m = moves.wipe_mask(0.3, "circle", 100, 60)
    assert m[50, 30] == 1.0 and m[0, 0] == 0.0                          # opens from the middle
    top = np.zeros((100, 60, 3), np.uint8)
    top[:, :30] = 255
    m = moves.wipe_mask(0.4, "luma", 100, 60, top=top)
    assert m[:, :30].mean() > 0.9 and m[:, 30:].mean() < 0.1             # the bright half goes first
    matte = np.zeros((100, 60), np.float32)
    matte[30:70, 20:40] = 1
    m = moves.wipe_mask(0.12, "person", 100, 60, matte=matte)
    assert m[50, 30] == 1.0 and m[5, 5] == 0.0                           # through his body first
    for shape in moves.SHAPES:
        assert moves.wipe_mask(0.5, shape, 40, 24, top=top[:40, :24], matte=matte[:40, :24]).shape == (40, 24)
    with pytest.raises(EditError):
        moves.wipe_mask(0.5, "hexagon", 10, 10)
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x112:r=10:d=2", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=64x112:r=10:d=2", str(b)])
    out = tmp_path / "split.mp4"
    moves.bake(str(a), str(out), moves.load("split-slide"), at=0.5, next_clip=str(b))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", str(out), "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(112, 64)
    assert px[:, :28].mean() < 40 and px[:, 36:].mean() > 215              # half and half, held
    with pytest.raises(EditError):
        moves.bake(str(a), str(tmp_path / "x.mp4"), moves.load("iris-circle"), at=0.5)
    with pytest.raises(EditError):
        moves.fusion(moves.load("iris-circle"), str(tmp_path / "x.setting"))      # says what to use in Resolve


def test_effects94_timelapse_and_stabilise(tmp_path):
    from stylebrain import lapse, media
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=200x356:r=20:d=4", str(clip)])
    r = lapse.timelapse(str(clip), str(tmp_path / "tl.mp4"), speed=4)
    assert abs(r["length"] - 1.0) < 0.15 and not media.has_audio(str(tmp_path / "tl.mp4"))
    shaky = tmp_path / "shaky.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=240x420:r=20:d=3", "-vf",
               "crop=200:356:'20+12*sin(t*9)':'20+10*sin(t*7+1)'", str(shaky)])
    r = lapse.stabilise(str(shaky), str(tmp_path / "st.mp4"), "lock")
    assert r["shake_after"] < r["shake_before"] * 0.3 and 1.0 <= r["zoom"] <= 1.25
    with pytest.raises(EditError):
        lapse.timelapse(str(clip), str(tmp_path / "x.mp4"), speed=1.2)


def test_effects95_vfx_on_frames():
    import numpy as np

    from stylebrain import vfx
    f = np.full((160, 90, 3), 0.3, np.float32)
    ctx = vfx.Context(30)
    sky = vfx.lightning(f, 3, 30, ctx, source="sky")
    assert sky.max() > 0.9 and sky.shape == f.shape                     # a bright bolt
    assert (vfx.lightning(f, 3, 30, ctx, source="sky") == sky).all()   # seeded: the same frame twice
    ctx.burst = None
    sp = vfx.sparks(f, 6, 30, ctx, x=0.5, y=0.5)
    assert sp.max() > 0.8
    ctx.burst = None
    ch = vfx.chalk(f, 8, 30, ctx)
    assert ch.mean() > f.mean()
    sm = vfx.smoke(f, 10, 30, ctx)
    assert sm.mean() > f.mean() and (sm >= f - 1e-6).all()              # screen: only ever lighter
    em = vfx.embers(f, 10, 30, ctx)
    assert em.max() > 0.6
    for name in vfx.EFFECTS:
        assert name in vfx.RESOLVE


def test_effects95_green_screen_key():
    import numpy as np

    from stylebrain import vfx
    fg = np.zeros((40, 40, 3), np.uint8)
    fg[:] = (20, 220, 30)                                                 # the screen
    fg[10:30, 10:30] = (200, 150, 130)                                    # him
    bg = np.full((40, 40, 3), (10, 10, 200), np.uint8)
    out = vfx.key_frame(fg, bg)
    assert tuple(out[2, 2]) == (10, 10, 200)                              # the screen is gone
    assert abs(int(out[20, 20, 0]) - 200) < 8                             # he stays
    with pytest.raises(EditError):
        vfx.key_matte(fg, "red")


def test_effects95_sound_tools(tmp_path):
    import re
    import subprocess

    from stylebrain import audiofx, media
    expr = audiofx.volume_expr([[0, -20], [1, 0]])
    assert expr.startswith("if(lt(t,0)") and "pow(10" in expr
    voice, music = tmp_path / "v.wav", tmp_path / "m.wav"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=3", "-af", "volume=0.4", str(voice)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=120:d=3", str(music)])

    def length(f):
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                                    capture_output=True, text=True).stdout)

    def level(f, start, dur):
        err = subprocess.run(["ffmpeg", "-ss", str(start), "-t", str(dur), "-i", f, "-af", "volumedetect", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        m = re.search(r"mean_volume: (-?[\d.]+)", err)
        return float(m.group(1)) if m else -120.0
    for out in (audiofx.voice_clean(str(voice), str(tmp_path / "c.m4a")), audiofx.ambience(str(voice), str(tmp_path / "g.m4a")),
                audiofx.sidechain(str(music), str(voice), str(tmp_path / "s.m4a")),
                audiofx.volume(str(music), str(tmp_path / "k.m4a"), "silence-before", at=1.0),
                audiofx.layers([str(music), str(voice)], [[0, [0]], [1.5, [0, 1]]], str(tmp_path / "l.m4a"))):
        assert abs(length(out) - 3.0) < 0.2
    k = str(tmp_path / "k.m4a")
    assert level(k, 0.2, 0.6) - level(k, 1.5, 0.8) > 30                  # silent before the moment
    with pytest.raises(EditError):
        audiofx.volume(str(music), str(tmp_path / "x.m4a"), "louder")


def test_effects95_emoji_captions():
    from stylebrain.textfx import caption_style, emoji_map
    html, _ = caption_style(text="protein then a heavy PR", duration=3, emoji=True, emoji_every=0.1)
    assert "🥩" in html and "🏆" in html and "Noto Color Emoji" in html
    html, _ = caption_style(text="protein then a heavy PR", duration=3)
    assert "🥩" not in html
    assert emoji_map({"only": True, "bench": "🛋️"}) == {"bench": "🛋️"}
    assert emoji_map({"protein": "🍳"})["protein"] == "🍳"


def test_effects96_track_pin_follows_the_camera(tmp_path):
    import subprocess

    import numpy as np

    from stylebrain import media, track
    import cv2
    rng = np.random.default_rng(1)
    wall = cv2.GaussianBlur((rng.random((480, 320, 3)) * 255).astype(np.uint8), (0, 0), 2)   # a textured wall
    cv2.imwrite(str(tmp_path / "wall.png"), wall)
    pan = tmp_path / "pan.mp4"                                           # the camera pans right: the wall moves left
    media.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(tmp_path / "wall.png"), "-t", "2", "-r", "10", "-vf",
               "crop=200:356:'t*40':40", "-pix_fmt", "yuv420p", str(pan)])
    r = track.pin(str(pan), str(tmp_path / "pin.mp4"), "0.3,0.3,0.3,0.2", text="LVL 99")
    first, last = r["path"][0], r["path"][-1]
    assert last[1] < first[1] - 40                                       # the card moved left with the scene
    with pytest.raises(EditError):
        track.pin(str(pan), str(tmp_path / "x.mp4"), "0.3,0.3,0.3,0.2")  # needs --card or --text
    with pytest.raises(EditError):
        track._box("1,2,3")
    out = track.remove(str(pan), str(tmp_path / "rm.mp4"), "0.4,0.4,0.2,0.2")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    assert len(np.frombuffer(raw, np.uint8)) == 200 * 356 * 3


def test_effects96_montages_and_interrupts(tmp_path):
    from stylebrain import media, montage, moves
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=3", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "mandelbrot=s=90x160:r=30", "-t", "3", str(b)])
    r = montage.rapid_montage([str(a), str(b)], str(tmp_path / "m.mp4"), beats=[0, 0.4, 0.8, 1.2, 1.6], size="90x160")
    assert len(r["pieces"]) == 4 and abs(r["length"] - 1.6) < 0.05
    assert {p["clip"] for p in r["pieces"]} == {str(a), str(b)}
    r = montage.rapid_montage([str(a)], str(tmp_path / "f.mp4"), frames=4, count=3, size="90x160")
    assert abs(r["length"] - 0.4) < 0.05                                 # 3 pieces of 4 frames
    r = montage.crosscut(str(a), str(b), str(tmp_path / "c.mp4"), every=1.0, size="90x160")
    assert r["pieces"] == 3 and abs(media.info(r["out"]).duration - 3.0) < 0.15
    mv = montage.interrupts_move(12, every=3)
    scales = [k[1] for k in mv["tracks"]["scale"]]
    assert scales[0] == 1.0 and len(scales) >= 4 and all(x != y for x, y in zip(scales, scales[1:-1]))
    moves.Plan(mv, 30)                                                   # a valid move for the engine


def test_effects97_burner_tricks(tmp_path):
    import numpy as np

    from stylebrain import lightfx, media, montage, moves, vfx
    f = np.full((80, 45, 3), 0.4, np.float32)
    f[:20] = 0.9
    ctx = vfx.Context(30)
    on = vfx.depthflash(f, 0, 30, ctx, every=0.5, hold=0.1)
    off = vfx.depthflash(f, 6, 30, ctx, every=0.5, hold=0.1)
    assert (off == f).all() and not np.allclose(on, f)                 # flips on the beat only
    assert on[-1].mean() > on[0].mean()                                   # the bottom of the frame reads nearer
    ctx.close()
    frame = (np.random.default_rng(0).random((60, 40, 3)) * 255).astype(np.uint8)
    bw = lightfx.apply_frame(frame, lightfx.steps_for("bw-halation"))
    assert np.abs(bw[..., 0].astype(int) - bw[..., 2]).max() <= 2        # black and white
    assert "flash-whip" in moves.presets()
    a = tmp_path / "a.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=2", str(a)])
    r = montage.rapid_montage([str(a)], str(tmp_path / "z.mp4"), frames=3, count=8, size="90x160", zoom_out=1.5)
    assert abs(media.info(r["out"]).duration - 0.8) < 0.1


def test_dm26_radial_hit(tmp_path):
    import numpy as np
    from stylebrain import bake, media
    frame = np.zeros((60, 100, 3), np.uint8)
    frame[:, 70:72] = 255                                                   # a thin line right of centre
    out = bake.radial_blur_frame(frame, 1.0)
    assert (out[:, 74:80].max() > 20) and out[:, 71].max() < 255            # smeared outward from the centre
    assert (bake.radial_blur_frame(frame, 0.0) == frame).all()
    off = bake.radial_blur_frame(frame, 1.0, centre=(0.71, 0.5))
    assert off[:, 71].max() > out[:, 71].max()                              # a line at the centre point stays put
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=64x114:r=10:d=1.5", str(clip)])
    res = bake.radial_hit(str(clip), str(tmp_path / "r.mp4"), [0.5, 1.0], length=0.2, centre=(0.5, 0.4))
    assert media.info(res).duration > 1.3
    with pytest.raises(EditError):
        bake.radial_hit(str(clip), str(tmp_path / "x.mp4"), 0.5, strength=3)
    e = arsenal.get("cut-radial-hit")
    assert "radial-hit" in e["how"][0] and "DM reel #26" in e["about"]


def test_effects98_leaks_skin_two_shot_logos_stickers_captions_outline(tmp_path):
    import numpy as np
    from PIL import Image

    from stylebrain import lightfx, media, moves, stickers, stinger, textfx, vfx
    # a light leak over a cut
    top = np.full((64, 36, 3), 60, np.uint8)
    p = {**moves.DEFAULTS, "leak": 0.9}
    out = moves.render_frame(top, p, 0.5, 0.5, leak=("#ff8a3d", "corner"))
    assert out.mean() > top.mean() + 20 and out[..., 0].mean() > out[..., 2].mean()      # warm and bright
    assert {"leak-transition", "leak-flash", "leak-fade-in", "reframe-two"} <= set(moves.presets())
    with pytest.raises(EditError):
        moves.fusion(moves.load("leak-transition"), str(tmp_path / "l.setting"), 30, 0.0)
    # two people: left, right or both
    m = np.zeros((40, 80), np.float32)
    m[10:35, 5:20] = 1
    m[10:35, 55:75] = 1
    assert moves.pick_person(m, "left")[:, 40:].sum() == 0 and moves.pick_person(m, "right")[:, :40].sum() == 0
    assert moves.parse_who("0:left,2.5:right") == [[0.0, "left"], [2.5, "right"]]
    with pytest.raises(EditError):
        moves.parse_who("0:middle")
    # skin only: a skin-coloured patch changes, a blue wall does not
    f = np.zeros((40, 40, 3), np.float32)
    f[:, :20] = [0.85, 0.62, 0.5]
    f[:, 20:] = [0.2, 0.3, 0.7]
    g = lightfx.skin(f, 0, 30, warmth=1.0, exposure=0.5, person=False)
    assert np.allclose(g[:, 30:], f[:, 30:], atol=1e-3) and g[:, 5].mean() > f[:, 5].mean()
    assert "skin-even" in lightfx.presets()
    # logos
    lg = stinger.logo_rgba(text="MB", width=120)
    assert lg.shape[2] == 4 and lg[..., 3].max() == 255
    layer, _ = stinger.frame_layer(lg, "pop", 0.0, 1.6, 180, 320)
    assert layer[..., 3].max() < 0.05                                  # nothing at its first frame
    layer, _ = stinger.frame_layer(lg, "pop", 0.8, 1.6, 180, 320)
    assert layer[..., 3].max() > 0.9                                   # fully on once it has landed
    _, shake = stinger.frame_layer(lg, "stamp", 0.26, 1.6, 180, 320)
    assert shake != (0.0, 0.0)
    mov = stinger.make(str(tmp_path / "logo.mov"), text="MB", style="glitch", dur=0.5, width=180, height=320)
    assert mov["frames"] == 15
    with pytest.raises(EditError):
        stinger.make(str(tmp_path / "logo.mp4"), text="MB")             # transparent needs a .mov
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=2", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=90x160:r=30:d=2", str(b)])
    r = stinger.stinger_cut(str(a), str(b), str(tmp_path / "sc.mp4"), 1.0, text="MB", dur=0.6)
    assert abs(r["cut"] - 1.3) < 1e-6 and abs(r["length"] - 3.3) < 0.1
    # stickers
    pic = Image.new("RGB", (100, 100), (30, 80, 200))
    pic.paste((240, 190, 40), (30, 30, 70, 70))
    pic.save(tmp_path / "s.png")
    cut = stickers.cut_out(np.array(Image.open(tmp_path / "s.png").convert("RGBA")), "flat")
    assert cut[5, 5, 3] == 0 and cut[50, 50, 3] == 255
    die = stickers.die_cut(cut)
    assert die[..., 3].sum() > cut[..., 3].sum()                       # the border and shadow add round it
    r = stickers.place(str(a), str(tmp_path / "s.png"), str(tmp_path / "st.mp4"), at=0.5, dur=1.0, motion="spin")
    assert r["frames"] == 60
    # captions and the outline
    html, _ = textfx.caption_style(text="one two three", duration=2, style="bounce_words")
    assert "scale(1.14,.84)" in html
    ctx = vfx.Context(30)
    ctx.matte = lambda f: (np.pad(np.ones((20, 10), np.float32), ((10, 10), (13, 13))))
    f = np.full((40, 36, 3), 0.5, np.float32)
    o = vfx.outline(f, 30, 30, ctx, draw=0)
    assert o[5:35, 5:31].max() > 0.8 and o[0, 0].mean() < 0.5              # a bright ring, the room dimmed
    import json
    from pathlib import Path
    data = json.loads((Path(moves.__file__).parent / "data" / "checklist.json").read_text())
    assert all(i["state"] == "built" for s in data for i in s["items"]
               if i["name"] in ("Logos and stingers", "Light leak", "Skin isolation", "Bouncing captions"))


def test_effects99_levelup_finisher(tmp_path):
    from stylebrain import finisher, media
    assert abs(finisher.card_at([2, 4, 5, 6, 6.5, 7, 7.25, 7.5, 7.75], 8.0) - 6.0) < 1e-6   # where cuts halve, past 60%
    assert finisher.card_at([1, 2, 3, 4, 5, 6, 7], 8.0) == 0.85 * 8.0
    assert finisher.cuts_from_pieces([{"length": 1.0}, {"length": 0.5}, {"length": 0.25}]) == [1.0, 1.5]
    card = finisher._card("LEVEL UP!", "STR 98 > 99", 300)
    assert card.shape[2] == 4 and card.shape[1] <= 300 and card[..., 3].min() == 0 or card[..., 3].max() == 255
    a = tmp_path / "m.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=90x160:r=30:d=3", str(a)])
    r = finisher.finish(str(a), str(tmp_path / "f.mp4"), [1.0, 2.0, 2.5], at=2.0, sub="STR 1 > 2")
    assert r["flashes"] == 3 and r["card_at"] == 2.0 and r["frames"] == 90
    import subprocess

    import numpy as np
    def frame(t):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", r["out"], "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(160, 90, 3)
    assert frame(1.0).mean() > frame(0.5).mean() + 40                     # the flash on the cut
    assert frame(2.9).std() > frame(0.5).std() + 5                          # the card is up at the end
    with pytest.raises(EditError):
        finisher.finish(str(a), str(tmp_path / "x.mp4"), [1.0], style="sparkle")


def test_effects100_shot_match_and_meme_sounds(tmp_path):
    import wave

    import numpy as np

    from stylebrain import memesfx, shotmatch
    rng = np.random.default_rng(0)
    hero = rng.integers(30, 220, (4000, 3)).astype(np.float32)
    other = np.clip(hero * [1.1, 1.0, 0.8] + 25, 0, 255)                # warmer, brighter, a little flatter
    t = shotmatch.fit(hero, other)
    fixed = shotmatch.apply(t, other) * 255
    assert shotmatch.delta_e(hero, fixed) < shotmatch.delta_e(hero, other) / 3
    grey = np.full((10, 3), 128.0)
    dull = grey + rng.normal(0, 3, (10, 3))
    t2 = shotmatch.fit(np.concatenate([grey, grey + [60, -40, 0]]), np.concatenate([dull, dull + [10, -5, 0]]))
    assert t2["capped"] and max(t2["gain"]) <= 1.0                       # never more saturated than it was
    assert shotmatch.lut(t, 5).shape == (125, 3)
    for name in memesfx.SOUNDS:
        p = memesfx.write(name, tmp_path / f"{name}.wav")
        with wave.open(str(p)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32767
            assert 0.2 < len(x) / w.getframerate() < 3.5, name
        assert np.abs(x).max() <= 10 ** (-1 / 20) + 1e-3 and np.sqrt((x ** 2).mean()) > 0.01, name


def test_effects101_roto_edges_follow_the_picture(tmp_path):
    import numpy as np

    from stylebrain import media, roto
    frame = np.zeros((120, 80, 3), np.uint8)
    frame[:, 33:] = 230                                                 # the real edge is at x = 33
    coarse = np.zeros((12, 8), np.float32)
    coarse[:, 3:] = 1                                                   # a blocky small mask, edge at x = 30
    m = roto.refine(frame, coarse, feather=0)
    assert m[60, 45] > 0.9 and m[60, 20] < 0.1
    assert abs(int(np.argmax(m[60] > 0.5)) - 33) < 3                    # its edge moved toward the picture's
    assert roto.refine(frame, coarse, choke=3, feather=0)[60].sum() < m[60].sum()
    a = tmp_path / "a.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=90x160:r=30:d=1", str(a)])
    r = roto.roto(str(a), str(tmp_path / "m.mp4"), mode="matte")
    assert r["frames"] == 30
    with pytest.raises(EditError):
        roto.roto(str(a), str(tmp_path / "c.mp4"), mode="cutout")         # transparency needs a .mov
    with pytest.raises(EditError):
        roto.roto(str(a), str(tmp_path / "b.mp4"), mode="bg")


def test_effects102_stat_shape_reveals():
    from stylebrain.explainers import STAT_SHAPES, stat_reveal
    for shape in STAT_SHAPES:
        html, d = stat_reveal(760, "meet total", "KG", shape=shape, of=900)
        assert d == 3.0 and "data-v='760.0'" in html, shape
    html, _ = stat_reveal(760, of=900, shape="ring")
    assert "--p:84.44" in html                                          # the ring fills to 760 of 900
    html, _ = stat_reveal(5, shape="iris")
    assert "circle(0% at 50% 50%)" in html and "circle(75% at 50% 50%)" in html
    with pytest.raises(EditError):
        stat_reveal(5, shape="hexagon")
    with pytest.raises(EditError):
        stat_reveal("lots")
    assert arsenal.get("gfx-stat-ring")["template"] == "stat_reveal"


def test_effects103_object_wipe(tmp_path):
    import subprocess

    import numpy as np

    from stylebrain import media, objectwipe
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x808080:s=180x320:r=30:d=3", "-f", "lavfi",
               "-i", "color=c=0x101010:s=150x320:r=30:d=3", "-filter_complex",
               "[0][1]overlay=x='-160+(t-0.8)*350':y=0:enable='between(t,0.8,2.2)'", str(a)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=180x320:r=30:d=2", str(b)])
    found = objectwipe.passes(str(a))
    assert found and found[0]["direction"] == "right" and 0.7 < found[0]["start"] < 1.2
    r = objectwipe.wipe(str(a), str(b), str(tmp_path / "w.mp4"))
    def px(t, x):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", r["out"], "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(320, 180, 3)[160, x]
    assert px(0.5, 90)[0] < 160                                          # still A before the pass
    mid = (r["at"] + r["end"]) / 2
    assert px(mid, 5)[0] > 150 and px(mid, 5)[1] < 90                    # B behind the object, on the side it has passed
    assert px(r["end"] + 0.3, 170)[0] > 150                              # all B once it has gone
    with pytest.raises(EditError):
        objectwipe.wipe(str(b), str(a), str(tmp_path / "x.mp4"))         # nothing crosses B


def test_merged_text_effects_keep_their_examples_and_old_ids():
    """Michael, 7 Dec: effects that differ only by their words are one effect with example text he swaps."""
    ids = {e["id"] for e in arsenal.load()}
    al = arsenal.aliases()
    assert "px-wild-appeared" not in ids and al["px-wild-appeared"] == "px-text-box"
    old = arsenal.get("px-wild-appeared")
    assert old["params"]["text"] == "A wild 600 KG TOTAL appeared!" and old["variant_of"] == "px-text-box"
    assert arsenal.get("px-used-move")["parody"] is True and not arsenal.get("px-text-box").get("parody")
    assert arsenal.get("px-hud-low")["params"]["hp_to"] == 12 and "exp" not in arsenal.get("px-hud-low")["params"]
    assert arsenal.canonical("tr-flash-long") == "tr-flash" and arsenal.canonical("tr-flash") == "tr-flash"
    assert "px-tx-value-step" in arsenal.known_ids() and "px-text-box-hook" in ids   # the instant hook box stays its own
    assert "examples" in arsenal.describe(arsenal.get("px-text-box"))
    from stylebrain.effects import load as load_effect
    assert load_effect("px-fainted")["params"]["text"] == "MICHAEL's legs fainted!"
    assert arsenal.word_twins() == []                  # no two entries left that are the same effect with other words
    seen = {}
    for e in arsenal.load():
        if e.get("template") and e["kind"] in ("text", "caption", "transition") and e["template"] in ("pixel_dialogue", "pixel_transition"):
            p = e.get("params", {})
            key = (e["template"], p.get("kind"), p.get("palette"), p.get("instant"))
            assert key not in seen or e["template"] == "pixel_dialogue" and p.get("instant"), (e["id"], seen.get(key))
            seen[key] = e["id"]


def _synthetic_dolly(path, n=60, w=360, h=640):
    """A textured floor and back wall filmed by a camera that slides and moves forward."""
    import subprocess

    import cv2
    import numpy as np
    rng = np.random.default_rng(0)
    tex = (rng.random((512, 512, 3)) * 255).astype(np.uint8)
    tex = cv2.resize(cv2.resize(tex, (64, 64), interpolation=cv2.INTER_AREA), (512, 512), interpolation=cv2.INTER_CUBIC)
    f = max(w, h) / 2 / np.tan(np.radians(69) / 2)
    K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
    planes = [np.array([[-3, 1.5, 2], [3, 1.5, 2], [3, 1.5, 10], [-3, 1.5, 10]], float),
              np.array([[-3, -4, 10], [3, -4, 10], [3, 1.5, 10], [-3, 1.5, 10]], float)]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "30",
                          "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    sq = np.float32([[0, 0], [511, 0], [511, 511], [0, 511]])
    for k in range(n):
        C = np.array([-0.8 + 1.6 * k / n, 0.0, 0.6 * k / n])
        a = np.radians(-4 + 8 * k / n)
        R = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
        img = np.zeros((h, w, 3), np.uint8)
        for q in planes[::-1]:
            c = (R @ q.T).T - R @ C
            pr = (K @ c.T).T
            M = cv2.getPerspectiveTransform(sq, (pr[:, :2] / pr[:, 2:3]).astype(np.float32))
            m = cv2.warpPerspective(np.full((512, 512), 255, np.uint8), M, (w, h)) > 0
            img[m] = cv2.warpPerspective(tex, M, (w, h))[m]
        p.stdin.write(img.tobytes())
    p.stdin.close()
    p.wait()


def test_effects104_camera_solve_and_tracked_text(tmp_path):
    import json

    from stylebrain import camsolve, media
    clip = tmp_path / "dolly.mp4"
    _synthetic_dolly(clip)
    r = camsolve.camera_only(str(clip), str(tmp_path / "cam"))
    assert r["solved"] >= 55 and r["error_px"] < 1.5
    cam = json.loads(open(r["json"]).read())
    assert cam["frames"] and "Camera3D" in open(r["setting"]).read() and open(r["chan"]).read().strip()
    t = camsolve.tracked_text(str(clip), str(tmp_path / "t.mp4"), "760 KG", y=0.85)
    assert t["drawn"] >= 40 and abs(t["plane_share"]) > 0
    assert "Text3D" in open(t["setting"]).read()
    still = tmp_path / "still.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=180x320:r=30:d=1.5", str(still)])
    with pytest.raises(EditError):
        camsolve.camera_only(str(still), str(tmp_path / "none"))           # a camera that does not move has no depth
    assert arsenal.get("vfx-tracked-text-3d")["about"].endswith("Offer it.")


def test_effects105_card_with_drawn_marks_in_one_step(tmp_path):
    import subprocess

    import numpy as np

    from stylebrain import media, people
    clip = tmp_path / "c.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x202020:s=180x320:r=30:d=2", str(clip)])
    out = people.marks_over(str(clip), "underline 0.1,0.5 0.8 @0.1", str(tmp_path / "m.mp4"))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", str(out), "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    g = np.frombuffer(raw, np.uint8).reshape(320, 180)
    assert g[150:170, 40:140].max() > 180 and g[20:60].max() < 80          # the line is drawn, the rest untouched
    assert "--marks" in " ".join(arsenal.get("cut-breakdown-card")["how"])


@pytest.mark.parametrize("name", ["word_swap", "terminal_card", "tracking_title", "ui_card", "split_text"])
def test_effects105_motion_graphics_templates(name):
    from stylebrain.templates import TEMPLATES, build
    assert name in TEMPLATES
    html, seconds = build(name, {"width": 1080, "height": 1920})
    assert 2 <= seconds <= 8 and "@keyframes" in html
    ids = {"word_swap": "gfx-word-swap", "terminal_card": "gfx-terminal-card", "tracking_title": "gfx-tracking-title",
           "ui_card": "gfx-ui-card", "split_text": "gfx-split-text"}
    assert arsenal.get(ids[name])["template"] == name


def test_effects105_motion_graphics_fit_and_refuse():
    from stylebrain import mograph
    html, _ = mograph.split_text("SHORT,A MUCH MUCH LONGER WORD")
    assert "font-size:170px" not in html                                    # shrunk to fit the frame
    with pytest.raises(EditError):
        mograph.split_text("ONE")
    with pytest.raises(EditError):
        mograph.terminal_card(speed=500)
    html, _ = mograph.word_swap(words="A,<b>")
    assert "&lt;b&gt;" in html                                             # his words are text, never markup


@pytest.mark.parametrize("mode", ["stack", "swap"])
def test_effects106_then_and_now(tmp_path, mode):
    import subprocess

    import numpy as np

    from stylebrain import media, thennow
    old, new = tmp_path / "old.mp4", tmp_path / "new.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=30:d=3", "-f", "lavfi",
               "-i", "sine=f=300:d=3", "-shortest", str(old)])
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=180x320:r=30:d=3", "-f", "lavfi",
               "-i", "sine=f=500:d=3", "-shortest", str(new)])
    r = thennow.then_now(str(old), str(new), str(tmp_path / "o.mp4"), mode, "2021 · ZYLOH's", "NOW: 760", swap_at=1.2,
                         width=180, height=320)
    def px(t, y):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", r["out"], "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(320, 180, 3)[y, 90].astype(int)
    if mode == "stack":
        assert px(1.0, 80)[2] > 120 and px(1.0, 240)[0] > 120                  # old on top, new below
    else:
        assert px(0.5, 160)[2] > 120 and px(2.0, 160)[0] > 120                 # old first, then new
    assert media.has_audio(r["out"])
    with pytest.raises(EditError):
        thennow.then_now(str(old), str(new), str(tmp_path / "x.mp4"), "grid")


def test_effects107_bg_pick_takes_sharp_moving_stretches(tmp_path):
    from stylebrain import bgpick, media
    game = tmp_path / "game.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=30:d=3", "-f", "lavfi",
               "-i", "testsrc2=s=320x180:r=30:d=4", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=3", "-filter_complex",
               "[0]setsar=1[s];[1]crop=160:180:'mod(t*80,160)':0,scale=320:180,setsar=1[m];[2]gblur=sigma=10,setsar=1[b];"
               "[s][m][b]concat=n=3:v=1:a=0", str(game)])
    m = bgpick.measure(str(game))
    first = bgpick.pick(m, [1.5])[0]
    assert 3.0 <= first["start"] and first["end"] <= 7.1 and first["ok"]          # inside the sharp moving part
    two = bgpick.pick(m, [1.5, 1.5])
    assert two[1]["start"] >= two[0]["end"] + 1.0 or two[1]["end"] <= two[0]["start"] - 1.0
    files = bgpick.write(m, two[:1], str(tmp_path / "bg"), vertical=True, width=180, height=320)
    i = media.info(files[0])
    assert (i.width, i.height) == (180, 320) and abs(i.duration - 1.5) < 0.1
    (tmp_path / "lines.json").write_text('[{"start": 0, "end": 2.5}, {"start": 2.5, "end": 4}]')
    assert bgpick.lengths_from(str(tmp_path / "lines.json")) == [2.5, 1.5]
    with pytest.raises(EditError):
        bgpick.pick(m, [60])

import json
import re
import shutil

import pytest

from stylebrain import guide, knowledge as kb, researchkit as research
from stylebrain.cli import main
from stylebrain.edl import EditError

REPO = guide.REPO


def test_claude_md_stays_small_and_keeps_every_rule():
    text = (REPO / "CLAUDE.md").read_text()
    assert len(text.encode()) <= guide.CLAUDE_MD_MAX, "CLAUDE.md is read by every thread: put module notes in docs/layout.md"
    assert "## Layout" not in text and "docs/layout.md" in text and "stylebrain where" in text and "stylebrain brief" in text
    # rules that used to sit inside the layout list
    for needle in ("Never add a saturation boost", "franchise's name or logo", "Set `recipe-set` before every export", "record-add",
                   "footage-find", "docs/footage.md", "only when Michael asks", "Trust only `sure` poses", "arsenal",
                   "Never edit a Resolve timeline in place", "A lift is shown whole", "ends at lockout", "know-add", "know-check",
                   "Creative choices are Michael's", "tests/fake_resolve.py", "docs/hook-ledger.md", "skin never tinted"):
        assert needle in text, needle


def test_the_layout_names_every_module():
    text = (REPO / guide.LAYOUT).read_text()
    for p in (REPO / "src/stylebrain").glob("*.py"):
        if p.name != "__init__.py":
            assert f"{p.name}`" in text, f"{p.name} has no line in {guide.LAYOUT}"
    for name in re.findall(r"`src/stylebrain/(\w+\.(?:py|js))`", text):
        assert (REPO / "src/stylebrain" / name).exists(), name


def test_where_finds_modules_commands_documents_and_skills(capsys):
    out = guide.where("rep")
    assert "reps.py" in out and "rep-check" in out
    assert "speed.py" in guide.where("speed ramp") and "docs/techniques/speed-ramps.md" in guide.where("speed ramp")
    assert ".claude/skills/trial-reels/SKILL.md" in guide.where("trial")
    assert "Nothing matches" in guide.where("zzzqqq")
    assert max(map(len, guide.where("captions").splitlines())) < guide.LINE_MAX + 60
    with pytest.raises(EditError):
        guide.where("  ")
    main(["where", "hook", "ledger"])
    assert "ledger.py" in capsys.readouterr().out


def test_every_job_points_at_real_files_scopes_and_commands():
    assert guide.job_problems() == []
    assert {"edit", "lift", "hook", "export", "technique-research", "growth-research", "code"} <= set(guide.jobs())
    listed = re.search(r"lists the jobs: ([^)]*)\)", (REPO / "CLAUDE.md").read_text()).group(1)
    for name in re.findall(r"[a-z-]+", listed):
        assert name in guide.jobs(), f"CLAUDE.md names a job that is gone: {name}"


def test_brief_prints_only_that_jobs_rules(capsys):
    rules = [{"id": "a-rule", "said": "2026-12-01", "who": "michael", "scope": ["grade"], "rule": "never boost saturation", "state": "built"},
             {"id": "b-rule", "said": "2026-12-02", "who": "michael", "scope": ["calendar"], "rule": "ten reels a week", "state": "recorded"},
             {"id": "c-rule", "said": "2026-12-03", "who": "michael", "scope": ["grade", "look"], "rule": "skin stays natural", "state": "gap",
              "gap": "x"}]
    out = guide.brief("grade", directives=rules)
    assert "never boost saturation" in out and "ten reels" not in out and out.count("skin stays natural") == 1
    assert "docs/signature-look.md" in out and "signature-trace" in out and out.index("skin stays") < out.index("never boost")
    with pytest.raises(EditError, match="did you mean"):
        guide.brief("trial")
    main(["brief"])
    assert "growth-research" in capsys.readouterr().out
    main(["brief", "lift"])
    assert "stylebrain reps CLIP" in capsys.readouterr().out
    # 8000: six more of his edit rules (X-Bow and squat reels) came over on 15 Dec; still one screen of rules
    assert len(guide.brief("edit")) < 8000


def test_recipe_lacks_names_the_flags():
    assert guide.recipe_lacks({"intent": "reach", "look": "neon"}) == ["--hook-line", "--hook-type"]
    assert guide.recipe_lacks({k: "x" for k in guide.RECIPE_NEEDS}) == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_finish_stops_on_an_incomplete_recipe_then_runs_every_chore(tmp_path, monkeypatch, capsys):
    pytest.importorskip("numpy")
    from stylebrain import media
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "src.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=30:d=3", "-f", "lavfi", "-i",
               "sine=frequency=440:duration=3", "-af", "volume=0.05", "-pix_fmt", "yuv420p", "-shortest", str(src)])
    main(["new", "demo", "--source", str(src)])
    capsys.readouterr()
    with pytest.raises(SystemExit):
        main(["finish", "--size", "180x320"])
    out = capsys.readouterr().out
    assert "not complete" in out and "--hook-line" in out and not (tmp_path / "exports").exists()
    main(["recipe-set", "--intent", "reach", "--hook-line", "ONE CUE", "--hook-type", "how-to", "--look", "neon"])
    capsys.readouterr()
    main(["finish", "--size", "180x320", "--preview-dir", str(tmp_path / "pv")])
    out = capsys.readouterr().out
    assert "1. recipe: complete" in out and "2. exported" in out and "ready to post" in out and "4. record" in out
    assert "Nothing was posted" in out
    video = next((tmp_path / "exports").glob("demo-v*.mp4"))
    assert video.with_suffix(".recipe.json").exists() and video.with_suffix(".frames.jpg").exists()
    assert (tmp_path / "pv" / f"{video.stem}-preview.mp4").stat().st_size < guide.PREVIEW_MB * 1e6
    assert list((tmp_path / "library" / "records").glob("*.json")), "the record was not written"
    # a file rendered elsewhere is checked and recorded without exporting
    main(["finish", "--file", str(video), "--size", "180x320", "--no-preview"])
    assert "rendered outside" in capsys.readouterr().out


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_preview_shrinks_a_file_over_the_limit(tmp_path):
    from stylebrain import media
    big = tmp_path / "big.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=360x640:r=30:d=4", "-f", "lavfi", "-i",
               "sine=frequency=440:duration=4", "-b:v", "3000k", "-pix_fmt", "yuv420p", "-shortest", str(big)])
    limit = big.stat().st_size / 1e6 / 3
    small = guide.preview(big, tmp_path / "pv", limit_mb=limit)
    assert small.stat().st_size < limit * 1e6 and media.has_audio(str(small))


def test_the_kit_knows_its_tools_and_the_bundle_holds_them():
    names = research.tools()
    assert {"avsync", "rampfind", "punchin", "matchcut", "texthold", "colpop"} <= set(names)
    for n in names:
        assert (research.DIR / f"{research.files([n])[0].stem}.js").exists()
    code = research.bundle(["avsync", "rampfind"])
    assert "window.avsync" in code and "window.cutmotion" in code and "window.rfstart" in code and code.rstrip().endswith("'kit ready'")
    assert "window.mcstart" not in code
    line = research.loader(["rampfind"], "abc123")
    assert "/abc123/data/technique-research/kit.js" in line and '["rampfind"]' in line and "'default'" not in line
    with pytest.raises(EditError):
        research.files(["nope"])


def test_digest_is_one_short_table_with_medians(tmp_path, capsys):
    data = {"videos": {"vidA": {"url": "u", "seconds": 30, "rampfind": {"ramps": {"fastIn": 2, "slow": {"n": 4, "median": 0.25, "min": 0.2, "max": 0.5}},
                                                                     "cuts": {"cuts": 10, "onAction": 4}}},
                       "vidB": {"seconds": 20, "rampfind": {"ramps": {"fastIn": 0, "slow": []}, "cuts": {"cuts": 20, "onAction": 2}}},
                       "vidC": {"seconds": 25, "rampfind": {"error": "did not finish in time"}}},
            "scout": {"first 5k": {"when": "week", "found": 12, "top": [{"id": "x1", "title": "Bodybuilder runs a 5K", "views": 481000,
                                                                       "channel": "Someone"}]}}}
    text = research.digest(data, title="Round 97")
    assert "## Round 97" in text and "| rampfind.cuts.cuts | 10 | 20 |  | 15 |" in text and "| rampfind.ramps.fastIn | 2 | 0 |  | 1 |" in text
    assert "slow.median" not in text, "a number only one video has is left out"
    assert "vidC rampfind: did not finish in time" in text and "481K  Bodybuilder runs a 5K, Someone  [x1]" in text
    assert "onAction" in research.digest(data, only=["onAction"]) and "fastIn" not in research.digest(data, only=["onAction"])
    f = tmp_path / "r.json"
    f.write_text(json.dumps(json.dumps(data)))      # the pane hands kit.dump() back as a quoted string
    main(["research-digest", str(f), "--save"])
    assert "3 video(s) measured" in capsys.readouterr().out and (tmp_path / "r.digest.md").exists()
    with pytest.raises(EditError):
        research.digest({})

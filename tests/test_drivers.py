import json

from stylebrain import drivers


def _write(tmp_path, n_creators=4, n=12, slope=0.3):
    import random
    rng = random.Random(1)
    for c in range(n_creators):
        for i in range(n):
            pace = rng.gauss(0, 1)
            noise = rng.gauss(0, 1)
            rec = {"creator": f"c{c}", "format": "short", "reach_vs_creator_median": slope * pace + 0.1 * rng.gauss(0, 1),
                   "meta": {"id": f"{c}-{i}", "published": f"2026-11-{1 + i:02d}T00:00:00+00:00"},
                   "attributes": {"cuts_per_minute": 20 + 5 * pace + 10 * c, "noise": noise}}
            (tmp_path / f"c{c}_{i}.json").write_text(json.dumps(rec))


def test_finds_a_within_creator_driver_and_not_noise(tmp_path):
    _write(tmp_path)
    data = drivers.rows(tmp_path)
    pace = drivers.driver(data, "cuts_per_minute", 300)
    noise = drivers.driver(data, "noise", 300)
    assert pace["effect"] > 1.5 and pace["p"] < 0.01 and pace["creators_up"] == "4/4"
    assert noise["p"] > 0.01


def test_real_study_table_runs():
    t = drivers.table(names=["cuts_3_10s", "motion"], shuffles=50)
    assert {r["attribute"] for r in t} == {"cuts_3_10s", "motion"}
    assert all(isinstance(r["effect"], float) for r in t)


def test_real_rows_carry_loudness_and_length():
    data = drivers.rows()
    with_lufs = [d for d in data if "loudness_lufs" in d["attrs"]]
    assert len(with_lufs) > 50
    assert all(-60 < d["attrs"]["loudness_lufs"] < 0 for d in with_lufs)
    assert all("log_length" in d["attrs"] and d["attrs"]["length_s"] > 0 for d in data)


def test_cut_windows_only_count_stretches_the_short_reaches():
    t = [{"cuts": 1 if s in (1, 4, 5) else 0} for s in range(12)]
    w = drivers.cut_windows(t)
    assert w["cuts_0_3_rate"] == 1 / 3 and w["cuts_3_6_rate"] == 2 / 3 and w["cuts_6_10_rate"] == 0
    assert "cuts_10_20_rate" not in w and "cuts_20_on_rate" not in w


def test_halves_split_each_creator(tmp_path):
    _write(tmp_path)
    old, new = drivers.halves(drivers.rows(tmp_path))
    assert len(old) == len(new) == 24
    assert max(d["age"] for d in new) <= min(d["age"] for d in old)


def test_combined_fit_finds_the_planted_driver(tmp_path):
    _write(tmp_path)
    r = drivers.combined(drivers.rows(tmp_path), names=("cuts_per_minute", "noise"))
    assert r["r2_in"] > 0.8 and r["r2_out"] > 0.7 and r["effects"]["cuts_per_minute"] > 1.5


def test_word_drivers_run_on_the_study():
    found = drivers.word_drivers(shuffles=20, min_clips=40)
    assert found and all(r["with_word"] >= 40 for r in found)


def test_longest_place_marks_the_middle_of_the_longest_stretch():
    t = [{"cuts": 1 if s in (2, 4) else 0} for s in range(12)]
    assert drivers.longest_place(t)["longest_place"] == (4 + 12) / 2 / 12

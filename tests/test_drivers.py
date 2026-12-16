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

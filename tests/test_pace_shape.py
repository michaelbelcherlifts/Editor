from stylebrain import pace_shape as ps

R107_WHY = [0.15, 0.46, 0.76, 1.06, 1.33, 1.69, 2.23, 2.49, 2.96, 4.59, 7.46, 10.36, 14.96, 17.06, 19.23, 19.62, 19.9,
            20.23, 20.63, 22.39, 23.79, 27.36, 27.69, 28.03, 28.29, 28.56, 28.96, 29.26, 29.56, 29.82, 30.27, 30.66,
            31.23, 31.93, 32.19, 32.53, 32.87, 33.12, 33.52, 33.79, 34.06, 34.46, 39.23, 43.73, 53.52, 54.76]


def test_shapes():
    assert ps.profile([], 20).shape == "one-take"
    assert ps.profile(R107_WHY, 55.28).shape == "mid-burst"
    # talk, then cuts speeding into the end (round 106 "Vision is everything")
    vision = [9.44, 16.64, 29.64, 31.67, 34.23, 34.84, 35.37, 35.97, 36.5, 37.0, 37.4, 37.8, 38.2, 38.5, 38.8, 39.1, 39.4]
    assert ps.profile(vision, 40).shape == "crescendo"
    assert ps.profile([6.0, 8, 10, 12, 14, 16, 18, 19.5, 21, 22.5], 24).shape == "setup-then-busy"
    assert ps.profile([2, 4, 6, 8, 10, 12, 14, 16, 26], 30).shape == "eased"
    assert ps.profile([3, 6, 9, 12, 15, 18, 21, 24, 27], 30).shape == "even"


def test_bursts_found_in_the_middle():
    b = ps.profile(R107_WHY, 55.28).bursts
    assert max(b, key=lambda x: x["cuts"])["cuts"] == 12
    assert all(0.3 <= x["gap"] <= 0.4 for x in b)


def test_library_and_nearest():
    refs = ps.library()
    assert len(refs) > 200
    assert any(r["source"] == "r107" and r["creator"] == "cbum" for r in refs)
    near = ps.nearest(ps.profile(R107_WHY, 55.28), refs, 2)
    assert near[0][1]["id"] == "gSpf1VULhGQ"
    table = ps.shape_table(refs)
    assert set(table["shapes"]) == set(ps.SHAPES)


def test_burst_plan():
    assert ps.burst_plan(20)["burst"] is False
    p = ps.burst_plan(50)
    assert p["burst"] and p["start"] == 17.5 and 9 <= p["shots"] <= 15 and "--frames 10" in p["command"]


def test_round_shapes_reads_kit_dump(tmp_path):
    f = tmp_path / "r200.json"
    f.write_text('{"videos": {"abc": {"seconds": 55.28, "title": "why", "cuts": %s}}}' % R107_WHY)
    lines = ps.round_shapes(f)
    assert len(lines) == 1 and "fast run in the middle" in lines[0]


def test_plans_name_back_as_their_shape():
    for shape, secs, rate in (("eased", 30, 24), ("even", 30, 24), ("crescendo", 40, 30),
                              ("setup-then-busy", 24, 20), ("mid-burst", 50, 20)):
        cuts = ps.plan(shape, secs, rate)
        assert ps.profile(cuts, secs).shape == shape, (shape, ps.profile(cuts, secs))
        assert all(abs(c * 30 - round(c * 30)) < 0.05 for c in cuts)
    assert ps.plan("one-take", 20, 10) == []

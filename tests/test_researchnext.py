from stylebrain import researchnext as rn


def test_picks_the_biggest_youtube_gap():
    data = rn.load()
    p = rn.pick(data)
    assert p["yt"] and len(p["tools"]) == 2
    worst = max(len(m) for _, m in rn.gaps(data))
    assert len(p["missing"]) == worst
    assert all(t not in data["creators"][p["creator"]]["tools"] for t in p["tools"])


def test_instagram_only_creators_need_ig_flag():
    data = rn.load()
    assert all(data["creators"][k].get("yt") for k, _ in rn.gaps(data))
    assert any(not data["creators"][k].get("yt") for k, _ in rn.gaps(data, ig=True))


def test_steps_name_the_tools_and_round():
    p = rn.pick(creator="tren")
    s = "\n".join(rn.steps(p, 110))
    assert "kit.batch" in s and "r110.json" in s and "@TheTrenTwins" in s


def test_coverage_tools_are_kit_tools():
    from stylebrain import researchkit
    data = rn.load()
    known = set(researchkit.tools()) | {"cutmotion", "capsize"}
    for c in data["creators"].values():
        assert set(c["tools"]) <= known
    assert set(data["tools"]) <= known

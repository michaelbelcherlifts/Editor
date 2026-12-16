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


def test_cloud_round_is_the_default_and_names_no_pc():
    data = rn.load()
    r = rn.cloud_pick(data)
    assert r and r["done"] is None and r["method"] in ("data", "web")
    text = "\n".join(rn.cloud_steps(r, 110)) + "\n".join(rn.steps(rn.pick(creator="tren"), 110))
    assert " PC" not in text and "coverage.json" in text
    assert rn.cloud_pick(data, "opening-words")["done"] == 109


def test_mac_rounds_are_not_picked_by_default():
    data = {"cloud": [{"id": "a", "method": "mac", "done": None}, {"id": "b", "method": "data", "done": None}]}
    assert rn.cloud_pick(data)["id"] == "b"
    assert rn.cloud_pick(data, "a")["id"] == "a"

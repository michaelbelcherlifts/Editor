from stylebrain import techtargets as tt

R107_WHY = [0.15, 0.46, 0.76, 1.06, 1.33, 1.69, 2.23, 2.49, 2.96, 4.59, 7.46, 10.36, 14.96, 17.06, 19.23, 19.62, 19.9,
            20.23, 20.63, 22.39, 23.79, 27.36, 27.69, 28.03, 28.29, 28.56, 28.96, 29.26, 29.56, 29.82, 30.27, 30.66,
            31.23, 31.93, 32.19, 32.53, 32.87, 33.12, 33.52, 33.79, 34.06, 34.46, 39.23, 43.73, 53.52, 54.76]


def test_every_kind_loads_and_names_its_round():
    for k in tt.kinds():
        t = tt.target(k)
        assert t["what"]
        for key, v in t.items():
            if isinstance(v, list) and v and isinstance(v[0], (int, float)):
                assert v[0] <= v[1]


def test_long_talk_with_mid_burst_passes():
    p, found = tt.check("talk", R107_WHY, 55.28)
    assert p.shape == "mid-burst"
    by = {f.check: f for f in found}
    assert by["shape"].ok and by["burst"].ok and by["pace"].ok


def test_long_talk_without_burst_gets_a_plan():
    cuts = [i * 4.0 for i in range(1, 12)]
    _, found = tt.check("talk", cuts, 48)
    burst = next(f for f in found if f.check == "burst")
    assert not burst.ok and "rapid-montage" in burst.text


def test_skit_setup_and_challenge_ending():
    _, found = tt.check("skit", [1.0, 3, 5, 7, 9, 11, 13, 14, 15, 16], 17)
    assert not next(f for f in found if f.check == "setup").ok
    _, found = tt.check("challenge", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 26, 27, 28, 29, 30], 30)
    assert not next(f for f in found if f.check == "ending").ok


def test_follow_lists_what_a_cut_list_cannot_show():
    names = [k for k, _ in tt.follow("talk")]
    assert "cut lead frames" in names and "captions" in names


def test_beat_share_and_check():
    beats = [i * 0.5 for i in range(40)]
    on = [1.0, 2.0, 3.5, 5.0, 6.5, 8.0, 9.5, 11.0]
    assert tt.beat_share(on, beats)[0] == 1.0
    off = [c + 0.2 for c in on]
    assert tt.beat_share(off, beats)[0] == 0.0
    assert 0.1 < tt.beat_share(on, beats)[1] < 0.2   # two frames in every half second
    _, found = tt.check("music-montage", off, 12, beats=beats)
    assert not next(f for f in found if f.check == "beat").ok
    _, found = tt.check("talk", off, 12, beats=beats)
    assert next(f for f in found if f.check == "beat").ok


def test_three_to_ten_seconds_check():
    _, found = tt.check("talk", [1.0, 12, 20], 25)
    assert not next(f for f in found if f.check == "3-10s").ok
    _, found = tt.check("talk", [1.0, 4, 7, 12, 20], 25)
    assert next(f for f in found if f.check == "3-10s").ok
    _, found = tt.check("lift", [], 25)
    assert not any(f.check == "3-10s" for f in found)


def test_longest_shot_flagged_except_on_lifts():
    from stylebrain import techtargets as tt
    cuts = [2, 4, 6, 8, 30, 32]
    long_talk = {f.check: f.ok for f in tt.check("talk", cuts, 40)[1]}
    assert long_talk["longest"] is False
    assert "longest" not in {f.check for f in tt.check("lift", cuts, 40)[1]}
    short = {f.check: f.ok for f in tt.check("talk", [2, 4, 6, 8, 14, 20, 26, 32], 40)[1]}
    assert short["longest"] is True

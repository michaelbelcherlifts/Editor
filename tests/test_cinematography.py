from stylebrain import arsenal, cinematography as cine


def test_angles_and_in_camera_transitions_load():
    ids = [a["id"] for a in cine.angles()]
    assert len(ids) == len(set(ids)) >= 8 and {"ground", "over-shoulder", "detail"} <= set(ids)
    assert {t["id"] for t in cine.in_camera()} == {"head-turn", "move-match", "lens-block"}
    for a in cine.angles():
        assert a["how"] and a["keys"] and a["source"]


def test_coverage_counts_angles_named_in_shot_lines():
    shots = ["Ground level by the plates", "Close-up of chalk on the hands", "Eye level line to camera"]
    c = cine.coverage(shots)
    assert set(c["angles"]) == {"ground", "detail", "eye"} and not c["ok"] and len(c["add"]) == 1
    assert cine.coverage(shots + ["Over the shoulder at the bar"])["ok"]
    lines = cine.shot_lines(["ground"])
    assert lines[0].startswith("Ground level:") and any(x.startswith("In-camera: Head-turn") for x in lines)


def test_shoot_list_suggests_angles_when_a_batch_is_short(tmp_path):
    from stylebrain import content
    from stylebrain.content import Plan
    plan = Plan(tmp_path)
    a = plan.add_idea("Cue", "strength", location="gym", pace="fast")
    plan.schedule(a["id"], "2026-12-01")
    sl = plan.shoot_list("2026-11-30")
    text = content.format_shoot_list(sl)
    assert "Camera angles: the batch covers" in text and "stylebrain angles" in text


def test_in_camera_transitions_are_in_the_arsenal():
    for i in ("tr-incamera-head-turn", "tr-incamera-move-match", "tr-incamera-lens-block"):
        e = arsenal.get(i)
        assert e["how"][0].startswith("film:") and "shoot list" in e["about"]

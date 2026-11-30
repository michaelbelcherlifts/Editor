from fake_resolve import Project, Resolve

from stylebrain.edl import EditList
from stylebrain.resolve_builder import NEW_CALLS, api_check, api_check_text, build_timeline


def test_reports_version_and_which_new_calls_exist():
    project = Project()
    resolve = Resolve(project)
    build_timeline(resolve, EditList.from_clip("/v/a.mov", 100, 24.0), "cut v1")
    project.SetCurrentTimeline(project.timelines[0])
    resolve.GetVersionString = lambda: "21.2.0"
    item = project.timelines[0].GetItemListInTrack("video", 1)[0]
    item.SetSpeed = lambda opts: True
    found = api_check(resolve)
    assert found["version"] == "21.2.0" and found["clip"]
    has = {r["call"]: r["has"] for r in found["calls"]}
    assert has["SetSpeed"] is True and has["AddTransition"] is False and has["DetectSceneCuts"] is False
    assert len(found["calls"]) == len(NEW_CALLS)
    assert "yes item.SetSpeed" in api_check_text(found)


def test_without_a_timeline_every_call_is_unknown():
    found = api_check(Resolve(Project()))
    assert found["timeline"] is None and all(r["has"] is None for r in found["calls"])
    assert "open a timeline" in api_check_text(found)

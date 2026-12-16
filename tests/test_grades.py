import numpy as np
import pytest

from stylebrain import arsenal, grades
from stylebrain.edl import EditError


def _colours():
    return np.array([[0.5, 0.5, 0.5], [0.8, 0.55, 0.45], [0.8, 0.1, 0.1], [0.1, 0.6, 0.2], [0.95, 0.95, 0.95],
                     [0.05, 0.05, 0.05]], np.float32)


def _chroma(x):
    return (x.max(-1) - x.min(-1)) / np.maximum(x.max(-1), 1e-4)       # HSV saturation


def test_every_grade_runs_has_steps_and_is_in_the_arsenal():
    ids = {e["id"] for e in arsenal.load() if e["kind"] == "look"}
    lib = grades.library()
    assert len(lib) >= 40
    for name, g in lib.items():
        out = grades.apply(_colours(), name)
        assert out.shape == (6, 3) and np.isfinite(out).all() and out.min() >= 0 and out.max() <= 1.0001
        sheet = grades.step_sheet(name)
        assert sheet.count("\n| ") >= len(g["nodes"]) and "In Resolve" in sheet
        assert all(n.get("why") for n in g["nodes"])
        assert f"look-{name}" in ids


def test_no_grade_boosts_saturation():
    c = _colours()
    for name in grades.library():
        out = grades.apply(c, name)
        # strong red and green never gain chroma (split tones may tint greys a little, never the strong colours)
        assert _chroma(out[2]) <= _chroma(c[2]) + 0.03, name
        assert _chroma(out[3]) <= _chroma(c[3]) + 0.03, name
    with pytest.raises(EditError):
        grades.run_node(c, {"op": "saturation", "set": {"amount": 1.3}})
    with pytest.raises(EditError):
        grades.get("nope")


def test_ops_do_what_they_say():
    c = _colours()
    assert grades.op_exposure(c, -1)[0, 0] < c[0, 0]
    mono = grades.op_mono(c)
    assert np.allclose(mono[:, 0], mono[:, 2], atol=0.02)
    assert grades.op_fade(c, 0.1)[5].min() > 0.08
    assert np.ptp(grades.op_rolloff(c, 0.8)[4]) <= 0.01
    night = grades.op_night(c)
    assert night[0].mean() < c[0].mean() and night[0, 2] >= night[0, 0]


class _Graph:
    def __init__(self, n):
        self.n, self.luts = n, {}

    def GetNumNodes(self):
        return self.n

    def SetLUT(self, i, path):
        self.luts[i] = path
        return True


class _Item:
    def __init__(self, n):
        self.graph, self.cdl = _Graph(n), []

    def GetNodeGraph(self):
        return self.graph

    def SetCDL(self, d):
        self.cdl.append(d)
        return True


class _TL:
    def __init__(self, items):
        self.items = items

    def GetItemListInTrack(self, kind, i):
        return self.items


class _Resolve:
    def __init__(self, items):
        self.tl = _TL(items)

    def GetProjectManager(self):
        return self

    def GetCurrentProject(self):
        return self

    def GetCurrentTimeline(self):
        return self.tl


def test_export_and_apply_in_resolve(tmp_path):
    p = grades.export("teal-orange-subtle", tmp_path / "g", tmp_path / "looks")
    assert (tmp_path / "looks" / "teal-orange-subtle.cube").exists()
    assert len(p["nodes"]) == len(grades.get("teal-orange-subtle")["nodes"])
    head = (tmp_path / "looks" / "teal-orange-subtle.cube").read_text().splitlines()[:2]
    assert head[1] == "LUT_3D_SIZE 33"
    big, small = _Item(8), _Item(1)
    report = grades.apply_in_resolve(_Resolve([big, small]), "teal-orange-subtle", tmp_path / "g", tmp_path / "looks")
    n = len(grades.get("teal-orange-subtle")["nodes"])
    assert len(big.graph.luts) + len(big.cdl) == n                  # every node on its own node
    assert list(small.graph.luts) == [1]                            # the whole grade on node 1
    assert any("node by node" in r for r in report) and any("one LUT" in r for r in report)


def test_checklist_covers_his_150_items():
    import json
    from pathlib import Path
    import stylebrain
    data = json.loads((Path(stylebrain.__file__).parent / "data" / "checklist.json").read_text())
    items = [i for s in data for i in s["items"]]
    assert len(items) == 150
    assert {i["state"] for i in items} <= {"built", "partial", "missing"}
    assert all(i["where"] for i in items if i["state"] == "built")


def test_film_emulation_node_names_resolve_lut_at_reduced_gain():
    g = grades.get("film-emulation")
    ops = [n["op"] for n in g["nodes"]]
    assert ops[0] == "cst" and "Wide Gamut" in g["nodes"][0]["set"]["to"]          # wide gamut first
    film = g["nodes"][-1]
    assert film["op"] == "filmprint" and film["set"]["lut"] in grades.FILM_LUTS
    assert "Rec709 Kodak 2383 D65" in grades.FILM_LUTS and "Rec709 Fujifilm 3513DI D65" in grades.FILM_LUTS
    assert 0 < film["set"]["gain"] < 1                                              # Key Output gain, reduced
    assert all(n["set"].get("amount", 1) <= 1 for n in g["nodes"] if n["op"] == "saturation")
    sheet = grades.step_sheet("film-emulation")
    assert "Film Looks > Rec709 Kodak 2383 D65" in sheet and "Key Output Gain 0.60" in sheet
    assert "Cineon Film Log" in sheet and "DaVinci Wide Gamut" in sheet
    c = _colours()
    full = grades.op_filmprint(c, gain=1.0)
    half = grades.op_filmprint(c, gain=0.5)
    assert np.allclose(half, c + (full - c) * 0.5, atol=1e-5)                       # gain mixes the node
    assert (_chroma(full[2:4]) <= _chroma(c[2:4]) + 0.01).all()                     # never a saturation boost
    with pytest.raises(EditError):
        grades.op_filmprint(c, lut="Made Up Print")
    with pytest.raises(EditError):
        grades.op_filmprint(c, gain=1.5)

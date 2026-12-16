import json

from stylebrain import dmreels


def test_merge_skips_studied_and_counts_new(tmp_path):
    (tmp_path / "reels.md").write_text("| 01 | x | https://www.instagram.com/p/DgGFpiOMyVm/ | 1K |")
    scouted = [{"code": "DgGFpiOMyVm", "creator": "bennettlooper"},
               {"href": "https://www.instagram.com/reel/NEWcode123/", "creator": "someone"}]
    todo, added = dmreels.merge(scouted, "main", tmp_path)
    assert added == 2 and [r["code"] for r in todo] == ["NEWcode123"]
    todo, added = dmreels.merge(scouted, "main", tmp_path)
    assert added == 0 and len(todo) == 1
    dmreels.mark("NEWcode123", "batch3.md", ["unslop"], tmp_path)
    assert dmreels.merge([], "", tmp_path)[0] == []
    assert json.loads((tmp_path / "dm-reels.json").read_text())["reels"][1]["built"] == ["unslop"]

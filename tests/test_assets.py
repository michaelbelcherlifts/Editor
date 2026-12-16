import json
from pathlib import Path

import pytest

from stylebrain import assets, songs
from stylebrain.cli import main
from stylebrain.edl import EditError


def png(path, colour=b"\x00"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + colour * 40)
    return path


def test_a_file_is_copied_in_under_kind_and_type_and_the_same_file_twice_is_one_asset(tmp_path):
    shoe = png(tmp_path / "dl" / "shoe.png")
    a = assets.add(shoe, "still", "Height booster shoes", type="Shoe", tags="shoes, Product", url="https://x.test/shoe", base=tmp_path, today="2026-12-07")
    assert a["id"] == "st-height-booster-shoes" and a["file"] == "stills/shoe/st-height-booster-shoes.png"
    assert (assets.root(tmp_path) / a["file"]).exists() and shoe.exists()          # copied, the download is left alone
    assert a["tags"] == ["shoes", "product"] and a["on"] == [assets.computer()]
    again = assets.add(shoe, "still", "Same shoe, other name", tags="deadlift", base=tmp_path)
    assert again["already"] and again["id"] == a["id"] and again["tags"] == ["shoes", "product", "deadlift"]
    assert len(assets.load(tmp_path)) == 1


def test_the_kind_is_guessed_and_a_link_needs_no_file(tmp_path):
    assert assets.guess_kind("a.JPG") == "still" and assets.guess_kind("a.mp4") == "broll" and assets.guess_kind("a.mp3") == "sound"
    s = assets.add(None, "sound", "Rockin' Around The Christmas Tree", url="https://www.instagram.com/reels/audio/1/", base=tmp_path)
    assert s["file"] is None and s["on"] == [] and s["id"].startswith("snd-")
    assert assets.add(None, "sound", "again", url="https://www.instagram.com/reels/audio/1/", base=tmp_path)["already"]
    with pytest.raises(EditError):
        assets.add(None, "still", "nothing", base=tmp_path)
    with pytest.raises(EditError):
        assets.add(None, "song", "a song", url="https://youtu.be/x", base=tmp_path)


def test_uses_say_which_video_when_and_how_and_find_puts_the_least_used_first(tmp_path):
    a = assets.add(png(tmp_path / "a.png", b"\x01"), "still", "Lifter one", type="lifter", people="Some Lifter", base=tmp_path)
    b = assets.add(png(tmp_path / "b.png", b"\x02"), "still", "Lifter two", type="lifter", base=tmp_path)
    assets.use(a["id"], "Height Boosters", "popped above his head", at=12.5, when="2026-12-07", base=tmp_path)
    assets.use(a["id"], "Height Boosters", "popped above his head", at=12.5, when="2026-12-07", base=tmp_path)      # the same use once
    found = assets.find("lifter", base=tmp_path)
    assert [x["id"] for x in found] == [b["id"], a["id"]]
    assert found[1]["last_used"] == "2026-12-07" and found[1]["uses"][0] == {"id": a["id"], "kind": "still", "video": "height-boosters",
                                                                              "date": "2026-12-07", "how": "popped above his head", "at": 12.5}
    assert [x["id"] for x in assets.find(unused=True, base=tmp_path)] == [b["id"]]
    assert [x["id"] for x in assets.find(person="some lifter", base=tmp_path)] == [a["id"]]
    assert [x["id"] for x in assets.find(video="height boosters", base=tmp_path)] == [a["id"]]
    with pytest.raises(EditError):
        assets.use("st-nothing", "v", base=tmp_path)


def test_songs_and_effects_share_the_use_log(tmp_path):
    song = songs.add("https://youtu.be/abc", "Moog City", base=tmp_path)
    assets.use(song["id"], "height-boosters", "first third, under the voice", when="2026-12-07", base=tmp_path)
    assets.use("hook-slam", "height-boosters", "the hook line", at=0.0, when="2026-12-07", base=tmp_path)             # an arsenal id
    assets.use("fx:typing-captions", "height-boosters", "captions", when="2026-12-07", base=tmp_path)                 # made for this video
    v = assets.videos(tmp_path)[0]
    assert v["video"] == "height-boosters" and {u["kind"] for u in v["used"]} == {"song", "effect"}
    assert next(u for u in v["used"] if u["kind"] == "song")["title"] == "Moog City"


def test_a_manifest_backfills_a_finished_video(tmp_path):
    here = png(tmp_path / "dl" / "shoe.png")
    manifest = {"video": "height-boosters", "date": "2026-12-07", "computer": "mac", "assets": [
        {"kind": "still", "type": "shoe", "title": "Booster shoes", "file": str(here), "how": "shown beside the chart", "at": 9.0},
        {"kind": "background", "type": "minecraft", "title": "Snow biome", "file": "/Users/michael/nope/snow.mp4", "url": "https://youtu.be/s", "how": "behind the cut-out"},
        {"kind": "still", "type": "lifter", "title": "Spare photo", "file": "/Users/michael/nope/spare.jpg", "how": "downloaded, not used"},
        {"kind": "song", "title": "Moog City", "url": "https://youtu.be/moog", "how": "first third"}],
        "effects": [{"id": "hook-slam", "how": "hook", "at": 0}, {"id": "Pixel typing captions", "how": "all captions"}]}
    r = assets.import_manifest(manifest, tmp_path)
    assert r == {"video": "height-boosters", "added": 3, "already": 0, "uses": 5, "problems": []}
    rows = {a["title"]: a for a in assets.find(base=tmp_path)}
    assert rows["Booster shoes"]["file"] and rows["Booster shoes"]["found_for"] == "height-boosters"
    assert rows["Snow biome"]["file"] is None and rows["Snow biome"]["on"] == ["mac"] and rows["Snow biome"]["origin"].endswith("snow.mp4")
    assert rows["Spare photo"]["uses"] == []
    assert {u["id"] for u in assets.uses(tmp_path) if u["kind"] == "effect"} == {"hook-slam", "fx:pixel-typing-captions"}
    assert assets.import_manifest(manifest, tmp_path)["added"] == 0            # run twice, nothing doubles
    assert len(assets.uses(tmp_path)) == 5 and len(songs.load(tmp_path)) == 1


def test_another_computers_index_merges_without_losing_either(tmp_path):
    mac, pc = tmp_path / "mac", tmp_path / "pc"
    shoe = png(tmp_path / "shoe.png")
    a = assets.add(shoe, "still", "Shoes", base=mac, on="mac")
    assets.use(a["id"], "height-boosters", "chart", when="2026-12-07", base=mac)
    assets.add(png(tmp_path / "other.png", b"\x05"), "still", "Shoes", base=pc, on="pc")          # another file under the same id
    r = assets.merge(json.loads(json.dumps(assets.export(mac))), pc)
    assert r == {"assets": 1, "renamed": 1, "uses": 1, "songs": 0}
    assert {x["id"] for x in assets.load(pc)} == {"st-shoes", "st-shoes-2"}
    assert assets.uses(pc)[0]["id"] == "st-shoes-2"                    # the use follows the renamed asset
    assert assets.merge(assets.export(mac), pc) == {"assets": 0, "renamed": 0, "uses": 0, "songs": 0}
    assets.add(shoe, "still", "Shoes", base=pc, on="pc")               # the PC gets the same file itself
    both = next(x for x in assets.load(pc) if x["id"] == "st-shoes-2")
    assert sorted(both["on"]) == ["mac", "pc"] and assets.file_of(both, pc).name == "st-shoes-2.png"


def test_check_names_a_missing_file_and_a_stray_one(tmp_path):
    a = assets.add(png(tmp_path / "a.png"), "still", "One", base=tmp_path)
    (assets.root(tmp_path) / a["file"]).unlink()
    png(assets.root(tmp_path) / "broll" / "gym" / "stray.png")
    problems = " ".join(p["problem"] for p in assets.check(tmp_path))
    assert "is missing" in problems and "broll/gym/stray.png" in problems


def test_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    png(tmp_path / "dl" / "plate.png")
    main(["asset-add", "dl/plate.png", "--kind", "still", "--type", "sticker", "--title", "Red plate", "--video", "demo", "--how", "spun in on the hit"])
    main(["asset-find", "plate"])
    main(["asset-videos"])
    out = capsys.readouterr().out
    assert "filed: st-red-plate" in out and "used 1x, last" in out and "spun in on the hit" in out
    main(["asset-export", "bundle.json"])
    assert len(json.loads((tmp_path / "bundle.json").read_text())["assets"]) == 1


def test_a_songs_use_counts_in_the_song_library_and_songs_travel_in_the_bundle(tmp_path):
    mac, pc = tmp_path / "mac", tmp_path / "pc"
    song = songs.add("https://youtu.be/moog", "Moog City", base=mac)
    assets.use(song["id"], "height-boosters", "first third", when="2026-12-07", base=mac)
    assets.use(song["id"], "height-boosters", "again at the end", when="2026-12-07", base=mac)       # the same video counts once
    got = songs.get_song(song["id"], mac)
    assert got["uses"] == 1 and got["last_used"] == "2026-12-07"
    assert assets.merge(json.loads(json.dumps(assets.export(mac))), pc) == {"assets": 0, "renamed": 0, "uses": 2, "songs": 1}
    assert songs.get_song(song["id"], pc)["url"] == "https://youtu.be/moog"
    assert assets.merge(assets.export(mac), pc)["songs"] == 0


def test_pictures_come_from_source_links_when_the_file_is_elsewhere(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    import subprocess
    pic = tmp_path / "p.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", str(pic)], check=True)
    assets.add(None, "background", "Snow biome", url="https://www.youtube.com/watch?v=bqjAJvIOyKY", origin="/Users/m/s.mp4", on="mac", base=tmp_path)
    assets.add(None, "still", "A lifter", url="https://x.test/a/lifter.jpg?v=2", origin="/Users/m/l.jpg", on="mac", base=tmp_path)
    assets.add(None, "still", "His own photo", origin="/Users/m/own.jpg", on="mac", base=tmp_path)
    asked = []
    made = assets.fetch_thumbs(tmp_path, lambda url: (asked.append(url), pic.read_bytes())[1])
    assert asked == ["https://i.ytimg.com/vi/bqjAJvIOyKY/hqdefault.jpg", "https://x.test/a/lifter.jpg?v=2"]
    assert made == ["bg-snow-biome", "st-a-lifter"] and assets.thumb_of(assets.get("st-a-lifter", tmp_path), tmp_path).exists()
    assert assets.fetch_thumbs(tmp_path, lambda url: pic.read_bytes()) == []


def test_clips_get_a_moving_preview_once(tmp_path):
    clip = tmp_path / "snow.mp4"
    clip.write_bytes(b"video")
    photo = tmp_path / "shoe.jpg"
    photo.write_bytes(b"picture")
    a = assets.add(clip, kind="background", type="minecraft", title="Snow biome", base=tmp_path)
    assets.add(photo, kind="still", type="shoes", title="Shoe", base=tmp_path)
    calls = []

    def run(cmd):
        calls.append(cmd)
        Path(cmd[-1]).write_bytes(b"small")

    r = assets.make_previews(tmp_path, run=run)
    assert r["made"] == [a["id"]] and len(calls) == 1 and "-an" in calls[0]            # stills get none; the preview is silent
    assert assets.clip_of(assets.get(a["id"], tmp_path), tmp_path).name == f"{a['id']}.mp4"
    assert assets.make_previews(tmp_path, run=run) == {"made": [], "skipped": 1, "failed": []}
    assert assets.make_previews(tmp_path, only_missing=False, run=lambda cmd: (_ for _ in ()).throw(OSError("no ffmpeg")))["failed"] == [f"{a['id']}: OSError"]
    assert assets.clip_of(assets.get(a["id"], tmp_path), tmp_path) is None

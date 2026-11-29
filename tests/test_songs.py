import json
import shutil
import wave

import pytest

from stylebrain import songs
from stylebrain.cli import main
from stylebrain.edl import EditError


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def title(url):
    return "Looked Up Title"


def tone(path, seconds=1.0):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * seconds))
    return path


def fake_fetch(calls):
    def fetch(url, dest):
        calls.append(url)
        return tone(dest.with_suffix(".wav"))
    return fetch


def facts(path):
    return {"bpm": 128.0, "clear": 0.8, "beats": [0.25, 0.72]}


def test_sources():
    assert songs.source_of("https://www.youtube.com/watch?v=abc") == "youtube"
    assert songs.source_of("https://youtu.be/abc") == "youtube"
    assert songs.source_of("https://soundcloud.com/a/b") == "soundcloud"
    assert songs.source_of("https://www.instagram.com/reel/XYZ/") == "instagram"
    assert songs.source_of("https://example.com/a.mp3") == "link"
    assert songs.source_of("music/song.mp3") == "file"
    assert songs.source_of("https://notyoutube.com.evil.io/x") == "link"


def test_add_records_a_link_and_downloads_nothing(lib):
    s = songs.add("https://youtu.be/abc", tags=["Rap", "hype"], looks=["neon-night"], energy=5, lookup=title)
    assert s["id"] == "s-looked-up-title" and s["source"] == "youtube" and s["tags"] == ["hype", "rap"]
    assert not (lib / "library/songs/cache").exists()
    assert json.loads((lib / "library/songs/songs.json").read_text())[0]["url"] == "https://youtu.be/abc"
    with pytest.raises(EditError, match="already in the library"):
        songs.add("https://youtu.be/abc", lookup=title)
    assert songs.add("https://youtu.be/other", lookup=title)["id"] == "s-looked-up-title-2"
    with pytest.raises(EditError, match="energy"):
        songs.add("https://youtu.be/x", "T", energy=9)
    with pytest.raises(EditError, match="no file"):
        songs.add("missing.mp3")


def test_get_downloads_once_and_measures(lib):
    songs.add("https://soundcloud.com/a/b", "Beat", song_id="s-beat")
    calls = []
    path = songs.get("s-beat", fetch=fake_fetch(calls), analyse=facts)
    assert path.exists() and path.parent.name == "cache"
    s = songs.get_song("s-beat")
    assert s["tempo"] == 128.0 and s["pulse"] == 0.8 and s["first_beat"] == 0.25
    assert songs.get("s-beat", fetch=fake_fetch(calls), analyse=facts) == path
    assert calls == ["https://soundcloud.com/a/b"]


def test_a_song_that_cannot_be_measured_is_still_usable(lib):
    songs.add("https://youtu.be/q", "Odd", song_id="s-odd")

    def broken(path):
        raise ValueError("no pulse")
    assert songs.get("s-odd", fetch=fake_fetch([]), analyse=broken).exists()
    assert songs.get_song("s-odd")["tempo"] is None


def test_pick_filters_and_puts_least_used_first(lib):
    songs.add("https://youtu.be/1", "One", tags=["rap"], energy=5, song_id="s-one")
    songs.add("https://youtu.be/2", "Two", tags=["rap"], energy=4, looks=["pixel"], song_id="s-two")
    songs.add("https://youtu.be/3", "Three", tags=["chiptune"], energy=2, brand_safe=True, song_id="s-three")
    songs.used("s-one")
    assert [s["id"] for s in songs.pick(tag="rap")] == ["s-two", "s-one"]
    assert [s["id"] for s in songs.pick(energy=(1, 3))] == ["s-three"]
    assert [s["id"] for s in songs.pick(brand_safe=True)] == ["s-three"]
    assert "s-two" in [s["id"] for s in songs.pick(look="pixel")]            # no looks named: fits any look
    assert [s["id"] for s in songs.pick(look="pixel", tag="chiptune")] == ["s-three"]


def test_playlist_adds_each_and_skips_repeats(lib):
    songs.add("https://youtu.be/a", "A")
    added, skipped = songs.add_playlist("https://youtube.com/playlist?list=x", tags=["rap"],
                                        entries=lambda url: [("https://youtu.be/a", "A"), ("https://youtu.be/b", "B")])
    assert [s["title"] for s in added] == ["B"] and skipped == ["https://youtu.be/a"]


def test_set_fields_and_start_points(lib):
    songs.add("https://youtu.be/1", "One", song_id="s-one")
    s = songs.set_fields("s-one", tags=["hype"], energy=4, starts={"drop": "31.4"}, use="in_app")
    assert s["tags"] == ["hype"] and s["starts"] == {"drop": 31.4} and s["use"] == "in_app"
    with pytest.raises(EditError):
        songs.set_fields("s-one", use="radio")


def test_commands(lib, capsys):
    main(["song-add", "https://youtu.be/1", "--title", "One", "--tags", "rap", "--energy", "5"])
    assert "nothing is downloaded" in capsys.readouterr().out
    main(["song-list", "--tag", "rap"])
    out = capsys.readouterr().out
    assert "s-one" in out and "not downloaded" in out
    main(["song-set", "s-one", "--mark", "drop=12.5"])
    assert "drop" in capsys.readouterr().out
    main(["song-list", "--tag", "jazz"])
    assert "no songs fit" in capsys.readouterr().out


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_music_add_takes_a_song_id(lib, capsys):
    pytest.importorskip("numpy")
    from stylebrain.store import Store
    file = tone(lib / "beat.wav", 4.0)
    songs.add(str(file), "Beat", song_id="s-beat", start=1.0)
    main(["new", "demo", "--source", "/v/a.mov", "--fps", "30", "--frames", "400"])
    main(["music-add", "s-beat"])
    music = Store("demo").load().music
    assert music.source == str(file.resolve()) and music.start == 1.0
    assert songs.get_song("s-beat")["uses"] == 1

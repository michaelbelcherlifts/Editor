import shutil

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

from stylebrain import export, media, sfx  # noqa: E402
from stylebrain.cli import main  # noqa: E402
from stylebrain.edl import EditError, EditList, Overlay, Segment  # noqa: E402


def _clip(path, colour, seconds=3, size="320x180", tone=440, volume=0.05, sound=True):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s={size}:r=30:d={seconds}"]
    if sound:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={tone}:duration={seconds}", "-af", f"volume={volume}"]
    media.run(cmd + ["-pix_fmt", "yuv420p", "-shortest", str(path)])
    return str(path)


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    d = tmp_path_factory.mktemp("export")
    return {"red": _clip(d / "red.mp4", "red"), "blue": _clip(d / "blue.mp4", "blue", sound=False),
            "green": _clip(d / "green.mp4", "green", size="180x320"), "dir": d}


def _colour(file, t):
    r, g, b = media.read_frame(file, t, width=32).reshape(-1, 3).mean(axis=0)
    return "red" if r > 150 and g < 90 else "blue" if b > 150 and g < 90 else "green" if g > 90 and r < 90 else "other"


def test_render_follows_the_edit_and_lands_on_target(clips, tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    monkeypatch.chdir(tmp_path)
    sfx.make_basics()
    edit = EditList(30.0, (Segment(clips["red"], 0, 30), Segment(clips["blue"], 30, 60), Segment(clips["red"], 60, 90)),
                    (Overlay("b", clips["green"], 70, 15),))
    edit = sfx.auto_place(edit, on=("cuts",), min_cut_gap=0.5)[0]
    out = export.render(edit, tmp_path / "out" / "cut.mp4", 180, 320)
    i = media.info(str(out))
    assert (i.width, i.height, i.frames) == (180, 320, 90) and media.has_audio(str(out))
    assert [_colour(str(out), t) for t in (0.5, 1.5, 2.2, 2.5, 2.95)] == ["red", "blue", "red", "green", "red"]
    c = export.check(out, 3.0, 180, 320, sheet=tmp_path / "sheet.jpg")
    assert c.ok, c.text()
    assert abs(c.facts["lufs"] + 14) < 1.5 and c.facts["peak"] <= -1.0
    assert (tmp_path / "sheet.jpg").stat().st_size > 0 and "ready to post" in c.text()


def test_peaks_stay_under_the_ceiling_on_punchy_sound(tmp_path):
    # Drum-like sound: short loud hits over a quiet bed. Raising it to posting loudness pushes the hits
    # into the limiter, and the true peak after encoding must still come out under -1 dB.
    src = tmp_path / "hits.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=180x320:r=30:d=4", "-f", "lavfi",
               "-i", "aevalsrc='0.9*sin(2*PI*90*t)*exp(-20*mod(t,0.4))+0.02*sin(2*PI*440*t)':s=48000:d=4",
               "-shortest", "-pix_fmt", "yuv420p", str(src)])
    out = export.render(EditList.from_clip(str(src), 120, 30.0), tmp_path / "hits-out.mp4", 180, 320)
    c = export.check(out, 4.0, 180, 320)
    assert c.facts["peak"] <= -1.0, c.text()
    assert not any("peaks reach" in p for p in c.problems)


def test_fit_keeps_the_whole_picture(clips, tmp_path):
    pytest.importorskip("numpy")
    edit = EditList(30.0, (Segment(clips["red"], 0, 15),))
    out = export.render(edit, tmp_path / "fit.mp4", 180, 320, fit="fit")
    frame = media.read_frame(str(out), 0.2)
    assert frame[10].mean() < 40 and frame[160, :, 0].mean() > 150      # bars above, picture in the middle
    with pytest.raises(EditError, match="fit is"):
        export.render(edit, tmp_path / "x.mp4", fit="stretch")
    with pytest.raises(EditError, match="cannot find"):
        export.render(EditList(30.0, (Segment("/nope.mov", 0, 15),)), tmp_path / "x.mp4")


def test_check_names_what_is_wrong(clips, tmp_path):
    d = clips["dir"]
    black = _clip(d / "black.mp4", "black", seconds=1, size="180x320")
    bad = d / "bad.mp4"
    media.run(["ffmpeg", "-v", "error", "-y", "-i", black, "-i", clips["green"], "-filter_complex",
               "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", str(bad)])
    c = export.check(bad, expect_seconds=10, width=180, height=320)
    text = c.text()
    assert not c.ok
    assert "opens on black" in text and "too quiet" in text and "but the edit is 10.00s" in text
    assert "thing(s) to fix" in text
    wide = export.check(clips["blue"])
    assert any("no sound" in p for p in wide.problems) and any("320x180" in p for p in wide.problems)


def test_export_commands(clips, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["new", "p", "--source", clips["red"]])
    main(["cut", "1", "2"])
    main(["export", "--size", "180x320"])
    out = capsys.readouterr().out
    assert "exported" in out and "ready to post" in out
    assert (tmp_path / "exports" / "p-v2.mp4").exists() and (tmp_path / "exports" / "p-v2.frames.jpg").exists()
    with pytest.raises(SystemExit):
        main(["export-check", clips["blue"], "--no-sheet"])
    assert "no sound" in capsys.readouterr().out


def _tone(wav, t0, t1):
    """The loudest pitch (Hz) between two seconds of a wav."""
    import wave

    import numpy as np
    with wave.open(str(wav)) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        w.setpos(int(t0 * rate))
        x = np.frombuffer(w.readframes(int((t1 - t0) * rate)), dtype=np.int16).reshape(-1, ch)[:, 0].astype(float)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return float(np.fft.rfftfreq(len(x), 1 / rate)[int(spec.argmax())])


def test_j_and_l_cuts_move_the_sound_not_the_picture(tmp_path):
    pytest.importorskip("numpy")
    low = _clip(tmp_path / "low.mp4", "red", tone=300, volume=0.2)
    high = _clip(tmp_path / "high.mp4", "blue", tone=900, volume=0.2)
    straight = EditList(30.0, (Segment(low, 0, 45), Segment(high, 30, 75)))      # cut at 1.5s
    assert straight.audio_ranges() == [(low, 0, 45), (high, 30, 75)] and not straight.has_split_edits
    j = straight.split_edit(44, -12)                                              # sound changes 0.4s early
    assert j.audio_ranges() == [(low, 0, 33), (high, 18, 75)] and j.duration == 90
    wav = export.voice(j, tmp_path / "j.wav")
    assert abs(_tone(wav, 0.5, 1.0) - 300) < 20 and abs(_tone(wav, 1.2, 1.45) - 900) < 20
    l_cut = straight.split_edit(45, 12)
    wav = export.voice(l_cut, tmp_path / "l.wav")
    assert abs(_tone(wav, 1.55, 1.85) - 300) < 20 and abs(_tone(wav, 2.0, 2.5) - 900) < 20
    out = export.render(j, tmp_path / "j.mp4", 320, 180)
    assert [_colour(str(out), t) for t in (1.3, 1.7)] == ["red", "blue"]          # the picture still cuts at 1.5s
    media.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vn", "-ac", "1", "-ar", "48000", str(tmp_path / "o.wav")])
    assert abs(_tone(tmp_path / "o.wav", 1.2, 1.45) - 900) < 20
    assert j.split_edit(45, 0) == straight
    with pytest.raises(EditError):
        straight.split_edit(45, -50)                                              # more than the pieces allow
    with pytest.raises(EditError):
        EditList(30.0, (Segment(low, 0, 45), Segment(high, 5, 60))).split_edit(45, -12)   # nothing to lead in with
    with pytest.raises(EditError):
        straight.split_edit(10, -5)                                               # no cut near there
    # edits afterwards keep it sane: the first piece never has a shift, and a shift never outgrows its neighbours
    assert j.remove_range(0, 45).audio_shifts() == [0, 0]
    assert j.remove_range(5, 45).audio_shifts() == [0, -4, 0]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_voice_chain_takes_out_rumble_and_evens_out_loud_and_soft_words(tmp_path):
    import numpy as np
    from stylebrain import export as ex
    src = tmp_path / "v.wav"
    # 50 Hz hum under a 1 kHz "voice" at speech level for a second, then 20 dB softer (sine peaks at 1/8 full scale)
    ex.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
            "sine=f=50:d=2,volume=1.0[h];sine=f=1000:d=2,volume='if(lt(t,1),3,0.3)':eval=frame[v];"
            "[h][v]amix=inputs=2:normalize=0", "-ar", "48000", "-ac", "1", str(src)])
    out = ex.clean_voice(src, tmp_path / "c.wav")

    def read(p):
        raw = ex.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "s16le", "-ac", "1", "-ar", "48000", "-"]).stdout
        return np.frombuffer(raw, np.int16).astype(float)

    def band(x, f):
        spec = np.abs(np.fft.rfft(x)); freqs = np.fft.rfftfreq(len(x), 1 / 48000)
        return spec[(freqs > f - 5) & (freqs < f + 5)].sum()

    a, b = read(src), read(out)
    soft = slice(54000, 90000)        # the soft second, where the compressor barely acts
    assert band(b[soft], 50) / band(b[soft], 1000) < 0.2 * band(a[soft], 50) / band(a[soft], 1000)  # rumble well down
    def gap(x):                       # dB between the loud and the soft second, at the voice's pitch
        return 20 * np.log10(band(x[6000:42000], 1000) / band(x[54000:90000], 1000))
    gap_before, gap_after = gap(a), gap(b)
    assert gap_after < gap_before - 3                                           # loud and soft sit closer together


def _talk(path, bed):
    # "words": a 220 Hz tone on 0.25 s, off 0.1 s; under it pink noise at `bed` amplitude (0 for none)
    voice = "sine=f=220:d=4,volume=2.5,volume='if(lt(mod(t,0.35),0.25),1,0)':eval=frame"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=180x320:r=30:d=4", "-f", "lavfi", "-i", voice]
    if bed:
        cmd += ["-f", "lavfi", "-i", f"anoisesrc=c=pink:a={bed}:d=4", "-filter_complex",
                "[1][2]amix=inputs=2:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    media.run(cmd + ["-pix_fmt", "yuv420p", "-shortest", str(path)])
    return path


def test_voice_gap_reads_how_far_the_music_sits_under_the_words(tmp_path):
    quiet = export.voice_gap(_talk(tmp_path / "quiet.mp4", 0.02))   # bed about -48 dB, words about -13
    busy = export.voice_gap(_talk(tmp_path / "busy.mp4", 0.8))      # bed about -16 dB, nearly as loud as the words
    assert quiet["gap_db"] > 25 and abs(quiet["floor_db"] + 48) < 4
    assert busy["gap_db"] < export.GAP_MIN
    c = export.check(tmp_path / "busy.mp4", width=180, height=320, talking=True)
    assert c.facts["gap_db"] == busy["gap_db"] and any("music may cover words" in n for n in c.notes)
    assert not any("cover words" in n for n in export.check(tmp_path / "busy.mp4", width=180, height=320).notes)

import json
import shutil

import pytest

np = pytest.importorskip("numpy")
pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")

from stylebrain import fastio, media  # noqa: E402

W, H, FPS = 64, 48, 30.0


def frame_at(path, i, pix="rgba", ch=4):
    raw = media.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select=eq(n\\,{i})", "-frames:v", "1",
                     "-f", "rawvideo", "-pix_fmt", pix, "-"]).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, ch)


def colour(i):
    f = np.zeros((H, W, 4), np.uint8)
    f[..., 0] = (i * 7) % 256
    f[..., 1] = 200
    f[..., 2] = 40
    f[..., 3] = 255
    f[:, : W // 2, 3] = 128          # left half half-transparent
    return f


def test_parallel_chunks_join_in_order_with_alpha_and_true_colours(tmp_path):
    out = tmp_path / "a.mov"
    r = fastio.render_frames(colour, 25, out, FPS, W, H, chunk=4, workers=4, quiet=True)
    assert r == {**r, "chunks": 7, "rendered": 7, "reused": 0}
    i = media.info(out)
    assert (i.frames, i.width, i.height, i.has_alpha) == (25, W, H, True)
    for n in (0, 5, 24):
        f = frame_at(out, n).astype(int)
        assert abs(f[10, 50, 0] - (n * 7) % 256) <= 3 and abs(f[10, 50, 1] - 200) <= 3 and abs(f[10, 50, 2] - 40) <= 3
        assert f[10, 50, 3] >= 250 and abs(f[10, 5, 3] - 128) <= 3
    assert not (tmp_path / ".chunks-a").exists()        # no key: nothing kept


def test_unchanged_chunks_are_reused(tmp_path):
    out = tmp_path / "b.mov"
    cues = {"x": 1}
    key = lambda i0, i1: [cues["x"] if i0 <= 10 < i1 else 0]   # noqa: E731
    calls = []

    def frame(i):
        calls.append(i)
        return colour(i + (cues["x"] if 8 <= i < 12 else 0))

    fastio.render_frames(frame, 20, out, FPS, W, H, chunk=4, workers=1, key=key, quiet=True)
    assert len(calls) == 20
    calls.clear()
    r = fastio.render_frames(frame, 20, out, FPS, W, H, chunk=4, workers=1, key=key, quiet=True)
    assert (r["rendered"], r["reused"], calls) == (0, 5, [])
    cues["x"] = 9                                         # one cue changed: only its chunk renders again
    r = fastio.render_frames(frame, 20, out, FPS, W, H, chunk=4, workers=1, key=key, quiet=True)
    assert (r["rendered"], calls) == (1, [8, 9, 10, 11])
    assert media.info(out).frames == 20
    assert abs(int(frame_at(out, 9)[0, 40, 0]) - (18 * 7) % 256) <= 3
    assert len([p for p in (tmp_path / ".chunks-b").iterdir() if p.suffix == ".mov"]) == 5   # old chunk removed


def test_opaque_h264_and_setup_context(tmp_path):
    import contextlib

    opened = []

    @contextlib.contextmanager
    def setup():
        opened.append(1)
        yield 100

    def frame(i, base):
        return np.full((H, W, 3), base, np.uint8)

    out = tmp_path / "c.mp4"
    fastio.render_frames(frame, 12, out, FPS, W, H, pix="rgb24", codec=fastio.video_codec(), chunk=6, workers=1,
                         setup=setup, quiet=True)
    assert media.info(out).frames == 12 and len(opened) == 2
    assert abs(int(frame_at(out, 3, "rgb24", 3)[5, 5, 0]) - 100) <= 4


def test_draft_size_and_seek_input(monkeypatch):
    monkeypatch.delenv("STYLEBRAIN_DRAFT", raising=False)
    assert fastio.size(1080, 1920) == (1080, 1920)
    monkeypatch.setenv("STYLEBRAIN_DRAFT", "1")
    assert fastio.draft() and fastio.size(1080, 1920) == (540, 960)
    assert fastio.seek_input("a.mp4", 10.5, 14.06) == ["-ss", "10.5000", "-t", "3.5600", "-i", "a.mp4"]


def test_mezzanine_is_made_once(tmp_path):
    src = tmp_path / "cam.mp4"
    media.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=1", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", str(src)])
    m = fastio.mezzanine(src, tmp_path / "mz", width=160)
    i = media.info(m)
    assert (i.width, i.height, i.frames) == (160, 120, 25)
    t = m.stat().st_mtime_ns
    assert fastio.mezzanine(src, tmp_path / "mz", width=160) == m and m.stat().st_mtime_ns == t


def test_timed_logs_steps_slowest_first(tmp_path):
    log = tmp_path / "timings.jsonl"
    with fastio.timed("quick", log):
        pass
    with fastio.timed("slow", log):
        __import__("time").sleep(0.05)
    steps = [e["step"] for e in fastio.timings(log)]
    assert steps == ["slow", "quick"]
    assert json.loads(log.read_text().splitlines()[0])["step"] == "quick"


def test_workers_fit_the_memory_budget(monkeypatch):
    monkeypatch.setenv("STYLEBRAIN_MEM_GB", "4")
    assert fastio.safe_workers(16, per_worker=fastio.GB) <= 4
    monkeypatch.setenv("STYLEBRAIN_MAX_WORKERS", "2")
    assert fastio.safe_workers(16, per_worker=1) == 2
    assert fastio.tree_rss() > 0 and 0 < fastio.total_ram()


def test_watchdog_stops_a_render_that_outgrows_its_limit(tmp_path):
    hog = []

    def frame(i):
        hog.append(np.ones(64 << 20, np.uint8))          # 64 MB more every frame, kept
        return colour(i)

    with pytest.raises(fastio.EditError, match="protect the Mac"):
        fastio.render_frames(frame, 400, tmp_path / "hog.mov", FPS, W, H, chunk=400, workers=1, quiet=True,
                             mem_limit=fastio.tree_rss() + 512 * (1 << 20))
    assert len(hog) < 60                                   # stopped well before 400 frames (25 GB)
    hog.clear()
    assert not list(tmp_path.glob("*.mov")) and not list((tmp_path / ".chunks-hog").glob("*.part*"))


def test_watchdog_kills_forked_workers(tmp_path):
    def frame(i):
        frame.keep = getattr(frame, "keep", []) + [np.ones(64 << 20, np.uint8)]
        return colour(i)

    with pytest.raises(fastio.EditError, match="protect the Mac"):
        fastio.render_frames(frame, 400, tmp_path / "hog2.mov", FPS, W, H, chunk=200, workers=2, quiet=True,
                             mem_per_worker=1, mem_limit=fastio.tree_rss() + 1024 * (1 << 20))

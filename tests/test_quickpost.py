import json
import os
import subprocess
from pathlib import Path

import pytest

from stylebrain import publish, quickpost as qp
from stylebrain.cli import main
from test_publish import FakeApps


@pytest.fixture
def apps(monkeypatch):
    fake = FakeApps()
    monkeypatch.setattr(publish, "http", fake)
    monkeypatch.setattr(publish, "sleep", lambda s: None)
    return fake


def _video(path, w=1080, h=1920, d=1):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s={w}x{h}:r=30:d={d}",
                    "-pix_fmt", "yuv420p", str(path)], check=True)


def _connect(base):
    for name, acct in {"youtube": {"client_id": "c", "client_secret": "s", "refresh_token": "r"},
                       "instagram": {"ig_user_id": "17", "access_token": "page-token", "username": "me", "page_id": "99"},
                       "tiktok": {"client_key": "k", "client_secret": "s", "refresh_token": "r",
                                  "access_token": "t-access", "expires": 9e12}}.items():
        publish.save_account(name, acct, base)


CAPTION = "Squat 595 felt like a warmup\nHere is the one cue that did it.\n\n#powerlifting #squat #gym #strength #fitness #lifting #pr"


def test_each_app_gets_its_own_version():
    vs = qp.versions("/nope.mp4", CAPTION)
    ig = vs["instagram"].text["caption"]
    assert ig.count("#") == 5 and ig.startswith("Squat 595")
    assert vs["tiktok"].text["caption"].count("#") == 7
    yt = vs["youtube-shorts"].text
    assert yt["title"] == "Squat 595 felt like a warmup" and "pr" in yt["tags"]
    assert any("private" in n for n in vs["tiktok"].notes)
    assert any("cannot find the video" in p for p in vs["instagram"].problems)


def test_check_then_post_everywhere_once(tmp_path, apps):
    vid = tmp_path / "595 squat final.mp4"
    _video(vid)
    _connect(tmp_path)
    folder = qp.prepare(vid, CAPTION, base=tmp_path)
    st = qp.status(folder, tmp_path)
    assert {p: x["state"] for p, x in st.items()} == {p: "ready" for p in publish.SHORT_FORM}
    assert not apps.calls                      # checking sends nothing
    r = qp.post(folder, base=tmp_path, log=lambda *a: None)
    assert all("url" in r["results"][p] for p in publish.SHORT_FORM)
    assert qp.load(folder)["posted"]["instagram"]["url"] == "https://www.instagram.com/reel/XYZ/"
    n = len(apps.calls)
    again = qp.post(folder, base=tmp_path, log=lambda *a: None)    # a second press posts nothing
    assert len(apps.calls) == n and all(x.get("skipped") for x in again["results"].values())
    assert qp.folder_for(vid, tmp_path) == folder and qp.prepare(vid, CAPTION + " ", base=tmp_path) == folder
    assert qp.load(folder)["posted"]                                   # checking again keeps the record


def test_problems_and_unconnected_apps_block_only_themselves(tmp_path, apps):
    vid = tmp_path / "wide.mp4"
    _video(vid, 1920, 1080)
    folder = qp.prepare(vid, "Bench day [weight]", platforms=["instagram"], base=tmp_path)
    assert qp.status(folder, tmp_path)["instagram"]["state"] == "needs fixes"
    vid2 = tmp_path / "ok.mp4"
    _video(vid2)
    f2 = qp.prepare(vid2, "Bench day", base=tmp_path)
    assert {x["state"] for x in qp.status(f2, tmp_path).values()} == {"not connected"}
    r = qp.post(f2, base=tmp_path, log=lambda *a: None)
    assert not apps.calls and all("not connected" in x["error"] for x in r["results"].values())


def test_guards(tmp_path):
    with pytest.raises(publish.PublishError, match="cannot find"):
        qp.prepare(tmp_path / "missing.mp4", "x", base=tmp_path)
    vid = tmp_path / "v.mp4"
    _video(vid)
    with pytest.raises(publish.PublishError, match="caption"):
        qp.prepare(vid, "  ", base=tmp_path)
    form = {"step": "q-post", "folder": str(tmp_path)}
    with pytest.raises(publish.PublishError, match="not one this page"):
        qp.handle(lambda k: form.get(k, ""), tmp_path)


def test_recent_videos_finds_exports(tmp_path):
    exp = tmp_path / "home" / "Desktop" / "AI Editor" / "my-reels" / "squat" / "export"
    exp.mkdir(parents=True)
    a, b = exp / "a.mp4", exp / "b.mov"
    a.write_bytes(b"0" * 200_000)
    b.write_bytes(b"0" * 200_000)
    os.utime(a, (1, 1))
    (exp / "tiny.mp4").write_bytes(b"0")
    got = qp.recent_videos(tmp_path / "home", volumes=tmp_path / "none")
    assert [Path(v["path"]).name for v in got] == ["b.mov", "a.mp4"]


def test_dashboard_post_any_video(tmp_path, apps, monkeypatch):
    from stylebrain import dashboard
    monkeypatch.setattr(qp, "recent_videos", lambda *a, **k: [{"path": "/x/old.mp4", "name": "old.mp4", "mtime": 0, "mb": 1}])
    vid = tmp_path / "clip.mp4"
    _video(vid)
    _connect(tmp_path)
    code, page = dashboard.respond(tmp_path, "GET", "/upload")
    assert code == 200 and "Post any video" in page and "old.mp4" in page
    tok = dashboard.TOKEN
    code, page = dashboard.respond(tmp_path, "POST", "/upload", {"token": [tok], "step": ["q-check"], "video_path": [str(vid)],
                                                                "caption": ["One cue <b>\n#squat"], "to_instagram": ["1"]})
    assert code == 200 and "Post now to Instagram" in page and "&lt;b&gt;" in page and not apps.calls
    folder = str(qp.folder_for(vid, tmp_path))
    code, page = dashboard.respond(tmp_path, "POST", "/upload", {"token": ["wrong"], "step": ["q-post"], "folder": [folder]})
    assert code == 403 and not apps.calls
    code, page = dashboard.respond(tmp_path, "POST", "/upload", {"token": [tok], "step": ["q-post"], "folder": [folder]})
    assert "instagram: posted" in page and len(apps.hits("/media_publish")) == 1


def test_cli_checks_only_unless_post(tmp_path, apps, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    vid = tmp_path / "clip.mp4"
    _video(vid)
    _connect(tmp_path)
    main(["post-video", str(vid), "--caption", "One cue #squat"])
    assert "nothing sent" in capsys.readouterr().out and not apps.calls
    main(["post-video", str(vid), "--caption", "One cue #squat", "--post"])
    assert "instagram: posted" in capsys.readouterr().out

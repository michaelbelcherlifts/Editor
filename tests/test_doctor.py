from stylebrain import doctor


def test_doctor_reports_every_check(tmp_path, monkeypatch):
    monkeypatch.setattr(doctor, "_run", lambda cmd, cwd=None: (1, "no"))
    (tmp_path / "Editor").mkdir()
    found = doctor.checks(tmp_path)
    names = " ".join(w for _, w, _ in found)
    assert "push to GitHub" in names and "garbage man" in names and "folder my-reels/" in names
    assert not dict((w, ok) for ok, w, _ in found)["the Mac can push to GitHub"]

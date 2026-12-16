import pytest


@pytest.fixture(autouse=True)
def _no_resolve_health(monkeypatch, tmp_path_factory):
    """Resolve is a stand-in in tests, so the health check (a child process asking the real one) is skipped,
    and so is the one-edit lock; the lock file and saved markers go to a scratch folder, never the real home."""
    monkeypatch.setenv("STYLEBRAIN_NO_HEALTH", "1")
    monkeypatch.setenv("STYLEBRAIN_NO_LOCK", "1")
    monkeypatch.setenv("STYLEBRAIN_HOME", str(tmp_path_factory.mktemp("stylebrain-home")))

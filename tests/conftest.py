import pytest


@pytest.fixture(autouse=True)
def _no_resolve_health(monkeypatch):
    """Resolve is a stand-in in tests, so the health check (a child process asking the real one) is skipped."""
    monkeypatch.setenv("STYLEBRAIN_NO_HEALTH", "1")

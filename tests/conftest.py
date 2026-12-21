import pytest


@pytest.fixture(autouse=True)
def _disable_demo_data(monkeypatch):
    monkeypatch.delenv("TRINITY_DEMO_DATA", raising=False)

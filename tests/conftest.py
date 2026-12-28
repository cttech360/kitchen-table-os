"""Every test gets its own notes and settings in a temporary folder, a fixed clock, and no network."""
import datetime as dt
import os
import tempfile

os.environ.update(KT_DATA=tempfile.mkdtemp(), KT_VAULT=tempfile.mkdtemp())
for _k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ.pop(_k, None)
import pytest  # noqa: E402

from kitchen import ai, brain, chatgpt, config, push, reminders, vault  # noqa: E402

NOW = dt.datetime(2030, 1, 30, 9, 0)            # a Wednesday


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    v = (tmp_path / "Vault with spaces é").resolve()
    monkeypatch.setattr(config, "VAULT", v)
    for m, n, f in ((config, "FILE", "settings.json"), (chatgpt, "FILE", "chatgpt.json"), (reminders, "FILE", "reminders.json"), (brain, "FILE", "talk.json"), (push, "SUBS", "subs.json"), (push, "KEY", "push.pem")):
        monkeypatch.setattr(m, n, tmp_path / "data" / f)
    monkeypatch.setattr(config, "now", lambda: NOW)
    monkeypatch.setitem(brain._talk, "turns", None)
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(chatgpt, "problem", "")
    ai._clients.clear()
    ai._lists.clear()
    config._now["at"] = None
    vault.create()
    return v


@pytest.fixture
def web():
    from fastapi.testclient import TestClient

    from kitchen.server import app

    with TestClient(app, base_url="http://localhost:7940") as c:
        yield c

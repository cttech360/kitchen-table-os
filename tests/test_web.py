import pytest
from starlette.websockets import WebSocketDisconnect

from kitchen import config, server, vault, voice


def test_home_and_changes(web):
    assert web.get("/").status_code == 200 and web.get("/healthz").json() == {"ok": True}
    c = web.post("/api/todo", json={"text": "Call the bank", "due": "2030-01-29"}).json()
    assert web.get("/api/home").json()["week"][0]["text"] == "Call the bank"
    assert web.post("/api/undo", json={"text": c["undo"]}).status_code == 200 and web.get("/api/home").json()["week"] == []
    assert web.post("/api/undo", json={"text": c["undo"]}).status_code == 409
    assert web.post("/api/capture", json={"text": "An idea"}).json()["undo"] and web.get("/api/home").json()["log"]["notes"] == ["09:00 An idea"]
    assert web.get("/api/day").json() == {"calendar": {"on": False, "error": "", "days": []}, "weather": {"on": False}}


def test_other_websites_are_kept_out(web):
    assert web.get("/api/notes", headers={"host": "evil.example"}).status_code == 403                  # a name that was pointed at this computer
    for h in ({"origin": "https://evil.example"}, {"origin": "null"}, {"sec-fetch-site": "cross-site"}):
        assert web.post("/api/capture", json={"text": "x"}, headers=h).status_code == 403
    for h in ({"origin": "https://evil.example"}, {"host": "evil.example"}):
        with pytest.raises(WebSocketDisconnect), web.websocket_connect("/ws", headers={"host": "localhost:7940", **h}):
            pass


def test_tailscale(web, monkeypatch):
    ts = {"host": "box.tail1234.ts.net", "x-forwarded-for": "100.64.0.1"}
    assert web.get("/api/home", headers=ts).status_code == 200
    monkeypatch.setattr(server, "USERS", {"me@example.com"})
    assert web.get("/api/home").status_code == 200 and web.get("/api/home", headers=ts).status_code == 403
    assert web.get("/api/home", headers={**ts, "host": "localhost:7940"}).status_code == 403
    assert web.get("/api/home", headers={**ts, "tailscale-user-login": "Me@example.com"}).status_code == 200


def test_who_gets_in_is_a_setting(web):
    me, other = ({"host": "box.tail1234.ts.net", "x-forwarded-for": "100.64.0.1", "tailscale-user-login": f"{n}@example.com"} for n in ("me", "other"))
    mine = {"host": "table.example.com", "x-forwarded-for": "100.64.0.1"}
    assert web.get("/api/home", headers=mine).status_code == 403
    put = lambda b, h=None: web.put("/api/settings", json=b, headers=h or {})  # noqa: E731
    assert put({"hosts": ["Table.example.com"]}).json()["hosts"] == ["table.example.com"]
    assert web.get("/api/home", headers=mine).status_code == 200 and web.get("/api/home", headers={"host": "table.example.com.evil.example"}).status_code == 403
    assert put({"hosts": []}, mine).status_code == 400                                     # would shut out the one who asks
    assert put({"allowed": ["other@example.com"]}, me).status_code == 400
    assert put({"allowed": ["Me@example.com"]}, me).json()["allowed"] == ["me@example.com"]
    assert web.get("/api/home", headers=me).status_code == 200 and web.get("/api/home", headers=other).status_code == 403
    assert web.get("/api/home", headers={**mine, "tailscale-user-login": "me@example.com"}).status_code == 403    # that name can be made up here
    assert web.get("/api/home").status_code == 200                                         # this computer itself
    for bad in ({"hosts": ["https://table.example.com"]}, {"hosts": ["100.64.0.1"]}, {"hosts": ["localhost"]}, {"allowed": ["me"]}, {"allowed": "me@example.com"}):
        assert put(bad).status_code == 400, bad


def test_secrets_stay_here(web):
    key, link = "sk-ant-" + "x" * 40, "https://calendar.example/private-abc/basic.ics"
    assert web.post("/api/key", json={"ai": "claude", "text": "hello"}).status_code == 400 and web.post("/api/key", json={"ai": "claude", "text": key}).json() == {"ready": True}
    assert config.key("claude") == key and web.post("/api/key", json={"ai": "openai", "text": key}).status_code == 400
    assert web.post("/api/key", json={"ai": "../x", "text": key}).status_code == 400
    web.put("/api/settings", json={"calendars": [link.replace("https", "webcal")]})
    s = web.get("/api/settings").text
    assert key not in s and "private-abc" not in s and config.get()["calendars"] == [link]
    assert vault.root() not in config.key_file("claude").parents


def test_settings(web):
    s = web.put("/api/settings", json={"character": "sterling"}).json()
    assert (s["name"], s["voice"], s["look"]) == ("Sterling", "sterling", "rings")
    assert web.put("/api/settings", json={"weather_at": "38.89511, -77.03637", "timezone": "America/New_York"}).json()["weather_at"] == "38.90,-77.04"
    for bad in ({"name": "<b>"}, {"ai": "x"}, {"models": {"claude": "x"}}, {"models": {"x": "y"}}, {"local_url": "file:///etc"}, {"local_url": "http://a@b/v1"}, {"timezone": "Mars/Base"}, {"calendars": ["file:///etc/passwd"]}, {"other": 1}, {"speed": "fast"}):
        assert web.put("/api/settings", json=bad).status_code == 400, bad
    assert web.get("/manifest.webmanifest").json()["name"] == "Sterling"


def test_editing_a_note_that_changed(web):
    n = web.get("/api/note", params={"path": "os/priorities.md"}).json()
    vault.write("os/priorities.md", "changed elsewhere")
    assert web.post("/api/note", json={"path": n["path"], "text": "mine", "was": n["text"]}).status_code == 409
    assert web.post("/api/note", json={"path": n["path"], "text": "mine", "was": "changed elsewhere"}).status_code == 200 and vault.read(n["path"]) == "mine"
    assert web.get("/api/note", params={"path": "../x.md"}).status_code == 400 and web.get("/api/note", params={"path": "nope.md"}).status_code == 404


def test_talking_without_a_key(web):
    with web.websocket_connect("/ws", headers={"host": "localhost:7940", "origin": "http://localhost:7940"}) as ws:
        assert ws.receive_json()["type"] == "hello"
        ws.send_json({"type": "text", "text": "hello"})
        got = [ws.receive_json() for _ in range(3)]
        assert [g["type"] for g in got] == ["you", "state", "done"] and "API key" in got[2]["error"]


def test_silence_is_explained(web, monkeypatch):
    """Voice is on but still starting, or broken: the answer says so, and open pages hear it when voice is ready."""
    monkeypatch.setattr(voice, "start", lambda: None)
    monkeypatch.setattr(voice, "state", {"state": "loading", "detail": "Downloading the voice, 40%"})
    config.save({"voice_on": True})
    with web.websocket_connect("/ws", headers={"host": "localhost:7940", "origin": "http://localhost:7940"}) as ws:
        assert ws.receive_json()["style"]["voice"] == "loading"
        ws.send_json({"type": "text", "text": "hello"})
        got = [ws.receive_json() for _ in range(4)]
        assert [g["type"] for g in got] == ["you", "quiet", "state", "done"] and "40%" in got[1]["text"]
        voice.state.update(state="ready", detail="Voice is on.")
        for tell in list(voice.changed):
            tell()
        m = ws.receive_json()
        assert m["type"] == "style" and m["voice"] == "ready"


def test_sentences_and_speech():
    assert server.sentences("This is the first sentence. And th") == (["This is the first sentence."], "And th")
    assert server.sentences("Yes. That is done", True) == (["Yes. That is done"], "")
    vault.write("knowledge/assistant/pronunciation.md", "- Siobhan: shi-vawn\n")
    assert voice.speakable("**Two to-dos** for Siobhan: 50% [here](x.md)") == "Two too-dooz for shi-vawn: 50 percent here"
    assert voice.speakable("One to-do to do") == "One too-doo to do"


def test_every_package_it_uses_is_in_pyproject():
    """The test tools bring packages of their own, which can hide one that is missing in the container."""
    import ast
    import re
    import sys
    import tomllib

    p = tomllib.loads((config.HERE / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    named = {re.match(r"[\w-]+", d)[0].lower() for d in p["dependencies"] + p["optional-dependencies"]["voice"]}
    used = set()
    for f in (config.HERE / "kitchen").glob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            used |= {a.name.split(".")[0] for a in n.names} if isinstance(n, ast.Import) else {n.module.split(".")[0]} if isinstance(n, ast.ImportFrom) and not n.level else set()
    same = {"jwt": "pyjwt", "py_vapid": "pywebpush", "cryptography": "pyjwt", "starlette": "fastapi", "pydantic": "fastapi", "anyio": "fastapi"}
    missing = {same.get(u, u.replace("_", "-")) for u in used if u not in sys.stdlib_module_names} - named
    assert not missing


def test_voice_download_shows_how_far(tmp_path, monkeypatch):
    import hashlib

    src, seen = tmp_path / "from", []
    src.mkdir()
    (src / "a").write_bytes(b"x" * 600_000)
    (src / "b").write_bytes(b"y" * 400_000)
    want = {n: hashlib.sha256((src / n).read_bytes()).hexdigest() for n in "ab"}
    url = src.as_uri() + "/"
    monkeypatch.setattr(voice, "DIR", tmp_path / "models")
    monkeypatch.setattr(voice, "FILES", {"a": (url, 600_000, want["a"]), "in/b": (url, 400_000, want["b"])})

    class State(dict):
        def __setitem__(self, k, v):
            seen.append(v)
            super().__setitem__(k, v)
    monkeypatch.setattr(voice, "state", State())
    voice._download()
    assert seen[0].startswith("Downloading, 26%") and seen[-1].startswith("Downloading, 99%") and len(seen) == 5
    voice._download()
    assert len(seen) == 5                                              # all there: nothing is fetched twice
    (tmp_path / "models/a").unlink()
    (src / "a").write_bytes(b"z" * 600_000)
    with pytest.raises(RuntimeError):
        voice._download()
    assert not (tmp_path / "models/a").exists()

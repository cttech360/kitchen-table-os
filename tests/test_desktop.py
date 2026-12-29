"""Kitchen Table as an ordinary program: really started, in a folder of its own."""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import pytest

from kitchen import config, localai, vault

HERE = Path(__file__).resolve().parent.parent


@pytest.fixture
def program(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("KT_")}
    env.update(KT_DATA=str(tmp_path / "data é"), KT_NO_OPEN="1", HOME=str(tmp_path / "home"), USERPROFILE=str(tmp_path / "home"), XDG_CONFIG_HOME=str(tmp_path / "home/.config"), PYTHONUTF8="1")
    (tmp_path / "home").mkdir()

    def run(*a, wait=True, **kw):
        p = subprocess.Popen([sys.executable, "-m", "kitchen.desktop", *a], cwd=HERE, env=env, **kw)
        return p.wait(60) if wait else p
    run.data, run.home = Path(env["KT_DATA"]), tmp_path / "home"
    yield run
    run("stop")


def ask(port, path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=10) as a:
        return json.load(a)


def test_open_choose_a_folder_and_stop(program):
    assert program() == 0
    port = json.loads((program.data / "run.json").read_text())["port"]
    s = ask(port, "/api/settings")
    assert s["native"] and not s["vault"] and Path(s["folder"]) == (program.home / "Vault").resolve() and s["autostart"] in (True, False)
    assert program() == 0 and json.loads((program.data / "run.json").read_text())["port"] == port      # opening it twice keeps one running
    for bad in (str(program.home), "/" if os.name != "nt" else "C:\\", str(HERE / "kitchen")):
        with pytest.raises(urllib.error.HTTPError):
            ask(port, "/api/vault", {"folder": bad})
    ask(port, "/api/vault", {"folder": "My Notes é"})
    assert (program.home / "My Notes é/os/priorities.md").is_file()
    assert program("stop") == 0 and not (program.data / "run.json").exists()
    assert program() == 0
    again = json.loads((program.data / "run.json").read_text())["port"]
    s = ask(again, "/api/settings")
    assert again == port and s["vault"] and s["folder"].endswith("My Notes é")


@pytest.mark.skipif(sys.platform == "win32", reason="would change this user's registry")
def test_start_with_the_computer(program):
    program()
    port = json.loads((program.data / "run.json").read_text())["port"]
    assert ask(port, "/api/app", {"autostart": True}) == {"autostart": True}
    files = [f for f in program.home.rglob("*") if f.suffix in (".plist", ".desktop")]
    assert len(files) == 1 and "start_quietly.py" in files[0].read_text(encoding="utf-8")
    assert ask(port, "/api/app", {"autostart": False}) == {"autostart": False} and not files[0].exists()


def test_two_at_once(program):
    both = [program("serve", wait=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(2)]
    until = time.time() + 20
    while time.time() < until and sum(p.poll() is None for p in both) != 1:
        time.sleep(.2)
    assert sum(p.poll() is None for p in both) == 1
    assert program() == 0 and program("stop") == 0


def test_stop_also_counts_for_a_start_that_waits(program):
    program.data.mkdir(parents=True)
    (program.data / "stopped").write_text(str(time.time() + 60))
    assert program("serve") == 0 and not (program.data / "run.json").exists()


def test_stop_waits_until_it_is_gone(program):
    """The installer removes files right after this, and Windows refuses that while the program is still closing."""
    p = program("serve", wait=False)
    until = time.time() + 30
    while not (program.data / "run.json").exists() and time.time() < until:
        time.sleep(.02)                                           # it does not answer yet at this moment, and stopping has to work all the same
    assert program("stop") == 0
    assert p.wait(5) == 0


def test_stop_waits_for_the_tidying_up(monkeypatch, tmp_path):
    """It no longer answers, but still has its lock: not closed yet."""
    from kitchen import desktop

    answers = iter([7940])
    monkeypatch.setattr(desktop, "DATA", tmp_path)
    monkeypatch.setattr(desktop, "RUN", tmp_path / "run.json")
    monkeypatch.setattr(desktop, "running", lambda: next(answers, None))
    monkeypatch.setattr(desktop.urllib.request, "build_opener", mock.MagicMock())
    lock = desktop._lock()
    closing = threading.Timer(.5, lock.close)
    closing.start()
    desktop.stop()
    assert lock.closed


def test_in_docker_nothing_of_this(web):
    assert web.post("/api/app", json={"stop": True}).status_code == 400
    before = vault.root()
    web.post("/api/vault", json={"folder": "/tmp/elsewhere"})
    assert vault.root() == before
    with pytest.raises(ValueError):
        config.set_vault("/tmp/elsewhere")


@pytest.mark.parametrize("gb, model", [(4, None), (8, "qwen3:4b-instruct"), (16, "qwen3:4b-instruct"), (32, "granite4.1:8b")])
def test_a_model_that_fits(monkeypatch, gb, model):
    monkeypatch.setattr(localai, "memory_gb", lambda: gb)
    assert (localai.suggestion() or {}).get("model") == model


def test_memory_is_known():
    assert localai.memory_gb() > 0

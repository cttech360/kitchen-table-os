"""Kitchen Table as an ordinary program on Windows, macOS or Linux, without Docker.

    python -m kitchen.desktop            open it: start it if needed, then show the page (this is what the icon does)
    python -m kitchen.desktop serve      run it, without a window (this is what starts with the computer)
    python -m kitchen.desktop stop

The installer (install.sh, "Install Kitchen Table.cmd") puts everything in one folder, ROOT: app, env (Python), data. The notes are elsewhere.
"""
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
ROOT = APP.parent if (APP.parent / "env").is_dir() else APP          # not installed: tried out from the source folder
WIN, MAC = sys.platform == "win32", sys.platform == "darwin"
os.environ.setdefault("KT_DATA", str(ROOT / "data"))
DATA = Path(os.environ["KT_DATA"])
RUN, LOG, PORT = DATA / "run.json", DATA / "log.txt", DATA / "port"
FIRST_PORT = 7940
NAME = "Kitchen Table"
server = None                                    # set while this process is the running Kitchen Table


def running():
    """The port of the Kitchen Table that is running from this folder, or None."""
    try:
        r = json.loads(RUN.read_text(encoding="utf-8"))
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{r['port']}/healthz", timeout=15) as a:      # nobody there answers at once; a busy computer may need a while
            return r["port"] if json.load(a).get("id") == r["id"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _listen():
    """A socket on this computer only: last time's port if it is free, so that bookmarks and Tailscale keep working."""
    try:
        last = int(PORT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        last = FIRST_PORT
    for port in dict.fromkeys([last, *range(FIRST_PORT, FIRST_PORT + 30)]):
        s = socket.socket()
        if WIN:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return s, port
        except OSError:
            s.close()
    raise SystemExit("No free port found.")


def stopped():
    """Remember that the user pressed Stop, so that a second start still waiting for its turn does not take over."""
    (DATA / "stopped").write_text(str(time.time()), encoding="utf-8")


def _stopped_since(when):
    try:
        return float((DATA / "stopped").read_text(encoding="utf-8")) > when
    except (OSError, ValueError):
        return False


def _lock():
    """The lock of the running Kitchen Table, or None if another one has it."""
    DATA.mkdir(parents=True, exist_ok=True)
    f = (DATA / "lock").open("a+")
    try:
        if WIN:
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def _only_one():
    """Holds a lock for as long as this process lives. None if another Kitchen Table has it, also when both start at the same moment."""
    until = time.time() + 8                      # one that is just stopping lets go within seconds
    while time.time() < until:
        if f := _lock():
            return f
        if running():
            break
        time.sleep(.2)
    return None


def _busy():
    f = _lock()
    if f:
        f.close()
    return not f


def serve():
    global server
    began = time.time()
    lock = _only_one()
    if not lock or _stopped_since(began):
        return
    import uvicorn

    sock, port = _listen()
    me = secrets.token_hex(8)
    os.environ.update(KT_NATIVE="1", KT_INSTANCE=me)
    PORT.write_text(str(port), encoding="utf-8")
    server = uvicorn.Server(uvicorn.Config("kitchen.server:app", log_level="warning", server_header=False, ws_max_size=1 << 20, timeout_graceful_shutdown=3))
    # `python -m` calls this module __main__; the page's buttons look for it under its own name
    sys.modules["kitchen.desktop"] = sys.modules[__name__]
    RUN.write_text(json.dumps({"port": port, "id": me, "pid": os.getpid()}), encoding="utf-8")
    try:
        server.run(sockets=[sock])
    finally:
        try:
            if json.loads(RUN.read_text(encoding="utf-8"))["id"] == me:
                RUN.unlink()
        except (OSError, ValueError, KeyError):
            pass
        lock.close()


def _python():
    """The Python of this installation; on Windows the one that opens no black window."""
    w = Path(sys.executable).with_name("pythonw.exe")
    return str(w) if WIN and w.is_file() else sys.executable


def _start():
    DATA.mkdir(parents=True, exist_ok=True)
    if LOG.is_file() and LOG.stat().st_size > 1_000_000:
        LOG.replace(LOG.with_suffix(".old.txt"))
    with LOG.open("a", encoding="utf-8") as log:
        how = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {"start_new_session": True}
        subprocess.Popen([_python(), "-m", "kitchen.desktop", "serve"], cwd=APP, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}, **how)


def _say(text):
    if WIN:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, NAME, 0x30)
    elif MAC and not sys.stdout.isatty():
        subprocess.run(["osascript", "-e", f"display alert {json.dumps(NAME)} message {json.dumps(text)}"], check=False)
    else:
        print(text)


def open_page():
    port = running()
    if not port:
        _start()
        until = time.time() + 90                 # the first start can be slow while a virus scanner looks at everything
        while not (port := running()) and time.time() < until:
            time.sleep(.3)
    if not port:
        _say(f"{NAME} did not start. This file says why:\n{LOG}")
        raise SystemExit(1)
    if not os.environ.get("KT_NO_OPEN"):
        webbrowser.open(f"http://localhost:{port}")
    return port


def _gone(pid, seconds=20):
    """Windows: wait until that process has really ended. Until then nobody can remove its files."""
    import ctypes

    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    p = k.OpenProcess(0x00100000, False, pid)                           # only the right to wait for it
    if p:
        k.WaitForSingleObject(ctypes.c_void_p(p), seconds * 1000)
        k.CloseHandle(ctypes.c_void_p(p))


def stop():
    until = time.time() + 20
    while not (port := running()) and (DATA / "lock").is_file() and _busy() and time.time() < until:
        time.sleep(.2)                           # it is still starting, or already closing
    if port:
        try:
            pid = int(json.loads(RUN.read_text(encoding="utf-8")).get("pid") or 0)
        except (OSError, ValueError):
            pid = 0
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/app", b'{"stop": true}', {"Content-Type": "application/json"})
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5).close()
        until = time.time() + 15
        while (running() or _busy()) and time.time() < until:
            time.sleep(.05)                      # it stops answering first, tidies up, and lets go of the lock last
        if WIN and pid:
            _gone(pid)


# ---------- start with the computer: this user only, no administrator needed

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AGENT = Path.home() / "Library/LaunchAgents/io.github.kitchentableos.plist"
DESKTOP_FILE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart/kitchen-table.desktop"


def autostart():
    if WIN:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                return bool(winreg.QueryValueEx(k, NAME)[0])
        except OSError:
            return False
    return (AGENT if MAC else DESKTOP_FILE).is_file()


def set_autostart(on):
    if WIN:
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            if on:
                # Not in the app's folder at that moment, so the command names the file itself
                winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, f'"{_python()}" "{APP / "start_quietly.py"}"')
            elif autostart():
                winreg.DeleteValue(k, NAME)
        return
    f = AGENT if MAC else DESKTOP_FILE
    if not on:
        f.unlink(missing_ok=True)
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    if MAC:
        import plistlib

        f.write_bytes(plistlib.dumps({"Label": AGENT.stem, "ProgramArguments": [_python(), str(APP / "start_quietly.py")], "RunAtLoad": True, "AbandonProcessGroup": True}))
    else:
        q = lambda p: '"' + str(p).replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$").replace("%", "%%") + '"'  # noqa: E731
        f.write_text(f"[Desktop Entry]\nType=Application\nName={NAME}\nExec={q(_python())} {q(APP / 'start_quietly.py')}\nNoDisplay=true\n", encoding="utf-8")


if __name__ == "__main__":
    os.chdir(APP)
    what = sys.argv[1] if len(sys.argv) > 1 else "open"
    if what in ("open", "serve", "stop"):
        {"open": open_page, "serve": serve, "stop": stop}[what]()
    elif what == "quiet":
        running() or _start()
    elif what == "autostart":
        set_autostart(sys.argv[2:] != ["off"])
    else:
        raise SystemExit(__doc__)

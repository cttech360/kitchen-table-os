"""The web server: one page, a small JSON API, and a web socket for the conversation.

There is no password. Kitchen Table listens only on this computer, and Tailscale (see docs/tailscale.md) is what lets your other devices in.
What is checked here: the address in the request must be this computer or a Tailscale name (so a website can not reach Kitchen Table through your
browser) or one that the owner added, changes must come from Kitchen Table's own page, and the owner can limit which Tailscale users get in.
"""
import asyncio
import contextlib
import datetime as dt
import json
import os
import re
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, ai, brain, calendars, chatgpt, config, localai, push, reminders, search, todos, vault, voice, weather

STATIC = Path(__file__).parent / "static"
HOSTS = {"localhost", "127.0.0.1", "[::1]"} | {h.strip().lower() for h in os.environ.get("KT_HOSTS", "").split(",") if h.strip()}
USERS = {u.strip().lower() for u in os.environ.get("KT_ALLOWED_USERS", "").split(",") if u.strip()}
MAX_AUDIO = 60 * 32000
CSP = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
PAGES = set()                    # open web sockets


def refused(headers, changing, settings=None):
    """Why this request may not come in, or None."""
    settings = settings or config.get()
    own, users = {h.lower() for h in settings["hosts"]}, USERS | set(settings["allowed"])
    host = headers.get("host", "").lower()
    name = re.sub(r":\d+$", "", host)
    if name not in HOSTS | own and not name.endswith(".ts.net"):
        return "Kitchen Table does not answer to this address. If it is your own, add it on this computer: Settings, Phone and other devices."
    origin = headers.get("origin")
    if changing and origin and origin.split("://", 1)[-1].lower() != host:
        return "This request came from another website."
    if changing and headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return "This request came from another website."
    if users and (name.endswith(".ts.net") or "x-forwarded-for" in headers):
        # `tailscale serve` adds this header itself and removes one that a visitor sends. Behind another web server anybody could make it up
        if not name.endswith(".ts.net"):
            return "Kitchen Table only lets in certain Tailscale users, and can not tell who you are at this address. Use the address that ends in ts.net."
        if headers.get("tailscale-user-login", "").lower() not in users:
            return "This Tailscale user is not on the list of Kitchen Table's owner."
    return None


async def _tick():
    while True:
        try:
            await asyncio.get_running_loop().run_in_executor(None, reminders.run_due)
        except Exception as e:  # noqa: BLE001
            print(f"reminders: {type(e).__name__}: {e}", flush=True)
        await asyncio.sleep(10)


@contextlib.asynccontextmanager
async def _life(_app):
    loop = asyncio.get_running_loop()
    tell = lambda c: loop.call_soon_threadsafe(lambda: _soon(everyone({"type": "due", "card": c})))  # noqa: E731
    reminders.heard.append(tell)
    sound = lambda: loop.call_soon_threadsafe(lambda: _soon(everyone({"type": "style", **_style()})))  # noqa: E731
    voice.changed.append(sound)
    voice.start()
    task = asyncio.create_task(_tick())
    yield
    task.cancel()
    reminders.heard.remove(tell)
    voice.changed.remove(sound)


app = FastAPI(title="Kitchen Table", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_life)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path != "/healthz" and (why := refused(request.headers, request.method not in ("GET", "HEAD"))):
        return JSONResponse({"detail": why}, 403)
    r = await call_next(request)
    r.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})
    r.headers.setdefault("Cache-Control", "no-cache")
    return r


@app.exception_handler(ai.Problem)
async def trouble(_request, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.exception_handler(ValueError)
async def bad(_request, e):
    return JSONResponse({"detail": str(e)}, 409 if isinstance(e, vault.Changed) else 400)


_tasks = set()


def _soon(coro):
    t = asyncio.create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


async def everyone(msg, but=None):
    for p in [p for p in PAGES if p is not but]:
        with contextlib.suppress(Exception):
            await asyncio.wait_for(p.send(msg), 2)


# ---------- pages

@app.get("/healthz")
def healthz():
    me = os.environ.get("KT_INSTANCE")           # so that desktop.py knows its own
    return {"ok": True, "id": me} if me else {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/sw.js")
def worker():
    return FileResponse(STATIC / "sw.js", media_type="text/javascript")


@app.get("/manifest.webmanifest")
def manifest():
    name = config.get()["name"]
    return Response(json.dumps({"name": name, "short_name": name, "start_url": "/", "display": "standalone", "background_color": "#0b0f14", "theme_color": "#0b0f14",
                                "icons": [{"src": f"/static/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png", "purpose": p} for n in (192, 512) for p in ("any", "maskable")]}), media_type="application/manifest+json")


# ---------- home

@app.get("/api/home")
def home():
    now, items = config.now(), [t for t in todos.everything().values() if t["state"] != "done"]
    soon = str(now.date() + dt.timedelta(days=7))
    log = [d for d in vault.worklog(1) if d["date"] == str(now.date())]
    part = "morning" if 4 <= now.hour < 12 else "afternoon" if 12 <= now.hour < 18 else "evening"
    who = config.get()["address"]
    return {"greeting": f"Good {part}{', ' + who if who else ''}", "date": config.day_name(now), "today": str(now.date()), "evening": now.hour >= 17,
            "week": [todos.card(t) for t in todos.week()],
            "due": [todos.card(t) for t in sorted((t for t in items if t["due"] and t["due"] <= soon and t["project"] != todos.WEEK), key=lambda t: t["due"])],
            "doing": [todos.card(t) for t in items if t["state"] == "doing" and t["project"] != todos.WEEK and not (t["due"] and t["due"] <= soon)],
            "reminders": reminders.listed(), "log": log[0] if log else None, "projects": [p["title"] for p in todos.projects() if p["status"] != "done"]}


@app.get("/api/day")
def day():
    return {"calendar": calendars.events(config.today(), 2), "weather": weather.current()}


class Todo(BaseModel):
    id: str = ""
    state: str | None = None
    due: str | None = None
    text: str | None = None
    project: str = ""


@app.post("/api/todo")
def todo(b: Todo):
    """With an id: change that one. Without: add one."""
    return todos.change(b.id, b.state, b.due, b.text) if b.id else todos.add(b.text or "", b.project, b.due or "")


class Reminder(BaseModel):
    id: str = ""
    text: str | None = None
    at: str | None = None
    repeat: str | None = None
    done: bool | None = None
    skip: bool | None = None


@app.post("/api/reminder")
def reminder(b: Reminder):
    return reminders.change(b.id, b.at, b.text, b.done, b.skip) if b.id else reminders.add(b.text or "", b.at or "", b.repeat or None)


class Text(BaseModel):
    text: str = ""


@app.post("/api/capture")
def capture(b: Text):
    text = " ".join(b.text.split())
    if not text or len(text) > 2000:
        raise ValueError("The note is empty or too long.")
    return {"kind": "note", "text": text, "project": "Today's worklog", "path": vault.log_name(), "undo": vault.remember_undo(vault.log("notes", f"{config.now():%H:%M} {text}"))}


@app.post("/api/undo")
def undo(b: Text):
    vault.undo(b.text)
    return {"ok": True}


# ---------- projects and notes

@app.get("/api/projects")
def projects():
    return [{**p, "todos": [todos.card(t) for t in p["todos"]]} for p in todos.projects()]


class Project(BaseModel):
    title: str = ""
    goal: str = ""
    path: str = ""
    status: str = ""


@app.post("/api/project")
def project(b: Project):
    if b.path:
        todos.set_status(b.path, b.status)
        return {"ok": True}
    return todos.new_project(b.title, b.goal)


@app.get("/api/notes")
def notes(q: str = ""):
    if q.strip():
        return [{"path": h["path"], "title": h["head"], "text": h["text"][:200]} for h in search.find(q, 30)]
    return [{"path": n, "title": vault.title(vault.read(n), n.split("/")[-1][:-3]), "text": ""} for n in vault.notes()]


@app.get("/api/note")
def note(path: str):
    if not vault.path_of(path).is_file():
        raise HTTPException(404, "There is no such note.")
    text = vault.read(path)
    return {"path": path, "title": vault.title(text, path), "text": text}


class Note(BaseModel):
    path: str = ""
    title: str = ""
    text: str = ""
    was: str = ""


@app.post("/api/note")
def save_note(b: Note):
    if len(b.text) > 500_000:
        raise ValueError("The note is too long.")
    if not b.path:
        return {"path": vault.new_note("knowledge", b.title, b.text)[0]}
    with vault.lock:
        if not vault.path_of(b.path).is_file() or vault.read(b.path) != b.was.replace("\r\n", "\n"):
            raise vault.Changed("This note was changed somewhere else in the meantime. Copy your text, then open it again.")
        vault.write(b.path, b.text.replace("\r\n", "\n"))
    return {"path": b.path}


# ---------- settings

def _settings():
    return {**config.for_page(), "voices": voice.VOICES, "voice": config.get()["voice"], "voice_state": voice.state, "vault": vault.exists(), "notes": len(vault.notes()) if vault.exists() else 0,
            "devices": push.count(), "version": __version__, "folder": os.environ.get("KT_VAULT_SHOWN") or str(vault.root()), "autostart": _autostart()}


def _autostart():
    from . import desktop

    return config.NATIVE and desktop.autostart()


@app.get("/api/settings")
def settings():
    return _settings()


@app.put("/api/settings")
async def put_settings(request: Request):
    body = await request.json()
    if not isinstance(body, dict) or not body or not set(body) <= set(config.DEFAULT):
        raise ValueError("Unknown setting.")
    if {"allowed", "hosts"} & set(body):
        after = {**config.get(), **{k: config._check(k, body[k]) for k in ("allowed", "hosts") if k in body}}
        if refused(request.headers, True, after):
            raise ValueError("That would shut out the device you are using now. Include yourself, or do this on the computer that runs Kitchen Table.")
    config.save(body)
    for p in [p for p in PAGES if refused(p.ws.headers, True)]:
        with contextlib.suppress(Exception):
            await p.ws.close(code=1008)
    voice.start()
    await everyone({"type": "style", **_style()})
    return await asyncio.get_running_loop().run_in_executor(None, _settings)


class Key(BaseModel):
    ai: str
    text: str = ""


@app.post("/api/key")
def key(b: Key):
    """Save a key and switch to that service. An empty one removes it."""
    config.save_key(b.ai, b.text)
    if b.text.strip():
        config.save({"ai": b.ai})
    return {"ready": config.ready(b.ai)}


@app.get("/api/models")
def models(which: str):
    if which not in config.AIS:
        raise ValueError("Unknown service.")
    return ai.models(which)


class SignIn(BaseModel):
    other: bool = False


@app.post("/api/chatgpt")
def chatgpt_begin(b: SignIn, request: Request):
    return {"url": chatgpt.begin(request.headers.get("host", "").lower(), b.other)}


@app.post("/api/chatgpt/out")
def chatgpt_out():
    return {"confirmed": chatgpt.sign_out()}


@app.get("/auth/callback")
def chatgpt_back(request: Request):
    return RedirectResponse(chatgpt.finish(dict(request.query_params)), 303)


class Folder(BaseModel):
    folder: str = ""


@app.post("/api/vault")
def make_vault(b: Folder):
    if b.folder and config.NATIVE:
        if vault.exists():
            raise ValueError("Your notes already have a folder.")
        config.set_vault(b.folder)
    vault.create()
    return {"ok": True}


@app.get("/api/local")
def local():
    return localai.look()


@app.post("/api/local")
def local_get():
    return localai.get()


class Program(BaseModel):
    autostart: bool | None = None
    stop: bool = False


@app.post("/api/app")
def program(b: Program):
    if not config.NATIVE:
        raise ValueError("Docker starts and stops Kitchen Table here.")
    from . import desktop

    if b.autostart is not None:
        desktop.set_autostart(b.autostart)
    if b.stop and desktop.server:
        desktop.stopped()
        desktop.server.should_exit = True
    return {"autostart": desktop.autostart()}


@app.get("/api/push")
def push_key():
    return {"key": push.public_key()}


@app.post("/api/push")
async def push_add(request: Request):
    b = await request.json()
    if b.get("off"):
        push.unsubscribe(str(b["off"]))
    else:
        push.subscribe(b)
        await asyncio.get_running_loop().run_in_executor(None, push.send, config.get()["name"], "Notifications are on. This is how a reminder arrives.", "test")
    return {"devices": push.count()}


@app.post("/api/speak")
def speak(b: Text):
    if not voice.ready():
        raise HTTPException(503, voice.state["detail"])
    return Response(voice.speak(b.text[:300]), media_type="audio/wav")


# ---------- the conversation

END = re.compile(r"(?<=[.!?])[\"')]*\s+|\n+")


def sentences(buf, final=False):
    """(complete sentences, the rest). A very short one waits for the next, so that speech keeps its rhythm."""
    out, last = [], 0
    for m in END.finditer(buf):
        if len(buf[last:m.start()].strip()) >= 20:
            out.append(buf[last:m.end()].strip())
            last = m.end()
    if final and buf[last:].strip():
        out.append(buf[last:].strip())
        last = len(buf)
    return out, buf[last:]


def _style():
    s = config.get()
    return {"name": s["name"], "look": s["look"], "color": s["color"], "voice": voice.state["state"] if s["voice_on"] else "off", "speak": s["speak"]}


class Page:
    def __init__(self, ws):
        self.ws, self.pcm, self.task, self.cancel, self.sending = ws, bytearray(), None, threading.Event(), asyncio.Lock()

    async def send(self, msg):
        async with self.sending:
            await (self.ws.send_bytes(msg) if isinstance(msg, bytes) else self.ws.send_json(msg))

    async def stop(self):
        self.cancel.set()
        if self.task and not self.task.done():
            await asyncio.wait([self.task], timeout=2)      # so that what was said reaches the conversation first

    async def begin(self, coro):
        await self.stop()
        self.cancel = threading.Event()
        self.task = asyncio.create_task(coro(self.cancel))

    async def heard(self, pcm, cancel):
        await self.send({"type": "state", "state": "thinking"})
        try:
            text = await asyncio.get_running_loop().run_in_executor(None, voice.hear, pcm)
        except Exception as e:  # noqa: BLE001
            print(f"hearing: {type(e).__name__}: {e}", flush=True)
            text = ""
        if cancel.is_set():
            return
        if text:
            await self.answer(text, True, cancel)
        else:
            await self.send({"type": "done", "error": "I didn't catch any words. Try again."})

    async def answer(self, text, spoken, cancel):
        """Two jobs side by side: the model writes, and finished sentences are turned into speech."""
        loop, q = asyncio.get_running_loop(), asyncio.Queue()
        put = lambda *x: loop.call_soon_threadsafe(q.put_nowait, x)  # noqa: E731
        aloud = voice.ready() and (spoken or config.get()["speak"])
        lines: asyncio.Queue = asyncio.Queue()
        broken = False

        def think():
            try:
                for piece in brain.respond(text, cancel, spoken=aloud, on_card=lambda c: put("card", c)):
                    put("text", piece)
            except ai.Problem as e:
                put("error", str(e))
            except Exception as e:  # noqa: BLE001
                print(f"answer: {type(e).__name__}: {e}", flush=True)
                put("error", "Something went wrong. The log has the details.")
            put("end", None)

        async def talk():
            nonlocal broken
            while (line := await lines.get()) is not None:
                if cancel.is_set():
                    continue
                try:
                    wav = await loop.run_in_executor(None, voice.speak, line)
                except Exception as e:  # noqa: BLE001  the words are on the screen anyway
                    print(f"speaking: {type(e).__name__}: {e}", flush=True)
                    if not broken:
                        broken = True
                        await self.send({"type": "quiet", "text": "Part of this answer could not be read aloud. The log has the details."})
                    continue
                if wav and not cancel.is_set():
                    await self.send(wav)

        await self.send({"type": "you", "text": text})
        if config.get()["speak"] and (why := voice.silent()):
            await self.send({"type": "quiet", "text": why})
        await self.send({"type": "state", "state": "thinking"})
        thinker, talker = loop.run_in_executor(None, think), asyncio.create_task(talk())
        buf, error, changed = "", "", False
        try:
            while True:
                kind, x = await q.get()
                if kind == "end":
                    break
                if kind == "error":
                    error = x
                    if aloud:
                        lines.put_nowait(x)
                elif kind == "card":
                    changed = True
                    await self.send({"type": "card", "card": x})
                elif not cancel.is_set():
                    await self.send({"type": "text", "text": x})
                    if aloud:
                        done, buf = sentences(buf + x)
                        for d in done:
                            lines.put_nowait(d)
            if aloud and not cancel.is_set():
                for d in sentences(buf, True)[0]:
                    lines.put_nowait(d)
        finally:
            lines.put_nowait(None)
            await asyncio.shield(thinker)
            await talker
        await self.send({"type": "done", "error": error, "changed": changed})
        await everyone({"type": "turns", "turns": brain.turns(), "changed": changed}, but=self)


@app.websocket("/ws")
async def socket(ws: WebSocket):
    if refused(ws.headers, True):
        await ws.close(code=1008)
        return
    await ws.accept()
    p = Page(ws)
    PAGES.add(p)
    try:
        await p.send({"type": "hello", "turns": brain.turns(), "style": _style()})
        while True:
            m = await ws.receive()
            if m["type"] == "websocket.disconnect":
                break
            if m.get("bytes") is not None:
                if len(p.pcm) < MAX_AUDIO:
                    p.pcm.extend(m["bytes"])
                continue
            try:
                d = json.loads(m.get("text") or "{}")
            except ValueError:
                continue
            kind = d.get("type") if isinstance(d, dict) else None
            if kind == "text" and str(d.get("text", "")).strip():
                await p.begin(lambda c, t=str(d["text"]).strip()[:4000]: p.answer(t, False, c))
            elif kind == "heard":
                pcm, p.pcm = bytes(p.pcm), bytearray()
                if voice.ready():
                    await p.begin(lambda c, x=pcm: p.heard(x, c))
                else:
                    await p.send({"type": "done", "error": voice.state["detail"]})
            elif kind == "stop":
                p.pcm.clear()
                await p.stop()
            elif kind == "new":
                await p.stop()
                brain.forget()
                await everyone({"type": "turns", "turns": []})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        PAGES.discard(p)
        p.cancel.set()


app.mount("/static", StaticFiles(directory=STATIC), name="static")

"""Settings, kept in the data folder (never in the notes). API keys have their own files and are never sent to the browser."""
import datetime as dt
import json
import os
import re
import threading
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("KT_DATA", HERE / "data")).resolve()
VAULT_FILE = DATA / "vault-folder"                 # where the notes are, if it was chosen on the first page
NATIVE = bool(os.environ.get("KT_NATIVE"))         # installed as an ordinary program (desktop.py), not in Docker


def _vault():
    if os.environ.get("KT_VAULT"):
        return Path(os.environ["KT_VAULT"]).resolve()
    try:
        return Path(VAULT_FILE.read_text(encoding="utf-8").strip()).resolve()
    except OSError:
        return (Path.home() / "Vault" if NATIVE else HERE / "vault").resolve()


VAULT = _vault()
TEMPLATE = HERE / "vault-template"
FILE = DATA / "settings.json"

CHARACTERS = {
    "norm": {"name": "Norm", "voice": "am_michael", "look": "globe", "color": "gold",
             "about": "Easygoing and plain-spoken",
             "manner": "easygoing, plain-spoken and warm, like a level-headed friend who is good at keeping things straight. "
                       "A little dry humour now and then; never gushing, never corporate."},
    "sterling": {"name": "Sterling", "voice": "sterling", "look": "rings", "color": "cyan",
                 "about": "A composed British butler",
                 "manner": "a composed, quietly witty British butler: dry, precise and discreet; never gushing, never robotic."},
}
LOOKS = ("rings", "liquid", "waves", "globe", "bars", "face")          # drawn in static/hud.js
COLORS = ("cyan", "emerald", "gold", "coral", "violet", "white")
# What can power the assistant. `model` is used until another one is chosen; an empty one means the first that the service lists.
AIS = {
    "claude": {"name": "Claude", "who": "Anthropic", "needs": "an Anthropic API key", "model": "claude-opus-5-6", "site": "platform.claude.com", "key": r"sk-ant-[\w-]{20,300}", "env": "ANTHROPIC_API_KEY",
               "models": {"claude-opus-5-6": "Opus 5.6: most capable", "claude-sonnet-5-6": "Sonnet 5.6: quick and capable, costs less", "claude-haiku-5-5": "Haiku 5.5: fastest, costs least"}},
    "chatgpt": {"name": "ChatGPT plan", "who": "OpenAI", "needs": "you to sign in with ChatGPT", "model": "", "site": "chatgpt.com"},
    "openai": {"name": "OpenAI", "who": "OpenAI", "needs": "an OpenAI API key", "model": "gpt-6.2-sol", "site": "platform.openai.com", "key": r"sk-(?!ant-)[\w-]{20,400}", "env": "OPENAI_API_KEY"},
    "gemini": {"name": "Gemini", "who": "Google", "needs": "a Gemini API key", "model": "gemini-flash-latest", "site": "aistudio.google.com", "key": r"[\w.-]{30,300}", "env": "GEMINI_API_KEY"},
    "local": {"name": "On your computer", "who": "The local model", "needs": "the address of a local model", "model": "", "site": "", "key": r"[!-~]{1,400}", "env": ""},
}
DEFAULT = {"character": "norm", "name": "Norm", "voice": "am_michael", "look": "globe", "color": "gold", "speed": 1.05, "speak": True,
           "address": "", "ai": "claude", "models": {}, "local_url": "", "timezone": "", "calendars": [], "weather_at": "", "weather_place": "", "voice_on": False, "allowed": [], "hosts": []}
_lock = threading.RLock()
_now = {"at": None, "value": dict(DEFAULT)}


def write_private(path, text):
    """Replace a file in one go, readable by this user only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def get():
    with _lock:
        try:
            at = FILE.stat().st_mtime_ns
            if at != _now["at"]:
                _now.update(at=at, value={**DEFAULT, **json.loads(FILE.read_text(encoding="utf-8"))})
        except (OSError, ValueError, TypeError):
            _now.update(at=None, value=dict(DEFAULT))
        return json.loads(json.dumps(_now["value"]))


def _check(k, v):
    if k == "name":
        v = " ".join(str(v).split())
        if not re.fullmatch(r"[^\W\d_][\w -]{0,19}", v):          # it goes into prompts and pages
            raise ValueError("A name needs 1 to 20 letters, digits, spaces or hyphens, and starts with a letter.")
    elif k == "address":
        v = " ".join(str(v).split())
        if v and not re.fullmatch(r"[^\W\d_][\w .'-]{0,29}", v):
            raise ValueError("What should I call you? Use up to 30 letters.")
    elif k == "speed":
        v = float(v)
        if not 0.7 <= v <= 1.5:
            raise ValueError("The speed must be between 0.7 and 1.5.")
    elif k in ("speak", "voice_on"):
        v = bool(v)
    elif k == "timezone":
        if v:
            try:
                ZoneInfo(str(v))
            except Exception:  # noqa: BLE001
                raise ValueError("That time zone is unknown.") from None
    elif k == "calendars":
        v = [str(u).strip().replace("webcal://", "https://", 1) for u in v if str(u).strip()]
        if len(v) > 10 or any(len(u) > 1000 or urllib.parse.urlsplit(u).scheme != "https" for u in v):
            raise ValueError("A calendar link must start with https:// or webcal://.")
    elif k == "weather_at":
        v = str(v).replace(" ", "")
        if v:
            if not re.fullmatch(r"-?\d{1,2}(\.\d+)?,-?\d{1,3}(\.\d+)?", v):
                raise ValueError("The location must look like 38.90,-77.04.")
            v = ",".join(f"{float(x):.2f}" for x in v.split(","))      # about a kilometre: precise enough for weather
    elif k == "models":                                   # only the ones that change: {"gemini": "gemini-..."}
        if not isinstance(v, dict) or any(a not in AIS or not re.fullmatch(r"[\w.:/@+-]{0,150}", str(m)) or m and AIS[a].get("models") and m not in AIS[a]["models"] for a, m in v.items()):
            raise ValueError("Unknown choice for the model.")
        v = {**get()["models"], **v}
    elif k == "local_url":
        v = str(v).strip().rstrip("/")
        u = urllib.parse.urlsplit(v)
        if v and (u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or len(v) > 300):
            raise ValueError("The address must look like http://host.docker.internal:11434/v1.")
    elif k in ("allowed", "hosts"):
        if not isinstance(v, list) or len(v) > 20:
            raise ValueError("Use at most 20, separated by commas.")
        v = list(dict.fromkeys(str(x).strip().lower() for x in v if str(x).strip()))
        if k == "allowed" and any(not re.fullmatch(r"[^\s@,]{1,80}@[^\s@,]{1,120}", x) for x in v):
            raise ValueError("Use the sign-in name that Tailscale shows for each person, for example you@example.com.")
        if k == "hosts" and any(len(x) > 200 or not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", x) for x in v):
            raise ValueError("Type only the name, for example table.example.com, without https:// and without a number at the end.")
    elif k == "weather_place":
        v = " ".join(str(v).split())[:40]
    else:
        allowed = {"character": CHARACTERS, "look": LOOKS, "color": COLORS, "ai": AIS}.get(k)
        if k == "voice":
            from . import voice

            allowed = voice.VOICES
        if allowed is None or v not in allowed:
            raise ValueError(f"Unknown choice for {k}.")
    return v


def save(changes):
    """Change some settings; all or none. Choosing a character also brings its name, voice and look."""
    good = {k: _check(k, v) for k, v in changes.items()}
    if "character" in good:
        c = CHARACTERS[good["character"]]
        good = {**{k: c[k] for k in ("name", "voice", "look", "color")}, **good}
    with _lock:
        write_private(FILE, json.dumps({**get(), **good}, indent=1))
        return get()


def for_page():
    """What the browser may see: no key, and calendar links only as a count, because they work like a password."""
    from . import chatgpt

    s = get()
    n = len(s.pop("calendars"))
    return {**s, "calendars": n, "ready": ready(s["ai"]), "chatgpt": {"email": chatgpt.email(), "problem": chatgpt.problem},
            "ais": {k: {"name": a["name"], "ready": ready(k), "key": bool(key(k)), "from_env": bool(os.environ.get(a.get("env") or "-")), "model": s["models"].get(k) or a["model"]} for k, a in AIS.items()},
            "characters": {k: {"name": c["name"], "about": c["about"]} for k, c in CHARACTERS.items()}, "looks": LOOKS, "colors": COLORS, "native": NATIVE}


def set_vault(folder):
    """Where the notes go. Only for an installation as a program; in Docker, .env decides."""
    global VAULT
    folder = str(folder).strip().strip('"')
    if not NATIVE or not folder:
        raise ValueError("Type the folder where your notes should be.")
    p = Path(os.path.expanduser(folder))
    p = (p if p.is_absolute() else Path.home() / p).resolve()
    mine = (HERE.parent if (HERE.parent / "env").is_dir() else HERE).resolve()      # everything the installer made, or the source folder
    if p == Path.home().resolve() or p.parent == p or p == mine or mine in p.parents or p in mine.parents:
        raise ValueError("Choose a folder just for your notes, for example Vault in your home folder.")
    try:
        p.mkdir(parents=True, exist_ok=True)
        test = p / ".kitchen-table-test"
        test.write_text("", encoding="utf-8")
        test.unlink()
    except OSError:
        raise ValueError("I can not write in that folder. Choose another one.") from None
    write_private(VAULT_FILE, str(p))
    VAULT = p


def key_file(ai):
    return DATA / ("anthropic-key" if ai == "claude" else f"{ai}-key")


def key(ai):
    a = AIS[ai]
    if a.get("env") and os.environ.get(a["env"]):
        return os.environ[a["env"]].strip()
    try:
        return key_file(ai).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def ready(ai):
    """Can this one answer, as far as we know without asking it?"""
    if ai == "chatgpt":
        from . import chatgpt

        return chatgpt.signed_in()
    return bool(get()["local_url"] if ai == "local" else key(ai))


def save_key(ai, text):
    if "key" not in AIS.get(ai, {}):
        raise ValueError("Unknown service.")
    text = str(text).strip()
    if not text:
        key_file(ai).unlink(missing_ok=True)
        return
    if not re.fullmatch(AIS[ai]["key"], text):
        raise ValueError(f"That does not look like {AIS[ai]['needs']}." + (" It starts with sk-ant-." if ai == "claude" else " It starts with sk-." if ai == "openai" else ""))
    write_private(key_file(ai), text)


# ---------- time: a container's clock is UTC, so the owner's time zone comes from the browser

def tz():
    name = get()["timezone"] or os.environ.get("TZ", "")
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001
        return dt.datetime.now().astimezone().tzinfo


def now():
    """The owner's wall clock, without a zone."""
    return dt.datetime.now(tz()).replace(tzinfo=None)


def today():
    return now().date()


def clock(t):
    return f"{t.hour % 12 or 12}{f':{t:%M}' if t.minute else ''} {'AM' if t.hour < 12 else 'PM'}"


def day_name(d):
    return f"{d:%A}, {d:%B} {d.day}"

"""Speaking (Kokoro) and listening (Whisper), both on this computer. The models are downloaded once, when voice is switched on."""
import hashlib
import io
import re
import sys
import threading
import urllib.request
import wave

from . import config, vault

DIR = config.DATA / "models"
VOICE_FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
EARS_FROM = "https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/"
FILES = {                                                      # where it goes: from, size, SHA-256
    "kokoro-v1.0.int8.onnx": (VOICE_FROM, 92361271, "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb"),
    "voices-v1.0.bin": (VOICE_FROM, 28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
    "whisper-base.en/config.json": (EARS_FROM, 2227, "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb"),
    "whisper-base.en/tokenizer.json": (EARS_FROM, 2128466, "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df"),
    "whisper-base.en/vocabulary.txt": (EARS_FROM, 422309, "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf"),
    "whisper-base.en/model.bin": (EARS_FROM, 145216508, "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef")}
VOICES = {"am_michael": "Michael, American", "am_fenrir": "Fenrir, American", "am_puck": "Puck, American", "af_heart": "Heart, American", "af_bella": "Bella, American",
          "sterling": "Sterling, British", "bm_george": "George, British", "bm_fable": "Fable, British", "bf_emma": "Emma, British", "bf_isabella": "Isabella, British"}
MIX = {"sterling": {"bm_lewis": .43, "bm_george": .285, "bm_daniel": .285}}
state = {"state": "off", "detail": "Voice is off."}          # off | loading | ready | failed
_say, _hear, _start = threading.Lock(), threading.Lock(), threading.Lock()
_m = {}
changed = []                                                  # called when voice is ready or failed, so that open pages know


def _have(name):
    f = DIR / name
    return f.is_file() and f.stat().st_size == FILES[name][1]


def _download():
    """Everything that is not here yet, with one percentage for all of it."""
    total = sum(size for _, size, _ in FILES.values())
    got = sum(FILES[n][1] for n in FILES if _have(n))
    for name, (source, _, want) in FILES.items():
        if _have(name):
            continue
        f = DIR / name
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp, h = f.with_name(f.name + ".part"), hashlib.sha256()
        with urllib.request.urlopen(source + f.name, timeout=60) as r, tmp.open("wb") as out:
            while part := r.read(1 << 18):
                out.write(part)
                h.update(part)
                got += len(part)
                state["detail"] = f"Downloading, {min(99, got * 100 // total)}% of {round(total / 1e6)} MB"
        if h.hexdigest() != want:
            tmp.unlink()
            raise RuntimeError("the download was cut off or damaged; try again")
        tmp.replace(f)


def _load():
    try:
        _download()
        state["detail"] = "Starting voice"
        from faster_whisper import WhisperModel
        from kokoro_onnx import Kokoro

        _m.update(mouth=Kokoro(str(DIR / "kokoro-v1.0.int8.onnx"), str(DIR / "voices-v1.0.bin")), ears=WhisperModel(str(DIR / "whisper-base.en"), device="cpu", compute_type="int8"))
        speak("Ready.")
        state.update(state="ready", detail="Voice is on.")
    except ImportError as e:
        print(f"voice: {e}", flush=True)
        state.update(state="failed", detail="Windows misses a small part of its own. Install it from https://aka.ms/vc14/vc_redist.x64.exe, then try again."
                     if sys.platform == "win32" and "DLL" in str(e) else "The voice parts are not installed.")
    except Exception as e:  # noqa: BLE001
        print(f"voice: {type(e).__name__}: {e}", flush=True)
        state.update(state="failed", detail=f"Voice could not start: {str(e)[:150]}")
    for tell in list(changed):
        tell()


def start():
    """Download and load in the background, if voice is switched on."""
    with _start:
        if config.get()["voice_on"] and state["state"] not in ("loading", "ready"):
            state.update(state="loading", detail="Starting voice")
            threading.Thread(target=_load, daemon=True).start()


def ready():
    return state["state"] == "ready" and config.get()["voice_on"]


def silent():
    """Why an answer that should be heard will not be, or ""."""
    if not config.get()["voice_on"] or state["state"] == "ready":
        return ""
    if state["state"] == "failed":
        return "No sound: " + state["detail"]
    return f"Voice is not ready yet ({state['detail']}), so this answer is only in writing."


def _names(s):
    """Names from knowledge/assistant/pronunciation.md, lines like "- Siobhan: shi-vawn"."""
    for name, say in re.findall(r"(?m)^- ([^:`\n]{2,40}):[ \t]*([^\n`]{1,60}?)[ \t]*$", vault.read("knowledge/assistant/pronunciation.md")):
        s = re.sub(rf"(?<!\w){re.escape(name.strip())}(?!\w)", lambda _, say=say: say, s, flags=re.I)
    return s


def speakable(text):
    """Without markdown, links and symbols that would be read aloud."""
    s = str(text or "")
    s = re.sub(r"(?i)\bto[-\u2010\u2011]?dos\b|\bto[-\u2010\u2011]do['\u2019]s\b", "too-dooz", re.sub(r"(?i)\bto[-\u2010\u2011]do\b(?!['\u2019]?s)", "too-doo", s))
    s = _names(s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"https?://\S+|www\.\S+", "a link", s)
    s = re.sub(r"(?m)^\s{0,3}(?:#{1,6}\s+|>\s*|[-*+•]\s+(?:\[[ xX/]\]\s+)?|\d+[.)]\s+)", "", s)
    s = re.sub(r"(\d)\s?%", r"\1 percent", s).replace("°F", " degrees")
    s = s.replace("&", " and ").replace("@", " at ").replace("+", " plus ").replace("=", " equals ")
    s = re.sub(r"\s*[—–]\s*", ", ", re.sub(r"\s*(?:→|->|=>)\s*", " to ", s))
    s = re.sub(r"[*_`#|<>{}\[\]~^\\]", " ", s)
    s = re.sub(r"(?<=[A-Za-z])/(?=[A-Za-z])", " or ", s).replace("/", " ")
    return re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s+", " ", s)).strip()


def speak(text, voice=None):
    """The text as a WAV file, or b"" when there is nothing to say."""
    import numpy as np

    line = speakable(text)[:1200]
    if not re.search(r"\w", line):
        return b""
    s = config.get()
    voice = voice if voice in VOICES else s["voice"]
    mouth = _m["mouth"]
    with _say:                                        # one at a time: the pronunciation part keeps shared state
        style = sum(mouth.get_voice_style(n) * w for n, w in MIX[voice].items()) if voice in MIX else voice
        audio, rate = mouth.create(line, voice=style, speed=s["speed"], lang="en-us" if voice.startswith("a") else "en-gb")
    pcm = (np.clip(np.asarray(audio, np.float32), -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def hear(pcm):
    """16 kHz mono int16 bytes to text; "" when nobody really spoke."""
    import numpy as np

    x = np.frombuffer(pcm[: len(pcm) // 2 * 2], np.int16).astype(np.float32) / 32768
    if len(x) < 5600 or float(np.sqrt(np.mean(x ** 2))) < .003:
        return ""
    with _hear:
        parts = [p for p in _m["ears"].transcribe(x, language="en", beam_size=2, condition_on_previous_text=False,
                                                  initial_prompt=f"{config.get()['name']}, to-dos, reminders, my notes.")[0] if p.no_speech_prob < .6]
    text = " ".join(p.text.strip() for p in parts).strip()
    return "" if text.lower().strip(" .!") in {"you", "thank you", "thanks", "thanks for watching", "bye", ""} else text

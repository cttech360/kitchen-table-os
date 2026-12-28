"""Speaking (Kokoro) and listening (Whisper), both on this computer. The models are downloaded once, when voice is switched on."""
import hashlib
import io
import re
import shutil
import sys
import threading
import urllib.request
import wave

from . import config, vault

DIR = config.DATA / "models"
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb", "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
EARS, EARS_REV = "Systran/faster-whisper-base.en", "3d3d5dee26484f91867d81cb899cfcf72b96be6c"
VOICES = {"am_michael": "Michael, American", "am_fenrir": "Fenrir, American", "am_puck": "Puck, American", "af_heart": "Heart, American", "af_bella": "Bella, American",
          "sterling": "Sterling, British", "bm_george": "George, British", "bm_fable": "Fable, British", "bf_emma": "Emma, British", "bf_isabella": "Isabella, British"}
MIX = {"sterling": {"bm_lewis": .43, "bm_george": .285, "bm_daniel": .285}}
state = {"state": "off", "detail": "Voice is off."}          # off | loading | ready | failed
_say, _hear, _start = threading.Lock(), threading.Lock(), threading.Lock()
_m = {}


def _download(name, want):
    f = DIR / name
    if f.is_file():
        return f
    DIR.mkdir(parents=True, exist_ok=True)
    tmp, h, got = f.with_name(name + ".part"), hashlib.sha256(), 0
    with urllib.request.urlopen(RELEASE + name, timeout=60) as r, tmp.open("wb") as out:
        size = int(r.headers.get("Content-Length") or 0)
        while part := r.read(1 << 20):
            out.write(part)
            h.update(part)
            got += len(part)
            state["detail"] = f"Downloading the voice, {got * 100 // size}%" if size else "Downloading the voice"
    if h.hexdigest() != want:
        tmp.unlink()
        raise RuntimeError("the downloaded voice is damaged; try again")
    tmp.replace(f)
    return f


def _load():
    try:
        files = [_download(n, h) for n, h in FILES.items()]
        state["detail"] = "Downloading speech recognition"
        from faster_whisper import WhisperModel, download_model

        ears = DIR / "whisper-base.en"
        if not (ears / "ok").is_file():
            shutil.rmtree(ears, ignore_errors=True)
            download_model(EARS, output_dir=str(ears), revision=EARS_REV)
            (ears / "ok").write_text("ok")
        state["detail"] = "Starting voice"
        from kokoro_onnx import Kokoro

        _m.update(mouth=Kokoro(str(files[0]), str(files[1])), ears=WhisperModel(str(ears), device="cpu", compute_type="int8"))
        speak("Ready.")
        state.update(state="ready", detail="Voice is on.")
    except ImportError as e:
        print(f"voice: {e}", flush=True)
        state.update(state="failed", detail="Windows misses a small part of its own. Install it from https://aka.ms/vc14/vc_redist.x64.exe, then try again."
                     if sys.platform == "win32" and "DLL" in str(e) else "The voice parts are not installed.")
    except Exception as e:  # noqa: BLE001
        print(f"voice: {type(e).__name__}: {e}", flush=True)
        state.update(state="failed", detail=f"Voice could not start: {str(e)[:150]}")


def start():
    """Download and load in the background, if voice is switched on."""
    with _start:
        if config.get()["voice_on"] and state["state"] not in ("loading", "ready"):
            state.update(state="loading", detail="Starting voice")
            threading.Thread(target=_load, daemon=True).start()


def ready():
    return state["state"] == "ready" and config.get()["voice_on"]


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

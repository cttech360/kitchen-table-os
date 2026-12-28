"""Finds an AI program on this computer, and lets Ollama fetch a model that fits."""
import json
import os
import sys
import threading

from . import config

HOST = "host.docker.internal" if os.environ.get("KT_DOCKER") else "127.0.0.1"
OLLAMA, LMSTUDIO = f"http://{HOST}:11434", f"http://{HOST}:1234"
OURS = "kitchen-table"                            # the fetched model with a longer memory, under a name of its own
state = {"state": "off", "detail": ""}            # off | loading | ready | failed
_lock = threading.Lock()


def memory_gb():
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), *((n, ctypes.c_ulonglong) for n in ("total", "free", "ptotal", "pfree", "vtotal", "vfree", "ext"))]
            s = Status(length=ctypes.sizeof(Status))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return round(s.total / 2**30)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30)
    except (AttributeError, OSError, ValueError):
        return 0


def suggestion():
    """The best of several small models at real tasks with a vault, in December 2026. The thinking ones took minutes per answer. Below 8 GB a model that can use tools does not fit next to everything else."""
    gb = memory_gb()
    if gb < 7:
        return None
    return {"model": "granite4.1:8b", "size": "5.3 GB"} if gb >= 24 else {"model": "qwen3:4b-instruct", "size": "2.5 GB"}


def _answers(url):
    import httpx2

    try:
        return httpx2.get(url, timeout=1.5, trust_env=False).status_code == 200
    except (httpx2.HTTPError, OSError):
        return False


def look():
    found = [{"name": n, "url": u + "/v1"} for n, u, p in (("Ollama", OLLAMA, "/api/version"), ("LM Studio", LMSTUDIO, "/v1/models")) if _answers(u + p)]
    return {"found": found, "memory": memory_gb(), "suggest": suggestion(), "get": state, "urls": {"Ollama": OLLAMA + "/v1", "LM Studio": LMSTUDIO + "/v1"}}


def get():
    """Fetch the suggested model in the background and use it."""
    s = suggestion()
    if not s:
        raise ValueError("This computer has too little memory for a model of its own.")
    with _lock:
        if state["state"] != "loading":
            state.update(state="loading", detail="Starting the download")
            threading.Thread(target=_get, args=(s["model"],), daemon=True).start()
    return state


def _get(model):
    import httpx2

    try:
        with httpx2.Client(base_url=OLLAMA, timeout=httpx2.Timeout(30, read=600), trust_env=False) as c:
            with c.stream("POST", "/api/pull", json={"model": model}) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    d = json.loads(line) if line.strip() else {}
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    if d.get("total"):
                        state["detail"] = f"Downloading, {d.get('completed', 0) * 100 // d['total']}%"
            state["detail"] = "Getting it ready"
            # Ollama's usual memory for a conversation is too short for the notes, and it would forget part of them without a word
            r = c.post("/api/create", json={"model": OURS, "from": model, "parameters": {"num_ctx": 16384}, "stream": False}, timeout=300)
            r.raise_for_status()
        config.save({"ai": "local", "local_url": OLLAMA + "/v1", "models": {"local": OURS}})
        state.update(state="ready", detail="The model is ready.")
    except Exception as e:  # noqa: BLE001
        print(f"local model: {type(e).__name__}: {str(e)[:300]}", flush=True)
        state.update(state="failed", detail="The download did not finish. Is Ollama open, and is there enough space on the disk?")

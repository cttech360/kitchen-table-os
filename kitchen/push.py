"""Notifications on phones and computers (Web Push). They need https, which Tailscale gives; on an iPhone also "Add to Home Screen".

The text is encrypted for the device; the push service of Apple, Google, Mozilla or Microsoft only passes it on.
"""
import base64
import json
import os
import re
import threading
import urllib.parse

from . import config

KEY = config.DATA / "push-key.pem"
SUBS = config.DATA / "push-devices.json"
SERVICES = re.compile(r"(fcm\.googleapis\.com|(.+\.)?push\.apple\.com|(.+\.)?push\.services\.mozilla\.com|(.+\.)?notify\.windows\.com)")
_lock = threading.Lock()


def _vapid():
    from py_vapid import Vapid

    with _lock:
        if not KEY.exists():
            v = Vapid()
            v.generate_keys()
            config.write_private(KEY, v.private_pem().decode())
    return Vapid.from_file(str(KEY))


def public_key():
    from cryptography.hazmat.primitives import serialization

    raw = _vapid().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _load():
    try:
        return json.loads(SUBS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def count():
    return len(_load())


def subscribe(sub):
    u = urllib.parse.urlsplit(str(sub.get("endpoint", "")))
    keys = sub.get("keys") or {}
    if u.scheme != "https" or not SERVICES.fullmatch(u.hostname or "") or not {"p256dh", "auth"} <= set(keys):
        raise ValueError("This browser's notification service is not supported.")
    with _lock:
        subs = [s for s in _load() if s["endpoint"] != sub["endpoint"]] + [{"endpoint": sub["endpoint"], "keys": {k: str(keys[k]) for k in ("p256dh", "auth")}}]
        config.write_private(SUBS, json.dumps(subs[-20:]))


def unsubscribe(endpoint):
    with _lock:
        config.write_private(SUBS, json.dumps([s for s in _load() if s["endpoint"] != endpoint]))


def send(title, body, tag=""):
    """To every device; returns how many took it. Devices that are gone are forgotten."""
    subs = _load()
    if not subs:
        return 0
    from pywebpush import WebPushException, webpush

    _vapid()
    sent, dead = 0, []
    for s in subs:
        try:
            webpush(subscription_info=s, data=json.dumps({"title": title, "body": body, "tag": tag}), vapid_private_key=str(KEY),
                    vapid_claims={"sub": os.environ.get("KT_PUSH_CONTACT", "mailto:kitchen-table@example.com")}, ttl=86400, headers={"Urgency": "high"}, timeout=15)
            sent += 1
        except WebPushException as e:
            if getattr(e.response, "status_code", None) in (404, 410):
                dead.append(s["endpoint"])
            else:
                print(f"push: refused with {getattr(e.response, 'status_code', 'no answer')}", flush=True)
        except Exception as e:  # noqa: BLE001  network trouble: keep the device
            print(f"push: {type(e).__name__}", flush=True)
    for d in dead:
        unsubscribe(d)
    return sent

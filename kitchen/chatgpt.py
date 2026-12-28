"""Sign in with ChatGPT, so that the assistant can use the owner's ChatGPT plan instead of an API key.

OpenAI's rules for open-source apps that run on someone's own computer: https://developers.openai.com/siwc/token-sharing-open-source
Everything is kept in one private file in the data folder. The browser never gets a token.
"""
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.parse
import uuid

from . import config
from .ai import Problem

FILE = config.DATA / "chatgpt.json"
ISSUER = "https://auth.openai.com"
AUTHORIZE, TOKEN, REVOKE = f"{ISSUER}/api/accounts/authorize", f"{ISSUER}/api/accounts/oauth/token", f"{ISSUER}/api/accounts/oauth/revoke"
JWKS = f"{ISSUER}/.well-known/jwks.json"
RESOURCE, PLAN = "https://api.openai.com/v1", "chatgpt.tokens.use.direct"
SCOPE = f"openid profile email offline_access resource.invoke {PLAN}"
NEW = "dynamic_agent_client"                     # OpenAI's name for "this app has no id for this account yet"
AGAIN = {"invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired", "refresh_token_invalidated", "refresh_token_reused"}
_lock = threading.RLock()
_pending = {}                                    # one sign-in at a time
problem = ""                                     # shown in Settings after a sign-in that failed


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(d):
    config.write_private(FILE, json.dumps(d))


def signed_in():
    return bool(_read().get("refresh_token"))


def email():
    d = _read()
    return d.get("email", "") if d.get("refresh_token") else ""


def _post(url, form):
    import httpx2

    return httpx2.post(url, data=form, timeout=30)


def _verified(id_token, client_id, nonce):
    import jwt

    key = jwt.PyJWKClient(JWKS, timeout=15).get_signing_key_from_jwt(id_token).key
    who = jwt.decode(id_token, key, algorithms=["RS256"], audience=client_id, issuer=ISSUER, leeway=60, options={"require": ["exp", "iss", "aud", "sub"]})
    if not secrets.compare_digest(str(who.get("nonce", "")), nonce):
        raise ValueError("nonce")
    return who


def begin(host, other_account=False):
    """The address to open for signing in. OpenAI only comes back to 127.0.0.1, so this has to happen on the computer itself."""
    global problem
    name, _, port = host.rpartition(":") if ":" in host else (host, "", "80")
    if name not in ("localhost", "127.0.0.1"):
        raise Problem("Signing in with ChatGPT works only in a browser on the computer that runs Kitchen Table, at its http://localhost address. After that it works on all your devices.")
    with _lock:
        d = _read()
        if not d.get("host_id"):
            d["host_id"] = f"urn:uuid:{uuid.uuid4()}"
            _write(d)
        known = "" if other_account else d.get("client_id", "")
        verifier = secrets.token_urlsafe(48)
        p = {"state": secrets.token_urlsafe(24), "nonce": secrets.token_urlsafe(24), "verifier": verifier, "client_id": known, "sub": d.get("sub", "") if known else "",
             "redirect": f"http://127.0.0.1:{port}/auth/callback", "back": f"http://{host}/#settings", "until": time.time() + 900}
        _pending.clear()
        _pending.update(p)
        problem = ""
    q = {"client_id": known or NEW, "ext_agent_host_id": d["host_id"], "response_type": "code", "redirect_uri": p["redirect"], "scope": SCOPE, "resource": RESOURCE,
         "state": p["state"], "nonce": p["nonce"], "code_challenge_method": "S256",
         "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")}
    if not known:
        q["agent_name_hint"] = "Kitchen Table OS"
    else:
        q.update({k: v for k, v in (("id_token_hint", d.get("id_token")), ("login_hint", d.get("email"))) if v})
    return AUTHORIZE + "?" + urllib.parse.urlencode(q)


def finish(q):
    """The browser came back. Returns the page to show next; what went wrong is in `problem`."""
    global problem
    with _lock:
        p = dict(_pending)
        if not p or p["until"] < time.time() or not secrets.compare_digest(str(q.get("state", "")), p["state"]):
            problem = "That sign-in was too old or was not started here. Try again."
            return "/#settings"
        _pending.clear()
        try:
            _exchange(p, q)
            problem = ""
        except Problem as e:
            problem = str(e)
        except Exception as e:  # noqa: BLE001  never log the answer itself: it can hold tokens
            print(f"chatgpt sign-in: {type(e).__name__}", flush=True)
            problem = "Signing in with ChatGPT did not work. Try again, or use an OpenAI API key."
        return p["back"]


def _exchange(p, q):
    if q.get("error"):
        raise Problem("ChatGPT was not connected: you declined, or this account is not allowed to use its plan in other apps yet. An OpenAI API key works too."
                      if q["error"] == "access_denied" else "OpenAI did not allow the sign-in. Try again, or use an OpenAI API key.")
    client_id = q.get("client_id") or p["client_id"]
    if not client_id or client_id == NEW or not q.get("code") or (p["client_id"] and client_id != p["client_id"]):
        raise Problem("OpenAI's answer was not complete. Try again.")
    r = _post(TOKEN, {"grant_type": "authorization_code", "client_id": client_id, "code": q["code"], "code_verifier": p["verifier"], "redirect_uri": p["redirect"], "resource": RESOURCE})
    if r.status_code != 200:
        print(f"chatgpt sign-in: token endpoint said {r.status_code}", flush=True)
        raise Problem("OpenAI did not finish the sign-in. Try again.")
    t = r.json()
    who = _verified(t["id_token"], client_id, p["nonce"])
    if p["sub"] and who["sub"] != p["sub"]:
        raise Problem("That is a different ChatGPT account. Choose \"Use another account\" to switch.")
    if PLAN not in str(t.get("scope", "")).split() or not t.get("refresh_token"):
        raise Problem("You signed in, but did not allow Kitchen Table to use your ChatGPT plan. Try again and allow it, or use an OpenAI API key.")
    _write({"host_id": _read()["host_id"], "client_id": client_id, "sub": who["sub"], "email": str(who.get("email", "")), "id_token": t["id_token"], **_tokens(t)})
    config.save({"ai": "chatgpt"})


def _tokens(t):
    return {"access_token": t["access_token"], "refresh_token": t["refresh_token"], "until": time.time() + int(t.get("expires_in") or 3600)}


def token():
    """An access token that still works, renewed if needed. One at a time, because each renewal replaces the previous one."""
    import httpx2

    with _lock:
        d = _read()
        if not d.get("refresh_token"):
            raise Problem("Sign in with ChatGPT first, in Settings.")
        if d["until"] - 120 > time.time():
            return d["access_token"]
        try:
            r = _post(TOKEN, {"grant_type": "refresh_token", "client_id": d["client_id"], "refresh_token": d["refresh_token"], "resource": RESOURCE})
            t = r.json()
        except (httpx2.HTTPError, ValueError) as e:
            raise Problem("I can't reach OpenAI. Check the internet connection.") from e
        if r.status_code == 200 and t.get("access_token"):
            _write({**d, **_tokens({"refresh_token": d["refresh_token"], **t}), "id_token": t.get("id_token") or d.get("id_token", "")})
            return t["access_token"]
        why = t.get("error")
        why = why.get("code") if isinstance(why, dict) else why
        print(f"chatgpt: renewing the sign-in failed: {r.status_code} {why}", flush=True)
        if why in AGAIN:
            _forget(d)
            raise Problem("The ChatGPT sign-in has ended. Sign in again in Settings.")
        raise Problem("OpenAI could not renew the sign-in. Try again in a moment.")


def _forget(d):
    """Keep only which account it was: OpenAI wants the same id used at the next sign-in."""
    _write({k: d[k] for k in ("host_id", "client_id", "sub", "email") if k in d})


def sign_out():
    """True if OpenAI confirmed it."""
    import httpx2

    with _lock:
        d, ok = _read(), False
        if d.get("refresh_token"):
            for _ in range(2):
                try:
                    ok = _post(REVOKE, {"token": d["refresh_token"], "token_type_hint": "refresh_token", "client_id": d["client_id"]}).status_code == 200
                except httpx2.HTTPError:
                    continue
                if ok:
                    break
        _forget(d)
        return ok

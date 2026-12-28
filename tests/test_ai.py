"""The other AI services, against a small fake one on this computer that speaks their language."""
import json
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as N

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from kitchen import ai, brain, chatgpt, config, vault

RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def service(monkeypatch):
    s = N(got=[], answers=[], models={"data": []}, token={}, token_status=200)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def out(self, status, body, kind="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            s.got.append((self.path, self.headers.get("Authorization"), None))
            key = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(RSA.public_key())), "kid": "k", "use": "sig", "alg": "RS256"}
            self.out(200, json.dumps({"keys": [key]} if self.path == "/jwks" else s.models).encode())

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
            form = self.headers["Content-Type"].startswith("application/x-www-form")
            s.got.append((self.path, self.headers.get("Authorization"), dict(urllib.parse.parse_qsl(raw)) if form else json.loads(raw)))
            if form:
                return self.out(s.token_status, json.dumps(s.token() if callable(s.token) else s.token).encode())
            a = s.answers.pop(0)
            if isinstance(a, tuple):
                return self.out(a[0], json.dumps(a[1]).encode())
            self.out(200, "".join(f"data: {json.dumps(e)}\n\n" for e in a).encode(), "text/event-stream")

    web = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=web.serve_forever, args=(.02,), daemon=True).start()
    s.url = f"http://127.0.0.1:{web.server_port}"
    monkeypatch.setattr(ai, "OPENAI", s.url + "/v1")
    monkeypatch.setattr(ai, "GEMINI", s.url + "/v1")
    for n in ("TOKEN", "REVOKE", "JWKS"):
        monkeypatch.setattr(chatgpt, n, f"{s.url}/{n.lower()}")
    yield s
    web.shutdown()


def ask(q="hello"):
    cards = []
    return "".join(brain.respond(q, threading.Event(), on_card=cards.append)), cards


def chunk(why=None, **delta):
    return {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m", "choices": [{"index": 0, "delta": delta, "finish_reason": why}]}


def call(name="add_todo", args='{"text": "Sweep"}', **more):
    return {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": name, "arguments": args, "status": "completed", **more}


def reply(*items, text=""):
    out = [{"type": "response.output_text.delta", "delta": text, "item_id": "m", "output_index": 0, "content_index": 0, "sequence_number": 1, "logprobs": []}] if text else []
    out += [{"type": "response.output_item.done", "item": i, "output_index": 0, "sequence_number": 2} for i in items]
    return out + [{"type": "response.completed", "sequence_number": 3, "response": {"id": "r", "object": "response", "created_at": 1, "status": "completed", "model": "m", "output": []}}]


def test_gemini_gets_its_signature_back(service):
    config.save_key("gemini", "AIza" + "x" * 35)
    config.save({"ai": "gemini"})
    sig = {"google": {"thought_signature": "abc"}}
    service.answers += [[chunk(tool_calls=[{"index": 0, "id": "t1", "type": "function", "function": {"name": "add_todo", "arguments": '{"text": '}, "extra_content": sig}]),
                         chunk(tool_calls=[{"index": 0, "function": {"arguments": '"Sweep"}'}}]), chunk("tool_calls")], [chunk(content="Add"), chunk(content="ed."), chunk("stop")]]
    out, cards = ask()
    assert out == "Added." and cards[0]["text"] == "Sweep"
    first, second = (g[2] for g in service.got)
    assert first["model"] == "gemini-flash-latest" and first["reasoning_effort"] == "low" and first["messages"][0]["role"] == "system"
    assert second["messages"][-2]["tool_calls"][0]["extra_content"] == sig and second["messages"][-1]["tool_call_id"] == "t1"


def test_local_model(service):
    """Without a chosen model it takes the first. Whole calls without numbers, unreadable arguments and written-out thinking are all fine."""
    config.save({"ai": "local", "local_url": service.url + "/v1/"})
    service.models = {"data": [{"id": "nomic-embed", "object": "model"}, {"id": "qwen3:4b", "object": "model"}]}
    f = lambda i, a: {"id": i, "type": "function", "index": None, "function": {"name": "add_todo", "arguments": a}}  # noqa: E731
    service.answers += [[chunk(content="<thi"), chunk(content="nk>secret</think>\n"), chunk(tool_calls=[f("a", '{"text": "One"}')]), chunk(tool_calls=[f("b", '{"text": ')]), chunk("tool_calls")],
                        [chunk(content="Done < 5."), chunk("stop")]]
    out, cards = ask()
    assert out == "Done < 5." and [c["text"] for c in cards] == ["One"]
    m = service.got[-1][2]["messages"]
    assert m[-3]["tool_calls"][1]["function"]["arguments"] == "{}" and "Not done" in m[-1]["content"] and service.got[-1][2]["model"] == "qwen3:4b"


def test_the_fetched_model_does_not_think_for_minutes(service):
    config.save({"ai": "local", "local_url": service.url + "/v1", "models": {"local": "kitchen-table"}})
    service.answers.append([chunk(content="Hi."), chunk("stop")])
    assert ask()[0] == "Hi." and service.got[-1][2]["reasoning_effort"] == "none"


def test_help_for_small_models(service):
    """They get the passages that fit, and a reminder does not repeat unless the user said so."""
    vault.write("knowledge/bikes.md", "# Bikes\n\nKeep batteries at half charge.\n")
    config.save({"ai": "local", "local_url": service.url + "/v1", "models": {"local": "m"}})
    f = [{"index": 0, "id": "a", "type": "function", "function": {"name": "add_reminder", "arguments": '{"text": "Batteries", "at": "2030-01-31T09:00", "repeat": "daily"}'}}]
    for q, repeats in (("Remind me tomorrow at 9 about the batteries", False), ("Remind me every day at 9 about the batteries", True)):
        service.answers += [[chunk(tool_calls=f), chunk("tool_calls")], [chunk(content="Ok."), chunk("stop")]]
        assert bool(ask(q)[1][0]["repeat"]) == repeats
    asked = service.got[0][2]["messages"][-1]["content"]
    assert "half charge" in asked and "Thursday 2030-01-31" in asked


def test_openai_key(service):
    config.save_key("openai", "sk-proj-" + "x" * 40)
    config.save({"ai": "openai"})
    think = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "zzz"}
    service.answers += [reply(think, call()), reply(text="Added.")]
    out, cards = ask()
    assert out == "Added." and cards[0]["text"] == "Sweep"
    a, b = (g[2] for g in service.got)
    assert a["store"] is False and a["model"] == "gpt-6.2-sol" and a["tools"][0]["type"] == "function" and "max_output_tokens" not in a
    assert [i.get("type") for i in b["input"][-3:]] == ["reasoning", "function_call", "function_call_output"] and b["input"][-3]["encrypted_content"] == "zzz"


def test_model_lists(service):
    config.save_key("openai", "sk-" + "x" * 40)
    service.models = {"data": [{"id": i, "object": "model", "created": n} for n, i in enumerate(["gpt-5.4", "gpt-image-2", "gpt-6.2-sol", "gpt-6.2-sol-2026-01-01", "gpt-realtime-2", "whisper-1", "gpt-5.4-pro"])]}
    assert list(ai.models("openai")) == ["gpt-6.2-sol", "gpt-5.4"] and ai.models("gemini") == {}
    config.save_key("gemini", "x" * 39)
    service.models = {"data": [{"id": "models/" + i, "object": "model"} for i in ("gemini-flash-latest", "gemini-4-live", "gemini-embedding-2", "gemini-3.8-flash-tts")]}
    assert list(ai.models("gemini")) == ["gemini-flash-latest"]


@pytest.mark.parametrize("which, status, body, words", [
    ("openai", 401, {"error": {"message": "bad key", "code": "invalid_api_key"}}, "key was refused"),
    ("openai", 429, {"error": {"message": "x", "code": "insufficient_quota"}}, "run out of credit"),
    ("gemini", 400, {"error": {"message": "API key not valid. Please pass a valid API key."}}, "Google API key was refused"),
    ("gemini", 400, {"error": {"message": "Please pass a valid API key"}}, "Google API key was refused"),
    ("gemini", 404, {"error": {"message": "no such model"}}, "Pick another one"),
    ("local", 400, {"error": {"message": "gemma does not support tools"}}, "can not use tools"),
])
def test_errors_in_plain_words(service, monkeypatch, which, status, body, words):
    if which == "local":
        config.save({"ai": "local", "local_url": service.url + "/v1", "models": {"local": "gemma"}})
    else:
        config.save_key(which, "sk-" + "x" * 40)
        config.save({"ai": which})
    service.answers += [(status, body)] * 3
    with pytest.raises(ai.Problem, match=words):
        ask()


def test_nothing_is_running():
    config.save({"ai": "local", "local_url": "http://127.0.0.1:9/v1", "models": {"local": "m"}})
    with pytest.raises(ai.Problem, match="can't reach the model"):
        ask()


# ---------- Sign in with ChatGPT

def sign_in(service, web, scope=chatgpt.SCOPE, sub="u1", nonce=None, back=None, other=False, client="oaiapp_1", host="localhost:7940"):
    r = web.post("/api/chatgpt", json={"other": other}, headers={"host": host})
    assert r.status_code == 200, r.text
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.json()["url"]).query))
    claims = {"iss": chatgpt.ISSUER, "aud": client, "sub": sub, "email": "robin@example.com", "nonce": nonce or q["nonce"], "exp": time.time() + 600}
    service.token = {"access_token": "at1", "refresh_token": "rt1", "expires_in": 3600, "scope": scope, "id_token": jwt.encode(claims, RSA, "RS256", {"kid": "k"})}
    b = web.get("/auth/callback", params={"code": "c", "state": q["state"], "client_id": client, **(back or {})}, headers={"host": "127.0.0.1:7940"}, follow_redirects=False)
    assert b.status_code == 303 and b.headers["location"].endswith("/#settings")
    return q


def test_sign_in_and_answer(service, web):
    q = sign_in(service, web)
    assert q["client_id"] == "dynamic_agent_client" and q["redirect_uri"] == "http://127.0.0.1:7940/auth/callback" and q["agent_name_hint"] == "Kitchen Table OS" and q["ext_agent_host_id"].startswith("urn:uuid:")
    s = web.get("/api/settings")
    assert s.json()["ai"] == "chatgpt" and s.json()["ready"] and s.json()["chatgpt"]["email"] == "robin@example.com" and "rt1" not in s.text and "at1" not in s.text
    sent = next(g[2] for g in service.got if g[0] == "/token")
    assert sent["client_id"] == "oaiapp_1" and sent["redirect_uri"] == q["redirect_uri"] and sent["code_verifier"]
    service.models = {"models": [{"slug": "hidden", "visibility": "hide"}, {"slug": "gpt-x", "display_name": "GPT X", "visibility": "list"}]}
    service.answers += [reply(call(namespace="kitchen")), reply(text="Added.")]
    out, cards = ask()
    last = service.got[-1]
    assert out == "Added." and cards and last[1] == "Bearer at1" and last[2]["model"] == "gpt-x" and last[2]["tools"][0]["type"] == "namespace" and last[2]["input"][-2]["namespace"] == "kitchen"
    # the next time it uses the id that OpenAI gave
    again = sign_in(service, web)
    assert again["client_id"] == "oaiapp_1" and again["ext_agent_host_id"] == q["ext_agent_host_id"] and "agent_name_hint" not in again and again["id_token_hint"]
    assert web.post("/api/chatgpt/out").json() == {"confirmed": True} and not config.ready("chatgpt")
    assert set(json.loads(chatgpt.FILE.read_text())) == {"host_id", "client_id", "sub", "email"}


def test_renewing_the_sign_in(service, web):
    sign_in(service, web)
    chatgpt._write({**chatgpt._read(), "until": 0})
    service.token = {"access_token": "at2", "refresh_token": "rt2", "expires_in": 3600}
    assert chatgpt.token() == "at2" == chatgpt.token() and chatgpt._read()["refresh_token"] == "rt2" and chatgpt._read()["id_token"]
    chatgpt._write({**chatgpt._read(), "until": 0})
    service.token, service.token_status = {"error": "server_error"}, 503
    with pytest.raises(ai.Problem, match="could not renew"):
        chatgpt.token()
    assert chatgpt.signed_in()                                # a hiccup must not sign anybody out
    service.token, service.token_status = {"error": "invalid_grant"}, 400
    with pytest.raises(ai.Problem, match="has ended"):
        chatgpt.token()
    assert not chatgpt.signed_in()


@pytest.mark.parametrize("how, words", [
    ({"back": {"error": "access_denied"}}, "declined"), ({"back": {"state": "wrong"}}, "not started here"), ({"nonce": "wrong"}, "did not work"),
    ({"scope": "openid profile email"}, "did not allow"), ({"client": "dynamic_agent_client"}, "not complete"),
])
def test_a_sign_in_that_must_not_count(service, web, how, words):
    sign_in(service, web, **how)
    s = web.get("/api/settings").json()
    assert words in s["chatgpt"]["problem"] and not s["ais"]["chatgpt"]["ready"] and s["ai"] == "claude"


def test_another_account_only_on_request(service, web):
    sign_in(service, web)
    sign_in(service, web, sub="u2")
    assert "different ChatGPT account" in chatgpt.problem and chatgpt._read()["sub"] == "u1"
    q = sign_in(service, web, sub="u2", other=True, client="oaiapp_2")
    assert q["client_id"] == "dynamic_agent_client" and chatgpt._read()["client_id"] == "oaiapp_2"


def test_sign_in_only_on_the_computer_itself(web):
    r = web.post("/api/chatgpt", json={}, headers={"host": "box.tail1234.ts.net"})
    assert r.status_code == 400 and "on the computer that runs" in r.json()["detail"]

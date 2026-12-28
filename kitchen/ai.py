"""The AI services the assistant can use. Each has a small class with the same two steps: say() yields the answer in pieces and
returns the tools the model wants, give() hands it the results. brain.py does everything else, the same way for all of them.
"""
import json
import re
import time
from collections import namedtuple

from . import config, localai

Call = namedtuple("Call", "id name input")          # input is None if the model wrote something unreadable
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/"
OPENAI = "https://api.openai.com/v1"
NOT_CHAT = re.compile(r"audio|realtime|image|transcribe|tts|live|search|instruct|cyber|codex|embed|robotics|omni|decision|computer|^gpt.*-pro|-\d{4}-\d\d-\d\d$")


class Problem(Exception):
    """Something to tell the user in plain words."""


def _no_key(ai):
    return Problem(f"I need {config.AIS[ai]['needs']} before I can answer. You can set that up in Settings. Everything else works without it.")


def _arguments(text):
    try:
        a = json.loads(text or "{}")
        return a if isinstance(a, dict) else None
    except ValueError:
        return None


# ---------- Claude

class Claude:
    def __init__(self, model, rules, about, history, state, question, tools):
        self.model, self.tools = model, tools
        self.system = [{"type": "text", "text": rules}, {"type": "text", "text": about, "cache_control": {"type": "ephemeral"}}]
        self.messages = [*({"role": t["role"], "content": t["text"]} for t in history),
                         {"role": "user", "content": [{"type": "text", "text": state}, {"type": "text", "text": question}]}]

    def say(self):
        with claude_client().messages.stream(model=self.model, max_tokens=6000, system=self.system, tools=self.tools, messages=self.messages, output_config={"effort": "low"}) as stream:
            yield from stream.text_stream
            final = stream.get_final_message()
        if final.stop_reason == "refusal":
            raise Problem("I can't help with that one.")
        if final.stop_reason != "tool_use":
            return []
        self.messages.append({"role": "assistant", "content": final.content})
        return [Call(b.id, b.name, b.input if isinstance(b.input, dict) else None) for b in final.content if b.type == "tool_use"]

    def give(self, results):
        self.messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": out, "is_error": bad} for i, out, bad in results]})


# ---------- OpenAI, with an API key or with a ChatGPT plan

class OpenAI:
    """The Responses API. Nothing is stored at OpenAI's side (store=False), so each step sends the whole conversation."""

    def __init__(self, model, rules, about, history, state, question, tools, plan=False):
        self.model, self.plan, self.rules = model, plan, rules + "\n\n" + about
        self.tools = [{"type": "function", "name": t["name"], "description": t["description"], "parameters": t["input_schema"], "strict": False} for t in tools]
        if plan:                                      # a ChatGPT plan only takes tools in a group
            self.tools = [{"type": "namespace", "name": "kitchen", "description": "The user's notes, to-dos, reminders, calendar and weather.", "tools": self.tools}]
        self.input = [*({"role": t["role"], "content": t["text"]} for t in history), {"role": "user", "content": state + "\n\n" + question}]
        thinks = plan or re.match(r"gpt-([5-9]|\d\d)|o\d", model) and "chat" not in model
        self.more = {"reasoning": {"effort": "low"}, "include": ["reasoning.encrypted_content"]} if thinks else {}

    def say(self):
        items, done = [], False
        with openai_client("chatgpt" if self.plan else "openai").responses.create(model=self.model, instructions=self.rules, input=self.input, tools=self.tools, store=False, stream=True, **self.more) as stream:
            for e in stream:
                if e.type in ("response.output_text.delta", "response.refusal.delta"):
                    yield e.delta
                    continue
                if e.type == "response.output_item.done":
                    items.append(e.item)
                elif e.type in ("response.completed", "response.incomplete"):
                    done = True
                elif e.type == "response.failed":
                    raise _openai_problem(e.response.error.code if e.response.error else "", "chatgpt" if self.plan else "openai")
                elif e.type == "error":
                    raise _openai_problem(e.code, "chatgpt" if self.plan else "openai")
                yield ""                              # a moment to notice that the user pressed Stop
        if not done:
            raise Problem("The answer broke off. Try again.")
        self.input += [i.model_dump(mode="json", exclude_none=True, by_alias=True) for i in items]
        return [Call(i.call_id, i.name, _arguments(i.arguments)) for i in items if i.type == "function_call"]

    def give(self, results):
        self.input += [{"type": "function_call_output", "call_id": i, "output": out} for i, out, _ in results]


# ---------- Gemini, and models on your own computer

class Chat:
    """The older "chat completions" form, which nearly every other service and program understands."""

    def __init__(self, ai, model, rules, about, history, state, question, tools):
        self.ai, self.model = ai, model
        self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}} for t in tools]
        self.messages = [{"role": "system", "content": rules + "\n\n" + about}, *({"role": t["role"], "content": t["text"]} for t in history),
                         {"role": "user", "content": state + "\n\n" + question}]
        # The model that Kitchen Table fetched (localai.py) would otherwise think for minutes before each answer
        self.more = {"reasoning_effort": "low"} if ai == "gemini" else {"reasoning_effort": "none"} if ai == "local" and model.split(":")[0] == localai.OURS else {}

    def say(self):
        said, calls, why = "", {}, None
        with openai_client(self.ai).chat.completions.create(model=self.model, messages=self.messages, tools=self.tools, stream=True, **self.more) as stream:
            for chunk in stream:
                if not chunk.choices:
                    continue
                c = chunk.choices[0]
                why = c.finish_reason or why
                for n, t in enumerate(c.delta.tool_calls or []):
                    # Some services leave out the number, and then send each call whole
                    at = t.index if t.index is not None else len(calls) + n
                    if at in calls and t.id and calls[at]["id"] != t.id:
                        at = max(calls) + 1
                    call = calls.setdefault(at, {"id": t.id or f"call_{at}", "type": "function", "function": {"name": "", "arguments": ""}})
                    if t.function:
                        call["function"]["name"] += t.function.name or ""
                        call["function"]["arguments"] += t.function.arguments or ""
                    call.update(t.model_extra or {})  # Gemini wants its signature back with the call
                piece = c.delta.content or ""
                before = _shown(said)
                said += piece
                yield _shown(said)[len(before):]
        if why == "content_filter":
            raise Problem("I can't help with that one.")
        if not calls:
            return []
        calls = list(calls.values())
        wanted = [Call(c["id"], c["function"]["name"], _arguments(c["function"]["arguments"])) for c in calls]
        for c, w in zip(calls, wanted):
            if w.input is None:                       # sending unreadable arguments back would make the next step fail
                c["function"]["arguments"] = "{}"
        self.messages.append({"role": "assistant", "content": _shown(said) or None, "tool_calls": calls})
        return wanted

    def give(self, results):
        self.messages += [{"role": "tool", "tool_call_id": i, "content": out} for i, out, _ in results]


def _shown(text):
    """Without the thinking that some local models write at the start of their answer."""
    start = text.lstrip()
    if start.startswith("<think>"):
        return start.split("</think>", 1)[1].lstrip() if "</think>" in start else ""
    return "" if start and "<think>".startswith(start) else text


# ---------- choosing one

def conversation(rules, about, history, state, question, tools):
    s = config.get()
    ai = s["ai"]
    if not config.ready(ai):
        raise _no_key(ai)
    model = s["models"].get(ai) or config.AIS[ai]["model"]
    if not model:
        found = models(ai)
        if not found:
            raise Problem("There is no model to use yet. Settings, Assistant's AI explains how to get one." if ai == "local" else "This account has no model I can use.")
        model = next(iter(found))
    a = (model, rules, about, history, state, question, tools)
    return Claude(*a) if ai == "claude" else OpenAI(*a, plan=ai == "chatgpt") if ai in ("openai", "chatgpt") else Chat(ai, *a)


_clients = {}


def _client(ai, secret, make):
    if _clients.get(ai, (None,))[0] != secret:
        _clients[ai] = (secret, make())
    return _clients[ai][1]


def claude_client():
    import anthropic

    key = config.key("claude")
    return _client("claude", key, lambda: anthropic.Anthropic(api_key=key, max_retries=2, timeout=120))


def openai_client(ai):
    import openai

    if ai == "chatgpt":
        from . import chatgpt

        token = chatgpt.token()
        return _client(ai, token, lambda: openai.OpenAI(api_key=token, base_url=OPENAI, max_retries=0, timeout=120))
    key = config.key(ai)
    if ai == "local":
        url = config.get()["local_url"]
        # A model that has to be loaded from disk first can take minutes
        return _client(ai, (url, key), lambda: openai.OpenAI(api_key=key or "none", base_url=url, max_retries=0, timeout=600))
    return _client(ai, key, lambda: openai.OpenAI(api_key=key, base_url=GEMINI if ai == "gemini" else OPENAI, max_retries=2, timeout=120))


_lists = {}


def models(ai):
    """{id: what to show}, asked from the service itself, so that new models appear by themselves."""
    if config.AIS[ai].get("models"):
        return config.AIS[ai]["models"]
    if not config.ready(ai):
        return {}
    which = (config.key(ai), config.get()["local_url"] if ai == "local" else "")
    at, was, found = _lists.get(ai, (0, None, None))
    if was == which and time.time() - at < 60:
        return found
    with explained(ai):
        c = openai_client(ai)
        if ai == "chatgpt":
            got = c.get("/models", cast_to=object)
            found = {m["slug"]: m.get("display_name") or m["slug"] for m in got.get("models", []) if m.get("visibility") == "list"}
        else:
            all_ = sorted(c.with_options(timeout=15).models.list(), key=lambda m: -(getattr(m, "created", 0) or 0))
            ids = [m.id.removeprefix("models/") for m in all_]
            if ai != "local":
                ids = [i for i in ids if i.startswith("gpt-" if ai == "openai" else "gemini-") and "oss" not in i and not NOT_CHAT.search(i)]
            found = {i: i for i in ids if "embed" not in i}
    _lists[ai] = (time.time(), which, found)
    return found


# ---------- what went wrong, in plain words

class explained:
    """with explained("claude"): turns the errors of a service into a Problem."""

    def __init__(self, ai):
        self.ai = ai

    def __enter__(self):
        return self

    def __exit__(self, kind, e, _tb):
        if kind is None or not issubclass(kind, Exception) or issubclass(kind, Problem):
            return False
        import anthropic
        import httpx2
        import openai

        ai, who = self.ai, config.AIS[self.ai]["who"]
        sdk = anthropic if ai == "claude" else openai
        if isinstance(e, (sdk.APIConnectionError, httpx2.HTTPError)):
            if ai == "local":
                raise Problem(f"I can't reach the model at {config.get()['local_url']}. Is the program running? docs/ai.md has the usual causes.") from e
            raise Problem(f"I can't reach {who}. Check the internet connection.") from e
        if not isinstance(e, sdk.APIError):
            return False
        status, code = getattr(e, "status_code", None), str(getattr(e, "code", "") or "")
        words = str(e).lower()
        bad_key = status == 401 or any(w in words for w in ("api key not valid", "valid api key", "api_key_invalid"))
        print(f"{ai}: {status} the key was refused" if bad_key else f"{ai}: {status} {code} {type(e).__name__}: {str(e)[:300]}", flush=True)
        if code.startswith(("subscription_sharing", "chatpass")) or ai == "chatgpt":
            raise _openai_problem(code, ai, status) from e
        if "credit" in words or code == "insufficient_quota":
            raise Problem(f"The {who} account has run out of credit. You can add some at {config.AIS[ai]['site']}.") from e
        if bad_key:
            raise Problem(f"The {who} API key was refused. Check it in Settings.") from e
        if ai == "local" and "support tools" in words:
            raise Problem("This model can not use tools, so it can not read your notes. Pick another one in Settings; docs/ai.md has suggestions.") from e
        if status in (403, 404):
            raise Problem("I may not use the chosen model, or it no longer exists. Pick another one in Settings.") from e
        if status == 429:
            raise Problem(f"I have reached the limit of the {who} account for now. Try again in a minute.") from e
        raise Problem(f"{who} returned an error{f' ({status})' if status else ''}. Try again in a moment.") from e


def _openai_problem(code, ai, status=None):
    code = str(code or "")
    if code == "subscription_sharing_usage_limit_exceeded":
        return Problem("You have reached a usage limit of your ChatGPT plan, or the limit set for this app. See chatgpt.com/settings/usage.")
    if code == "subscription_sharing_user_not_eligible":
        return Problem("OpenAI does not allow this ChatGPT account to be used in other apps yet. You can use an OpenAI API key instead, in Settings.")
    if code == "subscription_sharing_unsupported_capability":
        return Problem("Your ChatGPT plan can not be used with this model here. Pick another one in Settings.")
    if ai == "chatgpt" and status == 401 or code == "subscription_sharing_invalid_user":
        return Problem("ChatGPT no longer accepts the sign-in. Sign in again in Settings.")
    if ai == "chatgpt" and status == 403:
        return Problem("OpenAI does not allow this ChatGPT account to be used here. You can use an OpenAI API key instead, in Settings.")
    if code == "insufficient_quota":
        return Problem(f"The OpenAI account has run out of credit. You can add some at {config.AIS['openai']['site']}.")
    if code == "rate_limit_exceeded" or status == 429:
        return Problem("I have reached the limit of the OpenAI account for now. Try again in a minute.")
    return Problem("OpenAI could not finish the answer. Try again in a moment.")

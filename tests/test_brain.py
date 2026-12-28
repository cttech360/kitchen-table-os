import threading
from types import SimpleNamespace as N

import pytest

from kitchen import ai, brain, config, reminders, todos, vault


class Stream:
    def __init__(self, blocks, stop):
        self.final = N(content=blocks, stop_reason=stop)
        self.text_stream = [b.text for b in blocks if b.type == "text"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def get_final_message(self):
        return self.final


@pytest.fixture
def model(monkeypatch):
    calls, answers = [], []

    def stream(**kw):
        calls.append({**kw, "messages": list(kw["messages"])})
        return Stream(*answers.pop(0))
    config.save_key("claude", "sk-ant-" + "x" * 40)
    monkeypatch.setattr(ai, "claude_client", lambda: N(messages=N(stream=stream)))
    return N(calls=calls, answers=answers)


text = lambda s: N(type="text", text=s)  # noqa: E731
tool = lambda name, **a: N(type="tool_use", id="t1", name=name, input=a)  # noqa: E731


def ask(q, cancel=None, **kw):
    cards = []
    return "".join(brain.respond(q, cancel or threading.Event(), on_card=cards.append, **kw)), cards


def test_tool_round_changes_the_notes_and_shows_a_card(model):
    model.answers += [([text("Sure."), tool("add_todo", text="Call the plumber", due="2030-02-01")], "tool_use"), ([text("Added.")], "end_turn")]
    out, cards = ask("add a to-do to call the plumber friday")
    assert out == "Sure.\nAdded." and cards[0]["text"] == "Call the plumber" and cards[0]["undo"]
    result = model.calls[1]["messages"][-1]["content"][0]
    assert result["tool_use_id"] == "t1" and "Added to This week" in result["content"]
    assert [t["role"] for t in brain.turns()] == ["user", "assistant"]


def test_state_goes_with_the_question_and_not_in_the_cached_part(model):
    config.save({"address": "Robin"})
    todos.add("Call the bank")
    model.answers.append(([text("Hi.")], "end_turn"))
    ask("hello", spoken=True)
    c = model.calls[0]
    assert "Call the bank" in c["messages"][-1]["content"][0]["text"] and "Spoken" in c["messages"][-1]["content"][1]["text"]
    assert "Call the bank" not in str(c["system"]) and "Robin" in c["system"][0]["text"]


def test_a_bad_tool_call_is_told_to_the_model(model):
    model.answers += [([tool("change_todo", id="nope", state="done")], "tool_use"), ([tool("read_note", path="../../etc/passwd.md")], "tool_use"), ([tool("add_reminder", text="x")], "tool_use"), ([text("Sorry.")], "end_turn")]
    out, cards = ask("do it")
    assert out.strip() == "Sorry." and cards == [] and all(model.calls[n]["messages"][-1]["content"][0]["is_error"] for n in (1, 2, 3))


def test_every_tool_runs():
    p = brain.run_tool("add_project", {"title": "Shop"})[1]
    c = brain.run_tool("add_todo", {"text": "Sweep", "project": "shop"})[1]
    r = brain.run_tool("add_reminder", {"text": "Bins", "at": "2030-01-30T20:00"})[1]
    calls = {"search_notes": {"query": "sweep"}, "read_note": {"path": p["path"]}, "list_notes": {}, "worklog": {}, "calendar": {}, "weather": {}, "change_todo": {"id": c["id"], "state": "done"},
             "change_reminder": {"id": r["id"], "done": True}, "log": {"section": "done", "text": "Swept"}, "remember": {"fact": "Likes tea"}, "save_note": {"title": "Tea", "text": "Green", "kind": "decision"}}
    for name, a in calls.items():
        out, card = brain.run_tool(name, a)
        assert out and (card is None or card["undo"]), name
    assert {t["name"] for t in brain.TOOLS} == set(calls) | {"add_project", "add_todo", "add_reminder"}
    assert "Likes tea" in brain._about() and "TODO:" not in brain._about() and reminders.listed() == []


def test_stopping_keeps_what_was_said(model):
    model.answers.append(([text("One. "), text("Two.")], "end_turn"))
    stop = threading.Event()
    g = brain.respond("count", stop)
    assert next(g) == "One. "
    stop.set()
    assert list(g) == [] and brain.turns()[-1]["text"].endswith(brain.STOPPED)


def test_without_a_key_it_says_so():
    with pytest.raises(ai.Problem, match="API key"):
        ask("hello")
    assert brain.turns() == []


def test_undo_of_a_fact(model):
    before = vault.read(vault.MEMORY)
    c = brain.run_tool("remember", {"fact": "Likes tea"})[1]
    vault.undo(c["undo"])
    assert vault.read(vault.MEMORY) == before

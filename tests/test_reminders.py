import datetime as dt

import pytest

from conftest import NOW
from kitchen import push, reminders, vault


def test_once():
    c = reminders.add("Call the roofer", "2030-01-30T17:00")
    assert c["when"] == "Wednesday, January 30 at 5 PM"
    assert reminders.run_due(NOW) == []
    got = reminders.run_due(dt.datetime(2030, 1, 30, 17, 0, 5))
    assert [x["title"] for x in got] == ["Reminder"] and reminders.listed()[0]["state"] == "sent"
    assert reminders.run_due(dt.datetime(2030, 1, 30, 17, 1)) == []
    reminders.change(c["id"], done=True)
    assert reminders.listed() == []


def test_past_is_refused_and_undo():
    with pytest.raises(ValueError):
        reminders.add("x", "2030-01-30T08:00")
    c = reminders.add("x", "2030-01-30T10:00")
    vault.undo(c["undo"])
    assert reminders.listed() == []


def test_repeating_moves_on_and_only_the_latest_missed_one_is_sent():
    c = reminders.add("Bins", "2030-01-30T07:00", "weekly", ["mon", "thu"])
    assert c["at"] == "2030-01-31T07:00" and c["repeat"] == "every Monday and Thursday"
    got = reminders.run_due(dt.datetime(2030, 2, 5, 8, 0))
    assert len(got) == 1 and got[0]["at"] == "2030-02-04T07:00" and got[0]["title"].startswith("Late")
    assert {x["state"]: x["at"] for x in reminders.listed()} == {"sent": "2030-02-04T07:00", "waiting": "2030-02-07T07:00"}
    reminders.run_due(dt.datetime(2030, 2, 7, 7, 0))
    assert len(reminders.listed()) == 2                 # the copy is replaced, not piled up


def test_last_day_of_the_month():
    c = reminders.add("Rent", "2030-01-31T09:00", "monthly")
    reminders.run_due(dt.datetime(2030, 1, 31, 9, 0))
    assert next(x for x in reminders.listed() if x["id"] == c["id"])["at"] == "2030-02-28T09:00"


def test_only_known_push_services():
    keys = {"p256dh": "a", "auth": "b"}
    for bad in ("http://fcm.googleapis.com/x", "https://localhost/x", "https://evil.example/fcm.googleapis.com", "https://fcm.googleapis.com.evil.example/x"):
        with pytest.raises(ValueError):
            push.subscribe({"endpoint": bad, "keys": keys})
    push.subscribe({"endpoint": "https://web.push.apple.com/x", "keys": keys})
    assert push.count() == 1 and len(push.public_key()) == 87

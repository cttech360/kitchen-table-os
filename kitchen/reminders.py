"""Reminders at a moment, once or repeating. Kept in the data folder, not in the notes.

When one is due it goes to every device with notifications on and to every open page, and waits on Home until it is done.
One that was missed while Kitchen Table was off comes late and says so.
"""
import calendar
import datetime as dt
import json
import re
import secrets

from . import config, push, vault

FILE = config.DATA / "reminders.json"
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
KINDS = ("daily", "weekdays", "weekly", "monthly", "yearly")
KEEP = dt.timedelta(days=7)
heard = []                         # functions that get a card when it is due (the open pages)


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _save(items):
    config.write_private(FILE, json.dumps(items, indent=1))


def _now():
    return config.now().replace(second=0, microsecond=0)


def _iso(t):
    return t.isoformat(timespec="minutes")


def _when(at):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?", str(at)):
            raise ValueError
        t = dt.datetime.fromisoformat(str(at)).replace(second=0)
    except ValueError:
        raise ValueError("The time must look like 2030-01-31T17:00.") from None
    if t > _now() + dt.timedelta(days=731):
        raise ValueError("That is more than two years away.")
    return t


def _rule(kind, days, at):
    if kind not in KINDS:
        raise ValueError("It can repeat " + ", ".join(KINDS) + ", nothing else.")
    if kind == "weekdays":
        kind, days = "weekly", DAYS[:5]
    try:
        nums = sorted({DAYS.index(str(d).lower()[:3]) for d in days or []}) if kind == "weekly" else []
    except ValueError:
        raise ValueError("The days must be mon, tue, wed, thu, fri, sat or sun.") from None
    return {"kind": kind, "days": nums or [at.weekday()], "month": at.month, "day": at.day}


def _hits(r, day):
    if r["kind"] == "daily":
        return True
    if r["kind"] == "weekly":
        return day.weekday() in r["days"]
    last = calendar.monthrange(day.year, day.month)[1]             # the 31st becomes the last day of a short month
    return day.day == min(r["day"], last) and (r["kind"] == "monthly" or day.month == r["month"])


def _next(r, clock, after):
    day = after.date()
    while True:
        t = dt.datetime.combine(day, clock)
        if t > after and _hits(r, day):
            return t
        day += dt.timedelta(days=1)


def _says(r):
    if not r:
        return ""
    names = [calendar.day_name[n] for n in r["days"]]
    names = "weekday" if r["days"] == [0, 1, 2, 3, 4] else " and ".join(x for x in (", ".join(names[:-1]), names[-1]) if x)
    return {"daily": "every day", "weekly": f"every {names}", "monthly": f"every month on day {r['day']}",
            "yearly": f"every year on {calendar.month_name[r['month']]} {r['day']}"}[r["kind"]]


def card(i, x, undo=None):
    t = dt.datetime.fromisoformat(x["at"])
    return {"kind": "reminder", "id": i, "text": x["text"], "at": x["at"], "when": f"{config.day_name(t)} at {config.clock(t)}",
            "state": x["state"], "repeat": _says(x.get("repeat")), "undo": undo}


def _back(i, before):
    def step():
        items = _load()
        items.pop(i, None) if before is None else items.update({i: before})
        _save(items)
    return step


def add(text, at, repeat=None, days=None):
    text = " ".join(str(text).split())[:200]
    if not text:
        raise ValueError("What is the reminder about?")
    with vault.lock:
        t, items = _when(at), _load()
        if len(items) >= 200:
            raise ValueError("There are too many reminders.")
        if not repeat and t < _now():
            raise ValueError(f"That time has passed. It is now {_iso(_now())}.")
        x = {"text": text, "at": _iso(t), "state": "waiting"}
        if repeat:                                                  # "every day at 7", said at 9, starts tomorrow
            x["repeat"] = _rule(repeat, days, t)
            x["at"] = _iso(_next(x["repeat"], t.time(), max(_now(), t - dt.timedelta(minutes=1))))
        i = secrets.token_hex(4)
        items[i] = x
        _save(items)
        return card(i, x, vault.remember_undo(_back(i, None)))


def change(i, at=None, text=None, done=None, skip=None):
    """A new time, new words, done (for good), or skip only the next time of a repeating one."""
    with vault.lock:
        items = _load()
        old = items.get(str(i))
        if not old:
            raise vault.Changed("That reminder no longer exists.")
        x = dict(old)
        if text is not None:
            x["text"] = " ".join(str(text).split())[:200] or old["text"]
        if at:
            t = _when(at)
            if t < _now():
                raise ValueError("That time has passed.")
            x.update(at=_iso(t), state="waiting")
            if x.get("repeat"):
                r = x["repeat"]
                x["repeat"] = {**r, "month": t.month, "day": t.day, "days": r["days"] if len(r["days"]) > 1 else [t.weekday()]}
        if skip and x.get("repeat"):
            t = dt.datetime.fromisoformat(x["at"])
            x["at"] = _iso(_next(x["repeat"], t.time(), t))
        if done is not None:
            x["state"] = "done" if done else "waiting" if x["at"] > _iso(_now()) else "sent"
        if x["state"] == "done":
            x["closed"] = _iso(_now())
        items[str(i)] = x
        _save(items)
        return card(str(i), x, vault.remember_undo(_back(str(i), old)))


def listed():
    """Open ones, soonest first."""
    with vault.lock:
        return sorted((card(i, x) for i, x in _load().items() if x["state"] != "done"), key=lambda c: c["at"])


def run_due(now=None):
    """Send what is due and move repeating ones on. Returns the cards that were due."""
    now, out = now or config.now(), []
    with vault.lock:
        items = _load()
        before = json.dumps(items)
        for i, x in list(items.items()):
            if x["state"] == "done" and dt.datetime.fromisoformat(x.get("closed", x["at"])) < now - KEEP:
                del items[i]
            if x["state"] != "waiting" or dt.datetime.fromisoformat(x["at"]) > now:
                continue
            at = dt.datetime.fromisoformat(x["at"])
            if x.get("repeat"):                                     # a copy waits on Home, the entry itself moves on
                nxt = _next(x["repeat"], at.time(), at)
                while nxt <= now:                                   # Kitchen Table was off for several: only the latest one
                    at, nxt = nxt, _next(x["repeat"], at.time(), nxt)
                x["at"] = _iso(nxt)
                i = next((k for k, y in items.items() if y.get("of") == i), secrets.token_hex(4))
                items[i] = {"text": x["text"], "at": _iso(at), "state": "sent", "of": next(k for k, y in items.items() if y is x)}
            else:
                x["state"] = "sent"
            c = card(i, items[i])
            c["title"] = "Reminder" if now - at < dt.timedelta(minutes=10) else f"Late reminder, for {config.clock(at)}" + (f" on {at:%A}" if at.date() != now.date() else "")
            out.append(c)
        if json.dumps(items) != before:
            _save(items)                                            # first, so that a crash can not send it over and over
    for c in out:
        push.send(c["title"], c["text"], tag=c["id"])
        for tell in heard:
            tell(c)
    return out

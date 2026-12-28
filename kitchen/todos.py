"""Projects and their to-dos: lines like "- [ ] Call the plumber (due 2030-01-31)" in the notes.

A to-do's id is made from its note and its words without the date, so it survives a restart, a tick and a new date.
"""
import datetime as dt
import hashlib
import re

from . import config, vault

LINE = re.compile(r"^(\s*[-*] )\[( |x|X|/)\] (.*)$")
DUE = re.compile(r"^\s*(\d{4}-\d\d-\d\d)\b\s*[:\-]?\s*|\s*\(?\b(?:due|by|on):?\s+(\d{4}-\d\d-\d\d)\)?", re.I)
MARK = {"todo": " ", "doing": "/", "done": "x"}
STATUSES = ("idea", "active", "paused", "done")
WEEK = "This week"


def _state(mark):
    return {" ": "todo", "/": "doing"}.get(mark, "done")


def _plain(text):
    """Without dates, links and marks: as a person would say it."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", DUE.sub("", text))
    return re.sub(r"[*`]", "", text).strip(" ,") or text.strip()


def _due(text):
    for m in DUE.finditer(text):
        try:
            return str(dt.date.fromisoformat(m.group(1) or m.group(2)))
        except ValueError:
            continue
    return ""


def _scan(name, project, heading, live=True):
    out, section = [], ""
    for i, line in enumerate(vault.read(name).split("\n")):
        if line.startswith("## "):
            section = line[3:].strip().lower()
        m = LINE.match(line)
        if m and section == heading and m.group(3).strip() and not m.group(3).upper().startswith("TODO"):
            out.append({"path": name, "project": project, "live": live, "line": i, "raw": line, "words": m.group(3),
                        "text": _plain(m.group(3)), "due": _due(m.group(3)), "state": _state(m.group(2))})
    return out


def projects():
    out = []
    for name in vault.notes():
        if not re.fullmatch(r"os/projects/[^/]+\.md", name) or name.lower().endswith("/readme.md"):
            continue
        text = vault.read(name)
        field = lambda f: next((m.strip() for m in re.findall(rf"(?m)^- {f}:[ \t]*(.*)$", text)), "")  # noqa: B023,E731
        status = (re.findall(r"\w+", field("Status").lower()) or [""])[0]
        status = status if status in STATUSES else "active"
        name_ = vault.title(text, name.split("/")[-1][:-3])
        out.append({"path": name, "title": name_, "status": status, "goal": field("Goal"), "target": _due(field("Target date")),
                    "todos": _scan(name, name_, "next actions", status == "active")})
    return _ids(out)


def _ids(projs):
    for p in projs:
        number(p["todos"])
    return projs


def number(todos):
    seen = {}
    for t in todos:
        key = f"{t['path']}|{DUE.sub('', t['words']).strip()}"
        n = seen[key] = seen.get(key, 0) + 1
        t["id"] = hashlib.sha256(f"{key}|{n}".encode()).hexdigest()[:8]
    return todos


def week():
    return number(_scan(vault.PRIORITIES, WEEK, "this week"))


def everything():
    return {t["id"]: t for t in week() + [t for p in projects() for t in p["todos"] if p["status"] != "done"]}


def card(t, undo=None):
    return {"kind": "todo", **{k: t[k] for k in ("id", "text", "project", "path", "due", "state", "line")}, "undo": undo}


def _find(i):
    t = everything().get(str(i))
    if not t:
        raise vault.Changed("That to-do was changed or removed in the meantime.")
    return t


def _again(t, undo):
    pool = week() if t["path"] == vault.PRIORITIES else next(p["todos"] for p in projects() if p["path"] == t["path"])
    return card(next(x for x in pool if x["line"] == t["line"]), undo)


def change(i, state=None, due=None, text=None):
    """Any of: state, a new due date ("" removes it), new words. Returns the card."""
    if state is not None and state not in MARK:
        raise ValueError("The state must be todo, doing or done.")
    if due:
        try:
            due = str(dt.date.fromisoformat(str(due)))
        except ValueError:
            raise ValueError("The date must look like 2030-01-31.") from None
    with vault.lock:
        t = _find(i)
        words = t["words"].rstrip()
        if text is not None:
            text = " ".join(str(text).split())
            if not text or len(text) > 300:
                raise ValueError("The words are empty or too long.")
            words = text + (f" (due {t['due']})" if t["due"] and not _due(text) else "")
        if due is not None:
            words = DUE.sub("", words).strip() + (f" (due {due})" if due else "")
        m = LINE.match(t["raw"])
        line = f"{m.group(1)}[{MARK[state] if state else m.group(2)}] {words}"
        if line == t["raw"]:
            return card(t)
        steps = [vault.edit(t["path"], t["line"], t["raw"], line)]
        if state == "done" and t["state"] != "done":
            steps.append(vault.log("done", f"{config.now():%H:%M} Completed: {t['text']} ({t['project']})"))
        return _again(t, vault.remember_undo(*steps))


def project(name):
    """The project this name means: exact, then the only one that contains all the words."""
    projs = projects()
    want = str(name).strip().lower()
    for p in projs:
        if want in (p["title"].lower(), p["path"].lower(), p["path"].split("/")[-1][:-3]):
            return p
    words = re.findall(r"\w+", want)
    hits = [p for p in projs if words and all(w in p["title"].lower() for w in words)]
    if len(hits) != 1:
        raise ValueError(f"Which project is {name!r}? There are: {', '.join(p['title'] for p in projs) or 'none yet'}.")
    return hits[0]


def add(text, where="", due=""):
    """A new to-do, in a project or (without one) in this week's priorities."""
    text = " ".join(str(text).split())
    if not text or len(text) > 300:
        raise ValueError("The to-do is empty or too long.")
    if due:
        try:
            text = f"{DUE.sub('', text).strip()} (due {dt.date.fromisoformat(str(due))})"
        except ValueError:
            raise ValueError("The date must look like 2030-01-31.") from None
    with vault.lock:
        name = project(where)["path"] if where and where.lower() != WEEK.lower() else vault.PRIORITIES
        line = f"- [ ] {text}"
        back = vault.insert(name, WEEK if name == vault.PRIORITIES else "Next actions", line, empty=("- [ ]", "-"))
        pool = week() if name == vault.PRIORITIES else next(p["todos"] for p in projects() if p["path"] == name)
        return card([t for t in pool if t["raw"] == line][-1], vault.remember_undo(back))


def new_project(title, goal=""):
    goal = " ".join(str(goal).split())[:300]
    name, back = vault.new_note("os/projects", title, f"- Status: active\n- Goal: {goal}\n- Why it matters:\n- Target date:\n\n## Next actions\n\n## Notes")
    return {"kind": "note", "text": " ".join(str(title).split()), "project": "New project", "path": name, "undo": vault.remember_undo(back)}


def set_status(path, status):
    if status not in STATUSES:
        raise ValueError("Unknown status.")
    if not re.fullmatch(r"os/projects/[^/]+\.md", str(path)) or not vault.read(path):
        raise ValueError("There is no such project.")
    with vault.lock:
        lines = vault.read(path).split("\n")
        at = next((i for i, l in enumerate(lines) if l.startswith("- Status:")), None)
        if at is None:
            lines.insert(next((i for i, l in enumerate(lines) if l.startswith("# ")), -1) + 1, f"- Status: {status}")
            vault.write(path, "\n".join(lines))
        elif lines[at] != f"- Status: {status}":
            vault.edit(path, at, lines[at], f"- Status: {status}")

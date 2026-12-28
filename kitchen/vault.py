"""Everything that reads or writes the notes. Every change can be undone for a while (see undo)."""
import re
import secrets
import shutil
import threading
import time

from . import config

lock = threading.RLock()
UNDO_S = 1800
_undo = {}                         # token -> {"at", "steps"}; a step is a function that takes one change back
DAILY = "# {date}\n\n## Done\n-\n\n## Decisions\n-\n\n## Notes / ideas\n-\n\n## Next\n-\n"
PRIORITIES = "os/priorities.md"
MEMORY = "knowledge/assistant/memory.md"
SECTIONS = {"done": "Done", "decisions": "Decisions", "notes": "Notes / ideas", "next": "Next"}


class Changed(ValueError):
    """The note is no longer what the caller saw."""


def root():
    return config.VAULT


def exists():
    return (root() / "AGENTS.md").is_file() or (root() / "os").is_dir()


def create():
    """Fill an empty folder from the template. Never overwrites a file."""
    root().mkdir(parents=True, exist_ok=True)
    for src in sorted(config.TEMPLATE.rglob("*")):
        dst = root() / src.relative_to(config.TEMPLATE)
        if src.is_dir():
            dst.mkdir(exist_ok=True)
        elif not dst.exists():
            shutil.copyfile(src, dst)
    (root() / "os/projects").mkdir(parents=True, exist_ok=True)          # git and zip files drop empty folders


def path_of(rel):
    """A note inside the vault, or ValueError: no way out through .. or links, and no hidden folders."""
    p = (root() / str(rel)).resolve()
    if root() not in p.parents or p.suffix != ".md" or any(x.startswith(".") for x in p.relative_to(root()).parts):
        raise ValueError("There is no such note.")
    return p


def rel(p):
    return p.relative_to(root()).as_posix()


def read(name):
    try:
        return path_of(name).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def write(name, text):
    p = path_of(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(p)


def notes():
    """All notes, as relative names. Links that lead outside the vault are left out."""
    out = []
    for p in root().rglob("*.md"):
        r = p.relative_to(root())
        if not any(x.startswith(".") for x in r.parts) and not p.is_symlink() and p.is_file():
            out.append(r.as_posix())
    return sorted(out)


def title(text, fallback):
    return next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), fallback)


# ---------- undo

def remember_undo(*steps):
    for k in [k for k, u in _undo.items() if time.time() - u["at"] > UNDO_S]:
        del _undo[k]
    token = secrets.token_hex(6)
    _undo[token] = {"at": time.time(), "steps": steps}
    return token


def undo(token):
    with lock:
        u = _undo.pop(str(token), None)
        if not u or time.time() - u["at"] > UNDO_S:
            raise Changed("That can no longer be undone.")
        for step in reversed(u["steps"]):
            step()


def edit(name, at, old, new):
    """Replace line `at` (None as `new` removes it). Returns the step that takes it back."""
    with lock:
        lines = read(name).split("\n")
        if not 0 <= at < len(lines) or lines[at] != old:
            raise Changed("The note was changed in the meantime. Nothing was done.")
        lines[at:at + 1] = [] if new is None else [new]
        write(name, "\n".join(lines))

    def back():
        now = read(name).split("\n")
        if new is None:
            now.insert(min(at, len(now)), old)
        else:
            i = at if at < len(now) and now[at] == new else next((i for i, l in enumerate(now) if l == new), None)
            if i is None:
                raise Changed("The note was changed in the meantime, so nothing was undone.")
            now[i] = old
        write(name, "\n".join(now))
    return back


def insert(name, section, line, empty=("-",)):
    """Add a line at the end of `## section`, creating it if needed. A lonely "-" is a placeholder. Returns the step back."""
    with lock:
        before = read(name)
        lines = before.rstrip("\n").split("\n")
        at = next((i for i, l in enumerate(lines) if l.strip().lower() == f"## {section}".lower()), None)
        if at is None:
            lines += ["", f"## {section}"]
            at = len(lines) - 1
        end = next((i for i in range(at + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        blank = next((i for i in range(at + 1, end) if lines[i].strip() in empty), None)
        if blank is not None:
            lines[blank] = line
        else:
            while end > at + 1 and not lines[end - 1].strip():
                end -= 1
            lines.insert(end, line)
            if end + 1 < len(lines) and lines[end + 1].startswith("## "):
                lines.insert(end + 1, "")
        write(name, "\n".join(lines) + "\n")

    def back():
        now = read(name).split("\n")
        i = next((i for i in range(len(now) - 1, -1, -1) if now[i] == line), None)
        if i is None:
            raise Changed("The note was changed in the meantime, so nothing was undone.")
        if blank is None:
            del now[i]
        else:
            now[i] = empty[0]
        write(name, "\n".join(now))
    return back


# ---------- worklog

def log_name(day=None):
    day = day or config.today()
    return f"worklog/{day.year}/{day}.md"


def log(section, text, day=None):
    """One line in the day's entry. Returns the step back."""
    with lock:
        name = log_name(day)
        if not path_of(name).is_file():
            write(name, DAILY.format(date=day or config.today()))
        return insert(name, SECTIONS[section], f"- {text}")


def items(text):
    """{heading in lower case: [bullet text]} without placeholders."""
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = out.setdefault(line[3:].strip().lower(), [])
        elif cur is not None:
            m = re.match(r"\s*(?:[-*]|\d+\.)\s+(?:\[[ xX/]\]\s+)?(\S.*?)\s*$", line)
            if m and not m.group(1).upper().startswith("TODO"):
                cur.append(m.group(1))
    return out


def worklog(days=7):
    """The newest entries, newest first."""
    names = sorted((n for n in notes() if re.fullmatch(r"worklog/\d{4}/\d{4}-\d\d-\d\d\.md", n)), reverse=True)[:days]
    return [{"date": n[-13:-3], "path": n, **{k: items(read(n)).get(s.lower(), []) for k, s in SECTIONS.items()}} for n in names]


# ---------- new notes

def slug(text):
    return re.sub(r"[^\w]+", "-", text.lower()).strip("-_")[:60].strip("-") or "note"


def new_note(folder, heading, body):
    """A new file; never replaces one. Returns (name, step back)."""
    heading = " ".join(str(heading).split())[:120]
    if not heading:
        raise ValueError("The note needs a title.")
    with lock:
        base, n = f"{folder}/{slug(heading)}", 1
        while path_of(name := f"{base}{f'-{n}' if n > 1 else ''}.md").exists():
            n += 1
        text = f"# {heading}\n\n{body.strip()}\n"
        write(name, text)

    def back():
        if read(name) != text:
            raise Changed("The note was changed in the meantime, so it was kept.")
        path_of(name).unlink()
    return name, back

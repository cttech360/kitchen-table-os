"""Search in the notes by words (BM25), with a little word-stemming. Entirely on this computer."""
import math
import re
import threading
from collections import Counter

from . import vault

STOP = set("a about an and any are as at be been but by can could did do does for from had has have how i if in is it its me my not of on or our please "
           "should so tell that the their them then there these they this to was we were what when where which who why will with would you your".split())
SKIP = ("templates/", ".claude/")
_lock = threading.Lock()
_ix = {"stamp": None, "chunks": [], "words": [], "df": Counter(), "avg": 1.0}


def _stem(w):
    for s in ("ing", "ies", "ed", "es", "s"):
        if w.endswith(s) and len(w) - len(s) >= 3:
            return w[:-len(s)] + ("y" if s == "ies" else "")
    return w


def _words(s):
    return [_stem(w) for w in re.findall(r"\w+", s.lower()) if w not in STOP]


def passages(name, text):
    """[(heading, words)]: a heading with what is under it, long parts cut up."""
    out, title, head, buf = [], name.split("/")[-1][:-3], "", []

    def flush():
        body = re.sub(r"\s+", " ", " ".join(buf)).strip()
        if body:
            out.append((f"{title} > {head}" if head else title, body))
        buf.clear()

    for line in text.split("\n"):
        m = re.match(r"(#{1,4})\s+(.*)", line)
        if m:
            flush()
            if len(m.group(1)) == 1:
                title, head = m.group(2).strip(), ""
            else:
                head = m.group(2).strip()
            continue
        plain = re.sub(r"[`*_|]+", " ", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"^\s*(?:[-*]|\d+\.)\s+(?:\[[ xX/]\]\s*)?", "", line))).strip()
        if plain and not re.fullmatch(r"[-: ]+", plain):
            buf.append(plain)
            if sum(len(b) for b in buf) > 700:
                flush()
    flush()
    return out


def _index():
    names = [n for n in vault.notes() if not n.startswith(SKIP)]
    stamp = tuple((n, s.st_mtime_ns, s.st_size) for n in names if (s := vault.path_of(n).stat()))
    if stamp != _ix["stamp"]:
        chunks = [{"path": n, "head": h, "text": t} for n in names for h, t in passages(n, vault.read(n))]
        words = [Counter(_words(f"{c['head']} {c['head']} {c['path']} {c['text']}")) for c in chunks]
        _ix.update(stamp=stamp, chunks=chunks, words=words, df=Counter(w for c in words for w in c), avg=(sum(sum(c.values()) for c in words) / max(1, len(words))) or 1.0)
    return _ix


def find(q, limit=8):
    """Best notes first: [{path, head, text}], one passage per note."""
    with _lock:
        ix = _index()
        n, best = len(ix["chunks"]), {}
        want = {w: math.log(1 + (n - ix["df"][w] + .5) / (ix["df"][w] + .5)) for w in set(_words(str(q)[:500])) if ix["df"].get(w)}
        for i, c in enumerate(ix["words"]):
            size = sum(c.values())
            score = sum(idf * c[w] * 2.2 / (c[w] + 1.2 * (.25 + .75 * size / ix["avg"])) for w, idf in want.items() if c.get(w))
            path = ix["chunks"][i]["path"]
            if score > best.get(path, (0, 0))[0]:
                best[path] = (score, i)
        return [dict(ix["chunks"][i]) for _, i in sorted(best.values(), key=lambda x: -x[0])[:limit]]

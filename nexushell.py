#!/usr/bin/env python3
"""NexuShell memory engine - v0 draft (MS, 2026-11-27).

Standard library only. Owns ONE plain file: the memory.
Default home: ~/.nexushell (override with $NEXUSHELL_HOME).
Memory file: memory.jsonl - first line is a version header,
then one JSON object per remembered command:
{"cmd", "cwd", "ts", "shell"}. The "shell" field names the shell
the command ran in ("bash" or "fish"); entries written before it
existed carry no field and load as untagged - old files never
break. The shell tag is the Smart Mechanism's learning: suggest
ranks with it (below), and smart reads it back as data.

Nothing leaves the machine. No telemetry. The file is the user's.

Commands:
  remember "<cmd>" "<cwd>" ["<shell>"]   append a command to the memory
  suggest [--one] [--shell "<shell>"] "<prefix>" "<cwd>"
                             best matches, best first
  forget "<cmd>"             remove every entry with this exact text
  export "<path>"            write the whole memory to <path>
  import "<path>"            merge a memory file into this one
  fish-sync "<path>"         merge memory into a fish_history file
  book "<folder>"            print the folder's .nexushell-book commands
  stats                      counts: entries, folders, top commands
  smart                      the learning, shown: per-shell counts and tops
  form "<line>" fish|bash    the line's fixed form in the other shell
  seal                       snapshot the memory under the Arbiter's seal
  verify                     compare the memory against the seal
  lock                       freeze the memory (remember refuses)
  unlock                     unfreeze the memory
  rollback                   restore the sealed memory (keeps a copy first)
  audit                      print the Arbiter's audit log

Arbiter data lives in arbiter/ inside the NexuShell home:
sealed-memory.jsonl (the sealed snapshot), seal.json (its record),
LOCK (the lock marker), audit.jsonl (the append-only audit log),
pre-rollback-memory.jsonl (the state kept before a rollback).

Project books (Phase 5): a project folder may carry a plain-text
.nexushell-book - one command per line, blank lines and lines
starting with # ignored. suggest reads it for that folder and the
book command prints it. The book belongs to the project, not to
the memory: the engine reads it and never writes it, and export,
import, and stats do not touch books.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
from collections import Counter

SHELLS = ("bash", "fish")

VERSION = 1
HEADER = {"v": VERSION, "kind": "nexushell-memory"}


def home():
    return os.environ.get(
        "NEXUSHELL_HOME", os.path.join(os.path.expanduser("~"), ".nexushell")
    )


def mempath():
    return os.path.join(home(), "memory.jsonl")


def load_entries(path=None):
    """Read entries, skipping the header and any unreadable line.
    A damaged line never breaks the memory (old files never break)."""
    path = path or mempath()
    entries = []
    if not os.path.exists(path):
        return entries
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and "cmd" in obj:
                entries.append(obj)
    return entries


def write_all(entries, path=None):
    path = path or mempath()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(HEADER) + "\n")
        for e in entries:
            f.write(json.dumps(e) + "\n")


def arbdir():
    return os.path.join(home(), "arbiter")


def sealpath():
    return os.path.join(arbdir(), "sealed-memory.jsonl")


def sealrecord():
    return os.path.join(arbdir(), "seal.json")


def lockpath():
    return os.path.join(arbdir(), "LOCK")


def auditpath():
    return os.path.join(arbdir(), "audit.jsonl")


def is_locked():
    return os.path.exists(lockpath())


def audit(event, result):
    """Append one event to the Arbiter's audit log. Append-only:
    the log is the record, and the record is never rewritten."""
    os.makedirs(arbdir(), exist_ok=True)
    entry = {"event": event, "ts": int(time.time()), "result": result}
    with open(auditpath(), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def entry_key(e):
    return (e["cmd"], e.get("cwd"), e.get("ts"))


def cmd_remember(cmd_text, cwd, shell=None):
    """Append one entry. The shell tag is recorded only when it is
    exactly "bash" or "fish"; any other value (or none) stores the
    entry untagged, so older callers keep working unchanged."""
    cmd_text = cmd_text.strip()
    if not cmd_text:
        return 0
    if is_locked():
        print("remember: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        return 1
    if shell not in SHELLS:
        shell = None
    entries = load_entries()
    if entries and entries[-1].get("cmd") == cmd_text \
            and entries[-1].get("cwd") == cwd \
            and entries[-1].get("shell") == shell:
        return 0  # consecutive duplicate: already the freshest memory
    entry = {"cmd": cmd_text, "cwd": cwd, "ts": int(time.time())}
    if shell is not None:
        entry["shell"] = shell
    entries.append(entry)
    write_all(entries)
    return 0


def rank(prefix, cwd, entries, shell=None):
    """Matches start with the prefix. The order is fixed and stated,
    with no weights or scores: typed in this folder first, then
    learned in the shell you are asking from, then most often used,
    then most recent. With no shell known, the shell key is 0 for
    every command and the order is exactly the original one."""
    stats = {}
    for e in entries:
        c = e["cmd"]
        if not c.startswith(prefix) or c == prefix:
            continue
        s = stats.setdefault(c, {"n": 0, "here": 0, "inshell": 0, "last": 0})
        s["n"] += 1
        if e.get("cwd") == cwd:
            s["here"] += 1
        if shell is not None and e.get("shell") == shell:
            s["inshell"] += 1
        s["last"] = max(s["last"], e.get("ts", 0))
    ordered = sorted(
        stats.items(),
        key=lambda kv: (kv[1]["here"] > 0, kv[1]["inshell"] > 0,
                        kv[1]["n"], kv[1]["last"]),
        reverse=True,
    )
    return [c for c, _ in ordered]


def bookpath(folder):
    return os.path.join(folder, ".nexushell-book")


def load_book(folder):
    """A project's own command book: one command per line in
    .nexushell-book in the project folder, in book order. Blank
    lines and lines starting with # are ignored, and a command
    listed twice is kept once, at its first place. The book
    belongs to the project, not to the memory: the engine reads
    it and never writes it."""
    cmds = []
    path = bookpath(folder)
    if not os.path.exists(path):
        return cmds
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            if text not in cmds:
                cmds.append(text)
    return cmds


def cmd_book(folder):
    cmds = load_book(folder)
    if not cmds:
        print(f"book: no book in {folder}")
        return 0
    for c in cmds:
        print(c)
    return 0


def asking_shell(args):
    """The shell a suggestion is for, determined, never inferred:
    an explicit --shell argument wins, then the NEXUSHELL_SHELL
    environment variable the faces export. Only "bash" and "fish"
    are recognized; anything else means no shell is known."""
    shell = None
    rest = []
    i = 0
    while i < len(args):
        if args[i] == "--shell" and i + 1 < len(args):
            shell = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    if shell not in SHELLS:
        shell = os.environ.get("NEXUSHELL_SHELL")
    if shell not in SHELLS:
        shell = None
    return shell, rest


def cmd_suggest(args):
    one = "--one" in args
    args = [a for a in args if a != "--one"]
    shell, args = asking_shell(args)
    prefix = args[0] if args else ""
    cwd = args[1] if len(args) > 1 else os.getcwd()
    entries = load_entries()
    matches = rank(prefix, cwd, entries, shell)
    # Project book: this folder's book commands join the pool as
    # folder-local candidates, in book order, after the commands
    # remembered in this folder and before all others. A command
    # both remembered and in the book already appears once, at its
    # remembered place. No book file: matches are exactly as ranked.
    book = [c for c in load_book(cwd)
            if c.startswith(prefix) and c != prefix and c not in matches]
    if book:
        local = {e["cmd"] for e in entries if e.get("cwd") == cwd}
        cut = 0
        for i, m in enumerate(matches):
            if m in local:
                cut = i + 1
        matches = matches[:cut] + book + matches[cut:]
    if one:
        matches = matches[:1]
    else:
        matches = matches[:5]
    for m in matches:
        print(m)
    return 0


def cmd_forget(cmd_text):
    entries = load_entries()
    kept = [e for e in entries if e["cmd"] != cmd_text]
    write_all(kept)
    print(f"forgot {len(entries) - len(kept)} entr(ies)")
    return 0


def cmd_export(path):
    entries = load_entries()
    write_all(entries, path)
    print(f"exported {len(entries)} entries to {path}")
    return 0


def cmd_import(path):
    mine = load_entries()
    seen = {(e["cmd"], e.get("cwd"), e.get("ts")) for e in mine}
    added = 0
    for e in load_entries(path):
        key = (e["cmd"], e.get("cwd"), e.get("ts"))
        if key not in seen:
            mine.append(e)
            seen.add(key)
            added += 1
    mine.sort(key=lambda e: e.get("ts", 0))
    write_all(mine)
    print(f"imported {added} new entries ({len(mine)} total)")
    return 0


def fish_escape(text):
    """fish history escapes a backslash as \\\\ and a newline as \\n."""
    return text.replace("\\", "\\\\").replace("\n", "\\n")


def fish_unescape(text):
    out = []
    i = 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text) and text[i + 1] in ("\\", "n"):
            out.append("\\" if text[i + 1] == "\\" else "\n")
            i += 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def load_fish_history(path):
    """Read a fish_history file into [{"cmd", "ts"}], in file order.
    Lines fish adds beyond cmd/when (paths blocks and the like) are
    not interpreted here; fish-sync only ever appends, so they are
    preserved exactly as they were."""
    entries = []
    if not os.path.exists(path):
        return entries
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        current = None
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("- cmd: "):
                if current is not None:
                    entries.append(current)
                current = {"cmd": fish_unescape(line[len("- cmd: "):]), "ts": 0}
            elif current is not None and line.startswith("  when: "):
                try:
                    current["ts"] = int(line[len("  when: "):].strip())
                except ValueError:
                    pass
        if current is not None:
            entries.append(current)
    return entries


def cmd_fish_sync(path):
    """Merge the memory into a fish_history file (Phase 4: the fish
    face). Append-only: existing entries are never deleted, edited,
    or reordered; a memory entry is added only if its (cmd, when)
    pair is not already there. New entries are appended oldest
    first, so the file stays sorted by when as long as the synced
    memory is newer than the history already there - the normal
    case, since the sync runs when a fish shell starts."""
    existing = load_fish_history(path)
    have = {(e["cmd"], e["ts"]) for e in existing}
    fresh = []
    for e in load_entries():
        key = (e["cmd"], e.get("ts", 0))
        if key not in have:
            have.add(key)
            fresh.append({"cmd": e["cmd"], "ts": e.get("ts", 0)})
    fresh.sort(key=lambda e: e["ts"])
    if fresh:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        needs_nl = False
        if os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, "rb") as f:
                f.seek(-1, os.SEEK_END)
                needs_nl = f.read(1) != b"\n"
        with open(path, "a", encoding="utf-8") as f:
            if needs_nl:
                f.write("\n")
            for e in fresh:
                f.write("- cmd: %s\n" % fish_escape(e["cmd"]))
                f.write("  when: %d\n" % e["ts"])
    print(f"fish-sync: added {len(fresh)} entries ({len(existing) + len(fresh)} total)")
    return 0


def cmd_seal():
    if is_locked():
        print("seal: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        audit("seal", "refused: locked")
        return 1
    entries = load_entries()
    os.makedirs(arbdir(), exist_ok=True)
    write_all(entries, sealpath())
    digest = file_sha256(sealpath())
    record = {"sha256": digest, "entries": len(entries), "ts": int(time.time())}
    with open(sealrecord(), "w", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    audit("seal", f"sealed {len(entries)} entries (sha256 {digest[:12]})")
    print(f"sealed {len(entries)} entries (sha256 {digest[:12]}…)")
    return 0


def load_seal():
    """(record, sealed entries) or (None, None) when there is no seal."""
    if not (os.path.exists(sealrecord()) and os.path.exists(sealpath())):
        return None, None
    try:
        with open(sealrecord(), "r", encoding="utf-8") as f:
            record = json.loads(f.read())
    except (ValueError, OSError):
        return None, None
    return record, load_entries(sealpath())


def cmd_verify():
    record, sealed = load_seal()
    if record is None:
        print("verify: no seal — run nexus seal first")
        audit("verify", "no seal")
        return 1
    now = load_entries()
    added = sum((Counter(map(entry_key, now)) - Counter(map(entry_key, sealed))).values())
    removed = sum((Counter(map(entry_key, sealed)) - Counter(map(entry_key, now))).values())
    if added == 0 and removed == 0:
        print(f"verify: MATCH ({len(now)} entries)")
        audit("verify", f"match ({len(now)} entries)")
    else:
        print(f"verify: CHANGED (+{added} added, -{removed} removed, "
              f"{len(now)} now vs {len(sealed)} sealed)")
        audit("verify", f"changed (+{added} added, -{removed} removed)")
    return 0


def cmd_lock():
    os.makedirs(arbdir(), exist_ok=True)
    if not os.path.exists(mempath()):
        write_all([])
    with open(lockpath(), "w", encoding="utf-8") as f:
        f.write(f"locked {int(time.time())}\n")
    os.chmod(mempath(), 0o444)
    audit("lock", "locked")
    print("locked")
    return 0


def cmd_unlock():
    if os.path.exists(lockpath()):
        os.remove(lockpath())
    if os.path.exists(mempath()):
        os.chmod(mempath(), 0o644)
    audit("unlock", "unlocked")
    print("unlocked")
    return 0


def cmd_rollback():
    if is_locked():
        print("rollback: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        audit("rollback", "refused: locked")
        return 1
    record, sealed = load_seal()
    if record is None:
        print("rollback: refused - no seal (run nexus seal first)", file=sys.stderr)
        audit("rollback", "refused: no seal")
        return 1
    # Never destroy on the way back: keep the current state first.
    if os.path.exists(mempath()):
        shutil.copyfile(mempath(), os.path.join(arbdir(), "pre-rollback-memory.jsonl"))
    else:
        write_all([], os.path.join(arbdir(), "pre-rollback-memory.jsonl"))
    shutil.copyfile(sealpath(), mempath())
    audit("rollback", f"rolled back to the seal ({len(sealed)} entries)")
    print(f"rolled back to the seal ({len(sealed)} entries); "
          "previous state kept as pre-rollback-memory.jsonl")
    return 0


def cmd_audit():
    if not os.path.exists(auditpath()):
        print("audit: no events yet")
        return 0
    with open(auditpath(), "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if line:
                print(line)
    return 0


def cmd_stats():
    entries = load_entries()
    folders = {e.get("cwd") for e in entries}
    counts = {}
    for e in entries:
        counts[e["cmd"]] = counts.get(e["cmd"], 0) + 1
    print(f"entries: {len(entries)}")
    print(f"folders: {len(folders)}")
    for c, n in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:5]:
        print(f"  {n}x  {c}")
    return 0


def _top(counter, limit=5):
    """Most used first; ties break by name, so the readout is the
    same on every machine for the same memory."""
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]


def cmd_smart():
    """The learning, shown as data: what the memory holds, counted
    per shell, with the top commands per shell and the top folders.
    Nothing here is advice - it is the record the suggestions are
    made of, printed so the user can see exactly what they rest on."""
    entries = load_entries()
    per_shell = {s: Counter() for s in SHELLS}
    untagged = Counter()
    folders = Counter()
    for e in entries:
        tag = e.get("shell")
        if tag in per_shell:
            per_shell[tag][e["cmd"]] += 1
        else:
            untagged[e["cmd"]] += 1
        folders[e.get("cwd") or "(no folder)"] += 1
    print(f"entries: {len(entries)}")
    print("shells:")
    for s in SHELLS:
        print(f"  {s}: {sum(per_shell[s].values())}")
    print(f"  untagged: {sum(untagged.values())}")
    for s in SHELLS:
        if per_shell[s]:
            print(f"top commands ({s}):")
            for c, n in _top(per_shell[s]):
                print(f"  {n}x  {c}")
    if untagged:
        print("top commands (untagged):")
        for c, n in _top(untagged):
            print(f"  {n}x  {c}")
    if folders:
        print("top folders:")
        for f, n in _top(folders):
            print(f"  {n}x  {f}")
    return 0


# ---------------------------------------------------------------
# form - the fixed forms between shells (the Smart Mechanism).
# The table is the whole of it: five rules, read in both
# directions. A line outside the table is refused plainly - a
# refusal is a correct answer; a guess is not. The rules do not
# compose: one rule per line.
# ---------------------------------------------------------------

FORM_REFUSAL = "form: no deterministic form known for this line"

_NAME = r"[A-Za-z_][A-Za-z0-9_]*"
_RE_EXPORT = re.compile(r"^export\s+(" + _NAME + r")=(.*)$")
_RE_ASSIGN = re.compile(r"^(" + _NAME + r")=(.*)$")
_RE_DOT = re.compile(r"^\.\s+(\S+)$")
_RE_SET_GX = re.compile(r"^set\s+-gx\s+(" + _NAME + r")(?:\s+(.*))?$")
_RE_SET = re.compile(r"^set\s+(" + _NAME + r")(?:\s+(.*))?$")
_RE_SOURCE = re.compile(r"^source\s+(\S+)$")


def _single_value(raw):
    """A form value is one literal token, carried exactly, or the
    empty string (written "" on the fish side). A value with
    whitespace is a list in fish and a different thing in bash,
    and a value with a $ reference expands differently in each
    shell - both are outside the table."""
    if raw is None:
        return ""
    raw = raw.strip()
    if raw == '""':
        return ""
    if "$" in raw or '"' in raw or "'" in raw or any(ch.isspace() for ch in raw):
        return None
    return raw


def _is_statement(text):
    """True when a text is itself one of the table's statement
    forms (an assignment, an export, a set, a sourcing). The
    rules do not compose, so a statement inside an and/or line
    is outside the table."""
    return bool(
        _RE_EXPORT.match(text) or _RE_ASSIGN.match(text)
        or _RE_SET_GX.match(text) or _RE_SET.match(text)
        or _RE_DOT.match(text) or _RE_SOURCE.match(text)
    )


def _set_form(prefix, name, value):
    if value == "":
        return '%s %s ""' % (prefix, name)
    return "%s %s %s" % (prefix, name, value)


def _form_bash_to_fish(line):
    if ";" in line:
        return None  # more than one statement: outside the table
    if "&&" in line or "||" in line:
        if line.count("&&") + line.count("||") != 1:
            return None
        op = "&&" if "&&" in line else "||"
        a, b = (p.strip() for p in line.split(op))
        if not a or not b or _is_statement(a) or _is_statement(b):
            return None
        return "%s; %s %s" % (a, "and" if op == "&&" else "or", b)
    m = _RE_EXPORT.match(line)
    if m:
        value = _single_value(m.group(2))
        return None if value is None else _set_form("set -gx", m.group(1), value)
    m = _RE_ASSIGN.match(line)
    if m:
        value = _single_value(m.group(2))
        return None if value is None else _set_form("set", m.group(1), value)
    m = _RE_DOT.match(line)
    if m:
        return "source " + m.group(1)
    return None


def _form_fish_to_bash(line):
    if "&&" in line or "||" in line:
        return None  # not fish forms in the table
    m_and = re.search(r";\s*and\s+", line)
    m_or = re.search(r";\s*or\s+", line)
    if m_and or m_or:
        if m_and and m_or:
            return None
        m = m_and or m_or
        a, b = line[:m.start()].strip(), line[m.end():].strip()
        if not a or not b or ";" in a or ";" in b:
            return None
        if _is_statement(a) or _is_statement(b):
            return None
        return "%s %s %s" % (a, "&&" if m_and else "||", b)
    if ";" in line:
        return None  # more than one statement: outside the table
    m = _RE_SET_GX.match(line)
    if m:
        value = _single_value(m.group(2))
        return None if value is None else "export %s=%s" % (m.group(1), value)
    m = _RE_SET.match(line)
    if m:
        value = _single_value(m.group(2))
        return None if value is None else "%s=%s" % (m.group(1), value)
    m = _RE_SOURCE.match(line)
    if m:
        return ". " + m.group(1)
    return None


def cmd_form(line, target):
    """form "<line>" fish prints the fish form of a bash line;
    form "<line>" bash prints the bash form of a fish line."""
    line = line.strip()
    if not line or target not in SHELLS:
        print(FORM_REFUSAL)
        return 1
    # One "" token - the empty-string literal the table itself
    # writes - is a fixed form, not quoting; every other quote
    # character in the line is outside the table.
    probe = line.replace('""', "", 1)
    if any(bad in probe for bad in ('"', "'", "`", "$(", "${")):
        print(FORM_REFUSAL)
        return 1
    if "|" in line.replace("||", ""):
        print(FORM_REFUSAL)  # a pipe: outside the table
        return 1
    result = _form_bash_to_fish(line) if target == "fish" else _form_fish_to_bash(line)
    if result is None:
        print(FORM_REFUSAL)
        return 1
    print(result)
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    op, rest = argv[1], argv[2:]
    if op == "remember" and len(rest) in (2, 3):
        return cmd_remember(rest[0], rest[1], rest[2] if len(rest) == 3 else None)
    if op == "suggest":
        return cmd_suggest(rest)
    if op == "forget" and len(rest) == 1:
        return cmd_forget(rest[0])
    if op == "export" and len(rest) == 1:
        return cmd_export(rest[0])
    if op == "import" and len(rest) == 1:
        return cmd_import(rest[0])
    if op == "fish-sync" and len(rest) == 1:
        return cmd_fish_sync(rest[0])
    if op == "book" and len(rest) == 1:
        return cmd_book(rest[0])
    if op == "stats" and not rest:
        return cmd_stats()
    if op == "smart" and not rest:
        return cmd_smart()
    if op == "form" and len(rest) == 2:
        return cmd_form(rest[0], rest[1])
    if op == "seal" and not rest:
        return cmd_seal()
    if op == "verify" and not rest:
        return cmd_verify()
    if op == "lock" and not rest:
        return cmd_lock()
    if op == "unlock" and not rest:
        return cmd_unlock()
    if op == "rollback" and not rest:
        return cmd_rollback()
    if op == "audit" and not rest:
        return cmd_audit()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

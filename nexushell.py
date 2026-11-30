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
  circuit                    the full circuit: a live self-check of every
                             op and surface, recorded in circuit-log.jsonl
  help                       print this usage text and exit 0 (running
                             with no command, or an unknown one, also
                             prints it, but exits 2)

The persistent memory - yours to use:
  The memory is a plain file, memory.jsonl, in the NexuShell home
  (~/.nexushell unless $NEXUSHELL_HOME says otherwise). While
  NexuShell is on, every command you run is remembered there
  automatically - no command to type. It survives closing the
  terminal, rebooting, and switching between bash and fish: both
  faces read and write the SAME memory. It never leaves the
  machine and there is no telemetry; the file is yours - read it,
  copy it, delete it yourself whenever you want it gone. Moving
  the NexuShell home moves the memory with it; nexus export and
  nexus import carry it between machines and homes. Control it
  with: forget (remove a command), lock / unlock (freeze it),
  seal / verify / rollback (the Arbiter's snapshots).

The shell side (loaded by the bash and fish faces, not engine ops):
  nexus_on                   turn NexuShell on in this shell
  nexus_off                  turn it off again (the memory stays)
  Alt+g                      complete the line you are typing from
                             the memory (bash); in fish the same
                             memory feeds the ghost text as you type
  venv "<name>"              the venv wizard: create an environment
                             or activate the one with that name
  list                       the venv wizard's numbered list - pick
                             a number to switch environments
  venvls                     list every environment
  venvrm "<name>"            remove an environment (it asks first;
                             the active one is refused)
  deactivate                 leave the active environment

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


def cmd_help():
    print(__doc__)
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


# ---------------------------------------------------------------
# circuit - the full circuit (house law, AVS 2026-11-29): a live
# self-check that exercises every engine op and every component
# surface through its real entry points, against a throwaway
# home, and leaves a record of EVERY run - green or red - in
# circuit-log.jsonl in the real NexuShell home, hash-chained and
# separate from the memory it protects.
#
# The checklist checks itself twice: the op list is parsed out of
# main()'s own dispatch below, and the component files are
# enumerated from this engine's own directory by pattern. An op
# or a component file with no registered check makes the run
# INCOMPLETE, never green. Exclusions are named in the record,
# with reasons. No check runs against the user's real memory:
# every subprocess works in a sandbox home that is removed
# afterwards; the only lasting trace is the record itself.
# ---------------------------------------------------------------

CIRCUIT_SCHEMA = "nexushell.circuit.v1"


def _ckt_need(cond, msg):
    if not cond:
        raise ValueError(msg)


def _ckt_run(argv, env, cwd=None, stdin_text=None):
    import subprocess
    p = subprocess.run(argv, env=env, cwd=cwd, input=stdin_text,
                       capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def cmd_circuit(rest):
    import tempfile

    trigger = rest[0] if rest else "on-demand"
    started = time.time()
    tree = os.path.dirname(os.path.abspath(__file__))
    engine = os.path.join(tree, "nexushell.py")

    sb = tempfile.mkdtemp(prefix="nexushell-circuit-")
    sbhome = os.path.join(sb, "home")
    nxhome = os.path.join(sbhome, ".nexushell")
    work = os.path.join(sb, "work")
    os.makedirs(nxhome, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    # The installed layout, in the sandbox: the faces and the
    # wizard call the engine from the NexuShell home itself.
    for f in ("nexushell.py", "nexushell.bash", "nexushell.fish",
              "venv-wizard.sh", "venv-wizard.fish"):
        shutil.copyfile(os.path.join(tree, f), os.path.join(nxhome, f))

    base_env = {k: v for k, v in os.environ.items()
                if k not in ("NEXUSHELL_SHELL", "NEXUSHELL_HOME")}
    base_env.update({"HOME": sbhome, "NEXUSHELL_HOME": nxhome,
                     "NEXUSHELL_CIRCUIT": "1"})

    def eng(*args, home_dir=None, shell=None, stdin_text=None):
        env = dict(base_env)
        if home_dir is not None:
            env["NEXUSHELL_HOME"] = home_dir
        if shell is not None:
            env["NEXUSHELL_SHELL"] = shell
        return _ckt_run([sys.executable, engine, *args], env,
                        stdin_text=stdin_text)

    def mem_entries(home_dir=None):
        path = os.path.join(home_dir or nxhome, "memory.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()][1:]

    checks = []

    def check(name, kind, fn):
        t0 = time.time()
        try:
            detail = fn()
            checks.append({"name": name, "kind": kind, "status": "pass",
                           "detail": detail or "",
                           "duration_ms": int((time.time() - t0) * 1000)})
        except Exception as e:  # the exception IS the finding
            checks.append({"name": name, "kind": kind, "status": "fail",
                           "detail": str(e),
                           "duration_ms": int((time.time() - t0) * 1000)})

    # ---- the engine ops -------------------------------------

    def c_remember():
        code, _, err = eng("remember", "echo NXCKT-ONE", work, "bash")
        _ckt_need(code == 0, f"bash remember: exit {code}: {err.strip()}")
        code, _, err = eng("remember", "echo NXCKT-FISH", work, "fish")
        _ckt_need(code == 0, f"fish remember: exit {code}: {err.strip()}")
        entries = mem_entries()
        _ckt_need(len(entries) == 2, f"memory holds {len(entries)} entries, expected 2")
        _ckt_need(entries[0].get("shell") == "bash" and entries[1].get("shell") == "fish",
                  "the shell tags were not recorded")
        return "two commands remembered, tagged bash and fish"

    def c_suggest():
        code, out, _ = eng("suggest", "--one", "echo NXCKT-O", work)
        _ckt_need(code == 0 and out.strip() == "echo NXCKT-ONE",
                  f"--one answered {out.strip()!r}")
        code, out, _ = eng("suggest", "--shell", "fish", "--one", "echo NXCKT-F", work)
        _ckt_need(out.strip() == "echo NXCKT-FISH", f"fish --one answered {out.strip()!r}")
        code, out, _ = eng("suggest", "echo", work)
        _ckt_need("echo NXCKT-ONE" in out and "echo NXCKT-FISH" in out,
                  "the plain suggest list is missing a remembered command")
        return "suggestions answer through the ranking, per shell"

    def c_book():
        with open(os.path.join(work, ".nexushell-book"), "w", encoding="utf-8") as f:
            f.write("# circuit fixture\necho NXCKT-BOOK\n")
        code, out, _ = eng("book", work)
        _ckt_need(code == 0 and "echo NXCKT-BOOK" in out, f"book printed {out.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-B", work)
        _ckt_need(out.strip() == "echo NXCKT-BOOK",
                  f"the book command did not join suggestions: {out.strip()!r}")
        return "the folder's book prints and joins its suggestions"

    def c_smart():
        code, out, _ = eng("smart")
        _ckt_need(code == 0 and "bash: 1" in out and "fish: 1" in out,
                  f"smart readout off: {out.strip()[:120]!r}")
        return "the learning reads back as data, per shell"

    def c_stats():
        code, out, _ = eng("stats")
        _ckt_need(code == 0 and "entries: 2" in out, f"stats answered {out.strip()[:80]!r}")
        return "counts match the sandbox memory"

    def c_form():
        code, out, _ = eng("form", "export NXCKT=one", "fish")
        _ckt_need(code == 0 and out.strip() == "set -gx NXCKT one",
                  f"bash->fish answered {out.strip()!r}")
        code, out, _ = eng("form", "set -gx NXCKT one", "bash")
        _ckt_need(code == 0 and out.strip() == "export NXCKT=one",
                  f"fish->bash answered {out.strip()!r}")
        code, out, _ = eng("form", "echo a | grep b", "fish")
        _ckt_need(code == 1 and "no deterministic form" in out,
                  "a line outside the table was not refused plainly")
        return "fixed forms convert both directions; an outside line is refused"

    def c_fish_sync():
        hist = os.path.join(sb, "fish_history")
        code, out, _ = eng("fish-sync", hist)
        _ckt_need(code == 0 and "added 2" in out, f"first sync: {out.strip()!r}")
        with open(hist, "r", encoding="utf-8") as f:
            body = f.read()
        _ckt_need("- cmd: echo NXCKT-FISH" in body, "the fish history lacks the synced command")
        code, out, _ = eng("fish-sync", hist)
        _ckt_need("added 0" in out, f"second sync added more: {out.strip()!r}")
        return "memory merges into a fish history, append-only, twice-safe"

    def c_export_import():
        target = os.path.join(sb, "export.jsonl")
        code, out, _ = eng("export", target)
        _ckt_need(code == 0 and "exported 2" in out, f"export: {out.strip()!r}")
        home2 = os.path.join(sb, "home2-nx")
        os.makedirs(home2, exist_ok=True)
        code, out, _ = eng("import", target, home_dir=home2)
        _ckt_need(code == 0 and "imported 2" in out, f"import: {out.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-F", work, home_dir=home2)
        _ckt_need(out.strip() == "echo NXCKT-FISH", "the imported memory does not suggest")
        return "the whole memory exports and imports into a second home"

    def c_forget():
        code, out, _ = eng("forget", "echo NXCKT-ONE")
        _ckt_need(code == 0 and "forgot 1" in out, f"forget: {out.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-O", work)
        _ckt_need(out.strip() == "", "the forgotten command still suggests")
        return "forget removes exactly the named command"

    def c_seal():
        code, out, err = eng("seal")
        _ckt_need(code == 0 and "sealed 1" in out, f"seal: {out.strip()!r} {err.strip()!r}")
        return "the memory is sealed (1 entry at seal time)"

    def c_verify():
        code, out, _ = eng("verify")
        _ckt_need(code == 0 and "MATCH" in out, f"verify: {out.strip()!r}")
        return "the memory matches its seal"

    def c_lock():
        code, out, _ = eng("lock")
        _ckt_need(code == 0 and "locked" in out, f"lock: {out.strip()!r}")
        code, _, err = eng("remember", "echo NXCKT-LOCKED", work, "bash")
        _ckt_need(code == 1 and "locked" in err, "remember was not refused under lock")
        return "locked; remember refuses under the lock"

    def c_unlock():
        code, out, _ = eng("unlock")
        _ckt_need(code == 0 and "unlocked" in out, f"unlock: {out.strip()!r}")
        code, _, _ = eng("remember", "echo NXCKT-POST", work, "bash")
        _ckt_need(code == 0, "remember still refuses after unlock")
        return "unlocked; remember works again (one post-seal entry added)"

    def c_rollback():
        code, out, err = eng("rollback")
        _ckt_need(code == 0 and "rolled back" in out, f"rollback: {out.strip()!r} {err.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-P", work)
        _ckt_need(out.strip() == "", "the post-seal entry survived the rollback")
        _ckt_need(os.path.exists(os.path.join(nxhome, "arbiter", "pre-rollback-memory.jsonl")),
                  "the pre-rollback state was not kept")
        return "rolled back to the seal; the prior state is kept, not destroyed"

    def c_audit():
        code, out, _ = eng("audit")
        _ckt_need(code == 0 and "seal" in out and "rollback" in out,
                  "the audit log lacks the seal/rollback events")
        return "the Arbiter's audit log reads back its events"

    def c_help():
        code, out, _ = eng("help")
        _ckt_need(code == 0, f"help exit code: {code}")
        _ckt_need("Commands:" in out and "circuit" in out and "help" in out,
                  "the help text does not list the commands")
        _ckt_need("persistent memory" in out and "venv" in out and "Alt+g" in out,
                  "the help text does not teach the memory, the venv wizard, or Alt+g")
        code, _, _ = eng("help", "extra")
        _ckt_need(code == 2, "help with an argument was not refused with exit 2")
        return "help prints the usage text and exits 0; an argument exits 2"

    def c_circuit_self():
        return "this run is its own exercise - the op ran end to end to produce this record"

    op_checks = {
        "remember": c_remember, "suggest": c_suggest, "book": c_book,
        "smart": c_smart, "stats": c_stats, "form": c_form,
        "fish-sync": c_fish_sync, "export": c_export_import,
        "import": c_export_import, "forget": c_forget, "seal": c_seal,
        "verify": c_verify, "lock": c_lock, "unlock": c_unlock,
        "rollback": c_rollback, "audit": c_audit, "circuit": c_circuit_self,
        "help": c_help,
    }
    # export and import share one roundtrip check; run it once, at
    # the export position, and credit both ops.
    shared = {"export": "import"}

    # ---- the surfaces ----------------------------------------

    def s_bash_face():
        # A real interactive bash, fed line by line: PROMPT_COMMAND
        # fires between the lines exactly as it does at a live
        # prompt, so the remember path exercised here is the true
        # one, not a simulation of it.
        lines = (
            '. "$HOME/.nexushell/nexushell.bash"\n'
            'nexus_on\n'
            f'cd "{work}"\n'
            'READLINE_LINE="echo NXCKT-F"; READLINE_POINT=13; _nexus_accept; echo "ACCEPTED:$READLINE_LINE"\n'
            'echo NXCKT-FACE\n'
            'exit\n'
        )
        code, out, err = _ckt_run(["bash", "-i"], dict(base_env), stdin_text=lines)
        _ckt_need("NexuShell Activated" in out, "nexus_on did not print the activation card")
        _ckt_need("ACCEPTED:echo NXCKT-FISH" in out,
                  "the accept function did not complete the partial line from memory")
        entries = mem_entries()
        _ckt_need(any(e["cmd"] == "echo NXCKT-FACE" and e.get("shell") == "bash"
                      and e.get("cwd") == work for e in entries),
                  "PROMPT_COMMAND's remember did not record the command run in the face")
        return "card prints, the accept function completes from memory, PROMPT_COMMAND remembers"

    def s_fish_face():
        # The recorder is exercised through its event - the same
        # proof the product's own fish loop (F6) uses, because real
        # fish_postexec delivery happens only in a live interactive
        # terminal (the named keystroke exclusion covers that leg).
        script = (
            'source $NEXUSHELL_HOME/nexushell.fish\n'
            'functions -q nexus; and functions -q nexus_on; and functions -q _nexus_remember; or exit 3\n'
            'nexus stats | string match -q "*entries:*"; or exit 4\n'
            'emit fish_postexec "echo NXCKT-FISHFACE"\n'
        )
        env = dict(base_env)
        env["XDG_DATA_HOME"] = os.path.join(sbhome, "xdg")
        code, out, err = _ckt_run(["fish", "-c", script], env)
        _ckt_need(code == 0, f"fish face exit {code}: {err.strip()[:160]!r}")
        entries = mem_entries()
        _ckt_need(any(e["cmd"] == "echo NXCKT-FISHFACE" and e.get("shell") == "fish"
                      for e in entries),
                  "the fish postexec recorder did not record the emitted command")
        return "the face loads whole, nexus answers, and the postexec recorder records (via its event)"

    def s_wizard_bash():
        script = (
            'export HOME="$1" NEXUSHELL_HOME="$1/.nexushell"\n'
            '. "$NEXUSHELL_HOME/venv-wizard.sh"\n'
            'venv cktwizard >/dev/null 2>&1 || exit 3\n'
            '[ -d "$HOME/.virtualenvs/cktwizard" ] || exit 4\n'
            'venvls | grep -q cktwizard || exit 5\n'
            'deactivate >/dev/null 2>&1\n'
            'printf "y\\n" | venvrm cktwizard >/dev/null 2>&1\n'
            '[ ! -d "$HOME/.virtualenvs/cktwizard" ] || exit 6\n'
        )
        code, out, err = _ckt_run(["bash", "--norc", "-c", script, "circuit", sbhome],
                                  dict(base_env))
        _ckt_need(code == 0, f"bash wizard script exit {code}: {err.strip()[:160]!r}")
        return "venv creates, venvls lists, venvrm removes behind its confirmation"

    def s_wizard_fish():
        script = (
            'source $NEXUSHELL_HOME/venv-wizard.fish\n'
            'venv cktwizardf >/dev/null 2>&1; or exit 3\n'
            'test -d $HOME/.virtualenvs/cktwizardf; or exit 4\n'
            'venvls | string match -q "*cktwizardf*"; or exit 5\n'
            'deactivate >/dev/null 2>&1\n'
            'echo y | venvrm cktwizardf >/dev/null 2>&1\n'
            'test ! -d $HOME/.virtualenvs/cktwizardf; or exit 6\n'
        )
        code, out, err = _ckt_run(["fish", "-c", script], dict(base_env))
        _ckt_need(code == 0, f"fish wizard script exit {code}: {err.strip()[:160]!r}")
        return "venv creates, venvls lists, venvrm removes behind its confirmation"

    def s_guide():
        ghome = os.path.join(sb, "guide-home")
        os.makedirs(ghome, exist_ok=True)
        with open(os.path.join(ghome, ".bashrc"), "w", encoding="utf-8") as f:
            f.write("# circuit fixture\n")
        env = dict(base_env)
        env.update({"HOME": ghome, "NEXUSHELL_HOME": os.path.join(ghome, ".nexushell")})
        code, out, err = _ckt_run(["bash", os.path.join(tree, "NexuShell_Guide.sh")],
                                  env, stdin_text="\n\n\n\n\n\n\n\n")
        _ckt_need(code == 0, f"guide exit {code}: {err.strip()[:160]!r}")
        _ckt_need("NexuShell Activated" in out, "the guide did not reach its activation card")
        _ckt_need(os.path.isdir(os.path.join(ghome, ".virtualenvs", "NexuShell")),
                  "the guide's starter environment is missing")
        return "the guided setup runs end to end in a fresh home (finale circuit suppressed inside a circuit run)"

    def s_install():
        ihome = os.path.join(sb, "install-home")
        os.makedirs(ihome, exist_ok=True)
        idest = os.path.join(ihome, ".nexushell")
        env = dict(base_env)
        env.update({"HOME": ihome, "NEXUSHELL_HOME": idest})
        code, out, err = _ckt_run([sys.executable, engine, "remember",
                                   "echo NXCKT-KEEP", work, "bash"],
                                  {**env, "NEXUSHELL_HOME": idest})
        _ckt_need(code == 0, "could not seed the install home's memory")
        mem = os.path.join(idest, "memory.jsonl")
        before = file_sha256(mem)
        code, out, err = _ckt_run(["bash", os.path.join(tree, "install.sh")], env,
                                  cwd=tree)
        _ckt_need(code == 0, f"install exit {code}: {err.strip()[:160]!r}")
        for f in ("nexushell.py", "nexushell.bash", "nexushell.fish",
                  "venv-wizard.sh", "venv-wizard.fish"):
            _ckt_need(file_sha256(os.path.join(idest, f)) == file_sha256(os.path.join(tree, f)),
                      f"installed {f} differs from the source tree")
        code, out, err = _ckt_run(["bash", os.path.join(tree, "uninstall.sh")], env,
                                  cwd=tree)
        _ckt_need(code == 0, f"uninstall exit {code}: {err.strip()[:160]!r}")
        _ckt_need(file_sha256(mem) == before, "install/uninstall touched the memory")
        return "the five files land byte-identical; the memory is untouched by install and uninstall"

    surface_checks = {
        "nexushell.bash": ("bash face", s_bash_face),
        "nexushell.fish": ("fish face", s_fish_face),
        "venv-wizard.sh": ("venv wizard (bash)", s_wizard_bash),
        "venv-wizard.fish": ("venv wizard (fish)", s_wizard_fish),
        "NexuShell_Guide.sh": ("guide", s_guide),
        "install.sh": ("install + uninstall", s_install),
        "uninstall.sh": ("install + uninstall", s_install),
    }

    try:
        # The op checklist, in dispatch order, parsed from the
        # engine's own main() so a future op without a check makes
        # the run incomplete instead of silently unmeasured.
        with open(engine, "r", encoding="utf-8") as f:
            src = f.read()
        ops = []
        for m in re.finditer(r'op == "([a-z][a-z0-9-]*)"', src):
            if m.group(1) not in ops:
                ops.append(m.group(1))
        ran_shared = set()
        # Execution follows a fixed order the checks are sequenced
        # for (the seal must exist before the rollback, the export
        # before the forget); coverage still comes from the parsed
        # dispatch - an op outside this list runs after, in
        # dispatch order, and an op with no check is missing.
        preferred = ["remember", "suggest", "book", "stats", "smart",
                     "form", "fish-sync", "export", "import", "forget",
                     "seal", "verify", "lock", "unlock", "rollback",
                     "audit", "circuit", "help"]
        ordered = [op for op in preferred if op in ops] + \
                  [op for op in ops if op not in preferred]
        for op in ordered:
            fn = op_checks.get(op)
            if fn is None:
                checks.append({"name": op, "kind": "op", "status": "missing",
                               "detail": "no check is registered for this op - the run cannot call itself complete"})
                continue
            if op in ran_shared:
                checks.append({"name": op, "kind": "op", "status": "pass",
                               "detail": "exercised by the shared roundtrip check",
                               "duration_ms": 0})
                continue
            check(op, "op", fn)
            if op in shared:
                ran_shared.add(shared[op])

        # The component checklist: every shell/python file the
        # product ships must map to a surface check.
        # The runtime components. The *-test-loop.sh files are
        # verification material, not components: they are exercised
        # by being run (the standing loops), not from inside here.
        components = sorted(f for f in os.listdir(tree)
                            if f.endswith((".py", ".bash", ".fish", ".sh"))
                            and not f.endswith("-test-loop.sh")
                            and os.path.isfile(os.path.join(tree, f)))
        ran_surfaces = set()
        for f in components:
            if f == "nexushell.py":
                checks.append({"name": f, "kind": "component", "status": "pass",
                               "detail": "the engine - exercised by the op checks above",
                               "duration_ms": 0})
                continue
            entry = surface_checks.get(f)
            if entry is None:
                checks.append({"name": f, "kind": "component", "status": "missing",
                               "detail": "no surface check is registered for this component - the run cannot call itself complete"})
                continue
            label, fn = entry
            if label in ran_surfaces:
                checks.append({"name": f, "kind": "component", "status": "pass",
                               "detail": f"exercised by the shared {label} check",
                               "duration_ms": 0})
                continue
            ran_surfaces.add(label)
            check(f, "component", fn)
    finally:
        shutil.rmtree(sb, ignore_errors=True)

    fish_present = shutil.which("fish") is not None
    exclusions = [
        {"name": "live-terminal keystrokes",
         "reason": "Alt+g pressed in a real interactive terminal, and a fish ghost accepted with a keypress, are exercised here by calling the face functions themselves; the keystroke-true path in a live terminal is the standing MSI rerun's ground, and the circuit does not claim it."},
        {"name": "guide fish-install branch",
         "reason": ("fish is present on this machine, so the Guide does not enter its install branch, by its own rule."
                    if fish_present else
                    "the circuit answers no at the Guide's Double-Ask; a self-check never installs anything.")},
    ]

    verdict = ("red" if any(c["status"] == "fail" for c in checks)
               else "incomplete" if any(c["status"] == "missing" for c in checks)
               else "green")
    record = {
        "schema": CIRCUIT_SCHEMA,
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "trigger": trigger,
        "verdict": verdict,
        "duration_ms": int((time.time() - started) * 1000),
        "checks": checks,
        "exclusions": exclusions,
    }

    # The record: appended to circuit-log.jsonl in the REAL
    # NexuShell home (this process's own home() - the sandbox env
    # was only ever given to subprocesses), hash-chained.
    real_home = home()
    os.makedirs(real_home, exist_ok=True)
    logpath = os.path.join(real_home, "circuit-log.jsonl")
    prev = "GENESIS"
    if os.path.exists(logpath):
        with open(logpath, "r", encoding="utf-8") as f:
            lines = [line for line in f if line.strip()]
        if lines:
            prev = json.loads(lines[-1]).get("entry_hash", "GENESIS")
    body = {**record, "prev_hash": prev}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    entry_hash = hashlib.sha256((prev + canonical).encode("utf-8")).hexdigest()
    with open(logpath, "a", encoding="utf-8") as f:
        f.write(json.dumps({**body, "entry_hash": entry_hash}) + "\n")

    passed = sum(1 for c in checks if c["status"] == "pass")
    print(f"circuit: {verdict.upper()} - {passed}/{len(checks)} checks passed "
          f"in {record['duration_ms']} ms")
    for c in checks:
        if c["status"] != "pass":
            print(f"  {c['status']}: {c['name']} - {c['detail']}")
    for x in exclusions:
        print(f"  excluded: {x['name']} - {x['reason']}")
    print(f"record: {entry_hash[:12]}... (circuit-log.jsonl)")
    return 0 if verdict == "green" else 1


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
    if op == "circuit":
        return cmd_circuit(rest)
    if op == "help" and not rest:
        return cmd_help()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

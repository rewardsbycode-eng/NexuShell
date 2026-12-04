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
ranks with it (below), and smart reads it back as data. An entry
may also carry "exit" - the command's exit code, passed by the
faces at the same moment as the command itself - and "label", a
user-given tag set by the tag command; both are optional, and
entries without them load untouched.

Nothing leaves the machine. No telemetry. The file is the user's.

Commands:
  remember "<cmd>" "<cwd>" ["<shell>"] ["<exit>"]
                             append a command to the memory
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
  memory-book list           every memory book, its count, the active one
  memory-book new "<name>"   create an empty memory book of your own
  memory-book use "<name>"   make a memory book the active one
  memory-book delete "<name>"
                             delete one of your own memory books
  tag "<cmd>" "<label>"      store your label on a command's entries
  knowledge [--book "<name>"]
                             the memory, distilled: sections by folder,
                             labels, top commands, known procedures
  dataset "<folder-or-book>" "<path>"
                             export one project as training-ready JSONL,
                             secrets scrubbed, counts kept
  distill "<folder>" "<path>"
                             write the folder's known procedures as a
                             .nexushell-book candidate at <path>
  capture on "<name>"        begin training capture under a name you
                             choose: a recorded session whose commands
                             are saved WITH their output and exit code
                             into datasets/<name>.jsonl
  capture off                end capture and parse the session into
                             the dataset
  capture status             is capture on? its name, its count
  config                     print the settings and where they live
  config get "<key>"         print one setting
  config set "<key>" "<value>"
                             set capture_cap_kb or station_port
  debug report [--full-paths]
                             the doctor report: the suite, the settings,
                             the memory and the seal, read-only - run it
                             when something is wrong, and share the
                             output; an unexpected failure at a
                             terminal prints one line pointing here
  debug on                   turn the one persistent debug setting on
                             (a terminal act; the flip is recorded in
                             the debug log)
  debug off                  turn the debug setting off - the easy
                             direction, no questions asked
  debug status               read-only: is debug on, since when, and
                             from where - it names the active source
  debug tail [-n <count>]    print the last lines of the debug log
                             (default 200), read-only
  debug clear                delete the debug log; it asks twice, at
                             a terminal only, and the second ask
                             states what is being agreed to
  --debug <command>          run one command with the debug trace
                             on, for that run only; the persistent
                             setting is not touched
  station                    start the Configuration Station: a local
                             web page on 127.0.0.1, in the foreground
                             (Ctrl-C stops it)
  station-password           set the station's password lock (it asks
                             twice; only a salted hash is stored);
                             --clear removes it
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

Memory books - one memory per project:
  memory.jsonl is the memory book named "main": NexuShell's own
  learning memory, the one its suggestions learn from. It is
  protected - forget, tag, import, and delete refuse on it,
  plainly - because it is the baseline every suggestion rests on;
  the system still appends to it as you work (that recording IS
  the learning), and the Arbiter still guards it. Every OTHER
  memory book is fully yours: create one per project with
  nexus memory-book new "<name>", switch with memory-book use,
  and export, import, forget, tag, and delete it freely. Books
  live in books/ inside the NexuShell home; the active one is
  named in the active-book file, and every memory command -
  remember, suggest, forget, stats, smart, export, import,
  fish-sync, and the Arbiter's seal / verify / lock / rollback -
  works on the active book. Switching is always your act: a
  folder never switches your book for you. (A memory book is not
  a project book: a folder's .nexushell-book is its suggestion
  file, below, and the two are always named in full.)

Labels and knowledge:
  Every command carries a label from a FIXED table, computed
  when read - git, python, packages, network, build-test, data,
  files, system, and "other" for anything outside the table;
  the table is published in COMMANDS.md and never guesses.
  Your own label outranks it: nexus tag stores your label on a
  command's entries. nexus knowledge shows the memory organized:
  sections per project folder, top labels and top commands, and
  the known procedures - commands run three or more times.
  nexus dataset writes one project's commands as training-ready
  JSONL, deduplicated with their counts, secrets scrubbed.
  nexus distill writes one folder's known procedures to a path
  you choose as a .nexushell-book candidate - in the project
  book's own format, header-commented as machine-distilled,
  commands verbatim (no scrub: it is your own file on your own
  machine). Placing it as a project's real book is your move.

Training capture:
  Output recording exists ONLY in capture, and only at your
  will. nexus capture on "<name>" starts a recorded session
  (the prompt reads NXCAP> while it runs): every command is
  saved with its output and its exit code into the dataset
  datasets/<name>.jsonl, under the name you chose. nexus
  capture off (or leaving the session) ends it and parses the
  session into the dataset. The limits are printed when
  capture begins: outputs are capped per entry at
  capture_cap_kb (config.json, default 64 KB) and cuts are
  marked; full-screen programs (vim, top, htop, less) do not
  capture cleanly and are flagged, never saved as screen
  garbage; and a captured dataset is RAW - secrets an output
  showed are in it, so scrub before you share (the dataset
  export above scrubs; capture does not). The plain memory is
  untouched by capture: it records commands only, exactly as
  before, inside a capture session too. Capture never turns
  itself on, and a dataset is never overwritten.

Settings:
  nexus config reads and writes config.json in the NexuShell
  home - one plain file, shared by the terminal and the station
  alike. A bad or missing value falls back to its default and
  never breaks startup; every write is atomic.

The Configuration Station:
  nexus station starts a small local web page - the station -
  on 127.0.0.1 only, at the station_port from config.json
  (default 8765), in the foreground; Ctrl-C stops it. It prints
  its address with a one-time token in it: open that exact
  address. The token lives only in the station's process and
  dies when it stops; nothing external is contacted and there
  is no telemetry. Every button runs the same engine operation
  as its terminal command, and the page shows the command it
  ran and its real output. The station manages environments
  (create, list, remove) and shows the activation command -
  the terminal activates, because activation changes a shell's
  own process and no page can reach into an open shell; the
  station can instead launch a NEW terminal already activated.
  The station cannot start training capture (a recorded session
  needs your shell) and cannot set its own password. nexus
  station-password sets that optional lock: it asks twice, and
  only a salted hash (pbkdf2-sha256) is stored in config.json -
  never the password itself; --clear removes the lock. The
  terminal needs no station and loses nothing without it.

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
That is the main book's Arbiter store, where it has always lived;
a named memory book's Arbiter data lives in arbiter/<book>/, so
books never share a seal, a lock, or an audit log.

Project books (Phase 5): a project folder may carry a plain-text
.nexushell-book - one command per line, blank lines and lines
starting with # ignored. suggest reads it for that folder and the
book command prints it. The book belongs to the project, not to
the memory: the engine reads it and never writes a project's own
book - distill writes book-format candidates only where you
point it - and export, import, and stats do not touch books.
"""
import contextlib
import fcntl
import json
import marshal
import os
import re
import stat
import sys
import time
import zlib


class _LazyModule:
    """A standard-library module imported on first use. The faces
    call the engine on every prompt and every suggestion, so the
    modules only the rarer commands need are not paid for there."""

    def __init__(self, name):
        self._name = name
        self._mod = None

    def __getattr__(self, attr):
        if self._mod is None:
            self._mod = __import__(self._name)
        return getattr(self._mod, attr)


base64 = _LazyModule("base64")
datetime = _LazyModule("datetime")
getpass = _LazyModule("getpass")
hashlib = _LazyModule("hashlib")
hmac = _LazyModule("hmac")
platform = _LazyModule("platform")
shutil = _LazyModule("shutil")
subprocess = _LazyModule("subprocess")
tempfile = _LazyModule("tempfile")
from collections import Counter

SHELLS = ("bash", "fish")

VERSION = 1
HEADER = {"v": VERSION, "kind": "nexushell-memory"}


def home():
    return os.environ.get(
        "NEXUSHELL_HOME", os.path.join(os.path.expanduser("~"), ".nexushell")
    )


def atomic_write(path, text):
    """Write text to path atomically: a temp file in the same
    folder, then os.replace. A crash mid-write leaves the old
    file whole, never a half-written one (AVS ruling, Q5)."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=parent or ".", prefix=".nx-atomic-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------
# config.json - the one settings file, in the NexuShell home,
# shared by the terminal and (later) the station: one file, both
# faces, no drift (AVS ruling, Q5). Plain JSON, hand-editable.
# Every value is validated as it is loaded: an invalid or missing
# value falls back to its default and the tool still starts - a
# bad edit never breaks startup. Writes are atomic.
# ---------------------------------------------------------------

CONFIG_DEFAULTS = {
    "capture_cap_kb": 64,
    "station_port": 8765,
    "station_password_hash": None,
}
SETTABLE_KEYS = ("capture_cap_kb", "station_port")


def config_path():
    return os.path.join(home(), "config.json")


def _config_raw():
    """The config file parsed as a dict, or {} when it is absent,
    unreadable, or not a JSON object. Never raises."""
    try:
        with open(config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def load_config():
    """The effective settings: each known key validated against
    the raw file, falling back to its default when the stored
    value is missing or invalid."""
    raw = _config_raw()
    eff = {}
    cap = raw.get("capture_cap_kb")
    eff["capture_cap_kb"] = cap if _positive_int(cap) \
        else CONFIG_DEFAULTS["capture_cap_kb"]
    port = raw.get("station_port")
    eff["station_port"] = port if _positive_int(port) and port <= 65535 \
        else CONFIG_DEFAULTS["station_port"]
    hashed = raw.get("station_password_hash")
    eff["station_password_hash"] = hashed \
        if isinstance(hashed, str) and hashed else None
    return eff


def save_config_key(key, value):
    """Set one key in the raw config, preserving any other keys
    the user keeps there, written atomically."""
    raw = _config_raw()
    raw[key] = value
    atomic_write(config_path(), json.dumps(raw, indent=2) + "\n")


# ---------------------------------------------------------------
# Memory books - one memory per project (spec Part 1). The
# existing memory.jsonl IS the book named "main"; named books
# live in books/<name>.jsonl. The active book is named in the
# active-book file; every memory path below resolves through
# it, so remember / suggest / forget / stats / smart / export /
# import / fish-sync and the Arbiter all work on the active
# book without knowing books exist.
# ---------------------------------------------------------------

BOOK_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")
MAIN_BOOK = "main"


def booksdir():
    return os.path.join(home(), "books")


def main_mempath():
    return os.path.join(home(), "memory.jsonl")


def book_path(name):
    if name == MAIN_BOOK:
        return main_mempath()
    return os.path.join(booksdir(), name + ".jsonl")


def active_book_path():
    return os.path.join(home(), "active-book")


_active_notice_shown = False


def active_book(notice=True):
    """The active memory book's name. Absent active-book file:
    main, the standing default. A corrupt one - unreadable, an
    invalid name, or a book that does not exist - falls back to
    main with a printed notice (once per process, to stderr),
    never a crash."""
    global _active_notice_shown
    path = active_book_path()
    if not os.path.exists(path):
        return MAIN_BOOK
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            name = f.read().strip()
    except OSError:
        name = ""
    if BOOK_NAME_RE.match(name) and (name == MAIN_BOOK
                                     or os.path.exists(book_path(name))):
        return name
    if notice and not _active_notice_shown:
        _active_notice_shown = True
        print(f"nexushell: the active-book file names {name!r}, which is "
              "not a memory book - using \"main\"", file=sys.stderr)
    return MAIN_BOOK


def mempath():
    return book_path(active_book())


def list_books():
    """Every memory book: "main" first, then the named books in
    name order. A file in books/ whose stem is not a valid book
    name is not a book and is not listed."""
    names = [MAIN_BOOK]
    folder = booksdir()
    if os.path.isdir(folder):
        for f in sorted(os.listdir(folder)):
            if f.endswith(".jsonl") and BOOK_NAME_RE.match(f[:-len(".jsonl")]):
                names.append(f[:-len(".jsonl")])
    return names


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


def write_all(entries, path=None, private=True):
    """Write a memory file, atomically: a temp file in the same
    folder, then one rename, so a crash or a concurrent reader
    never sees a half-written file. Memory holds the commands the
    user typed, so a NEW file is created owner-only (0600) and a
    new folder 0700. An existing file keeps the mode it has, and a
    symlinked file is written through its link. private=False keeps
    the old behaviour (the umask decides) for files the user chose
    to share."""
    path = os.path.realpath(path or mempath())
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, mode=0o700 if private else 0o777, exist_ok=True)
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except FileNotFoundError:
        if private:
            mode = 0o600
        else:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
    lines = [json.dumps(HEADER)] + [json.dumps(e) for e in entries]
    fd, tmp = tempfile.mkstemp(dir=parent or ".", prefix=".nx-atomic-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def write_all_atomic(entries, path):
    """Kept for its callers: write_all is atomic itself now."""
    write_all(entries, path)


def append_entry(entry, path=None):
    """Append one entry to a memory file without rewriting it: one
    O_APPEND write of one line. A new file gets the header first
    and is created owner-only. Callers hold memory_lock()."""
    path = os.path.realpath(path or mempath())
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        size = os.fstat(fd).st_size
        data = ""
        if size == 0:
            data = json.dumps(HEADER) + "\n"
        else:
            with open(path, "rb") as r:
                r.seek(-1, os.SEEK_END)
                if r.read(1) != b"\n":
                    data = "\n"  # a damaged last line stays its own line
        data += json.dumps(entry) + "\n"
        os.write(fd, data.encode("utf-8"))
    finally:
        os.close(fd)


@contextlib.contextmanager
def memory_lock():
    """Hold the active book's write lock. Every change to a memory
    book happens under it, so two shells writing at once never
    lose each other's commands. The lock files live in
    <home>/locks/ (one per book) and are only lock files: empty,
    safe to delete while nothing runs."""
    folder = os.path.join(home(), "locks")
    os.makedirs(home(), mode=0o700, exist_ok=True)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd = os.open(os.path.join(folder, active_book() + ".lock"),
                 os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def arbdir():
    """The ACTIVE book's Arbiter store. The main book's store is
    arbiter/ itself - where it has always lived, so every existing
    seal, lock, and audit log keeps its home and the faces' seal
    detection is untouched. A named book's store is arbiter/<book>/,
    so books never share a seal, a lock, or an audit log."""
    book = active_book()
    if book == MAIN_BOOK:
        return os.path.join(home(), "arbiter")
    return os.path.join(home(), "arbiter", book)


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
    os.makedirs(arbdir(), mode=0o700, exist_ok=True)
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


def cmd_remember(cmd_text, cwd, shell=None, exit_code=None):
    """Append one entry. The shell tag is recorded only when it is
    exactly "bash" or "fish"; any other value (or none) stores the
    entry untagged, so older callers keep working unchanged. The
    exit code is recorded only when it parses as an integer; any
    other value (or none) stores no "exit" field."""
    cmd_text = cmd_text.strip()
    if not cmd_text:
        return 0
    if is_locked():
        print("remember: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        return 1
    with memory_lock():
        return _remember_locked(cmd_text, cwd, shell, exit_code)


def _last_entry(path):
    """The last whole entry of a memory file, read from its tail
    (never the whole file), or None."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 65536))
            tail = f.read()
    except FileNotFoundError:
        return None
    for raw in reversed(tail.split(b"\n")):
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            return None  # a damaged last line: nothing to compare with
        return obj if isinstance(obj, dict) and "cmd" in obj else None
    return None


def _remember_locked(cmd_text, cwd, shell, exit_code):
    if shell not in SHELLS:
        shell = None
    try:
        exit_code = int(exit_code) if exit_code is not None else None
    except (TypeError, ValueError):
        exit_code = None
    last = _last_entry(mempath())
    if last is not None and last.get("cmd") == cmd_text \
            and last.get("cwd") == cwd \
            and last.get("shell") == shell:
        return 0  # consecutive duplicate: already the freshest memory
    entry = {"cmd": cmd_text, "cwd": cwd, "ts": int(time.time())}
    if shell is not None:
        entry["shell"] = shell
    if exit_code is not None:
        entry["exit"] = exit_code
    # A stored label sticks within its book: if this command was
    # tagged here before, the new entry carries the same label, so
    # a tagged command reads under one label everywhere in the book.
    # The suggestion index holds each command's first stored label.
    known = load_index().get(cmd_text)
    if known is not None and known[5]:
        entry["label"] = known[5]
    append_entry(entry)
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


# ---------------------------------------------------------------
# The suggestion index: the counts rank() needs, per command,
# kept in <home>/cache/<book>.index and brought up to date
# incrementally. Remembering only ever appends to a memory book,
# so the index records how far into the file it has read and
# parses only what was appended since. Any rewrite (forget,
# import, tag, rollback, an edit by hand) replaces the file, and
# a new inode or a shorter file rebuilds the index from scratch.
# The index is a cache: deleting it is always safe, and the order
# it gives is exactly rank()'s order over the same entries.
# ---------------------------------------------------------------

INDEX_VERSION = 4


def index_path():
    return os.path.join(home(), "cache", active_book() + ".index")


def _index_add(stats, e):
    c = e["cmd"]
    s = stats.get(c)
    if s is None:
        s = stats[c] = [0, 0, 0, 0, {}, None]  # n, last, bash n, fish n, {cwd: n}, label
    s[0] += 1
    ts = e.get("ts", 0)
    if isinstance(ts, (int, float)) and ts > s[1]:
        s[1] = ts
    if e.get("shell") == "bash":
        s[2] += 1
    elif e.get("shell") == "fish":
        s[3] += 1
    cwd = e.get("cwd")
    if isinstance(cwd, str):
        s[4][cwd] = s[4].get(cwd, 0) + 1
    if s[5] is None and isinstance(e.get("label"), str) and e["label"]:
        s[5] = e["label"]  # the first stored label, as remember reads it


def load_index(path=None):
    """The suggestion index for a memory book: {cmd: [n, last,
    bash n, fish n, {cwd: n}]}, up to date with the file."""
    path = path or mempath()
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return {}
    ipath = index_path() if path == mempath() else None
    stats, off, sig = {}, 0, 0
    if ipath:
        try:
            with open(ipath, "rb") as f:
                ver, ino, off, sig, stats = marshal.load(f)
            if ver != INDEX_VERSION or ino != st.st_ino or off > st.st_size:
                stats, off, sig = {}, 0, 0
        except (OSError, EOFError, ValueError, TypeError):
            stats, off, sig = {}, 0, 0
    with open(path, "rb") as f:
        # The bytes the index has read must be the ones it read
        # then: a checksum of them is kept, so an edit in place,
        # anywhere, rebuilds the index. Reading and checksumming is
        # cheap; parsing is what the index saves.
        head = f.read(off)
        if zlib.crc32(head) != sig:
            stats, off = {}, 0
            head = b""
            f.seek(0)
        if off == st.st_size:
            return stats
        data = f.read()
    end = data.rfind(b"\n") + 1  # a partial last line waits for its newline
    for raw in data[:end].split(b"\n"):
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("cmd"), str):
            _index_add(stats, obj)
    off += end
    if ipath:
        sig = zlib.crc32(data[:end], zlib.crc32(head))
        try:
            os.makedirs(os.path.dirname(ipath), mode=0o700, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ipath), prefix=".nx-index-")
            with os.fdopen(fd, "wb") as f:
                marshal.dump((INDEX_VERSION, st.st_ino, off, sig, stats), f)
            os.replace(tmp, ipath)
        except OSError:
            pass  # a cache that cannot be written is only a slower answer
    return stats


def rank_index(prefix, cwd, stats, shell=None):
    """rank(), over the index: the same keys in the same order -
    typed in this folder first, then learned in the asking shell,
    then most often used, then most recent."""
    col = 2 if shell == "bash" else 3 if shell == "fish" else None
    hits = []
    for c, s in stats.items():
        if not c.startswith(prefix) or c == prefix:
            continue
        hits.append(((cwd in s[4]), (col is not None and s[col] > 0),
                     s[0], s[1], c))
    hits.sort(key=lambda h: h[:4], reverse=True)
    return [h[4] for h in hits]


def cmd_suggest(args):
    one = "--one" in args
    args = [a for a in args if a != "--one"]
    limit = 1 if one else 5
    if "--limit" in args:
        i = args.index("--limit")
        try:
            limit = max(1, min(int(args[i + 1]), 500))
        except (IndexError, ValueError):
            print("suggest: --limit takes a number", file=sys.stderr)
            return 2
        args = args[:i] + args[i + 2:]
    shell, args = asking_shell(args)
    prefix = args[0] if args else ""
    cwd = args[1] if len(args) > 1 else os.getcwd()
    stats = load_index()
    matches = rank_index(prefix, cwd, stats, shell)
    # Project book: this folder's book commands join the pool as
    # folder-local candidates, in book order, after the commands
    # remembered in this folder and before all others. A command
    # both remembered and in the book already appears once, at its
    # remembered place. No book file: matches are exactly as ranked.
    book = [c for c in load_book(cwd)
            if c.startswith(prefix) and c != prefix and c not in matches]
    if book:
        cut = 0
        for i, m in enumerate(matches):
            if cwd in stats[m][4]:
                cut = i + 1
        matches = matches[:cut] + book + matches[cut:]
    for m in matches[:limit]:
        print(m)
    return 0


MAIN_PROTECTED = ('the "main" memory book is blacklisted from changes - '
                  "it is NexuShell's own learning memory; switch to a "
                  'memory book of your own first (nexus memory-book use '
                  '"<name>")')


def cmd_forget(cmd_text):
    if active_book() == MAIN_BOOK:
        print(f"forget: refused - {MAIN_PROTECTED}", file=sys.stderr)
        return 1
    with memory_lock():
        entries = load_entries()
        kept = [e for e in entries if e["cmd"] != cmd_text]
        write_all(kept)
    print(f"forgot {len(entries) - len(kept)} entr(ies)")
    return 0


def cmd_export(path):
    entries = load_entries()
    write_all(entries, path, private=False)
    print(f"exported {len(entries)} entries to {path} "
          f"(memory book \"{active_book()}\")")
    return 0


def cmd_import(path):
    if active_book() == MAIN_BOOK:
        print(f"import: refused - {MAIN_PROTECTED}", file=sys.stderr)
        return 1
    incoming = load_entries(path)
    with memory_lock():
        mine = load_entries()
        seen = {(e["cmd"], e.get("cwd"), e.get("ts")) for e in mine}
        added = 0
        for e in incoming:
            key = (e["cmd"], e.get("cwd"), e.get("ts"))
            if key not in seen:
                mine.append(e)
                seen.add(key)
                added += 1
        mine.sort(key=lambda e: e.get("ts", 0))
        write_all(mine)
    print(f"imported {added} new entries ({len(mine)} total) "
          f"into memory book \"{active_book()}\"")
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


def fish_sync_fresh(path):
    """The memory entries fish's history at path does not hold yet,
    oldest first. Skipped: a (cmd, when) pair already there; a
    command remembered FROM fish that fish's history holds at all
    (fish recorded it itself, stamped when it began, not when it
    ended); and any command fish's history holds stamped at or
    after the entry's own time (it is already there, newer - as
    when fish added it itself through `history append`)."""
    existing = load_fish_history(path)
    have = {(e["cmd"], e["ts"]) for e in existing}
    newest = {}
    for e in existing:
        if e["ts"] > newest.get(e["cmd"], -1):
            newest[e["cmd"]] = e["ts"]
    fresh = []
    for e in load_entries():
        ts = e.get("ts", 0)
        key = (e["cmd"], ts)
        if e.get("shell") == "fish" and e["cmd"] in newest:
            continue
        if newest.get(e["cmd"], -1) >= ts:
            continue
        if key not in have:
            have.add(key)
            fresh.append({"cmd": e["cmd"], "ts": ts})
    fresh.sort(key=lambda e: e["ts"])
    return existing, fresh


def cmd_fish_sync(path, print_only=False):
    """Merge the memory into a fish_history file (Phase 4: the fish
    face). Append-only: existing entries are never deleted, edited,
    or reordered; only what fish_sync_fresh finds missing is added,
    oldest first, so the file stays sorted by when as long as the
    synced memory is newer than the history already there - the
    normal case, since the sync runs when a fish shell starts.
    With --print, nothing is written: the missing commands are
    printed, each ended by a NUL, for a running fish to add to its
    own history (`history append`, fish 4.2 and later)."""
    existing, fresh = fish_sync_fresh(path)
    if print_only:
        for e in fresh:
            sys.stdout.write(e["cmd"] + "\0")
        return 0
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
    print(f"fish-sync: added {len(fresh)} entries "
          f"({len(existing) + len(fresh)} total) "
          f"from memory book \"{active_book()}\"")
    return 0


def cmd_seal():
    if is_locked():
        print("seal: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        audit("seal", "refused: locked")
        return 1
    entries = load_entries()
    os.makedirs(arbdir(), mode=0o700, exist_ok=True)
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


def seal_matches(record):
    """True when the sealed copy still has the sha256 recorded at seal
    time. An older seal.json with no sha256 cannot be checked and is
    accepted as before; one that has it must match."""
    recorded = record.get("sha256")
    return recorded is None or recorded == file_sha256(sealpath())


def cmd_verify():
    record, sealed = load_seal()
    if record is None:
        print("verify: no seal — run nexus seal first")
        audit("verify", "no seal")
        return 1
    if not seal_matches(record):
        print("verify: SEAL TAMPERED - the sealed copy no longer matches "
              "the sha256 recorded when it was sealed")
        audit("verify", "seal tampered: sealed copy does not match its recorded sha256")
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
    os.makedirs(arbdir(), mode=0o700, exist_ok=True)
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
        os.chmod(mempath(), 0o600)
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
    if not seal_matches(record):
        print("rollback: refused - the sealed copy no longer matches its "
              "recorded sha256", file=sys.stderr)
        audit("rollback", "refused: seal tampered")
        return 1
    # Never destroy on the way back: keep the current state first.
    with memory_lock():
        if os.path.exists(mempath()):
            shutil.copyfile(mempath(), os.path.join(arbdir(), "pre-rollback-memory.jsonl"))
            os.chmod(os.path.join(arbdir(), "pre-rollback-memory.jsonl"), 0o600)
        else:
            write_all([], os.path.join(arbdir(), "pre-rollback-memory.jsonl"))
        with open(sealpath(), "r", encoding="utf-8") as f:
            sealed_text = f.read()
        target = os.path.realpath(mempath())
        atomic_write(target, sealed_text)
        os.chmod(target, 0o600)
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
# config - the settings file's face (Q5). get prints one value;
# set writes capture_cap_kb / station_port only, validated as
# positive integers. The password hash is the station's to set
# (Part 7) and is refused here, plainly.
# ---------------------------------------------------------------

def cmd_config(rest):
    if not rest:
        eff = load_config()
        print(f"config: {config_path()}")
        for key in ("capture_cap_kb", "station_port", "station_password_hash"):
            value = eff[key]
            print(f"  {key}: {'(not set)' if value is None else value}")
        return 0
    if rest[0] == "get" and len(rest) == 2:
        key = rest[1]
        if key not in CONFIG_DEFAULTS:
            print(f"config: unknown key {key!r} - the keys are: "
                  + ", ".join(CONFIG_DEFAULTS), file=sys.stderr)
            return 1
        value = load_config()[key]
        print("(not set)" if value is None else value)
        return 0
    if rest[0] == "set" and len(rest) == 3:
        key, raw = rest[1], rest[2]
        if key == "station_password_hash":
            print("config: refused - the station password hash is set "
                  "by the station's own command, not here", file=sys.stderr)
            return 1
        if key not in SETTABLE_KEYS:
            print(f"config: refused - {key!r} cannot be set here; "
                  "the settable keys are: " + ", ".join(SETTABLE_KEYS),
                  file=sys.stderr)
            return 1
        try:
            value = int(raw)
        except ValueError:
            value = None
        if value is None or value <= 0 or (key == "station_port" and value > 65535):
            print(f"config: refused - {key} must be a positive integer"
                  + (" (a port: 1-65535)" if key == "station_port" else ""),
                  file=sys.stderr)
            return 1
        save_config_key(key, value)
        print(f"config: {key} = {value} (in {config_path()})")
        return 0
    print(__doc__)
    return 2


# ---------------------------------------------------------------
# station - the Configuration Station's face (spec Part 7).
# `nexus station` runs nexushell-station.py in the foreground;
# the station process owns the token and the page. The password
# lock is set here, in the terminal, where getpass can ask
# without echo: only a salted pbkdf2-sha256 hash is stored, in
# config.json, through the same atomic write as every setting.
# `nexus config set` refuses this key (above) on purpose.
# ---------------------------------------------------------------

STATION_PBKDF2_ITERS = 260000


def hash_station_password(password):
    salt = os.urandom(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                  salt, STATION_PBKDF2_ITERS)
    return "pbkdf2-sha256$%d$%s$%s" % (
        STATION_PBKDF2_ITERS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(derived).decode("ascii"))


def verify_station_password(stored, password):
    """Constant-time verification of a password against a stored
    pbkdf2-sha256 hash string. Any malformed stored value simply
    does not match - never a crash, never a hint about which part
    failed."""
    try:
        scheme, iters, salt_b64, hash_b64 = stored.split("$")
        if scheme != "pbkdf2-sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                      salt, int(iters))
    except Exception:
        return False
    return hmac.compare_digest(derived, expected)


def cmd_station(rest):
    if rest:
        print(__doc__)
        return 2
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.path.join(here, "nexushell-station.py"),
                  os.path.join(home(), "nexushell-station.py")]
    station = next((p for p in candidates if os.path.isfile(p)), None)
    if station is None:
        print("station: refused - nexushell-station.py was not found "
              "beside the engine or in the NexuShell home", file=sys.stderr)
        return 1
    env = dict(os.environ)
    env["NEXUSHELL_HOME"] = home()
    print("station: starting the Configuration Station "
          "(Ctrl-C in this terminal stops it)")
    try:
        return subprocess.call([sys.executable, station], env=env)
    except KeyboardInterrupt:
        print("\nstation: stopped")
        return 0


def cmd_station_password(rest):
    if rest == ["--clear"]:
        if not load_config()["station_password_hash"]:
            print("station-password: no station password is set - "
                  "nothing to clear")
            return 0
        save_config_key("station_password_hash", None)
        print("station-password: cleared - the station now opens "
              "with its launch token alone")
        return 0
    if rest:
        print(__doc__)
        return 2
    if sys.stdin.isatty():
        first = getpass.getpass("New station password: ")
        second = getpass.getpass("Again, to be sure: ")
    else:
        # No terminal to ask: read the two entries from stdin
        # itself. getpass would open /dev/tty and ignore a pipe,
        # which hangs any caller feeding answers programmatically
        # (the circuit, the station loop) on a machine that HAS a
        # terminal. Piped input gets piped behavior, deterministically.
        print("New station password: ", end="", flush=True)
        first = sys.stdin.readline().rstrip("\n")
        print("Again, to be sure: ", end="", flush=True)
        second = sys.stdin.readline().rstrip("\n")
    if first != second:
        print("station-password: refused - the two entries did not "
              "match; nothing was stored", file=sys.stderr)
        return 1
    if len(first) < 8:
        print("station-password: refused - a station password is at "
              "least 8 characters; nothing was stored", file=sys.stderr)
        return 1
    save_config_key("station_password_hash", hash_station_password(first))
    print("station-password: set - only a salted hash is stored in "
          f"{config_path()}; the station will open locked")
    return 0


# ---------------------------------------------------------------
# memory-book - the books' face (spec Part 1). list / new / use /
# delete. main is reserved and blacklisted from deletion; the
# active book cannot be deleted (switch first), so a shell is
# never left pointing at a book that is gone.
# ---------------------------------------------------------------

def cmd_memory_book(rest):
    sub = rest[0]
    if sub == "list":
        active = active_book()
        for name in list_books():
            n = len(load_entries(book_path(name)))
            mark = " (active)" if name == active else ""
            print(f"  {name}: {n} entries{mark}")
        return 0
    name = rest[1]
    if sub == "new":
        if not BOOK_NAME_RE.match(name):
            print(f"memory-book: refused - {name!r} is not a valid book "
                  "name (letters, digits, dash, underscore; 1-41 chars, "
                  "starting with a letter or digit)", file=sys.stderr)
            return 1
        if name == MAIN_BOOK:
            print('memory-book: refused - "main" is reserved; it is the '
                  "original memory and already exists", file=sys.stderr)
            return 1
        if os.path.exists(book_path(name)):
            print(f"memory-book: refused - the memory book \"{name}\" "
                  "already exists", file=sys.stderr)
            return 1
        write_all([], book_path(name))
        print(f"created memory book \"{name}\" (0 entries)")
        return 0
    if sub == "use":
        if name not in list_books():
            print(f"memory-book: refused - there is no memory book "
                  f"\"{name}\" (nexus memory-book list shows them)",
                  file=sys.stderr)
            return 1
        old = active_book()
        old_n = len(load_entries(book_path(old)))
        new_n = len(load_entries(book_path(name)))
        if old == name:
            print(f"memory book \"{name}\" is already active ({new_n} entries)")
            return 0
        atomic_write(active_book_path(), name + "\n")
        print(f"active memory book: \"{old}\" ({old_n} entries) "
              f"-> \"{name}\" ({new_n} entries)")
        return 0
    if sub == "delete":
        if name == MAIN_BOOK:
            print(f"memory-book: refused - {MAIN_PROTECTED}",
                  file=sys.stderr)
            return 1
        if name not in list_books():
            print(f"memory-book: refused - there is no memory book "
                  f"\"{name}\"", file=sys.stderr)
            return 1
        if name == active_book():
            print(f"memory-book: refused - \"{name}\" is the active "
                  "memory book; switch to another book first "
                  "(nexus memory-book use \"<name>\")", file=sys.stderr)
            return 1
        n = len(load_entries(book_path(name)))
        os.remove(book_path(name))
        extra = ""
        store = os.path.join(home(), "arbiter", name)
        if os.path.isdir(store):
            shutil.rmtree(store)
            extra = " and its Arbiter data"
        print(f"deleted memory book \"{name}\" ({n} entries){extra}")
        return 0
    print(__doc__)
    return 2


# ---------------------------------------------------------------
# Labels - a FIXED table (spec Part 2), matched on the command's
# first token (its basename, so /usr/bin/git is git). First
# match in this published order wins; a token in no row is
# "other", full stop - the table never guesses, exactly like
# form's. A label the user stored with `nexus tag` beats the
# table everywhere labels are read.
# ---------------------------------------------------------------

LABEL_TABLE = [
    ("git", {"git"}),
    ("python", {"python", "python3"}),
    ("packages", {"pip", "pip3", "apt", "apt-get", "npm", "yarn",
                  "pnpm", "brew", "dnf", "pacman"}),
    ("network", {"ssh", "scp", "sftp", "curl", "wget", "rsync",
                 "tailscale", "ping", "dig", "nslookup", "nc"}),
    ("build-test", {"pytest", "make", "cargo", "go", "gcc", "g++",
                    "clang", "node", "mvn", "gradle"}),
    ("data", {"sqlite3", "jq", "awk", "sed", "grep", "egrep",
              "fgrep", "sort", "uniq", "cut", "wc"}),
    ("files", {"ls", "cd", "mv", "cp", "rm", "mkdir", "rmdir",
               "touch", "cat", "less", "more", "head", "tail",
               "find", "file", "stat", "tree", "pwd", "pushd",
               "popd"}),
    ("system", {"systemctl", "service", "ps", "kill", "killall",
                "pkill", "top", "htop", "df", "du", "mount",
                "umount", "chmod", "chown", "sudo", "uname", "free",
                "uptime", "whoami", "id", "hostname"}),
]


def label_for(cmd_text):
    """The table's label for a command text: its first token,
    matched against the fixed table in order, else "other"."""
    parts = cmd_text.strip().split()
    if not parts:
        return "other"
    token = parts[0].rsplit("/", 1)[-1]
    for label, tokens in LABEL_TABLE:
        if token in tokens:
            return label
    return "other"


def entry_label(entry):
    """An entry's label: the user's stored label when there is
    one, else the table's, computed at read time - so improving
    the table re-organizes old memories for free."""
    stored = entry.get("label")
    if isinstance(stored, str) and stored:
        return stored
    return label_for(entry["cmd"])


def cmd_tag(cmd_text, label):
    if not BOOK_NAME_RE.match(label):
        print(f"tag: refused - {label!r} is not a valid label "
              "(letters, digits, dash, underscore; 1-41 chars, "
              "starting with a letter or digit)", file=sys.stderr)
        return 1
    if active_book() == MAIN_BOOK:
        print(f"tag: refused - {MAIN_PROTECTED}", file=sys.stderr)
        return 1
    with memory_lock():
        entries = load_entries()
        n = 0
        for e in entries:
            if e["cmd"] == cmd_text:
                e["label"] = label
                n += 1
        if n:
            write_all(entries)
    print(f"tagged {n} entr(ies) as \"{label}\" "
          f"in memory book \"{active_book()}\"")
    return 0


# ---------------------------------------------------------------
# knowledge - the distilled read (spec Part 3): sections per
# project folder, top labels and top commands inside each, and
# the known procedures - commands run 3+ times in a folder.
# Ordering is deterministic everywhere: count down, then name.
# Read-only; --book reads a non-active book without switching.
# ---------------------------------------------------------------

def _fmt_ts(ts):
    if not ts:
        return "unknown"
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))


def cmd_knowledge(rest):
    book = active_book()
    if rest:
        book = rest[1]
        if book not in list_books():
            print(f"knowledge: refused - there is no memory book "
                  f"\"{book}\"", file=sys.stderr)
            return 1
    entries = load_entries(book_path(book))
    print(f"knowledge: memory book \"{book}\" ({len(entries)} entries)")
    by_folder = {}
    for e in entries:
        by_folder.setdefault(e.get("cwd") or "(no folder)", []).append(e)
    folders = sorted(by_folder.items(),
                     key=lambda kv: (-len(kv[1]), kv[0]))
    procedures = []
    for folder, fentries in folders:
        counts = Counter(e["cmd"] for e in fentries)
        labels = Counter(entry_label(e) for e in fentries)
        stamps = [e.get("ts", 0) for e in fentries]
        print(f"{folder}")
        print(f"  entries: {len(fentries)}")
        print(f"  first used: {_fmt_ts(min(stamps))}")
        print(f"  last used: {_fmt_ts(max(stamps))}")
        print("  top labels:")
        for label, n in _top(labels, 3):
            print(f"    {n}x  {label}")
        print("  top commands:")
        for c, n in _top(counts, 3):
            print(f"    {n}x  {c}")
        for c, n in counts.items():
            if n >= 3:
                procedures.append((folder, c, n))
    print("Known procedures (3+ runs in a project):")
    if not procedures:
        print("  (none yet)")
    for folder, c, n in sorted(procedures, key=lambda p: (-p[2], p[1], p[0])):
        print(f"  {n}x  {c}  ({folder})")
    return 0


# ---------------------------------------------------------------
# dataset - the training-ready export (spec Part 4). One line
# per distinct command in scope, frequency kept (how often a
# thing runs IS the signal), worked/failed counts from the exit
# field, and a MANDATORY scrub: secrets are replaced with
# REDACTED before anything is written, and the stored memory is
# never altered. If the scrubber itself fails, nothing is
# written - a refusal, not a partial file.
# ---------------------------------------------------------------

SCRUB_PATTERNS = [
    # A scrubbed value stops before a quote character, so a quoted
    # secret ('Authorization: Bearer abc') keeps its closing quote -
    # the value is fully removed, the quoting around it is not eaten.
    # An opening quote, when present, is kept and the value after it
    # is what is replaced.
    (re.compile(r"Bearer\s+([\"']?)[^\s\"']+"), r"Bearer \1REDACTED"),
    (re.compile(r"(--password|--passwd|--token|--api-key|--secret)(=|\s+)([\"']?)[^\s\"']+"),
     r"\1\2\3REDACTED"),
    (re.compile(r"\b([A-Za-z0-9_]*(?:KEY|SECRET|PASSWORD|PASSWD|TOKEN))\s*=\s*([\"']?)[^\s\"']+"),
     r"\1=\2REDACTED"),
    (re.compile(r"\b[A-Za-z0-9_\-]{32,}\b"), "REDACTED"),
]


def scrub_text(text):
    out = text
    for rx, replacement in SCRUB_PATTERNS:
        out = rx.sub(replacement, out)
    return out


def cmd_dataset(scope, out_path):
    if scope in list_books():
        entries = load_entries(book_path(scope))
        source = f"memory book \"{scope}\""
    elif os.path.isabs(scope):
        entries = [e for e in load_entries() if e.get("cwd") == scope]
        source = f"folder {scope} in memory book \"{active_book()}\""
    else:
        print(f"dataset: refused - {scope!r} is neither a memory book "
              "nor an absolute folder path", file=sys.stderr)
        return 1
    if os.path.exists(out_path):
        print(f"dataset: refused - {out_path} already exists; "
              "a dataset is never overwritten", file=sys.stderr)
        return 1
    try:
        groups = {}
        for e in entries:
            clean = scrub_text(e["cmd"])
            key = (clean, e.get("cwd"))
            g = groups.setdefault(key, {"cmd": clean, "project": e.get("cwd"),
                                        "label": None, "shells": set(),
                                        "count": 0, "ok": 0, "failed": 0,
                                        "scrubbed": clean != e["cmd"]})
            g["scrubbed"] = g["scrubbed"] or clean != e["cmd"]
            stored = e.get("label")
            if g["label"] is None and isinstance(stored, str) and stored:
                g["label"] = stored
            if e.get("shell") in SHELLS:
                g["shells"].add(e["shell"])
            g["count"] += 1
            if e.get("exit") == 0:
                g["ok"] += 1
            elif isinstance(e.get("exit"), int):
                g["failed"] += 1
        rows = []
        scrubbed_lines = 0
        for g in groups.values():
            if g["label"] is None:
                g["label"] = label_for(g["cmd"])
            if g["scrubbed"]:
                scrubbed_lines += 1
            rows.append({"cmd": g["cmd"], "project": g["project"],
                         "label": g["label"], "shells": sorted(g["shells"]),
                         "count": g["count"], "ok": g["ok"],
                         "failed": g["failed"]})
    except Exception as exc:  # the scrub must never fail open
        print(f"dataset: refused - the scrub failed ({exc}); "
              "nothing was written", file=sys.stderr)
        return 1
    rows.sort(key=lambda r: (-r["count"], r["cmd"], r["project"] or ""))
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    meta = {"meta": True, "source": source, "entries": len(rows),
            "note": "commands are raw material; intent pairing is the "
                    "trainer's next step"}
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(meta) + "\n")
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"dataset: wrote {len(rows)} entries to {out_path} "
          f"({scrubbed_lines} scrubbed of secrets)")
    return 0


# ---------------------------------------------------------------
# distill - a project book candidate from the memory (spec
# Part 5). The folder's known procedures (the same 3+ threshold
# knowledge uses) are written to the user's chosen path in the
# project book's own format - one command per line, the lines
# starting with # that load_book ignores carrying the provenance
# - so the shipped book machinery reads the file unchanged.
# Unlike dataset, distill does NOT scrub: it writes the user's
# own commands to the user's own chosen path on their own
# machine, like a book export, and says so. It never overwrites,
# and placing the candidate as a project's real .nexushell-book
# is the user's move, as books have always been project-owned.
# ---------------------------------------------------------------

def cmd_distill(folder, out_path):
    book = active_book()
    entries = [e for e in load_entries() if e.get("cwd") == folder] \
        if os.path.isabs(folder) else []
    if not entries:
        print(f"distill: refused - no entries for folder {folder} "
              f"in memory book \"{book}\"", file=sys.stderr)
        return 1
    counts = Counter(e["cmd"] for e in entries)
    procedures = sorted(((c, n) for c, n in counts.items() if n >= 3),
                        key=lambda p: (-p[1], p[0]))
    if not procedures:
        print(f"distill: refused - folder {folder} has {len(entries)} "
              f"entr(ies) in memory book \"{book}\" but no known "
              "procedures (a known procedure is a command run 3 or "
              "more times)", file=sys.stderr)
        return 1
    if os.path.exists(out_path):
        print(f"distill: refused - {out_path} already exists; "
              "a distilled book is never overwritten", file=sys.stderr)
        return 1
    parent = os.path.dirname(os.path.abspath(out_path))
    if not os.path.isdir(parent):
        print(f"distill: refused - the folder {parent} does not exist",
              file=sys.stderr)
        return 1
    lines = ["# machine-distilled by nexus distill - a candidate, "
             "not hand-written",
             f"# source: memory book \"{book}\"",
             f"# folder: {folder}",
             f"# distilled: {time.strftime('%Y-%m-%d', time.localtime())}"]
    lines += [c for c, _ in procedures]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"distill: wrote {len(procedures)} known procedure(s) from "
          f"memory book \"{book}\" to {out_path}")
    for c, n in procedures:
        print(f"  {n}x  {c}")
    print("distill: commands are written verbatim, exactly as "
          "remembered - no scrub is applied")
    print("distill: this is a candidate - placing it as the project's "
          ".nexushell-book is your move")
    return 0


# ---------------------------------------------------------------
# capture - training capture (spec Part 6, AVS ruling Q4).
# Output recording exists ONLY here, and only at the user's
# will: `nexus capture on "<name>"` begins a named dataset,
# `off` ends it, `status` says plainly which. The toggle lives
# in the faces: on the user's `capture on`, the face calls the
# engine's begin (state + empty dataset + the printed limits),
# then runs the user's shell inside a recorded session (the
# `script` program) with a marker planted at every prompt. The
# marker line - @@NXCAP@@ exit=<n> cwd=<path> @@ - is printed by
# the prompt hook BEFORE the prompt it precedes, so the marker
# that CLOSES a command's segment carries that command's exit
# code, and the marker that OPENS it carries the folder the
# command was typed in. On `capture off` inside the session (or
# a plain `exit`), the face leaves the recorded shell and calls
# finalize, and the engine parses the raw typescript into the
# dataset. The plain memory is untouched by all of this: inside
# the session the faces remember commands exactly as usual.
#
# The parser is deterministic: strip ANSI/CR, split on markers.
# A segment is kept only when a closing marker exists and its
# first line is the capture prompt ("NXCAP> ") followed by a
# non-empty command - the segment for the session-ending command
# itself (`exit`, or the inner `capture off`) has no closing
# marker and is dropped by that rule, never stored. Per-command
# wall time is not recoverable from a typescript, so an entry
# stores the session's start as "ts" and its position as "seq";
# no time is invented. A segment whose raw form enters the
# alternate screen (ESC[?1049h) - or, on the bash path, carries
# heavy control redraws (30+ CSI sequences) - is a full-screen
# program: it is stored flagged "clean": false with its output
# replaced by a note, never as screen garbage. (The CSI count
# is not used on the fish path: fish's ordinary repainting
# would trip it on every command.) A fish segment's typed line
# is repainted as it is typed, so its command text is read from
# the postexec marker the fish face plants (@@NXCMD@@, in
# fish's string-escape form) and its output from what follows
# fish's bracketed-paste-off sequence; a segment matching
# neither path's structure is skipped, never guessed at.
# fish 4.x additionally resets its terminal modes as execution
# begins - modifyOtherKeys (a ">"-prefixed CSI) and the keypad
# sequences (ESC> / ESC=) - and redraws the command line after
# the paste-off, so the stripping covers the full CSI parameter
# range and those two-byte sequences, and a leading line equal
# to the command text is dropped as that redrawn echo.
# A segment the session's shell - or the @@NXCMD@@ marker -
# identifies as fish is read the fish way first, because a
# contiguous fish repaint (fish 4.x) can leave the prompt and
# the command on one plain line for the bash reading to claim.
# On the bash reading, blank lines at the head of a segment's
# output region are trimmed, like the segment head and the
# output tail already were: a typescript's line endings can
# leave blank lines between the echoed command and its output
# (CRLF, or a doubled CR from the pty's newline translation on
# newer script/bash), and they are not part of the output.
# Output longer than the configured
# cap (config.json capture_cap_kb, default 64 KB) is cut to the
# cap, marked "capped": true, and ends with a visible truncation
# line. Datasets are never overwritten: begin refuses a name
# whose dataset file already exists.
# ---------------------------------------------------------------

CAPTURE_PROMPT = "NXCAP> "
CAPTURE_MARKER_RE = re.compile(r"^@@NXCAP@@ exit=(-?\d+) cwd=(.*?) @@\s*$",
                               re.M)
ANSI_RE = re.compile(r"\x1b\[[0-9:;<=>?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*"
                     r"(?:\x07|\x1b\\)|\x1b[0-?@-Z\\-_]")
TUI_CSI_FLOOR = 30
TUI_NOTE = "[full-screen program - output not cleanly captured]"


def datasetsdir():
    return os.path.join(home(), "datasets")


def dataset_path(name):
    return os.path.join(datasetsdir(), name + ".jsonl")


def capturedir():
    return os.path.join(home(), "capture")


def capture_raw_path(name):
    return os.path.join(capturedir(), name + ".raw")


def capture_state_path():
    return os.path.join(home(), "capture.json")


def load_capture_state():
    """The live capture's state dict, or None when no capture is
    on (or the state file is unreadable / not an object / lacks
    a valid name - a corrupt state is no state, never a crash)."""
    try:
        with open(capture_state_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and isinstance(data.get("name"), str) \
            and BOOK_NAME_RE.match(data["name"]):
        return data
    return None


def capture_limits_lines(name):
    """The limits, exactly as the feature prints them at begin.
    COMMANDS.md quotes these lines; keep the two in step."""
    cap = load_config()["capture_cap_kb"]
    return [
        f'capture: ON - dataset "{name}" ({dataset_path(name)})',
        "capture: outputs are being saved with each command - that "
        "is the point of capture, and its risk: secrets an output "
        "shows land in the dataset. Scrub before you share it "
        "(the dataset export scrubs; a captured dataset is raw).",
        f"capture: output cap: {cap} KB per entry (capture_cap_kb "
        "in config.json); longer outputs are cut and marked capped",
        "capture: full-screen programs (vim, top, htop, less) do "
        "not capture cleanly; they are flagged, never saved as "
        "screen garbage",
        "capture: the prompt reads NXCAP> while capture is on; "
        "stop with `nexus capture off` (or exit this shell)",
    ]


def capture_begin(name):
    if not BOOK_NAME_RE.match(name):
        print(f"capture: refused - {name!r} is not a valid dataset "
              "name (letters, digits, dash, underscore; 1-41 chars, "
              "starting with a letter or digit)", file=sys.stderr)
        return 1
    state = load_capture_state()
    if state is not None:
        print(f"capture: refused - capture is already on "
              f"(dataset \"{state['name']}\"); end it first "
              "(nexus capture off)", file=sys.stderr)
        return 1
    if os.path.exists(dataset_path(name)):
        print(f"capture: refused - the dataset \"{name}\" already "
              "exists; a dataset is never overwritten (choose "
              "another name)", file=sys.stderr)
        return 1
    if os.path.exists(capture_raw_path(name)):
        print(f"capture: refused - a raw session file for "
              f"\"{name}\" already exists at {capture_raw_path(name)}; "
              "choose another name", file=sys.stderr)
        return 1
    os.makedirs(datasetsdir(), mode=0o700, exist_ok=True)
    os.makedirs(capturedir(), mode=0o700, exist_ok=True)
    fd = os.open(dataset_path(name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                 0o600)
    os.close(fd)  # the empty dataset; finalize fills it
    shell = os.environ.get("NEXUSHELL_SHELL")
    state = {"name": name, "started": int(time.time()),
             "raw": capture_raw_path(name),
             "shell": shell if shell in SHELLS else None}
    atomic_write(capture_state_path(), json.dumps(state, indent=2) + "\n")
    for line in capture_limits_lines(name):
        print(line)
    return 0


FISH_DECORATION_RE = re.compile(r"^\s*⏎[\s⏎]*$")


def fish_unescape_cmd(text):
    """Decode fish's `string escape` form (the face plants the
    command text in it). fish picks between two styles: when a
    string's only specials are spaces it wraps the whole string
    in single quotes (inside them only \\' and \\\\ escape);
    otherwise it backslash-escapes: \\n, \\t, \\r, \\\\, \\ ,
    \\', \\", \\xHH, \\uXXXX. A backslash before anything else
    keeps the character itself."""
    if len(text) >= 2 and text.startswith("'") and text.endswith("'"):
        inner = text[1:-1]
        out = []
        i = 0
        while i < len(inner):
            if inner[i] == "\\" and i + 1 < len(inner) \
                    and inner[i + 1] in ("'", "\\"):
                out.append(inner[i + 1])
                i += 2
            else:
                out.append(inner[i])
                i += 1
        return "".join(out)
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != "\\" or i + 1 >= len(text):
            out.append(ch)
            i += 1
            continue
        nxt = text[i + 1]
        if nxt == "n":
            out.append("\n"); i += 2
        elif nxt == "t":
            out.append("\t"); i += 2
        elif nxt == "r":
            out.append("\r"); i += 2
        elif nxt in ("\\", " ", "'", '"'):
            out.append(nxt); i += 2
        elif nxt == "x":
            try:
                out.append(chr(int(text[i + 2:i + 4], 16))); i += 4
            except ValueError:
                out.append(nxt); i += 2
        elif nxt == "u":
            try:
                out.append(chr(int(text[i + 2:i + 6], 16))); i += 6
            except ValueError:
                out.append(nxt); i += 2
        else:
            out.append(nxt); i += 2
    return "".join(out)


def _fish_segment(body):
    """A fish segment's (cmd, output), or None when the segment
    does not carry the structure. fish repaints the typed line
    as it is typed, so the command text comes from the postexec
    marker the face plants (@@NXCMD@@, fish-escape form - read
    from the ANSI-stripped text, last " @@" on its line, so a
    command containing " @@" survives), and the output is what
    follows the bracketed-paste-off sequence (ESC[?2004l - fish
    emits it as execution begins) up to that marker, with
    fish's prompt-decoration lines removed and a leading line
    equal to the command text dropped (fish 4.x redraws the
    command after the paste-off; that echo is not output)."""
    start = body.find("\x1b[?2004l")
    if start < 0:
        return None
    plain = ANSI_RE.sub("", body).replace("\r\n", "\n").replace("\r", "\n")
    encoded = None
    for line in plain.split("\n"):
        if "@@NXCMD@@" in line:
            seg = line.split("@@NXCMD@@ ", 1)[1]
            encoded = seg.rsplit(" @@", 1)[0] if " @@" in seg else seg
            break
    if encoded is None:
        return None
    cmd_text = fish_unescape_cmd(encoded).strip()
    if not cmd_text:
        return None
    region = ANSI_RE.sub("", body[start + len("\x1b[?2004l"):])
    if "@@NXCMD@@" in region:
        region = region[:region.find("@@NXCMD@@")]
    lines = region.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [ln for ln in lines if not FISH_DECORATION_RE.match(ln)]
    while lines and not lines[0].strip():
        lines.pop(0)
    # fish 4.x re-echoes the command itself as execution begins:
    # after the bracketed-paste-off sequence it resets the
    # terminal modes (modifyOtherKeys off, keypad on) and redraws
    # the command line before the real output starts. A leading
    # line that is exactly the command text from the postexec
    # marker is that echo, not output - drop it, and any blank
    # lines it leaves at the head.
    if lines and lines[0].strip() == cmd_text:
        lines.pop(0)
        while lines and not lines[0].strip():
            lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return cmd_text, "\n".join(lines)


def parse_typescript(text, shell, started_ts, cap_bytes):
    """Parse a recorded session's typescript into dataset
    entries. Deterministic; see the section comment above for
    the segment rules. Returns the entry list."""
    markers = list(CAPTURE_MARKER_RE.finditer(text))
    entries = []
    for i in range(len(markers) - 1):
        opening, closing = markers[i], markers[i + 1]
        body = text[opening.end():closing.start()]
        plain = ANSI_RE.sub("", body).replace("\r\n", "\n").replace("\r", "\n")
        lines = plain.split("\n")
        while lines and not lines[0].strip():
            lines.pop(0)
        cmd_text = None
        output = None
        via_fish = False
        # A fish segment is identified by what planted it: the
        # session's shell, when the state recorded it, or the
        # fish face's postexec marker (@@NXCMD@@), which only a
        # fish face plants. Such a segment is read the fish way
        # FIRST: a fish repaint can leave the prompt and the
        # command on one plain line (fish 4.x repaints
        # contiguously), which the bash reading below would
        # otherwise claim - and mangle. When the fish reading
        # finds no fish structure, the bash reading still runs,
        # exactly as before.
        if shell == "fish" or "@@NXCMD@@" in body:
            fished = _fish_segment(body)
            if fished is not None:
                cmd_text, output = fished
                via_fish = True
        if cmd_text is None and lines \
                and lines[0].startswith(CAPTURE_PROMPT):
            candidate = lines[0][len(CAPTURE_PROMPT):].strip()
            if candidate:
                cmd_text = candidate
                out_lines = lines[1:]
                # Blank lines at the head of the output region
                # are not output: a typescript's line endings
                # (CRLF, or a doubled CR where the pty's newline
                # translation meets the shell's own CRLF, as on
                # newer script/bash) can leave blank lines
                # between the echoed command and what it
                # printed. The segment head and the output tail
                # are trimmed already; trim the output head the
                # same way, so the stored output is the output.
                while out_lines and not out_lines[0].strip():
                    out_lines.pop(0)
                while out_lines and not out_lines[-1].strip():
                    out_lines.pop()
                output = "\n".join(out_lines)
        if cmd_text is None:
            continue
        # The TUI call: entering the alternate screen is the
        # signal in both shells. The CSI-count heuristic applies
        # only to the bash path - a fish segment's count is its
        # ordinary repainting, not evidence of a full-screen app.
        tui = "\x1b[?1049h" in body or (
            not via_fish and body.count("\x1b[") >= TUI_CSI_FLOOR)
        try:
            exit_code = int(closing.group(1))
        except ValueError:
            exit_code = None
        capped = False
        if tui:
            output = TUI_NOTE
            clean = False
        else:
            clean = True
            raw = output.encode("utf-8")
            if len(raw) > cap_bytes:
                output = raw[:cap_bytes].decode("utf-8", errors="replace")
                output += (f"\n[output capped at {cap_bytes} bytes "
                           "by capture_cap_kb]")
                capped = True
        entry = {"cmd": cmd_text, "cwd": opening.group(2),
                 "ts": started_ts, "seq": len(entries) + 1,
                 "exit": exit_code, "output": output,
                 "clean": clean, "capped": capped}
        if shell is not None:
            entry["shell"] = shell
        entries.append(entry)
    return entries


def write_dataset_entries(name, entries):
    text = "".join(json.dumps(e) + "\n" for e in entries)
    atomic_write(dataset_path(name), text)


def capture_parse(raw_path, name, shell=None, started_ts=None):
    """The parser as an operation: read a typescript, write the
    dataset. Internal (the loop and the circuit drive the real
    parser through here); refuses to overwrite a non-empty
    dataset, like every dataset write."""
    target = dataset_path(name)
    if os.path.exists(target) and os.path.getsize(target) > 0:
        print(f"capture: refused - the dataset \"{name}\" already "
              "has entries; a dataset is never overwritten",
              file=sys.stderr)
        return 1
    if not os.path.exists(raw_path):
        print(f"capture: refused - no recorded session at {raw_path}",
              file=sys.stderr)
        return 1
    with open(raw_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    if started_ts is None:
        started_ts = int(os.path.getmtime(raw_path))
    cap = load_config()["capture_cap_kb"] * 1024
    entries = parse_typescript(text, shell, started_ts, cap)
    os.makedirs(datasetsdir(), mode=0o700, exist_ok=True)
    write_dataset_entries(name, entries)
    capped = sum(1 for e in entries if e["capped"])
    flagged = sum(1 for e in entries if not e["clean"])
    print(f"capture: parsed {len(entries)} entries into dataset "
          f"\"{name}\" ({capped} capped, {flagged} flagged not-clean)")
    return 0


def capture_finalize(from_face=False):
    state = load_capture_state()
    if state is None:
        if from_face:
            print("capture: this session's capture was already "
                  "finalized (its state is gone); nothing to do")
            return 0
        print("capture: refused - capture is not on", file=sys.stderr)
        return 1
    name = state["name"]
    raw = state.get("raw") or capture_raw_path(name)
    entries = []
    note = ""
    if os.path.exists(raw):
        with open(raw, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        cap = load_config()["capture_cap_kb"] * 1024
        entries = parse_typescript(text, state.get("shell"),
                                    state.get("started") or 0, cap)
    else:
        note = " (no recorded session was found - the dataset is empty)"
    write_dataset_entries(name, entries)
    try:
        os.remove(capture_state_path())
    except OSError:
        pass
    capped = sum(1 for e in entries if e["capped"])
    flagged = sum(1 for e in entries if not e["clean"])
    size = os.path.getsize(dataset_path(name))
    print(f'capture: OFF - dataset "{name}": {len(entries)} entries, '
          f"{size} bytes, {capped} capped, {flagged} flagged not-clean"
          f"{note}")
    if os.path.exists(raw):
        print(f"capture: the raw session is kept at {raw}")
    return 0


def capture_abort():
    """Undo a begin whose recorded session never started (the
    face calls this when `script` is unavailable): the state is
    cleared and the still-empty dataset is removed, so the name
    is free again. A dataset with entries is never removed."""
    state = load_capture_state()
    if state is None:
        print("capture: nothing to abort - capture is not on")
        return 0
    name = state["name"]
    target = dataset_path(name)
    if os.path.exists(target) and os.path.getsize(target) == 0:
        os.remove(target)
    try:
        os.remove(capture_state_path())
    except OSError:
        pass
    print(f'capture: aborted - dataset "{name}" was not recorded')
    return 0


def capture_status():
    state = load_capture_state()
    if state is None:
        print("capture: off")
        return 0
    name = state["name"]
    count = 0
    raw = state.get("raw") or capture_raw_path(name)
    if os.path.exists(raw):
        with open(raw, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        cap = load_config()["capture_cap_kb"] * 1024
        count = len(parse_typescript(text, state.get("shell"),
                                      state.get("started") or 0, cap))
    print(f'capture: ON - dataset "{name}" since '
          f'{_fmt_ts(state.get("started"))} '
          f"({count} entries captured so far)")
    return 0


def cmd_capture(rest):
    if rest == ["status"]:
        return capture_status()
    if len(rest) == 2 and rest[0] == "on":
        return capture_begin(rest[1])
    if rest == ["off"]:
        return capture_finalize()
    if len(rest) == 3 and rest[0] == "_parse":
        return capture_parse(rest[1], rest[2],
                             os.environ.get("NEXUSHELL_SHELL")
                             if os.environ.get("NEXUSHELL_SHELL") in SHELLS
                             else None)
    if rest == ["_finalize"]:
        return capture_finalize(from_face=True)
    if rest == ["_abort"]:
        return capture_abort()
    print(__doc__)
    return 2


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
              "venv-wizard.sh", "venv-wizard.fish", "nexushell-station.py"):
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
        code, _, err = eng("import", target, home_dir=home2)
        _ckt_need(code == 1 and "main" in err,
                  "import into a fresh home's main book was not refused")
        code, _, err = eng("memory-book", "new", "ckt", home_dir=home2)
        _ckt_need(code == 0, f"home2 book create: {err.strip()}")
        code, _, err = eng("memory-book", "use", "ckt", home_dir=home2)
        _ckt_need(code == 0, f"home2 book use: {err.strip()}")
        code, out, _ = eng("import", target, home_dir=home2)
        _ckt_need(code == 0 and "imported 2" in out, f"import: {out.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-F", work, home_dir=home2)
        _ckt_need(out.strip() == "echo NXCKT-FISH", "the imported memory does not suggest")
        return "the memory exports; import refuses on main and lands in a book of the user's own"

    def c_forget():
        code, _, err = eng("forget", "echo NXCKT-ONE")
        _ckt_need(code == 1 and "main" in err,
                  "forget on the main book was not refused")
        code, _, err = eng("memory-book", "new", "cktbook")
        _ckt_need(code == 0, f"book create: {err.strip()}")
        code, _, err = eng("memory-book", "use", "cktbook")
        _ckt_need(code == 0, f"book use: {err.strip()}")
        eng("remember", "echo NXCKT-ONE", work, "bash")
        eng("remember", "echo NXCKT-FISH", work, "fish")
        code, out, _ = eng("forget", "echo NXCKT-ONE")
        _ckt_need(code == 0 and "forgot 1" in out, f"forget: {out.strip()!r}")
        code, out, _ = eng("suggest", "--one", "echo NXCKT-O", work)
        _ckt_need(out.strip() == "", "the forgotten command still suggests")
        code, _, err = eng("memory-book", "use", "main")
        _ckt_need(code == 0, f"book use main: {err.strip()}")
        code, _, err = eng("memory-book", "delete", "cktbook")
        _ckt_need(code == 0, f"book delete: {err.strip()}")
        return "forget refuses on main; in a user's book it removes exactly the named command"

    def c_seal():
        code, out, err = eng("seal")
        _ckt_need(code == 0 and "sealed 2" in out, f"seal: {out.strip()!r} {err.strip()!r}")
        return "the memory is sealed (2 entries at seal time)"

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
        _ckt_need("memory-book" in out and "knowledge" in out
                  and "dataset" in out and "config" in out
                  and "capture" in out,
                  "the help text does not list the memory-book ops")
        code, _, _ = eng("help", "extra")
        _ckt_need(code == 2, "help with an argument was not refused with exit 2")
        return "help prints the usage text and exits 0; an argument exits 2"

    def c_config():
        code, out, _ = eng("config")
        _ckt_need(code == 0 and "capture_cap_kb: 64" in out
                  and "station_port: 8765" in out and "config.json" in out,
                  f"config defaults: {out.strip()[:120]!r}")
        code, out, _ = eng("config", "set", "capture_cap_kb", "128")
        _ckt_need(code == 0 and "128" in out, f"config set: {out.strip()!r}")
        code, out, _ = eng("config", "get", "capture_cap_kb")
        _ckt_need(out.strip() == "128", f"config get answered {out.strip()!r}")
        code, _, _ = eng("config", "set", "station_password_hash", "x")
        _ckt_need(code == 1, "the password hash was settable from config set")
        code, _, _ = eng("config", "set", "capture_cap_kb", "abc")
        _ckt_need(code == 1, "a non-integer capture_cap_kb was accepted")
        with open(os.path.join(nxhome, "config.json"), "w", encoding="utf-8") as f:
            f.write("this is not json")
        code, out, _ = eng("config")
        _ckt_need(code == 0 and "capture_cap_kb: 64" in out,
                  "a corrupt config did not fall back to the defaults")
        return "defaults print, set/get round-trips, refusals hold, a corrupt file falls back"

    def c_debug():
        # The debug system: stage 1's doctor report, stage
        # 2's switch, and stage 3's trace. The report must
        # print, exit 0, hash itself correctly, keep the
        # password hash out of the output, and - the strong
        # rule - change nothing in the home it reports on; the
        # switch must flip the one setting, speak its state
        # plainly, and be witnessed by the flip log; a flagged
        # run must trace by hash and prefix only and leave the
        # setting untouched.
        def snap():
            state = {}
            for dirpath, _, files in os.walk(nxhome):
                for name in files:
                    p = os.path.join(dirpath, name)
                    with open(p, "rb") as fh:
                        state[os.path.relpath(p, nxhome)] = \
                            hashlib.sha256(fh.read()).hexdigest()
            return state
        before = snap()
        code, out, _ = eng("debug", "report")
        _ckt_need(code == 0, f"debug report exit code: {code}")
        _ckt_need(out.startswith("NexuShell debug report (format 1)\n"
                                 "paths: shortened (~)\n"),
                  "the report header is wrong")
        _ckt_need("station_password:" in out and "pbkdf2" not in out,
                  "the report misstated or leaked the station password")
        rows = out.splitlines()
        _ckt_need(rows[-1].startswith("report sha256: "),
                  "the report does not end with its hash line")
        stated = rows[-1].split(": ", 1)[1]
        body = "".join(ln + "\n" for ln in rows[:-1])
        _ckt_need(hashlib.sha256(body.encode("utf-8")).hexdigest()
                  == stated, "the report's sha256 does not recompute")
        _ckt_need(snap() == before,
                  "the report changed the home it reported on")
        code, out, _ = eng("debug", "tail")
        _ckt_need(code == 0 and "no debug log yet" in out,
                  "debug tail before any log did not answer "
                  "plainly, exit 0")
        code, _, _ = eng("debug")
        _ckt_need(code == 2, "a bare `debug` was not refused with exit 2")
        # Stage 2: the switch. Status reads off before any flip;
        # on flips the one setting and says since when and from
        # where; a second on changes nothing; off flips it back;
        # the report agrees at each step; and the flip log
        # witnesses exactly the two flips (the status and report
        # calls in between record nothing), mode 600 in a mode
        # 700 folder.
        code, out, _ = eng("debug", "status")
        _ckt_need(code == 0
                  and out.splitlines()[0] == "debug: off",
                  f"status before any flip: {out.strip()!r}")
        code, out, _ = eng("debug", "on")
        _ckt_need(code == 0 and "debug: on since " in out
                  and "(turned on from: terminal)" in out,
                  f"debug on: {out.strip()!r}")
        code, out, _ = eng("debug", "status")
        _ckt_need(out.splitlines()[0].startswith("debug: on since ")
                  and "(turned on from: terminal)" in out,
                  f"status while on: {out.strip()!r}")
        code, out, _ = eng("debug", "report")
        _ckt_need(any(ln.startswith("debug: on since ")
                      and "(source: terminal)" in ln
                      for ln in out.splitlines()),
                  "the report disagrees with the switch (on)")
        code, out, _ = eng("debug", "on")
        _ckt_need(code == 0 and "already on" in out,
                  f"a second debug on: {out.strip()!r}")
        code, out, _ = eng("debug", "off")
        _ckt_need(code == 0 and out.strip() == "debug: off",
                  f"debug off: {out.strip()!r}")
        code, out, _ = eng("debug", "status")
        _ckt_need(out.splitlines()[0] == "debug: off",
                  f"status after off: {out.strip()!r}")
        code, out, _ = eng("debug", "report")
        _ckt_need(any(ln.startswith("debug: off;")
                      for ln in out.splitlines()),
                  "the report disagrees with the switch (off)")
        logpath = os.path.join(nxhome, "debug", "debug.log")
        with open(logpath, "r", encoding="utf-8") as f:
            flips = [json.loads(row) for row in f if row.strip()]
        _ckt_need([fl["flip"] for fl in flips] == ["on", "off"],
                  f"the flip log holds {flips!r}")
        _ckt_need(all(fl["source"] == "terminal" for fl in flips),
                  "a flip line lacks its source")
        _ckt_need(stat.S_IMODE(os.stat(logpath).st_mode) == 0o600,
                  "the debug log is not mode 600")
        _ckt_need(stat.S_IMODE(os.stat(
            os.path.dirname(logpath)).st_mode) == 0o700,
            "the debug folder is not mode 700")
        # Stage 3: the one-shot flag traces one run without
        # touching the setting, the log holds the run's marker
        # argument as hash and prefix only - never as text -
        # tail prints the log, and a plain run afterwards
        # (the setting is off here) leaves no trace entries.
        marker = "NXCKT-TRACE-MARKER-0123456789abcdef"
        cfgpath = os.path.join(nxhome, "config.json")
        with open(cfgpath, "rb") as f:
            cfg_before = f.read()
        code, _, err = eng("--debug", "suggest", marker, work)
        _ckt_need(code == 0,
                  f"a flagged suggest run failed: {err.strip()}")
        with open(cfgpath, "rb") as f:
            _ckt_need(f.read() == cfg_before,
                      "a flagged run changed config.json")
        with open(logpath, "r", encoding="utf-8") as f:
            logtext = f.read()
        _ckt_need(marker not in logtext,
                  "the debug log holds a traced argument's "
                  "full text")
        digest = hashlib.sha256(
            marker.encode("utf-8")).hexdigest()
        records = [json.loads(row)
                   for row in logtext.splitlines() if row.strip()]
        starts = [r for r in records
                  if r.get("event") == "run-start"
                  and r.get("source") == "flag"]
        _ckt_need(len(starts) == 1
                  and starts[0].get("op") == "suggest",
                  f"the flagged run's start entry: {starts!r}")
        argrecs = [r for r in records
                   if r.get("event") == "arg"
                   and r.get("sha256") == digest]
        _ckt_need(len(argrecs) == 1
                  and argrecs[0].get("prefix") == marker[:6]
                  and argrecs[0].get("len") == len(marker),
                  f"the marker argument's trace entry: "
                  f"{argrecs!r}")
        ends = [r for r in records
                if r.get("event") == "run-end"
                and r.get("op") == "suggest"]
        _ckt_need(len(ends) == 1 and ends[0].get("exit") == 0,
                  f"the flagged run's end entry: {ends!r}")
        code, out, _ = eng("debug", "tail")
        _ckt_need(code == 0 and "run-start" in out,
                  "debug tail did not print the log")
        nlines = len(records)
        code, _, _ = eng("suggest", marker, work)
        _ckt_need(code == 0, "a plain suggest run failed")
        with open(logpath, "r", encoding="utf-8") as f:
            _ckt_need(sum(1 for row in f if row.strip())
                      == nlines,
                      "a plain run after a flagged one was "
                      "traced")
        return ("report prints, self-hashes, leaks no password hash, "
                "and changes nothing; the switch flips one setting, "
                "status names it, and the flip log witnesses it; "
                "a flagged run traces by hash and prefix only and "
                "leaves the setting untouched")

    def c_memory_book():
        code, _, err = eng("memory-book", "new", "alpha")
        _ckt_need(code == 0, f"book new: {err.strip()}")
        code, _, _ = eng("memory-book", "new", "alpha")
        _ckt_need(code == 1, "an existing book was created twice")
        code, _, _ = eng("memory-book", "new", "main")
        _ckt_need(code == 1, "the reserved name main was accepted")
        code, out, _ = eng("memory-book", "use", "alpha")
        _ckt_need(code == 0 and "alpha" in out, f"book use: {out.strip()!r}")
        code, _, err = eng("remember", "echo NXCKT-ALPHA", work, "bash")
        _ckt_need(code == 0, f"remember into alpha: {err.strip()}")
        code, out, _ = eng("stats")
        _ckt_need("entries: 1" in out, f"alpha stats: {out.strip()[:60]!r}")
        code, _, _ = eng("memory-book", "use", "main")
        code, out, _ = eng("stats")
        _ckt_need("entries: 2" in out,
                  f"main changed while alpha was active: {out.strip()[:60]!r}")
        code, out, _ = eng("memory-book", "list")
        _ckt_need("alpha" in out and "main" in out, f"book list: {out.strip()!r}")
        code, _, _ = eng("memory-book", "delete", "main")
        _ckt_need(code == 1, "the main book was deleted")
        code, out, _ = eng("memory-book", "delete", "alpha")
        _ckt_need(code == 0 and "deleted" in out, f"book delete: {out.strip()!r}")
        return "books create, switch, and isolate; main and duplicates are refused"

    def c_tag():
        code, _, err = eng("tag", "echo NXCKT-ONE", "vcs")
        _ckt_need(code == 1 and "main" in err, "tag on the main book was not refused")
        eng("memory-book", "new", "tagbook")
        eng("memory-book", "use", "tagbook")
        eng("remember", "git status", work, "bash")
        eng("remember", "ls", work, "bash")
        eng("remember", "git status", work, "bash")
        code, out, _ = eng("tag", "git status", "vcs")
        _ckt_need(code == 0 and "tagged 2" in out, f"tag: {out.strip()!r}")
        eng("memory-book", "use", "main")
        code, _, err = eng("memory-book", "delete", "tagbook")
        _ckt_need(code == 0, f"tagbook cleanup: {err.strip()}")
        return "tag refuses on main; in a user's book the stored label lands on every match"

    def c_knowledge():
        eng("memory-book", "new", "know")
        eng("memory-book", "use", "know")
        for cmd in ("git status", "ls -la", "git status", "make test", "git status"):
            eng("remember", cmd, work, "bash")
        code, out, _ = eng("knowledge")
        _ckt_need(code == 0 and work in out and "Known procedures" in out
                  and "3x  git status" in out,
                  f"knowledge readout: {out.strip()[:160]!r}")
        code, out, _ = eng("knowledge", "--book", "main")
        _ckt_need(code == 0 and '"main"' in out,
                  "knowledge --book did not read the non-active book")
        return "sections, labels, and the 3+ known-procedures threshold read back"

    def c_dataset():
        eng("remember", "deploy --password hunter2 --token abc", work, "bash")
        eng("remember", "API_KEY=supersecretvalue make", work, "bash")
        target = os.path.join(sb, "dataset.jsonl")
        code, out, _ = eng("dataset", "know", target)
        _ckt_need(code == 0 and "scrubbed" in out, f"dataset: {out.strip()!r}")
        with open(target, "r", encoding="utf-8") as f:
            body = f.read()
        _ckt_need("hunter2" not in body and "supersecretvalue" not in body,
                  "a bait secret reached the dataset file")
        _ckt_need("REDACTED" in body and '"meta": true' in body,
                  "the dataset lacks its scrub or its meta header")
        code, _, _ = eng("dataset", "know", target)
        _ckt_need(code == 1, "an existing dataset path was overwritten")
        eng("memory-book", "use", "main")
        code, _, err = eng("memory-book", "delete", "know")
        _ckt_need(code == 0, f"know cleanup: {err.strip()}")
        return "the dataset dedupes, keeps counts, and no bait secret survives the scrub"

    def c_distill():
        eng("memory-book", "new", "distillbook")
        eng("memory-book", "use", "distillbook")
        for cmd in ("make test", "git status", "make test", "git status",
                    "make test", "git status", "ls -la"):
            eng("remember", cmd, work, "bash")
        target = os.path.join(sb, "distilled.book")
        code, out, err = eng("distill", work, target)
        _ckt_need(code == 0 and "verbatim" in out,
                  f"distill: {err.strip() or out.strip()[:120]!r}")
        with open(target, "r", encoding="utf-8") as f:
            body = f.read()
        _ckt_need("# machine-distilled" in body and "make test" in body
                  and "git status" in body and "ls -la" not in body,
                  "the distilled file lacks its header or holds a "
                  "command below the threshold")
        code, _, _ = eng("distill", work, target)
        _ckt_need(code == 1, "an existing distilled path was overwritten")
        proj = os.path.join(sb, "distillproj")
        os.makedirs(proj, exist_ok=True)
        shutil.copyfile(target, os.path.join(proj, ".nexushell-book"))
        eng("memory-book", "new", "readback")
        eng("memory-book", "use", "readback")
        code, out, _ = eng("book", proj)
        _ckt_need(code == 0 and "make test" in out and "git status" in out
                  and "machine-distilled" not in out,
                  f"the book machinery misread the distilled file: "
                  f"{out.strip()[:120]!r}")
        code, out, _ = eng("suggest", "--one", "make", proj)
        _ckt_need(out.strip() == "make test",
                  f"the distilled procedure was not offered: {out.strip()!r}")
        eng("memory-book", "use", "main")
        eng("memory-book", "delete", "distillbook")
        code, _, err = eng("memory-book", "delete", "readback")
        _ckt_need(code == 0, f"readback cleanup: {err.strip()}")
        return "known procedures distill to a book the shipped parser reads and offers; no overwrite"

    def c_capture():
        code, _, _ = eng("capture", "off")
        _ckt_need(code == 1, "capture off with none on was not refused")
        code, out, _ = eng("capture", "status")
        _ckt_need(code == 0 and out.strip() == "capture: off",
                  f"capture status answered {out.strip()!r}")
        code, _, _ = eng("capture", "on", "bad name")
        _ckt_need(code == 1, "a bad dataset name was accepted")
        code, out, _ = eng("capture", "on", "cktcap")
        _ckt_need(code == 0 and "capture: ON" in out
                  and "output cap" in out and "full-screen" in out,
                  f"capture on did not print its limits: {out.strip()[:120]!r}")
        code, _, err = eng("capture", "on", "other")
        _ckt_need(code == 1 and "already on" in err,
                  "a second capture on was not refused")
        code, out, _ = eng("capture", "status")
        _ckt_need(code == 0 and "capture: ON" in out and "cktcap" in out,
                  f"capture status while on: {out.strip()[:80]!r}")
        code, out, _ = eng("capture", "off")
        _ckt_need(code == 0 and "capture: OFF" in out
                  and "no recorded session" in out,
                  f"capture off: {out.strip()[:120]!r}")
        code, _, _ = eng("capture", "on", "cktcap")
        _ckt_need(code == 1, "an existing dataset name was begun again")
        # The real parser, on a generated fixture typescript: two
        # commands with outputs and exit codes, one bait segment
        # that enters the alternate screen, one output over the
        # cap. The markers close each segment - the last command
        # (`exit`) has no closing marker and is dropped by rule.
        cap_bytes = 64 * 1024
        big = "x" * (cap_bytes + 5000)
        fixture = (
            "@@NXCAP@@ exit=0 cwd=" + work + " @@\n"
            "NXCAP> echo NXCKT-CAP-ONE\n"
            "cap-one-output\n"
            "@@NXCAP@@ exit=0 cwd=" + work + " @@\n"
            "NXCAP> false\n"
            "@@NXCAP@@ exit=1 cwd=" + work + " @@\n"
            "NXCAP> vim bait.txt\n"
            "\x1b[?1049h\x1b[2Jbait-screen\x1b[?1049l\n"
            "@@NXCAP@@ exit=0 cwd=" + work + " @@\n"
            "NXCAP> big-output\n"
            + big + "\n"
            "@@NXCAP@@ exit=0 cwd=" + work + " @@\n"
            "NXCAP> exit\n"
        )
        raw = os.path.join(sb, "fixture.typescript")
        with open(raw, "w", encoding="utf-8") as f:
            f.write(fixture)
        code, out, err = eng("capture", "_parse", raw, "cktparsed")
        _ckt_need(code == 0, f"capture _parse: {err.strip()}")
        dpath = os.path.join(nxhome, "datasets", "cktparsed.jsonl")
        with open(dpath, "r", encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        _ckt_need(len(rows) == 4, f"the parser kept {len(rows)} entries, expected 4")
        _ckt_need(rows[0]["cmd"] == "echo NXCKT-CAP-ONE"
                  and rows[0]["output"] == "cap-one-output"
                  and rows[0]["exit"] == 0 and rows[0]["clean"] is True
                  and rows[0]["cwd"] == work and rows[0]["seq"] == 1,
                  f"first entry off: {rows[0]!r}")
        _ckt_need(rows[1]["cmd"] == "false" and rows[1]["exit"] == 1,
                  "the failing command's exit code did not land")
        _ckt_need(rows[2]["clean"] is False
                  and "not cleanly captured" in rows[2]["output"],
                  "the alternate-screen bait was not flagged")
        _ckt_need(rows[3]["capped"] is True
                  and "capped at" in rows[3]["output"]
                  and len(rows[3]["output"].encode("utf-8"))
                  <= cap_bytes + 128,
                  "the over-cap output was not capped and marked")
        return "state refusals hold; the parser lands outputs and exit codes, flags the TUI bait, caps the long output"

    def c_station_password():
        code, out, _ = eng("station-password", "--clear")
        _ckt_need(code == 0 and "no station password" in out,
                  f"clear with none set: {out.strip()!r}")
        code, _, err = eng("station-password", stdin_text="short\nshort\n")
        _ckt_need(code == 1 and "at least 8" in err,
                  "a short station password was accepted")
        code, _, err = eng("station-password",
                           stdin_text="cktpass-1\ncktpass-2\n")
        _ckt_need(code == 1 and "did not match" in err,
                  "a mismatched station password was accepted")
        code, out, _ = eng("station-password",
                           stdin_text="ckt-pass-123\nckt-pass-123\n")
        _ckt_need(code == 0 and "set" in out,
                  f"station-password set: {out.strip()!r}")
        with open(os.path.join(nxhome, "config.json"),
                  "r", encoding="utf-8") as f:
            raw = f.read()
        stored = json.loads(raw).get("station_password_hash") or ""
        _ckt_need(stored.startswith("pbkdf2-sha256$260000$")
                  and "ckt-pass-123" not in raw,
                  "config.json does not hold only a salted pbkdf2 hash")
        code, out, _ = eng("station-password", "--clear")
        _ckt_need(code == 0 and "cleared" in out,
                  f"station-password clear: {out.strip()!r}")
        code, out, _ = eng("config")
        _ckt_need("station_password_hash: (not set)" in out,
                  "the cleared password hash is still in config")
        return "set asks twice and stores only a salted hash; short and mismatched refuse; clear removes it"

    def _station_launch(port):
        eng("config", "set", "station_port", str(port))
        proc = subprocess.Popen(
            [sys.executable, os.path.join(tree, "nexushell-station.py")],
            env=base_env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True)
        line = proc.stdout.readline() if proc.stdout else ""
        m = re.search(r"token=([A-Za-z0-9_-]+)", line or "")
        _ckt_need(m, f"the station printed no launch token: {line!r}")
        return proc, m.group(1)

    def _station_http(port, method, path, body=None, headers=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            text = resp.read().decode("utf-8", "replace")
            return resp.status, dict(resp.getheaders()), text
        finally:
            conn.close()

    def _free_port():
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        return port

    def c_station():
        port = _free_port()
        proc, token = _station_launch(port)
        try:
            status, _, _ = _station_http(port, "GET", "/")
            _ckt_need(status == 403,
                      f"the station answered without a token: {status}")
            status, headers, _ = _station_http(port, "GET",
                                               f"/?token={token}")
            cookie = (headers.get("Set-Cookie") or "").split(";")[0]
            _ckt_need(status == 303 and cookie.startswith("nxstation="),
                      f"the token visit: {status}, cookie {cookie!r}")
            auth = {"Cookie": cookie}
            status, _, body = _station_http(port, "GET", "/", headers=auth)
            _ckt_need(status == 200 and "Configuration Station" in body,
                      "the station page did not render")
            status, _, body = _station_http(
                port, "POST", "/run",
                body=json.dumps({"args": ["stats"]}),
                headers={**auth, "Content-Type": "application/json"})
            result = json.loads(body)
            _ckt_need(status == 200 and result.get("exit") == 0
                      and "entries" in result.get("stdout", ""),
                      f"/run stats: {status} {body[:120]!r}")
            for refused in ("circuit", "_parse", "station"):
                status, _, _ = _station_http(
                    port, "POST", "/run",
                    body=json.dumps({"args": [refused]}),
                    headers={**auth, "Content-Type": "application/json"})
                _ckt_need(status == 403,
                          f"/run accepted the refused op {refused}")
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        # The password lock, with a hash written straight into
        # config (the fixture for the op's own check above is the
        # terminal path; here the station must honor a stored one).
        salt = os.urandom(16)
        derived = hashlib.pbkdf2_hmac("sha256", b"ckt-pass-123",
                                      salt, STATION_PBKDF2_ITERS)
        stored = "pbkdf2-sha256$%d$%s$%s" % (
            STATION_PBKDF2_ITERS,
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(derived).decode("ascii"))
        cfgpath = os.path.join(nxhome, "config.json")
        with open(cfgpath, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg["station_password_hash"] = stored
        with open(cfgpath, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        proc, token = _station_launch(port)
        try:
            status, headers, _ = _station_http(port, "GET",
                                               f"/?token={token}")
            cookie = (headers.get("Set-Cookie") or "").split(";")[0]
            auth = {"Cookie": cookie}
            status, _, body = _station_http(
                port, "POST", "/run",
                body=json.dumps({"args": ["stats"]}),
                headers={**auth, "Content-Type": "application/json"})
            _ckt_need(status == 403,
                      "the locked station ran a command before unlock")
            status, _, _ = _station_http(
                port, "POST", "/unlock", body="password=wrong-wrong",
                headers={**auth,
                         "Content-Type": "application/x-www-form-urlencoded"})
            _ckt_need(status == 403, "a wrong station password unlocked it")
            status, _, _ = _station_http(
                port, "POST", "/unlock", body="password=ckt-pass-123",
                headers={**auth,
                         "Content-Type": "application/x-www-form-urlencoded"})
            _ckt_need(status == 303, f"the right password: {status}")
            status, _, body = _station_http(
                port, "POST", "/run",
                body=json.dumps({"args": ["stats"]}),
                headers={**auth, "Content-Type": "application/json"})
            _ckt_need(status == 200
                      and json.loads(body).get("exit") == 0,
                      "the unlocked station still refuses to run")
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        eng("station-password", "--clear")
        return "token gates every endpoint; /run runs public ops and refuses the terminal-only ones; the password lock holds until the right password"

    def c_circuit_self():
        return "this run is its own exercise - the op ran end to end to produce this record"

    op_checks = {
        "remember": c_remember, "suggest": c_suggest, "book": c_book,
        "smart": c_smart, "stats": c_stats, "form": c_form,
        "fish-sync": c_fish_sync, "export": c_export_import,
        "import": c_export_import, "forget": c_forget, "seal": c_seal,
        "verify": c_verify, "lock": c_lock, "unlock": c_unlock,
        "rollback": c_rollback, "audit": c_audit, "circuit": c_circuit_self,
        "help": c_help, "config": c_config, "debug": c_debug,
        "memory-book": c_memory_book,
        "tag": c_tag, "knowledge": c_knowledge, "dataset": c_dataset,
        "distill": c_distill, "capture": c_capture,
        "station": c_station, "station-password": c_station_password,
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
                  "venv-wizard.sh", "venv-wizard.fish", "nexushell-station.py"):
            _ckt_need(file_sha256(os.path.join(idest, f)) == file_sha256(os.path.join(tree, f)),
                      f"installed {f} differs from the source tree")
        code, out, err = _ckt_run(["bash", os.path.join(tree, "uninstall.sh")], env,
                                  cwd=tree)
        _ckt_need(code == 0, f"uninstall exit {code}: {err.strip()[:160]!r}")
        _ckt_need(file_sha256(mem) == before, "install/uninstall touched the memory")
        return "the six files land byte-identical; the memory is untouched by install and uninstall"

    def s_station():
        port = _free_port()
        proc, token = _station_launch(port)
        try:
            status, _, _ = _station_http(port, "GET", "/")
            _ckt_need(status == 403, "the station answered without a token")
            status, headers, _ = _station_http(port, "GET",
                                               f"/?token={token}")
            _ckt_need(status == 303
                      and (headers.get("Set-Cookie") or "").startswith("nxstation="),
                      "the station's token visit set no session cookie")
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        return "the station component binds 127.0.0.1, refuses without its token, and answers with it"

    surface_checks = {
        "nexushell.bash": ("bash face", s_bash_face),
        "nexushell-station.py": ("station", s_station),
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
                     "audit", "circuit", "help", "config", "debug",
                     "memory-book",
                     "tag", "knowledge", "dataset", "distill", "capture",
                     "station", "station-password"]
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


# ---------------------------------------------------------------
# debug - the built-in debug system (AVS ruling, 2026-12-01: a
# system that cannot debug itself is a system no one can fix).
# It is built in stages. Stage 1 is `debug report`, the doctor
# report, and it is READ-ONLY in the strongest sense: it writes
# nothing, creates nothing, appends nothing - in particular it
# never calls audit(); where it needs the seal's state it reads
# it through load_seal / seal_matches directly, never through
# cmd_verify. Diagnostics fail OPEN, the stated opposite of the
# security guards, which fail closed: a section that cannot be
# read prints "unavailable: <reason>" and the report carries on,
# and the report exits 0 even in a broken home, because the
# report is what you run when something is already broken.
# Stage 2 is the persistent switch: `debug on` / `off` /
# `status` - ONE setting in config.json (the keys `debug`,
# `debug_since`, `debug_source`), read fresh on every call so
# a flip lands on the next process's next step, flipped on
# only from a terminal, and witnessed from day one by an
# append-only flip log at <home>/debug/debug.log (folder 700,
# file 600). The switch's own proof is the off-means-off test:
# with the setting off, the engine's answers are
# byte-identical to the previous stage's engine.
# Stage 3 completes the system: the per-operation trace in
# that same log (a run-start entry, one entry per argument
# holding only its first 6 characters, its sha256, and its
# length - never the argument itself - and a run-end entry
# with the exit code), the one-shot `--debug` flag (AVS's
# explicit invocation: trace one run, touch no setting),
# rotation of the log at 1 MB with one older file kept,
# `debug tail`, the double-asked terminal-only `debug
# clear`, and the failure hint: an uncaught exception at an
# interactive terminal prints its traceback, then one line
# pointing at `debug report`. Reasoned refusals and
# verdicts return their codes and never reach the hint -
# their silence is by construction, not by filtering.
# ---------------------------------------------------------------

DEBUG_REPORT_FORMAT = 1
DEBUG_LOG_CAP = 1024 * 1024  # the debug log rotates past 1 MB
DEBUG_HINT = ("debug: that failure was unexpected - "
              "`nexus debug report` prints this system's "
              "state, and sharing it helps whoever looks "
              "into the failure")
# This process's own invocation facts, set by main() before
# dispatch: the op it is running, and whether it was invoked
# with the one-shot --debug flag. The trace and the failure
# hint read them; main() is the only writer.
_PROCESS_OP = None
_PROCESS_FLAG_DEBUG = False
# Per-process: the debug log speaks its failure warning once
# (diagnostics fail open - and, after the first word, quietly).
_DEBUG_LOG_WARNED = False
SUITE_FILES = ("COMMANDS.md", "nexushell-station.py",
               "nexushell.bash", "nexushell.fish")


def _report_path(path, user_home, full_paths):
    """A path as the report prints it: the user's home prefix
    shortened to ~, unless full paths were asked for."""
    if full_paths or not user_home:
        return path
    if path == user_home:
        return "~"
    if path.startswith(user_home + os.sep):
        return "~" + path[len(user_home):]
    return path


def _report_section(lines, label, fn):
    """Append one report section, fail-open: fn returns the
    section's lines; a section that raises becomes one
    'unavailable' line and the report carries on."""
    try:
        lines.extend(fn())
    except Exception as exc:
        lines.append(f"{label}: unavailable: "
                     f"{type(exc).__name__}: {exc}")


def _debug_report_lines(full_paths):
    user_home = os.path.expanduser("~")
    here = os.path.dirname(os.path.abspath(__file__))
    lines = [f"NexuShell debug report (format {DEBUG_REPORT_FORMAT})",
             "paths: full" if full_paths else "paths: shortened (~)",
             "generated: " + datetime.datetime.now().astimezone()
             .isoformat(timespec="seconds"),
             f"host: {platform.node()}",
             f"platform: {platform.system()} {platform.release()}",
             f"python: {platform.python_version()}"]

    def engine_line():
        path = os.path.abspath(__file__)
        return [f"engine: {_report_path(path, user_home, full_paths)} "
                f"{os.path.getsize(path)} bytes "
                f"sha256 {file_sha256(path)}"]
    _report_section(lines, "engine", engine_line)

    def suite_lines():
        out = []
        for name in sorted(SUITE_FILES):
            path = os.path.join(here, name)
            if not os.path.isfile(path):
                # A missing suite file is stated, never silently
                # skipped: an absent line and an absent file are
                # different findings, and a diff should show it.
                out.append(f"suite {name}: absent")
            else:
                out.append(
                    f"suite {name}: "
                    f"{_report_path(path, user_home, full_paths)} "
                    f"{os.path.getsize(path)} bytes "
                    f"sha256 {file_sha256(path)}")
        return out
    _report_section(lines, "suite", suite_lines)

    def home_line():
        source = ("from NEXUSHELL_HOME"
                  if os.environ.get("NEXUSHELL_HOME") else "default")
        return [f"home: {_report_path(home(), user_home, full_paths)} "
                f"({source})"]
    _report_section(lines, "home", home_line)

    def config_lines():
        eff = load_config()
        # The station password is reported only as set / not set;
        # the stored hash itself never appears in the report.
        password = "set" if eff["station_password_hash"] else "not set"
        return [f"config: capture_cap_kb: {eff['capture_cap_kb']}",
                f"config: station_password: {password}",
                f"config: station_port: {eff['station_port']}"]
    _report_section(lines, "config", config_lines)

    def memory_line():
        book = active_book(notice=False)
        return [f'memory: book "{book}", {len(load_entries())} entries']
    _report_section(lines, "memory", memory_line)

    def seal_line():
        # Read-only, exactly cmd_verify's comparison minus its
        # audit lines and prints. A seal record that cannot be
        # read at all reports as "none" - the same answer
        # load_seal gives cmd_verify for the same state.
        record, sealed = load_seal()
        if record is None:
            return ["seal: none"]
        if not isinstance(record, dict):
            return ["seal: unavailable: the seal record is not "
                    "a JSON object"]
        if not seal_matches(record):
            return ["seal: tampered"]
        same = (Counter(map(entry_key, load_entries()))
                == Counter(map(entry_key, sealed)))
        return ["seal: match" if same else "seal: changed"]
    _report_section(lines, "seal", seal_line)

    def capture_line():
        state = load_capture_state()
        if state is None:
            return ["capture: off"]
        return [f'capture: on, dataset "{state["name"]}"']
    _report_section(lines, "capture", capture_line)

    def shell_lines():
        out = []
        for name in sorted(SHELLS):
            found = shutil.which(name)
            if found:
                out.append(f"shell {name}: "
                           f"{_report_path(found, user_home, full_paths)}")
            else:
                out.append(f"shell {name}: not found")
        return out
    _report_section(lines, "shell", shell_lines)

    def circuit_line():
        path = os.path.join(home(), "circuit-log.jsonl")
        if not os.path.exists(path):
            return ["circuit: no circuit record"]
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            rows = [row for row in f if row.strip()]
        if not rows:
            return ["circuit: no circuit record"]
        rec = json.loads(rows[-1])
        checks = rec.get("checks") or []
        passed = sum(1 for c in checks if c.get("status") == "pass")
        return [f"circuit: last {rec.get('at', '?')}, "
                f"verdict {rec.get('verdict', '?')} "
                f"({passed}/{len(checks)} checks)"]
    _report_section(lines, "circuit", circuit_line)

    # The persistent debug setting, read fresh like everything
    # else in this report; the report only reads - it never
    # records a flip and never creates the debug folder or
    # log. The station mirror's environment variable
    # (test-only, undocumented) is also named when this
    # process carries it - whether it is set, never its value.
    setting = load_debug_setting()
    if setting["on"]:
        state = (f"on since {setting['since'] or 'an unknown time'} "
                 f"(source: {setting['source'] or 'unknown'})")
    else:
        state = "off"
    mirror = ("set for this process"
              if os.environ.get("NEXUSHELL_STATION_DEBUG")
              else "not set")
    lines.append(f"debug: {state}; station mirror env "
                 f"NEXUSHELL_STATION_DEBUG: {mirror}")
    return lines


def cmd_debug_report(full_paths=False):
    lines = _debug_report_lines(full_paths)
    # The final line hashes the report itself: the sha256 of the
    # exact bytes printed before it - every preceding line's
    # UTF-8 bytes, each followed by one "\n", in order. The
    # final line and its own newline are NOT covered.
    body = "".join(line + "\n" for line in lines)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    sys.stdout.write(body)
    print(f"report sha256: {digest}")
    return 0


def _now_iso():
    """Now, local, ISO with seconds - the stamp format the
    report's generated: line already uses."""
    return datetime.datetime.now().astimezone() \
        .isoformat(timespec="seconds")


def debug_dir():
    return os.path.join(home(), "debug")


def debug_log_path():
    return os.path.join(debug_dir(), "debug.log")


def load_debug_setting():
    """The persistent debug setting, read fresh from the raw
    config on every call - no caching anywhere, so a flip in
    one process is visible to the next process's very next
    call (CL 1.2's switch discipline: the switch is the
    setting, and the setting is read on every call). Per-key
    fall-back, the config file's standing philosophy: `debug`
    must be the boolean true to be on - anything else
    (missing, corrupt, a truthy string) reads as off; the
    since/source stamps must be non-empty strings to be
    believed. The keys live in config.json but are the debug
    op's own: `config set`'s whitelist stays untouched."""
    raw = _config_raw()
    since = raw.get("debug_since")
    source = raw.get("debug_source")
    return {"on": raw.get("debug") is True,
            "since": since if isinstance(since, str) and since
            else None,
            "source": source if isinstance(source, str) and source
            else None}


def debug_enabled():
    """Is the persistent debug setting on, right now? Reads
    config.json fresh on every call. Stage 3's trace will hook
    through this; status and the report already read through
    the same door."""
    return load_debug_setting()["on"]


def _save_debug_setting(on, since=None, source=None):
    """Write the debug keys into the raw config through the
    same atomic write as every setting, preserving the user's
    other keys. Turning off keeps the since/source stamps:
    they record the most recent flip-on, which is what their
    names say, and the off flip itself is witnessed in the
    debug log."""
    raw = _config_raw()
    raw["debug"] = bool(on)
    if on:
        raw["debug_since"] = since
        raw["debug_source"] = source
    atomic_write(config_path(), json.dumps(raw, indent=2) + "\n")


def _debug_log_warn(what, exc):
    """Speak a debug-log failure warning - once per process.
    Diagnostics fail open (see _append_debug_log): the first
    failure is worth one line on stderr; a process whose log
    is unwritable would otherwise repeat it on every record,
    which is noise exactly when things are already wrong."""
    global _DEBUG_LOG_WARNED
    if _DEBUG_LOG_WARNED:
        return
    _DEBUG_LOG_WARNED = True
    print(f"debug: warning - {what} ({exc}); the debug log "
          "is a witness, never a gate, and the work itself "
          "is unaffected", file=sys.stderr)


def _debug_rotations():
    """How many times the debug log has rotated - the count
    `debug status` speaks. The count lives in the log itself:
    each rotation leaves a marker line carrying the running
    total ("rotations": N), the newest marker is the first
    line of the fresh file a rotation leaves behind, and a
    marker in the older file still counts until that file is
    replaced. Read-only, and fail-open: a log that cannot be
    read counts as 0 here, because status must never fail
    over its witness. `debug clear` deletes both files, so
    the count starts over with the log."""
    count = 0
    for path in (debug_log_path(), debug_log_path() + ".1"):
        try:
            with open(path, "r", encoding="utf-8",
                      errors="replace") as f:
                for row in f:
                    try:
                        rec = json.loads(row)
                    except ValueError:
                        continue
                    if isinstance(rec, dict) \
                            and rec.get("event") == "rotated":
                        n = rec.get("rotations")
                        if isinstance(n, int) and n > count:
                            count = n
        except OSError:
            continue
    return count


def _rotate_debug_log():
    """Move debug.log aside to debug.log.1 - the one older
    file kept; a previous .1 is replaced - and open the
    fresh log with a rotation marker as its first line.
    Returns False when any part failed: if the move failed,
    the caller appends to the existing file anyway, because
    a witness over its cap is worth more than no witness."""
    path = debug_log_path()
    try:
        os.replace(path, path + ".1")
    except OSError as exc:
        _debug_log_warn(f"the debug log at {path} could not "
                        "be rotated", exc)
        return False
    marker = json.dumps({"at": _now_iso(), "event": "rotated",
                         "rotations": _debug_rotations() + 1}) \
        + "\n"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT
                     | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(marker)
    except OSError as exc:
        _debug_log_warn(f"the fresh debug log at {path} "
                        "could not be opened", exc)
        return False
    return True


def _append_debug_log(record):
    """Append one JSON record to <home>/debug/debug.log,
    rotating first when the record would take the file past
    its 1 MB cap. The folder is created mode 700, the file
    mode 600. Returns True when the record landed.

    DIAGNOSTICS FAIL OPEN - the stated opposite of the
    security guards, which fail closed. If the record cannot
    be written, warn ONCE per process on stderr and return
    False; the work the record witnesses has already taken
    effect (or is about to) and is never held hostage by its
    witness. Do not "fix" this to fail closed: a debug log
    that can break the engine is a debug system that makes
    things worse exactly when things are already wrong."""
    line = json.dumps(record) + "\n"
    try:
        os.makedirs(debug_dir(), mode=0o700, exist_ok=True)
        path = debug_log_path()
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        if size > 0 and size + len(line.encode("utf-8")) \
                > DEBUG_LOG_CAP:
            _rotate_debug_log()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT
                     | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(line)
        return True
    except OSError as exc:
        _debug_log_warn(f"a debug record was not written to "
                        f"{debug_log_path()}", exc)
        return False


def _record_debug_flip(flip, source):
    """Append one flip line to the debug log - the time, the
    flip ("on" / "off"), and its source - through the shared
    writer above, with its fail-open discipline: the setting
    itself (config.json) has already taken effect and is
    never held hostage by its witness."""
    return _append_debug_log({"at": _now_iso(), "flip": flip,
                              "source": source})


def _debug_state_line(setting):
    """The state, impossible to miss - the one wording that
    status, on, and off all speak."""
    if not setting["on"]:
        return "debug: off"
    since = setting["since"] or "an unknown time"
    source = setting["source"] or "unknown"
    return f"debug: on since {since} (turned on from: {source})"


def cmd_debug_on():
    """A deliberate terminal act: flip the one setting on and
    stamp when, and from where. Already on: say so plainly,
    change nothing (no new since, no new flip line)."""
    setting = load_debug_setting()
    if setting["on"]:
        print(_debug_state_line(setting)
              + " - already on, nothing changed")
        return 0
    _save_debug_setting(True, since=_now_iso(), source="terminal")
    _record_debug_flip("on", "terminal")
    print(_debug_state_line(load_debug_setting()))
    return 0


def cmd_debug_off():
    """The easiest direction: no questions, no confirmation.
    Already off: say so plainly."""
    if not debug_enabled():
        print("debug: off - already off, nothing changed")
        return 0
    _save_debug_setting(False)
    _record_debug_flip("off", "terminal")
    print("debug: off")
    return 0


def cmd_debug_status():
    """READ-ONLY: writes nothing, records nothing. Prints the
    state; names the station-mirror env var when this process
    carries it (status always names the active source); and,
    when a flip log exists, sizes it."""
    print(_debug_state_line(load_debug_setting()))
    if os.environ.get("NEXUSHELL_STATION_DEBUG"):
        print("station mirror env NEXUSHELL_STATION_DEBUG: set "
              "for this process only — not the persistent setting")
    path = debug_log_path()
    if os.path.isfile(path):
        try:
            lines = 0
            flips = 0
            with open(path, "r", encoding="utf-8",
                      errors="replace") as f:
                for row in f:
                    if not row.strip():
                        continue
                    lines += 1
                    try:
                        rec = json.loads(row)
                    except ValueError:
                        continue
                    if isinstance(rec, dict) and "flip" in rec:
                        flips += 1
            print(f"debug log: {path} "
                  f"({os.path.getsize(path)} bytes, "
                  f"{lines} lines: {flips} flips, "
                  f"{_debug_rotations()} rotations)")
        except OSError as exc:
            print(f"debug log: present but unreadable ({exc})")
    older = debug_log_path() + ".1"
    if os.path.isfile(older):
        print(f"debug log (older, kept by rotation): {older} "
              f"({os.path.getsize(older)} bytes)")
    return 0


def _trace_source():
    """Is this process's op invocation traced, and by which
    source? "flag" when the process was invoked with the
    one-shot --debug flag (the explicit, per-run cause wins
    when both are present), else "setting" when the
    persistent setting is on, read fresh at the run's start,
    else None. The `debug` op itself is never traced: its
    read-only members (report, status, tail) carry a
    writes-nothing guarantee that tracing would falsify, its
    flips are already witnessed by their own log lines, and
    clear deletes the very log a trace would land in."""
    if _PROCESS_OP is None or _PROCESS_OP == "debug":
        return None
    if _PROCESS_FLAG_DEBUG:
        return "flag"
    if debug_enabled():
        return "setting"
    return None


def _trace_run_start(args, source):
    """Witness a run's start: the op and the trace's source,
    then one entry per argument holding ONLY the argument's
    first 6 characters, its sha256 (of its UTF-8 bytes), and
    its length in characters - never the argument itself.
    The trace only observes: it writes to the debug log and
    nowhere else, and through the fail-open writer, so a run
    is never changed by being watched."""
    op = args[0]
    _append_debug_log({"at": _now_iso(), "event": "run-start",
                       "op": op, "source": source})
    for index, arg in enumerate(args[1:], 1):
        _append_debug_log(
            {"at": _now_iso(), "event": "arg", "op": op,
             "index": index, "prefix": arg[:6],
             "sha256": hashlib.sha256(
                 arg.encode("utf-8")).hexdigest(),
             "len": len(arg)})


def _trace_run_end(op, code):
    """Witness a run's end, with its exit code. A run that
    dies on an uncaught exception never reaches this: its
    run-start entry stands without an end, which is itself
    the record that the run did not finish."""
    _append_debug_log({"at": _now_iso(), "event": "run-end",
                       "op": op, "exit": code})


def _hint_allowed(exc_type):
    """Every gate of the failure hint, checked at the crash:
    the failure is unexpected (not an interrupt, not a
    deliberate exit); a person is at a terminal (stdin AND
    stderr both terminals - a terminal on only one side is
    not a person, the house rule); the op is not a debug op;
    debug is not already active for this process (a person
    already debugging does not need the pointer); and no
    capture session is recording (a hint printed there
    would land in the recorded data)."""
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        return False
    if _PROCESS_OP is None or _PROCESS_OP == "debug":
        return False
    if _PROCESS_FLAG_DEBUG:
        return False
    try:
        if not (sys.stdin.isatty() and sys.stderr.isatty()):
            return False
    except (AttributeError, ValueError, OSError):
        return False
    if os.environ.get("NEXUSHELL_CAPTURE_SESSION"):
        return False
    try:
        if debug_enabled():
            return False
    except Exception:
        return False
    return True


def _install_hint_hook():
    """Wrap sys.excepthook so an UNCAUGHT exception prints
    its original traceback (the default hook's work, kept
    first and untouched) and then, only when every gate in
    _hint_allowed holds, exactly one hint line on stderr
    pointing at `nexus debug report`. Reasoned refusals and
    verdicts never reach this hook - they return their exit
    codes - so their silence needs no filtering here. The
    exit code stays Python's own 1 and stdout is untouched.
    Installed only from the __main__ block below: importing
    this module (the station does) never installs it."""
    default_hook = sys.excepthook

    def _hint_hook(exc_type, exc, tb):
        default_hook(exc_type, exc, tb)
        try:
            if _hint_allowed(exc_type):
                print(DEBUG_HINT, file=sys.stderr)
        except Exception:
            pass

    sys.excepthook = _hint_hook


def cmd_debug_tail(rest):
    """READ-ONLY: print the last N lines of the debug log
    (the current file; the rotated older file is a separate
    file on disk and is not read here). No log yet is a
    plain answer, exit 0 - the log is born with the first
    flip or the first traced run, not before."""
    count = 200
    if rest:
        if len(rest) == 2 and rest[0] == "-n" \
                and rest[1].isdigit() and int(rest[1]) > 0:
            count = int(rest[1])
        else:
            print(__doc__)
            return 2
    path = debug_log_path()
    if not os.path.isfile(path):
        print("debug: no debug log yet")
        return 0
    with open(path, "r", encoding="utf-8",
              errors="replace") as f:
        rows = f.read().splitlines()
    for row in rows[-count:]:
        print(row)
    return 0


def cmd_debug_clear():
    """Delete the debug log and its rotated older file -
    the log is evidence, so deleting it is a person's act:
    it takes a terminal (piped answers are refused plainly)
    and it asks TWICE, the house Double-Ask, the second ask
    stating what is being agreed to. Any answer but the
    asked one aborts and deletes nothing. Clear does not
    recreate the log: the next flip or traced run starts it
    fresh, and the rotation count starts over with it."""
    if not sys.stdin.isatty():
        print("debug clear: refused - deleting the debug "
              "log takes a person at a terminal; piped "
              "answers are not accepted", file=sys.stderr)
        return 1
    paths = [p for p in (debug_log_path(),
                         debug_log_path() + ".1")
             if os.path.isfile(p)]
    if not paths:
        print("debug: no debug log to clear")
        return 0
    names = " and ".join(os.path.basename(p) for p in paths)
    total = sum(os.path.getsize(p) for p in paths)
    print(f"debug clear: the debug log is the debug "
          f"system's evidence - {names} ({total} bytes).")
    first = input("Delete the debug log? Type yes or no: ")
    if first.strip().lower() != "yes":
        print("debug clear: aborted - nothing deleted")
        return 0
    second = input('Type exactly "yes delete" to agree to '
                   "deleting the debug log files, or "
                   "anything else to keep them: ")
    if second.strip() != "yes delete":
        print("debug clear: aborted - nothing deleted")
        return 0
    for p in paths:
        os.remove(p)
    print(f"debug: cleared - {names} deleted; the next "
          "flip or traced run starts a fresh log")
    return 0


def cmd_debug(rest):
    if rest and rest[0] == "report" \
            and rest[1:] in ([], ["--full-paths"]):
        return cmd_debug_report(full_paths="--full-paths" in rest)
    if rest == ["on"]:
        return cmd_debug_on()
    if rest == ["off"]:
        return cmd_debug_off()
    if rest == ["status"]:
        return cmd_debug_status()
    if rest and rest[0] == "tail":
        return cmd_debug_tail(rest[1:])
    if rest == ["clear"]:
        return cmd_debug_clear()
    print(__doc__)
    return 2


def main(argv):
    """One invocation: peel a leading --debug (the one-shot
    flag - that single run is traced, the persistent setting
    untouched), record this process's op for the trace and
    the failure hint, witness the run in the debug log when
    tracing is active for it, and dispatch. A --debug
    anywhere but the front is an ordinary argument."""
    global _PROCESS_OP, _PROCESS_FLAG_DEBUG
    args = list(argv[1:])
    if args and args[0] == "--debug":
        _PROCESS_FLAG_DEBUG = True
        args = args[1:]
    if not args:
        print(__doc__)
        return 2
    _PROCESS_OP = args[0]
    source = _trace_source()
    if source is not None:
        _trace_run_start(args, source)
    code = _dispatch([argv[0]] + args)
    if source is not None:
        _trace_run_end(args[0], code)
    return code


def _dispatch(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    op, rest = argv[1], argv[2:]
    if op == "remember" and len(rest) in (2, 3, 4):
        return cmd_remember(rest[0], rest[1],
                            rest[2] if len(rest) >= 3 else None,
                            rest[3] if len(rest) == 4 else None)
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
    if op == "fish-sync" and len(rest) == 2 and rest[0] == "--print":
        return cmd_fish_sync(rest[1], print_only=True)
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
    if op == "memory-book" and rest and (
            (rest[0] == "list" and len(rest) == 1)
            or (rest[0] in ("new", "use", "delete") and len(rest) == 2)):
        return cmd_memory_book(rest)
    if op == "tag" and len(rest) == 2:
        return cmd_tag(rest[0], rest[1])
    if op == "knowledge" and (not rest
                              or (len(rest) == 2 and rest[0] == "--book")):
        return cmd_knowledge(rest)
    if op == "dataset" and len(rest) == 2:
        return cmd_dataset(rest[0], rest[1])
    if op == "distill" and len(rest) == 2:
        return cmd_distill(rest[0], rest[1])
    if op == "capture":
        return cmd_capture(rest)
    if op == "config":
        return cmd_config(rest)
    if op == "debug":
        return cmd_debug(rest)
    if op == "station":
        return cmd_station(rest)
    if op == "station-password":
        return cmd_station_password(rest)
    print(__doc__)
    return 2


if __name__ == "__main__":
    _install_hint_hook()
    sys.exit(main(sys.argv))

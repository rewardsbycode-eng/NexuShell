#!/usr/bin/env python3
"""NexuShell memory engine - v0 draft (MS, 2026-11-27).

Standard library only. Owns ONE plain file: the memory.
Default home: ~/.nexushell (override with $NEXUSHELL_HOME).
Memory file: memory.jsonl - first line is a version header,
then one JSON object per remembered command: {"cmd", "cwd", "ts"}.

Nothing leaves the machine. No telemetry. The file is the user's.

Commands:
  remember "<cmd>" "<cwd>"   append a command to the memory
  suggest [--one] "<prefix>" "<cwd>"   best matches, best first
  forget "<cmd>"             remove every entry with this exact text
  export "<path>"            write the whole memory to <path>
  import "<path>"            merge a memory file into this one
  fish-sync "<path>"         merge memory into a fish_history file
  book "<folder>"            print the folder's .nexushell-book commands
  stats                      counts: entries, folders, top commands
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
import shutil
import sys
import time
from collections import Counter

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


def cmd_remember(cmd_text, cwd):
    cmd_text = cmd_text.strip()
    if not cmd_text:
        return 0
    if is_locked():
        print("remember: refused - the memory is locked (nexus unlock first)",
              file=sys.stderr)
        return 1
    entries = load_entries()
    if entries and entries[-1].get("cmd") == cmd_text and entries[-1].get("cwd") == cwd:
        return 0  # consecutive duplicate: already the freshest memory
    entries.append({"cmd": cmd_text, "cwd": cwd, "ts": int(time.time())})
    write_all(entries)
    return 0


def rank(prefix, cwd, entries):
    """Matches start with the prefix. Rank: typed in this folder first,
    then most often used, then most recent."""
    stats = {}
    for e in entries:
        c = e["cmd"]
        if not c.startswith(prefix) or c == prefix:
            continue
        s = stats.setdefault(c, {"n": 0, "here": 0, "last": 0})
        s["n"] += 1
        if e.get("cwd") == cwd:
            s["here"] += 1
        s["last"] = max(s["last"], e.get("ts", 0))
    ordered = sorted(
        stats.items(),
        key=lambda kv: (kv[1]["here"] > 0, kv[1]["n"], kv[1]["last"]),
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


def cmd_suggest(args):
    one = "--one" in args
    args = [a for a in args if a != "--one"]
    prefix = args[0] if args else ""
    cwd = args[1] if len(args) > 1 else os.getcwd()
    entries = load_entries()
    matches = rank(prefix, cwd, entries)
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


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    op, rest = argv[1], argv[2:]
    if op == "remember" and len(rest) == 2:
        return cmd_remember(rest[0], rest[1])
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

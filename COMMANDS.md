# NexuShell — Command Reference

*A product of MathSphere Nexus*

Every command NexuShell has, as the code defines it. Engine commands are
typed through the `nexus` function that both shell faces install:

```
nexus <command> …
```

`nexus` is a thin wrapper — it runs the engine directly:

```
python3 ~/.nexushell/nexushell.py <command> …
```

The NexuShell home is `~/.nexushell` unless you set `NEXUSHELL_HOME` to
somewhere else. Wrong command names and wrong argument counts print the
engine's usage text and exit with code 2.

---

## The guided setup — `NexuShell_Guide.sh`

Not a `nexus` command: a bash script at the repository root, and the
front door for a new user.

```
bash NexuShell_Guide.sh
```

It explains the whole process in plain words before touching
anything, then works through seven steps: checks (Python 3, an
existing NexuShell home, fish); NexuShell's own files — the six
program files copied into the NexuShell home, then the bash face's
`nexus_on`; the fish face; a both-shells step that says which
shell the guide was launched from, states each face's state, and
teaches that the memory and the wizard travel between the shells;
the starter environment; a tour step that only teaches — the
Arbiter, project books, `nexus form`, and the memory commands —
and changes nothing; and a finale that prints the environment
list (`venvls`), the per-shell learning counts from `nexus smart`,
and the activation card — every feature, with its state in this run.

The fish step is the only one that can change the machine beyond
NexuShell's own folder, and it follows the Double-Ask. If fish is
installed, the guide switches the fish face on. If it is not, the
guide explains what fish adds — suggestions as you type — and asks
a plain yes/no:

```
Do you want to install fish now? Type yes or no:
```

Only after a yes does it state exactly what will be agreed to —
the package-manager command for the detected manager (apt, dnf,
pacman, or brew), and that it runs with administrator rights,
brew excepted — and require the literal answer:

```
Type exactly "yes install" to agree, or anything else to skip:
```

Any other answer skips fish gracefully and prints the one line to
do it later; setup continues either way. The starter environment
is created with the wizard's own `venv NexuShell`, and the guide
finishes standing in it. The guide is re-runnable: later runs
refresh the program files, skip what is done, and offer only what
is missing — fish declined last time is asked about again.
`install.sh` remains the quiet, non-interactive path: it copies the six files, activates the bash face, and then handles fish without questions — the fish face is switched on when fish is installed; when it is not, install.sh says so plainly and prints the one command that would install fish (it never installs anything itself).

---

## The engine commands

### `nexus remember "<command>" "<folder>" ["<shell>"] ["<exit>"]`

Remembers one command, with the folder it was run in and the current time.
This is the command the shell faces call for you after every command you
run; you rarely type it yourself.

```
nexus remember "git status" "$PWD"
```

- The optional third argument names the shell the command ran in —
  `bash` or `fish`. The faces pass it for you. It is recorded as the
  entry's `shell` field, and it is the Smart Mechanism's learning:
  `suggest` ranks with it and `nexus smart` reads it back. A value
  that is not exactly `bash` or `fish` stores the entry untagged —
  no tag is ever invented — and callers that pass only two arguments
  keep working unchanged, storing untagged entries.
- The optional fourth argument is the command's **exit code**. Both
  faces capture it at the same moment they capture the command
  (bash reads `$?` before anything else runs; fish reads `$status`
  at the top of its postexec handler) and pass it for you. It is
  recorded as the entry's `exit` field only when it parses as an
  integer; anything else stores no field. `nexus dataset` reads it
  back as each command's worked/failed counts. Entries written
  before it existed carry no field and load untouched.
- The command text is stripped of leading and trailing space. Empty text
  stores nothing and exits 0.
- If the last entry in the memory is already this exact command in this
  exact folder and shell, nothing is stored again (no consecutive
  duplicates).
- **While the memory is locked, `remember` refuses:** it prints
  `remember: refused - the memory is locked (nexus unlock first)` to
  stderr and exits 1.

### `nexus suggest [--one | --limit N] [--shell "<shell>"] "<prefix>" "<folder>"`

Prints the best matches from memory — commands that start with the prefix
(the prefix itself is not a match). Best first, up to 5, just the top
one with `--one`, or up to N (1–500) with `--limit N`. Ranking — fixed, in this order, with no weights or
scores: commands typed in the folder you give first, then commands
learned in the shell you are asking from, then most often used, then
most recent. The folder argument is optional; without it, the current
folder is used. No match prints nothing and still exits 0.

```
$ nexus suggest "git st" "$PWD"
git status
```

The asking shell is determined, never inferred: a `--shell` argument
wins, then the `NEXUSHELL_SHELL` environment variable, which each face
sets to its own shell (`bash` in the bash face, `fish` in the fish
face). Only `bash` and `fish` are recognized; with no shell known, the
shell key counts nothing and the order is the original one — folder,
frequency, recency.

The bash face's Alt+g key uses `suggest --one` on the line you are typing.

**The index.** `suggest` reads the counts it ranks by from an index of
the active memory book, `$NEXUSHELL_HOME/cache/<book>.index`, not from
the whole memory. The index records how far into the memory file it
has read and a checksum of those bytes; each `suggest` parses only what
was appended since. A file replaced by a rewrite, a shorter file, or an
edit anywhere in what was read rebuilds the index from scratch. Its
order is exactly the order described above. It is a cache: deleting it
is always safe.

**Project books.** If the folder you give carries a `.nexushell-book`
file (one command per line; blank lines and lines starting with `#`
are ignored), its commands join the pool for that folder: they count
as folder-local, they keep their book order among themselves — after
the commands remembered in that folder — and a command that is both
remembered and in the book is printed once. With no book file,
suggestions are exactly as described above.

### `nexus book "<folder>"`

Prints the commands in the folder's `.nexushell-book`, one per line,
in book order. With no book there — or a book with no commands in
it — it prints the plain line and still exits 0.

```
$ nexus book ~/project
make deploy
make test
```

```
$ nexus book ~/elsewhere
book: no book in /home/you/elsewhere
```

Books belong to projects, not to the memory: `export`, `import`, and
`stats` do not read or write them, and the engine never changes a
book file.

### `nexus forget "<exact command>"`

Removes **every** entry whose command text matches exactly, and says how
many it forgot.

```
$ nexus forget "git stash list"
forgot 2 entr(ies)
```

**On the `main` memory book, `forget` refuses** (exit 1): `main` is
blacklisted from changes — see *Memory books* below. Switch to a
memory book of your own first.

### `nexus export "<path>"`

Writes the whole memory — version header and all entries — to the path
you give, and reports the count and the memory book it read. Relative
paths (no folder part) work. Export is a read, so it works on `main`
too.

```
$ nexus export ~/nexushell-backup.jsonl
exported 42 entries to /home/you/nexushell-backup.jsonl (memory book "main")
```

### `nexus import "<path>"`

Merges a memory file (for example, an export from another machine) into
the active memory book. An entry is added only if its command, folder, and timestamp
together are not already present. The merged memory is kept in time
order.

```
$ nexus import ~/nexushell-backup.jsonl
imported 5 new entries (47 total) into memory book "coders"
```

**On the `main` memory book, `import` refuses** (exit 1) — importing
would overwrite the baseline. Switch to a memory book of your own
first.

### `nexus stats`

Shows how much your shell remembers: the number of entries, the number of
different folders they were typed in, and the five most-used commands.

```
$ nexus stats
entries: 47
folders: 6
  12x  git status
  9x  ls -la
```

### `nexus smart`

Shows the learning — what the memory holds, as data. Entry counts
per shell (`bash`, `fish`, and `untagged` — entries written before
the shell tag existed, or by a caller that named no shell), the top
five commands per shell with their usage counts, and the top five
folders. Ties break by name, so the same memory prints the same
readout on every machine. Nothing here is advice: it is the record
the suggestions are made of, printed so you can see exactly what
they rest on.

```
$ nexus smart
entries: 47
shells:
  bash: 30
  fish: 12
  untagged: 5
top commands (bash):
  12x  git status
  9x  ls -la
top commands (fish):
  4x  git status
top commands (untagged):
  2x  make test
top folders:
  20x  /home/you/project
```

A shell with no entries prints its count and no top list; the
untagged top list appears only when untagged entries exist.

## Memory books — one memory per project

The memory you have been reading about is a **memory book**. The
original file, `~/.nexushell/memory.jsonl`, is the book named
**`main`**, and you can keep a separate book per project in
`~/.nexushell/books/<name>.jsonl`. Every memory command — `remember`,
`suggest`, `forget`, `stats`, `smart`, `export`, `import`,
`fish-sync`, and the Arbiter's `seal` / `verify` / `lock` / `unlock` /
`rollback` / `audit` — works on the **active** book. The active book
is named in `~/.nexushell/active-book`; with no such file it is
`main`. A corrupt active-book file (unreadable, an invalid name, a
book that does not exist) falls back to `main` with a printed notice
— never a crash. Switching is always your own act: no folder, and
nothing else, ever switches your book for you (the station offers a
one-click switch; the terminal stays silent on `cd`).

Book names are plain: letters, digits, dash, underscore, 1–41
characters, starting with a letter or digit. `main` is reserved.

**`main` is protected — blacklisted from changes.** It is
NexuShell's own learning memory, the baseline its suggestions learn
from, so the change operations refuse on it, plainly, with the
reason printed (exit 1): `forget`, `tag`, `import`, and
`memory-book delete`. The system still appends to it as you work —
that recording *is* the learning — reads (`export`, `dataset`,
`stats`, `knowledge`, …) work normally, and the Arbiter still
guards it. **Every other book is fully yours:** add it, name it,
save to it, export it, import into it, delete it.

A memory book is **not** a project book: a folder's `.nexushell-book`
(see `nexus book`) is that project's suggestion file. The two are
always named in full, never bare "book".

### `nexus memory-book list`

Lists every memory book with its entry count and marks the active
one.

```
$ nexus memory-book list
  main: 128 entries
  coders: 12 entries (active)
```

### `nexus memory-book new "<name>"`

Creates an empty memory book. Refuses (exit 1) a name that is
invalid, the reserved name `main`, or a book that already exists.

### `nexus memory-book use "<name>"`

Makes a book the active one and prints the switch with both books'
counts. Refuses a book that does not exist. `use main` returns to
the original memory.

```
$ nexus memory-book use coders
active memory book: "main" (128 entries) -> "coders" (12 entries)
```

### `nexus memory-book delete "<name>"`

Deletes one of your own books and prints what was deleted, with its
entry count (its Arbiter data, if it ever sealed, is deleted with
it). Refuses (exit 1): `main` — always; a book that does not exist;
and the **active** book — switch to another book first, so a shell
is never left pointing at a book that is gone.

### Labels — the fixed table

Every command carries a label, computed when read from a **fixed
table** on the command's first token (its basename, so
`/usr/bin/git` is git). First match in this order wins:

| Label | First tokens |
|---|---|
| `git` | git |
| `python` | python, python3 |
| `packages` | pip, pip3, apt, apt-get, npm, yarn, pnpm, brew, dnf, pacman |
| `network` | ssh, scp, sftp, curl, wget, rsync, tailscale, ping, dig, nslookup, nc |
| `build-test` | pytest, make, cargo, go, gcc, g++, clang, node, mvn, gradle |
| `data` | sqlite3, jq, awk, sed, grep, egrep, fgrep, sort, uniq, cut, wc |
| `files` | ls, cd, mv, cp, rm, mkdir, rmdir, touch, cat, less, more, head, tail, find, file, stat, tree, pwd, pushd, popd |
| `system` | systemctl, service, ps, kill, killall, pkill, top, htop, df, du, mount, umount, chmod, chown, sudo, uname, free, uptime, whoami, id, hostname |

A token in no row is `other`, full stop — the table never guesses,
exactly like `nexus form`'s. Auto-labels are never written into the
file, so a future table improvement re-organizes old memories for
free. Your own label outranks the table:

### `nexus tag "<exact command>" "<label>"`

Stores your label on **every** entry in the active book whose
command text matches exactly, and says how many it tagged. The
rewrite of the book file is atomic. A stored label beats the table
everywhere labels are read (`knowledge`, `dataset`), and it
**sticks within its book**: later remembers of the same command in
that book carry the label too, so a tagged command reads under one
label everywhere in the book. The label must
be a plain name (the book-name rule: letters, digits, dash,
underscore). **On `main`, `tag` refuses** (exit 1) — `main` is
blacklisted from changes.

```
$ nexus tag "git status" "vcs"
tagged 2 entr(ies) as "vcs" in memory book "coders"
```

### `nexus knowledge [--book "<name>"]`

The distilled read of a memory book (the active one, or the one
named by `--book`, which is read without switching). Sections per
project folder — entry count, first and last used, top three labels
and top three commands — then a **Known procedures** section:
commands run **3 or more times** in a project, with their counts.
Ordering is deterministic everywhere: count down, then name. The
command is read-only.

```
$ nexus knowledge
knowledge: memory book "coders" (12 entries)
/home/you/coders
  entries: 12
  first used: 2026-11-28 09:14
  last used: 2026-11-30 08:15
  top labels:
    6x  python
    4x  build-test
  top commands:
    5x  pytest -q
    3x  git status
Known procedures (3+ runs in a project):
  5x  pytest -q  (/home/you/coders)
  3x  git status  (/home/you/coders)
```

### `nexus dataset "<folder-or-book>" "<path>"`

Writes one project out as **training-ready JSONL**. The first
argument names the scope: an existing memory book (all its
entries), or an absolute folder path (that folder's entries in the
active book). The file's first line is a meta object
(`{"meta": true, "source": …, "entries": N, "note": …}` — the note
states the limit: commands are raw material; intent pairing is the
trainer's next step). Then one line per **distinct** command in
scope:

```
{"cmd": "pytest -q", "project": "/home/you/coders", "label": "build-test", "shells": ["bash"], "count": 5, "ok": 4, "failed": 1}
```

`label` is the stored label when you tagged one, else the table's;
`shells` is the sorted list of shells the command was learned in;
`count` keeps the frequency — how often a thing runs *is* the
signal; `ok` / `failed` count the entries whose recorded exit code
was zero / nonzero (entries with no exit field count in neither).

**The scrub is mandatory.** Before anything is written, secrets
are replaced with `REDACTED` by a fixed pattern table: `Bearer`
tokens; the values of `--password`, `--passwd`, `--token`,
`--api-key`, `--secret` flags; `KEY=` / `SECRET=` / `PASSWORD=` /
`PASSWD=` / `TOKEN=` assignments; and any standalone token of 32+
word characters. The command prints how many of the written lines
were scrubbed. If the scrubber itself fails, nothing is written
(exit 1). The stored memory is **not** altered — scrubbing happens
only on the way out. And a dataset is never overwritten: if the
path already exists, the command refuses (exit 1).

### `nexus distill "<folder>" "<path>"`

Writes a folder's **known procedures** (the same 3+ threshold
`knowledge` uses) out as a **project book candidate** at the path
you choose. The folder is an absolute path; its entries are read
from the **active** memory book. Procedures are ordered count
down, then name. The file is written in the project book's own
format — one command per line — with a `#` header (the lines the
book reader ignores) marking it machine-distilled and naming the
source memory book, the folder, and the date, so the shipped book
machinery reads it unchanged:

```
$ nexus distill "/home/you/coders" "/home/you/coders-book.txt"
distill: wrote 2 known procedure(s) from memory book "coders" to /home/you/coders-book.txt
  5x  pytest -q
  3x  git status
distill: commands are written verbatim, exactly as remembered - no scrub is applied
distill: this is a candidate - placing it as the project's .nexushell-book is your move
```

```
# machine-distilled by nexus distill - a candidate, not hand-written
# source: memory book "coders"
# folder: /home/you/coders
# distilled: 2026-11-30
pytest -q
git status
```

Unlike `dataset`, distill does **not** scrub: it writes your own
commands to your own chosen path on your own machine, like a book
export, and prints that notice. Refusals, all plain (exit 1): the
folder has no entries in the active book; the folder has entries
but no known procedures (the message states the threshold); the
path already exists (a distilled book is never overwritten); the
path's parent folder does not exist. Placing the candidate as a
project's real `.nexushell-book` is your move — the engine writes
only where you point it.

### `nexus capture on "<name>"` / `nexus capture off` / `nexus capture status`

**Training capture** — the one place output is recorded, and only
at your will. `nexus capture on "<name>"` begins a named dataset:
the engine records the state (`capture.json` in the NexuShell
home), creates the empty dataset `datasets/<name>.jsonl`, and
prints its limits (below). The **face** then runs your shell
inside a recorded session (the `script` program) with the face
loaded and a marker planted at every prompt; the prompt reads
`NXCAP>` while capture is on. Every command in the session is
saved **with its output and its exit code**. `nexus capture off`
typed inside the session ends it; leaving the session with a
plain `exit` ends it the same way. Either ending has the engine
parse the raw session (kept at `capture/<name>.raw`) into the
dataset, print the summary — entries, bytes, how many capped,
how many flagged — and clear the state. `nexus capture status`
says plainly whether capture is on, its dataset's name, when it
started, and how many entries are captured so far.

Each dataset entry is one JSON object:

```
{"cmd": "pytest -q", "cwd": "/home/you/coders", "ts": 1796058652, "seq": 1, "exit": 1, "output": "1 failed", "clean": true, "capped": false, "shell": "bash"}
```

`ts` is the session's start and `seq` the command's position in
it — a typescript does not carry per-command wall times, and
none is invented. `cwd` is the folder the command was typed in.

**The limits, exactly as the feature prints them when capture
begins:**

```
capture: ON - dataset "<name>" (<home>/datasets/<name>.jsonl)
capture: outputs are being saved with each command - that is the point of capture, and its risk: secrets an output shows land in the dataset. Scrub before you share it (the dataset export scrubs; a captured dataset is raw).
capture: output cap: 64 KB per entry (capture_cap_kb in config.json); longer outputs are cut and marked capped
capture: full-screen programs (vim, top, htop, less) do not capture cleanly; they are flagged, never saved as screen garbage
capture: the prompt reads NXCAP> while capture is on; stop with `nexus capture off` (or exit this shell)
```

(The cap line prints your configured `capture_cap_kb`.) A
full-screen segment is stored with `"clean": false` and its
output replaced by `[full-screen program - output not cleanly
captured]`; a cut output is stored `"capped": true` and ends
with a visible `[output capped at …]` line. A captured dataset
is **raw** — unlike `nexus dataset`, no scrub is applied — so
scrub before sharing anything captured. The plain memory is
untouched by capture: commands inside a session are remembered
exactly as usual, without outputs. Capture never turns itself
on, and a dataset is never overwritten.

Refusals, all plain (exit 1): `off` with no capture on; `on`
while a capture is already on (the message names it); a name
that is not a valid dataset name (the memory-book name rule);
a name whose dataset — or raw session file — already exists.
Starting a capture inside a capture session also refuses. If
the `script` program is not on the machine, the face says so
and capture is undone, nothing recorded. The station can start
a capture only by opening a NEW terminal for it (see
`nexus station`); starting one in a terminal that is already
open remains impossible, and the page says so.

### `nexus config` / `nexus config get "<key>"` / `nexus config set "<key>" "<value>"`

The settings live in **one plain file**, `config.json` in the
NexuShell home, read by the terminal and the station alike — one
file, both faces, no drift. It is hand-editable JSON and easy to
back up. Every value is validated as it loads: an invalid or
missing value **falls back to its default and the tool still
starts** — a bad edit never breaks startup. Every write is
**atomic** (a temp file, then a rename), so a crash never leaves a
half-written config.

```
$ nexus config
config: /home/you/.nexushell/config.json
  capture_cap_kb: 64
  station_port: 8765
  station_password_hash: (not set)
```

The v1 keys: `capture_cap_kb` (the training capture's per-entry
output cap, default **64**), `station_port` (default **8765**), and
`station_password_hash` (the station's optional dashboard lock).
`config set` writes `capture_cap_kb` and `station_port` only, and
validates them as positive integers (a port: 1–65535); any other
key is refused plainly (exit 1) — the password hash is set by the
station's own command, not here. `config get "<key>"` prints one
value; an unknown key is refused (exit 1). One more key lives in
this file without being a `config set` key: `station_shell`,
the station's chosen shell for new terminals, written by the
station's own shell chooser through the same atomic machinery.
The debug switch's keys (`debug`, `debug_since`,
`debug_source`) live here the same way — written by the debug
op itself, below, never through `config set`.

### `nexus debug report [--full-paths]`

The **doctor report** — the first piece of NexuShell's built-in
debug system, and the one command to run when something is
wrong. It prints the state of the whole suite in a fixed order,
so two reports can be diffed line by line: the engine and the
suite files beside it (each with its byte size and sha256), the
NexuShell home and how it was chosen, the effective config, the
active memory book and its entry count, the seal's state, the
capture state, the shells on hand, the last circuit record, and
what debug state this process can see.

```
$ nexus debug report
NexuShell debug report (format 1)
paths: shortened (~)
generated: 2026-12-01T19:52:00-08:00
...
config: station_password: not set
...
report sha256: <sha256 of every byte printed before this line>
```

- **Read-only, completely.** The report writes nothing, creates
  nothing, and appends nothing — not even an Arbiter audit line.
  Running it changes no state, so it is safe to run at any time,
  including from a system you are trying not to disturb.
- **It works when things are broken.** No config, a missing or
  damaged home, a corrupt seal — the report still prints and
  exits 0. A section it cannot read says `unavailable: <reason>`
  and the report carries on. (Diagnostics fail open, on purpose:
  the report exists for exactly the moments when the rest is
  already failing. The security guards are the opposite — they
  fail closed.)
- **Paths are shortened by default:** your home directory is
  printed as `~`, and the second line says so
  (`paths: shortened (~)`), so a report is safe to paste and
  diffs cleanly against a report from another machine.
  `--full-paths` prints absolute paths instead, and the second
  line says `paths: full`.
- **The station password is reported only as `set` or
  `not set`** — the stored hash never appears in the report.
- **The seal is reported as `none`, `match`, `changed`, or
  `tampered`** — the same comparison `nexus verify` makes, read
  without writing verify's audit line.
- **The last line is the report's own hash:** the sha256 of
  every byte printed before it, so a shared report can be
  checked for completeness — nothing silently dropped on the
  way.

The rest of the debug system — the switch, the one-shot
flag, the trace, and the hint — is described in the sections
that follow.

### `nexus debug on` / `nexus debug off` / `nexus debug status`

The **switch** — the debug system's one persistent setting.
It lives in `config.json` in the NexuShell home (the keys
`debug`, `debug_since`, `debug_source`), is managed by the
debug op itself, and is read fresh on every call, so a flip
takes effect on the very next step — there is no restart and
no stale state. It is one setting with many readers, never a
second state that can disagree with the first.

- **`nexus debug on`** turns it on. Turning it on is a
  deliberate act by a person at a terminal — nothing else
  turns it on. It stamps when it was turned on and from
  where, and prints the state. Running it while already on
  says so plainly and changes nothing.
- **`nexus debug off`** turns it off — the easiest
  direction. It asks no questions and needs no confirmation.
- **`nexus debug status`** is read-only: it writes nothing
  and records nothing. It prints the state so it cannot be
  missed — `debug: off`, or `debug: on since <time> (turned
  on from: terminal)` — and names any other active source:
  if the station mirror's environment variable is set for
  the process asking, status says so, and says it is that
  process only, not the persistent setting. When a debug
  log exists, status adds its size, how many lines and
  flips it holds, and how many times it has rotated.

Every flip is recorded from day one in an append-only log at
`<home>/debug/debug.log` (the `debug` folder is mode 700,
the file mode 600): one line per flip, carrying the time,
the flip, and its source — so a log shows its own start and
end. The same log also carries the trace (next section).
And the log can never break the engine: if a record cannot
be written, the engine warns once on stderr and the work
still takes effect — the setting is the config write; the
log is its witness. (Diagnostics fail open, on purpose;
the security guards are the opposite.)

### `nexus --debug <command>` — and the trace

The **one-shot flag**: put `--debug` in front of any
command and that single run is traced, whatever the
persistent setting says. The setting is not touched —
`config.json` is byte-identical after a flagged run (unless
the command is itself a flip) — and when the run is over,
nothing stays on. A `--debug` anywhere but the front is an
ordinary argument, and `nexus --debug` with nothing after
it prints the usage text and exits 2.

While debug is active for a run — by the flag, or by the
persistent setting — the run is witnessed in the debug log:

- a **run-start** line: the time, the operation, and the
  trace's source (`flag` or `setting`);
- one line **per argument**, holding only the argument's
  first 6 characters, its sha256, and its length — **never
  the argument itself**, so the log is safe to share;
- a **run-end** line with the exit code. A run that dies on
  an unexpected failure leaves a start with no end, which
  is itself the record that it did not finish.

The trace only observes: a command's output and exit code
are byte-identical with the trace on or off. The `debug`
commands themselves are never traced — the report, status,
and tail carry a writes-nothing guarantee, the flips are
already witnessed by their own lines, and clear deletes
the very log a trace would land in.

**Rotation.** When a record would take the log past 1 MB,
the log is first moved aside to `debug.log.1` — one older
file is kept, no more — and the fresh log opens with a
rotation marker line carrying the running rotation count,
which `nexus debug status` also reports. If a rotation or
a write fails, the engine warns once and carries on: the
log is a witness, never a gate.

The **station** follows the same setting: its terminal
mirror reads the setting fresh for every answer, so a flip
starts or stops the mirror with the next operation, no
restart. Its page shows the debug state, and while the
setting is on it offers an Off button — the flip is
recorded with source `station`. The page can never turn
debug on: no control for it exists there, and a forged
request asking for it is refused.

### `nexus debug tail [-n <count>]`

Print the last lines of the debug log (the current file),
200 by default. Read-only. When no log exists yet — no
flip, no traced run — it answers `debug: no debug log yet`
and exits 0.

### `nexus debug clear`

Delete the debug log and its rotated older file. The log
is evidence, so deleting it is a person's act: clear
**asks twice** (the house Double-Ask — the second ask
states what is being agreed to, and any other answer
aborts and deletes nothing), and it **takes a terminal**:
piped answers are refused plainly. Clear does not recreate
the log; the next flip or traced run starts it fresh, and
the rotation count starts over with it.

### The failure hint

When a command fails **unexpectedly** — an error the
engine did not foresee, not a refusal or a verdict it
answered on purpose — and a person is sitting at a
terminal, the engine prints the failure's traceback and
then **one line** pointing at `nexus debug report`, so the
report exists in the story of every real failure. The hint
stays silent through pipes and scripts, inside a capture
session, for the debug commands themselves, while debug is
already on, and on Ctrl-C. Exit codes and ordinary output
never change because of it.

### `nexus station`

Starts the **Configuration Station**: a local web page for the
same engine the terminal drives — one engine, two faces. The
server (`nexushell-station.py`, standard library only) binds
**127.0.0.1 only**, on the `station_port` from config.json, and
runs in the foreground; **Ctrl-C stops it**. It prints its
address with a **one-time launch token** in it:

```
$ nexus station
station: starting the Configuration Station (Ctrl-C in this terminal stops it)
NexuShell Configuration Station: http://127.0.0.1:8765/?token=<one-time token>
```

Open that exact address: the first visit trades the token for an
HttpOnly session cookie and lands on the clean address. Without
the token or the cookie, every endpoint answers **403** with a
plain explanation. The token lives only in the server process
and dies when the station stops. Nothing external is contacted;
there is no telemetry; the page fetches nothing from anywhere.

Every button runs the **same engine operation** as its terminal
command, and every result panel shows **(a) the exact command it
ran and (b) its real output and exit code** — the station hides
nothing behind its buttons. Sections: **Memory** (stats, the
active memory book, one-click book switching, book creation, the
knowledge view), **Training capture** (status, finalize, and a
button that opens a NEW terminal with capture already on under
a name you give — capture still cannot be started in a
terminal that is already open),
**Datasets** (each dataset with its count, size, and path,
scrub-export of a book or folder into the datasets folder, and
per-dataset Archive / Restore / Delete: archiving moves the
file into `datasets/archive/` — out of the active list, still
listed on the page in its own archived view, and Restore
brings it back byte for byte; delete is permanent and asks
twice, so you type the dataset's exact name into its confirm
field first. A capture that is still running is not a dataset
yet — its target can be neither archived nor deleted),
**Arbiter** (seal / verify / lock / unlock / rollback / audit —
acting on the active book, as the page says), **Environments**,
**Configuration** (the effective config; set `capture_cap_kb` /
`station_port` through the engine, so validation is shared), and
**Help** (the engine's full help text).

**Environments — the honest split.** The station *manages*
environments: it lists the directories under `~/.virtualenvs`,
creates one (`python3 -m venv`, the venv wizard's own effect),
and removes one — removal is destructive, so the page **asks
twice**: you must type the environment's exact name into a
confirm field before the removal is accepted. The station does
**not** activate: activation changes a shell's own process, and
a page cannot reach into an open shell. The page states this
split itself, shows the exact wizard command `venv "<name>"`
with a copy button, and offers **Open terminal** buttons — a new
terminal the station launches (when it finds ptyxis,
gnome-terminal, kgx, konsole, xfce4-terminal, or xterm),
optionally with an
environment already activated, which it may do because it
starts that process. When no emulator is found, the page says
so plainly as a result, not an error.

**Which shell a new terminal opens with** is also yours to
choose: the station reads the shells listed in `/etc/shells`
that really exist on the machine and displays them, each
labelled honestly — **bash** and **fish** carry the NexuShell
face (a terminal opened with one gets the face, the chosen
environment, and capture), and any other shell is a **plain
launch only: no NexuShell face**, so no environment activation
and no capture apply to it, and the station refuses those
launches for such a shell rather than pretend. Your choice is
stored as `station_shell` in config.json (written through the
engine's config machinery) and shown on the page; with no
choice stored, new terminals open with bash when it is
detected, else the first detected shell.

**What the station cannot do** (stated on the page itself): it
cannot start training capture in a terminal that is **already
open** — a recorded session needs a shell of its own. What it
can do is open a NEW terminal with capture already on: name a
dataset in the Training capture section and the launched
shell's face starts the recorded session there, exactly as if
you had typed `nexus capture on "<name>"` in it (the station
pre-checks the name with the engine's own rules and refuses
plainly — invalid name, a capture already on, an existing
dataset — before anything is launched). The station also shows
capture's status and can finalize it. It cannot activate an
environment in an already-open terminal; it cannot set or clear
its own password (below); and the main memory book's
protections are the engine's and apply here exactly as in the
terminal. Three engine ops are refused through the station's
run channel, plainly: `station` (no nesting a server),
`station-password` (it needs a real terminal), and `circuit`
(the terminal's own heavyweight self-check).

### `nexus station-password` / `nexus station-password --clear`

Sets the station's optional **password lock**. It asks twice via
getpass (no echo in a real terminal); the two entries must match
and be at least 8 characters, or it refuses and stores nothing.
Only a **salted hash** is stored in config.json —
`pbkdf2-sha256$<iterations>$<salt>$<hash>`, 260,000 iterations —
never the password itself. With a hash set, the station's page
opens on a lock screen and no action runs until the password is
entered; a wrong password is refused with no hint about which
part failed. `--clear` removes the lock. `nexus config set`
refuses this key: the password is set here, in the terminal, or
nowhere.

### `nexus form "<line>" fish|bash`

Prints the line's form in the other shell: `nexus form "<line>" fish`
reads the line as bash and prints its fish form; `nexus form "<line>"
bash` reads it as fish and prints its bash form. Only five fixed
forms exist — the whole table:

| Bash | Fish |
|---|---|
| `VAR=value` | `set VAR value` |
| `export VAR=value` | `set -gx VAR value` |
| `A && B` | `A; and B` |
| `A \|\| B` | `A; or B` |
| `. path` | `source path` |

```
$ nexus form "make test && echo ok" fish
make test; and echo ok
$ nexus form "FOO=bar" fish
set FOO bar
```

The rules are exact, and they do not compose — one rule per line:

- A value is one literal token, carried exactly as written (the
  empty value is written `""` on the fish side: `FOO=` ↔
  `set FOO ""`). A value with whitespace, a quote, or a `$`
  reference is outside the table — in fish a multi-token value is
  a list, and a `$` reference expands differently in each shell.
- An assignment or `set` inside an `&&` / `||` line is outside the
  table: `FOO=bar && make` has no form here.
- Anything else — a pipe, quotes, a substitution, more than one
  `&&`/`||`, more than one statement, or a line no rule matches,
  including a plain command like `make test` — is refused:

```
$ nexus form "ls | grep foo" fish
form: no deterministic form known for this line
```

The refusal prints and the command exits 1. A refusal is a correct
answer; a guess is not. The table grows only by a ruling adding a
row, never by the mechanism inventing one.

### `nexus fish-sync "<path to fish_history>"`

Merges the memory into a fish history file, so fish's own suggestions can
offer what NexuShell remembers. The fish face runs this for you when it
loads; you rarely type it yourself. It syncs the **active memory book**
and its summary line says which book it synced. It is **append-only**: entries already
in the file are never deleted, edited, or reordered, and a memory entry is
added only if that command with that timestamp is not already there. A
command remembered *from fish* is skipped when fish's history already
holds it: fish recorded it itself, stamped when it began, while the
memory stamps it when it ended — re-adding it would duplicate it. New
entries are appended oldest first. Commands are escaped the way fish
writes them (a backslash is doubled; a newline becomes `\n`). The file —
and its folders — are created if they do not exist.

```
$ nexus fish-sync ~/.local/share/fish/fish_history
fish-sync: added 3 entries (128 total) from memory book "main"
```

A second run right after adds 0. A command fish's history already holds,
stamped at or after the memory entry's own time, is not added again.

`nexus fish-sync --print "<path>"` writes nothing: it prints the commands
that are missing, each ended by a NUL byte. The fish face uses it on
fish 4.2 and later to add them to a running fish with `history append`.

### `nexus seal`

Snapshots the memory under the Arbiter's seal: the snapshot is written to
`~/.nexushell/arbiter/sealed-memory.jsonl`, and its record — the
snapshot's SHA-256 hash, the entry count, and the time — to
`~/.nexushell/arbiter/seal.json`. Sealing again replaces the old seal
with the current state. The Arbiter guards the **active memory
book**: `arbiter/` is the `main` book's store, where it has always
lived; a named book's store is `arbiter/<book>/`, so books never
share a seal, a lock, or an audit log, and the seal record's book
is the one that was active when it sealed.

```
$ nexus seal
sealed 47 entries (sha256 9f2c41ab07e3…)
```

**While the memory is locked, `seal` refuses** (exit 1) and the refusal
is written to the audit log.

### `nexus verify`

Compares the memory against the seal, entry by entry (an entry is its
command, folder, and timestamp together), and reports one of:

```
$ nexus verify
verify: MATCH (47 entries)
```

```
$ nexus verify
verify: CHANGED (+3 added, -1 removed, 49 now vs 47 sealed)
```

Both answers exit 0. **With no seal, `verify` refuses:** it prints
`verify: no seal — run nexus seal first` and exits 1.

### `nexus lock`

Freezes the memory. It writes the marker `~/.nexushell/arbiter/LOCK` and
sets the memory file read-only. While locked:

- `remember` refuses (above) — nothing new is remembered. Both shell
  faces call `remember` silently, so your shell simply stops recording;
  nothing errors in your face.
- `seal` and `rollback` refuse.
- Reading keeps working: `suggest`, `stats`, `export`, `verify`, `audit`.

The lock is checked by `remember`, `seal`, and `rollback`; the read-only
file is the second layer.

```
$ nexus lock
locked
```

### `nexus unlock`

Removes the lock marker and makes the memory file writable again.

```
$ nexus unlock
unlocked
```

### `nexus rollback`

Restores the sealed memory. First — always — the memory as it stands is
kept at `~/.nexushell/arbiter/pre-rollback-memory.jsonl`, so rolling back
never destroys the state you roll back from. Then the sealed snapshot is
copied over the memory.

```
$ nexus rollback
rolled back to the seal (47 entries); previous state kept as pre-rollback-memory.jsonl
```

**Refusals:** while locked, `rollback` refuses (exit 1); with no seal, it
prints `rollback: refused - no seal (run nexus seal first)` and exits 1.
Both refusals are written to the audit log.

### `nexus audit`

Prints the Arbiter's audit log, one JSON line per event, oldest first.
Every Arbiter command — `seal`, `verify`, `lock`, `unlock`, `rollback` —
appends its own event, including refused attempts (`audit` itself is not
logged). With no events yet:

```
$ nexus audit
audit: no events yet
```

### `nexus circuit`

The **full circuit**: a live self-check that exercises every engine op
and every component surface through its real entry points, against a
throwaway home that is removed afterwards — never your real memory —
and appends a record of the run to `circuit-log.jsonl` in the NexuShell
home (hash-chained, separate from `memory.jsonl`). **Every run is
recorded, green or red.** The checklist checks itself twice: the op
list is parsed from the engine's own dispatch, and the component files
are enumerated from the engine's own directory, so an op or a file
with no check makes the run **incomplete, never green**. Exclusions
are named in the record with their reasons (the standing ones: the
live-terminal keystroke path, which is the MSI rerun's ground, and
the Guide's fish-install branch where fish is already present).
Verdicts: `GREEN` (exit 0), `RED` or `INCOMPLETE` (exit 1), with
failing checks named — the findings are the address-later list. The
Guide also runs the circuit at its finale (suppressed inside a
circuit run itself, so runs never recurse).

### `nexus help`

Prints the engine's usage text — every command with a one-line
description (the same text at the top of `nexushell.py`) — and exits
with code **0**. It takes no arguments; `nexus help <anything>` prints
the same text and exits 2, like any wrong argument count. Running
`nexus` with no command at all, or with an unknown command, also
prints this text but exits 2 — `help` is the on-purpose way to ask
for it.

The usage text is the whole tool's map, not only the engine's: after
the engine commands it teaches **the persistent memory** (where
`memory.jsonl` lives, that both shells share it, that it survives
the terminal closing, and the commands that control it) and **the
shell side** — `nexus_on` / `nexus_off`, Alt+g completion, and the
venv wizard (`venv`, `list`, `venvls`, `venvrm`, `deactivate`),
which are face functions, not engine ops, and would otherwise be
invisible to a user reading only the engine's list.

---

## The bash face

Loaded from `~/.nexushell/nexushell.bash`. It remembers every command you
run (through `PROMPT_COMMAND`, reading the newest line of your history),
tagged with the shell it ran in (`bash`), and exports
`NEXUSHELL_SHELL=bash` so suggestions asked from here rank what was
learned in bash first, after folder. It loads the venv wizard, and
gives you:

### `nexus_on`

Activates NexuShell in `~/.bashrc`. It appends one marked block:

```
# >>> nexushell >>>
[ -f "$HOME/.nexushell/nexushell.bash" ] && . "$HOME/.nexushell/nexushell.bash"
# <<< nexushell <<<
```

(With a custom `NEXUSHELL_HOME`, the block exports that home first.)
Before changing anything, it takes a timestamped backup
(`~/.bashrc.nexushell-bak-YYYYMMDD-HHMMSS`). Running it when the block is
already there changes nothing and says so. **If the markers are present
but wrong — duplicated, or only one of the pair — `nexus_on` refuses,**
exits 1, and leaves `.bashrc` untouched. On success it prints the
activation card: the mark line (`A product of MathSphere Nexus`), then
`NexuShell Activated`, then one bullet per feature with its state on
this machine — memory, suggestions, the venv wizard, project books,
the Arbiter (a seal is named only when its record is actually there),
and the fish face's state, read from its marked block in
`~/.config/fish/config.fish` — and the closing line
`Every command is listed in COMMANDS.md.`

### `nexus_off`

Ends the activation: takes a timestamped backup, then removes only the
marked block from `~/.bashrc`. **If the block is missing or malformed,
`nexus_off` refuses,** exits 1, and leaves `.bashrc` untouched. Your
memory file stays in `~/.nexushell` — deleting it is your hand only.

### Alt+g

While you type, pressing **Alt+g** replaces the line you are typing with
the single best match from memory for that text, in the folder you are
standing in (`suggest --one`). If there is no match, the line is left as
it is.

### Ctrl+R, Alt+r, Up and Down

**Ctrl+R** opens your memory as a ranked list — the same order as
Alt+g — and puts the command you pick on your line (it never runs by
itself; Enter runs it). With fzf installed, the list is fzf's, filtered
as you type, starting from what is already on your line; without fzf,
it is a numbered list of the top 20 matches for what you typed — type a
number and Enter, or just Enter to cancel. bash's own reverse search
moves to **Alt+r**. **Up** and **Down** search your history by what you
have typed so far (readline's `history-search-backward` / `-forward`),
as fish does; on an empty line they step through history as usual.
Set `NEXUSHELL_KEYS=off` before the face loads to leave Ctrl+R, Alt+r,
Up and Down exactly as bash has them; Alt+g stays.

### Ghost text through ble.sh

bash's line editor cannot draw gray text after the cursor. When
[ble.sh](https://github.com/akinomyoga/ble.sh) is loaded *before* the
face (`source …/ble.sh --noattach` at the top of `~/.bashrc`,
`ble-attach` at the end), the face adds NexuShell as ble.sh's first
suggestion source: as you type, the gray text is `suggest --one` for
the line, and ble.sh's own history and syntax suggestions take over
when NexuShell has no match. Right, End, or Ctrl+F accepts it; Alt+f
accepts one word. Under ble.sh the face leaves Up and Down to ble.sh.
NexuShell never installs ble.sh.

### What the bash recorder skips

Your own housekeeping is not remembered: empty lines, anything starting
with `nexus` or `_nexus`, and the venv wizard's own commands — `venv`,
`venvls`, `venvrm`, `list`, and `deactivate`.

The recorder reads the newest line of your history, and remembers it
only when that line is new since the last prompt. So an empty Enter
never re-records the previous command, a command bash itself kept out
of its history (`HISTCONTROL=ignorespace`, `HISTIGNORE`) is never
remembered, and the first prompt of a new shell never records the last
command of an earlier session.

---

## The fish face

Loaded from `~/.nexushell/nexushell.fish`. It remembers every command you
run through fish's `fish_postexec` event, tagged with the shell it ran
in (`fish`), and sets `NEXUSHELL_SHELL=fish` so suggestions asked from
here rank what was learned in fish first, after folder. When the face
loads it runs
one quiet `fish-sync` into your fish history file
(`$XDG_DATA_HOME/fish/fish_history`, or `~/.local/share/fish/fish_history`
without an XDG home) — so fish's native ghost text can offer anything
NexuShell has remembered, including commands remembered in other shells.

The sync stays live: before each prompt, when a memory book changed
since this fish last looked — a command run in bash, or in another fish
— the face adds the new commands to the running fish (with `history
append` on fish 4.2 and later; on earlier fish by syncing the file and
running `history merge`), so those commands are ghost text right away, not only at the next fish start. With no change,
nothing runs. The ghost text itself is fish's: fish ranks it by its own
rules, and offers no way to plug another source in. **Alt+g** fills the
line with NexuShell's own ranked pick (`suggest --one`), the same
answer bash's Alt+g gives.

The venv wizard rides in this face too, from `~/.nexushell/venv-wizard.fish`
beside the face: `venv` / `list` / `venvls` / `venvrm` work in fish as
they do in bash (see The venv wizard). If that file is absent, the face
still loads, without the wizard — and the activation card says so.

The face also wraps `fish_prompt` once, so an environment that was
already active when fish was launched — its `(name)` marker lives in
the launching shell's prompt, which fish never reads — still shows
its marker in fish. Your own `fish_prompt` is copied and called,
never replaced, and its output passes through untouched. Environments
activated inside fish get their marker from `activate.fish` itself;
the wrapper stays silent there.

### `nexus_on`

Activates NexuShell in `~/.config/fish/config.fish` (or `$XDG_CONFIG_HOME/fish/config.fish` when that is set — wherever fish reads it), with the same
lifecycle as bash: timestamped backup first, one marked block:

```
# >>> nexushell >>>
[ -f "$HOME/.nexushell/nexushell.fish" ]; and source "$HOME/.nexushell/nexushell.fish"
# <<< nexushell <<<
```

Already active changes nothing. **Markers present but wrong: `nexus_on`
refuses,** exits 1, and leaves the file untouched. If `config.fish` does
not exist yet, its folder is created and the block is written into a
fresh file. On success it prints the activation card: the mark line
(`A product of MathSphere Nexus`), then `NexuShell Activated`, then
one bullet per feature with its state on this machine — memory,
suggestions, the venv wizard, project books, the Arbiter, and the
bash face's state, read from its marked block in `~/.bashrc` — and
the closing line `Every command is listed in COMMANDS.md.`

### `nexus_off`

Takes a timestamped backup and removes only the marked block from
`config.fish`. **Missing or malformed block: `nexus_off` refuses,** exits
1, and leaves the file untouched. The memory file stays — deleting it is
your hand only.

### What the fish recorder skips

Empty commands, anything starting with `nexus` or `_nexus`, and the
venv wizard's own commands — `venv`, `venvls`, `venvrm`, `list`, and
`deactivate` — exactly as in bash.

fish's privacy is honoured: a command that starts with a space (which
fish itself keeps out of its history) is never remembered, and while
fish runs in private mode (`fish --private`) nothing is remembered.

---

## The venv wizard (both faces)

Rides in the same activation as both faces — from
`~/.nexushell/venv-wizard.sh` in bash, and from
`~/.nexushell/venv-wizard.fish` in fish, its port: the same four
commands, the same behavior, in whichever shell you choose. It looks
for environments in
`~/.virtualenvs`, `~/venvs`, and your home folder (searched recursively),
and it names each one by its folder — or, when the folder has a generic
name (`venv`, `env`, `.venv`, `virtualenv`), by the folder that holds it,
which is usually the project's name. New environments are created in
`~/.virtualenvs`.

### `venv <name>`

Creates an environment or activates an existing one, by name. If an env
with that name is found, it is activated. If not, a new one is created
with `python3 -m venv` in `~/.virtualenvs/<name>` and then activated.

```
$ venv myproject
Creating new env: myproject  ->  /home/you/.virtualenvs/myproject
Activated: myproject  (python: /home/you/.virtualenvs/myproject/bin/python)
```

With no name, it prints a usage hint and returns 1. The names `list`,
`venv`, `venvrm`, `venvls`, `deactivate`, and `activate` are reserved and
refused.

### `list`

Shows your environments as a numbered menu and asks you to pick, by
number or by name; picking activates it. A blank answer cancels. An
invalid number or an unknown name is an error (returns 1). If no
environments are found, it says where it looked and returns 1.

```
Available virtualenvs:
----------------------------------------------------------------
   1) myproject              /home/you/.virtualenvs/myproject
   2) website                /home/you/website/.venv
----------------------------------------------------------------
Pick a number or name (blank to cancel):
```

### `venvls`

Prints the environment names, one per line — the script-friendly list.
With none found, it prints `No virtualenvs found.` and returns 0.

### `venvrm <name>`

Deletes an environment, by name — **only after you confirm** at a
`[y/N]` prompt (`y`, `Y`, `yes`, or `YES` deletes; anything else
cancels). With no name, it prints a usage line and returns 1. An unknown
name is an error. The environment you are currently inside cannot be
removed: it refuses and tells you to run `deactivate` first.

---

Generous software, with built-in privacy.

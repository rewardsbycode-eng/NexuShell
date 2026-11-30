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
existing NexuShell home, fish); NexuShell's own files — the five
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
`install.sh` remains the quiet, non-interactive path: it copies the five files, activates the bash face, and then handles fish without questions — the fish face is switched on when fish is installed; when it is not, install.sh says so plainly and prints the one command that would install fish (it never installs anything itself).

---

## The engine commands

### `nexus remember "<command>" "<folder>" ["<shell>"]`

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
- The command text is stripped of leading and trailing space. Empty text
  stores nothing and exits 0.
- If the last entry in the memory is already this exact command in this
  exact folder and shell, nothing is stored again (no consecutive
  duplicates).
- **While the memory is locked, `remember` refuses:** it prints
  `remember: refused - the memory is locked (nexus unlock first)` to
  stderr and exits 1.

### `nexus suggest [--one] [--shell "<shell>"] "<prefix>" "<folder>"`

Prints the best matches from memory — commands that start with the prefix
(the prefix itself is not a match). Best first, up to 5, or just the top
one with `--one`. Ranking — fixed, in this order, with no weights or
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

### `nexus export "<path>"`

Writes the whole memory — version header and all entries — to the path
you give, and reports the count. Relative paths (no folder part) work.

```
$ nexus export ~/nexushell-backup.jsonl
exported 42 entries to /home/you/nexushell-backup.jsonl
```

### `nexus import "<path>"`

Merges a memory file (for example, an export from another machine) into
this memory. An entry is added only if its command, folder, and timestamp
together are not already present. The merged memory is kept in time
order.

```
$ nexus import ~/nexushell-backup.jsonl
imported 5 new entries (47 total)
```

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
loads; you rarely type it yourself. It is **append-only**: entries already
in the file are never deleted, edited, or reordered, and a memory entry is
added only if that command with that timestamp is not already there. New
entries are appended oldest first. Commands are escaped the way fish
writes them (a backslash is doubled; a newline becomes `\n`). The file —
and its folders — are created if they do not exist.

```
$ nexus fish-sync ~/.local/share/fish/fish_history
fish-sync: added 3 entries (128 total)
```

A second run right after adds 0.

### `nexus seal`

Snapshots the memory under the Arbiter's seal: the snapshot is written to
`~/.nexushell/arbiter/sealed-memory.jsonl`, and its record — the
snapshot's SHA-256 hash, the entry count, and the time — to
`~/.nexushell/arbiter/seal.json`. Sealing again replaces the old seal
with the current state.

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

### What the bash recorder skips

Your own housekeeping is not remembered: empty lines, anything starting
with `nexus` or `_nexus`, and the venv wizard's own commands — `venv`,
`venvls`, `venvrm`, `list`, and `deactivate`.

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

Activates NexuShell in `~/.config/fish/config.fish`, with the same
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

Empty commands, and anything starting with `nexus` or `_nexus`.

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

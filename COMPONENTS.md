# NexuShell — Components

*A product of MathSphere Nexus*

What NexuShell is made of, piece by piece: what each part is, what it
does, where its files and data live, and how it is proven. Everything
below is read from the sources in this repository.

NexuShell's home is `~/.nexushell` unless `NEXUSHELL_HOME` says
otherwise. Nothing in any component sends anything anywhere: no
telemetry, no account, no server.

---

## The memory engine — `nexushell.py`

**What it is.** One Python 3 program, standard library only
(`hashlib`, `json`, `os`, `re`, `shutil`, `sys`, `time`, `Counter`) — no
dependencies, nothing to install. It is the only part that reads and
writes the memory.

**What it does.** It owns the memory file and every operation on it:
remember, suggest (with the ranking: this folder first, then learned
in the asking shell, then most used, then most recent), forget,
export, import, stats, fish-sync, book
(print a folder's project book — see Project books, below), and the six
Arbiter commands (seal, verify, lock, unlock, rollback, audit). Every
write rewrites the whole memory file — version header first, then all
entries. Called with no command, an unknown command, or the wrong number
of arguments, it prints its usage text and exits 2.

**The Smart Mechanism.** Two commands, both deterministic — every
offer they make comes from the recorded memory or from one fixed
table, and nothing is inferred. `smart` prints the learning as data:
entry counts per shell, the top commands per shell with their usage
counts, and the top folders. `form` prints a line's form in the
other shell for five fixed forms (assignment, export, `&&`, `||`,
sourcing — see COMMANDS.md for the table) and refuses everything
else with `form: no deterministic form known for this line`, exit 1.
The shell tag the mechanism learns from is written by `remember`'s
optional third argument, which the two faces pass; the asking shell
reaches `suggest` by its `--shell` argument or the `NEXUSHELL_SHELL`
variable each face sets.

**Files.** `nexushell.py`, in the NexuShell home.

**Where its data lives.** The memory file and the Arbiter store, below.

**How it is proven.** All three test loops drive this program; between
them they cover every subcommand it dispatches.

---

## The memory file — `memory.jsonl`

**What it is.** One plain text file: the whole of what NexuShell knows.

**Format.** JSON Lines. The first line is a version header:

```
{"v": 1, "kind": "nexushell-memory"}
```

Each line after it is one remembered command:

```
{"cmd": "git status", "cwd": "/home/you/project", "ts": 1764374400, "shell": "bash"}
```

`cmd` is the command text, `cwd` the folder it was typed in, `ts` the
time in unix seconds, and `shell` — when present — the shell it ran
in, `bash` or `fish`. The `shell` field is the Smart Mechanism's
learning tag. Entries written before it existed carry no field and
load as untagged: the reader never requires it, so old files keep
working exactly as they did, and a remember that names no shell (or
a shell that is not `bash` or `fish`) stores no field rather than
invent one.

**The damaged-line rule.** The reader skips blank lines, lines that do
not parse, and parsed lines that are not objects with a `cmd`. A damaged
line never breaks the memory, and older files keep working — the header
line itself is skipped by the same rule.

**How it is written.** Remembering a command appends one line — the
file is never rewritten for it. Every change to a memory book
(remember, forget, import, tag, rollback) happens under that book's
write lock, a file in `$NEXUSHELL_HOME/locks/`, so shells writing at
the same moment never lose each other's commands. Whole-file rewrites
(forget, import, tag) go to a temp file in the same folder and replace
the book in one rename: a crash or a reader at the wrong moment never
sees a half-written file. A rewrite keeps the file's mode, and a
symlinked book is written through its link. The files in `locks/` are
empty lock files, safe to delete while nothing runs.

**The suggestion index.** `$NEXUSHELL_HOME/cache/<book>.index` holds
the counts suggestions rank by, read incrementally from the book (see
`nexus suggest` in COMMANDS.md). It is a cache, rebuilt whenever the
book was rewritten or edited; deleting it is always safe.

**Where it lives.** `$NEXUSHELL_HOME/memory.jsonl` — by default
`~/.nexushell/memory.jsonl`. While the memory is locked, the Arbiter
also sets this file read-only (mode 0444; 0600 when unlocked).

**How it is proven.** The v0 loop writes a non-JSON line into the file
and shows suggestions still answering (T6), and shows consecutive
duplicates stored once (T7).

---

## Project books — `.nexushell-book`

**What it is.** A plain-text file a project carries in its own folder,
so the shell knows the project's commands before they are ever typed.

**Format.** One command per line. Blank lines and lines starting with
`#` are ignored, and a command listed twice is kept once, at its first
place.

**What it does.** When `suggest` answers for a folder that carries a
book, the book's matching commands join the candidate pool as
folder-local commands: after the commands remembered in that folder,
before all others, in book order among themselves. A command both
remembered and in the book appears once, at its remembered place.
`nexus book "<folder>"` prints the book, or `book: no book in <folder>`
when there is none. With no book file, suggestions are exactly what
the memory alone gives.

**Files.** `.nexushell-book`, in the project folder — never in the
NexuShell home.

**Where its data lives.** With the project. The engine reads the book
and never writes a project's own book (`distill` writes book-format
candidates only where the user points it); `export`, `import`, and
`stats` do not touch books. Books belong to projects, not to the memory.

**How it is proven.** The phases test loop: book commands suggested in
their folder before ever being typed (`suggest` and `--one`), book
order preserved, the remembered-and-in-book dedupe, comment and blank
lines skipped, `nexus book` output and the no-book line, a book never
leaking into another folder, suggestions in a bookless folder
unchanged by an unrelated folder's book, and `stats` / `export`
ignoring books entirely.

---

## The bash face — `nexushell.bash`

**What it is.** A bash layer, sourced from `~/.bashrc` inside a marked
block (`# >>> nexushell >>>` … `# <<< nexushell <<<`). It defines the
`nexus` function, the recorder, the Alt+g key, and the `nexus_on` /
`nexus_off` lifecycle, and it loads the venv wizard from the same home.

**What it does.** After every prompt, the recorder takes the newest line
of your bash history, strips its number, and hands it to the engine's
`remember` with the shell tag `bash` — silently, in the background of
your prompt. The face also exports `NEXUSHELL_SHELL=bash`, so a
`suggest` asked from bash ranks what was learned in bash first, after
folder. It skips empty
lines, `nexus…` and `_nexus…` lines, and the wizard's own commands.
Alt+g (`bind -x` on `\eg`) runs `suggest --one` on the line you are
typing and, if there is a match, replaces the line with it.
`nexus_on` / `nexus_off` add and remove the `.bashrc` block under the
stamped lifecycle: a timestamped backup
(`.bashrc.nexushell-bak-YYYYMMDD-HHMMSS`) before any change, and a
fail-stop refusal — file untouched, exit 1 — if the marked block is
missing, duplicated, or malformed. On success, `nexus_on` prints the
activation card — the mark line (`A product of MathSphere Nexus`),
`NexuShell Activated`, one bullet per feature with its state checked
on this machine (the fish face's state is read from its marked block
in `~/.config/fish/config.fish`; the Arbiter bullet names a seal only
when its record is actually there), and the closing line
`Every command is listed in COMMANDS.md.`; `nexus_off` never prints it.

**The install scripts.** Three bash scripts live at the repository
root beside this face. `NexuShell_Guide.sh` is the front door — the
guided setup a new user runs first, and can re-run any time. It
explains the whole process in plain words before touching anything,
checks the machine (Python 3, an existing NexuShell home, fish),
copies the six program files in and runs `nexus_on`, then handles
fish: the face is switched on if fish is present; if fish is absent,
a plain yes/no ask, and then — only after a yes — a second ask that
names the exact package-manager command and requires the literal
answer `yes install` before anything runs (the house Double-Ask).
It then creates the starter environment with the wizard's
`venv NexuShell`, finishes standing in it, and prints the whole
environment list and a summary of what is on and what was skipped.
A no anywhere skips that piece gracefully and prints the one line
to do it later; re-runs refresh the program files and offer only
what is missing. `install.sh` is the quiet path: it copies the six
program files (`nexushell.py`, `nexushell.bash`, `nexushell.fish`,
`venv-wizard.sh`, `venv-wizard.fish`, `nexushell-station.py`) into
the NexuShell home, sources this face, and runs `nexus_on`; it
refuses to run if any of the six files is missing beside it, and
it never touches an existing `memory.jsonl`. It then handles the fish face the same
way, minus the questions: if fish is installed, the face is
switched on through the fish face's own `nexus_on` (or reported
already on); if fish is not installed, it says so plainly, states
what fish adds, and prints the one command that would install
fish for the detected package manager (apt, dnf, or pacman with
`sudo`; brew without) — or, with no known manager, that fish can
be installed from the system's package manager. It never
installs anything itself and never runs `sudo`.
`uninstall.sh` sources the installed face if present, runs
`nexus_off`, and then prints plainly what remains — the files in the
NexuShell home and the memory file — and that deleting them is the
user's hand only. It deletes nothing itself. `install.sh` and
`uninstall.sh` are proven end to end by the phases test loop,
against a throwaway HOME with a pre-existing memory whose hash
never changes; the guide is proven by its own loop (see The test
loops).

**Files.** `nexushell.bash` in the NexuShell home; the marked block in
`~/.bashrc`; backups beside it.

**Where its data lives.** It keeps no data of its own; everything it
records lands in the memory file.

**How it is proven.** The v0 loop (T8–T11): the functions load, the
wizard rides in, the accept logic completes a line, the block is added
exactly once with a backup, removed cleanly, the rest of `.bashrc` is
untouched, and both lifecycle commands refuse a malformed block. The
loop proves functions, not the live-terminal feel — `PROMPT_COMMAND`
capture and Alt+g in a real terminal are proven at install, on the
machine, and the loop's own header says so.

---

## The fish face — `nexushell.fish`

**What it is.** A fish layer, sourced from
`~/.config/fish/config.fish` inside the same style of marked block. It
defines `nexus`, the recorder, and `nexus_on` / `nexus_off` for fish,
loads the venv wizard's fish port from the same home, and wraps
`fish_prompt` once for the inherited-venv marker.

**What it does.** The recorder hangs on fish's `fish_postexec` event and
hands each finished command to the engine's `remember` with the shell
tag `fish`, silently,
skipping empty commands and `nexus…` / `_nexus…` lines. The face also
sets `NEXUSHELL_SHELL=fish`, so a `suggest` asked from fish ranks what
was learned in fish first, after folder. When the face
loads, it runs one quiet `fish-sync`: the memory is merged, append-only,
into fish's history file, so fish's native ghost text can offer anything
NexuShell has remembered — including commands remembered under bash. The
sync never deletes, edits, or reorders what fish already has; entries
already present (matched by command and timestamp) are not added again,
and lines fish adds beyond `cmd`/`when` (such as `paths:` blocks) are
preserved exactly. The lifecycle mirrors bash: timestamped backup first,
fail-stop refusal on a missing, duplicated, or malformed block, and on
success `nexus_on` prints the activation card — the mark line,
`NexuShell Activated`, one bullet per feature with its state checked
on this machine (the bash face's state is read from its marked block
in `~/.bashrc`), and the closing line
`Every command is listed in COMMANDS.md.`
The venv wizard rides in this face too, from `venv-wizard.fish`
beside the face (see The venv wizard); if that file is absent, the
face still loads, without the wizard. The face also wraps
`fish_prompt` once — the user's own prompt function is copied to
`_nexus_inner_fish_prompt` and called, its output passed through
untouched — so an environment already active when fish was launched
still shows its `(name)` marker; environments activated inside fish
are marked by `activate.fish` itself, and the wrapper adds nothing
there (it checks for the `deactivate` function `activate.fish`
defines, and stays silent while it exists).

**Files.** `nexushell.fish` in the NexuShell home; the marked block in
`~/.config/fish/config.fish`; backups beside it.

**Where its data lives.** It writes to the memory file (through the
engine) and to fish's history file: `$XDG_DATA_HOME/fish/fish_history`,
or `~/.local/share/fish/fish_history` when `XDG_DATA_HOME` is not set.

**How it is proven.** The fish test loop: 25 checks, **25 passed,
0 failed**, run against a real fish binary (fish 3.7.0) — sync creates
a valid history file, a second sync adds 0, pre-existing history
survives byte-identical and in order, backslash commands are escaped
the way fish writes them and read back exactly by real fish, the face
loads cleanly, the recorder writes to the memory, the next load syncs
what the recorder remembered, the full `nexus_on` / `nexus_off`
lifecycle passes in real fish, including both malformed-block refusals,
and the wizard riding in the face with the inherited-venv prompt
marker. The wizard's own behavior in fish is proven by the
fish-wizard loop (see The test loops).
Without a fish binary on PATH, the fish-dependent checks are reported
NOT RUN, never passed silently. Live ghost text in a real terminal is
proven at install, on the machine.

---

## The Arbiter store — `~/.nexushell/arbiter/`

**What it is.** The Arbiter's shelf inside the NexuShell home: five
plain files that seal the memory's state, prove it later, and keep a
road back. Created on first use by whichever Arbiter command needs it.

**The files, and each one's job:**

- **`sealed-memory.jsonl`** — the sealed snapshot of the memory, in the
  memory's own format (version header + entries), written by `seal`.
- **`seal.json`** — the seal's record, one JSON line:
  `{"sha256": …, "entries": N, "ts": …}` — the snapshot's SHA-256 hash,
  its entry count, and when it was sealed. `verify` and `rollback` read
  the seal from this record and the snapshot together; if either is
  missing or the record does not parse, there is no seal.
- **`LOCK`** — the lock marker. Its existence is the lock: it holds one
  line, `locked <timestamp>`. While it exists, `remember`, `seal`, and
  `rollback` refuse, and the memory file itself is set read-only.
  `unlock` removes the marker and restores the memory's permissions.
- **`pre-rollback-memory.jsonl`** — the memory exactly as it stood just
  before the most recent `rollback`, copied before the seal is restored
  (or written as an empty memory if there was no memory file). Rolling
  back never destroys the state it replaces.
- **`audit.jsonl`** — the append-only audit log: one JSON object per
  Arbiter event, `{"event": …, "ts": …, "result": …}`. Every `seal`,
  `verify`, `lock`, `unlock`, and `rollback` appends its own event —
  including refused attempts, recorded as `refused: …`. The log is only
  ever appended to; `nexus audit` prints it and is not itself logged.

**How it is proven.** The Arbiter test loop: 34 checks, **34 passed,
0 failed** — seal on an empty memory, verify MATCH, verify CHANGED with
the right counts, lock refusing `remember` with the memory byte-unchanged
while `suggest` still answers, seal and rollback refusing while locked,
unlock restoring remembering, rollback restoring the seal byte-for-byte
with the replaced state kept (and holding the command that was rolled
away), verify with no seal refusing, re-seal updating the record, and
the audit log holding every event in order.

---

## The venv wizard — `venv-wizard.sh` and `venv-wizard.fish`

**What it is.** Alexander's venv wizard, riding inside both faces'
activation — one tool, two jobs, in whichever shell the user
chooses. `venv-wizard.fish` is a faithful port of the bash original:
same search folders, same friendly-name rules, same messages, same
refusals. Two differences are forced by the shell itself, and both
are in the port's favor of honesty: activation sources the env's own
`bin/activate.fish` (which shows the `(name)` prompt marker itself),
and the "Activated:" line finds python with fish's `command -s`
where bash uses `which`.

**What it does.** It provides `venv` (create-or-activate), `list` (a
numbered menu — pick by number or name and you are in), `venvls` (the
plain, script-friendly list), and `venvrm` (delete, only after a
`[y/N]` confirmation, and never the environment you are standing in).
It finds environments by scanning for `bin/activate` under
`~/.virtualenvs`, `~/venvs`, and the home folder (recursively, skipping
`.git`), and names each env by its folder — or, for generic folder
names (`venv`, `env`, `.venv`, `virtualenv`), by the parent folder's
name. Names are deduplicated; reserved names (`list`, `venv`, `venvrm`,
`venvls`, `deactivate`, `activate`) are skipped in scans and refused by
`venv`. New environments are created in `~/.virtualenvs` with
`python3 -m venv`.

**Files.** `venv-wizard.sh` and `venv-wizard.fish` in the NexuShell
home. Sourcing either sets `VENV_HOME` (`~/.virtualenvs`) and
`VENV_SEARCH_DIRS`, and creates `~/.virtualenvs` if it is not there.

**Where its data lives.** The environments themselves, under the search
folders above — the wizard keeps no state file of its own.

**How it is proven.** The v0 loop shows the wizard riding in with the
bash face: after sourcing, its `list` and `venvrm` functions are
defined (T8b, T8c). The fish-wizard loop proves the port end to end
against a real fish: create + activate, the prompt marker on both
roads (activated in fish; inherited from a shell already standing in
an env), `list` pick-by-number, `venvls`, `venvrm`'s blank/y
confirmation and its refusal of the active env, `deactivate`, and
the reserved-name and usage refusals — plus the activation card in
both faces and the other-face bullet flipping with the other face's
marked block.

---

## The test loops

Twelve loops, all in this repository, each run against a throwaway HOME
(the sections below describe the first seven; the hardening, memory,
station, integrity, and keys loops carry their own headers). GitHub Actions
runs all twelve, with fish installed, on every push and pull request
(`.github/workflows/test-loops.yml`).
None of them claims the live-terminal feel; that is proven at install,
on the machine.

### `nexushell-v0-test-loop.sh` — the engine and the bash face

25 checks (T1–T12): remember + suggest, folder-first ranking, no-match
behavior, forget, the export → import round trip, the damaged-line rule,
consecutive duplicates, the bash layer loading with the wizard riding
in, the accept logic, the `nexus_on` / `nexus_off` lifecycle including
both malformed-block refusals, a custom `NEXUSHELL_HOME`, and a relative
export path.

**Current result: 25 passed, 0 failed.** (An earlier run scored 24/25:
check **T11a** greped for the literal custom-home path in the written
`.bashrc`, but `nexus_on` writes the block as an `export
NEXUSHELL_HOME=…` line followed by a source line naming
`$NEXUSHELL_HOME/nexushell.bash` — a defect in the check, not in the
code. The check now greps for the source-line form the face actually
writes, and **T11b** independently proves the behavior: a fresh shell
sourcing the written `.bashrc` resolves `NEXUSHELL_HOME` to the
custom home.)

### `nexushell-fish-test-loop.sh` — fish-sync and the fish face

25 checks (F1–F11) as described under the fish face above.
**Current result: 25 passed, 0 failed, 0 not run** (with a real fish
binary present; the fish-dependent checks report NOT RUN without one).

### `nexushell-arbiter-test-loop.sh` — the Arbiter commands

34 checks (A1–A10) as described under the Arbiter store above.
**Current result: 34 passed, 0 failed, 0 not run.**

### `nexushell-phases-test-loop.sh` — books, the card, install/uninstall

53 checks (P1–P15) as described under Project books, the faces, and
the install scripts above: book suggestions before first use, book
order, the dedupe, the `book` command and its no-book line, no leaks
and no change for bookless folders, the activation card printed by
`nexus_on` in both faces (the mark opens it, the COMMANDS.md pointer
closes it; its absence from `nexus_off`),
`install.sh` end to end with a pre-existing memory untouched and its
missing-file refusal, its fish handling (the face switched on when
fish is present, still exactly once on a second run; the plain
notice and the exact install command when fish is absent — a faked
apt-get, a faked brew, and no known manager; and the refusal firing
before any fish work), `uninstall.sh` removing the block and deleting
nothing, and `stats` / `export` ignoring books.
**Current result: 53 passed, 0 failed, 0 not run.**

### `nexushell-guide-test-loop.sh` — the guided setup

39 checks (G1–G8): the fish-present path against a real fish (both
faces switched on, the activation mark printed, all six program
files copied in, the starter
environment created and listed in the finale, and the finale's
activation card with the COMMANDS.md pointer), a re-run that
duplicates nothing, a fresh full run proving the tour — the
Step 6 of 7 header, the finale renumbered to Step 7 of 7, the
Arbiter, books, form, and forget teaching present, and no step
labelled "of 6" — the fish-absent paths with fish hidden from
PATH (a no at the first ask installs nothing, prints the later
line, and the rest of setup completes; a wrong second answer
attempts no install), the full Double-Ask path with shimmed `sudo`
and `apt-get` — the named command runs through the shims, a stub
fish is what gets "installed", and face activation is attempted
against the stub — and the ordering proof that the whole process
is explained before the first question. No real sudo and no real
package install ever runs in this loop.
**Current result: 39 passed, 0 failed, 0 not run.**

### `nexushell-fish-wizard-test-loop.sh` — the fish wizard and the card

29 checks (W1–W12) against a real fish, as described under the fish
face and the venv wizard above: the face carrying the wizard,
create + activate, the `(name)` prompt marker on both roads,
`list` pick-by-number, `venvls`, `venvrm`'s confirmation and
active-env refusal, `deactivate`, the reserved-name and usage
refusals, the activation card in both faces (mark, title, bullets,
the COMMANDS.md pointer as its last line), the other-face bullet
flipping with the other face's marked block, and the face loading
cleanly — with a truthful card — when the wizard file is absent.
**Current result: 29 passed, 0 failed, 0 not run.**

### `nexushell-smart-test-loop.sh` — the Smart Mechanism

56 checks (S1–S9): shell tagging through the engine (a `bash` tag, a
`fish` tag, a two-argument remember staying untagged, an
unrecognized shell value stored untagged rather than invented);
tagging by both faces for real — the bash face through its
`PROMPT_COMMAND` recorder, the fish face through a real fish's
`fish_postexec` — with each face naming itself the asking shell
through `NEXUSHELL_SHELL`; an old-format memory file with no shell
fields loading, suggesting by the original order, counting as
untagged in `nexus smart`, and accepting a tagged entry without
breaking; the ranking order on fixed-timestamp fixtures — the
original order with no shell known, the shell key outranking
frequency, the folder key outranking the shell key, `--one`, the
environment-variable road, and an unrecognized shell falling back
to the original order; the `nexus smart` readout matched byte for
byte against a known fixture; every `nexus form` rule in both
directions, including the empty value's round trip; eight refusal
cases (a pipe, quotes, a substitution, two `&&`, a plain command,
a multi-token `set` value, a composed rule, a `$` value) each
printing the plain refusal line and exiting 1; and a real guide
run proving the both-shells step — both faces' states stated, the
travel teaching present, and the finale's per-shell learning
counts taken from the smart readout.
**Current result: 56 passed, 0 failed, 0 not run.**

### `nexushell-integrity-test-loop.sh` — writes that never lose, and privacy kept

24 checks (I1–I8): four shells writing 40 commands each at the same
moment, every one kept, the header once and every line whole JSON; a
rewrite keeping the file's mode, leaving no temp files, and writing a
symlinked book through its link; a damaged last line never swallowing
the next entry; fish-sync not duplicating a command fish already
recorded, and adding a bash command once over two syncs; the bash face
not re-recording on an empty Enter, not recording an earlier session's
command at the first prompt; and, in a real fish through a pty, a
leading-space command and private mode never remembered and the secret
never reaching fish's history; and, with `XDG_CONFIG_HOME` set, the
fish block written and removed where fish reads it, and the bash card
finding it there. The eight fish checks are NOT RUN without a fish
binary.
**Current result: 24 passed, 0 failed, 0 not run.**

### `nexushell-keys-test-loop.sh` — the index, the keys, and ghost text

19 checks (K1–K10): the suggestion index ranking exactly as `rank()`
over the same entries, through appends and an edit in place;
`suggest --limit`; in a real bash through a pty, Alt+g filling the
ranked pick, Ctrl+R's numbered picker putting the pick on the line,
Up searching history by what was typed, and the bindings read back
from bash (Ctrl+R, Alt+r, and `NEXUSHELL_KEYS=off`); the ble.sh
source against a stand-in (first source, added once, the rest of
NexuShell's pick handed over, stepping aside on no match); a real
ble.sh's gray suggestion accepted with End (K8, run when
`NEXUSHELL_TEST_BLESH` names a built ble.sh, as CI does); and, in a
real fish, Alt+g and a command remembered in bash reaching the open
fish's history; and `fish-sync --print` (what fish 4.2 and later add
themselves with `history append`). Checks that need fish or `script` are NOT RUN without
them.
**Current result: 18 passed, 0 failed, 1 not run here (K8 needs ble.sh); 19/19 in CI.**

---

Generous software, with built-in privacy.

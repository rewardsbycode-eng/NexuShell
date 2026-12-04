# NexuShell

*A product of MathSphere Nexus*

A smart shell layer that remembers what you type and shows it back — with your venv list built in. One plain memory file, yours. Nothing leaves your machine.

## What it does

- **Remembers.** Every command you run is remembered, along with the folder you ran it in and the shell you ran it in.
- **Shows it back.** Start typing a command and press **Alt+g**: the line completes from your own memory. Commands from the folder you are standing in rank first.
- **Manages your venvs.** The venv wizard rides in the same activation: `venv <name>` creates or activates an environment, `list` shows them numbered — pick one and you are in it. `venvls` lists, `venvrm <name>` removes.
- **Keeps a memory per project.** Memory books (`nexus memory-book new|use|list|delete`) give each project its own memory, with its own seal and lock.
- **Turns the memory into knowledge.** `nexus knowledge` distills it by folder, label, and known procedure; `nexus tag` labels a command; `nexus distill` writes a folder's procedures as a project-book candidate; `nexus dataset` exports a project as training-ready JSONL with secrets scrubbed.
- **Captures sessions, on purpose.** `nexus capture on "<name>"` records a session's commands *with* their output and exit code into a dataset; `nexus capture off` ends it.
- **Has a local web page.** `nexus station` opens the Configuration Station — the same engine behind buttons, on 127.0.0.1 only, guarded by a one-time token and an optional password.
- **Checks itself.** `nexus circuit` runs the launch self-check; `nexus debug report|on|off|tail` is the built-in doctor; `nexus help` teaches the whole tool.

## The memory is yours

Everything NexuShell knows lives in one plain file: `~/.nexushell/memory.jsonl` (plus one file per memory book in `~/.nexushell/books/`). Read it, copy it, back it up — it is yours. `nexus export <path>` writes the whole memory to one file; `nexus import <path>` brings it back, and older files keep working. Nothing is sent anywhere. There is no telemetry, no account, no server.

## Project books

A project can carry its own command book: a plain-text file named `.nexushell-book` in the project folder, one command per line (blank lines and lines starting with `#` are ignored). Stand in that folder and the book's commands are suggested before you have ever typed them there — they join your memory's suggestions as folder-local commands, in book order. `nexus book "<folder>"` prints a folder's book. Books belong to the project, not to the memory: `export`, `import`, and `stats` never touch them, and NexuShell never writes a project's own book — `nexus distill` writes book-format candidates only where you point it.

## Two shells, your choice

NexuShell works in two shells, and the choice is yours. Everything underneath is the same in both: the same memory file, the same venv wizard, the same project books, the same Arbiter.

- **fish** — suggestions appear *as you type* (the ghost text): start a command and fish offers back what NexuShell remembers, inline, before you finish typing. The ghost text is fish's own, ranked by fish's rules (fish has no way to plug another source into it), and NexuShell keeps it fed: commands remembered in bash, or in another fish, reach an open fish before its next prompt. **Alt+g** fills NexuShell's own ranked pick.
- **bash** — the shell that is everywhere, already on nearly every machine you will ever sit at. Press **Alt+g** and the line you are typing completes from your memory. **Ctrl+R** opens your memory as a ranked list (through fzf when it is installed, a numbered list when not) and puts the pick on your line; bash's own reverse search moves to **Alt+r**. **Up/Down** search your history by what you have typed, as in fish. `NEXUSHELL_KEYS=off` leaves every key but Alt+g as bash has it.

### Ghost text in bash, with ble.sh

bash's own line editor cannot draw gray text after the cursor. [ble.sh](https://github.com/akinomyoga/ble.sh) — a line editor for bash, installed separately — can, and when it is loaded, NexuShell becomes its first suggestion source: the gray text as you type is NexuShell's ranked pick, and ble.sh's own history and syntax suggestions fill in when NexuShell has none. **Right** or **End** accepts it, **Alt+f** one word. Load ble.sh *before* NexuShell in `~/.bashrc`:

```
[[ $- == *i* ]] && source ~/.local/share/blesh/ble.sh --noattach   # first line
# ... the rest of your .bashrc, ending with NexuShell's marked block ...
[[ ${BLE_VERSION-} ]] && ble-attach                                 # last line
```

ble.sh changes how bash's line editing feels overall, which is why NexuShell never installs it for you.

When NexuShell activates, it shows you an activation card — every feature, with its state on your machine. This is the card (the fish card names the ghost text and the bash face; the bash card names Alt+g, ghost text through ble.sh, the keys, and the fish face):

```
A product of MathSphere Nexus
NexuShell Activated
  - Memory: on - every command you run is remembered in ~/.nexushell/memory.jsonl
  - Suggestions: Alt+g completes the line you are typing from memory (in fish: ghost text, as you type)
  - Ghost text: off - bash cannot draw it alone; load ble.sh before this face to turn it on
  - Keys: Ctrl+R picks from your ranked memory (Alt+r is bash's own search); Up/Down search by what you typed
  - The venv wizard: on - venv, list, venvls, venvrm, in bash and fish alike
  - Project books: available - a folder's .nexushell-book joins its suggestions (nexus book <folder>)
  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (no seal yet)
  - The fish face: on - ghost text in fish, fed by the same memory
Every command is listed in COMMANDS.md.
```

Every command is listed in COMMANDS.md — the full command reference, in the repository beside the program files.

## The Smart Mechanism

NexuShell's suggestions never guess. Everything they offer comes from two deterministic sources, and nothing else:

- **Learning** — the memory itself. Every remembered command records the command, the folder, the time, and the shell it ran in (`bash` or `fish`). Memory files written before the shell tag existed keep working; their entries count as untagged.
- **Usage** — counts over that record. Suggestions rank by fixed rules, stated exactly: commands from the folder you are standing in first, then commands learned in the shell you are asking from, then most often used, then most recent. No weights, no scores. The same memory and the same question give the same answer, every time.

`nexus smart` shows the learning as data: entry counts per shell, the top commands per shell with their usage counts, and the top folders — the record your suggestions are made of, there to read.

`nexus form "<line>" fish` prints the fish form of a bash line, and `nexus form "<line>" bash` the other way — for five fixed forms only: an assignment (`FOO=bar` ↔ `set FOO bar`), an export (`export FOO=bar` ↔ `set -gx FOO bar`), `A && B` ↔ `A; and B`, `A || B` ↔ `A; or B`, and `. path` ↔ `source path`. Anything outside that table — a pipe, quotes, a substitution, a plain command — is refused plainly: `form: no deterministic form known for this line`. A refusal is a correct answer; a guess is not. The table grows only by a ruling adding a row, never by the mechanism inventing one.

## Install (bash)

You need Python 3 (standard library only — no dependencies).

The guided way — one line from the repository root:

    bash NexuShell_Guide.sh

The guide explains the whole process in plain words before touching anything, checks your machine, copies the files in, switches the bash face on, and asks about fish (see Install (fish) below — nothing system-wide happens without two yeses). It creates a starter environment named `NexuShell`, and finishes by showing you the whole list of your environments. Re-run it any time: it refreshes the program files and offers only what is missing.

Or by hand:

1. Copy `nexushell.py`, `nexushell.bash`, and `venv-wizard.sh` into `~/.nexushell/`.
2. `source ~/.nexushell/nexushell.bash`
3. `nexus_on` — this adds a marked block to your `~/.bashrc` (a timestamped backup is taken first).
4. Open a new shell. Type the start of a command you have run before, press **Alt+g**.

Or the quiet way: `./install.sh` copies the files in and activates both faces for you, without the guide's questions — if fish is installed, its face is switched on too; if it is not, install.sh says so plainly and prints the one command that would install fish, but never installs anything itself. `./uninstall.sh` ends the activation, deletes nothing, and tells you plainly what remains.

## Fast enough to run as you type

Suggestions come from an index of your memory (`~/.nexushell/cache/`), kept up to date by reading only what was appended since the last look; an edit anywhere rebuilds it. The faces call the engine as a module, so Python keeps it compiled. A suggestion takes about 25 ms with a small memory and about 90 ms with 100,000 remembered commands (it was about 60 ms and 400 ms). The index is a cache: deleting it is always safe.

## Writing safely, keeping private what you keep private

- **No lost commands.** Each command is appended as one line under a per-book write lock, so several open terminals never overwrite each other. Whole-file rewrites (`forget`, `import`, `tag`) are atomic: a temp file, then one rename, so a crash never leaves a half-written memory.
- **Your shell's privacy rules hold.** In bash, a command your history settings keep out (`HISTCONTROL=ignorespace`, `HISTIGNORE`) is not remembered. In fish, a command that starts with a space is not remembered, and nothing is remembered in `fish --private`.
- **The memory is plain text.** It holds what you typed, secrets included if you typed them. It is created owner-only (0600), and `nexus dataset` scrubs secrets before export — but the memory file itself is not scrubbed. Start a secret-bearing command with a space (with `ignorespace` set in bash) to keep it out.

## Commands

The full reference, every command and every flag, is [COMMANDS.md](COMMANDS.md); what each file is and does is [COMPONENTS.md](COMPONENTS.md). The everyday ones:

- `nexus suggest [--one|--limit N] "<prefix>" "$PWD"` — print the best matches from memory
- `nexus forget "<exact command>"` — remove a command from memory
- `nexus export <path>` / `nexus import <path>` — back up / restore the memory
- `nexus stats` — how much your shell remembers
- `nexus smart` — the learning, shown: per-shell counts, top commands per shell, top folders
- `nexus form "<line>" fish|bash` — the line's fixed form in the other shell, or a plain refusal
- `nexus fish-sync <path>` — merge the memory into a fish history file (the fish face runs this for you when it loads)
- `nexus memory-book list|new|use|delete` — one memory per project
- `nexus knowledge` / `nexus tag "<cmd>" "<label>"` / `nexus distill "<folder>" "<path>"` / `nexus dataset "<folder-or-book>" "<path>"` — the memory, distilled and exported
- `nexus capture on "<name>"` / `off` / `status` — training capture
- `nexus station` / `nexus station-password` — the Configuration Station
- `nexus config` / `nexus config get|set` — the settings in `~/.nexushell/config.json`
- `nexus circuit` — the launch self-check; `nexus debug report|on|off|status|tail|clear` — the doctor
- `nexus help` — the whole tool, taught
- `nexus_off` — remove the `~/.bashrc` block (backup first; it refuses if the block looks wrong). Your memory file stays — deleting it is your hand only.

## Install (fish)

The guide (above) can do this for you: if fish is already installed it switches the face on; if it is not, it explains what fish adds, asks a plain yes/no, and — only if you answer yes and then type `yes install` at a second ask naming the exact install command — installs fish and switches the face on. Or by hand:

1. Copy `nexushell.py`, `nexushell.fish`, and `venv-wizard.fish` into `~/.nexushell/`. (`./install.sh` from the repository copies the fish face in and switches it on.)
2. `source ~/.nexushell/nexushell.fish`
3. `nexus_on` — this adds a marked block to your `~/.config/fish/config.fish` — or `$XDG_CONFIG_HOME/fish/config.fish` when that is set (a timestamped backup is taken first).
4. Open a new shell. Commands you have run — in fish or in bash — appear as fish's own ghost text as you type.

The venv wizard rides in this face too: `venv`, `list`, `venvls`, and `venvrm` work in fish exactly as in bash, and the active environment shows in your prompt as `(name)` — including an environment that was already active when you launched fish from another shell.

## The Arbiter

The memory is state, and NexuShell protects it the house way — seal it, verify it, roll it back:

- `nexus seal` — snapshot the memory and record its hash and entry count
- `nexus verify` — compare the memory against the seal and say what changed
- `nexus lock` / `nexus unlock` — freeze the memory (nothing new is remembered) / unfreeze it
- `nexus rollback` — restore the sealed memory; the state you roll back from is kept first, never destroyed
- `nexus audit` — print the Arbiter's append-only log of every seal, verify, lock, unlock, and rollback

Everything the Arbiter keeps lives in one place: `~/.nexushell/arbiter/` — `sealed-memory.jsonl` (the sealed snapshot), `seal.json` (its record: hash, entry count, when), `LOCK` (present while the memory is locked), `audit.jsonl` (the audit log), and `pre-rollback-memory.jsonl` (the state kept before a rollback). Like the memory itself, it is all plain files, yours, on your machine.

## Status

Every part is proven by a test loop in this repository, each run against a throwaway HOME. GitHub Actions runs all twelve on every push and pull request, on Ubuntu with fish installed. Run any one by hand with `bash <loop>`; checks that need fish are marked NOT RUN without it, never passed silently.

| Loop | What it proves | Checks |
|---|---|---|
| `nexushell-v0-test-loop.sh` | the engine and the bash face | 25 |
| `nexushell-fish-test-loop.sh` | fish-sync and the fish face, in a real fish | 25 |
| `nexushell-arbiter-test-loop.sh` | seal, verify, lock, unlock, rollback, audit | 34 |
| `nexushell-phases-test-loop.sh` | project books, the activation card, install/uninstall | 53 |
| `nexushell-guide-test-loop.sh` | the guided setup | 39 |
| `nexushell-fish-wizard-test-loop.sh` | the fish venv wizard and the card in both faces | 29 |
| `nexushell-smart-test-loop.sh` | the Smart Mechanism: tagging, ranking, `smart`, `form` | 56 |
| `nexushell-hardening-test-loop.sh` | seal hashes, owner-only files | 16 |
| `nexushell-memory-test-loop.sh` | memory books, knowledge, datasets, capture, config | 127 |
| `nexushell-station-test-loop.sh` | the Configuration Station | 121 |
| `nexushell-integrity-test-loop.sh` | concurrent writes, atomic rewrites, privacy in both faces, the XDG fish config | 24 |
| `nexushell-keys-test-loop.sh` | the suggestion index, the bash and fish keys, ghost text through ble.sh, live fish sync | 16 |

Total: 565 checks, all green with fish installed (the real-ble.sh check runs in CI, which builds ble.sh).

Generous software, with built-in privacy.

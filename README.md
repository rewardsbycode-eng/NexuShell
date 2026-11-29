# NexuShell

*A product of MathSphere Nexus*

A smart shell layer that remembers what you type and shows it back — with your venv list built in. One plain memory file, yours. Nothing leaves your machine.

## What it does

- **Remembers.** Every command you run is remembered, along with the folder you ran it in.
- **Shows it back.** Start typing a command and press **Alt+g**: the line completes from your own memory. Commands from the folder you are standing in rank first.
- **Manages your venvs.** The venv wizard rides in the same activation: `venv <name>` creates or activates an environment, `list` shows them numbered — pick one and you are in it. `venvls` lists, `venvrm <name>` removes.

## The memory is yours

Everything NexuShell knows lives in one plain file: `~/.nexushell/memory.jsonl`. Read it, copy it, back it up — it is yours. `nexus export <path>` writes the whole memory to one file; `nexus import <path>` brings it back, and older files keep working. Nothing is sent anywhere. There is no telemetry, no account, no server.

## Project books

A project can carry its own command book: a plain-text file named `.nexushell-book` in the project folder, one command per line (blank lines and lines starting with `#` are ignored). Stand in that folder and the book's commands are suggested before you have ever typed them there — they join your memory's suggestions as folder-local commands, in book order. `nexus book "<folder>"` prints a folder's book. Books belong to the project, not to the memory: `export`, `import`, and `stats` never touch them, and NexuShell never writes a book.

## Install (bash)

You need Python 3 (standard library only — no dependencies).

1. Copy `nexushell.py`, `nexushell.bash`, and `venv-wizard.sh` into `~/.nexushell/`.
2. `source ~/.nexushell/nexushell.bash`
3. `nexus_on` — this adds a marked block to your `~/.bashrc` (a timestamped backup is taken first).
4. Open a new shell. Type the start of a command you have run before, press **Alt+g**.

Or one line from the repository: `./install.sh` copies the files in and activates for you. `./uninstall.sh` ends the activation, deletes nothing, and tells you plainly what remains.

## Commands

- `nexus suggest "<prefix>" "$PWD"` — print the best matches from memory
- `nexus forget "<exact command>"` — remove a command from memory
- `nexus export <path>` / `nexus import <path>` — back up / restore the memory
- `nexus stats` — how much your shell remembers
- `nexus fish-sync <path>` — merge the memory into a fish history file (the fish face runs this for you when it loads)
- `nexus_off` — remove the `~/.bashrc` block (backup first; it refuses if the block looks wrong). Your memory file stays — deleting it is your hand only.

## Install (fish)

1. Copy `nexushell.py` and `nexushell.fish` into `~/.nexushell/`. (`./install.sh` from the repository copies the fish face in too.)
2. `source ~/.nexushell/nexushell.fish`
3. `nexus_on` — this adds a marked block to your `~/.config/fish/config.fish` (a timestamped backup is taken first).
4. Open a new shell. Commands you have run — in fish or in bash — appear as fish's own ghost text as you type.

The venv wizard is a bash tool and does not ride in the fish face; use the bash face for `venv`, `list`, `venvls`, and `venvrm`.

## The Arbiter

The memory is state, and NexuShell protects it the house way — seal it, verify it, roll it back:

- `nexus seal` — snapshot the memory and record its hash and entry count
- `nexus verify` — compare the memory against the seal and say what changed
- `nexus lock` / `nexus unlock` — freeze the memory (nothing new is remembered) / unfreeze it
- `nexus rollback` — restore the sealed memory; the state you roll back from is kept first, never destroyed
- `nexus audit` — print the Arbiter's append-only log of every seal, verify, lock, unlock, and rollback

Everything the Arbiter keeps lives in one place: `~/.nexushell/arbiter/` — `sealed-memory.jsonl` (the sealed snapshot), `seal.json` (its record: hash, entry count, when), `LOCK` (present while the memory is locked), `audit.jsonl` (the audit log), and `pre-rollback-memory.jsonl` (the state kept before a rollback). Like the memory itself, it is all plain files, yours, on your machine.

## Status

v0 — the first public release. Every part is proven by a test loop in this repository, run green in two environments (the builder's sandbox and the author's own machine): the engine and the bash layer by `nexushell-v0-test-loop.sh` (25 checks), the fish face by `nexushell-fish-test-loop.sh` (22 checks, against a real fish), and the Arbiter by `nexushell-arbiter-test-loop.sh` (34 checks). Project books, the activation mark, and the install/uninstall scripts are proven by a fourth loop, `nexushell-phases-test-loop.sh` (30 checks).

Generous software, with built-in privacy.

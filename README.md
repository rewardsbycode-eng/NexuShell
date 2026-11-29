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

## Two shells, your choice

NexuShell works in two shells, and the choice is yours. Everything underneath is the same in both: the same memory file, the same venv wizard, the same project books, the same Arbiter.

- **fish** — suggestions appear *as you type* (the ghost text): start a command and fish offers back what NexuShell remembers, inline, before you finish typing. If you like a shell that talks back while you type, fish is the one.
- **bash** — the shell that is everywhere, already on nearly every machine you will ever sit at. Press **Alt+g** and the line you are typing completes from your memory.

When NexuShell activates, it shows you an activation card — every feature, with its state on your machine. This is the card (the fish card names the ghost text and the bash face; the bash card names Alt+g and the fish face):

```
A product of MathSphere Nexus
NexuShell Activated
  - Memory: on - every command you run is remembered in ~/.nexushell/memory.jsonl
  - Suggestions: Alt+g completes the line you are typing from memory (in fish: ghost text, as you type)
  - The venv wizard: on - venv, list, venvls, venvrm, in bash and fish alike
  - Project books: available - a folder's .nexushell-book joins its suggestions (nexus book <folder>)
  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (no seal yet)
  - The fish face: on - ghost text in fish, fed by the same memory
Every command is listed in COMMANDS.md.
```

Every command is listed in COMMANDS.md — the full command reference, in the repository beside the program files.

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

Or the quiet way: `./install.sh` copies the files in and activates for you, without the guide's questions. `./uninstall.sh` ends the activation, deletes nothing, and tells you plainly what remains.

## Commands

- `nexus suggest "<prefix>" "$PWD"` — print the best matches from memory
- `nexus forget "<exact command>"` — remove a command from memory
- `nexus export <path>` / `nexus import <path>` — back up / restore the memory
- `nexus stats` — how much your shell remembers
- `nexus fish-sync <path>` — merge the memory into a fish history file (the fish face runs this for you when it loads)
- `nexus_off` — remove the `~/.bashrc` block (backup first; it refuses if the block looks wrong). Your memory file stays — deleting it is your hand only.

## Install (fish)

The guide (above) can do this for you: if fish is already installed it switches the face on; if it is not, it explains what fish adds, asks a plain yes/no, and — only if you answer yes and then type `yes install` at a second ask naming the exact install command — installs fish and switches the face on. Or by hand:

1. Copy `nexushell.py`, `nexushell.fish`, and `venv-wizard.fish` into `~/.nexushell/`. (`./install.sh` from the repository copies the fish face in too.)
2. `source ~/.nexushell/nexushell.fish`
3. `nexus_on` — this adds a marked block to your `~/.config/fish/config.fish` (a timestamped backup is taken first).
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

v0 — the first public release. Every part is proven by a test loop in this repository, run green in two environments (the builder's sandbox and the author's own machine): the engine and the bash layer by `nexushell-v0-test-loop.sh` (25 checks), the fish face by `nexushell-fish-test-loop.sh` (25 checks, against a real fish), and the Arbiter by `nexushell-arbiter-test-loop.sh` (34 checks). Project books, the activation card, and the install/uninstall scripts are proven by a fourth loop, `nexushell-phases-test-loop.sh` (34 checks). The guided setup is proven by a fifth loop, `nexushell-guide-test-loop.sh` (29 checks). The fish port of the venv wizard and the activation card in both faces are proven by a sixth loop, `nexushell-fish-wizard-test-loop.sh` (29 checks).

Generous software, with built-in privacy.

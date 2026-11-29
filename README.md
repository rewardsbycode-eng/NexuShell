# NexuShell

*A product of MathSphere Nexus*

A smart shell layer that remembers what you type and shows it back — with your venv list built in. One plain memory file, yours. Nothing leaves your machine.

## What it does

- **Remembers.** Every command you run is remembered, along with the folder you ran it in.
- **Shows it back.** Start typing a command and press **Alt+g**: the line completes from your own memory. Commands from the folder you are standing in rank first.
- **Manages your venvs.** The venv wizard rides in the same activation: `venv <name>` creates or activates an environment, `list` shows them numbered — pick one and you are in it. `venvls` lists, `venvrm <name>` removes.

## The memory is yours

Everything NexuShell knows lives in one plain file: `~/.nexushell/memory.jsonl`. Read it, copy it, back it up — it is yours. `nexus export <path>` writes the whole memory to one file; `nexus import <path>` brings it back, and older files keep working. Nothing is sent anywhere. There is no telemetry, no account, no server.

## Install (bash)

You need Python 3 (standard library only — no dependencies).

1. Copy `nexushell.py`, `nexushell.bash`, and `venv-wizard.sh` into `~/.nexushell/`.
2. `source ~/.nexushell/nexushell.bash`
3. `nexus_on` — this adds a marked block to your `~/.bashrc` (a timestamped backup is taken first).
4. Open a new shell. Type the start of a command you have run before, press **Alt+g**.

## Commands

- `nexus suggest "<prefix>" "$PWD"` — print the best matches from memory
- `nexus forget "<exact command>"` — remove a command from memory
- `nexus export <path>` / `nexus import <path>` — back up / restore the memory
- `nexus stats` — how much your shell remembers
- `nexus_off` — remove the `~/.bashrc` block (backup first; it refuses if the block looks wrong). Your memory file stays — deleting it is your hand only.

## The Arbiter

The memory is state, and NexuShell protects it the house way — seal it, verify it, roll it back:

- `nexus seal` — snapshot the memory and record its hash and entry count
- `nexus verify` — compare the memory against the seal and say what changed
- `nexus lock` / `nexus unlock` — freeze the memory (nothing new is remembered) / unfreeze it
- `nexus rollback` — restore the sealed memory; the state you roll back from is kept first, never destroyed
- `nexus audit` — print the Arbiter's append-only log of every seal, verify, lock, unlock, and rollback

Everything the Arbiter keeps lives in one place: `~/.nexushell/arbiter/` — `sealed-memory.jsonl` (the sealed snapshot), `seal.json` (its record: hash, entry count, when), `LOCK` (present while the memory is locked), `audit.jsonl` (the audit log), and `pre-rollback-memory.jsonl` (the state kept before a rollback). Like the memory itself, it is all plain files, yours, on your machine.

## Status

v0 — the first working draft. The engine and the bash layer are proven by the test loop in this repository (`nexushell-v0-test-loop.sh`, 20 checks). A fish face, so fish users get true ghost-text suggestions from the same memory, is built and proven in the sandbox (`nexushell-fish-test-loop.sh`). The Arbiter is proven by `nexushell-arbiter-test-loop.sh`.

Generous software, with built-in privacy.

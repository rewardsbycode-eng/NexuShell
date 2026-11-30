NexuShell

A product of MathSphere Nexus

A local-first smart shell layer for Bash and Fish.

NexuShell learns from the commands you run and brings them back as deterministic, context-aware suggestions. It combines shared command memory, native shell integrations, virtual environment management, project command books, and built-in memory protection.

One memory. Two shells. Your machine. Your control.

What NexuShell Does

Remembers Your Commands

NexuShell records the commands you run, along with their working directory, timestamp, and shell ("bash" or "fish").

This creates a personal command memory that becomes the source of future suggestions.

Brings Your Commands Back

Start typing a command and NexuShell can complete it from your existing memory.

- Bash: Press "Alt+g" to complete the line using remembered commands.
- Fish: Suggestions appear as native ghost text while you type.

Commands associated with your current directory receive priority, making suggestions more relevant to the project or location you're working in.

Manages Your Virtual Environments

The built-in virtual environment wizard works in both shells.

Command| Function
"venv <name>"| Create or activate an environment
"list"| Display numbered environments and select one
"venvls"| List available environments
"venvrm <name>"| Remove an environment

The active environment is reflected in your shell prompt.

One Memory. Two Shells.

NexuShell supports Bash and Fish through native shell integrations. Both use the same underlying memory, environment wizard, project books, and Arbiter.

You choose the shell experience that suits your workflow.

Bash

Bash provides the familiar terminal environment found across many Linux systems. NexuShell adds an "Alt+g" completion mechanism that retrieves commands from your personal memory.

Fish

Fish provides native inline ghost-text suggestions. As you type, NexuShell offers remembered commands through the Fish suggestion interface.

Both shells contribute to and use the same command memory. You do not need separate memories for separate shells.

Your Memory Belongs to You

NexuShell stores its command memory in one ordinary, readable file:

"~/.nexushell/memory.jsonl"

You can read it, copy it, back it up, or move it yourself.

Memory management commands:

- "nexus export <path>" — Export the complete memory.
- "nexus import <path>" — Import a memory file, including older compatible files.
- "nexus forget "<exact command>"" — Remove a specific remembered command.
- "nexus stats" — View memory statistics.

There is no account, telemetry, or remote memory service. Commands remain on your machine.

Project Command Books

Projects can carry their own command books using a plain-text file named:

".nexushell-book"

Each line contains one command. Blank lines and lines beginning with "#" are ignored.

When you work inside a project directory, its book contributes suggestions before you have ever run those commands there.

Project-book behavior:

- Commands are suggested in the order written in the book.
- Book commands join the folder-local suggestion group.
- "nexus book "<folder>"" displays a project's book.
- NexuShell reads project books but never writes to them.
- Memory export, import, and statistics do not modify project books.

This keeps project-specific workflows with the project rather than mixing them into your personal command memory.

The Smart Mechanism

NexuShell does not invent commands or rely on speculative suggestions.

Its suggestions come from two deterministic sources.

1. Learning

The memory records:

- The command.
- The working directory.
- The timestamp.
- The shell in which the command was run.

Older memory entries written before shell tagging remain compatible and are treated as untagged entries.

2. Usage

Suggestions follow fixed ranking rules:

1. Commands associated with the current directory.
2. Commands learned in the shell currently being used.
3. Commands used most frequently.
4. Commands used most recently.

There are no weights, artificial scores, or probabilistic ranking rules.

The same memory and the same query produce the same result.

Inspecting the Learning

"nexus smart" exposes the information behind the suggestion mechanism:

- Memory entry counts by shell.
- Frequently used commands by shell.
- Command usage counts.
- Frequently used working directories.

The learning is available as readable data rather than a hidden recommendation process.

Deterministic Shell Forms

NexuShell also provides a limited, explicit shell-form conversion mechanism:

"nexus form "<line>" fish"

"nexus form "<line>" bash"

It supports five defined forms:

Bash| Fish
"FOO=bar"| "set FOO bar"
"export FOO=bar"| "set -gx FOO bar"
"A && B"| "A; and B"
`A| 
". path"| "source path"

Anything outside these defined forms is refused with:

"form: no deterministic form known for this line"

A refusal is intentional. NexuShell does not guess at shell syntax.

Additional conversion rules require an explicit decision to add them.

The Arbiter: Memory Protection

NexuShell includes an Arbiter to protect its command memory.

Its operations provide sealing, verification, locking, rollback, and auditing.

Command| Function
"nexus seal"| Create a sealed memory snapshot and record its hash and entry count
"nexus verify"| Compare the current memory against the seal
"nexus lock"| Freeze memory updates
"nexus unlock"| Allow memory updates again
"nexus rollback"| Restore the sealed memory while preserving the state being replaced
"nexus audit"| Display the append-only Arbiter audit log

The Arbiter stores its records in:

"~/.nexushell/arbiter/"

Its files include:

- "sealed-memory.jsonl" — The sealed memory snapshot.
- "seal.json" — The seal record, including hash, entry count, and timestamp.
- "LOCK" — Indicates that memory is locked.
- "audit.jsonl" — The Arbiter's audit history.
- "pre-rollback-memory.jsonl" — The state preserved before rollback.

These are ordinary files stored locally on your machine.

The Arbiter protects the memory without taking ownership of it away from you.

Activation Card

When NexuShell activates, it displays an activation card showing the features and their reported states.

The card identifies the relevant shell integration, memory, virtual environment wizard, project books, and Arbiter.

Example:

A product of MathSphere Nexus
NexuShell Activated

  - Memory: on
  - Suggestions: Alt+g / Fish ghost text
  - The venv wizard: on
  - Project books: available
  - The Arbiter: available
  - The fish face: on

Every command is listed in COMMANDS.md.

The activation card reflects the shell-specific experience and available features.

Installation

Requirements

- Python 3
- Python standard library only
- Bash for the Bash integration
- Fish for the Fish integration

No third-party Python dependencies are required.

Guided Installation

From the repository root:

bash NexuShell_Guide.sh

The guided installer explains the process, checks the machine, installs the program files, activates Bash, and offers Fish setup.

If Fish is missing, the guide explains what it adds and requires two separate confirmations before installing it.

The guide also creates a starter environment named "NexuShell" and displays the available environments.

You can rerun the guide to refresh program files and offer missing components.

Standard Installation

Alternatively:

./install.sh

The standard installer copies the program files and activates the available shell integrations without the guided installer's questions.

If Fish is unavailable, the installer reports that fact and provides the installation command. It does not install Fish itself.

Manual Bash Installation

1. Copy "nexushell.py", "nexushell.bash", and "venv-wizard.sh" into "~/.nexushell/".

2. Source the Bash integration:
   
   "source ~/.nexushell/nexushell.bash"

3. Activate it:
   
   "nexus_on"

4. Open a new shell and try "Alt+g".

Activation adds a marked block to "~/.bashrc". A timestamped backup is created first.

Manual Fish Installation

1. Copy "nexushell.py", "nexushell.fish", and "venv-wizard.fish" into "~/.nexushell/".

2. Source the Fish integration:
   
   "source ~/.nexushell/nexushell.fish"

3. Activate it:
   
   "nexus_on"

4. Open a new Fish session and start typing a previously used command.

Activation adds a marked block to "~/.config/fish/config.fish". A timestamped backup is created first.

Uninstallation

./uninstall.sh

Uninstallation ends the shell activation without deleting your program files or memory.

The installer explains what remains on the machine.

For the Bash-specific activation command:

"nexus_off"

This removes the marked Bash configuration block, creates a backup first, and refuses to proceed if the block does not match expectations.

Your memory file remains yours to keep or delete.

Command Reference

The complete command reference is maintained in "COMMANDS.md" in the repository.

Command| Purpose
"nexus suggest "<prefix>" "$PWD""| Retrieve matching remembered commands
"nexus forget "<exact command>""| Forget a remembered command
"nexus export <path>"| Export memory
"nexus import <path>"| Import memory
"nexus stats"| Display memory statistics
"nexus smart"| Inspect the learning and ranking data
"nexus form "<line>" fish|bash"| Convert a supported shell form
"nexus fish-sync <path>"| Merge memory into Fish history
"nexus book "<folder>""| Display a project command book
"nexus seal"| Seal the memory
"nexus verify"| Verify the sealed memory
"nexus lock" / "nexus unlock"| Control memory updates
"nexus rollback"| Restore the sealed memory
"nexus audit"| Inspect Arbiter history
"nexus_off"| Remove the Bash activation block

Project Status

Version: v0.3.0

NexuShell has a dedicated test-loop suite covering its engine, shell integrations, virtual environment wizard, Arbiter, project books, installation, activation, Smart Mechanism, and the seal-and-permissions hardening.

The documented test loops are:

Test loop| Checks
"nexushell-v0-test-loop.sh"| 25
"nexushell-fish-test-loop.sh"| 25
"nexushell-arbiter-test-loop.sh"| 34
"nexushell-phases-test-loop.sh"| 53
"nexushell-guide-test-loop.sh"| 38
"nexushell-fish-wizard-test-loop.sh"| 29
"nexushell-smart-test-loop.sh"| 56
"nexushell-hardening-test-loop.sh"| 16
Total| 276

The original project validation reports describe successful test loops in both the builder's sandbox and the author's machine.

See the individual test scripts for their checks and implementation details.

License

NexuShell is released under the MIT License.

You are free to use, modify, distribute, and build upon the software under the terms of that license. See "LICENSE" for the complete terms.

---

A product of MathSphere Nexus.

Generous software. Built-in privacy. User-controlled memory.
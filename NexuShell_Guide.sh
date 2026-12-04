#!/bin/bash
# NexuShell_Guide - the guided setup (AVS's design). Run it from the
# repository root:
#   bash NexuShell_Guide.sh
# The front door for a new user, and re-runnable any time. It
# explains the whole process in plain words BEFORE touching
# anything, checks the machine, installs NexuShell's own files,
# asks about fish (two yeses before anything system-wide - the
# house Double-Ask), creates the starter environment, and finishes
# by showing the whole environment list. install.sh stays as the
# quiet non-interactive path beside it. Nothing is sent anywhere,
# ever.

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${NEXUSHELL_HOME:-$HOME/.nexushell}"
CONFIG_FISH="${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish"  # where fish reads it

say() { printf '%s\n' "$*"; }

# ---------------------------------------------------------------
# The whole process, in plain words, before anything happens
# ---------------------------------------------------------------
cat << EOF
===============================================================
NexuShell - guided setup
A product of MathSphere Nexus
===============================================================

Here is the whole process, before anything is checked or changed.
Nothing happens until you have read this, and you can stop at any
point with Ctrl+C - a half-finished setup leaves nothing broken.

  1. CHECKS. The guide looks at your machine: is Python 3 here
     (NexuShell needs it), is NexuShell already installed, and is
     the fish shell installed?

  2. NEXUSHELL'S OWN FILES. Six program files are copied into
     $DEST - NexuShell's home, inside your home folder. No
     administrator rights (no sudo) are needed or used for this.
     Then the bash face is switched on: a marked block is added
     to ~/.bashrc, with a timestamped backup taken first. If you
     re-run the guide, the program files are refreshed - your
     memory file is never touched.

  3. THE FISH QUESTION. NexuShell also has a face for the fish
     shell, where suggestions appear as you type. The two shells
     are your choice - the memory, the venv wizard, the project
     books, and the Arbiter are the same in both. If fish is
     already installed, the guide simply switches that face on.
     If it is not, the guide explains what fish adds and asks
     you - twice. The first ask is a plain yes or no. The second
     ask names the exact command that would run, and you must
     type the words "yes install" to agree to it. Any other
     answer skips fish, and the guide prints the one line to do
     it later. Nothing is installed on a single yes.

  4. BOTH SHELLS. The guide checks both faces and tells you
     each one's state. The memory and the venv wizard travel
     between the shells: what you run in bash is offered back
     in fish, and the other way round. Every remembered command
     records the shell it ran in, and suggestions put what was
     learned in the shell you are standing in first - fixed
     rules over your own usage, never a guess. The command
     nexus smart shows the learning, per shell, any time.

  5. THE STARTER ENVIRONMENT. The venv wizard that rides inside
     NexuShell creates one starter environment named NexuShell,
     so the environment list has something real in it and you
     can see the wizard work. It lives in ~/.virtualenvs, and
     you can remove it any time with: venvrm NexuShell

  6. THE TOUR. With everything in place, the guide walks through
     what else NexuShell does: the Arbiter that guards your memory
     file, project books, showing a command line in the other
     shell's form, and the commands that keep the memory yours.
     This step only teaches - it changes nothing.

  7. THE FINALE. The guide shows you the whole list of your
     environments, what the memory has learned in each shell,
     and a short summary of what is on and what was skipped.

Your memory is one plain file ($DEST/memory.jsonl). Nothing is
sent anywhere - there is no telemetry, no account, no server.
uninstall.sh ends the activation and deletes nothing.
EOF

# ---------------------------------------------------------------
# Step 1 - checks
# ---------------------------------------------------------------
say ""
say "Step 1 of 7 - checks"

if ! command -v python3 >/dev/null 2>&1; then
    say "Python 3 is not on this machine, and NexuShell needs it -"
    say "it is the one thing this guide cannot install for you."
    say "Install Python 3 (for example: sudo apt-get install -y python3),"
    say "then run the guide again. Nothing was changed."
    exit 1
fi
say "  Python 3: found ($(python3 --version 2>&1))"

if [ -f "$DEST/nexushell.py" ]; then
    say "  NexuShell home: already at $DEST - this run refreshes the"
    say "    program files and offers only what is missing."
else
    say "  NexuShell home: new, at $DEST"
fi

FISHBIN=$(command -v fish || true)
if [ -n "$FISHBIN" ]; then
    say "  fish: found ($FISHBIN)"
else
    say "  fish: not installed (step 3 asks you about it)"
fi

# ---------------------------------------------------------------
# Step 2 - NexuShell's own files (its own folder, no sudo)
# ---------------------------------------------------------------
say ""
say "Step 2 of 7 - NexuShell's own files"

for f in nexushell.py nexushell.bash nexushell.fish venv-wizard.sh venv-wizard.fish nexushell-station.py; do
    if [ ! -f "$SRC/$f" ]; then
        say "guide: $f is missing beside NexuShell_Guide.sh - stopping, nothing installed"
        exit 1
    fi
done

mkdir -p "$DEST"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$SRC/nexushell-station.py" "$DEST/"
say "  Copied the six program files into $DEST (memory file untouched)."

export NEXUSHELL_HOME="$DEST"
. "$DEST/nexushell.bash"
if ! nexus_on; then
    say "guide: activation stopped - see the message above"
    exit 1
fi

# ---------------------------------------------------------------
# Step 3 - the fish face
# ---------------------------------------------------------------
say ""
say "Step 3 of 7 - the fish face"

FISH_STATE="skipped"
LATER_FISH="fish -c 'source $DEST/nexushell.fish; nexus_on'"

fish_face_on() {
    [ -f "$CONFIG_FISH" ] && grep -q '^# >>> nexushell >>>$' "$CONFIG_FISH"
}

activate_fish_face() {
    NEXUSHELL_HOME="$DEST" fish -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on'
}

if fish_face_on; then
    say "  The fish face is already on - nothing to do."
    FISH_STATE="already on"
elif [ -n "$FISHBIN" ]; then
    if activate_fish_face; then
        say "  The fish face is on: open fish and the ghost text - suggestions"
        say "  as you type, fed by your NexuShell memory - is working. The"
        say "  venv wizard works in fish too: venv, list, venvls, venvrm."
        FISH_STATE="on"
    else
        say "  The fish face would not switch on - see the message above."
        say "  Later, any time: $LATER_FISH"
        FISH_STATE="skipped (activation failed)"
    fi
else
    # A package manager whose command can be named exactly, or none.
    MGR=""; INSTALL_CMD=""
    if command -v apt-get >/dev/null 2>&1; then
        MGR="apt";    INSTALL_CMD="sudo apt-get install -y fish"
    elif command -v dnf >/dev/null 2>&1; then
        MGR="dnf";    INSTALL_CMD="sudo dnf install -y fish"
    elif command -v pacman >/dev/null 2>&1; then
        MGR="pacman"; INSTALL_CMD="sudo pacman -S --noconfirm fish"
    elif command -v brew >/dev/null 2>&1; then
        MGR="brew";   INSTALL_CMD="brew install fish"
    fi

    say "  fish is a shell that shows suggestions as you type - the ghost"
    say "  text. NexuShell's memory can speak through it, so what you run"
    say "  in bash can be offered back to you in fish, as you type it."
    say "  The venv wizard works in fish too - the whole setup, both shells."

    if [ -z "$MGR" ]; then
        say "  No package manager the guide knows (apt, dnf, pacman, brew)"
        say "  was found, so the guide cannot install fish for you."
        say "  Later, any time: install fish with your system's package"
        say "  manager, then run: $LATER_FISH"
        FISH_STATE="skipped (no known package manager)"
    else
        printf 'Do you want to install fish now? Type yes or no: '
        read -r WANT || WANT=""
        case "$(printf '%s' "$WANT" | tr 'A-Z' 'a-z')" in
            yes|y)
                say ""
                say "  This is the agreeing step, so here is exactly what you"
                say "  are agreeing to. This command will run on your machine:"
                say "      $INSTALL_CMD"
                if [ "$MGR" = "brew" ]; then
                    say "  It runs as your own user - brew does not use sudo. It"
                    say "  downloads fish from the Homebrew source and installs"
                    say "  it on this machine. Nothing else is installed."
                else
                    say "  It runs with administrator rights (sudo). It downloads"
                    say "  fish from your system's package source and installs"
                    say "  it for the whole machine. Nothing else is installed."
                fi
                say "  NexuShell itself stays in your home folder either way."
                printf 'Type exactly "yes install" to agree, or anything else to skip: '
                read -r AGREE || AGREE=""
                AGREE="$(printf '%s' "$AGREE" | sed -e 's/^ *//' -e 's/ *$//')"
                if [ "$AGREE" = "yes install" ]; then
                    say "  Installing fish now..."
                    # Word splitting is intended: INSTALL_CMD is the one
                    # exact command named above, never user input.
                    if $INSTALL_CMD; then
                        hash -r
                        FISHBIN=$(command -v fish || true)
                        if [ -n "$FISHBIN" ] && activate_fish_face; then
                            say "  fish is installed and the fish face is on: open"
                            say "  fish and the ghost text is working. The venv"
                            say "  wizard works in fish too."
                            FISH_STATE="installed, face on"
                        elif [ -n "$FISHBIN" ]; then
                            say "  fish is installed, but the face would not switch"
                            say "  on - see the message above."
                            say "  Later, any time: $LATER_FISH"
                            FISH_STATE="installed, face skipped"
                        else
                            say "  The install ran, but fish is still not on the"
                            say "  PATH, so the face is skipped."
                            say "  Later, any time: $LATER_FISH"
                            FISH_STATE="skipped (install did not provide fish)"
                        fi
                    else
                        say "  The install command did not finish - fish is"
                        say "  skipped, and NexuShell carries on without it."
                        say "  Later, any time: $INSTALL_CMD   then   $LATER_FISH"
                        FISH_STATE="skipped (install failed)"
                    fi
                else
                    say "  Not agreed - fish is skipped, and nothing was installed."
                    say "  Later, any time: $INSTALL_CMD   then   $LATER_FISH"
                    FISH_STATE="skipped (not agreed)"
                fi
                ;;
            *)
                say "  No problem - fish is skipped, and nothing was installed."
                say "  Later, any time: $INSTALL_CMD   then   $LATER_FISH"
                FISH_STATE="skipped (your choice)"
                ;;
        esac
    fi
fi

# ---------------------------------------------------------------
# Step 4 - both shells: verify each face, say each one's state
# ---------------------------------------------------------------
say ""
say "Step 4 of 7 - both shells, one memory"

# The shell this guide was launched from, detected two honest
# ways: $SHELL (the login shell the system records) first, then
# the parent process's name. If neither names bash or fish, the
# guide says so rather than guess.
LAUNCH_SHELL=""
case "${SHELL:-}" in
    */bash) LAUNCH_SHELL="bash" ;;
    */fish) LAUNCH_SHELL="fish" ;;
esac
if [ -z "$LAUNCH_SHELL" ]; then
    PARENT_COMM=$(ps -p "$PPID" -o comm= 2>/dev/null | tr -d ' ')
    case "$PARENT_COMM" in
        bash|fish) LAUNCH_SHELL="$PARENT_COMM" ;;
    esac
fi
if [ -n "$LAUNCH_SHELL" ]; then
    say "  Launched from: $LAUNCH_SHELL (the guide itself runs under bash;"
    say "    what matters is the faces, and both are checked here.)"
else
    say "  Launched from: not detected - neither \$SHELL nor the parent"
    say "    process names bash or fish. The faces are checked either way."
fi

if [ -f "$HOME/.bashrc" ] && grep -q '^# >>> nexushell >>>$' "$HOME/.bashrc"; then
    say "  Bash face: on - Alt+g completes the line you are typing from memory."
else
    say "  Bash face: off - step 2 switched it on, so this line is not"
    say "    expected; run nexus_on in bash to switch it on."
fi
case "$FISH_STATE" in
    on|"already on"|"installed, face on")
        say "  Fish face: on - ghost text in fish, fed by the same memory." ;;
    *)
        say "  Fish face: $FISH_STATE - see step 3 for the road to switch it on." ;;
esac
say "  The memory and the wizard travel between the shells: step into"
say "  either one and everything works. Suggestions put what was learned"
say "  in the shell you are standing in first - fixed rules over your"
say "  own usage, never a guess. nexus smart shows the learning."

# ---------------------------------------------------------------
# Step 5 - the hallmark: the starter environment
# ---------------------------------------------------------------
say ""
say "Step 5 of 7 - the starter environment"

VENV_STATE="skipped"
STARTER_PREEXISTED=0
[ -d "$HOME/.virtualenvs/NexuShell" ] && STARTER_PREEXISTED=1

if venv NexuShell; then
    if [ "$STARTER_PREEXISTED" = "1" ]; then
        say "  The starter environment NexuShell was already there -"
        say "  you are standing in it now (in this guide's shell)."
        VENV_STATE="already there, now active"
    else
        say "  The starter environment NexuShell is created -"
        say "  you are standing in it now (in this guide's shell)."
        VENV_STATE="created, now active"
    fi
else
    say "  The starter environment could not be created - python3 -m venv"
    say "  failed on this machine. NexuShell itself is fully installed;"
    say "  create an environment any time with: venv <name>"
    VENV_STATE="skipped (venv creation failed)"
fi

# ---------------------------------------------------------------
# Step 6 - the tour: what else it does (teaching only - this step
# changes nothing and runs nothing against the memory)
# ---------------------------------------------------------------
say ""
say "Step 6 of 7 - the tour: what else it does"
say ""
say "  Everything above is the setup. This step only teaches - it"
say "  changes nothing, and nothing here runs against your memory."
say ""
say "  The Arbiter guards your memory file:"
say "    nexus seal     takes a fingerprint of the memory as it is now"
say "    nexus verify   tells you whether anything has changed since"
say "                   the seal"
say "    nexus lock     freezes the memory - new commands stop being"
say "                   remembered - until nexus unlock"
say "    nexus rollback returns the memory to the sealed state, and"
say "                   keeps the state from before the rollback"
say "    nexus audit    shows the record of attempts, including the"
say "                   refused ones"
say ""
say "  Project books: a folder can carry a .nexushell-book file -"
say "  commands you write once, offered as suggestions in that folder"
say "  before you have ever typed them there. nexus book <folder>"
say "  shows a folder's book."
say ""
say "  Showing a line in the other shell's form:"
say "    nexus form \"<line>\" fish   (or bash) shows a command line in"
say "  the other shell's form, by fixed rules. When it has no form"
say "  for a line, it says so plainly."
say ""
say "  The memory is yours:"
say "    nexus forget \"<text>\"   removes the entries that match"
say "    nexus export            writes the whole memory out as one file"
say "    nexus import            brings an exported memory back in"
say ""
say "Every command is listed in COMMANDS.md."

# ---------------------------------------------------------------
# Step 7 - the finale: the whole list, the learning, the summary
# ---------------------------------------------------------------
say ""
say "Step 7 of 7 - your environments"
say ""
venvls

say ""
say "What the memory has learned so far, per shell"
say "(nexus smart shows the whole record, any time):"
python3 "$DEST/nexushell.py" smart | while IFS= read -r line; do
    case "$line" in
        entries:*|"  bash:"*|"  fish:"*|"  untagged:"*) say "  $line" ;;
    esac
done

if [ -z "${NEXUSHELL_CIRCUIT:-}" ]; then
    say ""
    say "The full circuit - NexuShell checks itself, live, and"
    say "leaves a record of the run (circuit-log.jsonl):"
    python3 "$DEST/nexushell.py" circuit guide | while IFS= read -r line; do
        say "  $line"
    done
fi

say ""
say "==============================================================="
say "NexuShell Activated"
say "  - Memory: on - every command you run is remembered in $DEST/memory.jsonl"
say "  - Bash face: on - Alt+g completes the line you are typing from memory"
say "  - Fish face: $FISH_STATE - ghost text in fish, fed by the same memory"
say "  - The venv wizard: on - venv, list, venvls, venvrm, in bash and fish alike"
say "  - Project books: available - a folder's .nexushell-book joins its suggestions (nexus book <folder>)"
if [ -f "$DEST/arbiter/seal.json" ]; then
    say "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (a seal is on record)"
else
    say "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (no seal yet)"
fi
say "  - Starter environment NexuShell: $VENV_STATE"
say "Every command is listed in COMMANDS.md."
say ""
say "Three commands to know:"
say "  venv <name>   create an environment, or step into one"
say "  list          see all your environments and pick one"
say "  Alt+g         in bash, complete the line you are typing from memory"
say ""
say "In a new shell, step into the starter environment with: venv NexuShell"
say "Re-run this guide any time:  bash NexuShell_Guide.sh"
say "  (from the repository folder - it offers only what is missing)"
say "uninstall.sh ends the activation and deletes nothing."

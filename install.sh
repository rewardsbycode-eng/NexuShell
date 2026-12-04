#!/bin/bash
# NexuShell one-line install (Phase 6). Run from the repository root:
#   ./install.sh
# Copies the six program files into the NexuShell home, sources the
# bash face, and activates it. Then it handles the fish face the way
# the Guide does, minus the questions: if fish is installed, the fish
# face is switched on too; if fish is not installed, it says so
# plainly and prints the one command that would install fish - it
# never installs anything itself, and never runs sudo. It refuses to
# run if any of the six files is missing beside it, and it never
# touches an existing memory.jsonl - the memory is yours and it is
# not install material.
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${NEXUSHELL_HOME:-$HOME/.nexushell}"

for f in nexushell.py nexushell.bash nexushell.fish venv-wizard.sh venv-wizard.fish nexushell-station.py; do
    if [ ! -f "$SRC/$f" ]; then
        echo "install: $f is missing beside install.sh - stopping, nothing installed"
        exit 1
    fi
done

mkdir -p "$DEST"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$SRC/nexushell-station.py" "$DEST/"

export NEXUSHELL_HOME="$DEST"
. "$DEST/nexushell.bash"
if ! nexus_on; then
    echo "install: activation stopped - see the message above"
    exit 1
fi

# The fish face, the Guide's way minus the questions: switch it on
# when fish is here; when it is not, say so plainly and name the one
# command that would install it - install.sh itself installs nothing.
CONFIG_FISH="${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish"  # where fish reads it
if command -v fish >/dev/null 2>&1; then
    if [ -f "$CONFIG_FISH" ] && grep -q '^# >>> nexushell >>>$' "$CONFIG_FISH"; then
        echo "install: the fish face is already on - nothing to do."
    elif NEXUSHELL_HOME="$DEST" fish -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on'; then
        echo "install: the fish face is on - open fish and the ghost text, suggestions as you type fed by your NexuShell memory, will greet you."
    else
        echo "install: the fish face would not switch on - see the message above."
        echo "install: to switch it on by hand, run: fish -c 'source $DEST/nexushell.fish; nexus_on'"
    fi
else
    # A package manager whose command can be named exactly, or none.
    INSTALL_CMD=""
    if command -v apt-get >/dev/null 2>&1; then
        INSTALL_CMD="sudo apt-get install -y fish"
    elif command -v dnf >/dev/null 2>&1; then
        INSTALL_CMD="sudo dnf install -y fish"
    elif command -v pacman >/dev/null 2>&1; then
        INSTALL_CMD="sudo pacman -S --noconfirm fish"
    elif command -v brew >/dev/null 2>&1; then
        INSTALL_CMD="brew install fish"
    fi
    echo "install: fish is not installed on this machine, so the fish face is not switched on."
    echo "install: fish adds suggestions as you type - the ghost text - and NexuShell's memory can speak through it."
    if [ -n "$INSTALL_CMD" ]; then
        echo "install: install.sh never installs anything itself - to install fish, run: $INSTALL_CMD"
    else
        echo "install: install.sh never installs anything itself - fish can be installed from your system's package manager."
    fi
    echo "install: then run ./install.sh again, and the fish face will be switched on."
fi

echo "NexuShell install done - open a new shell and it is ready."

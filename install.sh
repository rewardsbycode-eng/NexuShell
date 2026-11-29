#!/bin/bash
# NexuShell one-line install (Phase 6). Run from the repository root:
#   ./install.sh
# Copies the five program files into the NexuShell home, sources the
# bash face, and activates it. It refuses to run if any of the five
# files is missing beside it, and it never touches an existing
# memory.jsonl - the memory is yours and it is not install material.
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${NEXUSHELL_HOME:-$HOME/.nexushell}"

for f in nexushell.py nexushell.bash nexushell.fish venv-wizard.sh venv-wizard.fish; do
    if [ ! -f "$SRC/$f" ]; then
        echo "install: $f is missing beside install.sh - stopping, nothing installed"
        exit 1
    fi
done

mkdir -p "$DEST"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$DEST/"

export NEXUSHELL_HOME="$DEST"
. "$DEST/nexushell.bash"
if ! nexus_on; then
    echo "install: activation stopped - see the message above"
    exit 1
fi
echo "NexuShell install done - open a new shell and it is ready."

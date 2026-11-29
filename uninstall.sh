#!/bin/bash
# NexuShell uninstall (Phase 6). Run from the repository root:
#   ./uninstall.sh
# Ends the activation (nexus_off, through the installed bash face)
# and then says plainly what remains. It deletes NOTHING itself:
# removing the files and the memory is the user's hand only.
DEST="${NEXUSHELL_HOME:-$HOME/.nexushell}"

if [ -f "$DEST/nexushell.bash" ]; then
    export NEXUSHELL_HOME="$DEST"
    . "$DEST/nexushell.bash"
    nexus_off
else
    echo "uninstall: no bash face found at $DEST/nexushell.bash - nothing to deactivate"
fi

echo "what remains in $DEST:"
if [ -d "$DEST" ]; then
    ls -1 "$DEST"
else
    echo "(the folder $DEST does not exist)"
fi
if [ -f "$DEST/memory.jsonl" ]; then
    echo "your memory file is still there: $DEST/memory.jsonl"
fi
echo "NexuShell deletes nothing itself - removing those files is your hand only."

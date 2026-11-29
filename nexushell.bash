# NexuShell layer - v0 draft (MS, 2026-11-27). For bash.
# Sourced from ~/.bashrc inside the marked block that the install adds:
#   # >>> nexushell >>>
#   [ -f "$HOME/.nexushell/nexushell.bash" ] && . "$HOME/.nexushell/nexushell.bash"
#   # <<< nexushell <<<
# It does three things:
#   1. remembers every command you run (with the folder you ran it in,
#      tagged with the shell it ran in - the Smart Mechanism's learning)
#   2. Alt+g completes the line you are typing from that memory
#   3. loads the venv wizard (venv / list / venvls / venvrm) from the same home

NEXUSHELL_HOME="${NEXUSHELL_HOME:-$HOME/.nexushell}"
_NEXUS_PY="$NEXUSHELL_HOME/nexushell.py"

# This face is bash, so suggestions asked from here are for bash:
# the engine ranks commands learned in bash first (after folder).
export NEXUSHELL_SHELL="bash"

nexus() { python3 "$_NEXUS_PY" "$@"; }

_nexus_remember() {
    local _cmd
    _cmd=$(history 1 | sed -e 's/^ *[0-9]\{1,\} *//')
    case "$_cmd" in
        ""|nexus*|_nexus*) return 0 ;;
        venv|venv\ *|venvls|venvls\ *|venvrm|venvrm\ *|list|deactivate) return 0 ;;
    esac
    python3 "$_NEXUS_PY" remember "$_cmd" "$PWD" "bash" >/dev/null 2>&1
}

case ";${PROMPT_COMMAND:-};" in
    *";_nexus_remember;"*) : ;;
    *) PROMPT_COMMAND="_nexus_remember${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac

_nexus_accept() {
    local _top
    _top=$(python3 "$_NEXUS_PY" suggest --one "$READLINE_LINE" "$PWD" 2>/dev/null)
    if [ -n "$_top" ]; then
        READLINE_LINE="$_top"
        READLINE_POINT=${#_top}
    fi
}
bind -x '"\eg": _nexus_accept' 2>/dev/null

# The venv wizard rides in the same activation - one tool, two jobs.
if [ -f "$NEXUSHELL_HOME/venv-wizard.sh" ]; then
    . "$NEXUSHELL_HOME/venv-wizard.sh"
fi

# The activation card: printed by nexus_on on success. Every bullet
# is checked on this machine at print time - the other face's state
# is read from its marked block, the Arbiter's seal from its record;
# what cannot be checked is worded as availability, never as state.
_nexus_card() {
    echo "A product of MathSphere Nexus"
    echo "NexuShell Activated"
    echo "  - Memory: on - every command you run is remembered in $NEXUSHELL_HOME/memory.jsonl"
    echo "  - Suggestions: Alt+g completes the line you are typing from memory"
    if declare -F venv >/dev/null 2>&1; then
        echo "  - The venv wizard: on - venv, list, venvls, venvrm, in bash and fish alike"
    else
        echo "  - The venv wizard: not in this install - venv-wizard.sh is missing beside the face"
    fi
    echo "  - Project books: available - a folder's .nexushell-book joins its suggestions (nexus book <folder>)"
    if [ -f "$NEXUSHELL_HOME/arbiter/seal.json" ]; then
        echo "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (a seal is on record)"
    else
        echo "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (no seal yet)"
    fi
    if grep -q '^# >>> nexushell >>>$' "$HOME/.config/fish/config.fish" 2>/dev/null; then
        echo "  - The fish face: on - ghost text in fish, fed by the same memory"
    else
        echo "  - The fish face: off - bash NexuShell_Guide.sh switches both faces on"
    fi
    echo "Every command is listed in COMMANDS.md."
}

# Activate / End Task for the ~/.bashrc block - the venv wizard's stamped
# lifecycle pattern: timestamped backup first; End Task removes only the
# marked block and FAILS STOPPED if the block is missing or malformed.
nexus_on() {
    local rc="$HOME/.bashrc" bak begins ends rcline
    begins=$(grep -c '^# >>> nexushell >>>$' "$rc" 2>/dev/null)
    ends=$(grep -c '^# <<< nexushell <<<$' "$rc" 2>/dev/null)
    begins=${begins:-0}
    ends=${ends:-0}

    if [ "$begins" = "1" ] && [ "$ends" = "1" ]; then
        echo "nexushell: already active in $rc (nothing changed)"
        _nexus_card
        return 0
    fi
    if [ "$begins" != "0" ] || [ "$ends" != "0" ]; then
        echo "nexushell: marked block malformed in $rc (begin=$begins end=$ends) - stopping, $rc untouched"
        return 1
    fi

    bak="$rc.nexushell-bak-$(date +%Y%m%d-%H%M%S)"
    if [ -f "$rc" ]; then cp "$rc" "$bak" && echo "backup: $bak"; fi

    if [ "$NEXUSHELL_HOME" = "$HOME/.nexushell" ]; then
        rcline='[ -f "$HOME/.nexushell/nexushell.bash" ] && . "$HOME/.nexushell/nexushell.bash"'
    else
        rcline="export NEXUSHELL_HOME=$(printf '%q' "$NEXUSHELL_HOME"); [ -f \"\$NEXUSHELL_HOME/nexushell.bash\" ] && . \"\$NEXUSHELL_HOME/nexushell.bash\""
    fi

    {
        echo '# >>> nexushell >>>'
        echo "$rcline"
        echo '# <<< nexushell <<<'
    } >> "$rc"
    echo "nexushell: active. Open a new shell, or run: source $rc"
    _nexus_card
}

nexus_off() {
    local rc="$HOME/.bashrc" begins ends bline eline bak
    begins=$(grep -c '^# >>> nexushell >>>$' "$rc" 2>/dev/null)
    ends=$(grep -c '^# <<< nexushell <<<$' "$rc" 2>/dev/null)
    bline=$(grep -n '^# >>> nexushell >>>$' "$rc" 2>/dev/null | cut -d: -f1)
    eline=$(grep -n '^# <<< nexushell <<<$' "$rc" 2>/dev/null | cut -d: -f1)
    if [ "$begins" != "1" ] || [ "$ends" != "1" ] || [ -z "$bline" ] || [ -z "$eline" ] || [ "$bline" -ge "$eline" ]; then
        echo "nexushell: marked block missing or malformed (begin=$begins end=$ends) - stopping, $rc untouched"
        return 1
    fi
    bak="$rc.nexushell-bak-$(date +%Y%m%d-%H%M%S)"
    cp "$rc" "$bak"
    sed -i '/^# >>> nexushell >>>$/,/^# <<< nexushell <<<$/d' "$rc"
    echo "nexushell: removed from $rc (backup: $bak)"
    echo "the memory file stays in $NEXUSHELL_HOME - delete it yourself if you want it gone"
}

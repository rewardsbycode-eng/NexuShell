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

# The quick road, for the calls made at every prompt and every
# suggestion: the engine is imported as a module, so Python keeps
# it compiled between runs (a script run directly is recompiled
# every time), and -S skips the site setup the engine never needs.
# Same engine, same answers - only faster.
_nexus_fast() {
    python3 -S -c 'import sys; sys.path.insert(0, sys.argv[1]); import nexushell as n; sys.exit(n.main(["nexushell.py"] + sys.argv[2:]))' \
        "${_NEXUS_PY%/*}" "$@"
}

# This face is bash, so suggestions asked from here are for bash:
# the engine ranks commands learned in bash first (after folder).
export NEXUSHELL_SHELL="bash"

nexus() {
    if [ "$1" = "capture" ]; then
        _nexus_capture "$@"
        return $?
    fi
    python3 "$_NEXUS_PY" "$@"
}

# Training capture (spec Part 6): the toggle lives in this face.
# `nexus capture on "<name>"` asks the engine to begin (state,
# the empty dataset, the printed limits), then runs THIS shell
# inside a recorded session (`script`) with the face loaded and
# a marker planted at every prompt. Inside the session, the
# prompt hook below prints the marker - carrying the just-
# finished command's exit code and the folder - before each
# prompt, and remembering goes on exactly as usual. `nexus
# capture off` typed inside the session leaves the recorded
# shell; either ending (off, or a plain exit) lands back here,
# and the engine parses the raw session into the dataset.
_nexus_capture_prompt() {
    local _e=$?
    printf '\n@@NXCAP@@ exit=%s cwd=%s @@\n' "$_e" "$PWD"
    ( exit "$_e" )
    _nexus_prompt_hook
}

_nexus_capture() {
    local _sub="${2:-}"
    if [ -n "${NEXUSHELL_CAPTURE_SESSION:-}" ]; then
        case "$_sub" in
            off)
                echo "capture: ending the recorded session (dataset \"${NEXUSHELL_CAPTURE_SESSION}\")..."
                exit 0
                ;;
            on)
                echo "capture: refused - this shell is already a capture session (dataset \"${NEXUSHELL_CAPTURE_SESSION}\")" >&2
                return 1
                ;;
        esac
    fi
    if [ "$_sub" = "on" ] && [ -n "${3:-}" ]; then
        local _name="$3"
        python3 "$_NEXUS_PY" capture on "$_name" || return $?
        if ! command -v script >/dev/null 2>&1; then
            echo "capture: the recorded session needs the 'script' program, which is not on this machine - capture is off again; nothing was recorded" >&2
            python3 "$_NEXUS_PY" capture _abort >/dev/null 2>&1
            return 1
        fi
        local _raw="$NEXUSHELL_HOME/capture/$_name.raw"
        local _rc="$NEXUSHELL_HOME/capture/$_name.bashrc"
        {
            printf 'export NEXUSHELL_CAPTURE_SESSION=%q\n' "$_name"
            printf 'export NEXUSHELL_HOME=%q\n' "$NEXUSHELL_HOME"
            printf '[ -f %q ] && . %q\n' "$NEXUSHELL_HOME/nexushell.bash" "$NEXUSHELL_HOME/nexushell.bash"
            echo "PS1='NXCAP> '"
            echo 'PROMPT_COMMAND="_nexus_capture_prompt"'
            printf 'echo %q\n' "capture: recorded session for dataset \"$_name\" - nexus capture off (or exit) ends it"
        } > "$_rc"
        script -q -c "bash --rcfile \"$_rc\" -i" "$_raw"
        python3 "$_NEXUS_PY" capture _finalize
        return $?
    fi
    python3 "$_NEXUS_PY" "$@"
}

_nexus_remember() {
    local _exit=$?
    local _line _cmd
    _line=$(history 1)
    # The same history line as last time means no new command ran:
    # an empty Enter, or a command bash itself kept out of history
    # (HISTCONTROL=ignorespace, HISTIGNORE). Remembering it again
    # would re-record the previous command with the wrong folder
    # and the wrong exit code.
    if [ -n "${_NEXUS_LAST_HIST+x}" ] && [ "$_line" = "$_NEXUS_LAST_HIST" ]; then
        return 0
    fi
    _NEXUS_LAST_HIST="$_line"
    _cmd=$(printf '%s\n' "$_line" | sed -e 's/^ *[0-9]\{1,\} *//')
    case "$_cmd" in
        ""|nexus*|_nexus*) return 0 ;;
        venv|venv\ *|venvls|venvls\ *|venvrm|venvrm\ *|list|deactivate) return 0 ;;
    esac
    _nexus_fast remember "$_cmd" "$PWD" "bash" "$_exit" >/dev/null 2>&1
}

# The prompt hook. Bash loads the history file AFTER ~/.bashrc, so
# at the first prompt `history 1` is the last command of an earlier
# session - not something this shell ran. The first prompt only
# takes that line as the starting point; every later prompt
# remembers.
_nexus_prompt_hook() {
    local _e=$?
    if [ -z "${_NEXUS_LAST_HIST+x}" ]; then
        _NEXUS_LAST_HIST=$(history 1)
        return 0
    fi
    ( exit "$_e" )
    _nexus_remember
}

case ";${PROMPT_COMMAND:-};" in
    *";_nexus_prompt_hook;"*) : ;;
    *) PROMPT_COMMAND="_nexus_prompt_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac

_nexus_accept() {
    local _top
    _top=$(_nexus_fast suggest --one "$READLINE_LINE" "$PWD" 2>/dev/null)
    if [ -n "$_top" ]; then
        READLINE_LINE="$_top"
        READLINE_POINT=${#_top}
    fi
}
bind -x '"\eg": _nexus_accept' 2>/dev/null

# The picker (Ctrl+R): your memory, ranked by the same rules as
# Alt+g - this folder first, then this shell, then most used, then
# most recent - and the pick lands on your command line, never run
# by itself. With fzf installed the list is fzf's, filtered as you
# type; without it, a numbered list of the top 20 (Enter cancels).
# bash's own reverse search stays on Alt+r.
_nexus_pick() {
    local _list _choice="" _n _i=0 _line
    if command -v fzf >/dev/null 2>&1; then
        _list=$(_nexus_fast suggest --limit 500 "" "$PWD" 2>/dev/null)
        [ -n "$_list" ] || return 0
        _choice=$(printf '%s\n' "$_list" | fzf --height 40% --reverse --no-sort \
            --prompt 'nexus> ' --query "$READLINE_LINE" 2>/dev/tty)
    else
        _list=$(_nexus_fast suggest --limit 20 "$READLINE_LINE" "$PWD" 2>/dev/null)
        if [ -z "$_list" ]; then
            printf '\nnexus: nothing remembered starts with "%s"\n' "$READLINE_LINE" >/dev/tty
            return 0
        fi
        local -a _items
        mapfile -t _items <<<"$_list"
        printf '\n' >/dev/tty
        for _line in "${_items[@]}"; do
            _i=$((_i + 1))
            printf '%3d) %s\n' "$_i" "$_line" >/dev/tty
        done
        printf 'pick a number (Enter cancels): ' >/dev/tty
        # readline holds the terminal raw while a key binding runs;
        # a plain line read needs it cooked for this one answer.
        local _tty
        _tty=$(stty -g </dev/tty 2>/dev/null)
        stty icanon echo icrnl </dev/tty 2>/dev/null
        read -r _n </dev/tty
        [ -n "$_tty" ] && stty "$_tty" </dev/tty 2>/dev/null
        if [[ $_n =~ ^[0-9]+$ ]] && ((_n >= 1 && _n <= ${#_items[@]})); then
            _choice=${_items[_n-1]}
        fi
    fi
    if [ -n "$_choice" ]; then
        READLINE_LINE="$_choice"
        READLINE_POINT=${#_choice}
    fi
}

# The fish-style keys. NEXUSHELL_KEYS=off (set before the face
# loads) leaves every key as bash has it, except Alt+g.
if [ "${NEXUSHELL_KEYS:-on}" != "off" ]; then
    bind -x '"\C-r": _nexus_pick' 2>/dev/null
    bind '"\er": reverse-search-history' 2>/dev/null
    # Up and Down search the history by what you have typed so far,
    # as fish does; on an empty line they step through it as usual.
    # ble.sh brings its own Up and Down, so they are left to it.
    if [ -z "${BLE_VERSION-}" ]; then
        bind '"\e[A": history-search-backward' 2>/dev/null
        bind '"\e[B": history-search-forward' 2>/dev/null
        bind '"\eOA": history-search-backward' 2>/dev/null
        bind '"\eOB": history-search-forward' 2>/dev/null
    fi
fi

# Ghost text in bash, through ble.sh. bash's own line editor cannot
# draw gray text after the cursor; ble.sh (a line editor for bash,
# https://github.com/akinomyoga/ble.sh) can, and suggests from
# bash's history as you type. When ble.sh is loaded before this
# face, NexuShell becomes its FIRST suggestion source, so the gray
# text is NexuShell's ranked pick; ble.sh's history and syntax
# suggestions still fill in when NexuShell has none. Accept the
# whole suggestion with Right (or End), one word with Alt+f. Without
# ble.sh nothing here runs, and Alt+g is the way.
function ble/complete/auto-complete/source:nexushell {
    ((_ble_edit_ind == ${#_ble_edit_str})) || return 1
    local _text=$_ble_edit_str _cand
    [[ $_text ]] || return 1
    _cand=$(_nexus_fast suggest --one "$_text" "$PWD" 2>/dev/null)
    [[ $_cand == "$_text"?* ]] || return 1
    ble/complete/auto-complete/enter h 0 "${_cand:${#_text}}" '' "$_cand"
}
_nexus_ble_setup() {
    local _s
    for _s in "${_ble_complete_auto_source[@]}"; do
        [[ $_s == nexushell ]] && return 0
    done
    _ble_complete_auto_source=(nexushell "${_ble_complete_auto_source[@]}")
}
if [ -n "${BLE_VERSION-}" ] && declare -F blehook/eval-after-load >/dev/null 2>&1; then
    blehook/eval-after-load complete _nexus_ble_setup
fi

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
    if [ -n "${BLE_VERSION-}" ]; then
        echo "  - Ghost text: on - ble.sh is loaded, and its gray suggestions come from NexuShell first"
    else
        echo "  - Ghost text: off - bash cannot draw it alone; load ble.sh before this face to turn it on"
    fi
    if [ "${NEXUSHELL_KEYS:-on}" != "off" ]; then
        if [ -z "${BLE_VERSION-}" ]; then
            echo "  - Keys: Ctrl+R picks from your ranked memory (Alt+r is bash's own search); Up/Down search by what you typed"
        else
            echo "  - Keys: Ctrl+R picks from your ranked memory (Alt+r is bash's own search)"
        fi
    fi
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
    if grep -q '^# >>> nexushell >>>$' "${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish" 2>/dev/null; then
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

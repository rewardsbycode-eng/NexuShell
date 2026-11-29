# NexuShell layer - Phase 4 fish face (MS, 2026-11-28). For fish.
# Sourced from ~/.config/fish/config.fish inside the marked block that
# nexus_on adds:
#   # >>> nexushell >>>
#   [ -f "$HOME/.nexushell/nexushell.fish" ]; and source "$HOME/.nexushell/nexushell.fish"
#   # <<< nexushell <<<
# It does two things:
#   1. remembers every command you run (with the folder you ran it in),
#      through fish's fish_postexec event
#   2. syncs the memory into fish's own history file when the face
#      loads, so fish's native ghost text speaks with NexuShell's
#      memory - including commands remembered in other shells
# The venv wizard is a bash tool and does NOT ride in this face:
# in fish there is no venv / list / venvls / venvrm from NexuShell.
# Use the bash face for the wizard.

set -q NEXUSHELL_HOME; or set -gx NEXUSHELL_HOME "$HOME/.nexushell"
set _NEXUS_PY "$NEXUSHELL_HOME/nexushell.py"

function nexus
    python3 "$_NEXUS_PY" $argv
end

function _nexus_fish_history_path
    if set -q XDG_DATA_HOME
        echo "$XDG_DATA_HOME/fish/fish_history"
    else
        echo "$HOME/.local/share/fish/fish_history"
    end
end

function _nexus_remember --on-event fish_postexec
    set -l _cmd $argv[1]
    switch "$_cmd"
        case '' 'nexus*' '_nexus*'
            return
    end
    python3 "$_NEXUS_PY" remember "$_cmd" "$PWD" >/dev/null 2>&1
end

# One quiet sync on load: the memory flows into fish's history, so
# ghost text can offer anything NexuShell has remembered.
python3 "$_NEXUS_PY" fish-sync (_nexus_fish_history_path) >/dev/null 2>&1

# Activate / End Task for the ~/.config/fish/config.fish block - the
# same stamped lifecycle pattern as the bash face: timestamped backup
# first; End Task removes only the marked block and FAILS STOPPED if
# the block is missing, duplicated, or malformed.
function nexus_on
    set -l rc "$HOME/.config/fish/config.fish"
    set -l begins 0
    set -l ends 0
    if test -f "$rc"
        set begins (grep -c '^# >>> nexushell >>>$' "$rc")
        set ends (grep -c '^# <<< nexushell <<<$' "$rc")
    end

    if test "$begins" = 1; and test "$ends" = 1
        echo "nexushell: already active in $rc (nothing changed)"
        echo "A product of MathSphere Nexus"
        return 0
    end
    if test "$begins" != 0; or test "$ends" != 0
        echo "nexushell: marked block malformed in $rc (begin=$begins end=$ends) - stopping, $rc untouched"
        return 1
    end

    if test -f "$rc"
        set -l bak "$rc.nexushell-bak-"(date +%Y%m%d-%H%M%S)
        cp "$rc" "$bak"; and echo "backup: $bak"
    else
        mkdir -p (dirname "$rc")
    end

    set -l rcline
    if test "$NEXUSHELL_HOME" = "$HOME/.nexushell"
        set rcline '[ -f "$HOME/.nexushell/nexushell.fish" ]; and source "$HOME/.nexushell/nexushell.fish"'
    else
        set -l esc (string escape -- "$NEXUSHELL_HOME")
        set rcline "set -gx NEXUSHELL_HOME $esc; [ -f \"\$NEXUSHELL_HOME/nexushell.fish\" ]; and source \"\$NEXUSHELL_HOME/nexushell.fish\""
    end

    printf '%s\n' '# >>> nexushell >>>' "$rcline" '# <<< nexushell <<<' >>"$rc"
    echo "nexushell: active. Open a new fish, or run: source $rc"
    echo "A product of MathSphere Nexus"
end

function nexus_off
    set -l rc "$HOME/.config/fish/config.fish"
    set -l begins 0
    set -l ends 0
    set -l bline ""
    set -l eline ""
    if test -f "$rc"
        set begins (grep -c '^# >>> nexushell >>>$' "$rc")
        set ends (grep -c '^# <<< nexushell <<<$' "$rc")
        set bline (grep -n '^# >>> nexushell >>>$' "$rc" | cut -d: -f1)
        set eline (grep -n '^# <<< nexushell <<<$' "$rc" | cut -d: -f1)
    end
    if test "$begins" != 1; or test "$ends" != 1; or test -z "$bline"; or test -z "$eline"; or test "$bline" -ge "$eline"
        echo "nexushell: marked block missing or malformed (begin=$begins end=$ends) - stopping, $rc untouched"
        return 1
    end
    set -l bak "$rc.nexushell-bak-"(date +%Y%m%d-%H%M%S)
    cp "$rc" "$bak"
    sed -i '/^# >>> nexushell >>>$/,/^# <<< nexushell <<<$/d' "$rc"
    echo "nexushell: removed from $rc (backup: $bak)"
    echo "the memory file stays in $NEXUSHELL_HOME - delete it yourself if you want it gone"
end

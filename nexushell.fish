# NexuShell layer - Phase 4 fish face (MS, 2026-11-28). For fish.
# Sourced from ~/.config/fish/config.fish inside the marked block that
# nexus_on adds:
#   # >>> nexushell >>>
#   [ -f "$HOME/.nexushell/nexushell.fish" ]; and source "$HOME/.nexushell/nexushell.fish"
#   # <<< nexushell <<<
# It does three things:
#   1. remembers every command you run (with the folder you ran it in,
#      tagged with the shell it ran in - the Smart Mechanism's
#      learning), through fish's fish_postexec event
#   2. syncs the memory into fish's own history file when the face
#      loads, so fish's native ghost text speaks with NexuShell's
#      memory - including commands remembered in other shells
#   3. loads the venv wizard (venv / list / venvls / venvrm) from the
#      same home - venv-wizard.fish, the fish port of the bash
#      wizard, when it sits beside this face. The shell is the
#      user's choice: both faces carry the full setup.
# It also wraps fish_prompt once, so an environment that was already
# active when fish was launched (its (name) marker lives in bash's
# prompt string, which fish never reads) still shows its marker in
# fish. Environments activated inside fish get their marker from
# activate.fish itself; the wrapper stays silent there.

set -q NEXUSHELL_HOME; or set -gx NEXUSHELL_HOME "$HOME/.nexushell"
set _NEXUS_PY "$NEXUSHELL_HOME/nexushell.py"

# The quick road, for the calls made at every prompt and every
# suggestion: the engine is imported as a module, so Python keeps
# it compiled between runs (a script run directly is recompiled
# every time), and -S skips the site setup the engine never needs.
# Same engine, same answers - only faster.
function _nexus_fast
    python3 -S -c 'import sys; sys.path.insert(0, sys.argv[1]); import nexushell as n; sys.exit(n.main(["nexushell.py"] + sys.argv[2:]))' \
        (path dirname -- $_NEXUS_PY) $argv
end

# This face is fish, so suggestions asked from here are for fish:
# the engine ranks commands learned in fish first (after folder).
set -gx NEXUSHELL_SHELL fish

function nexus
    if test "$argv[1]" = "capture"
        _nexus_capture $argv
        return $status
    end
    python3 "$_NEXUS_PY" $argv
end

# Training capture (spec Part 6): the toggle lives in this face,
# exactly as in the bash face. `nexus capture on "<name>"` asks
# the engine to begin, then runs THIS shell inside a recorded
# session (`script`) with the face loaded; inside the session
# the prompt is the capture prompt and the marker below -
# carrying the just-finished command's exit code and the
# folder - is printed before every prompt (see the env-gated
# block further down). Remembering goes on as usual. `nexus
# capture off` typed inside the session leaves the recorded
# shell; either ending lands back here and the engine parses
# the raw session into the dataset.
function _nexus_capture
    set -l sub "$argv[2]"
    if set -q NEXUSHELL_CAPTURE_SESSION
        switch "$sub"
            case off
                echo "capture: ending the recorded session (dataset \"$NEXUSHELL_CAPTURE_SESSION\")..."
                exit 0
            case on
                echo "capture: refused - this shell is already a capture session (dataset \"$NEXUSHELL_CAPTURE_SESSION\")" >&2
                return 1
        end
    end
    if test "$sub" = "on"; and test -n "$argv[3]"
        set -l name "$argv[3]"
        python3 "$_NEXUS_PY" capture on "$name"; or return $status
        if not command -q script
            echo "capture: the recorded session needs the 'script' program, which is not on this machine - capture is off again; nothing was recorded" >&2
            python3 "$_NEXUS_PY" capture _abort >/dev/null 2>&1
            return 1
        end
        set -l raw "$NEXUSHELL_HOME/capture/$name.raw"
        set -l rc "$NEXUSHELL_HOME/capture/$name.session.fish"
        printf 'set -gx NEXUSHELL_CAPTURE_SESSION %s\nset -gx NEXUSHELL_HOME %s\nsource %s\n' \
            (string escape -- "$name") (string escape -- "$NEXUSHELL_HOME") \
            (string escape -- "$NEXUSHELL_HOME/nexushell.fish") >"$rc"
        set -l init (string escape -- "source $rc")
        script -q -c "fish -i -C $init" "$raw"
        python3 "$_NEXUS_PY" capture _finalize
        return $status
    end
    python3 "$_NEXUS_PY" $argv
end

# The venv wizard rides in this face too, when venv-wizard.fish sits
# beside the face in the NexuShell home. If it is absent the face
# still loads - the wizard is one part, not the whole.
if test -f "$NEXUSHELL_HOME/venv-wizard.fish"
    source "$NEXUSHELL_HOME/venv-wizard.fish"
end

# The prompt marker for the inherited road. activate.fish shows the
# (name) marker itself for environments activated inside fish (and
# defines deactivate while it does), so the wrapper adds the marker
# only when a venv is active but no fish-side activation ran - fish
# launched from a shell that was already standing in an environment.
# The user's own fish_prompt is copied, never replaced: the wrapper
# calls it and passes its output through untouched (byte-identical
# when no marker is owed), so a custom prompt survives intact.
if not functions -q _nexus_inner_fish_prompt
    functions -c fish_prompt _nexus_inner_fish_prompt
    function fish_prompt
        set -l _inner (_nexus_inner_fish_prompt | string collect)
        if set -q VIRTUAL_ENV; and not functions -q deactivate
            printf '(%s) %s' (basename $VIRTUAL_ENV) "$_inner"
        else
            printf '%s' "$_inner"
        end
    end
end

# Inside a recorded capture session (the launching face set
# NEXUSHELL_CAPTURE_SESSION before sourcing this face), the
# prompt is the capture prompt the engine's parser expects, and
# a marker carrying the last command's exit code and the folder
# is printed before every prompt. This replaces the face's
# prompt wrapper for the session only - the environment marker
# takes the session off, which the capture banner already says.
if set -q NEXUSHELL_CAPTURE_SESSION
    function fish_prompt
        printf 'NXCAP> '
    end
    function _nexus_capture_marker --on-event fish_prompt
        printf '\n@@NXCAP@@ exit=%s cwd=%s @@\n' $status $PWD
    end
    # fish repaints the typed line as it is typed, so the raw
    # session holds no clean copy of the command text; the
    # postexec event hands it over exactly, planted in the
    # session in fish's own string-escape form (one line,
    # unambiguous) for the engine's parser to read back.
    function _nexus_capture_cmd --on-event fish_postexec
        printf '@@NXCMD@@ %s @@\n' (string escape -- "$argv[1]")
    end
end

function _nexus_fish_history_path
    if set -q XDG_DATA_HOME
        echo "$XDG_DATA_HOME/fish/fish_history"
    else
        echo "$HOME/.local/share/fish/fish_history"
    end
end

function _nexus_remember --on-event fish_postexec
    set -l _exit $status
    set -l _cmd $argv[1]
    # fish keeps a command that starts with a space out of its
    # history, and keeps everything out in private mode - NexuShell
    # honours both: such a command is never remembered.
    if set -q fish_private_mode; or string match -q -- ' *' "$_cmd"
        return
    end
    switch "$_cmd"
        case '' 'nexus*' '_nexus*' venv 'venv *' venvls 'venvls *' venvrm 'venvrm *' list deactivate
            return
    end
    # Only this fish's own write is marked as seen: when another
    # shell had written since the last look, the prompt still syncs.
    set -l before (_nexus_mem_mtime)
    _nexus_fast remember "$_cmd" "$PWD" fish "$_exit" >/dev/null 2>&1
    test "$before" = "$_nexus_mem_seen"; and set -g _nexus_mem_seen (_nexus_mem_mtime)
end

# The newest change to any memory book, in seconds (0 when none).
function _nexus_mem_mtime
    set -l files $NEXUSHELL_HOME/memory.jsonl $NEXUSHELL_HOME/books/*.jsonl
    set -l newest 0
    for t in (path mtime -- $files 2>/dev/null)
        test "$t" -gt "$newest"; and set newest $t
    end
    echo $newest
end

# One quiet sync on load: the memory flows into fish's history, so
# ghost text can offer anything NexuShell has remembered.
_nexus_fast fish-sync (_nexus_fish_history_path) >/dev/null 2>&1
set -g _nexus_mem_seen (_nexus_mem_mtime)

# And the sync stays live. fish's ghost text comes from fish's own
# history - fish offers no way to plug another source into it - so
# NexuShell keeps that history fed: before each prompt, when a
# memory book changed since this fish last looked (a command run in
# bash, or in another fish), the new commands are synced in and
# `history merge` loads them, so they show as ghost text right away
# instead of at the next fish start. No change, no work.
# fish 4.2 and later add the commands themselves (`history append`),
# which is what puts them in this session's ghost text; earlier fish
# reads them back from the file with `history merge`.
function _nexus_live_sync --on-event fish_prompt
    set -l now (_nexus_mem_mtime)
    test "$now" = "$_nexus_mem_seen"; and return
    set -g _nexus_mem_seen $now
    set -l hist (_nexus_fish_history_path)
    if _nexus_fish_can_append
        _nexus_fast fish-sync --print $hist 2>/dev/null | while read -lz c
            history append -- $c
        end
        history save 2>/dev/null
    else
        _nexus_fast fish-sync $hist >/dev/null 2>&1
        and history merge 2>/dev/null
    end
end

function _nexus_fish_can_append
    set -l v (string match -r '^(\d+)\.(\d+)' -- $version)
    test (count $v) -ge 3; or return 1
    test "$v[2]" -gt 4; or begin; test "$v[2]" -eq 4; and test "$v[3]" -ge 2; end
end

# Alt+g: fill the line with NexuShell's own ranked pick - this
# folder first, then fish, then most used, then most recent - the
# same answer bash's Alt+g gives. fish's ghost text ranks by fish's
# rules; Alt+g is NexuShell's.
function _nexus_accept
    set -l line (commandline | string collect)
    set -l top (_nexus_fast suggest --one "$line" "$PWD" 2>/dev/null | string collect)
    if test -n "$top"
        commandline -r -- $top
        commandline -C (string length -- $top)
    end
end
if status is-interactive
    bind \eg _nexus_accept
    bind -M insert \eg _nexus_accept 2>/dev/null
end

# The activation card: printed by nexus_on on success. Every bullet
# is checked on this machine at print time - the other face's state
# is read from its marked block, the Arbiter's seal from its record;
# what cannot be checked is worded as availability, never as state.
function _nexus_card
    echo "A product of MathSphere Nexus"
    echo "NexuShell Activated"
    echo "  - Memory: on - every command you run is remembered in $NEXUSHELL_HOME/memory.jsonl"
    echo "  - Suggestions: ghost text - commands are offered back as you type, kept live from every shell; Alt+g fills NexuShell's ranked pick"
    if functions -q venv
        echo "  - The venv wizard: on - venv, list, venvls, venvrm, in fish and bash alike"
    else
        echo "  - The venv wizard: not in this install - venv-wizard.fish is missing beside the face"
    end
    echo "  - Project books: available - a folder's .nexushell-book joins its suggestions (nexus book <folder>)"
    if test -f "$NEXUSHELL_HOME/arbiter/seal.json"
        echo "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (a seal is on record)"
    else
        echo "  - The Arbiter: available - nexus seal, verify, lock, rollback, audit (no seal yet)"
    end
    if grep -q '^# >>> nexushell >>>$' "$HOME/.bashrc" 2>/dev/null
        echo "  - The bash face: on - the same memory and the same wizard in bash (Alt+g there)"
    else
        echo "  - The bash face: off - bash NexuShell_Guide.sh switches both faces on"
    end
    echo "Every command is listed in COMMANDS.md."
end

# fish reads $XDG_CONFIG_HOME/fish/config.fish when XDG_CONFIG_HOME
# is set, and ~/.config/fish/config.fish otherwise - the block goes
# where fish will actually read it.
function _nexus_fish_config_path
    if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
        echo "$XDG_CONFIG_HOME/fish/config.fish"
    else
        echo "$HOME/.config/fish/config.fish"
    end
end

# Activate / End Task for the ~/.config/fish/config.fish block - the
# same stamped lifecycle pattern as the bash face: timestamped backup
# first; End Task removes only the marked block and FAILS STOPPED if
# the block is missing, duplicated, or malformed.
function nexus_on
    set -l rc (_nexus_fish_config_path)
    set -l begins 0
    set -l ends 0
    if test -f "$rc"
        set begins (grep -c '^# >>> nexushell >>>$' "$rc")
        set ends (grep -c '^# <<< nexushell <<<$' "$rc")
    end

    if test "$begins" = 1; and test "$ends" = 1
        echo "nexushell: already active in $rc (nothing changed)"
        _nexus_card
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
    _nexus_card
end

function nexus_off
    set -l rc (_nexus_fish_config_path)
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

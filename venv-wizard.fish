# ============================================================
#  Virtualenv Wizard  (fish port of venv-wizard.sh)
#  Commands:
#    venv <name>   create + activate, or activate if exists
#    list          numbered menu; pick by number or name
#    venvrm <name> delete an env (confirmation required)
#    venvls        plain list (script-friendly)
#
#  A faithful port of the bash wizard: same search folders, same
#  friendly-name rules, same messages, same refusals. Activation
#  sources the env's own bin/activate.fish, whose own prompt
#  machinery shows the (name) marker in fish.
# ============================================================

# Where NEW envs get created
set -gx VENV_HOME "$HOME/.virtualenvs"
mkdir -p "$VENV_HOME"

# Where to LOOK for existing envs (searched recursively).
set -gx VENV_SEARCH_DIRS "$HOME/.virtualenvs" "$HOME/venvs" "$HOME"

# --- color helpers ---
function _vw_green
    printf '\033[32m%s\033[0m' "$argv[1]"
end
function _vw_yellow
    printf '\033[33m%s\033[0m' "$argv[1]"
end
function _vw_red
    printf '\033[31m%s\033[0m' "$argv[1]"
end
function _vw_bold
    printf '\033[1m%s\033[0m' "$argv[1]"
end

# ------------------------------------------------------------
# _venv_scan  (internal)
#   Scans VENV_SEARCH_DIRS for */bin/activate, computes a
#   friendly name, dedupes, and fills the globals:
#     _VENV_NAMES  (display names)
#     _VENV_PATHS  (full env paths, parallel list)
#   Rules for the name:
#     - folder basename is used normally
#     - if basename is generic (venv, env, .venv), use the
#       PARENT folder name instead (project name)
#     - skip reserved names that would collide with a command
# ------------------------------------------------------------
function _venv_scan
    set -g _VENV_NAMES
    set -g _VENV_PATHS
    for root in $VENV_SEARCH_DIRS
        test -d "$root"; or continue
        for act in (find "$root" -type f -path '*/bin/activate' -not -path '*/.git/*' 2>/dev/null)
            set -l path (string replace -r '/bin/activate$' '' -- "$act")
            set -l base (basename "$path")
            set -l parent (basename (dirname "$path"))
            set -l name "$base"
            switch "$base"
                case venv env .venv virtualenv
                    set name "$parent"
            end
            switch "$name"
                case list venv venvrm venvls deactivate activate ''
                    continue
            end
            contains -- "$name" $_VENV_NAMES; and continue
            set -ga _VENV_NAMES "$name"
            set -ga _VENV_PATHS "$path"
        end
    end
end

# ------------------------------------------------------------
# venv <name>
# ------------------------------------------------------------
function venv
    set -l name ""
    if test (count $argv) -ge 1
        set name "$argv[1]"
    end

    if test -z "$name"
        echo "usage: venv <name>"
        echo "  Create a new env, or activate an existing one by name."
        echo "  Tip: run 'list' to see and pick from your envs."
        return 1
    end

    switch "$name"
        case list venv venvrm venvls deactivate activate
            echo (_vw_red 'Error:') "'$name' is reserved. Pick another name."
            return 1
    end

    # look for an existing env by name
    _venv_scan
    set -l envpath ""
    for i in (seq (count $_VENV_NAMES))
        if test "$_VENV_NAMES[$i]" = "$name"
            set envpath "$_VENV_PATHS[$i]"
            break
        end
    end

    if test -n "$envpath"
        printf '%s %s  (%s)\n' (_vw_green 'Activating existing env:') "$name" "$envpath"
    else
        set envpath "$VENV_HOME/$name"
        printf '%s %s  ->  %s\n' (_vw_yellow 'Creating new env:') "$name" "$envpath"
        python3 -m venv "$envpath"
        or begin
            echo (_vw_red 'Failed to create env.')
            return 1
        end
    end

    source "$envpath/bin/activate.fish"
    printf '%s %s  (python: %s)\n' (_vw_green 'Activated:') "$name" (command -s python)
end

# ------------------------------------------------------------
# list  - numbered menu
# ------------------------------------------------------------
function list
    _venv_scan

    if test (count $_VENV_NAMES) -eq 0
        echo "No virtualenvs found in:"
        printf '  %s\n' $VENV_SEARCH_DIRS
        echo "Create one with: venv <name>"
        return 1
    end

    echo
    printf '%s:\n' (_vw_bold 'Available virtualenvs')
    echo "----------------------------------------------------------------"
    for i in (seq (count $_VENV_NAMES))
        printf "  %2d) %-24s %s\n" $i "$_VENV_NAMES[$i]" "$_VENV_PATHS[$i]"
    end
    echo "----------------------------------------------------------------"

    read -P "Pick a number or name (blank to cancel): " choice

    if test -z "$choice"
        echo "Cancelled."
        return 0
    end

    if string match -qr '^[0-9]+$' -- "$choice"
        set -l idx (math $choice - 1)
        if test $idx -lt 0; or test $idx -ge (count $_VENV_NAMES)
            echo (_vw_red 'Error:') "invalid number '$choice'."
            return 1
        end
        set -l pick (math $idx + 1)
        set choice "$_VENV_NAMES[$pick]"
    end

    if not contains -- "$choice" $_VENV_NAMES
        echo (_vw_red 'Error:') "no env named '$choice'."
        return 1
    end

    venv "$choice"
end

# ------------------------------------------------------------
# venvls  - plain list
# ------------------------------------------------------------
function venvls
    _venv_scan
    if test (count $_VENV_NAMES) -eq 0
        echo "No virtualenvs found."
        return 0
    end
    printf '%s\n' $_VENV_NAMES
end

# ------------------------------------------------------------
# venvrm <name>
# ------------------------------------------------------------
function venvrm
    set -l name ""
    if test (count $argv) -ge 1
        set name "$argv[1]"
    end
    if test -z "$name"
        echo "usage: venvrm <name>"
        return 1
    end

    _venv_scan
    set -l envpath ""
    for i in (seq (count $_VENV_NAMES))
        if test "$_VENV_NAMES[$i]" = "$name"
            set envpath "$_VENV_PATHS[$i]"
            break
        end
    end

    if test -z "$envpath"
        echo (_vw_red 'Error:') "no env named '$name'."
        return 1
    end

    if set -q VIRTUAL_ENV; and test "$VIRTUAL_ENV" = "$envpath"
        echo (_vw_red 'Error:') "'$name' is active. Run 'deactivate' first."
        return 1
    end

    read -P "Delete '$name' at $envpath? [y/N] " reply
    switch "$reply"
        case y Y yes YES
            rm -rf "$envpath"; and echo (_vw_green 'Deleted:') $name
        case '*'
            echo "Cancelled."
    end
end

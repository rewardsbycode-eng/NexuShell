#!/bin/bash
# NexuShell fish-wizard test loop (MS sandbox). Proves the fish port
# of the venv wizard (venv-wizard.fish) and the activation card,
# against a real fish binary and throwaway HOMEs: create + activate,
# the (name) prompt marker on both roads (activated in fish, and
# inherited from a shell that was already in an env), list picking,
# venvls, venvrm's confirmation, and the card nexus_on prints in
# both faces - including the other-face bullet flipping with the
# other face's marked block. Without a fish binary the checks are
# marked NOT RUN, never passed silently.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
FISH=$(command -v fish || true)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1 (no fish binary)"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
has()  { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1"; echo "      missing: $3" ;; esac; }
count_of() { printf '%s' "$1" | grep -o -F "$2" | wc -l | tr -d ' '; }

if [ -z "$FISH" ]; then
    for c in W1 W2 W3 W4 W5 W6 W7 W8 W9 W10 W11 W12; do skip "$c fish-wizard checks"; done
else
    # A fish home whose .nexushell holds the engine, the face, the wizard.
    H="$T/home"; mkdir -p "$H/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$H/.nexushell/"
    printf '# my bashrc\n' > "$H/.bashrc"
    FENV=(env HOME="$H" XDG_DATA_HOME="$H/xdg" NEXUSHELL_HOME="$H/.nexushell")
    # The snippet travels in an env var and is eval'd by fish itself,
    # so its $variables are fish's, never the outer bash's.
    frun() { env HOME="$H" XDG_DATA_HOME="$H/xdg" NEXUSHELL_HOME="$H/.nexushell" \
        FISHCMD="$1" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; eval $FISHCMD'; }

    # W1 the face carries the wizard: all four commands defined
    OUT=$(frun 'functions -q venv; and functions -q list; and functions -q venvls; and functions -q venvrm; and echo wizard-ok')
    eq "W1 face loads the wizard (venv/list/venvls/venvrm)" "$OUT" "wizard-ok"

    # W2 create + activate in fish
    OUT=$(frun 'venv wizdemo')
    has "W2a creation is announced" "$OUT" "Creating new env:"
    has "W2b activation is announced" "$OUT" "Activated:"
    [ -f "$H/.virtualenvs/wizdemo/bin/activate.fish" ] \
        && ok "W2c the env exists, with its fish activation" \
        || bad "W2c the env exists, with its fish activation"
    OUT=$(frun 'venv wizdemo >/dev/null; echo $VIRTUAL_ENV')
    eq "W2d VIRTUAL_ENV points at the env" "$OUT" "$H/.virtualenvs/wizdemo"

    # W3 the marker: activated inside fish, shown exactly once
    OUT=$(frun 'venv wizdemo >/dev/null; fish_prompt | string collect')
    eq "W3 marker (wizdemo) appears exactly once in the prompt" \
       "$(count_of "$OUT" '(wizdemo)')" "1"

    # W4 venvls names the env
    OUT=$(frun 'venvls')
    has "W4 venvls lists wizdemo" "$OUT" "wizdemo"

    # W5 a second env, and list pick-by-number switches to it
    frun 'venv wiztwo >/dev/null; deactivate' >/dev/null
    NUM=$(frun 'venvls' | grep -n -x 'wiztwo' | cut -d: -f1)
    OUT=$(printf '%s\n' "$NUM" | "${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; list >/dev/null; echo $VIRTUAL_ENV')
    eq "W5 list pick-by-number activates wiztwo" "$OUT" "$H/.virtualenvs/wiztwo"

    # W6 venvrm: blank confirmation keeps it, y removes it
    OUT=$(printf '\n' | "${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; venvrm wiztwo')
    has "W6a blank confirmation cancels" "$OUT" "Cancelled."
    [ -d "$H/.virtualenvs/wiztwo" ] && ok "W6b the env survives a blank confirmation" \
        || bad "W6b the env survives a blank confirmation"
    OUT=$(printf 'y\n' | "${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; venvrm wiztwo')
    has "W6c y confirms the deletion" "$OUT" "Deleted:"
    [ ! -d "$H/.virtualenvs/wiztwo" ] && ok "W6d the env is gone after y" \
        || bad "W6d the env is gone after y"

    # W7 the active env cannot be removed; deactivate clears the way
    OUT=$(frun 'venv wizdemo >/dev/null; venvrm wizdemo </dev/null')
    has "W7a removing the active env is refused" "$OUT" "is active. Run 'deactivate' first."
    OUT=$(frun 'venv wizdemo >/dev/null; deactivate; set -q VIRTUAL_ENV; echo rc=$status')
    eq "W7b deactivate clears VIRTUAL_ENV" "$OUT" "rc=1"

    # W8 reserved names and usage, same as bash
    OUT=$(frun 'venv list')
    has "W8a the reserved name is refused" "$OUT" "is reserved. Pick another name."
    OUT=$(frun 'venv'); has "W8b no name prints the usage" "$OUT" "usage: venv <name>"

    # W9 the inherited road: fish launched with a venv already active
    # (VIRTUAL_ENV preset, the face switched on in config.fish) shows
    # the marker even though no fish-side activation ever ran
    H9="$T/home9"; mkdir -p "$H9/.nexushell" "$H9/.config/fish"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$H9/.nexushell/"
    python3 -m venv "$H9/.virtualenvs/inheritedone" >/dev/null 2>&1
    printf '# >>> nexushell >>>\n[ -f "$HOME/.nexushell/nexushell.fish" ]; and source "$HOME/.nexushell/nexushell.fish"\n# <<< nexushell <<<\n' \
        > "$H9/.config/fish/config.fish"
    OUT=$(env HOME="$H9" XDG_DATA_HOME="$H9/xdg" NEXUSHELL_HOME="$H9/.nexushell" \
        VIRTUAL_ENV="$H9/.virtualenvs/inheritedone" "$FISH" -c 'fish_prompt | string collect')
    eq "W9 inherited venv marker appears exactly once" \
       "$(count_of "$OUT" '(inheritedone)')" "1"

    # W10 the activation card in bash: mark, title, bullets, pointer
    HB="$T/homebash"; mkdir -p "$HB/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$HB/.nexushell/"
    printf '# my bashrc\n' > "$HB/.bashrc"
    OUT=$(HOME="$HB" NEXUSHELL_HOME="$HB/.nexushell" bash -c '. "$HOME/.nexushell/nexushell.bash"; nexus_on')
    has "W10a bash card opens with the mark" "$OUT" "A product of MathSphere Nexus"
    has "W10b bash card title" "$OUT" "NexuShell Activated"
    has "W10c bash card names the wizard on" "$OUT" "The venv wizard: on"
    has "W10d bash card closes with the COMMANDS.md pointer" \
        "$(printf '%s' "$OUT" | tail -n 1)" "Every command is listed in COMMANDS.md."

    # W11 the other-face bullet flips with the other face's block.
    # (W10's home has no fish block at all; HB2 is the real install
    # shape - one home, both faces.)
    has "W11a bash card: fish face off (no fish block yet)" "$OUT" "The fish face: off"
    HB2="$T/homeboth"; mkdir -p "$HB2/.nexushell" "$HB2/.config/fish"
    cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" \
       "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$HB2/.nexushell/"
    printf '# my bashrc\n' > "$HB2/.bashrc"
    OUT=$(HOME="$HB2" NEXUSHELL_HOME="$HB2/.nexushell" bash -c '. "$HOME/.nexushell/nexushell.bash"; nexus_on')
    has "W11b combined home: fish face off before fish nexus_on" "$OUT" "The fish face: off"
    HOME="$HB2" NEXUSHELL_HOME="$HB2/.nexushell" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on' >/dev/null
    OUT=$(HOME="$HB2" NEXUSHELL_HOME="$HB2/.nexushell" bash -c '. "$HOME/.nexushell/nexushell.bash"; nexus_on')
    has "W11c combined home: fish face on after fish nexus_on" "$OUT" "The fish face: on"
    OUT=$(HOME="$HB2" NEXUSHELL_HOME="$HB2/.nexushell" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on')
    has "W11d fish card: bash face on (block present)" "$OUT" "The bash face: on"
    has "W11e fish card title + pointer" "$OUT" "NexuShell Activated"
    has "W11f fish card closes with the COMMANDS.md pointer" \
        "$(printf '%s' "$OUT" | tail -n 1)" "Every command is listed in COMMANDS.md."

    # W12 no wizard beside the face: the face still loads, and the
    # card tells the truth about the missing wizard
    H12="$T/home12"; mkdir -p "$H12/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$H12/.nexushell/"
    ERR=$(env HOME="$H12" NEXUSHELL_HOME="$H12/.nexushell" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish' 2>&1 >/dev/null)
    eq "W12a face loads clean without the wizard file" "$ERR" ""
    OUT=$(env HOME="$H12" NEXUSHELL_HOME="$H12/.nexushell" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on')
    has "W12b card says the wizard is not in this install" "$OUT" "The venv wizard: not in this install"
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

#!/bin/bash
# NexuShell Phase 4 (fish face) test loop (MS sandbox). Proves the
# fish-sync engine command and the fish face against a throwaway HOME.
# Fish-acceptance checks run against a real fish binary when one is on
# PATH; without one they are marked NOT RUN, never passed silently.
# Interactive feel (real ghost text in a live terminal) is proven on
# AVS's machines at install - this loop says so and does not claim it.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
export NEXUSHELL_HOME="$T/.nexushell"
py() { python3 "$SRC/nexushell.py" "$@"; }
FISH=$(command -v fish || true)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1 (no fish binary)"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }

A="$T/proj-a"; mkdir -p "$A"
HIST="$T/xdg/fish/fish_history"

# Seed the memory: three commands, one of them with backslashes.
py remember "ls -la" "$A" >/dev/null
py remember "git status" "$A" >/dev/null
py remember 'grep -r foo C:\Users\test' "$A" >/dev/null

# F1 fish-sync creates a valid history file from the seeded memory
OUT=$(py fish-sync "$HIST")
echo "$OUT" | grep -q "added 3 entries (3 total)" && ok "F1a summary counts the new entries" || { bad "F1a summary counts the new entries"; echo "      got: $OUT"; }
[ -f "$HIST" ] && ok "F1b history file created (with parent dirs)" || bad "F1b history file created (with parent dirs)"
grep -q '^- cmd: ls -la$' "$HIST" && ok "F1c synced command present in fish format" || bad "F1c synced command present in fish format"
grep -q '^  when: [0-9]\+$' "$HIST" && ok "F1d when lines carry unix timestamps" || bad "F1d when lines carry unix timestamps"

# F2 idempotent: a second sync adds nothing
OUT=$(py fish-sync "$HIST")
eq "F2 second sync adds 0" "$OUT" "fish-sync: added 0 entries (3 total) from memory book \"main\""

# F3 pre-existing fish history survives untouched and in order
HIST2="$T/xdg2/fish/fish_history"
mkdir -p "$(dirname "$HIST2")"
printf -- '- cmd: old-one\n  when: 1000000000\n- cmd: old-two\n  when: 1000000100\n' > "$HIST2"
cp "$HIST2" "$T/hist2-orig"
py fish-sync "$HIST2" >/dev/null
head -4 "$HIST2" > "$T/hist2-head"
cmp -s "$T/hist2-orig" "$T/hist2-head" && ok "F3a existing entries byte-identical, still first" || bad "F3a existing entries byte-identical, still first"
eq "F3b new entries appended after, none lost" "$(grep -c '^- cmd: ' "$HIST2")" "5"
LASTWHEN=$(grep '^  when: ' "$HIST2" | tail -1 | awk '{print $2}')
[ "$LASTWHEN" -gt 1000000100 ] && ok "F3c file stays sorted by when" || bad "F3c file stays sorted by when"

# F4 a command with backslashes is escaped the way fish writes it
grep -qF -- '- cmd: grep -r foo C:\\Users\\test' "$HIST" && ok "F4 backslashes doubled in the history file" || bad "F4 backslashes doubled in the history file"

if [ -z "$FISH" ]; then
    skip "F5 face loads without errors, functions defined"
    skip "F6 fish_postexec recorder remembers the command"
    skip "F7 real fish finds a synced-only command in its history"
    skip "F8 real fish round-trips the backslash command"
    skip "F9 load-time sync seeds fish history from memory"
    skip "F10 nexus_on / nexus_off lifecycle in real fish"
else
    # A fish home whose .nexushell holds the engine + the face.
    FH="$T/fishhome"; mkdir -p "$FH/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$FH/.nexushell/"
    FENV=(env HOME="$FH" XDG_DATA_HOME="$FH/xdg" NEXUSHELL_HOME="$FH/.nexushell")

    # F5 the face loads without errors and defines its functions
    ERR=$("${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish' 2>&1 >/dev/null)
    eq "F5a face loads with empty stderr" "$ERR" ""
    OUT=$("${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; functions -q nexus; and functions -q nexus_on; and functions -q nexus_off; and functions -q _nexus_remember; and echo all-fns-ok')
    eq "F5b nexus / nexus_on / nexus_off / recorder defined" "$OUT" "all-fns-ok"

    # F6 the fish_postexec recorder remembers what ran
    "${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; emit fish_postexec "probe-cmd-xyz"' >/dev/null 2>&1
    grep -q 'probe-cmd-xyz' "$FH/.nexushell/memory.jsonl" && ok "F6 recorder wrote the command to the memory" || bad "F6 recorder wrote the command to the memory"

    # F9 the NEXT load syncs what the recorder remembered into history
    "${FENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish' >/dev/null 2>&1
    [ -f "$FH/xdg/fish/fish_history" ] && grep -q '^- cmd: probe-cmd-xyz$' "$FH/xdg/fish/fish_history" \
        && ok "F9 load-time sync seeded fish history from memory" || bad "F9 load-time sync seeded fish history from memory"

    # F7 real fish accepts an engine-synced history file as its own
    FH2="$T/fishhome2"; mkdir -p "$FH2"
    OUT=$(env HOME="$FH2" XDG_DATA_HOME="$T/xdg" "$FISH" -c 'history search --exact "ls -la"')
    eq "F7 fish history search finds the synced-only command" "$OUT" "ls -la"

    # F8 and the backslash command round-trips through real fish
    OUT=$(env HOME="$FH2" XDG_DATA_HOME="$T/xdg" "$FISH" -c 'history search --exact "grep -r foo C:\Users\test"')
    eq "F8 fish reads the escaped command back exactly" "$OUT" 'grep -r foo C:\Users\test'

    # F10 nexus_on / nexus_off against a fake config.fish, in real fish
    FH3="$T/fishhome3"; mkdir -p "$FH3/.nexushell" "$FH3/.config/fish"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$FH3/.nexushell/"
    printf '# my config\nset -g theme dark\n' > "$FH3/.config/fish/config.fish"
    F3ENV=(env HOME="$FH3" NEXUSHELL_HOME="$FH3/.nexushell")
    "${F3ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on' >/dev/null
    "${F3ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on' >/dev/null
    eq "F10a block added exactly once (idempotent)" "$(grep -c '^# >>> nexushell >>>$' "$FH3/.config/fish/config.fish")" "1"
    [ -n "$(ls "$FH3"/.config/fish/config.fish.nexushell-bak-* 2>/dev/null)" ] && ok "F10b timestamped backup taken" || bad "F10b timestamped backup taken"
    "${F3ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_off' >/dev/null
    eq "F10c block removed cleanly" "$(grep -c 'nexushell' "$FH3/.config/fish/config.fish")" "0"
    grep -q 'set -g theme dark' "$FH3/.config/fish/config.fish" && ok "F10d the rest of config.fish untouched" || bad "F10d the rest of config.fish untouched"
    printf '# >>> nexushell >>>\norphan\n' >> "$FH3/.config/fish/config.fish"
    "${F3ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_off' >/dev/null 2>&1; RC=$?
    eq "F10e malformed block: nexus_off refuses" "$RC" "1"
    grep -q 'orphan' "$FH3/.config/fish/config.fish" && ok "F10f malformed block left untouched" || bad "F10f malformed block left untouched"
    "${F3ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on' >/dev/null 2>&1; RC=$?
    eq "F10g malformed block: nexus_on refuses" "$RC" "1"

    # F11 the wizard rides in the face when venv-wizard.fish is beside it
    FH4="$T/fishhome4"; mkdir -p "$FH4/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$FH4/.nexushell/"
    F4ENV=(env HOME="$FH4" XDG_DATA_HOME="$FH4/xdg" NEXUSHELL_HOME="$FH4/.nexushell")
    ERR=$("${F4ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish' 2>&1 >/dev/null)
    eq "F11a face loads clean with the wizard beside it" "$ERR" ""
    OUT=$("${F4ENV[@]}" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; functions -q venv; and functions -q list; and functions -q venvls; and functions -q venvrm; and echo wizard-ok')
    eq "F11b venv / list / venvls / venvrm defined in fish" "$OUT" "wizard-ok"
    # F11c the inherited road: a venv already active when fish launches
    # (VIRTUAL_ENV preset, no fish-side activation) still shows its marker
    OUT=$(env HOME="$FH4" XDG_DATA_HOME="$FH4/xdg" NEXUSHELL_HOME="$FH4/.nexushell" VIRTUAL_ENV="$FH4/.virtualenvs/inheritedone" \
        "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; fish_prompt | string collect')
    case "$OUT" in *"(inheritedone)"*) ok "F11c inherited venv shows its marker in the fish prompt" ;; *) bad "F11c inherited venv shows its marker in the fish prompt"; echo "      got: $OUT" ;; esac
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

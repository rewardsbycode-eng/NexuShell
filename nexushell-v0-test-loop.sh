#!/bin/bash
# NexuShell v0 test loop (MS sandbox). Proves the engine and the bash
# layer at function level against a throwaway HOME. Interactive feel
# (PROMPT_COMMAND capture, Alt+g in a live terminal) is proven on the
# MSI at install - this loop says so and does not claim it.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
export NEXUSHELL_HOME="$T/.nexushell"
py() { python3 "$SRC/nexushell.py" "$@"; }
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }

A="$T/proj-a"; B="$T/proj-b"; mkdir -p "$A" "$B"

# T1 remember + suggest, same folder
py remember "git status" "$A" >/dev/null
eq "T1 suggest finds the remembered command" "$(py suggest --one 'git st' "$A")" "git status"

# T2 ranking: folder match beats raw count
# B holds TWO copies of 'git stash list' (n=2) plus 'git stash show'.
# A holds one 'git status'. Standing in A, the folder-local command
# must win even though B's command has a higher raw count.
py remember "git stash list" "$B" >/dev/null
py remember "git stash show" "$B" >/dev/null
py remember "git stash list" "$B" >/dev/null
eq "T2a standing in A, A's command wins" "$(py suggest --one 'git st' "$A")" "git status"
eq "T2b standing in B, B's command wins" "$(py suggest --one 'git st' "$B")" "git stash list"

# T3 no match -> empty, exit 0
OUT=$(py suggest --one 'zzz' "$A"); RC=$?
eq "T3a no match prints nothing" "$OUT" ""
eq "T3b no match still exits 0" "$RC" "0"

# T4 forget - inside a memory book of the user's own: forget
# refuses on main (the blacklist ruling), so this fixture and the
# T5/T6 fixtures below run with a user book active.
py memory-book new v0book >/dev/null
py memory-book use v0book >/dev/null
py remember "git stash list" "$B" >/dev/null
py remember "git stash show" "$B" >/dev/null
py remember "git stash list" "$B" >/dev/null
py forget "git stash list" >/dev/null
py forget "git stash show" >/dev/null
eq "T4 forgotten command no longer suggested" "$(py suggest --one 'git stash' "$B")" ""

# T5 export -> fresh home -> import round trip (import refuses on
# main too, so the fresh home imports into its own book)
py remember "git status" "$A" >/dev/null
py export "$T/backup.jsonl" >/dev/null
N1=$(py stats | head -1)
export NEXUSHELL_HOME="$T/fresh/.nexushell"
py memory-book new v0book >/dev/null
py memory-book use v0book >/dev/null
py import "$T/backup.jsonl" >/dev/null
N2=$(py stats | head -1)
eq "T5a import restores the entry count" "$N2" "$N1"
eq "T5b suggestion works after import" "$(py suggest --one 'git st' "$A")" "git status"
export NEXUSHELL_HOME="$T/.nexushell"

# T6 a corrupt line never breaks the memory (the active book's file)
echo 'this is not json' >> "$NEXUSHELL_HOME/books/v0book.jsonl"
eq "T6 corrupt line tolerated" "$(py suggest --one 'git st' "$A")" "git status"

# T7 consecutive duplicate stored once (an intervening command first,
# so the pair under test is genuinely consecutive at the tail)
BEFORE=$(py stats | head -1 | grep -o '[0-9]\+' | head -1)
py remember "ls -la" "$A" >/dev/null
py remember "git status" "$A" >/dev/null
py remember "git status" "$A" >/dev/null
AFTER=$(py stats | head -1 | grep -o '[0-9]\+' | head -1)
eq "T7 consecutive duplicates stored once" "$AFTER" "$((BEFORE+2))"

# T8 bash layer: functions load, wizard rides in, Alt+g logic transforms the line
mkdir -p "$T/home/.nexushell"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$T/home/.nexushell/"
OUT=$(HOME="$T/home" NEXUSHELL_HOME="$T/home/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"
  declare -F nexus >/dev/null && echo "nexus-fn ok"
  declare -F list >/dev/null && echo "wizard-list ok"
  declare -F venvrm >/dev/null && echo "wizard-venvrm ok"
  python3 "$HOME/.nexushell/nexushell.py" remember "git status" "$PWD" >/dev/null
  READLINE_LINE="git st"; READLINE_POINT=6
  _nexus_accept
  echo "line: $READLINE_LINE"
')
echo "$OUT" | grep -q "nexus-fn ok"     && ok "T8a nexus command loads"        || bad "T8a nexus command loads"
echo "$OUT" | grep -q "wizard-list ok"  && ok "T8b wizard list rides in"       || bad "T8b wizard list rides in"
echo "$OUT" | grep -q "wizard-venvrm ok" && ok "T8c wizard venvrm rides in"    || bad "T8c wizard venvrm rides in"
echo "$OUT" | grep -q "line: git status" && ok "T8d accept completes the line" || bad "T8d accept completes the line"

# T9 nexus_on / nexus_off against a fake .bashrc
printf '# my bashrc\nexport FOO=1\n' > "$T/home/.bashrc"
HOME="$T/home" NEXUSHELL_HOME="$T/home/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_on >/dev/null; nexus_on >/dev/null'
eq "T9a block added exactly once (idempotent)" "$(grep -c '^# >>> nexushell >>>$' "$T/home/.bashrc")" "1"
[ -n "$(ls "$T/home"/.bashrc.nexushell-bak-* 2>/dev/null)" ] && ok "T9b timestamped backup taken" || bad "T9b timestamped backup taken"
HOME="$T/home" NEXUSHELL_HOME="$T/home/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_off >/dev/null'
eq "T9c block removed cleanly" "$(grep -c 'nexushell' "$T/home/.bashrc")" "0"
grep -q 'export FOO=1' "$T/home/.bashrc" && ok "T9d the rest of .bashrc untouched" || bad "T9d the rest of .bashrc untouched"
printf '# >>> nexushell >>>\norphan\n' >> "$T/home/.bashrc"
HOME="$T/home" NEXUSHELL_HOME="$T/home/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_off >/dev/null 2>&1'; RC=$?
eq "T9e malformed block: nexus_off refuses" "$RC" "1"
grep -q 'orphan' "$T/home/.bashrc" && ok "T9f malformed block left untouched" || bad "T9f malformed block left untouched"

# T10 nexus_on refuses the same malformed block (begin-only, no end)
HOME="$T/home" NEXUSHELL_HOME="$T/home/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_on >/dev/null 2>&1'; RC=$?
eq "T10a malformed block: nexus_on refuses" "$RC" "1"
grep -q 'orphan' "$T/home/.bashrc" && ok "T10b malformed block left untouched by nexus_on" || bad "T10b malformed block left untouched by nexus_on"

# T11 custom NEXUSHELL_HOME is written into the .bashrc block and honoured
H2="$T/home2"; mkdir -p "$H2/custom-nexus"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$H2/custom-nexus/"
printf '# my bashrc\nexport FOO=1\n' > "$H2/.bashrc"
HOME="$H2" NEXUSHELL_HOME="$H2/custom-nexus" bash -c '
  . "$HOME/custom-nexus/nexushell.bash"; nexus_on >/dev/null'
grep -q "NEXUSHELL_HOME/nexushell.bash" "$H2/.bashrc" && ok "T11a block points at custom NEXUSHELL_HOME" || bad "T11a block points at custom NEXUSHELL_HOME"
OUT=$(HOME="$H2" bash -c 'unset NEXUSHELL_HOME; . "$HOME/.bashrc"; echo "$NEXUSHELL_HOME"')
eq "T11b fresh shell resolves custom home" "$OUT" "$H2/custom-nexus"

# T12 relative export path (no directory component) writes the file
REL="$T/rel"; mkdir -p "$REL"
( cd "$REL" && NEXUSHELL_HOME="$T/.nexushell" python3 "$SRC/nexushell.py" export "backup-rel.jsonl" >/dev/null )
[ -f "$REL/backup-rel.jsonl" ] && ok "T12 relative export path writes the file" || bad "T12 relative export path writes the file"

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed"
rm -rf "$T"
[ "$FAIL" = "0" ]

#!/bin/bash
# NexuShell Phases 5+6 test loop (MS sandbox). Proves per-project
# command books (Phase 5) and the public polish (Phase 6: the
# activation mark, install.sh, uninstall.sh) against throwaway
# HOMEs. Fish checks run against a real fish binary when one is on
# PATH; without one they are marked NOT RUN, never passed silently.
SRC="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d)
export NEXUSHELL_HOME="$T/.nexushell"
py() { python3 "$SRC/nexushell.py" "$@"; }
FISH=$(command -v fish || true)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1 (no fish binary)"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }

PROJ="$T/proj"; OTHER="$T/other"; THIRD="$T/third"; EMPTYBOOK="$T/emptybook"
mkdir -p "$PROJ" "$OTHER" "$THIRD" "$EMPTYBOOK"
cat > "$PROJ/.nexushell-book" << 'EOF'
# the project's own commands

make deploy
make test
# a comment line
make deploy-extra
zzz unrelated
EOF
printf '# nothing here\n\n' > "$EMPTYBOOK/.nexushell-book"

# P1 book commands are suggested in their folder before ever typed
eq "P1 book commands suggested, in book order" \
   "$(py suggest 'make' "$PROJ")" \
   "$(printf 'make deploy\nmake test\nmake deploy-extra')"

# P2 --one takes the first matching book command
eq "P2 suggest --one from the book" "$(py suggest --one 'make' "$PROJ")" "make deploy"

# P3 book order preserved under a narrower prefix
eq "P3 narrower prefix keeps book order" \
   "$(py suggest 'make d' "$PROJ")" \
   "$(printf 'make deploy\nmake deploy-extra')"

# P4 a command both remembered and in the book appears once,
# at its remembered (folder-local) place
py remember "make test" "$PROJ" >/dev/null
eq "P4a remembered + book command appears once" \
   "$(py suggest 'make' "$PROJ" | grep -c '^make test$')" "1"
eq "P4b remembered-local first, then book order" \
   "$(py suggest 'make' "$PROJ")" \
   "$(printf 'make test\nmake deploy\nmake deploy-extra')"

# P5 nexus book prints the book: comments and blank lines skipped
eq "P5 book prints commands, comments/blanks skipped" \
   "$(py book "$PROJ")" \
   "$(printf 'make deploy\nmake test\nmake deploy-extra\nzzz unrelated')"

# P6 a book does not leak into a folder that has none
eq "P6 no book in this folder, no book suggestions" \
   "$(py suggest 'zzz' "$OTHER")" ""

# P7 nexus book with no book: the plain line, exit 0
eq "P7a no-book line" "$(py book "$OTHER")" "book: no book in $OTHER"
py book "$OTHER" >/dev/null; RC=$?
eq "P7b no-book exit code" "$RC" "0"
eq "P7c comments-only book counts as no book" \
   "$(py book "$EMPTYBOOK")" "book: no book in $EMPTYBOOK"

# P8 no-book behavior unchanged by an unrelated folder's book
H2="$T/home2"
NEXUSHELL_HOME="$H2/.nexushell" py remember "git status" "$OTHER" >/dev/null
NEXUSHELL_HOME="$H2/.nexushell" py remember "git stash" "$OTHER" >/dev/null
R1=$(NEXUSHELL_HOME="$H2/.nexushell" py suggest 'git' "$OTHER")
printf 'git zebra\n' > "$THIRD/.nexushell-book"
R2=$(NEXUSHELL_HOME="$H2/.nexushell" py suggest 'git' "$OTHER")
eq "P8a suggestions identical with an unrelated book present" "$R2" "$R1"
case "$R2" in *"git zebra"*) bad "P8b unrelated book does not leak" ;; *) ok "P8b unrelated book does not leak" ;; esac

# P9 the activation card: bash nexus_on prints it (the mark opens
# it, the COMMANDS.md pointer closes it); nexus_off never prints it
H3="$T/home3"; mkdir -p "$H3/.nexushell"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$H3/.nexushell/"
printf '# my bashrc\n' > "$H3/.bashrc"
OUT=$(HOME="$H3" NEXUSHELL_HOME="$H3/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_on')
case "$OUT" in *"A product of MathSphere Nexus"*) ok "P9a bash nexus_on prints the mark (the card opens with it)" ;; *) bad "P9a bash nexus_on prints the mark (the card opens with it)" ;; esac
case "$OUT" in *"NexuShell Activated"*) ok "P9b bash nexus_on prints the activation card" ;; *) bad "P9b bash nexus_on prints the activation card" ;; esac
eq "P9c bash card final line is the COMMANDS.md pointer" \
   "$(printf '%s' "$OUT" | tail -n 1)" "Every command is listed in COMMANDS.md."
OUT=$(HOME="$H3" NEXUSHELL_HOME="$H3/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"; nexus_off')
case "$OUT" in *"A product of MathSphere Nexus"*) bad "P9d bash nexus_off does not print the mark" ;; *) ok "P9d bash nexus_off does not print the mark" ;; esac

# P10 the activation card in real fish
if [ -n "$FISH" ]; then
    H4="$T/home4"; mkdir -p "$H4/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$H4/.nexushell/"
    OUT=$(HOME="$H4" NEXUSHELL_HOME="$H4/.nexushell" "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on')
    case "$OUT" in *"A product of MathSphere Nexus"*) ok "P10a fish nexus_on prints the mark (the card opens with it)" ;; *) bad "P10a fish nexus_on prints the mark (the card opens with it)" ;; esac
    case "$OUT" in *"NexuShell Activated"*) ok "P10b fish nexus_on prints the activation card" ;; *) bad "P10b fish nexus_on prints the activation card" ;; esac
    eq "P10c fish card final line is the COMMANDS.md pointer" \
       "$(printf '%s' "$OUT" | tail -n 1)" "Every command is listed in COMMANDS.md."
else
    skip "P10a fish nexus_on prints the mark"
    skip "P10b fish nexus_on prints the activation card"
    skip "P10c fish card final line is the COMMANDS.md pointer"
fi

# P11 install.sh end to end, with a pre-existing memory it must not touch
H5="$T/home5"; mkdir -p "$H5/.nexushell"
printf '# my bashrc\n' > "$H5/.bashrc"
NEXUSHELL_HOME="$H5/.nexushell" python3 "$SRC/nexushell.py" remember "sentinel command" "$PROJ" >/dev/null
MEMHASH_BEFORE=$(sha256sum "$H5/.nexushell/memory.jsonl" | cut -d' ' -f1)
OUT=$(cd "$SRC" && HOME="$H5" NEXUSHELL_HOME="$H5/.nexushell" bash install.sh)
[ -f "$H5/.nexushell/nexushell.py" ] && [ -f "$H5/.nexushell/nexushell.bash" ] \
    && ok "P11a install lands the engine and the bash face" || bad "P11a install lands the engine and the bash face"
[ -f "$H5/.nexushell/nexushell.fish" ] && [ -f "$H5/.nexushell/venv-wizard.sh" ] \
    && [ -f "$H5/.nexushell/venv-wizard.fish" ] \
    && ok "P11b install lands the fish face and both wizards" || bad "P11b install lands the fish face and both wizards"
eq "P11c block added to .bashrc exactly once" \
   "$(grep -c '^# >>> nexushell >>>$' "$H5/.bashrc")" "1"
case "$OUT" in *"A product of MathSphere Nexus"*) ok "P11d install prints the activation mark" ;; *) bad "P11d install prints the activation mark" ;; esac
eq "P11e closing line" \
   "$(printf '%s' "$OUT" | tail -n 1)" \
   "NexuShell install done - open a new shell and it is ready."
eq "P11f pre-existing memory untouched" \
   "$(sha256sum "$H5/.nexushell/memory.jsonl" | cut -d' ' -f1)" "$MEMHASH_BEFORE"
grep -q '^# my bashrc$' "$H5/.bashrc" && ok "P11g the rest of .bashrc untouched" || bad "P11g the rest of .bashrc untouched"

# P12 install.sh refuses when a file is missing beside it
EMPTY="$T/empty"; mkdir -p "$EMPTY"
cp "$SRC/install.sh" "$EMPTY/"
H6="$T/home6"; mkdir -p "$H6"
HOME="$H6" NEXUSHELL_HOME="$H6/.nexushell" bash "$EMPTY/install.sh" >/dev/null 2>&1; RC=$?
eq "P12a install with a missing file refuses" "$RC" "1"
[ ! -e "$H6/.nexushell" ] && ok "P12b nothing installed on refusal" || bad "P12b nothing installed on refusal"

# P13 uninstall.sh: block removed, everything else remains, nothing deleted
OUT=$(cd "$SRC" && HOME="$H5" NEXUSHELL_HOME="$H5/.nexushell" bash uninstall.sh)
eq "P13a block removed from .bashrc" \
   "$(grep -c '^# >>> nexushell >>>$' "$H5/.bashrc")" "0"
[ -f "$H5/.nexushell/nexushell.py" ] && [ -f "$H5/.nexushell/memory.jsonl" ] \
    && ok "P13b program files and memory remain" || bad "P13b program files and memory remain"
eq "P13c memory still untouched" \
   "$(sha256sum "$H5/.nexushell/memory.jsonl" | cut -d' ' -f1)" "$MEMHASH_BEFORE"
case "$OUT" in *"your hand only"*) ok "P13d uninstall says deleting is your hand only" ;; *) bad "P13d uninstall says deleting is your hand only" ;; esac

# P14 books belong to projects, not the memory: stats and export ignore them
eq "P14a stats counts memory entries only" \
   "$(py stats | head -1)" "entries: 1"
py export "$T/exp.jsonl" >/dev/null
eq "P14b export carries no book-only commands" \
   "$(grep -c 'make deploy' "$T/exp.jsonl")" "0"

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

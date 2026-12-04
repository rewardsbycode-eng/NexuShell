#!/bin/bash
# NexuShell Project Memory & Knowledge test loop (MS sandbox).
# Proves Part 1 (Memory Core): config.json with atomic writes and
# safe fallbacks, memory books (create / switch / isolation /
# delete and the blacklist on main), the exit field recorded by
# the engine and by BOTH faces, the fixed label table and the
# user's stored label outranking it, the knowledge distillation
# with its 3+ known-procedures threshold, and the dataset export
# - deduplicated, counted, and scrubbed (bait secrets go in; none
# come out), Part 5's distill (known procedures written as a
# project book candidate the shipped book machinery reads back),
# and Part 6's training capture (the state machine's refusals,
# the real parser on a fixture typescript, and real recorded
# sessions through both faces).
# Old-format entries (no shell / exit / label) load
# untouched throughout. Nothing here is inferred: every expected
# value is written out in full.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
has()  { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1"; echo "      missing: $3" ;; esac; }
hasnt() { case "$2" in *"$3"*) bad "$1"; echo "      should be absent: $3" ;; *) ok "$1" ;; esac; }

FISH=$(command -v fish || true)
A="$T/proj-a"; mkdir -p "$A"
H="$T/home"; mkdir -p "$H/.nexushell"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" \
   "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$H/.nexushell/"
export NEXUSHELL_HOME="$H/.nexushell"
py() { python3 "$SRC/nexushell.py" "$@"; }
MEM="$NEXUSHELL_HOME/memory.jsonl"

# ---------------------------------------------------------------
# M1 - config: defaults, set/get round trip, plain refusals
# ---------------------------------------------------------------
OUT=$(py config)
has "M1a config prints its source file" "$OUT" "config.json"
has "M1b default capture_cap_kb is 64" "$OUT" "capture_cap_kb: 64"
has "M1c default station_port is 8765" "$OUT" "station_port: 8765"
has "M1d password hash starts unset" "$OUT" "station_password_hash: (not set)"
py config set capture_cap_kb 128 >/dev/null
eq "M1e set/get round trip" "$(py config get capture_cap_kb)" "128"
py config set station_port 9999 >/dev/null
eq "M1f station_port round trip" "$(py config get station_port)" "9999"
py config set station_password_hash abc >/dev/null 2>&1; RC=$?
eq "M1g the password hash is refused from config set" "$RC" "1"
py config set capture_cap_kb abc >/dev/null 2>&1; RC=$?
eq "M1h a non-integer value is refused" "$RC" "1"
py config set capture_cap_kb -5 >/dev/null 2>&1; RC=$?
eq "M1i a non-positive value is refused" "$RC" "1"
py config get nosuchkey >/dev/null 2>&1; RC=$?
eq "M1j an unknown key is refused" "$RC" "1"
eq "M1k refused sets changed nothing" "$(py config get capture_cap_kb)" "128"

# ---------------------------------------------------------------
# M2 - a corrupt config falls back to defaults; the tool starts
# ---------------------------------------------------------------
printf 'this is not json' > "$NEXUSHELL_HOME/config.json"
OUT=$(py config); RC=$?
eq "M2a config exits 0 on a corrupt file" "$RC" "0"
has "M2b the corrupt file falls back to defaults" "$OUT" "capture_cap_kb: 64"
eq "M2c the memory still works" "$(py stats | head -1)" "entries: 0"
printf '{"capture_cap_kb": "wide", "station_port": 70000}' > "$NEXUSHELL_HOME/config.json"
OUT=$(py config)
has "M2d invalid values fall back per key" "$OUT" "station_port: 8765"
rm -f "$NEXUSHELL_HOME/config.json"

# ---------------------------------------------------------------
# M3 - memory books: create, switch, isolation
# ---------------------------------------------------------------
py remember "git status" "$A" bash 0 >/dev/null
py memory-book new coders >/dev/null
OUT=$(py memory-book list)
has "M3a list shows main" "$OUT" "main: 1 entries"
has "M3b list shows the new book" "$OUT" "coders: 0 entries"
has "M3c list marks main active" "$OUT" "main: 1 entries (active)"
py memory-book new coders >/dev/null 2>&1; RC=$?
eq "M3d creating an existing book refuses" "$RC" "1"
py memory-book new main >/dev/null 2>&1; RC=$?
eq "M3e the reserved name main refuses" "$RC" "1"
py memory-book new 'bad name' >/dev/null 2>&1; RC=$?
eq "M3f an invalid name refuses" "$RC" "1"
OUT=$(py memory-book use coders)
has "M3g use prints the switch with both counts" "$OUT" \
    'active memory book: "main" (1 entries) -> "coders" (0 entries)'
py remember "pytest -q" "$A" bash 0 >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
py remember "pytest -q" "$A" bash 1 >/dev/null
eq "M3h the book holds its own entries" "$(py stats | head -1)" "entries: 3"
eq "M3i main's command does not suggest from the book" \
   "$(py suggest --one 'git st' "$A")" ""
eq "M3j the book's command suggests from the book" \
   "$(py suggest --one 'pytest' "$A")" "pytest -q"
py memory-book use main >/dev/null
eq "M3k back on main, its count is untouched" "$(py stats | head -1)" "entries: 1"
eq "M3l the book's command does not suggest from main" \
   "$(py suggest --one 'pytest' "$A")" ""

# ---------------------------------------------------------------
# M4 - delete: refuses main, refuses the active book, works else
# ---------------------------------------------------------------
py memory-book delete main >/dev/null 2>&1; RC=$?
eq "M4a deleting main refuses (blacklist)" "$RC" "1"
py memory-book use coders >/dev/null
py memory-book delete coders >/dev/null 2>&1; RC=$?
eq "M4b deleting the active book refuses" "$RC" "1"
py memory-book use main >/dev/null
OUT=$(py memory-book delete coders)
has "M4c deleting a user book reports it" "$OUT" 'deleted memory book "coders" (3 entries)'
py memory-book delete coders >/dev/null 2>&1; RC=$?
eq "M4d deleting a missing book refuses" "$RC" "1"

# ---------------------------------------------------------------
# M5 - the blacklist on main: forget, tag, import refuse; the
# same operations work in a user's book; recording still learns
# ---------------------------------------------------------------
py forget "git status" >/dev/null 2>&1; RC=$?
eq "M5a forget refuses on main" "$RC" "1"
eq "M5b the refused forget changed nothing" "$(py stats | head -1)" "entries: 1"
py tag "git status" vcs >/dev/null 2>&1; RC=$?
eq "M5c tag refuses on main" "$RC" "1"
py export "$T/main-export.jsonl" >/dev/null
py import "$T/main-export.jsonl" >/dev/null 2>&1; RC=$?
eq "M5d import refuses on main" "$RC" "1"
py memory-book new work >/dev/null
py memory-book use work >/dev/null
py import "$T/main-export.jsonl" >/dev/null
eq "M5e import works into a user book" "$(py stats | head -1)" "entries: 1"
OUT=$(py tag "git status" vcs)
has "M5f tag works in a user book" "$OUT" 'tagged 1 entr(ies) as "vcs"'
OUT=$(py forget "git status")
has "M5g forget works in a user book" "$OUT" "forgot 1 entr(ies)"
eq "M5h the book is empty after forget" "$(py stats | head -1)" "entries: 0"
py memory-book use main >/dev/null
py remember "ls -la" "$A" bash 0 >/dev/null
eq "M5i recording on main still learns (append is not a change)" \
   "$(py stats | head -1)" "entries: 2"

# ---------------------------------------------------------------
# M6 - a corrupt active-book file falls back to main, noticed
# ---------------------------------------------------------------
printf 'nosuchbook\n' > "$NEXUSHELL_HOME/active-book"
OUT=$(py stats 2>"$T/stderr.txt"); RC=$?
eq "M6a stats still runs (exit 0)" "$RC" "0"
eq "M6b the fallback reads main" "$(echo "$OUT" | head -1)" "entries: 2"
has "M6c the fallback is noticed on stderr" "$(cat "$T/stderr.txt")" "using \"main\""
rm -f "$NEXUSHELL_HOME/active-book"

# ---------------------------------------------------------------
# M7 - the exit field: engine, then both faces for real
# ---------------------------------------------------------------
py memory-book new exits >/dev/null
py memory-book use exits >/dev/null
py remember "make build" "$A" bash 0 >/dev/null
py remember "make clean" "$A" bash 2 >/dev/null
py remember "make test" "$A" bash >/dev/null
grep -q '"cmd": "make build".*"exit": 0' "$NEXUSHELL_HOME/books/exits.jsonl" \
    && ok "M7a exit 0 is recorded" || bad "M7a exit 0 is recorded"
grep -q '"cmd": "make clean".*"exit": 2' "$NEXUSHELL_HOME/books/exits.jsonl" \
    && ok "M7b a nonzero exit is recorded" || bad "M7b a nonzero exit is recorded"
grep '"cmd": "make test"' "$NEXUSHELL_HOME/books/exits.jsonl" | grep -q 'exit' \
    && bad "M7c no exit argument stores no field" || ok "M7c no exit argument stores no field"
py remember "make build" "$A" bash notanumber >/dev/null
grep -q '"cmd": "make build".*"exit": "notanumber"' "$NEXUSHELL_HOME/books/exits.jsonl" \
    && bad "M7d an unparseable exit is never stored" || ok "M7d an unparseable exit is never stored"

HB="$T/home-bash"; mkdir -p "$HB/.nexushell"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$HB/.nexushell/"
HOME="$HB" NEXUSHELL_HOME="$HB/.nexushell" bash -c '
  . "$HOME/.nexushell/nexushell.bash"
  history -s "probe-bash-fail"; false; _nexus_remember
  history -s "probe-bash-ok"; true; _nexus_remember
' >/dev/null 2>&1
grep -q '"cmd": "probe-bash-fail".*"exit": 1' "$HB/.nexushell/memory.jsonl" \
    && ok "M7e the bash face records the failing exit" || bad "M7e the bash face records the failing exit"
grep -q '"cmd": "probe-bash-ok".*"exit": 0' "$HB/.nexushell/memory.jsonl" \
    && ok "M7f the bash face records the passing exit" || bad "M7f the bash face records the passing exit"

if [ -n "$FISH" ]; then
    HF="$T/home-fish"; mkdir -p "$HF/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$HF/.nexushell/"
    env HOME="$HF" NEXUSHELL_HOME="$HF/.nexushell" XDG_DATA_HOME="$T/xdg-fish" \
        "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; false; emit fish_postexec "probe-fish-fail"; true; emit fish_postexec "probe-fish-ok"' >/dev/null 2>&1
    grep -q '"cmd": "probe-fish-fail".*"exit": 1' "$HF/.nexushell/memory.jsonl" \
        && ok "M7g the fish face records the failing exit" || bad "M7g the fish face records the failing exit"
    grep -q '"cmd": "probe-fish-ok".*"exit": 0' "$HF/.nexushell/memory.jsonl" \
        && ok "M7h the fish face records the passing exit" || bad "M7h the fish face records the passing exit"
else
    skip "M7g the fish face records the failing exit (no fish binary)"
    skip "M7h the fish face records the passing exit (no fish binary)"
fi
py memory-book use main >/dev/null
py memory-book delete exits >/dev/null

# ---------------------------------------------------------------
# M8 - labels: the fixed table, and the stored label outranks it
# (read back through the dataset, where labels are data)
# ---------------------------------------------------------------
py memory-book new labels >/dev/null
py memory-book use labels >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "pytest -q" "$A" bash 0 >/dev/null
py remember "frobnicate --hard" "$A" bash 0 >/dev/null
py remember "ssh example-host" "$A" bash 0 >/dev/null
py dataset labels "$T/labels.jsonl" >/dev/null
BODY=$(cat "$T/labels.jsonl")
has "M8a git commands are labelled git" "$BODY" '"cmd": "git status", "project": "'"$A"'", "label": "git"'
has "M8b pytest is labelled build-test" "$BODY" '"cmd": "pytest -q", "project": "'"$A"'", "label": "build-test"'
has "M8c an unknown command is labelled other" "$BODY" '"label": "other"'
has "M8d ssh is labelled network" "$BODY" '"label": "network"'
py tag "git status" vcs >/dev/null
py dataset labels "$T/labels2.jsonl" >/dev/null
has "M8e the stored label beats the table" "$(cat "$T/labels2.jsonl")" '"cmd": "git status", "project": "'"$A"'", "label": "vcs"'

# ---------------------------------------------------------------
# M9 - knowledge: sections, and the 3+ known-procedures threshold
# (make test reaches exactly 3 here and must appear; the stored
#  label rides along on git status, also at 3 with M8's entry)
# ---------------------------------------------------------------
py remember "make test" "$A" bash 0 >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
OUT=$(py knowledge)
has "M9a knowledge names the book" "$OUT" 'knowledge: memory book "labels"'
has "M9b knowledge sections by folder" "$OUT" "$A"
has "M9c known procedures are a section" "$OUT" "Known procedures (3+ runs in a project):"
has "M9d a 3x command is a known procedure" "$OUT" "3x  make test"
hasnt "M9e a 2x command is not a known procedure" "$OUT" "2x  git status  ($A)"
has "M9h the stored label leads knowledge's top labels" "$OUT" "3x  vcs"
OUT=$(py knowledge --book main)
has "M9f --book reads a non-active book" "$OUT" 'knowledge: memory book "main"'
py knowledge --book nosuch >/dev/null 2>&1; RC=$?
eq "M9g --book on a missing book refuses" "$RC" "1"

# ---------------------------------------------------------------
# M10 - dataset: dedupe with counts, ok/failed from exit, the
# mandatory scrub (bait in, nothing out), no overwriting
# ---------------------------------------------------------------
py memory-book use main >/dev/null
py memory-book delete labels >/dev/null
py memory-book delete work >/dev/null
py memory-book new train >/dev/null
py memory-book use train >/dev/null
py remember "deploy --password hunter2" "$A" bash 0 >/dev/null
py remember "curl -H \"Authorization: Bearer abcdef0123456789\" https://x.test" "$A" bash 0 >/dev/null
py remember "API_KEY=supersecretvalue make" "$A" bash 1 >/dev/null
py remember "deploy --password hunter2" "$A" bash 1 >/dev/null
py remember "run --token abcdef0123456789abcdef0123456789abcdef01" "$A" bash 0 >/dev/null
OUT=$(py dataset train "$T/train.jsonl")
has "M10a the dataset reports its scrub count" "$OUT" "scrubbed of secrets"
BODY=$(cat "$T/train.jsonl")
has "M10b the meta header leads" "$(head -1 "$T/train.jsonl")" '"meta": true'
has "M10c the meta states the raw-material limit" "$BODY" "intent pairing is the trainer's next step"
hasnt "M10d the --password value never reaches the file" "$BODY" "hunter2"
hasnt "M10e the Bearer token never reaches the file" "$BODY" "abcdef0123456789\""
hasnt "M10f the KEY= value never reaches the file" "$BODY" "supersecretvalue"
hasnt "M10g the long token never reaches the file" "$BODY" "abcdef0123456789abcdef0123456789abcdef01"
has "M10h REDACTED stands where secrets were" "$BODY" "REDACTED"
has "M10i duplicates dedupe with their count" "$BODY" '"cmd": "deploy --password REDACTED", "project": "'"$A"'", "label": "other", "shells": ["bash"], "count": 2, "ok": 1, "failed": 1'
SCRUBBED=$(echo "$OUT" | grep -o '([0-9]* scrubbed' | grep -o '[0-9]*')
[ "$SCRUBBED" -ge 3 ] && ok "M10j at least three lines were scrubbed" || bad "M10j at least three lines were scrubbed"
py dataset train "$T/train.jsonl" >/dev/null 2>&1; RC=$?
eq "M10k an existing dataset path is never overwritten" "$RC" "1"
OUT=$(py dataset "$A" "$T/byfolder.jsonl")
has "M10l a folder scope reads the active book" "$OUT" "wrote 4 entries"
py dataset nosuchthing "$T/x.jsonl" >/dev/null 2>&1; RC=$?
eq "M10m a scope that is neither book nor folder refuses" "$RC" "1"
grep -q 'hunter2' "$NEXUSHELL_HOME/books/train.jsonl" \
    && ok "M10n the stored memory is NOT scrubbed (verbatim keeping)" || bad "M10n the stored memory is NOT scrubbed (verbatim keeping)"
py remember "curl -H 'Authorization: Bearer quotedsecret99' https://x.test" "$A" bash 0 >/dev/null
py dataset train "$T/train2.jsonl" >/dev/null
BODY2=$(cat "$T/train2.jsonl")
has "M10o a quoted Bearer token keeps its closing quote" "$BODY2" "Bearer REDACTED'"
hasnt "M10p the quoted Bearer secret never reaches the file" "$BODY2" "quotedsecret99"

# ---------------------------------------------------------------
# M11 - an old-format fixture (no shell, no exit, no label)
# loads in stats and knowledge, untouched
# ---------------------------------------------------------------
py memory-book use main >/dev/null
py memory-book delete train >/dev/null
cat > "$MEM" << 'EOF'
{"v": 1, "kind": "nexushell-memory"}
{"cmd": "git status", "cwd": "/old", "ts": 100}
{"cmd": "git status", "cwd": "/old", "ts": 200}
{"cmd": "ls -la", "cwd": "/old", "ts": 300}
EOF
eq "M11a old entries count in stats" "$(py stats | head -1)" "entries: 3"
OUT=$(py knowledge)
has "M11b old entries distill in knowledge" "$OUT" "knowledge: memory book \"main\" (3 entries)"
has "M11c old entries get table labels at read" "$OUT" "git"
eq "M11d the old file is byte-identical after reads" \
   "$(grep -c 'exit\|label' "$MEM")" "0"

# ---------------------------------------------------------------
# M12 - per-book Arbiter: a seal in a user book lives in
# arbiter/<book>/ and main's store is untouched by it
# ---------------------------------------------------------------
py memory-book new sealed >/dev/null
py memory-book use sealed >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py seal >/dev/null
[ -f "$NEXUSHELL_HOME/arbiter/sealed/seal.json" ] \
    && ok "M12a a named book seals into arbiter/<book>/" || bad "M12a a named book seals into arbiter/<book>/"
[ ! -f "$NEXUSHELL_HOME/arbiter/seal.json" ] \
    && ok "M12b main's Arbiter store was not touched" || bad "M12b main's Arbiter store was not touched"
eq "M12c verify matches inside the book" "$(py verify)" "verify: MATCH (1 entries)"
py memory-book use main >/dev/null
py memory-book delete sealed >/dev/null
[ ! -d "$NEXUSHELL_HOME/arbiter/sealed" ] \
    && ok "M12d deleting a book removes its Arbiter data" || bad "M12d deleting a book removes its Arbiter data"

# ---------------------------------------------------------------
# M13 - distill: a folder's known procedures become a project
# book candidate in the book's own format (header comments the
# reader ignores), all four refusals refuse, and the shipped
# book machinery reads the candidate back and offers from it
# ---------------------------------------------------------------
py memory-book new distill >/dev/null
py memory-book use distill >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "make test" "$A" bash 0 >/dev/null
py remember "git status" "$A" bash 0 >/dev/null
py remember "ls -la" "$A" bash 0 >/dev/null
B="$T/proj-b"; mkdir -p "$B"
py remember "one-off thing" "$B" bash 0 >/dev/null
OUT=$(py distill "$A" "$T/candidate.book")
has "M13a distill reports the write and its source book" "$OUT" \
    'known procedure(s) from memory book "distill"'
has "M13b distill prints the procedures with counts" "$OUT" "3x  make test"
has "M13c distill prints the verbatim notice" "$OUT" "no scrub is applied"
BODY=$(cat "$T/candidate.book")
has "M13d the header marks it machine-distilled" "$(head -1 "$T/candidate.book")" \
    "# machine-distilled by nexus distill"
has "M13e the candidate holds a known procedure" "$BODY" "git status"
hasnt "M13f a 1x command is not distilled" "$BODY" "ls -la"
py distill "$A" "$T/candidate.book" >/dev/null 2>&1; RC=$?
eq "M13g an existing path is never overwritten" "$RC" "1"
py distill "$A" "$T/no-such-dir/candidate.book" >/dev/null 2>&1; RC=$?
eq "M13h a missing parent folder refuses" "$RC" "1"
py distill "$T/never-used" "$T/other.book" >/dev/null 2>&1; RC=$?
eq "M13i a folder with no entries refuses" "$RC" "1"
OUT=$(py distill "$B" "$T/b.book" 2>&1); RC=$?
eq "M13j entries but no known procedures refuses" "$RC" "1"
has "M13k the refusal names the threshold" "$OUT" "3 or more times"
mkdir -p "$T/distillproj"
cp "$T/candidate.book" "$T/distillproj/.nexushell-book"
py memory-book new readback >/dev/null
py memory-book use readback >/dev/null
OUT=$(py book "$T/distillproj")
has "M13l nexus book prints the distilled procedures" "$OUT" "make test"
hasnt "M13m the header comments are not commands" "$OUT" "machine-distilled"
eq "M13n suggest offers a distilled procedure" \
   "$(py suggest --one 'make' "$T/distillproj")" "make test"
py memory-book use main >/dev/null
py memory-book delete distill >/dev/null
py memory-book delete readback >/dev/null

# ---------------------------------------------------------------
# M14 - capture (Part 6): the state machine's refusals headless,
# the real parser on a generated fixture typescript, and real
# recorded sessions end to end through both faces - the bash
# face ended by `nexus capture off` and by a plain exit, the
# fish face likewise - with the plain memory remembering inside
# the session exactly as usual.
# ---------------------------------------------------------------
eq "M14a capture status starts off" "$(py capture status)" "capture: off"
py capture off >/dev/null 2>&1; RC=$?
eq "M14b capture off with none on refuses" "$RC" "1"
py capture on 'bad name' >/dev/null 2>&1; RC=$?
eq "M14c a bad dataset name refuses" "$RC" "1"
OUT=$(py capture on sess1)
has "M14d begin prints ON with the dataset path" "$OUT" 'capture: ON - dataset "sess1"'
has "M14e begin prints the output cap" "$OUT" "output cap: 64 KB per entry"
has "M14f begin prints the full-screen limit" "$OUT" "full-screen programs (vim, top, htop, less)"
[ -f "$NEXUSHELL_HOME/capture.json" ] && [ -f "$NEXUSHELL_HOME/datasets/sess1.jsonl" ] \
    && ok "M14g begin writes the state and the empty dataset" || bad "M14g begin writes the state and the empty dataset"
OUT=$(py capture on other 2>&1); RC=$?
eq "M14h a second capture on refuses" "$RC" "1"
has "M14i the refusal names the live capture" "$OUT" 'dataset "sess1"'
OUT=$(py capture status)
has "M14j status while on names the dataset" "$OUT" 'capture: ON - dataset "sess1"'
OUT=$(py capture off)
has "M14k off finalizes (no session: empty, and says so)" "$OUT" "no recorded session was found"
eq "M14l status after off is off" "$(py capture status)" "capture: off"
[ ! -f "$NEXUSHELL_HOME/capture.json" ] \
    && ok "M14m finalize clears the state file" || bad "M14m finalize clears the state file"
py capture on sess1 >/dev/null 2>&1; RC=$?
eq "M14n an existing dataset name refuses" "$RC" "1"

python3 - "$T/fixture.typescript" <<'PYEOF'
import sys
cap = 64 * 1024
seg = []
seg.append('@@NXCAP@@ exit=0 cwd=/proj @@\nNXCAP> echo cap-one\ncap-one-output\n')
seg.append('@@NXCAP@@ exit=0 cwd=/proj @@\nNXCAP> false\n')
seg.append('@@NXCAP@@ exit=1 cwd=/proj @@\nNXCAP> vim bait.txt\n\x1b[?1049h\x1b[2Jbait\x1b[?1049l\n')
seg.append('@@NXCAP@@ exit=0 cwd=/proj @@\nNXCAP> big-output\n' + 'x' * (cap + 5000) + '\n')
seg.append('@@NXCAP@@ exit=0 cwd=/proj @@\nNXCAP> exit\n')
open(sys.argv[1], 'w', encoding='utf-8').write(''.join(seg))
PYEOF
py capture _parse "$T/fixture.typescript" parsed1 >/dev/null; RC=$?
eq "M14o the parser runs on a fixture (exit 0)" "$RC" "0"
DS="$NEXUSHELL_HOME/datasets/parsed1.jsonl"
python3 - "$DS" <<'PYEOF' && ok "M14p the fixture parses to 4 entries with outputs, exits, flag, cap" || bad "M14p the fixture parses to 4 entries with outputs, exits, flag, cap"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert len(rows) == 4, len(rows)
assert rows[0]["cmd"] == "echo cap-one" and rows[0]["output"] == "cap-one-output"
assert rows[0]["exit"] == 0 and rows[0]["clean"] is True and rows[0]["seq"] == 1
assert rows[0]["cwd"] == "/proj"
assert rows[1]["cmd"] == "false" and rows[1]["exit"] == 1
assert rows[2]["clean"] is False and "not cleanly captured" in rows[2]["output"]
assert rows[3]["capped"] is True and "capped at" in rows[3]["output"]
assert len(rows[3]["output"].encode()) <= 64 * 1024 + 128
PYEOF
py capture _parse "$T/fixture.typescript" parsed1 >/dev/null 2>&1; RC=$?
eq "M14q parsing over a filled dataset refuses" "$RC" "1"

SCRIPTBIN=$(command -v script || true)
if [ -n "$SCRIPTBIN" ]; then
    HC="$T/home-cap"; mkdir -p "$HC/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/venv-wizard.sh" "$HC/.nexushell/"
    printf 'echo cap-hello\nfalse\nprintf "\\033[?1049hFAKE\\033[?1049l"\nnexus capture off\n' > "$T/cap-input.txt"
    HOME="$HC" NEXUSHELL_HOME="$HC/.nexushell" bash -c '
        . "$HOME/.nexushell/nexushell.bash"
        cd "$1"
        nexus capture on e2e
        nexus capture status
    ' _ "$A" < "$T/cap-input.txt" > "$T/cap-out.txt" 2>&1
    has "M14r the face session finalizes on capture off" "$(cat "$T/cap-out.txt")" 'capture: OFF - dataset "e2e": 3 entries'
    eq "M14s status after the session is off" \
       "$(HOME="$HC" NEXUSHELL_HOME="$HC/.nexushell" python3 "$SRC/nexushell.py" capture status)" "capture: off"
    python3 - "$HC/.nexushell/datasets/e2e.jsonl" "$A" <<'PYEOF' && ok "M14t the bash dataset holds output, the failing exit, the TUI flag" || bad "M14t the bash dataset holds output, the failing exit, the TUI flag"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert len(rows) == 3, len(rows)
assert rows[0]["cmd"] == "echo cap-hello" and rows[0]["output"] == "cap-hello"
assert rows[0]["exit"] == 0 and rows[0]["shell"] == "bash" and rows[0]["cwd"] == sys.argv[2]
assert rows[1]["cmd"] == "false" and rows[1]["exit"] == 1
assert rows[2]["clean"] is False and "not cleanly captured" in rows[2]["output"]
PYEOF
    grep -q '"cmd": "echo cap-hello".*"exit": 0' "$HC/.nexushell/memory.jsonl" \
        && ok "M14u the plain memory remembered inside the session (no outputs there)" \
        || bad "M14u the plain memory remembered inside the session (no outputs there)"
    printf 'echo via-exit\nexit\n' > "$T/cap-input2.txt"
    HOME="$HC" NEXUSHELL_HOME="$HC/.nexushell" bash -c '
        . "$HOME/.nexushell/nexushell.bash"
        cd "$1"
        nexus capture on e2eb
    ' _ "$A" < "$T/cap-input2.txt" > "$T/cap-out2.txt" 2>&1
    has "M14v a plain exit also finalizes the dataset" "$(cat "$T/cap-out2.txt")" 'capture: OFF - dataset "e2eb": 1 entries'
    grep -q '"cmd": "echo via-exit", "cwd": "[^"]*", "ts": [0-9]*, "seq": 1, "exit": 0, "output": "via-exit"' "$HC/.nexushell/datasets/e2eb.jsonl" \
        && ok "M14w the exit-ended dataset holds the command and its output" \
        || bad "M14w the exit-ended dataset holds the command and its output"
else
    skip "M14r the face session finalizes on capture off (no script binary)"
    skip "M14s status after the session is off (no script binary)"
    skip "M14t the bash dataset holds output, the failing exit, the TUI flag (no script binary)"
    skip "M14u the plain memory remembered inside the session (no script binary)"
    skip "M14v a plain exit also finalizes the dataset (no script binary)"
    skip "M14w the exit-ended dataset holds the command and its output (no script binary)"
fi

if [ -n "$FISH" ] && [ -n "$SCRIPTBIN" ]; then
    HD="$T/home-capfish"; mkdir -p "$HD/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.fish" "$SRC/venv-wizard.fish" "$HD/.nexushell/"
    printf 'echo fish-cap\nfalse\nnexus capture off\n' > "$T/cap-input-fish.txt"
    HOME="$HD" NEXUSHELL_HOME="$HD/.nexushell" XDG_DATA_HOME="$T/xdg-capfish" timeout 60 \
        "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; cd "$argv[1]"; nexus capture on fishe2e' "$A" \
        < "$T/cap-input-fish.txt" > "$T/cap-out-fish.txt" 2>&1
    has "M14x the fish session finalizes on capture off" "$(cat "$T/cap-out-fish.txt")" 'capture: OFF - dataset "fishe2e": 2 entries'
    python3 - "$HD/.nexushell/datasets/fishe2e.jsonl" <<'PYEOF' && ok "M14y the fish dataset holds the command text, output, and failing exit" || bad "M14y the fish dataset holds the command text, output, and failing exit"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert len(rows) == 2, len(rows)
assert rows[0]["cmd"] == "echo fish-cap" and rows[0]["output"] == "fish-cap"
assert rows[0]["shell"] == "fish" and rows[0]["exit"] == 0
assert rows[1]["cmd"] == "false" and rows[1]["exit"] == 1
PYEOF
else
    skip "M14x the fish session finalizes on capture off (no fish or script binary)"
    skip "M14y the fish dataset holds the command text, output, and failing exit (no fish or script binary)"
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

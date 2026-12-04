#!/bin/bash
# NexuShell hardening test loop. Proves two fixes against a throwaway HOME:
# (1) verify and rollback check the sha256 recorded at seal time, so a
#     tampered sealed copy is caught; (2) new memory files are owner-only.
# Bait cases are the tamper cases; clean cases are the untouched seal.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
export NEXUSHELL_HOME="$T/.nexushell"
MEM="$NEXUSHELL_HOME/memory.jsonl"
ARB="$NEXUSHELL_HOME/arbiter"
py() { python3 "$SRC/nexushell.py" "$@"; }
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }

A="$T/proj-a"; mkdir -p "$A"
umask 002   # a permissive umask, to prove the files do not depend on it

# H1 new files are owner-only whatever the umask
py remember "git status" "$A" >/dev/null
eq "H1a new memory file is 600" "$(stat -c %a "$MEM")" "600"
eq "H1b new memory folder is 700" "$(stat -c %a "$NEXUSHELL_HOME")" "700"
py remember "git log" "$A" >/dev/null
py seal >/dev/null
eq "H1c sealed copy is 600" "$(stat -c %a "$ARB/sealed-memory.jsonl")" "600"
eq "H1d arbiter folder is 700" "$(stat -c %a "$ARB")" "700"

# H2 lock then unlock does not re-widen the file
py lock >/dev/null
eq "H2a locked memory stays 444" "$(stat -c %a "$MEM")" "444"
py unlock >/dev/null
eq "H2b unlocked memory returns to 600, not 644" "$(stat -c %a "$MEM")" "600"

# H3 export keeps the old behaviour: the umask decides
py export "$T/shared.jsonl" >/dev/null
eq "H3 export file follows the umask (664 under umask 002)" "$(stat -c %a "$T/shared.jsonl")" "664"

# H4 clean seal still verifies
eq "H4 clean seal verifies MATCH" "$(py verify)" "verify: MATCH (2 entries)"

# H5 bait: tamper with the sealed copy and the memory identically
printf '%s\n' '{"cmd": "echo forged", "cwd": "/tmp", "ts": 1}' >> "$MEM"
printf '%s\n' '{"cmd": "echo forged", "cwd": "/tmp", "ts": 1}' >> "$ARB/sealed-memory.jsonl"
OUT=$(py verify); RC=$?
case "$OUT" in "verify: SEAL TAMPERED"*) ok "H5a tampered sealed copy is reported" ;; *) bad "H5a tampered sealed copy is reported"; echo "      got: $OUT" ;; esac
[ "$RC" = "1" ] && ok "H5b tampered seal exits 1" || bad "H5b tampered seal exits 1 (got $RC)"
py audit | grep -q 'seal tampered' && ok "H5c the audit log records the tamper" || bad "H5c the audit log records the tamper"

# H6 rollback refuses to restore from a tampered seal and leaves memory alone
BEFORE=$(sha256sum "$MEM" | cut -d' ' -f1)
OUT=$(py rollback 2>&1); RC=$?
[ "$RC" = "1" ] && ok "H6a rollback from a tampered seal exits 1" || bad "H6a rollback from a tampered seal exits 1 (got $RC)"
eq "H6b memory untouched by the refused rollback" "$(sha256sum "$MEM" | cut -d' ' -f1)" "$BEFORE"

# H7 re-sealing repairs it
py seal >/dev/null
eq "H7 a fresh seal verifies MATCH again" "$(py verify)" "verify: MATCH (3 entries)"

# H8 old seal.json without a sha256 still works (old files never break)
python3 - <<PY
import json
p="$ARB/seal.json"; r=json.load(open(p)); r.pop("sha256"); open(p,"w").write(json.dumps(r)+"\n")
PY
eq "H8 old seal.json with no sha256 still verifies" "$(py verify)" "verify: MATCH (3 entries)"

# H9 rollback keeps its pre-rollback copy owner-only
py seal >/dev/null
py remember "git diff" "$A" >/dev/null
py rollback >/dev/null
eq "H9 pre-rollback copy is 600" "$(stat -c %a "$ARB/pre-rollback-memory.jsonl")" "600"

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

#!/bin/bash
# NexuShell Arbiter test loop (MS sandbox). Proves the Arbiter
# commands - seal / verify / lock / unlock / rollback / audit -
# against a throwaway HOME, and that a locked memory refuses to
# change while reads keep working.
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

# A1 audit before anything has happened
eq "A1 audit with no events yet" "$(py audit)" "audit: no events yet"

# A2 verify with no seal refuses, nonzero
OUT=$(py verify); RC=$?
eq "A2a verify with no seal says so" "$OUT" "verify: no seal — run nexus seal first"
[ "$RC" != "0" ] && ok "A2b verify with no seal exits nonzero" || bad "A2b verify with no seal exits nonzero"

# A3 seal on an empty memory
OUT=$(py seal)
echo "$OUT" | grep -qE '^sealed 0 entries \(sha256 [0-9a-f]{12}…\)$' && ok "A3a seal on empty memory" || { bad "A3a seal on empty memory"; echo "      got: $OUT"; }
[ -f "$ARB/sealed-memory.jsonl" ] && [ -f "$ARB/seal.json" ] && ok "A3b snapshot and seal record written" || bad "A3b snapshot and seal record written"
grep -q '"entries": 0' "$ARB/seal.json" && ok "A3c seal record counts 0 entries" || bad "A3c seal record counts 0 entries"

# A4 remember two, seal, verify MATCH
py remember "ls -la" "$A" >/dev/null
py remember "git status" "$A" >/dev/null
OUT=$(py seal)
echo "$OUT" | grep -q '^sealed 2 entries' && ok "A4a seal counts the two entries" || { bad "A4a seal counts the two entries"; echo "      got: $OUT"; }
eq "A4b verify MATCH after seal" "$(py verify)" "verify: MATCH (2 entries)"

# A5 a third command makes verify report CHANGED (+1)
py remember "make tea" "$A" >/dev/null
eq "A5 verify CHANGED with +1 added" "$(py verify)" "verify: CHANGED (+1 added, -0 removed, 3 now vs 2 sealed)"

# A6 lock: remember refuses, the file does not change, reads keep working
eq "A6a lock prints locked" "$(py lock)" "locked"
[ -f "$ARB/LOCK" ] && ok "A6b lock marker exists" || bad "A6b lock marker exists"
eq "A6c memory file is read-only while locked" "$(stat -c %a "$MEM")" "444"
H0=$(sha256sum "$MEM" | awk '{print $1}')
py remember "rm -rf nothing" "$A" >/dev/null 2>&1; RC=$?
[ "$RC" != "0" ] && ok "A6d remember refused while locked" || bad "A6d remember refused while locked"
eq "A6e memory byte-unchanged after refused remember" "$(sha256sum "$MEM" | awk '{print $1}')" "$H0"
eq "A6f suggest still answers while locked" "$(py suggest git "$A")" "git status"
py seal >/dev/null 2>&1; RC=$?
[ "$RC" != "0" ] && ok "A6g seal refused while locked" || bad "A6g seal refused while locked"
py rollback >/dev/null 2>&1; RC=$?
[ "$RC" != "0" ] && ok "A6h rollback refused while locked" || bad "A6h rollback refused while locked"

# A7 unlock restores remembering
eq "A7a unlock prints unlocked" "$(py unlock)" "unlocked"
[ ! -f "$ARB/LOCK" ] && ok "A7b lock marker removed" || bad "A7b lock marker removed"
py remember "echo back" "$A" >/dev/null; RC=$?
[ "$RC" = "0" ] && grep -q 'echo back' "$MEM" && ok "A7c remember works again after unlock" || bad "A7c remember works again after unlock"

# A8 rollback restores the seal and keeps the state it replaced
OUT=$(py rollback)
eq "A8a rollback reports the seal and the kept state" "$OUT" "rolled back to the seal (2 entries); previous state kept as pre-rollback-memory.jsonl"
cmp -s "$MEM" "$ARB/sealed-memory.jsonl" && ok "A8b memory equals the sealed snapshot" || bad "A8b memory equals the sealed snapshot"
[ -f "$ARB/pre-rollback-memory.jsonl" ] && ok "A8c pre-rollback snapshot exists" || bad "A8c pre-rollback snapshot exists"
grep -q 'make tea' "$ARB/pre-rollback-memory.jsonl" && ok "A8d pre-rollback snapshot holds the third command" || bad "A8d pre-rollback snapshot holds the third command"
eq "A8e verify MATCH after rollback" "$(py verify)" "verify: MATCH (2 entries)"

# A9 re-sealing (the pattern's Update) overwrites the record
py remember "fresh cmd" "$A" >/dev/null
OUT=$(py seal)
echo "$OUT" | grep -q '^sealed 3 entries' && ok "A9a re-seal counts the new state" || { bad "A9a re-seal counts the new state"; echo "      got: $OUT"; }
grep -q '"entries": 3' "$ARB/seal.json" && ok "A9b seal record updated to 3 entries" || bad "A9b seal record updated to 3 entries"
eq "A9c verify MATCH against the new seal" "$(py verify)" "verify: MATCH (3 entries)"

# A10 the audit log holds every event, in order
LOG=$(py audit)
for ev in seal verify lock unlock rollback; do
    echo "$LOG" | grep -q "\"event\": \"$ev\"" && ok "A10 audit holds a $ev event" || bad "A10 audit holds a $ev event"
done
L_SEAL=$(echo "$LOG" | grep -n '"event": "seal"' | head -1 | cut -d: -f1)
L_LOCK=$(echo "$LOG" | grep -n '"event": "lock"' | head -1 | cut -d: -f1)
L_UNLOCK=$(echo "$LOG" | grep -n '"event": "unlock"' | head -1 | cut -d: -f1)
L_ROLL=$(echo "$LOG" | grep -n '"result": "rolled back' | head -1 | cut -d: -f1)
[ "$L_SEAL" -lt "$L_LOCK" ] && [ "$L_LOCK" -lt "$L_UNLOCK" ] && [ "$L_UNLOCK" -lt "$L_ROLL" ] \
    && ok "A10f events in order: seal < lock < unlock < rollback" || bad "A10f events in order: seal < lock < unlock < rollback"

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

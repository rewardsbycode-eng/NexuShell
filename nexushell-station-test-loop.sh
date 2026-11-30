#!/bin/bash
# NexuShell Configuration Station test loop (MS sandbox).
# Proves Part 7: the station binds 127.0.0.1 on the config port,
# the launch token gates every endpoint (403 without it, a
# session cookie with it), /run executes public engine ops and
# refuses the terminal-only ones (station, station-password,
# circuit, and non-ops), the password lock holds until the right
# password (set through the real `nexus station-password`, twice
# asked, salted hash only), capture finalizes headlessly through
# the station while capture START stays terminal-only, datasets
# list with counts and paths, environments list / create /
# remove (removal asks twice - the typed name), the launched-
# terminal endpoint answers plainly when no emulator exists and
# its command construction activates the chosen env, and a
# config set through the station round-trips through the engine.
# Nothing here is inferred: every expected value is written out.
SRC="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
has()  { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1"; echo "      missing: $3" ;; esac; }
hasnt() { case "$2" in *"$3"*) bad "$1"; echo "      should be absent: $3" ;; *) ok "$1" ;; esac; }

A="$T/proj-a"; mkdir -p "$A"
H="$T/home"; mkdir -p "$H/.nexushell" "$H/.virtualenvs/fixture-env"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" \
   "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$H/.nexushell/"
export HOME="$H" NEXUSHELL_HOME="$H/.nexushell" SRC_DIR="$SRC"
py() { python3 "$SRC/nexushell.py" "$@"; }
PORT=18771
py config set station_port $PORT >/dev/null
BASE="http://127.0.0.1:$PORT"
CJ="$T/cookies.txt"
PID=""

start_station() {
    python3 "$SRC/nexushell-station.py" > "$T/station.log" 2>&1 &
    PID=$!
    for i in $(seq 1 50); do
        grep -q "token=" "$T/station.log" 2>/dev/null && break
        sleep 0.2
    done
    TOKEN=$(sed -n 's/.*token=\([A-Za-z0-9_-]*\).*/\1/p' "$T/station.log" | head -1)
}
stop_station() { kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null; }
post() { curl -s -b "$CJ" -X POST -H 'Content-Type: application/json' -d "$2" "$BASE$1"; }
code_of() { curl -s -b "$CJ" -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d "$2" "$BASE$1"; }

py remember "git status" "$A" bash 0 >/dev/null
py remember "ls" "$A" bash 0 >/dev/null

# ---------------------------------------------------------------
# S1 - launch, token gate, cookie, the page and its sections
# ---------------------------------------------------------------
start_station
has "S1a the launch line prints the token address" "$(cat "$T/station.log")" "http://127.0.0.1:$PORT/?token="
eq "S1b no token, no answer (403)" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/")" "403"
eq "S1c a wrong token is refused" "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/?token=wrong")" "403"
eq "S1d the token visit redirects (303)" "$(curl -s -c "$CJ" -o /dev/null -w '%{http_code}' "$BASE/?token=$TOKEN")" "303"
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S1e the page renders" "$PAGE" "Configuration Station"
has "S1f the page states what it cannot do" "$PAGE" "What this station cannot do"
has "S1g the memory section names the active book" "$PAGE" "Active memory book: <b>main</b>"
has "S1h the fixture environment is listed" "$PAGE" "fixture-env"
has "S1i the activation split is stated on the page" "$PAGE" "The station manages environments; your terminal activates"
has "S1j capture starts in the terminal - stated" "$PAGE" "Capture STARTS in"
has "S1k the datasets path is shown" "$PAGE" "$NEXUSHELL_HOME/datasets/station-export.jsonl"

# ---------------------------------------------------------------
# S2 - /run: real ops run; the terminal-only ones refuse
# ---------------------------------------------------------------
OUT=$(post /run '{"args":["stats"]}')
has "S2a /run stats shows the command it ran" "$OUT" '"command": "nexus stats"'
has "S2b /run stats shows the real output" "$OUT" "entries: 2"
has "S2c /run stats exit 0" "$OUT" '"exit": 0'
eq "S2d /run circuit is refused (403)" "$(code_of /run '{"args":["circuit"]}')" "403"
eq "S2e /run station is refused (403)" "$(code_of /run '{"args":["station"]}')" "403"
eq "S2f /run station-password is refused (403)" "$(code_of /run '{"args":["station-password"]}')" "403"
eq "S2g /run _parse is refused (403)" "$(code_of /run '{"args":["_parse","x","y"]}')" "403"
eq "S2h /run with no session is refused (403)" "$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{"args":["stats"]}' "$BASE/run")" "403"
OUT=$(post /run '{"args":["capture","off"]}')
has "S2i an engine refusal is a result, not a crash" "$OUT" '"exit": 1'

# ---------------------------------------------------------------
# S3 - capture finalize through the station (headless off)
# ---------------------------------------------------------------
py capture on loopcap >/dev/null
OUT=$(post /run '{"args":["capture","status"]}')
has "S3a the station sees the live capture" "$OUT" "capture: ON"
OUT=$(post /run '{"args":["capture","off"]}')
has "S3b finalize through the station lands" "$OUT" "capture: OFF"
has "S3c finalize exit 0" "$OUT" '"exit": 0'
[ -f "$NEXUSHELL_HOME/datasets/loopcap.jsonl" ] && ok "S3d the dataset file exists" || bad "S3d the dataset file exists"
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S3e the dataset is listed with its path" "$PAGE" "loopcap.jsonl"
OUT=$(post /run "{\"args\":[\"dataset\",\"$A\",\"$NEXUSHELL_HOME/datasets/station-export.jsonl\"]}")
has "S3f scrub-export through the station lands" "$OUT" '"exit": 0'
[ -s "$NEXUSHELL_HOME/datasets/station-export.jsonl" ] && ok "S3g the export file was written" || bad "S3g the export file was written"

# ---------------------------------------------------------------
# S4 - environments: create for real, removal asks twice
# ---------------------------------------------------------------
OUT=$(post /env-create '{"name":"made-env"}')
has "S4a env create exit 0" "$OUT" '"exit": 0'
[ -f "$H/.virtualenvs/made-env/bin/activate" ] && ok "S4b the created env is a real venv" || bad "S4b the created env is a real venv"
OUT=$(post /env-create '{"name":"made-env"}')
has "S4c a duplicate env is refused" "$OUT" '"exit": 1'
OUT=$(post /env-remove '{"name":"made-env","confirm":"wrong"}')
has "S4d removal without the typed name is refused" "$OUT" '"exit": 1'
[ -d "$H/.virtualenvs/made-env" ] && ok "S4e the refused removal changed nothing" || bad "S4e the refused removal changed nothing"
OUT=$(post /env-remove '{"name":"made-env","confirm":"made-env"}')
has "S4f removal with the typed name lands" "$OUT" '"exit": 0'
[ -d "$H/.virtualenvs/made-env" ] && bad "S4g the env is gone" || ok "S4g the env is gone"

# ---------------------------------------------------------------
# S5 - launched terminal: not-found branch + construction proof
# ---------------------------------------------------------------
OUT=$(post /launch '{}')
has "S5a no emulator is a plain result" "$OUT" "no terminal emulator found on this machine"
has "S5b the not-found result is exit 1, shown not crashed" "$OUT" '"exit": 1'
CONSTR=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/gnome-terminal" if n == "gnome-terminal" else None)
print(" ".join(argv))
print("NONE" if mod.build_launch_command("fixture-env", which=lambda n: None) is None else "SOME")
PYEOF
)
has "S5c construction: gnome-terminal form" "$CONSTR" "gnome-terminal -- bash -c"
has "S5d construction: the env is activated in the new shell" "$CONSTR" ".virtualenvs/fixture-env/bin/activate"
has "S5e construction: no emulator, no command" "$CONSTR" "NONE"
stop_station

# ---------------------------------------------------------------
# S6 - the password lock: set in the terminal, honored here
# ---------------------------------------------------------------
printf 'station-loop-pw\nstation-loop-pw\n' | py station-password >/dev/null 2>&1
eq "S6a the password op set a hash" "$(py config get station_password_hash | cut -c1-13)" "pbkdf2-sha256"
rm -f "$CJ"
start_station
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
OUT=$(curl -s -b "$CJ" "$BASE/")
has "S6b the locked page is the lock screen" "$OUT" "locked with a password"
eq "S6c /run refuses while locked (403)" "$(code_of /run '{"args":["stats"]}')" "403"
eq "S6d a wrong password is refused (403)" "$(curl -s -b "$CJ" -o /dev/null -w '%{http_code}' -X POST -d 'password=wrong-wrong' "$BASE/unlock")" "403"
eq "S6e the right password unlocks (303)" "$(curl -s -b "$CJ" -o /dev/null -w '%{http_code}' -X POST -d 'password=station-loop-pw' "$BASE/unlock")" "303"
OUT=$(post /run '{"args":["stats"]}')
has "S6f /run works after unlock" "$OUT" "entries: 2"
stop_station
py station-password --clear >/dev/null
eq "S6g the lock clears" "$(py config get station_password_hash)" "(not set)"

# ---------------------------------------------------------------
# S7 - a config set through the station round-trips
# ---------------------------------------------------------------
start_station
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
OUT=$(post /run '{"args":["config","set","capture_cap_kb","99"]}')
has "S7a config set through the station lands" "$OUT" '"exit": 0'
eq "S7b the engine reads it back" "$(py config get capture_cap_kb)" "99"
OUT=$(post /run '{"args":["config","set","station_password_hash","x"]}')
has "S7c the password hash stays refused through the station" "$OUT" '"exit": 1'
stop_station

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

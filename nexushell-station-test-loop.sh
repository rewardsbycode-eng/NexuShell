#!/bin/bash
# NexuShell Configuration Station test loop (MS sandbox).
# Proves Part 7: the station binds 127.0.0.1 on the config port,
# the launch token gates every endpoint (403 without it, a
# session cookie with it), /run executes public engine ops and
# refuses the terminal-only ones (station, station-password,
# circuit, and non-ops), the password lock holds until the right
# password (set through the real `nexus station-password`, twice
# asked, salted hash only), capture finalizes headlessly through
# the station and the station can open a NEW terminal with
# capture already on (starting capture in an already-open
# terminal stays impossible, and the page says so), the shell
# chooser reads /etc/shells through an injectable seam and
# persists its choice in config.json, datasets list with counts
# and paths and archive / restore / delete under a typed-name
# guard (byte-identical moves, a live capture's target refused),
# environments list / create /
# remove (removal asks twice - the typed name), the launched-
# terminal endpoint answers plainly when no emulator exists and
# its command construction hands the final shell a launcher rc
# that activates the chosen env in that shell itself - proven
# by running the construction headlessly and reading the final
# shell's own prompt state - a fake ptyxis on PATH proves the
# real launch path end to end, a failed launch provably
# changes nothing, and a config set through the station
# round-trips through the engine. S10 proves the debug
# system's station face: the page shows the persistent
# setting's state, an Off button exists only while the
# setting is on and flips it through the engine with source
# "station", a forged request to turn debug on is refused,
# the terminal mirror follows a mid-run flip both ways, and
# the test-only env mirror still works on its own.
# Nothing here is inferred: every expected value is written out.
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

A="$T/proj-a"; mkdir -p "$A"
H="$T/home"; mkdir -p "$H/.nexushell" "$H/.virtualenvs"
python3 -m venv "$H/.virtualenvs/fixture-env"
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
has "S1j capture can open a NEW terminal with capture already on - stated" "$PAGE" "CAN open a NEW terminal with capture already on"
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
# S5 - launched terminal: not-found branch, construction proof,
# a real launch through a fake ptyxis on PATH, the proof that
# a failed launch changes nothing, and the final shell's own
# state after running the produced construction headlessly
# ---------------------------------------------------------------
# The not-found checks need a station that can find NO terminal.
# The station above inherits this host's PATH, and on a machine
# that really has one (the MSI's /usr/bin/ptyxis) its /launch
# honestly succeeds - the fixture must not depend on the host
# having no terminal installed. So these checks run against a
# dedicated station started with a scrubbed PATH (one empty dir),
# the interpreter invoked by absolute path: shutil.which inside
# that process can only search the empty dir.
stop_station
EMPTYBIN="$T/emptybin"; mkdir -p "$EMPTYBIN"
PYBIN="$(command -v python3)"
start_station_scrubbed() {
    env PATH="$EMPTYBIN" "$PYBIN" "$SRC/nexushell-station.py" > "$T/station.log" 2>&1 &
    PID=$!
    for i in $(seq 1 50); do
        grep -q "token=" "$T/station.log" 2>/dev/null && break
        sleep 0.2
    done
    TOKEN=$(sed -n 's/.*token=\([A-Za-z0-9_-]*\).*/\1/p' "$T/station.log" | head -1)
}
rm -f "$CJ"
start_station_scrubbed
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
OUT=$(post /launch '{}')
has "S5a no emulator is a plain result" "$OUT" "no terminal emulator found on this machine"
has "S5b the not-found result is exit 1, shown not crashed" "$OUT" '"exit": 1'
has "S5f the not-found message names every terminal looked for" "$OUT" "ptyxis, gnome-terminal, kgx, konsole, xfce4-terminal, xterm"
snap_home() { (cd "$H/.nexushell" && find . -type f | sort | xargs sha256sum); }
BEFORE=$(snap_home)
OUT=$(post /launch '{}')
AFTER=$(snap_home)
eq "S5g a failed launch changes nothing in the station home" "$AFTER" "$BEFORE"
stop_station
CONSTR=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/gnome-terminal" if n == "gnome-terminal" else None)
print(" ".join(argv))
print("NONE" if mod.build_launch_command("fixture-env", which=lambda n: None) is None else "SOME")
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None)
print(" ".join(argv))
rc = argv[argv.index("--rcfile") + 1]
tags = []
for line in open(rc).read().splitlines():
    if line.lstrip().startswith("#"):
        continue
    if ".bashrc" in line:
        tags.append("BASHRC")
    elif "bin/activate" in line:
        tags.append("ACTIVATE")
    elif "nexushell.bash" in line:
        tags.append("FACE")
print("RCSEQ:" + ",".join(tags))
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/kgx" if n == "kgx" else None)
print(" ".join(argv))
PYEOF
)
has "S5c construction: gnome-terminal form" "$CONSTR" "gnome-terminal -- bash --rcfile"
has "S5d construction: the final shell's rc runs bashrc, the env activate, the face, in that order" "$CONSTR" "RCSEQ:BASHRC,ACTIVATE,FACE"
has "S5e construction: no emulator, no command" "$CONSTR" "NONE"
has "S5h construction: ptyxis form" "$CONSTR" "ptyxis -- bash --rcfile"
has "S5i construction: kgx form" "$CONSTR" "kgx -e bash --rcfile"

# S5 e2e - a fake ptyxis on PATH is really launched by the station
mkdir -p "$T/fakebin"
cat > "$T/fakebin/ptyxis" <<EOF
#!/bin/bash
printf '%s\n' "\$@" > "$T/launch-argv.txt"
EOF
chmod +x "$T/fakebin/ptyxis"
OLDPATH="$PATH"
export PATH="$T/fakebin:$PATH"
rm -f "$CJ"
start_station
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
OUT=$(post /launch '{"env":"fixture-env"}')
has "S5j e2e launch: exit 0" "$OUT" '"exit": 0'
has "S5k e2e launch: the opening is announced" "$OUT" "a new terminal is opening"
REC="$T/launch-argv.txt"
for i in $(seq 1 25); do [ -f "$REC" ] && break; sleep 0.2; done
eq "S5l e2e launch: the terminal on PATH was really run (-- bash --rcfile)" "$(sed -n '1,3p' "$REC" 2>/dev/null | paste -sd' ' -)" "-- bash --rcfile"
RCF_E2E=$(sed -n '4p' "$REC" 2>/dev/null)
has "S5m e2e launch: the launched shell activates the chosen env" "$(cat "$RCF_E2E" 2>/dev/null)" ".virtualenvs/fixture-env/bin/activate"
stop_station
export PATH="$OLDPATH"

# S5n - the outcome the old construction could not produce.
# Run the produced final-shell construction headlessly and
# read the FINAL shell's own state: its PS1 must carry the
# (fixture-env) prefix, VIRTUAL_ENV must name the fixture env,
# and the face's nexus function must live in that shell. The
# old mechanism (activate + face in a parent shell, then exec
# bash) fails this: PS1 is not exported, so the prefix never
# reached the shell the user saw, and the face's functions
# died at the exec.
RCF=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None)
print(argv[argv.index("--rcfile") + 1])
PYEOF
)
OUTC=$(bash --rcfile "$RCF" -i -c 'printf "NXOUTCOME PS1=%s VE=%s FACE=%s\n" "$PS1" "$VIRTUAL_ENV" "$(type -t nexus)"' 2>/dev/null | grep "^NXOUTCOME")
case "$OUTC" in
  "NXOUTCOME PS1=(fixture-env) "*" VE=$H/.virtualenvs/fixture-env FACE=function")
    ok "S5n the final shell itself carries the (env) prefix, VIRTUAL_ENV, and the face" ;;
  *) bad "S5n the final shell itself carries the (env) prefix, VIRTUAL_ENV, and the face"
     echo "      got:  $OUTC" ;;
esac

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

# ---------------------------------------------------------------
# S8 - shell chooser, per-shell construction and outcomes, and
# the capture launch: the shell list is read through the
# injectable seam against a fixture /etc/shells; fish gets the
# same outcome proof bash got in S5n (the final shell's own
# state, read from the shell itself); the bash and fish capture
# constructions are executed for real and their datasets must
# hold the marker command; the endpoints refuse what they must
# (empty / invalid capture names, an undetected shell choice,
# environment and capture for a faceless shell) and a refused
# capture launch changes nothing.
# ---------------------------------------------------------------
SHELLS_OUT=$(T_DIR="$T" python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fx = os.path.join(os.environ["T_DIR"], "shells-fixture")
with open(fx, "w", encoding="utf-8") as f:
    f.write("# a comment line\n\n/bin/bash\n/bin/bash\n/usr/bin/fish\n/bin/sh\n/bin/ghost-shell\n")
real = {"/bin/bash", "/usr/bin/fish", "/bin/sh"}
entries = mod.detect_shells(fx, exists=lambda p: p in real)
labels = {e["path"]: e["label"] for e in entries}
assert labels["/bin/bash"] == "NexuShell face", labels
assert labels["/usr/bin/fish"] == "NexuShell face", labels
assert labels["/bin/sh"].startswith("plain launch only"), labels
print("LABELS-OK")
assert "/bin/ghost-shell" not in labels
print("GHOST-EXCLUDED")
assert len(entries) == 3, entries
print("DUP-COLLAPSED")
PYEOF
)
has "S8a the shell list labels bash and fish as faced, the rest plain" "$SHELLS_OUT" "LABELS-OK"
has "S8b the shell list excludes shells that do not exist" "$SHELLS_OUT" "GHOST-EXCLUDED"
has "S8c the shell list collapses duplicates" "$SHELLS_OUT" "DUP-COLLAPSED"

CONSTR8=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fake = lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None
def seq(path, pairs):
    tags = []
    for line in open(path).read().splitlines():
        if line.lstrip().startswith("#"):
            continue
        for needle, tag in pairs:
            if needle in line:
                tags.append(tag)
                break
    return ",".join(tags)
argv = mod.build_launch_command("fixture-env", which=fake, shell="/usr/bin/fish")
print(" ".join(argv))
lf = argv[argv.index("-C") + 1].split(" ", 1)[1]
print("FISHSEQ:" + seq(lf, [("activate.fish", "ACTIVATE"), ("nexushell.fish", "FACE")]))
argv = mod.build_launch_command(None, which=fake, shell="/usr/bin/fish", capture_name="constrcap")
print(" ".join(argv))
lf = argv[argv.index("-C") + 1].split(" ", 1)[1]
print("FISHSEQCAP:" + seq(lf, [("nexushell.fish", "FACE"), ("nexus capture on", "CAPTURE")]))
argv = mod.build_launch_command("fixture-env", which=fake, shell="/bin/sh")
print(" ".join(argv))
PYEOF
)
has "S8d fish construction: the terminal runs fish -C with the env launcher" "$CONSTR8" "fish -C source"
has "S8d2 fish construction names the fixture-env launcher" "$CONSTR8" "launch-fixture-env.fish"
eq "S8e fish launchers run activate then face, and face then capture" "$(printf '%s\n' "$CONSTR8" | grep -o 'FISHSEQ:[A-Z,]*' | head -1)$(printf '%s\n' "$CONSTR8" | grep -o 'FISHSEQCAP:[A-Z,]*')" "FISHSEQ:ACTIVATE,FACEFISHSEQCAP:FACE,CAPTURE"
eq "S8f faceless construction is the shell binary alone" "$(printf '%s\n' "$CONSTR8" | tail -1)" "/usr/bin/ptyxis -- /bin/sh"

# S8g-S8i need a real fish; without one they are NOT RUN, never
# failed and never passed silently.
FISHBIN=$(command -v fish || true)
if [ -n "$FISHBIN" ]; then
# S8g - the fish outcome, S5n's analog: run the produced fish
# construction headlessly and read the FINAL fish's own state.
FISHINIT=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command("fixture-env",
    which=lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None,
    shell="/usr/bin/fish")
print(argv[argv.index("-C") + 1])
PYEOF
)
# timeout --foreground: plain timeout puts its command in a new
# process group, and an interactive shell in a non-foreground group
# can stop itself (SIGTTIN) before running anything; -k 5 makes a
# genuinely stuck shell FAIL in bounded time instead of hanging.
FOUT=$(XDG_DATA_HOME="$T/xdg-s8" timeout --foreground -k 5 60 fish -C "$FISHINIT" -i -c 'set -l face missing; functions -q nexus; and set face function; printf "NXFISH PROMPT=%s VE=%s FACE=%s\n" (fish_prompt) "$VIRTUAL_ENV" $face' 2>/dev/null | grep "^NXFISH" | sed -e 's/\x1b\[[0-9;]*m//g' -e 's/\x1b(B//g' -e 's/\x0f//g')
case "$FOUT" in
  "NXFISH PROMPT=(fixture-env) "*" VE=$H/.virtualenvs/fixture-env FACE=function")
    ok "S8g the final fish itself carries the (env) prompt, VIRTUAL_ENV, and the face" ;;
  *) bad "S8g the final fish itself carries the (env) prompt, VIRTUAL_ENV, and the face"
     echo "      got:  $FOUT" ;;
esac

# S8h/S8i - the fish capture outcome: the produced capture
# construction, executed; its dataset must hold the marker.
FISHINITCAP=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command(None,
    which=lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None,
    shell="/usr/bin/fish", capture_name="stationfish")
print(argv[argv.index("-C") + 1])
PYEOF
)
printf 'echo station-fish-marker\nnexus capture off\nexit\n' > "$T/fish-cap-input.txt"
# --foreground keeps the interactive fish in the foreground process
# group so it can own the terminal; -k 5 hard-kills after TERM so a
# stuck session fails this check instead of hanging the loop.
XDG_DATA_HOME="$T/xdg-s8" timeout --foreground -k 5 90 fish -C "$FISHINITCAP" -i < "$T/fish-cap-input.txt" > "$T/fish-cap-out.txt" 2>&1
has "S8h the fish capture session finalizes on capture off" "$(cat "$T/fish-cap-out.txt")" 'capture: OFF - dataset "stationfish"'
python3 - "$NEXUSHELL_HOME/datasets/stationfish.jsonl" <<'PYEOF' && ok "S8i the fish capture dataset holds the marker command and its output" || bad "S8i the fish capture dataset holds the marker command and its output"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert len(rows) == 1, rows
assert rows[0]["cmd"] == "echo station-fish-marker" and rows[0]["output"] == "station-fish-marker"
assert rows[0]["shell"] == "fish" and rows[0]["exit"] == 0
PYEOF
else
  skip "S8g the final fish itself carries the (env) prompt, VIRTUAL_ENV, and the face (no fish binary)"
  skip "S8h the fish capture session finalizes on capture off (no fish binary)"
  skip "S8i the fish capture dataset holds the marker command and its output (no fish binary)"
fi

# S8j/S8k - the bash capture outcome through the station's own
# produced rc (not the face typed by hand): the marker command
# must land in the dataset.
RCF8=$(python3 - <<'PYEOF'
import importlib.util, os
spec = importlib.util.spec_from_file_location("station", os.path.join(os.environ["SRC_DIR"], "nexushell-station.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
argv = mod.build_launch_command(None,
    which=lambda n: "/usr/bin/ptyxis" if n == "ptyxis" else None,
    shell="/bin/bash", capture_name="stationcap")
print(argv[argv.index("--rcfile") + 1])
PYEOF
)
printf 'echo station-bash-marker\nnexus capture off\nexit\n' > "$T/bash-cap-input.txt"
# --foreground is load-bearing here: plain timeout moves the
# interactive bash into a new process group, it stops itself
# (SIGTTIN) when it tries to take the terminal, produces no output,
# and timeout's TERM cannot reap a stopped interactive shell - the
# exact hang seen on the MSI. -k 5 bounds any genuine stall.
timeout --foreground -k 5 60 bash --rcfile "$RCF8" -i < "$T/bash-cap-input.txt" > "$T/bash-cap-out.txt" 2>&1
has "S8j the bash capture session finalizes on capture off" "$(cat "$T/bash-cap-out.txt")" 'capture: OFF - dataset "stationcap"'
python3 - "$NEXUSHELL_HOME/datasets/stationcap.jsonl" <<'PYEOF' && ok "S8k the bash capture dataset holds the marker command and its output" || bad "S8k the bash capture dataset holds the marker command and its output"
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert len(rows) == 1, rows
assert rows[0]["cmd"] == "echo station-bash-marker" and rows[0]["output"] == "station-bash-marker"
assert rows[0]["shell"] == "bash" and rows[0]["exit"] == 0
PYEOF

# S8 endpoints - a station whose PATH holds a fake ptyxis, so
# launches land on the fake and are recorded, never on a real
# terminal.
mkdir -p "$T/fakebin2"
cat > "$T/fakebin2/ptyxis" <<EOF
#!/bin/bash
printf '%s\n' "\$@" > "$T/capture-argv.txt"
EOF
chmod +x "$T/fakebin2/ptyxis"
S8_OLDPATH="$PATH"
export PATH="$T/fakebin2:$PATH"
rm -f "$CJ"
start_station
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
BEFORE=$(snap_home)
OUT=$(post /capture-launch '{"name":""}')
has "S8l an empty capture name is refused" "$OUT" '"exit": 1'
OUT=$(post /capture-launch '{"name":"bad name!"}')
has "S8m an invalid capture name is refused" "$OUT" '"exit": 1'
AFTER=$(snap_home)
eq "S8n refused capture launches change nothing" "$AFTER" "$BEFORE"
OUT=$(post /shell '{"shell":"/bin/true"}')
has "S8o a shell choice that was not detected is refused" "$OUT" '"exit": 1'
# The station offers only shells listed in /etc/shells that exist;
# the fish choice is checked with fish's own listed path.
FISHLISTED=$(grep -E '^/[^#]*/fish$' /etc/shells 2>/dev/null | while read -r p; do [ -x "$p" ] && echo "$p" && break; done)
if [ -n "$FISHLISTED" ]; then
  OUT=$(post /shell "{\"shell\":\"$FISHLISTED\"}")
  has "S8p the fish choice is accepted" "$OUT" '"exit": 0'
  CFGVAL=$(python3 -c "import json,os; print(json.load(open(os.path.join(os.environ['NEXUSHELL_HOME'],'config.json'))).get('station_shell',''))")
  eq "S8q the choice persists in config.json" "$CFGVAL" "$FISHLISTED"
else
  skip "S8p the fish choice is accepted (no fish in /etc/shells)"
  skip "S8q the choice persists in config.json (no fish in /etc/shells)"
fi
OUT=$(post /shell '{"shell":"/bin/sh"}')
has "S8r a faceless shell can be chosen" "$OUT" '"exit": 0'
OUT=$(post /launch '{"env":"fixture-env"}')
has "S8s an environment launch is refused for a faceless shell" "$OUT" '"exit": 1'
OUT=$(post /capture-launch '{"name":"shcap"}')
has "S8t a capture launch is refused for a faceless shell" "$OUT" '"exit": 1'
OUT=$(post /launch '{}')
has "S8u a plain launch with a faceless shell says plainly that no face applies" "$OUT" "no NexuShell face, environment, or capture applies"
OUT=$(post /shell '{"shell":"/bin/bash"}')
rm -f "$T/capture-argv.txt"
OUT=$(post /capture-launch '{"name":"endpointcap"}')
has "S8v the capture launch through the endpoint exits 0" "$OUT" '"exit": 0'
REC2="$T/capture-argv.txt"
for i in $(seq 1 25); do [ -f "$REC2" ] && break; sleep 0.2; done
RCF_E=$(sed -n '4p' "$REC2" 2>/dev/null)
has "S8w the endpoint's launched rc carries the capture line" "$(cat "$RCF_E" 2>/dev/null)" "nexus capture on endpointcap"
stop_station
export PATH="$S8_OLDPATH"

# ---------------------------------------------------------------
# S9 - dataset archive / restore / delete: moves are
# byte-identical (sha256 both directions), delete asks twice
# (the typed exact name) and removes only the named dataset,
# archived datasets leave the active list and appear in the
# archived view, and a live capture's target is refused.
# ---------------------------------------------------------------
rm -f "$CJ"
start_station
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
py dataset main "$NEXUSHELL_HOME/datasets/archdata.jsonl" >/dev/null
py dataset main "$NEXUSHELL_HOME/datasets/keepdata.jsonl" >/dev/null
HASH_A=$(sha256sum "$NEXUSHELL_HOME/datasets/archdata.jsonl" | cut -d' ' -f1)
HASH_K=$(sha256sum "$NEXUSHELL_HOME/datasets/keepdata.jsonl" | cut -d' ' -f1)
OUT=$(post /dataset-archive '{"name":"archdata"}')
has "S9a archive exits 0" "$OUT" '"exit": 0'
[ ! -f "$NEXUSHELL_HOME/datasets/archdata.jsonl" ] && [ -f "$NEXUSHELL_HOME/datasets/archive/archdata.jsonl" ] \
    && ok "S9b the archived file moved into the archive area" || bad "S9b the archived file moved into the archive area"
eq "S9c the archived file is byte-identical" "$(sha256sum "$NEXUSHELL_HOME/datasets/archive/archdata.jsonl" | cut -d' ' -f1)" "$HASH_A"
eq "S9d the active list no longer holds the archived dataset" "$([ -f "$NEXUSHELL_HOME/datasets/archdata.jsonl" ] && echo present || echo absent)" "absent"
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S9e the archived view on the page lists the archived dataset" "$PAGE" "archdata.jsonl"
OUT=$(post /dataset-restore '{"name":"archdata"}')
has "S9f restore exits 0" "$OUT" '"exit": 0'
[ -f "$NEXUSHELL_HOME/datasets/archdata.jsonl" ] \
    && ok "S9g the restored dataset is back in the active list" || bad "S9g the restored dataset is back in the active list"
eq "S9h the restored file is byte-identical" "$(sha256sum "$NEXUSHELL_HOME/datasets/archdata.jsonl" | cut -d' ' -f1)" "$HASH_A"
BEFORE=$(snap_home)
OUT=$(post /dataset-delete '{"name":"archdata","confirm":"wrong"}')
has "S9i delete with a wrong confirmation name is refused" "$OUT" '"exit": 1'
OUT=$(post /dataset-delete '{"name":"archdata","confirm":""}')
has "S9j delete with an empty confirmation name is refused" "$OUT" '"exit": 1'
AFTER=$(snap_home)
eq "S9k refused deletes change nothing" "$AFTER" "$BEFORE"
OUT=$(post /dataset-delete '{"name":"archdata","confirm":"archdata"}')
has "S9l delete with the exact name exits 0" "$OUT" '"exit": 0'
[ ! -f "$NEXUSHELL_HOME/datasets/archdata.jsonl" ] \
    && ok "S9m the named dataset is gone" || bad "S9m the named dataset is gone"
eq "S9n the other dataset survives untouched" "$(sha256sum "$NEXUSHELL_HOME/datasets/keepdata.jsonl" | cut -d' ' -f1)" "$HASH_K"
py capture on livecap >/dev/null
OUT=$(post /dataset-archive '{"name":"livecap"}')
has "S9o archiving a live capture's target is refused" "$OUT" '"exit": 1'
OUT=$(post /dataset-delete '{"name":"livecap","confirm":"livecap"}')
has "S9p deleting a live capture's target is refused" "$OUT" '"exit": 1'
py capture off >/dev/null

# ---------------------------------------------------------------
# S10 - the debug system's station face: the page shows the
# persistent setting's state; an Off button exists only
# while the setting is on, flips it through the engine, and
# is witnessed with source "station"; turning debug on from
# the page is refused every way it can be asked; the
# terminal mirror follows a mid-run flip both ways; and a
# station launched with the test-only mirror variable
# mirrors with the setting off and says so.
# ---------------------------------------------------------------
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S10a the page shows the debug setting off" "$PAGE" "Debug setting: <b>off</b>"
hasnt "S10b no Off control exists while debug is off" "$PAGE" "/debug-off"
eq "S10c a forged /run debug on is refused (403)" "$(code_of /run '{"args":["debug","on"]}')" "403"
OUT=$(post /run '{"args":["debug","on"]}')
has "S10d the refusal says turning debug on belongs to the terminal" "$OUT" "refused - turning debug on"
eq "S10e the setting is still off after the forged attempts" "$(py debug status | head -1)" "debug: off"
eq "S10f a forged /debug-on post finds no endpoint (404)" "$(code_of /debug-on '{}')" "404"
py debug on >/dev/null
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S10g the page shows the debug setting on, from the terminal" "$PAGE" "Debug setting: <b>on</b>"
has "S10h the on state names its source" "$PAGE" "(turned on from: terminal)"
has "S10i the Off button exists while debug is on" "$PAGE" "/debug-off"
OUT=$(post /run '{"args":["stats"]}')
has "S10j the mirror follows the flip on - the stats result reaches the station terminal" "$(cat "$T/station.log")" "[station debug] nexus stats"
OUT=$(post /debug-off '{}')
has "S10k pressing Off answers exit 0" "$OUT" '"exit": 0'
eq "S10l the setting is off after the button" "$(py debug status | head -1)" "debug: off"
LASTFLIP=$(tail -1 "$NEXUSHELL_HOME/debug/debug.log")
has "S10m the button's flip is an off flip in the log" "$LASTFLIP" '"flip": "off"'
has "S10n the button's flip is witnessed with source station" "$LASTFLIP" '"source": "station"'
BLOCKS1=$(grep -c "\[station debug\]" "$T/station.log")
OUT=$(post /run '{"args":["stats"]}')
BLOCKS2=$(grep -c "\[station debug\]" "$T/station.log")
eq "S10o the mirror follows the flip off - no new mirror block" "$BLOCKS2" "$BLOCKS1"
PAGE=$(curl -s -b "$CJ" "$BASE/")
hasnt "S10p the Off button is gone once debug is off" "$PAGE" "/debug-off"
OUT=$(post /debug-off '{}')
has "S10q an Off post while off is refused in the answer" "$OUT" '"exit": 1'
has "S10r the refusal says the setting is already off" "$OUT" "already off"
stop_station
rm -f "$CJ"
start_station_env() {
    NEXUSHELL_STATION_DEBUG=1 python3 "$SRC/nexushell-station.py" > "$T/station10.log" 2>&1 &
    PID=$!
    for i in $(seq 1 50); do
        grep -q "token=" "$T/station10.log" 2>/dev/null && break
        sleep 0.2
    done
    TOKEN=$(sed -n 's/.*token=\([A-Za-z0-9_-]*\).*/\1/p' "$T/station10.log" | head -1)
}
start_station_env
curl -s -c "$CJ" -o /dev/null "$BASE/?token=$TOKEN"
has "S10s the startup line names the env mirror source" "$(cat "$T/station10.log")" "test-only environment variable"
OUT=$(post /run '{"args":["stats"]}')
has "S10t the env mirror mirrors with the setting off" "$(cat "$T/station10.log")" "[station debug] nexus stats"
PAGE=$(curl -s -b "$CJ" "$BASE/")
has "S10u the page still shows the setting itself off under the env mirror" "$PAGE" "Debug setting: <b>off</b>"
has "S10v the page says the env mirror dies with the process" "$PAGE" "dies with the process"
hasnt "S10w no Off button under the env mirror alone" "$PAGE" "/debug-off"
stop_station

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

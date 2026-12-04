#!/bin/bash
# NexuShell keys test loop. Proves, in real interactive shells driven
# through a pty (`script`), against a throwaway HOME:
# (1) the fast suggestion road: the index gives exactly the engine's
#     ranked order, follows appends, and rebuilds after an edit;
# (2) bash: Alt+g fills the ranked pick, Ctrl+R's numbered picker
#     puts the chosen command on the line, Alt+r is bash's own search,
#     Up searches history by what is typed, NEXUSHELL_KEYS=off leaves
#     Ctrl+R and Up as bash has them;
# (3) bash ghost text through ble.sh: NexuShell's source hands ble.sh
#     the ranked pick (with a stand-in for ble.sh's own functions), and
#     - when NEXUSHELL_TEST_BLESH names a built ble.sh - the real gray
#     suggestion is accepted with End and runs;
# (4) fish: Alt+g fills the ranked pick, and a command remembered in
#     bash while fish is open reaches fish's history before the next
#     prompt, so fish's ghost text can offer it (fish 4.2+ through
#     `history append`, earlier fish through `history merge`).
# Checks that need fish, script, or ble.sh are NOT RUN without them.
SRC="$(cd "$(dirname "$0")" && pwd)"
unset XDG_CONFIG_HOME
T=$(mktemp -d)
export HOME="$T/home"; mkdir -p "$HOME"
export NEXUSHELL_HOME="$HOME/.nexushell"
export XDG_DATA_HOME="$T/xdg"
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
# a transcript, escapes and carriage returns gone, one line per line
clean() { sed -e 's/\x1b\[[0-9;?]*[A-Za-z]//g' -e 's/\x1b[()][A-Z0-9]//g' -e 's/\x0f//g' -e 's/\r/\n/g' "$1"; }
# ran "$transcript" "$marker": did a line of output equal the marker?
ran() { clean "$1" | grep -qx "$2"; }

mkdir -p "$NEXUSHELL_HOME"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" \
   "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$NEXUSHELL_HOME/"
W="$T/work"; mkdir -p "$W"
py() { python3 "$NEXUSHELL_HOME/nexushell.py" "$@"; }

# K1 the index gives the engine's own order, follows appends, and
# rebuilds after an edit in place
python3 - "$SRC/nexushell.py" <<'PY' && ok "K1 the index ranks exactly as rank() over the same entries, through appends and an edit" || bad "K1 the index ranks exactly as rank() over the same entries, through appends and an edit"
import importlib.util, os, random, sys, tempfile
os.environ["NEXUSHELL_HOME"] = tempfile.mkdtemp()
spec = importlib.util.spec_from_file_location("nx", sys.argv[1])
nx = importlib.util.module_from_spec(spec); spec.loader.exec_module(nx)
random.seed(7)
cmds = ["git status", "git log", "ls", "ls -la", "make", "make test"]
ents = [{"cmd": random.choice(cmds), "cwd": random.choice(["/a", "/b"]),
         "ts": random.randint(1, 500), "shell": random.choice(["bash", "fish"])}
        for _ in range(2000)]
def same():
    return all(nx.rank(p, c, nx.load_entries(), s) == nx.rank_index(p, c, nx.load_index(), s)
               for p in ["", "g", "l", "m"] for c in ["/a", "/z"] for s in [None, "bash", "fish"])
nx.write_all(ents[:1000]); nx.load_index()
for e in ents[1000:]:
    nx.append_entry(e)
assert same(), "after appends"
path = nx.mempath()
data = open(path, "rb").read().replace(b'"make test"', b'"make tess"')
with open(path, "r+b") as f:
    f.write(data)
idx = nx.load_index()
assert "make tess" in idx and "make test" not in idx, "edit in place"
assert same(), "after the edit"
PY

# The fixture memory: alpha is from this folder, beta from elsewhere
py remember "echo nxkey-beta" "/elsewhere" bash 0 >/dev/null
py remember "echo nxkey-beta" "/elsewhere" bash 0 >/dev/null
py remember "echo nxkey-alpha" "$W" bash 0 >/dev/null
eq "K2 suggest --limit returns the ranked list" "$(py suggest --limit 2 "echo nxkey" "$W" | tr '\n' '|')" "echo nxkey-alpha|echo nxkey-beta|"

if command -v script >/dev/null 2>&1; then
  RC="$T/bashrc"; printf '. %s/nexushell.bash\ncd %s\n' "$NEXUSHELL_HOME" "$W" > "$RC"
  drive() { # drive <transcript> <bash args...> ; keystrokes on stdin
    local out=$1; shift
    timeout --foreground -k 5 30 script -qc "$*" "$out" >/dev/null 2>&1
  }
  # K3 Alt+g
  (sleep 1; printf 'echo nxkey-\eg'; sleep 0.7; printf '\r'; sleep 0.7; printf 'exit\r') \
    | drive "$T/k3.ts" bash --rcfile "$RC" -i
  ran "$T/k3.ts" "nxkey-alpha" && ok "K3 bash Alt+g fills the ranked pick (this folder first)" \
    || bad "K3 bash Alt+g fills the ranked pick (this folder first)"
  # K4 Ctrl+R numbered picker, no fzf on PATH
  (sleep 1; printf 'echo nxkey'; sleep 0.3; printf '\x12'; sleep 1; printf '2\r'; sleep 0.7; printf '\r'; sleep 0.7; printf 'exit\r') \
    | PATH="$(dirname "$(command -v python3)"):/usr/bin:/bin" drive "$T/k4.ts" bash --rcfile "$RC" -i
  clean "$T/k4.ts" | grep -q '  2) echo nxkey-beta' && ok "K4a Ctrl+R lists the ranked memory, numbered" \
    || bad "K4a Ctrl+R lists the ranked memory, numbered"
  ran "$T/k4.ts" "nxkey-beta" && ok "K4b the picked command lands on the line and runs on Enter" \
    || bad "K4b the picked command lands on the line and runs on Enter"
  # K5 Up searches history by what is typed
  (sleep 1; printf 'echo nxkey-up-one\r'; sleep 0.5; printf 'echo other\r'; sleep 0.5; printf 'echo nxkey-up\e[A\r'; sleep 0.7; printf 'exit\r') \
    | drive "$T/k5.ts" bash --rcfile "$RC" -i
  [ "$(clean "$T/k5.ts" | grep -cx 'nxkey-up-one')" = "2" ] && ok "K5 Up finds the history line that starts with what was typed" \
    || bad "K5 Up finds the history line that starts with what was typed"
  # K6 the bindings, read back from bash itself
  B=$(bash --rcfile "$RC" -i -c 'bind -X; bind -p' 2>/dev/null </dev/null)
  # bash versions print bind -X differently; match the key and the function on one line
  printf '%s\n' "$B" | grep -F '\C-r' | grep -qF '_nexus_pick' && ok "K6a Ctrl+R is bound to the picker" \
    || { bad "K6a Ctrl+R is bound to the picker"; printf '%s\n' "$B" | grep -F '_nexus' | sed 's/^/      /'; }
  case "$B" in *'"\M-r": reverse-search-history'*|*'"\er": reverse-search-history'*) ok "K6b Alt+r is bash's own reverse search" ;; *) bad "K6b Alt+r is bash's own reverse search" ;; esac
  B=$(NEXUSHELL_KEYS=off bash --rcfile "$RC" -i -c 'bind -X; bind -p' 2>/dev/null </dev/null)
  printf '%s\n' "$B" | grep -F '\C-r' | grep -qF '_nexus_pick' && bad "K6c NEXUSHELL_KEYS=off leaves Ctrl+R as bash has it" \
    || ok "K6c NEXUSHELL_KEYS=off leaves Ctrl+R as bash has it"
  printf '%s\n' "$B" | grep -F '\eg' | grep -qF '_nexus_accept' && ok "K6d NEXUSHELL_KEYS=off keeps Alt+g" \
    || { bad "K6d NEXUSHELL_KEYS=off keeps Alt+g"; printf '%s\n' "$B" | grep -F '_nexus' | sed 's/^/      /'; }
else
  for c in K3 K4a K4b K5 K6a K6b K6c K6d; do skip "$c bash key checks (no script binary)"; done
fi

# K7 the ble.sh source, against a stand-in for ble.sh's functions:
# NexuShell's pick goes to ble.sh as the rest of the line, and is
# placed first among the sources, once
OUT=$(cd "$W" && bash --norc --noprofile -c '
  . "$NEXUSHELL_HOME/nexushell.bash" 2>/dev/null
  function ble/complete/auto-complete/enter { printf "ENTER[%s][%s][%s][%s][%s]\n" "$@"; }
  _ble_complete_auto_source=(history syntax)
  _nexus_ble_setup; _nexus_ble_setup
  echo "SOURCES:${_ble_complete_auto_source[*]}"
  _ble_edit_str="echo nxkey-a"; _ble_edit_ind=${#_ble_edit_str}
  ble/complete/auto-complete/source:nexushell
  _ble_edit_str="zzz-none"; _ble_edit_ind=${#_ble_edit_str}
  ble/complete/auto-complete/source:nexushell || echo "NONE:$?"
')
case "$OUT" in *"SOURCES:nexushell history syntax"*) ok "K7a NexuShell is ble.sh's first suggestion source, added once" ;; *) bad "K7a NexuShell is ble.sh's first suggestion source, added once"; echo "      got: $OUT" ;; esac
case "$OUT" in *"ENTER[h][0][lpha][][echo nxkey-alpha]"*) ok "K7b the gray text ble.sh is handed is the rest of NexuShell's pick" ;; *) bad "K7b the gray text ble.sh is handed is the rest of NexuShell's pick"; echo "      got: $OUT" ;; esac
case "$OUT" in *"NONE:1"*) ok "K7c no match: NexuShell steps aside for ble.sh's own sources" ;; *) bad "K7c no match: NexuShell steps aside for ble.sh's own sources" ;; esac

# K8 the real ble.sh: the gray suggestion is NexuShell's, End accepts it
if [ -n "${NEXUSHELL_TEST_BLESH:-}" ] && [ -f "$NEXUSHELL_TEST_BLESH" ] && command -v script >/dev/null 2>&1; then
  RCB="$T/bashrc-ble"
  printf 'source %q --noattach\n. %s/nexushell.bash\ncd %s\n[[ ${BLE_VERSION-} ]] && ble-attach\n' \
    "$NEXUSHELL_TEST_BLESH" "$NEXUSHELL_HOME" "$W" > "$RCB"
  (sleep 4; printf 'echo nxkey-a'; sleep 2; printf '\e[F'; sleep 1; printf '\r'; sleep 2; printf 'exit\r'; sleep 1) \
    | timeout --foreground -k 5 40 script -qc "bash --rcfile $RCB -i" "$T/k8.ts" >/dev/null 2>&1
  ran "$T/k8.ts" "nxkey-alpha" && ok "K8 with ble.sh, NexuShell's pick shows as ghost text and End accepts it" \
    || { bad "K8 with ble.sh, NexuShell's pick shows as ghost text and End accepts it"; clean "$T/k8.ts" | tail -15 | sed 's/^/      /'; }
else
  skip "K8 with ble.sh, NexuShell's pick shows as ghost text and End accepts it (set NEXUSHELL_TEST_BLESH to a built ble.sh)"
fi

# K9 fish: Alt+g, and live sync of a command remembered in bash
if command -v fish >/dev/null 2>&1 && command -v script >/dev/null 2>&1; then
  mkdir -p "$HOME/.config/fish"
  printf 'source %s/nexushell.fish\ncd %s\n' "$NEXUSHELL_HOME" "$W" > "$HOME/.config/fish/config.fish"
  (sleep 2; printf 'echo nxkey-a\eg'; sleep 1; printf '\r'; sleep 1; printf 'exit\r') \
    | timeout --foreground -k 5 30 script -qc "fish -i" "$T/k9.ts" >/dev/null 2>&1
  ran "$T/k9.ts" "nxkey-alpha" && ok "K9a fish Alt+g fills NexuShell's ranked pick" \
    || bad "K9a fish Alt+g fills NexuShell's ranked pick"
  (sleep 2; printf 'echo one\r'; sleep 1
   printf 'sleep 1.2; python3 %s/nexushell.py remember "echo nxkey-from-bash" /tmp bash 0\r' "$NEXUSHELL_HOME"; sleep 3
   printf 'history search --exact "echo nxkey-from-bash"; echo found-end\r'; sleep 1; printf 'exit\r') \
    | timeout --foreground -k 5 30 script -qc "fish -i" "$T/k9b.ts" >/dev/null 2>&1
  ran "$T/k9b.ts" "echo nxkey-from-bash" && ok "K9b a command remembered in bash reaches the open fish's history" \
    || { bad "K9b a command remembered in bash reaches the open fish's history"
         echo "      fish: $(fish --version 2>&1)"
         echo "      fish_history has it: $(grep -c 'nxkey-from-bash' "$XDG_DATA_HOME/fish/fish_history" 2>/dev/null)"
         clean "$T/k9b.ts" | grep -v '^$' | tail -12 | sed 's/^/      /'; }
else
  skip "K9a fish Alt+g fills NexuShell's ranked pick (no fish or script binary)"
  skip "K9b a command remembered in bash reaches the open fish's history (no fish or script binary)"
fi

# K10 fish-sync --print: what a running fish 4.2+ adds itself
FH="$T/k10_history"
printf -- '- cmd: echo nxkey-alpha\n  when: 1\n' > "$FH"
OUT=$(py fish-sync --print "$FH" | tr '\0' '|')
case "$OUT" in *"echo nxkey-alpha|"*) ok "K10a an older copy in fish's history does not hide a newer memory entry" ;; *) bad "K10a an older copy in fish's history does not hide a newer memory entry"; echo "      got: $OUT" ;; esac
eq "K10b --print writes nothing" "$(grep -c 'cmd:' "$FH")" "1"
printf -- '- cmd: echo nxkey-alpha\n  when: 9999999999\n- cmd: echo nxkey-beta\n  when: 9999999999\n' >> "$FH"
OUT=$(py fish-sync --print "$FH" | tr '\0' '\n' | grep -c '^echo nxkey-\(alpha\|beta\)$')
eq "K10c once fish holds them, stamped later, they are not printed again" "$OUT" "0"

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

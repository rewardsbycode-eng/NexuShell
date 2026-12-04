#!/bin/bash
# NexuShell Smart Mechanism test loop (MS sandbox). Proves the
# deterministic learning: shell-tagged memory written by BOTH
# faces (real fish included), old-format memory files loading and
# suggesting, the stated ranking order on fixed fixtures (folder,
# then the asking shell, then frequency, then recency), the
# `nexus smart` readout against a known fixture, and `nexus form`
# - every rule in the fixed table, in both directions, and the
# plain refusal, exit 1, for lines outside the table.
# Nothing here is inferred: fixtures carry fixed timestamps and
# every expected order is written out in full below.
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

FISH=$(command -v fish || true)
A="$T/proj-a"; B="$T/proj-b"; mkdir -p "$A" "$B"

new_home() {  # $1 = home folder; installs the five program files
    mkdir -p "$1/.nexushell"
    cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" \
       "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$1/.nexushell/"
}
py() { python3 "$SRC/nexushell.py" "$@"; }

# ---------------------------------------------------------------
# S1 - shell tagging through the engine itself
# ---------------------------------------------------------------
H1="$T/home1"; new_home "$H1"
export NEXUSHELL_HOME="$H1/.nexushell"
py remember "git status" "$A" bash >/dev/null
py remember "git stash list" "$A" fish >/dev/null
py remember "git stash show" "$A" >/dev/null
py remember "git fetch" "$A" zsh >/dev/null
MEM="$NEXUSHELL_HOME/memory.jsonl"
eq "S1a a bash remember is tagged bash" \
   "$(grep -c '"cmd": "git status".*"shell": "bash"' "$MEM")" "1"
eq "S1b a fish remember is tagged fish" \
   "$(grep -c '"cmd": "git stash list".*"shell": "fish"' "$MEM")" "1"
eq "S1c a two-argument remember stays untagged" \
   "$(grep '"cmd": "git stash show"' "$MEM" | grep -c 'shell')" "0"
eq "S1d an unrecognized shell value stores untagged, never invents a tag" \
   "$(grep '"cmd": "git fetch"' "$MEM" | grep -c 'shell')" "0"

# ---------------------------------------------------------------
# S2 - the bash face tags bash, and exports the asking shell
# ---------------------------------------------------------------
H2="$T/home2"; new_home "$H2"; printf '# my bashrc\n' > "$H2/.bashrc"
OUT=$(HOME="$H2" NEXUSHELL_HOME="$H2/.nexushell" bash -c '
  cd "$1" || exit 9
  . "$HOME/.nexushell/nexushell.bash"
  echo "askingshell: $NEXUSHELL_SHELL"
  history -s "git status"
  _nexus_remember
' _ "$A")
has "S2a the bash face exports NEXUSHELL_SHELL=bash" "$OUT" "askingshell: bash"
eq "S2b a command run in bash is remembered tagged bash" \
   "$(grep -c '"cmd": "git status".*"shell": "bash"' "$H2/.nexushell/memory.jsonl")" "1"

# ---------------------------------------------------------------
# S3 - the fish face tags fish (real fish, fish_postexec road)
# ---------------------------------------------------------------
if [ -n "$FISH" ]; then
    H3="$T/home3"; new_home "$H3"
    OUT=$(env HOME="$H3" NEXUSHELL_HOME="$H3/.nexushell" XDG_DATA_HOME="$T/xdg3" \
        "$FISH" -c 'source $NEXUSHELL_HOME/nexushell.fish; echo "askingshell: $NEXUSHELL_SHELL"; emit fish_postexec "probe-fish-cmd"')
    has "S3a the fish face sets NEXUSHELL_SHELL=fish" "$OUT" "askingshell: fish"
    eq "S3b a command run in fish is remembered tagged fish" \
       "$(grep -c '"cmd": "probe-fish-cmd".*"shell": "fish"' "$H3/.nexushell/memory.jsonl")" "1"
else
    skip "S3a the fish face sets NEXUSHELL_SHELL=fish (no fish binary)"
    skip "S3b a command run in fish is remembered tagged fish (no fish binary)"
fi

# ---------------------------------------------------------------
# S4 - an old-format memory file (no shell field) never breaks
# ---------------------------------------------------------------
H4="$T/home4"; new_home "$H4"
export NEXUSHELL_HOME="$H4/.nexushell"
cat > "$NEXUSHELL_HOME/memory.jsonl" << 'EOF'
{"v": 1, "kind": "nexushell-memory"}
{"cmd": "git status", "cwd": "/old", "ts": 100}
{"cmd": "git stash list", "cwd": "/old", "ts": 200}
{"cmd": "git stash list", "cwd": "/old", "ts": 300}
EOF
eq "S4a old memory loads: stats counts its entries" \
   "$(py stats | head -1)" "entries: 3"
eq "S4b old memory suggests by the original order (frequency next)" \
   "$(py suggest --one 'git st' /old)" "git stash list"
eq "S4c smart counts old entries as untagged" \
   "$(py smart | grep 'untagged:')" "  untagged: 3"
py remember "git status" "/old" bash >/dev/null
eq "S4d a tagged entry joins the old file without breaking it" \
   "$(py stats | head -1)" "entries: 4"

# ---------------------------------------------------------------
# S5 - the ranking order, on fixed fixtures
# Fixture 1: every entry in /fix. git alpha: bash x2. git beta:
# fish x3. git gamma: untagged x1 (the newest). Frequency alone
# would order beta, alpha, gamma - and with no shell known, the
# mechanism must reproduce exactly that original order.
# ---------------------------------------------------------------
H5="$T/home5"; new_home "$H5"
export NEXUSHELL_HOME="$H5/.nexushell"
cat > "$NEXUSHELL_HOME/memory.jsonl" << 'EOF'
{"v": 1, "kind": "nexushell-memory"}
{"cmd": "git alpha", "cwd": "/fix", "ts": 100, "shell": "bash"}
{"cmd": "git beta", "cwd": "/fix", "ts": 100, "shell": "fish"}
{"cmd": "git alpha", "cwd": "/fix", "ts": 200, "shell": "bash"}
{"cmd": "git beta", "cwd": "/fix", "ts": 200, "shell": "fish"}
{"cmd": "git beta", "cwd": "/fix", "ts": 300, "shell": "fish"}
{"cmd": "git gamma", "cwd": "/fix", "ts": 400}
EOF
# S5a and S5f premise "no shell known": the asking shell must be
# scrubbed from the environment first - a loaded face exports
# NEXUSHELL_SHELL, and the engine rightly honors it (see S5e), so
# an unscrubbed run inherits the ambient shell and these two checks
# measure the room instead of the fixture. (Found on the MSI,
# 2026-11-29: 54/56 under a bash face, 56/56 under fish or unset.)
eq "S5a no shell known: the original order (folder, frequency, recency)" \
   "$(NEXUSHELL_SHELL= py suggest 'git' /fix | tr '\n' ' ')" "git beta git alpha git gamma "
eq "S5b asking from fish: the fish-learned command leads" \
   "$(py suggest --shell fish 'git' /fix | tr '\n' ' ')" "git beta git alpha git gamma "
eq "S5c asking from bash: the shell key outranks frequency" \
   "$(py suggest --shell bash 'git' /fix | tr '\n' ' ')" "git alpha git beta git gamma "
eq "S5d --one from bash takes the bash-learned command" \
   "$(py suggest --one --shell bash 'git' /fix)" "git alpha"
eq "S5e the environment variable names the asking shell the same way" \
   "$(NEXUSHELL_SHELL=bash py suggest 'git' /fix | tr '\n' ' ')" "git alpha git beta git gamma "
eq "S5f an unrecognized shell value falls back to the original order" \
   "$(NEXUSHELL_SHELL= py suggest --shell zsh 'git' /fix | tr '\n' ' ')" "git beta git alpha git gamma "

# Fixture 2: the folder key still outranks the shell key.
# git delta: fish x5 in /elsewhere. git epsilon: bash x1 in /fix.
# Asked from /fix as fish, the folder-local command must lead.
H6="$T/home6"; new_home "$H6"
export NEXUSHELL_HOME="$H6/.nexushell"
cat > "$NEXUSHELL_HOME/memory.jsonl" << 'EOF'
{"v": 1, "kind": "nexushell-memory"}
{"cmd": "git delta", "cwd": "/elsewhere", "ts": 100, "shell": "fish"}
{"cmd": "git delta", "cwd": "/elsewhere", "ts": 200, "shell": "fish"}
{"cmd": "git delta", "cwd": "/elsewhere", "ts": 300, "shell": "fish"}
{"cmd": "git delta", "cwd": "/elsewhere", "ts": 400, "shell": "fish"}
{"cmd": "git delta", "cwd": "/elsewhere", "ts": 500, "shell": "fish"}
{"cmd": "git epsilon", "cwd": "/fix", "ts": 100, "shell": "bash"}
EOF
eq "S5g the folder key outranks the shell key" \
   "$(py suggest --shell fish 'git' /fix | tr '\n' ' ')" "git epsilon git delta "

# ---------------------------------------------------------------
# S6 - nexus smart against a known fixture, byte for byte
# ---------------------------------------------------------------
H7="$T/home7"; new_home "$H7"
export NEXUSHELL_HOME="$H7/.nexushell"
cat > "$NEXUSHELL_HOME/memory.jsonl" << 'EOF'
{"v": 1, "kind": "nexushell-memory"}
{"cmd": "git status", "cwd": "/a", "ts": 100, "shell": "bash"}
{"cmd": "git status", "cwd": "/a", "ts": 200, "shell": "bash"}
{"cmd": "make test", "cwd": "/b", "ts": 300, "shell": "bash"}
{"cmd": "git status", "cwd": "/b", "ts": 400, "shell": "fish"}
{"cmd": "ls -la", "cwd": "/a", "ts": 500, "shell": "fish"}
{"cmd": "ls -la", "cwd": "/b", "ts": 600, "shell": "fish"}
{"cmd": "pwd", "cwd": "/a", "ts": 700}
EOF
eq "S6 the smart readout is the fixture's counts, exactly" \
   "$(py smart)" "entries: 7
shells:
  bash: 3
  fish: 3
  untagged: 1
top commands (bash):
  2x  git status
  1x  make test
top commands (fish):
  2x  ls -la
  1x  git status
top commands (untagged):
  1x  pwd
top folders:
  4x  /a
  3x  /b"

# ---------------------------------------------------------------
# S7 - form: every rule in the table, in both directions
# ---------------------------------------------------------------
export NEXUSHELL_HOME="$H1/.nexushell"
eq "S7a bash assignment to fish"        "$(py form 'FOO=bar' fish)" "set FOO bar"
eq "S7b bash export to fish"            "$(py form 'export FOO=/opt/bin' fish)" "set -gx FOO /opt/bin"
eq "S7c bash && to fish"                "$(py form 'make test && echo ok' fish)" "make test; and echo ok"
eq "S7d bash || to fish"                "$(py form 'make test || echo failed' fish)" "make test; or echo failed"
eq "S7e bash . to fish source"          "$(py form '. ~/.bashrc' fish)" "source ~/.bashrc"
eq "S7f fish set to bash"               "$(py form 'set FOO bar' bash)" "FOO=bar"
eq "S7g fish set -gx to bash export"    "$(py form 'set -gx FOO /opt/bin' bash)" "export FOO=/opt/bin"
eq "S7h fish ; and to bash &&"          "$(py form 'make test; and echo ok' bash)" "make test && echo ok"
eq "S7i fish ; or to bash ||"           "$(py form 'make test; or echo failed' bash)" "make test || echo failed"
eq "S7j fish source to bash ."          "$(py form 'source ~/.config/fish/config.fish' bash)" ". ~/.config/fish/config.fish"
eq "S7k the empty value, bash to fish"  "$(py form 'FOO=' fish)" 'set FOO ""'
eq "S7l the empty value, fish to bash"  "$(py form 'set FOO ""' bash)" "FOO="

# ---------------------------------------------------------------
# S8 - form: outside the table is a plain refusal, exit 1
# ---------------------------------------------------------------
refuses() {  # $1 = name, $2 = line, $3 = target
    OUT=$(py form "$2" "$3"); RC=$?
    eq "$1 (the plain refusal line)" "$OUT" "form: no deterministic form known for this line"
    eq "$1 (exit 1)" "$RC" "1"
}
refuses "S8a a pipe"                  'ls -la | grep foo'        fish
refuses "S8b quotes"                  'echo "hi there"'          fish
refuses "S8c a substitution"          'echo $(date)'             fish
refuses "S8d two && in one line"      'make a && make b && make c' fish
refuses "S8e a plain command"         'make test'                fish
refuses "S8f a multi-token set value" 'set X a b'                bash
refuses "S8g rules do not compose"    'FOO=bar && make'          fish
refuses "S8h a \$ value"              'PATH=$PATH:/x'            fish

# ---------------------------------------------------------------
# S9 - the Guide's both-shells step, in a real guide run
# ---------------------------------------------------------------
if [ -n "$FISH" ]; then
    HG="$T/homeG"; mkdir -p "$HG"; printf '# my bashrc\n' > "$HG/.bashrc"
    OUT=$(printf '' | env HOME="$HG" NEXUSHELL_HOME="$HG/.nexushell" \
        bash "$SRC/NexuShell_Guide.sh"); RC=$?
    eq "S9a the guide run exits 0" "$RC" "0"
    has "S9b the both-shells step is present" "$OUT" "Step 4 of 7 - both shells, one memory"
    has "S9c the guide states the bash face's state" "$OUT" "Bash face: on"
    has "S9d the guide states the fish face's state" "$OUT" "Fish face: on"
    has "S9e the guide teaches that the memory travels" "$OUT" "travel between the shells"
    has "S9f the finale shows the per-shell learning counts" "$OUT" \
        "What the memory has learned so far, per shell"
    has "S9g the finale's counts are the smart readout's" "$OUT" "entries: 0"
    has "S9h the finale is step 7 of 7" "$OUT" "Step 7 of 7 - your environments"
else
    SKIP=$((SKIP+8)); echo "NOT RUN  S9 guide both-shells checks (no fish binary)"
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

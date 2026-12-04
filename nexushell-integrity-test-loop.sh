#!/bin/bash
# NexuShell integrity test loop. Proves, against a throwaway HOME:
# (1) shells writing at once never lose each other's commands, and
#     a rewrite is atomic and keeps the file's mode and its symlink;
# (2) the fish face honours fish's privacy - a command that starts
#     with a space, or any command in private mode, is never
#     remembered - and fish-sync never duplicates what fish
#     already recorded;
# (3) the bash face never re-records an old line: not on an empty
#     Enter, not for a command bash kept out of its history, and
#     not for the previous session's last command at the first prompt;
# (4) with XDG_CONFIG_HOME set, the fish block goes where fish reads it.
# fish checks need a fish binary; without one they are NOT RUN.
SRC="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d)
export HOME="$T/home"; mkdir -p "$HOME"
export NEXUSHELL_HOME="$HOME/.nexushell"
export XDG_DATA_HOME="$T/xdg"; export XDG_CONFIG_HOME="$T/xdgconf"
MEM="$NEXUSHELL_HOME/memory.jsonl"
py() { python3 "$SRC/nexushell.py" "$@"; }
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
skip() { SKIP=$((SKIP+1)); echo "NOT RUN  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
count() { local n; n=$(grep -c "$1" "$MEM" 2>/dev/null); echo "${n:-0}"; }

mkdir -p "$NEXUSHELL_HOME"
cp "$SRC/nexushell.py" "$SRC/nexushell.bash" "$SRC/nexushell.fish" \
   "$SRC/venv-wizard.sh" "$SRC/venv-wizard.fish" "$NEXUSHELL_HOME/"

# I1 four writers at once, 40 commands each: every one is kept
py remember "seed" "$T" bash 0 >/dev/null
for w in a b c d; do
  ( for i in $(seq 1 40); do py remember "cmd-$w-$i" "$T" bash 0 >/dev/null; done ) &
done
wait
eq "I1a 4 concurrent writers x 40: all 160 kept" "$(count '"cmd-')" "160"
eq "I1b the header is still the first line, once" "$(grep -c '"kind": "nexushell-memory"' "$MEM")" "1"
python3 - "$MEM" <<'PY' && ok "I1c every line is whole JSON" || bad "I1c every line is whole JSON"
import json, sys
for line in open(sys.argv[1]):
    json.loads(line)
PY

# I2 a rewrite (forget, in a named book) is atomic and keeps the mode
py memory-book new scratch >/dev/null
py memory-book use scratch >/dev/null
BOOK="$NEXUSHELL_HOME/books/scratch.jsonl"
py remember "keep me" "$T" >/dev/null
py remember "drop me" "$T" >/dev/null
chmod 640 "$BOOK"
py forget "drop me" >/dev/null
eq "I2a forget removed the command" "$(grep -c 'drop me' "$BOOK")" "0"
eq "I2b forget kept the other command" "$(grep -c 'keep me' "$BOOK")" "1"
eq "I2c a rewrite keeps the file's mode" "$(stat -c %a "$BOOK")" "640"
eq "I2d no temp files are left behind" "$(ls -A "$NEXUSHELL_HOME/books" | grep -c '^\.nx-atomic-')" "0"

# I3 a symlinked book is written through its link, never replaced
mv "$BOOK" "$T/real-scratch.jsonl"; ln -s "$T/real-scratch.jsonl" "$BOOK"
py remember "drop me too" "$T" >/dev/null
py forget "drop me too" >/dev/null
[ -L "$BOOK" ] && ok "I3a the book is still a symlink after a rewrite" || bad "I3a the book is still a symlink after a rewrite"
eq "I3b the rewrite landed in the real file" "$(grep -c 'keep me' "$T/real-scratch.jsonl")" "1"
py memory-book use main >/dev/null

# I4 a damaged last line (no newline) never swallows the next entry
printf '%s' '{"cmd": "half' >> "$MEM"
py remember "after damage" "$T" bash 0 >/dev/null
eq "I4 the next entry lands on its own line" "$(grep -c '^{"cmd": "after damage"' "$MEM")" "1"

# I5 fish-sync: a command remembered FROM fish is not re-added to
# fish's history when fish already holds it (fish stamped it a
# second earlier); a bash command is added once
FH="$T/fish_history"
printf -- '- cmd: echo from-fish\n  when: 1000\n' > "$FH"
python3 - "$MEM" <<'PY'
import json, sys
with open(sys.argv[1], "a") as f:
    f.write(json.dumps({"cmd": "echo from-fish", "cwd": "/x", "ts": 1001, "shell": "fish"}) + "\n")
    f.write(json.dumps({"cmd": "echo from-bash", "cwd": "/x", "ts": 1002, "shell": "bash"}) + "\n")
PY
py fish-sync "$FH" >/dev/null
py fish-sync "$FH" >/dev/null
eq "I5a a fish command already in fish's history is not duplicated" "$(grep -c '^- cmd: echo from-fish$' "$FH")" "1"
eq "I5b a bash command is added once, even over two syncs" "$(grep -c '^- cmd: echo from-bash$' "$FH")" "1"

# I6 the bash face: an empty Enter and a command kept out of
# history do not re-record the last line; the first prompt does
# not record an earlier session's command
OUT=$(bash --norc --noprofile -c '
  set -o history
  HISTFILE=/dev/null
  . "$NEXUSHELL_HOME/nexushell.bash"
  history -s "echo from-an-earlier-session"
  _nexus_prompt_hook                     # first prompt: baseline only
  history -s "echo nx-one"; _nexus_prompt_hook
  cd /tmp; _nexus_prompt_hook            # empty Enter in another folder
  _nexus_prompt_hook                     # and again
  history -s "echo nx-two"; _nexus_prompt_hook
' 2>&1)
eq "I6a the first prompt does not record the earlier session's command" "$(count 'from-an-earlier-session')" "0"
eq "I6b a new command is remembered once" "$(count '"echo nx-one"')" "1"
eq "I6c an empty Enter elsewhere does not re-record it" "$(grep '"echo nx-one"' "$MEM" | grep -c '"cwd": "/tmp"')" "0"
eq "I6d the next new command is remembered" "$(count '"echo nx-two"')" "1"

# I7 the fish face: a leading-space command and private mode are
# never remembered (a real interactive fish, through a pty)
if command -v fish >/dev/null 2>&1 && command -v script >/dev/null 2>&1; then
  mkdir -p "$XDG_CONFIG_HOME/fish"
  printf 'source %s\n' "$NEXUSHELL_HOME/nexushell.fish" > "$XDG_CONFIG_HOME/fish/config.fish"
  printf 'echo nx-fish-public\n export NX_FISH_SECRET=hunter2\nexit\n' \
    | timeout --foreground -k 5 30 script -qc "fish -i" /dev/null >/dev/null 2>&1
  eq "I7a a normal fish command is remembered" "$(count 'nx-fish-public')" "1"
  eq "I7b a fish command starting with a space is not remembered" "$(count 'hunter2')" "0"
  printf 'echo nx-fish-private\nexit\n' \
    | timeout --foreground -k 5 30 script -qc "fish --private -i" /dev/null >/dev/null 2>&1
  eq "I7c nothing is remembered in fish private mode" "$(count 'nx-fish-private')" "0"
  printf 'exit\n' | timeout --foreground -k 5 30 script -qc "fish -i" /dev/null >/dev/null 2>&1
  eq "I7d the secret never reaches fish's history through fish-sync" "$(n=$(grep -c hunter2 "$XDG_DATA_HOME/fish/fish_history" 2>/dev/null); echo "${n:-0}")" "0"
else
  for c in "I7a a normal fish command is remembered" \
           "I7b a fish command starting with a space is not remembered" \
           "I7c nothing is remembered in fish private mode" \
           "I7d the secret never reaches fish's history through fish-sync"; do
    skip "$c (no fish or script binary)"
  done
fi

# I8 with XDG_CONFIG_HOME set, the fish block goes where fish reads
# it, and the bash card reads it from there too
if command -v fish >/dev/null 2>&1; then
  X8="$T/xdg8"
  OUT=$(XDG_CONFIG_HOME="$X8" fish -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_on' 2>&1)
  eq "I8a fish nexus_on writes \$XDG_CONFIG_HOME/fish/config.fish" "$(grep -c '^# >>> nexushell >>>$' "$X8/fish/config.fish" 2>/dev/null)" "1"
  [ ! -e "$HOME/.config/fish/config.fish" ] && ok "I8b nothing is written to ~/.config when XDG_CONFIG_HOME is elsewhere" \
    || bad "I8b nothing is written to ~/.config when XDG_CONFIG_HOME is elsewhere"
  OUT=$(XDG_CONFIG_HOME="$X8" bash --norc --noprofile -c '. "$NEXUSHELL_HOME/nexushell.bash"; _nexus_card')
  case "$OUT" in *"The fish face: on"*) ok "I8c the bash card finds the fish face under XDG_CONFIG_HOME" ;;
    *) bad "I8c the bash card finds the fish face under XDG_CONFIG_HOME" ;; esac
  OUT=$(XDG_CONFIG_HOME="$X8" fish -c 'source $NEXUSHELL_HOME/nexushell.fish; nexus_off' 2>&1)
  eq "I8d fish nexus_off removes the block from there" "$(grep -c '^# >>> nexushell >>>$' "$X8/fish/config.fish")" "0"
else
  for c in "I8a fish nexus_on writes \$XDG_CONFIG_HOME/fish/config.fish" \
           "I8b nothing is written to ~/.config when XDG_CONFIG_HOME is elsewhere" \
           "I8c the bash card finds the fish face under XDG_CONFIG_HOME" \
           "I8d fish nexus_off removes the block from there"; do
    skip "$c (no fish binary)"
  done
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

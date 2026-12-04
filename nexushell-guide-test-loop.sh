#!/bin/bash
# NexuShell_Guide test loop (MS sandbox). Proves the guided setup
# against throwaway HOMEs with scripted stdin: the fish-present
# path against a real fish, the fish-absent paths with fish hidden
# from PATH, and the Double-Ask install path with SHIMMED sudo and
# package manager - a stub fish is "installed", never a real one.
# No real sudo and no real package install ever runs here.
SRC="$(cd "$(dirname "$0")" && pwd)"
# fish reads $XDG_CONFIG_HOME/fish/config.fish when it is set (CI
# runners set it); this loop's throwaway HOME owns the config.
unset XDG_CONFIG_HOME
T=$(mktemp -d)
PASS=0; FAIL=0; SKIP=0
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL  $1"; }
eq()   { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "      want: $3"; echo "      got:  $2"; }; }
has()  { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1"; echo "      missing: $3" ;; esac; }
hasnt() { case "$2" in *"$3"*) bad "$1"; echo "      should not contain: $3" ;; *) ok "$1" ;; esac; }

FISH=$(command -v fish || true)

# A PATH holding every system tool EXCEPT fish, for the absent runs.
SYSBIN="$T/sysbin"; mkdir -p "$SYSBIN"
for d in /usr/bin /bin; do
    for f in "$d"/*; do
        b=$(basename "$f")
        [ "$b" = "fish" ] && continue
        [ -e "$SYSBIN/$b" ] || ln -s "$f" "$SYSBIN/$b" 2>/dev/null
    done
done

# Shimmed sudo + apt-get in a fresh folder per run: sudo logs its
# argv and passes through; apt-get logs its argv and "installs" a
# stub fish that logs how it was called. Nothing real is installed.
make_stubs() {  # $1 = folder
    mkdir -p "$1"
    cat > "$1/sudo" << EOF
#!/bin/bash
echo "sudo \$*" >> "$1/stub.log"
exec "\$@"
EOF
    cat > "$1/apt-get" << EOF
#!/bin/bash
echo "apt-get \$*" >> "$1/stub.log"
cat > "$1/fish" << 'FISHEOF'
#!/bin/bash
echo "fish \$*" >> "$1/fish.log"
exit 0
FISHEOF
chmod +x "$1/fish"
exit 0
EOF
    chmod +x "$1/sudo" "$1/apt-get"
}

run_guide() {  # $1 = HOME, $2 = PATH, $3 = stdin text; prints output
    printf '%s' "$3" | env HOME="$1" PATH="$2" NEXUSHELL_HOME="$1/.nexushell" \
        bash "$SRC/NexuShell_Guide.sh"
}

new_home() {  # $1 = HOME
    mkdir -p "$1"
    printf '# my bashrc\n' > "$1/.bashrc"
}

# ---------------------------------------------------------------
# G1/G5/G6 - fish present (real fish): face on, starter env, finale
# ---------------------------------------------------------------
if [ -n "$FISH" ]; then
    HA="$T/homeA"; new_home "$HA"
    OUT=$(run_guide "$HA" "$PATH" ""); RC=$?
    eq "G1a fish-present run exits 0" "$RC" "0"
    eq "G1b bash block added exactly once" \
       "$(grep -c '^# >>> nexushell >>>$' "$HA/.bashrc")" "1"
    eq "G1c fish block added exactly once" \
       "$(grep -c '^# >>> nexushell >>>$' "$HA/.config/fish/config.fish")" "1"
    has "G1d the activation mark is printed" "$OUT" "A product of MathSphere Nexus"
    has "G1e the guide says the ghost text is working" "$OUT" "ghost text"
    has "G1f the finale presents the activation card" "$OUT" "NexuShell Activated"
    has "G1g the finale's card carries the COMMANDS.md pointer" "$OUT" \
        "Every command is listed in COMMANDS.md."
    has "G1h the finale names the wizard on in both shells" "$OUT" "The venv wizard: on"
    [ -f "$HA/.nexushell/venv-wizard.fish" ] \
        && ok "G1i the fifth program file (venv-wizard.fish) is copied in" \
        || bad "G1i the fifth program file (venv-wizard.fish) is copied in"
    [ -f "$HA/.nexushell/nexushell-station.py" ] \
        && ok "G1j the sixth program file (nexushell-station.py) is copied in" \
        || bad "G1j the sixth program file (nexushell-station.py) is copied in"
    [ -f "$HA/.virtualenvs/NexuShell/bin/activate" ] \
        && ok "G5a starter environment NexuShell is created" \
        || bad "G5a starter environment NexuShell is created"
    eq "G5b the finale list contains NexuShell" \
       "$(printf '%s\n' "$OUT" | grep -c -x 'NexuShell')" "1"

    # G6 - re-run in the same HOME: idempotent, nothing duplicated
    OUT=$(run_guide "$HA" "$PATH" ""); RC=$?
    eq "G6a re-run exits 0" "$RC" "0"
    eq "G6b re-run adds no second bash block" \
       "$(grep -c '^# >>> nexushell >>>$' "$HA/.bashrc")" "1"
    eq "G6c re-run adds no second fish block" \
       "$(grep -c '^# >>> nexushell >>>$' "$HA/.config/fish/config.fish")" "1"
    has "G6d re-run reports what is already done" "$OUT" "already"

    # G8 - the tour: a fresh full run's output carries the Step 6
    # teaching and the renumbered Step 7 finale, and no "of 6" label
    OUT8=$(run_guide "$HA" "$PATH" ""); RC=$?
    eq "G8a tour run exits 0" "$RC" "0"
    has "G8b the tour header appears" "$OUT8" "Step 6 of 7"
    has "G8c the finale is renumbered to Step 7" "$OUT8" "Step 7 of 7"
    has "G8d the tour teaches the Arbiter's seal" "$OUT8" "nexus seal"
    has "G8e the tour teaches the seal as a fingerprint" "$OUT8" "fingerprint"
    has "G8f the tour teaches project books" "$OUT8" ".nexushell-book"
    has "G8g the tour teaches nexus form" "$OUT8" "nexus form"
    has "G8h the tour teaches nexus forget" "$OUT8" "nexus forget"
    hasnt "G8i no step is labelled of 6 any more" "$OUT8" "of 6"
else
    SKIP=$((SKIP+7)); echo "NOT RUN  G1/G5/G6 fish-present checks (no fish binary)"
    SKIP=$((SKIP+9)); echo "NOT RUN  G8 tour checks (no fish binary)"
fi

# ---------------------------------------------------------------
# G2 - fish absent, no at ask #1: nothing installed, setup completes
# ---------------------------------------------------------------
HB="$T/homeB"; new_home "$HB"
SB="$T/stubB"; make_stubs "$SB"
OUT=$(run_guide "$HB" "$SB:$SYSBIN" "no
"); RC=$?
OUTB="$OUT"
eq "G2a fish-absent no-run exits 0" "$RC" "0"
[ ! -e "$SB/stub.log" ] && ok "G2b no install was attempted" || bad "G2b no install was attempted"
has "G2c the later line is printed" "$OUT" "Later, any time:"
eq "G2d the rest of setup completes (bash block added)" \
   "$(grep -c '^# >>> nexushell >>>$' "$HB/.bashrc")" "1"
[ -f "$HB/.virtualenvs/NexuShell/bin/activate" ] \
    && ok "G2e the starter environment is still created" \
    || bad "G2e the starter environment is still created"

# ---------------------------------------------------------------
# G3 - fish absent, yes at #1, wrong second answer: no install
# ---------------------------------------------------------------
HC="$T/homeC"; new_home "$HC"
SC="$T/stubC"; make_stubs "$SC"
OUT=$(run_guide "$HC" "$SC:$SYSBIN" "yes
yes please
"); RC=$?
eq "G3a wrong-second-answer run exits 0" "$RC" "0"
[ ! -e "$SC/stub.log" ] && [ ! -e "$SC/fish" ] \
    && ok "G3b no install was attempted on a wrong second answer" \
    || bad "G3b no install was attempted on a wrong second answer"
has "G3c the skip is reported as not agreed" "$OUT" "Not agreed"
eq "G3d the rest of setup completes (bash block added)" \
   "$(grep -c '^# >>> nexushell >>>$' "$HC/.bashrc")" "1"

# ---------------------------------------------------------------
# G4 - fish absent, yes + "yes install": the named command runs
# through the shims, and face activation is attempted on the stub
# ---------------------------------------------------------------
HD="$T/homeD"; new_home "$HD"
SD="$T/stubD"; make_stubs "$SD"
OUT=$(run_guide "$HD" "$SD:$SYSBIN" "yes
yes install
"); RC=$?
eq "G4a yes-install run exits 0" "$RC" "0"
has "G4b ask #2 named the exact command first" "$OUT" "sudo apt-get install -y fish"
[ -f "$SD/stub.log" ] && has "G4c the install ran through sudo with the named command" \
    "$(cat "$SD/stub.log")" "sudo apt-get install -y fish" \
    || bad "G4c the install ran through sudo with the named command"
[ -f "$SD/fish.log" ] && has "G4d face activation was attempted against the stub fish" \
    "$(cat "$SD/fish.log")" "nexus_on" \
    || bad "G4d face activation was attempted against the stub fish"

# ---------------------------------------------------------------
# G7 - the explanation precedes the first question (run B's output)
# ---------------------------------------------------------------
PLAN_LINE=$(printf '%s\n' "$OUTB" | grep -n 'whole process' | head -1 | cut -d: -f1)
ASK_LINE=$(printf '%s\n' "$OUTB" | grep -n 'Do you want to install fish' | head -1 | cut -d: -f1)
if [ -n "$PLAN_LINE" ] && [ -n "$ASK_LINE" ] && [ "$PLAN_LINE" -lt "$ASK_LINE" ]; then
    ok "G7 the whole process is explained before the first question"
else
    bad "G7 the whole process is explained before the first question"
    echo "      plan line: $PLAN_LINE  ask line: $ASK_LINE"
fi

echo "----------------------------------------"
echo "RESULT: $PASS passed, $FAIL failed, $SKIP not run"
rm -rf "$T"
[ "$FAIL" = "0" ]

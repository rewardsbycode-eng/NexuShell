#!/usr/bin/env python3
"""NexuShell Configuration Station - a local web page for the
same engine the terminal drives (spec Part 7; AVS rulings Q3/Q5).

Standard library only. The server binds 127.0.0.1 ONLY, on the
station_port from config.json, and is started in the foreground
by `nexus station` (Ctrl-C stops it). A per-launch random token
guards every endpoint: the launch URL carries it once, the first
visit trades it for an HttpOnly session cookie, and the token
itself lives only in this process's memory - when the station
stops, the token is gone. If a station password is set (nexus
station-password; only a salted hash is stored), the page opens
on a lock screen and no action runs until it is unlocked.

Every button runs the SAME engine operation as its terminal
command, through /run, and every result panel shows the exact
command that ran and its real output and exit code. The station
holds no state of its own beyond the server process and writes
nothing the terminal commands would not write.

What the station cannot do, stated on the page itself:
- It cannot start training capture in a terminal that is
  already open: a recorded session needs its own shell. It
  CAN open a NEW terminal with capture already on (the new
  shell's face starts the recorded session there), and it
  can show capture's status and finalize it.
- It cannot activate an environment in a terminal that is
  already open: activation changes that shell's own process,
  and no outside process can reach into it. The station manages
  environments (create / list / remove), shows the activation
  command, and can launch a NEW terminal already activated.
- It cannot set or clear the station password: that is the
  terminal's `nexus station-password`, where getpass can ask
  without echo.
- The main memory book's protections are the engine's, and
  they apply here exactly as in the terminal.

Debug mode (the terminal's mirror): when the one persistent
debug setting is on (the terminal's `nexus debug on`), every
operation result the station answers - the command, its
stdout, its stderr, and its exit, refusals included - is
also printed to the terminal the station server runs in, so
a person watching that terminal sees the steps, the errors,
and all. The station reads the setting fresh for every
answer, so a flip in a terminal starts or stops the mirror
with the next operation - no restart. The page shows the
debug state, and while the setting is on it offers an Off
button: this page can turn debug off, never on - turning it
on is a terminal act. The page, its answers, and the HTTP
log are exactly the same with debug on or off; only the
server's terminal changes.
"""

import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "nexushell.py")
sys.path.insert(0, HERE)
import nexushell as engine_mod  # the engine, for its config machinery

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")
TERMINALS = ("ptyxis", "gnome-terminal", "kgx", "konsole",
             "xfce4-terminal", "xterm")
REFUSED_OPS = ("station", "station-password", "circuit")

# Debug mirror sources. The user's door is the persistent
# debug setting: the engine's one setting, read fresh for
# every answer through engine_mod.debug_enabled, so a flip
# in a terminal starts or stops the mirror with the next
# operation - no restart. The second source is a test-only
# environment variable, NEXUSHELL_STATION_DEBUG, which holds
# the mirror on for this process alone. The variable is
# deliberately NOT documented in the user docs (this file's
# docstring, the engine's usage text, COMMANDS.md): it
# exists so the station's own tests can force the mirror for
# one process without touching the user's setting. Do not
# document it; if it is ever removed, the setting remains
# the whole story.
DEBUG_ENV = os.environ.get("NEXUSHELL_STATION_DEBUG", "") \
    .strip().lower() in ("1", "on", "true")
_debug_lock = threading.Lock()


def mirror_active():
    """Is the terminal mirror on for the next answer? The
    test-only env variable holds it on for this process;
    otherwise the persistent setting decides, read fresh on
    every call through the engine's own helper."""
    return DEBUG_ENV or engine_mod.debug_enabled()


def debug_mirror(result, label=""):
    """Print one operation result - command, stdout, stderr,
    exit - to the server's own terminal, when the mirror is
    on. A no-op when it is off, so the terminal stays exactly
    as quiet as it has always been. The result itself is not
    touched: the page receives the same dict either way."""
    if not mirror_active():
        return
    command = result.get("command") or label or "station operation"
    lines = [f"[station debug] {command}"]
    for key in ("stdout", "stderr"):
        text = (result.get(key) or "").rstrip("\n")
        if text:
            prefix = f"  {key}: "
            body = text.split("\n")
            lines.append(prefix + body[0])
            lines.extend(" " * len(prefix) + line
                         for line in body[1:])
    code = result.get("exit")
    lines.append(f"  exit: {code if code is not None else '-'}")
    with _debug_lock:
        print("\n".join(lines), flush=True)


def public_ops():
    """The /run whitelist, derived from the engine's own
    dispatch: every public op except the refused ones above.
    `station` would nest a server, `station-password` needs a
    real terminal for getpass, and `circuit` is the terminal's
    own heavyweight self-check - all three are refused here,
    plainly. Internal ops (first token starting with _) are
    refused by construction: none are in the dispatch."""
    with open(ENGINE, "r", encoding="utf-8") as f:
        src = f.read()
    ops = []
    for m in re.finditer(r'op == "([a-z][a-z0-9-]*)"', src):
        if m.group(1) not in ops:
            ops.append(m.group(1))
    return [o for o in ops if o not in REFUSED_OPS]


def station_home():
    return engine_mod.home()


def venv_home():
    return os.path.join(os.path.expanduser("~"), ".virtualenvs")


def list_envs():
    base = venv_home()
    if not os.path.isdir(base):
        return []
    return sorted(d for d in os.listdir(base)
                  if os.path.isdir(os.path.join(base, d)))


def face_path():
    p = os.path.join(station_home(), "nexushell.bash")
    return p if os.path.isfile(p) else None


FACE_FILES = {"bash": "nexushell.bash", "fish": "nexushell.fish"}


def face_path_for(shell_name):
    """The face file for a shell family (bash / fish), or None
    when that shell has no face or the file is not installed."""
    fname = FACE_FILES.get(shell_name or "")
    if not fname:
        return None
    p = os.path.join(station_home(), fname)
    return p if os.path.isfile(p) else None


def shell_face(shell_path):
    """The NexuShell face family a shell binary belongs to -
    "bash" or "fish" - or None for a faceless shell, which the
    station can only launch plainly."""
    base = os.path.basename(shell_path or "")
    return base if base in FACE_FILES else None


def _shell_exists(path):
    return os.path.isfile(path) and os.access(path, os.X_OK)


def detect_shells(shells_path="/etc/shells", exists=None):
    """The shells this machine offers, read from /etc/shells:
    comments and blanks skipped, duplicates collapsed, and
    only entries that really exist as executables kept. Each
    entry is labelled by its basename: bash and fish carry a
    NexuShell face; every other shell is a plain launch only.
    `exists` is injectable so the test loop can prove the
    filtering without depending on the host's /etc/shells."""
    if exists is None:
        exists = _shell_exists
    found = []
    seen = set()
    try:
        with open(shells_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    for line in lines:
        path = line.strip()
        if not path or path.startswith("#") or path in seen:
            continue
        seen.add(path)
        if not exists(path):
            continue
        base = os.path.basename(path)
        faced = base in FACE_FILES
        found.append({
            "path": path, "name": base, "face": faced,
            "label": "NexuShell face" if faced
                     else "plain launch only — no NexuShell face"})
    return found


def chosen_shell():
    """The shell new terminals open with: the station_shell
    value from config.json when it names a detected shell,
    else bash when detected, else the first detected shell,
    else None. The key is written through the engine's own
    config machinery (save_config_key on the raw file), so the
    engine itself needs no change to carry it."""
    detected = detect_shells()
    if not detected:
        return None
    want = engine_mod._config_raw().get("station_shell")
    for entry in detected:
        if entry["path"] == want:
            return entry["path"]
    for entry in detected:
        if entry["name"] == "bash":
            return entry["path"]
    return detected[0]["path"]


def launcher_rc_name(env_name=None, capture_name=None):
    """One stable launcher file per environment name (and one
    for a plain launch), kept inside the station home. A
    capture launch gets its own file, named for its dataset,
    so it never clobbers a plain or environment launcher."""
    if capture_name:
        return "launch-capture-" + capture_name + ".bashrc"
    return "launch-" + (env_name or "plain") + ".bashrc"


def launcher_rc_text(env_dir=None, face=None, capture_name=None):
    """What the FINAL shell sources, in order: the user's own
    ~/.bashrc first (their prompt, aliases, and any face their
    rc already loads), then the chosen environment's activate -
    which sets VIRTUAL_ENV and the (env) prompt prefix in THIS
    shell - then the station's face if there is one (its prompt
    hook guards against being loaded twice, so following the
    user's rc is safe). When a capture is asked for, the last
    line invokes the face's own capture entry in THIS shell -
    `nexus capture on "<name>"` - so the recorded session the
    face starts (its `script` session, its NXCAP> prompt, its
    finalize on exit) is the genuine face mechanism, not a
    station imitation of it."""
    lines = ["# NexuShell station launcher - rewritten on every launch.",
             "# Sourced by the launched shell itself (bash --rcfile),",
             "# so the state below lives in the shell the user types",
             "# into - not in a parent shell that execs away from it."]
    bashrc = os.path.expanduser("~/.bashrc")
    lines.append("[ -f %s ] && . %s"
                 % (shlex.quote(bashrc), shlex.quote(bashrc)))
    if env_dir:
        lines.append(". " + shlex.quote(os.path.join(env_dir,
                                                     "bin", "activate")))
    if face:
        lines.append(". " + shlex.quote(face))
    if capture_name:
        lines.append("nexus capture on " + shlex.quote(capture_name))
    return "\n".join(lines) + "\n"


def write_launcher_rc(env_name=None, capture_name=None):
    """Write the bash launcher rc for this launch and return
    its path. Launcher files are deliberately KEPT, not
    cleaned up: one stable file per environment name (or per
    capture dataset), overwritten on every launch, inside the
    station home. The station cannot know when the launched
    shell has finished reading it, the file is tiny, and it
    holds only paths - never secrets. Owner-only, like the
    rest of the station home."""
    env_dir = os.path.join(venv_home(), env_name) if env_name else None
    path = os.path.join(station_home(),
                        launcher_rc_name(env_name, capture_name))
    with open(path, "w", encoding="utf-8") as f:
        f.write(launcher_rc_text(env_dir, face_path(), capture_name))
    os.chmod(path, 0o600)
    return path


def launcher_fish_name(env_name=None, capture_name=None):
    """The fish counterpart of launcher_rc_name: one stable
    launcher file per environment (or per capture dataset),
    kept inside the station home."""
    if capture_name:
        return "launch-capture-" + capture_name + ".fish"
    return "launch-" + (env_name or "plain") + ".fish"


def launcher_fish_text(env_dir=None, face=None, capture_name=None):
    """What the FINAL fish sources, in order: the chosen
    environment's activate.fish - which sets VIRTUAL_ENV and
    the (env) prompt prefix in THIS shell - then the station's
    fish face, then, when a capture is asked for, the face's
    own `nexus capture on "<name>"` in THIS shell, exactly as
    in the bash launcher. The user's own config.fish needs no
    line here: fish loads it natively before the -C init this
    file is sourced through, so their setup is already in
    place when these lines run."""
    lines = ["# NexuShell station launcher - rewritten on every launch.",
             "# Sourced by the launched fish itself (fish -C), so the",
             "# state below lives in the shell the user types into."]
    if env_dir:
        lines.append("source " + shlex.quote(
            os.path.join(env_dir, "bin", "activate.fish")))
    if face:
        lines.append("source " + shlex.quote(face))
    if capture_name:
        lines.append("nexus capture on " + shlex.quote(capture_name))
    return "\n".join(lines) + "\n"


def write_launcher_fish(env_name=None, capture_name=None):
    """Write the fish launcher file for this launch and return
    its path. Kept, not cleaned up, for the same reason as the
    bash launcher rc - see write_launcher_rc."""
    env_dir = os.path.join(venv_home(), env_name) if env_name else None
    path = os.path.join(station_home(),
                        launcher_fish_name(env_name, capture_name))
    with open(path, "w", encoding="utf-8") as f:
        f.write(launcher_fish_text(env_dir, face_path_for("fish"),
                                   capture_name))
    os.chmod(path, 0o600)
    return path


def shell_argv(shell_path, env_name=None, capture_name=None):
    """The argv that runs the chosen shell inside a new
    terminal, per shell family:
    - bash: bash --rcfile <launcher rc> -i - the final shell
      sources the launcher itself (see launcher_rc_text).
    - fish: fish -C "source <launcher file>" -i - the same
      idea through fish's own init hook.
    - any other shell: the shell binary alone, a plain launch.
      No face, environment, or capture can apply - the launch
      endpoints refuse those requests for a faceless shell
      before construction, and the plain result text says so.
    Writing the launcher file is this function's one side
    effect; callers invoke it only after a terminal has been
    found, so a failed launch still changes nothing."""
    face = shell_face(shell_path) if shell_path else "bash"
    if face == "bash":
        return ["bash", "--rcfile",
                write_launcher_rc(env_name, capture_name), "-i"]
    if face == "fish":
        return ["fish", "-C",
                "source " + shlex.quote(
                    write_launcher_fish(env_name, capture_name)), "-i"]
    return [shell_path]


def build_launch_command(env_name=None, which=shutil.which, shell=None,
                         capture_name=None):
    """The argv that opens a terminal, or None when no known
    emulator is on PATH. The terminal runs the chosen shell
    (see chosen_shell / shell_argv) with a launcher the final
    shell - the one the user types into - sources itself, so
    its prompt carries the (env) prefix, the face's functions
    live in it, and a requested capture starts through the
    face's own entry in that shell. (The pre-T1R3 construction
    activated in a parent shell and then exec'd bash; PS1 is
    not exported and functions do not survive an exec, so the
    shell the user saw was plain.) Factored so the test loop
    can prove the construction without a display: `which` is
    injectable, and the only side effect is the launcher file
    described above - written only once a terminal has actually
    been found, so a failed launch still changes nothing."""
    if shell is None:
        shell = chosen_shell()
    for name in TERMINALS:
        path = which(name)
        if not path:
            continue
        inner = shell_argv(shell, env_name, capture_name)
        if name in ("ptyxis", "gnome-terminal"):
            return [path, "--"] + inner
        if name in ("kgx", "konsole"):
            return [path, "-e"] + inner
        if name == "xfce4-terminal":
            return [path, "-x"] + inner
        return [path, "-e"] + inner  # xterm
    return None


# ---------------------------------------------------------------
# Datasets: the archive area. Finalized datasets and exports
# live in the engine's datasets folder; archiving moves one
# into the archive subfolder below (still the user's own
# data, one move away), and restoring moves it back. A live
# capture's target is NOT a dataset yet and is never touched
# here - the endpoints refuse it while its capture runs.
# ---------------------------------------------------------------

def datasets_archive_dir():
    return os.path.join(engine_mod.datasetsdir(), "archive")


def list_dataset_files():
    ddir = engine_mod.datasetsdir()
    if not os.path.isdir(ddir):
        return []
    return sorted(f for f in os.listdir(ddir)
                  if f.endswith(".jsonl")
                  and os.path.isfile(os.path.join(ddir, f)))


def list_archived_files():
    adir = datasets_archive_dir()
    if not os.path.isdir(adir):
        return []
    return sorted(f for f in os.listdir(adir)
                  if f.endswith(".jsonl")
                  and os.path.isfile(os.path.join(adir, f)))


def display_cmd(argv):
    return " ".join(shlex.quote(a) for a in argv)


def run_engine(args):
    env = dict(os.environ)
    env["NEXUSHELL_HOME"] = station_home()
    try:
        proc = subprocess.run([sys.executable, ENGINE, *args],
                              capture_output=True, text=True,
                              timeout=120, env=env)
        return {"command": "nexus " + display_cmd(args),
                "stdout": proc.stdout, "stderr": proc.stderr,
                "exit": proc.returncode}
    except subprocess.TimeoutExpired:
        return {"command": "nexus " + display_cmd(args), "stdout": "",
                "stderr": "the station stopped waiting after 120s; "
                          "the command may still be running",
                "exit": None}


# ---------------------------------------------------------------
# The page. Inline CSS/JS only - nothing external is fetched,
# ever. Sections mirror the tool; every action posts and lands
# in a result panel that shows the command, its real output,
# and its exit code.
# ---------------------------------------------------------------

CSS = """
body { font-family: system-ui, sans-serif; margin: 2em auto; max-width: 62em;
       padding: 0 1em; color: #1a1a1a; }
h1 { font-size: 1.5em; } h2 { font-size: 1.15em; margin-top: 1.6em;
     border-bottom: 1px solid #ccc; padding-bottom: .2em; }
button { margin: .15em .3em .15em 0; padding: .35em .8em; cursor: pointer; }
input[type=text], input[type=password] { padding: .35em; }
.panel { background: #f4f4f0; border: 1px solid #ccc; padding: .6em .8em;
         white-space: pre-wrap; word-break: break-word; font-family: monospace;
         font-size: .85em; min-height: 1.2em; margin: .4em 0 1em; }
.cmd { color: #555; } .note { color: #444; font-size: .92em; }
code { background: #eee; padding: 0 .25em; }
"""

JS = """
async function show(panel, res) {
  const el = document.getElementById(panel);
  const j = await res.json().catch(() => ({stdout:"", stderr:"(no answer from the station)", exit:null}));
  let text = "$ " + (j.command || "") + "\\n" + (j.stdout || "") + (j.stderr || "");
  text += "\\n[exit " + (j.exit === null || j.exit === undefined ? "?" : j.exit) + "]";
  el.textContent = text;
}
async function run(panel, args) {
  const res = await fetch("/run", {method:"POST", headers:{"Content-Type":"application/json"},
                                   body: JSON.stringify({args: args})});
  show(panel, res);
}
async function post(panel, path, data) {
  const res = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
                                 body: JSON.stringify(data)});
  show(panel, res);
}
function val(id) { return document.getElementById(id).value.trim(); }
function copyText(t, btn) {
  navigator.clipboard.writeText(t).then(() => { btn.textContent = "copied"; });
}
"""


def esc(text):
    return html.escape(str(text), quote=True)


def page_main():
    cfg = engine_mod.load_config()
    books = []
    active = engine_mod.active_book()
    for name in engine_mod.list_books():
        n = len(engine_mod.load_entries(engine_mod.book_path(name)))
        mark = " (active)" if name == active else ""
        books.append((name, n, mark))
    state = engine_mod.load_capture_state()
    cap_status = ("ON - dataset \"%s\"" % state["name"]) if state else "off"
    datasets = []
    ddir = engine_mod.datasetsdir()
    if os.path.isdir(ddir):
        for f in sorted(os.listdir(ddir)):
            if f.endswith(".jsonl"):
                p = os.path.join(ddir, f)
                with open(p, "r", encoding="utf-8") as fh:
                    rows = sum(1 for line in fh if line.strip())
                datasets.append((f, rows, os.path.getsize(p), p))
    envs = list_envs()
    datasets_json_path = os.path.join(ddir, "station-export.jsonl")
    archived = []
    for f in list_archived_files():
        p = os.path.join(datasets_archive_dir(), f)
        with open(p, "r", encoding="utf-8") as fh:
            rows = sum(1 for line in fh if line.strip())
        archived.append((f, rows, os.path.getsize(p), p))
    shells = detect_shells()
    shell_now = chosen_shell()

    b = []
    b.append("<!DOCTYPE html><html><head><meta charset='utf-8'>"
             "<title>NexuShell Configuration Station</title>"
             f"<style>{CSS}</style></head><body>")
    b.append("<h1>NexuShell Configuration Station</h1>")
    b.append("<p class='note'>One engine, two faces: every button here runs "
             "the same operation as its terminal command, and every result "
             "panel shows the command it ran, its real output, and its exit "
             "code. This page is served on 127.0.0.1 only, by a server you "
             "started; closing it (Ctrl-C in its terminal) closes the "
             "station. Nothing leaves this machine.</p>")
    b.append("<p class='note'><b>What this station cannot do:</b> it cannot "
             "start training capture in a terminal that is already open "
             "(a recorded session needs its own shell - but it CAN open a "
             "NEW terminal with capture already on; see Training capture); "
             "it cannot "
             "activate an environment in a terminal that is already open "
             "(activation changes that shell's own process - see "
             "Environments); it cannot set or clear the station password "
             "(that is the terminal's <code>nexus station-password</code>); "
             "and the main memory book's protections are the engine's and "
             "apply here exactly as in the terminal.</p>")

    # Memory
    b.append("<h2>Memory</h2>")
    b.append(f"<p>Active memory book: <b>{esc(active)}</b></p>")
    b.append("<button onclick=\"run('p-memory',['stats'])\">Stats</button>")
    b.append("<button onclick=\"run('p-memory',['memory-book','list'])\">List memory books</button>")
    b.append("<button onclick=\"run('p-memory',['knowledge'])\">Knowledge view</button>")
    for name, n, mark in books:
        b.append(f"<button onclick=\"run('p-memory',['memory-book','use','{name}'])\">"
                 f"Switch to {esc(name)}</button> <span class='note'>{esc(name)}: {n} entries{esc(mark)}</span><br>")
    b.append("<input type='text' id='newbook' placeholder='new book name'> "
             "<button onclick=\"run('p-memory',['memory-book','new',val('newbook')])\">Create memory book</button>")
    b.append("<div class='panel' id='p-memory'></div>")

    # Capture
    b.append("<h2>Training capture</h2>")
    b.append(f"<p>Capture is <b>{esc(cap_status)}</b>. Capture STARTS in "
             "the terminal - a recorded session needs a shell of its own - "
             "with <code>nexus capture on \"&lt;name&gt;\"</code>; or here: "
             "name a dataset and the station opens a NEW terminal with "
             "capture already on (the new shell's face starts the "
             "recorded session there, with its NXCAP&gt; prompt; end it "
             "in that shell with <code>nexus capture off</code>). What "
             "the station cannot do is start capture in a terminal that "
             "is already open.</p>")
    b.append("<input type='text' id='capname' placeholder='new dataset name'> "
             "<button onclick=\"post('p-capture','/capture-launch',{name:val('capname')})\">Open terminal with capture on</button>")
    b.append("<button onclick=\"run('p-capture',['capture','status'])\">Capture status</button>")
    b.append("<button onclick=\"run('p-capture',['capture','off'])\">End capture (finalize the dataset)</button>")
    b.append("<div class='panel' id='p-capture'></div>")

    # Datasets
    b.append("<h2>Datasets</h2>")
    b.append("<p class='note'>Archive moves a dataset out of this active "
             "list into the archive area below (the file itself is kept, "
             "one move away, and Restore brings it back). Delete is "
             "permanent, so the station asks twice: type the dataset's "
             "exact name (without .jsonl) into its confirm field first. "
             "A capture that is still running is not a dataset yet - its "
             "target can be neither archived nor deleted here.</p>")
    if datasets:
        for f, rows, size, p in datasets:
            stem = f[:-len(".jsonl")]
            b.append(f"<p class='note'>{esc(f)}: {rows} entries, {size} bytes<br>{esc(p)}<br>"
                     f"<button onclick=\"post('p-datasets','/dataset-archive',{{name:'{stem}'}})\">Archive</button> "
                     f"Delete {esc(stem)}: <input type='text' id='dsdel-{esc(stem)}' placeholder='type the name'> "
                     f"<button onclick=\"post('p-datasets','/dataset-delete',{{name:'{stem}',confirm:val('dsdel-{esc(stem)}')}})\">Delete</button></p>")
    else:
        b.append("<p class='note'>No datasets yet. They appear here when a "
                 "capture is finalized or an export is written.</p>")
    b.append("<h3>Archived datasets</h3>")
    b.append(f"<p class='note'>Archived datasets live in "
             f"{esc(datasets_archive_dir())} - out of the active list, "
             "still yours, restorable.</p>")
    if archived:
        for f, rows, size, p in archived:
            stem = f[:-len(".jsonl")]
            b.append(f"<p class='note'>{esc(f)}: {rows} entries, {size} bytes<br>{esc(p)}<br>"
                     f"<button onclick=\"post('p-datasets','/dataset-restore',{{name:'{stem}'}})\">Restore</button> "
                     f"Delete {esc(stem)}: <input type='text' id='dsadel-{esc(stem)}' placeholder='type the name'> "
                     f"<button onclick=\"post('p-datasets','/dataset-delete',{{name:'{stem}',confirm:val('dsadel-{esc(stem)}')}})\">Delete</button></p>")
    else:
        b.append("<p class='note'>No archived datasets.</p>")
    b.append("<p class='note'>Scrub-export one project (a memory book name "
             "or a folder) into the datasets folder - the export command "
             "scrubs secrets and keeps counts:</p>")
    b.append("<input type='text' id='dscope' placeholder='book name or folder'> "
             f"<button onclick=\"run('p-datasets',['dataset',val('dscope'),'{datasets_json_path}'])\">Export scrubbed</button>")
    b.append("<div class='panel' id='p-datasets'></div>")

    # Arbiter
    b.append("<h2>Arbiter</h2>")
    b.append("<p class='note'>These act on the ACTIVE memory book, exactly "
             "as the terminal commands do.</p>")
    for op in ("seal", "verify", "lock", "unlock", "rollback", "audit"):
        b.append(f"<button onclick=\"run('p-arbiter',['{op}'])\">{op}</button>")
    b.append("<div class='panel' id='p-arbiter'></div>")

    # Environments
    b.append("<h2>Environments</h2>")
    b.append(f"<p class='note'>Environments live in {esc(venv_home())}. "
             "The station manages environments; your terminal activates "
             "them. A page cannot reach into an open shell. To activate, "
             "run the wizard command in your terminal (copy buttons "
             "below), or open a new terminal already activated.</p>")
    b.append("<button onclick=\"post('p-env','/launch',{})\">Open terminal</button>")
    b.append("<p class='note'>Shell for new terminals: the station detects "
             "the shells in <code>/etc/shells</code> that really exist on "
             "this machine. bash and fish carry the NexuShell face - a "
             "terminal opened with one gets the face, the chosen "
             "environment, and capture. Any other shell is a plain "
             "launch only: no face, no environment, no capture.</p>")
    for entry in shells:
        mark = " (current choice)" if entry["path"] == shell_now else ""
        b.append(f"<p class='note'><b>{esc(entry['path'])}</b> - "
                 f"{esc(entry['label'])}{esc(mark)} "
                 f"<button onclick=\"post('p-env','/shell',{{shell:'{entry['path']}'}})\">Choose this shell</button></p>")
    if not shells:
        b.append("<p class='note'>No shells detected in /etc/shells.</p>")
    for name in envs:
        b.append(f"<p><b>{esc(name)}</b> "
                 f"<button onclick=\"copyText('venv &quot;{esc(name)}&quot;', this)\">copy: venv \"{esc(name)}\"</button> "
                 f"<button onclick=\"post('p-env','/launch',{{env:'{name}'}})\">Open terminal with this environment</button></p>")
        b.append(f"<p class='note'>Remove {esc(name)}: type its exact name to confirm "
                 f"<input type='text' id='rm-{esc(name)}' placeholder='type the name'> "
                 f"<button onclick=\"post('p-env','/env-remove',{{name:'{name}',confirm:val('rm-{esc(name)}')}})\">Remove</button></p>")
    if not envs:
        b.append("<p class='note'>No environments yet.</p>")
    b.append("<input type='text' id='newenv' placeholder='new environment name'> "
             "<button onclick=\"post('p-env','/env-create',{name:val('newenv')})\">Create environment</button>")
    b.append("<div class='panel' id='p-env'></div>")

    # Config
    b.append("<h2>Configuration</h2>")
    b.append("<p class='note'>config.json in the NexuShell home, shared by "
             "the terminal and this station. Effective values now:</p>")
    b.append(f"<p><code>capture_cap_kb: {cfg['capture_cap_kb']}</code><br>"
             f"<code>station_port: {cfg['station_port']}</code><br>"
             f"<code>station_shell: {esc(shell_now) if shell_now else '(none detected)'}</code><br>"
             f"<code>station_password_hash: {'(set)' if cfg['station_password_hash'] else '(not set)'}</code></p>")
    b.append("<input type='text' id='cfgcap' placeholder='capture_cap_kb'> "
             "<button onclick=\"run('p-config',['config','set','capture_cap_kb',val('cfgcap')])\">Set capture cap</button> "
             "<input type='text' id='cfgport' placeholder='station_port'> "
             "<button onclick=\"run('p-config',['config','set','station_port',val('cfgport')])\">Set station port</button>")
    b.append("<p class='note'>A port change applies the next time the "
             "station starts. The password hash is never settable here - "
             "see <code>nexus station-password</code>.</p>")
    b.append("<div class='panel' id='p-config'></div>")

    # Debug
    b.append("<h2>Debug</h2>")
    dset = engine_mod.load_debug_setting()
    if dset["on"]:
        b.append(f"<p>Debug setting: <b>on</b> since "
                 f"{esc(dset['since'] or 'an unknown time')} "
                 f"(turned on from: {esc(dset['source'] or 'unknown')}). "
                 "Every operation this station answers is mirrored "
                 "to the station's terminal, and engine operations "
                 "are traced in the debug log.</p>")
        b.append("<button onclick=\"post('p-debug','/debug-off',{})\">"
                 "Turn debug off</button>")
    else:
        b.append("<p>Debug setting: <b>off</b>. Turning it on is a "
                 "terminal act - <code>nexus debug on</code> - and "
                 "this page can never turn it on; it can only show "
                 "the state and, while it is on, turn it off.</p>")
    if DEBUG_ENV:
        b.append("<p class='note'>This station process also carries "
                 "a test-only mirror variable: the mirror stays on "
                 "for this process even while the setting is off, "
                 "and it dies with the process. The button here "
                 "does not affect it.</p>")
    b.append("<div class='panel' id='p-debug'></div>")

    # Help
    b.append("<h2>Help</h2>")
    b.append(f"<div class='panel'>{esc(engine_mod.__doc__)}</div>")

    b.append(f"<script>{JS}</script></body></html>")
    return "".join(b)


def page_lock():
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<title>NexuShell Configuration Station - locked</title>"
            f"<style>{CSS}</style></head><body>"
            "<h1>NexuShell Configuration Station</h1>"
            "<p>This station is locked with a password. Enter it to "
            "continue. (The password was set with "
            "<code>nexus station-password</code> in the terminal.)</p>"
            "<form method='post' action='/unlock'>"
            "<input type='password' name='password' autofocus> "
            "<button type='submit'>Unlock</button></form>"
            "</body></html>")


# ---------------------------------------------------------------
# The server.
# ---------------------------------------------------------------

class StationHandler(BaseHTTPRequestHandler):
    token = None
    sessions = {}
    sessions_lock = threading.Lock()
    ops = []

    def log_message(self, fmt, *args):
        pass  # quiet: the terminal shows the launch lines, not a log

    # -- plumbing ---------------------------------------------

    def _send(self, status, body, ctype="text/html; charset=utf-8",
              headers=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        # Every operation result the station answers flows
        # through here - run_engine's dicts, every _post_*
        # handler's result, and the session/locked refusals
        # in do_POST - so this is the one mirror point.
        debug_mirror(obj, label=f"request to "
                                f"{urlparse(self.path).path}")
        self._send(status, json.dumps(obj), "application/json")

    def _session(self):
        cookie = self.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("nxstation="):
                sid = part[len("nxstation="):]
                with self.sessions_lock:
                    if sid in self.sessions:
                        return sid, self.sessions[sid]
        return None, None

    def _read_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        return self.rfile.read(n) if n > 0 else b""

    def _password_set(self):
        return bool(engine_mod.load_config()["station_password_hash"])

    def _unlocked(self, sess):
        return not self._password_set() or (sess and sess.get("unlocked"))

    # -- GET ----------------------------------------------------

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/":
            self._send(404, "not found\n", "text/plain; charset=utf-8")
            return
        qs = parse_qs(parsed.query)
        given = (qs.get("token") or [None])[0]
        if given is not None:
            if self.token and hmac.compare_digest(given, self.token):
                sid = secrets.token_urlsafe(24)
                with self.sessions_lock:
                    self.sessions[sid] = {"unlocked": False}
                self._send(303, "", headers={
                    "Location": "/",
                    "Set-Cookie": f"nxstation={sid}; HttpOnly; Path=/; SameSite=Strict"})
                return
            self._send(403, "This station address needs the launch token. "
                            "Open the exact address `nexus station` printed "
                            "in its terminal - the token is part of it, and "
                            "it dies when the station stops.\n",
                       "text/plain; charset=utf-8")
            return
        sid, sess = self._session()
        if sess is None:
            self._send(403, "This station only answers through the address "
                            "`nexus station` printed in its terminal, which "
                            "carries a one-time token. Open that address "
                            "first.\n", "text/plain; charset=utf-8")
            return
        if not self._unlocked(sess):
            self._send(200, page_lock())
            return
        self._send(200, page_main())

    # -- POST ---------------------------------------------------

    def do_POST(self):
        parsed = urlparse(self.path)
        sid, sess = self._session()
        if sess is None:
            self._json(403, {"command": "", "stdout": "",
                             "stderr": "no station session - open the "
                                       "launch address first",
                             "exit": None})
            return
        body = self._read_body()
        if parsed.path == "/unlock":
            form = parse_qs(body.decode("utf-8", "replace"))
            password = (form.get("password") or [""])[0]
            stored = engine_mod.load_config()["station_password_hash"]
            if stored and engine_mod.verify_station_password(stored, password):
                with self.sessions_lock:
                    sess["unlocked"] = True
                self._send(303, "", headers={"Location": "/"})
            else:
                self._send(403, "unlock refused - the password did not "
                                "match. Nothing was changed.\n",
                           "text/plain; charset=utf-8")
            return
        if not self._unlocked(sess):
            self._json(403, {"command": "", "stdout": "",
                             "stderr": "the station is locked - unlock "
                                       "it with its password first",
                             "exit": None})
            return
        try:
            data = json.loads(body.decode("utf-8")) if body else {}
        except ValueError:
            data = {}
        if parsed.path == "/run":
            self._post_run(data)
        elif parsed.path == "/debug-off":
            self._post_debug_off(data)
        elif parsed.path == "/env-create":
            self._post_env_create(data)
        elif parsed.path == "/env-remove":
            self._post_env_remove(data)
        elif parsed.path == "/launch":
            self._post_launch(data)
        elif parsed.path == "/capture-launch":
            self._post_capture_launch(data)
        elif parsed.path == "/shell":
            self._post_shell(data)
        elif parsed.path == "/dataset-archive":
            self._post_dataset_archive(data)
        elif parsed.path == "/dataset-restore":
            self._post_dataset_restore(data)
        elif parsed.path == "/dataset-delete":
            self._post_dataset_delete(data)
        else:
            self._send(404, "not found\n", "text/plain; charset=utf-8")

    def _post_run(self, data):
        args = data.get("args")
        if not isinstance(args, list) or not args \
                or not all(isinstance(a, str) for a in args):
            self._json(400, {"command": "", "stdout": "",
                             "stderr": "a run needs a non-empty list of "
                                       "command words", "exit": None})
            return
        if args[0] not in self.ops:
            self._json(403, {"command": "nexus " + display_cmd(args),
                             "stdout": "",
                             "stderr": f"refused - {args[0]!r} cannot be run "
                                       "from the station (it is not a public "
                                       "engine op, or it belongs to the "
                                       "terminal: station, station-password, "
                                       "and circuit are terminal-only)",
                             "exit": None})
            return
        if args[0] == "debug" and len(args) > 1 and args[1] == "on":
            # Turning debug on is a terminal act, like setting
            # the password: the page can show the debug state
            # and turn it off, never on - so a forged /run
            # asking for it is refused the same way.
            self._json(403, {"command": "nexus " + display_cmd(args),
                             "stdout": "",
                             "stderr": "refused - turning debug on "
                                       "belongs to the terminal "
                                       "(nexus debug on); this page "
                                       "can only show the debug "
                                       "state and turn it off",
                             "exit": None})
            return
        self._json(200, run_engine(args))

    def _post_debug_off(self, data):
        # The page's one debug act: turn the persistent
        # setting OFF, and only while it is on (the button
        # exists only then; a stale or forged post while it
        # is off is refused plainly). The flip goes through
        # the engine's own setting and witness functions,
        # with source "station", so the page and the terminal
        # can never hold two different states - and the
        # test-only env mirror, when present, is untouched:
        # it belongs to this process and dies with it.
        shown = "nexus debug off"
        if not engine_mod.load_debug_setting()["on"]:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": "refused - the debug "
                                       "setting is already off; "
                                       "this page can only turn "
                                       "debug off, and only "
                                       "while it is on",
                             "exit": 1})
            return
        engine_mod._save_debug_setting(False)
        engine_mod._record_debug_flip("off", "station")
        self._json(200, {"command": shown,
                         "stdout": "debug: off (turned off "
                                   "from the station page)\n",
                         "stderr": "", "exit": 0})

    def _post_env_create(self, data):
        name = data.get("name") or ""
        argv_display = f"python3 -m venv {os.path.join(venv_home(), name)}"
        if not NAME_RE.match(name):
            self._json(200, {"command": argv_display, "stdout": "",
                             "stderr": "refused - an environment name is "
                                       "letters, digits, dash, underscore; "
                                       "1-41 chars, starting with a letter "
                                       "or digit", "exit": 1})
            return
        target = os.path.join(venv_home(), name)
        if os.path.exists(target):
            self._json(200, {"command": argv_display, "stdout": "",
                             "stderr": f"refused - the environment "
                                       f"\"{name}\" already exists",
                             "exit": 1})
            return
        python3 = shutil.which("python3") or sys.executable
        proc = subprocess.run([python3, "-m", "venv", target],
                              capture_output=True, text=True, timeout=600)
        self._json(200, {"command": argv_display, "stdout": proc.stdout,
                         "stderr": proc.stderr, "exit": proc.returncode})

    def _post_env_remove(self, data):
        name = data.get("name") or ""
        confirm = data.get("confirm") or ""
        shown = f"remove environment {name}"
        if confirm != name:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": "refused - removing an environment "
                                       "is destructive, so the station asks "
                                       "twice: type the environment's exact "
                                       "name into the confirm field first",
                             "exit": 1})
            return
        target = os.path.join(venv_home(), name)
        if not NAME_RE.match(name) or not os.path.isdir(target):
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - there is no environment "
                                       f"\"{name}\"", "exit": 1})
            return
        shutil.rmtree(target)
        self._json(200, {"command": shown,
                         "stdout": f"environment \"{name}\" removed\n",
                         "stderr": "", "exit": 0})

    def _no_terminal_result(self):
        self._json(200, {"command": "", "exit": 1,
                         "stdout": "no terminal emulator found on this "
                                   "machine (looked for: "
                                   + ", ".join(TERMINALS) + "). Open "
                                   "your terminal the usual way - the "
                                   "station loses nothing by it.",
                         "stderr": ""})

    def _post_launch(self, data):
        env_name = data.get("env") or None
        if env_name is not None and env_name not in list_envs():
            self._json(200, {"command": "", "stdout": "",
                             "stderr": f"refused - there is no environment "
                                       f"\"{env_name}\"", "exit": 1})
            return
        shell = chosen_shell()
        face = shell_face(shell) if shell else "bash"
        if env_name is not None and face is None:
            self._json(200, {"command": "", "stdout": "",
                             "stderr": f"refused - the chosen shell "
                                       f"({shell}) has no NexuShell face, "
                                       f"so a terminal opened with it "
                                       f"cannot activate an environment. "
                                       f"Choose bash or fish as the "
                                       f"station shell, or open a plain "
                                       f"terminal instead", "exit": 1})
            return
        argv = build_launch_command(env_name, shell=shell)
        if argv is None:
            self._no_terminal_result()
            return
        subprocess.Popen(argv, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if face is None:
            self._json(200, {"command": display_cmd(argv),
                             "stdout": f"a new terminal is opening with "
                                       f"a plain {shell} shell - no "
                                       f"NexuShell face, environment, or "
                                       f"capture applies to it\n",
                             "stderr": "", "exit": 0})
            return
        what = f" with environment \"{env_name}\" activated" if env_name else ""
        self._json(200, {"command": display_cmd(argv),
                         "stdout": f"a new terminal is opening{what}\n",
                         "stderr": "", "exit": 0})

    def _post_capture_launch(self, data):
        name = data.get("name") or ""
        shown = f"nexus capture on \"{name}\""

        def refuse(msg):
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": msg, "exit": 1})

        # Pre-validate with the engine's own rules, mirroring
        # capture_begin's refusals exactly - but never call
        # begin itself: the launched shell's face begins the
        # capture there, in its own process, where a recorded
        # session can live.
        if not engine_mod.BOOK_NAME_RE.match(name):
            refuse(f"capture: refused - {name!r} is not a valid "
                   "dataset name (letters, digits, dash, "
                   "underscore; 1-41 chars, starting with a "
                   "letter or digit)")
            return
        state = engine_mod.load_capture_state()
        if state is not None:
            refuse(f"capture: refused - capture is already on "
                   f"(dataset \"{state['name']}\"); end it first "
                   "(nexus capture off)")
            return
        if os.path.exists(engine_mod.dataset_path(name)):
            refuse(f"capture: refused - the dataset \"{name}\" "
                   "already exists; a dataset is never "
                   "overwritten (choose another name)")
            return
        if os.path.exists(engine_mod.capture_raw_path(name)):
            refuse(f"capture: refused - a raw session file for "
                   f"\"{name}\" already exists at "
                   f"{engine_mod.capture_raw_path(name)}; choose "
                   "another name")
            return
        shell = chosen_shell()
        face = shell_face(shell) if shell else None
        if face is None:
            refuse(f"capture: refused - the chosen shell "
                   f"({shell or 'none detected'}) has no "
                   "NexuShell face, and a recorded session is the "
                   "face's own work. Choose bash or fish as the "
                   "station shell first")
            return
        if face_path_for(face) is None:
            refuse(f"capture: refused - the {face} face file "
                   f"({FACE_FILES[face]}) is missing from the "
                   "station home, so a launched shell could not "
                   "start capture")
            return
        if not shutil.which("script"):
            refuse("capture: refused - the recorded session "
                   "needs the 'script' program, which is not on "
                   "this machine; nothing was recorded")
            return
        argv = build_launch_command(None, shell=shell, capture_name=name)
        if argv is None:
            self._no_terminal_result()
            return
        subprocess.Popen(argv, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._json(200, {"command": display_cmd(argv),
                         "stdout": f"a new terminal is opening with "
                                   f"capture on - dataset \"{name}\" "
                                   f"records there; end it in that "
                                   f"shell with `nexus capture off` "
                                   f"(or exit that shell)\n",
                         "stderr": "", "exit": 0})

    def _post_shell(self, data):
        path = data.get("shell") or ""
        shown = f"choose station shell {path}"
        detected = detect_shells()
        entry = next((e for e in detected if e["path"] == path), None)
        if entry is None:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - \"{path}\" is not a "
                                       "detected shell on this "
                                       "machine (it must appear in "
                                       "/etc/shells and exist); "
                                       "nothing was changed",
                             "exit": 1})
            return
        engine_mod.save_config_key("station_shell", path)
        self._json(200, {"command": shown,
                         "stdout": f"station shell: {path} "
                                   f"({entry['label']}) - new "
                                   "terminals will open with it\n",
                         "stderr": "", "exit": 0})

    def _dataset_target(self, name):
        """Where a named dataset lives: ("active", path),
        ("archived", path), or (None, None). Names are the
        engine's dataset names - the file stem, no .jsonl."""
        if not NAME_RE.match(name or ""):
            return None, None
        active = os.path.join(engine_mod.datasetsdir(), name + ".jsonl")
        if os.path.isfile(active):
            return "active", active
        archived = os.path.join(datasets_archive_dir(), name + ".jsonl")
        if os.path.isfile(archived):
            return "archived", archived
        return None, None

    def _live_capture_refusal(self, name):
        """The refusal owed when a name is the live capture's
        target, else None: a capture still running is not a
        dataset yet, and its file is never touched here."""
        state = engine_mod.load_capture_state()
        if state is not None and state.get("name") == name:
            return (f"refused - \"{name}\" is the dataset of "
                    "the capture running now; a live capture is "
                    "not a dataset yet. End the capture first")
        return None

    def _post_dataset_archive(self, data):
        name = data.get("name") or ""
        shown = f"archive dataset {name}"
        live = self._live_capture_refusal(name)
        if live:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": live, "exit": 1})
            return
        where, path = self._dataset_target(name)
        if where is None:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - there is no "
                                       f"dataset \"{name}\"",
                             "exit": 1})
            return
        if where == "archived":
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - the dataset "
                                       f"\"{name}\" is already "
                                       "archived", "exit": 1})
            return
        os.makedirs(datasets_archive_dir(), mode=0o700, exist_ok=True)
        target = os.path.join(datasets_archive_dir(), name + ".jsonl")
        shutil.move(path, target)
        self._json(200, {"command": shown,
                         "stdout": f"dataset \"{name}\" archived "
                                   f"to {target}\n",
                         "stderr": "", "exit": 0})

    def _post_dataset_restore(self, data):
        name = data.get("name") or ""
        shown = f"restore dataset {name}"
        where, path = self._dataset_target(name)
        if where is None:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - there is no "
                                       f"dataset \"{name}\"",
                             "exit": 1})
            return
        if where == "active":
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - the dataset "
                                       f"\"{name}\" is already in "
                                       "the active list", "exit": 1})
            return
        target = os.path.join(engine_mod.datasetsdir(), name + ".jsonl")
        shutil.move(path, target)
        self._json(200, {"command": shown,
                         "stdout": f"dataset \"{name}\" restored "
                                   f"to {target}\n",
                         "stderr": "", "exit": 0})

    def _post_dataset_delete(self, data):
        name = data.get("name") or ""
        confirm = data.get("confirm") or ""
        shown = f"delete dataset {name}"
        if confirm != name:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": "refused - deleting a "
                                       "dataset is permanent, so "
                                       "the station asks twice: "
                                       "type the dataset's exact "
                                       "name into the confirm field "
                                       "first", "exit": 1})
            return
        live = self._live_capture_refusal(name)
        if live:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": live, "exit": 1})
            return
        where, path = self._dataset_target(name)
        if where is None:
            self._json(200, {"command": shown, "stdout": "",
                             "stderr": f"refused - there is no "
                                       f"dataset \"{name}\"",
                             "exit": 1})
            return
        os.remove(path)
        self._json(200, {"command": shown,
                         "stdout": f"dataset \"{name}\" deleted "
                                   f"(was {where})\n",
                         "stderr": "", "exit": 0})


def main():
    cfg = engine_mod.load_config()
    port = cfg["station_port"]
    token = secrets.token_urlsafe(24)
    StationHandler.token = token
    StationHandler.ops = public_ops()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), StationHandler)
    except OSError as e:
        print(f"station: refused - could not bind 127.0.0.1:{port} "
              f"({e.strerror or e}); is another station already running?",
              file=sys.stderr)
        return 1
    print(f"NexuShell Configuration Station: "
          f"http://127.0.0.1:{port}/?token={token}", flush=True)
    print("Bound to 127.0.0.1 only - this machine, no one else. "
          "The token lives only in this process and dies with it.",
          flush=True)
    if cfg["station_password_hash"]:
        print("A station password is set: the page opens locked.",
              flush=True)
    # The debug startup lines name the active source(s)
    # truthfully: the persistent setting (with its since and
    # source), the test-only env variable (this process
    # only), both, or off. The mirror reads the setting
    # fresh for every answer, so what these lines say is the
    # state at launch; a later flip changes the mirror, not
    # this launch record.
    setting = engine_mod.load_debug_setting()
    if setting["on"]:
        print(f"Station debug is ON (the persistent setting, "
              f"on since {setting['since'] or 'an unknown time'} "
              f"from {setting['source'] or 'unknown'}): every "
              "operation - its command, output, errors, and "
              "exit - will be mirrored to this terminal.",
              flush=True)
    if DEBUG_ENV:
        print("Station debug is ON (a test-only environment "
              "variable, this process only): every operation "
              "- its command, output, errors, and exit - will "
              "be mirrored to this terminal.", flush=True)
    if not setting["on"] and not DEBUG_ENV:
        print("Station debug is off. Turn it on from a "
              "terminal with `nexus debug on` - the mirror "
              "follows the setting with the next operation, "
              "no restart needed.", flush=True)
    print("Ctrl-C stops the station", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstation: stopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

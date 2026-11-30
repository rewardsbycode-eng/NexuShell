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
- It cannot START training capture: a recorded session needs
  your own shell. Capture starts in the terminal; the station
  can show its status and finalize it.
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
TERMINALS = ("gnome-terminal", "konsole", "xfce4-terminal", "xterm")
REFUSED_OPS = ("station", "station-password", "circuit")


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


def terminal_script(env_dir=None, face=None):
    """The shell script a launched terminal runs: activate the
    chosen environment (the station starts this process, so it
    may choose its starting environment - the honest road), load
    the face if there is one, then hand over to bash."""
    parts = []
    if env_dir:
        parts.append(". " + shlex.quote(os.path.join(env_dir, "bin", "activate")))
    if face:
        parts.append(". " + shlex.quote(face))
    parts.append("exec bash")
    return "; ".join(parts)


def build_launch_command(env_name=None, which=shutil.which):
    """The argv that opens a terminal, or None when no known
    emulator is on PATH. Factored pure so the test loop can
    prove the construction without a display."""
    for name in TERMINALS:
        path = which(name)
        if not path:
            continue
        env_dir = os.path.join(venv_home(), env_name) if env_name else None
        script = terminal_script(env_dir, face_path())
        if name == "gnome-terminal":
            return [path, "--", "bash", "-c", script]
        if name == "konsole":
            return [path, "-e", "bash", "-c", script]
        if name == "xfce4-terminal":
            return [path, "-x", "bash", "-c", script]
        return [path, "-e", "bash", "-c", script]  # xterm
    return None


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
             "start training capture (a recorded session needs your own "
             "shell - start it in the terminal with "
             "<code>nexus capture on \"&lt;name&gt;\"</code>); it cannot "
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
             "the terminal - a recorded session needs your shell - with "
             "<code>nexus capture on \"&lt;name&gt;\"</code>. There is no "
             "start button here, on purpose.</p>")
    b.append("<button onclick=\"run('p-capture',['capture','status'])\">Capture status</button>")
    b.append("<button onclick=\"run('p-capture',['capture','off'])\">End capture (finalize the dataset)</button>")
    b.append("<div class='panel' id='p-capture'></div>")

    # Datasets
    b.append("<h2>Datasets</h2>")
    if datasets:
        for f, rows, size, p in datasets:
            b.append(f"<p class='note'>{esc(f)}: {rows} entries, {size} bytes<br>{esc(p)}</p>")
    else:
        b.append("<p class='note'>No datasets yet. They appear here when a "
                 "capture is finalized or an export is written.</p>")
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
             f"<code>station_password_hash: {'(set)' if cfg['station_password_hash'] else '(not set)'}</code></p>")
    b.append("<input type='text' id='cfgcap' placeholder='capture_cap_kb'> "
             "<button onclick=\"run('p-config',['config','set','capture_cap_kb',val('cfgcap')])\">Set capture cap</button> "
             "<input type='text' id='cfgport' placeholder='station_port'> "
             "<button onclick=\"run('p-config',['config','set','station_port',val('cfgport')])\">Set station port</button>")
    b.append("<p class='note'>A port change applies the next time the "
             "station starts. The password hash is never settable here - "
             "see <code>nexus station-password</code>.</p>")
    b.append("<div class='panel' id='p-config'></div>")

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
        elif parsed.path == "/env-create":
            self._post_env_create(data)
        elif parsed.path == "/env-remove":
            self._post_env_remove(data)
        elif parsed.path == "/launch":
            self._post_launch(data)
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
        self._json(200, run_engine(args))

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

    def _post_launch(self, data):
        env_name = data.get("env") or None
        if env_name is not None and env_name not in list_envs():
            self._json(200, {"command": "", "stdout": "",
                             "stderr": f"refused - there is no environment "
                                       f"\"{env_name}\"", "exit": 1})
            return
        argv = build_launch_command(env_name)
        if argv is None:
            self._json(200, {"command": "", "exit": 1,
                             "stdout": "no terminal emulator found on this "
                                       "machine (looked for: "
                                       + ", ".join(TERMINALS) + "). Open "
                                       "your terminal the usual way - the "
                                       "station loses nothing by it.",
                             "stderr": ""})
            return
        subprocess.Popen(argv, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        what = f" with environment \"{env_name}\" activated" if env_name else ""
        self._json(200, {"command": display_cmd(argv),
                         "stdout": f"a new terminal is opening{what}\n",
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

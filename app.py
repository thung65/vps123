import os
import pty
import select
import subprocess
import threading
import fcntl
import termios
import struct
from flask import Flask, request, render_template_string
from flask_socketio import SocketIO, emit

# DOI MAT KHAU TERMINAL CUA BAN O DAY
PASSWD = os.environ.get("TERM_PASS", "123456")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.urandom(24)
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")

sessions = {}

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VPS TERMINAL</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/xterm@5.3.0/css/xterm.css" />
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 100%; height: 100%;
      background-color: #070b12;
      color: #e6edf3;
      font-family: 'Segoe UI', Roboto, Arial, sans-serif;
      overflow: hidden;
    }

    #login-screen {
      position: fixed; inset: 0;
      display: flex; align-items: center; justify-content: center;
      background: #070b12; z-index: 20;
    }
    .login-box {
      width: 340px; padding: 28px;
      background: #111827; border: 1px solid #1f2937; border-radius: 8px;
      text-align: center; box-shadow: 0 10px 30px rgba(0,0,0,0.6);
    }
    .login-box h2 {
      font-size: 16px; letter-spacing: 0.5px; color: #3b82f6;
      margin-bottom: 16px; text-transform: uppercase;
    }
    .login-box input {
      width: 100%; padding: 10px 12px; margin-bottom: 12px;
      background: #070b12; border: 1px solid #374151; border-radius: 5px;
      color: #fff; font-size: 14px; outline: none;
    }
    .login-box input:focus { border-color: #3b82f6; }
    .login-box button {
      width: 100%; padding: 10px;
      background: #2563eb; border: none; border-radius: 5px;
      color: #fff; font-size: 14px; font-weight: 600; cursor: pointer;
    }
    .login-box button:hover { background: #1d4ed8; }
    #err { color: #ef4444; font-size: 13px; margin-top: 10px; min-height: 18px; }

    #main-screen {
      display: none;
      flex-direction: column;
      width: 100vw; height: 100vh;
    }
    .topbar {
      height: 44px;
      background-color: #111827;
      border-bottom: 1px solid #1f2937;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 18px;
      user-select: none;
    }
    .brand-title {
      color: #3b82f6;
      font-size: 14px;
      font-weight: 700;
      letter-spacing: 0.6px;
      text-transform: uppercase;
    }
    .topbar-right {
      display: flex; align-items: center; gap: 14px;
    }
    .status-text {
      color: #22c55e;
      font-size: 13px;
      font-weight: 500;
    }
    .btn-logout {
      background-color: #374151;
      border: 1px solid #4b5563;
      color: #f3f4f6;
      padding: 5px 12px;
      border-radius: 4px;
      font-size: 12px;
      cursor: pointer;
      transition: background 0.15s;
    }
    .btn-logout:hover { background-color: #4b5563; }

    #terminal-wrap {
      flex: 1;
      width: 100%;
      background-color: #070b12;
      padding: 10px 12px;
      overflow: hidden;
    }
    #terminal { width: 100%; height: 100%; }
  </style>
</head>
<body>

  <div id="login-screen">
    <div class="login-box">
      <h2>VPS Terminal Access</h2>
      <input id="pw" type="password" placeholder="Enter Terminal Password" autofocus />
      <button id="login-btn">Connect</button>
      <div id="err"></div>
    </div>
  </div>

  <div id="main-screen">
    <div class="topbar">
      <div class="brand-title">VPS TERMINAL</div>
      <div class="topbar-right">
        <span class="status-text" id="conn-status">Connected</span>
        <button class="btn-logout" onclick="logout()">Logout</button>
      </div>
    </div>
    <div id="terminal-wrap">
      <div id="terminal"></div>
    </div>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/xterm@5.3.0/lib/xterm.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/xterm-addon-fit@0.8.0/lib/xterm-addon-fit.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/socket.io@4.7.5/client-dist/socket.io.min.js"></script>
  <script>
    const socket = io();
    const pwInput = document.getElementById("pw");
    const errDiv = document.getElementById("err");
    let term = null, fitAddon = null;

    function doLogin() {
      errDiv.textContent = "";
      socket.emit("auth", { password: pwInput.value });
    }

    document.getElementById("login-btn").onclick = doLogin;
    pwInput.addEventListener("keydown", (e) => { if (e.key === "Enter") doLogin(); });

    socket.on("auth_res", (res) => {
      if (!res.ok) {
        errDiv.textContent = res.msg || "Invalid password!";
        return;
      }
      document.getElementById("login-screen").style.display = "none";
      document.getElementById("main-screen").style.display = "flex";

      term = new Terminal({
        cursorBlink: true,
        fontSize: 14,
        fontFamily: 'Consolas, "Courier New", monospace',
        theme: {
          background: "#070b12",
          foreground: "#d1d5db",
          cursor: "#ffffff"
        }
      });
      fitAddon = new FitAddon.FitAddon();
      term.loadAddon(fitAddon);
      term.open(document.getElementById("terminal"));
      fitAddon.fit();
      term.focus();

      term.writeln("Linux Web Terminal");
      term.writeln("");
      term.writeln("\x1b[32mConnected to Linux Web Terminal\x1b[0m");

      socket.emit("start_pty", { cols: term.cols, rows: term.rows });

      term.onData((data) => socket.emit("pty_in", { data }));
      window.addEventListener("resize", () => {
        if (fitAddon && term) {
          fitAddon.fit();
          socket.emit("pty_resize", { cols: term.cols, rows: term.rows });
        }
      });
    });

    socket.on("pty_out", (msg) => {
      if (term) term.write(msg.data);
    });

    socket.on("disconnect", () => {
      const st = document.getElementById("conn-status");
      if (st) {
        st.textContent = "Disconnected";
        st.style.color = "#ef4444";
      }
    });

    function logout() {
      socket.disconnect();
      location.reload();
    }
  </script>
</body>
</html>
"""

def set_winsize(fd, rows, cols):
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    except Exception:
        pass

def read_loop(sid, fd):
    while sid in sessions and sessions[sid].get("fd") == fd:
        try:
            r, _, _ = select.select([fd], [], [], 0.1)
            if fd in r:
                data = os.read(fd, 4096)
                if not data:
                    break
                socketio.emit("pty_out", {"data": data.decode("utf-8", errors="replace")}, to=sid)
        except OSError:
            break

def cleanup(sid):
    s = sessions.pop(sid, None)
    if not s:
        return
    if s.get("fd") is not None:
        try:
            os.close(s["fd"])
        except OSError:
            pass
    proc = s.get("proc")
    if proc and proc.poll() is None:
        try:
            proc.terminate()
        except Exception:
            pass

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@socketio.on("auth")
def on_auth(data):
    if (data or {}).get("password") == PASSWD:
        sessions[request.sid] = {"auth": True, "fd": None, "proc": None}
        emit("auth_res", {"ok": True})
    else:
        emit("auth_res", {"ok": False, "msg": "Wrong terminal password!"})

@socketio.on("start_pty")
def on_start_pty(data):
    sid = request.sid
    s = sessions.get(sid)
    if not s or not s.get("auth") or s.get("fd") is not None:
        return

    master_fd, slave_fd = pty.openpty()
    set_winsize(master_fd, int(data.get("rows", 24)), int(data.get("cols", 80)))

    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    shell = "/bin/bash" if os.path.exists("/bin/bash") else "/bin/sh"

    proc = subprocess.Popen(
        [shell, "-i"],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        preexec_fn=os.setsid,
        env=env,
    )
    os.close(slave_fd)

    s["fd"] = master_fd
    s["proc"] = proc
    threading.Thread(target=read_loop, args=(sid, master_fd), daemon=True).start()

@socketio.on("pty_in")
def on_pty_in(data):
    s = sessions.get(request.sid)
    if s and s.get("auth") and s.get("fd") is not None:
        try:
            os.write(s["fd"], (data or {}).get("data", "").encode("utf-8", errors="ignore"))
        except OSError:
            cleanup(request.sid)

@socketio.on("pty_resize")
def on_pty_resize(data):
    s = sessions.get(request.sid)
    if s and s.get("fd") is not None:
        set_winsize(s["fd"], int(data.get("rows", 24)), int(data.get("cols", 80)))

@socketio.on("disconnect")
def on_disconnect():
    cleanup(request.sid)

if __name__ == "__main__":
    port = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT") or 8080)
    print(f"Web Terminal running on port {port}")
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)

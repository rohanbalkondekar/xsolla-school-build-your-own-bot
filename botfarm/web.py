"""Minimal web UI for one bot: chat on the left, the bot's live screen on the right.

Same brain as the Slack bot (agent/agent.py), no Slack needed.
Run:  python web.py   then open http://localhost:8788
Env: ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, ANTHROPIC_MODEL, COMPUTER=modal, BOT_NAME (default "web"), BOT_ROLE.
"""
import base64
import hmac
import json
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())
os.environ.setdefault("BOT_NAME", "web")
sys.path.insert(0, str(ROOT / "agent"))
import agent  # noqa: E402

MESSAGES = []  # the chat so far; the system prompt lives in the agent
JOBS = {}  # job id -> result; a reply can take minutes, so the page polls /job/<id> (no HTTP timeout)
LOCK = threading.Lock()  # one question at a time

# The page lives in ui.html.
PAGE = (ROOT / "ui.html").read_text().replace("{{BOT}}", __import__("html").escape(agent.BOT_NAME))


PASSWORD = os.environ.get("WEB_PASSWORD", "")  # set it when the page is public (any user name works)
if os.environ.get("HOST", "127.0.0.1") != "127.0.0.1" and not PASSWORD:
    raise SystemExit("Set WEB_PASSWORD before you serve the page on a public address.")


class Handler(BaseHTTPRequestHandler):
    def _authorized(self):
        if not PASSWORD:
            return True
        try:
            _, pw = base64.b64decode(self.headers.get("Authorization", "")[6:]).decode().split(":", 1)
        except Exception:
            pw = ""
        if hmac.compare_digest(pw.encode(), PASSWORD.encode()):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="bot"')
        self.end_headers()
        self.wfile.write(b"password required")
        return False

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._authorized():
            return
        if self.path.startswith("/job/"):
            return self._json(JOBS.get(self.path[5:], {"done": True, "reply": "lost: the server restarted, ask again", "events": []}))
        if self.path == "/links":
            if agent.COMPUTER != "modal":
                return self._json({"live_view": "about:blank", "preview": "local mode: set COMPUTER=modal for a live screen"})
            try:
                return self._json(agent.modal_computer.urls(agent.BOT_NAME))
            except Exception as e:
                return self._json({"live_view": "about:blank", "preview": f"no computer: {e}"})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGE.encode())

    def do_POST(self):
        if not self._authorized():
            return
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"]
        job = uuid.uuid4().hex
        JOBS[job] = {"done": False}
        threading.Thread(target=self._answer, args=(job, text), daemon=True).start()
        self._json({"job": job})

    @staticmethod
    def _answer(job, text):
        events = []

        def on_event(kind, data):
            events.append({"kind": kind, "data": base64.b64encode(data).decode() if kind == "screenshot" else data})

        with LOCK:
            MESSAGES.append({"role": "user", "content": text})
            try:
                reply = agent.think(MESSAGES, on_event)
            except Exception as e:
                reply = f"error: {e}"
            MESSAGES.append({"role": "assistant", "content": reply})
        JOBS[job] = {"done": True, "reply": reply, "events": events}


if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8788"))
    print(f"{agent.BOT_NAME} on http://{host}:{port} (computer: {agent.COMPUTER})", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()

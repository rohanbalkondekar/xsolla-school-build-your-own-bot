"""Host one bot on Modal, 24/7: the web UI at a public URL (password) + the Slack bot (Socket Mode).

One always-on container runs two processes: `web.py` (BOT_NAME=web) and `agent/agent.py` (the Slack bot).
Each bot's computer is still a Modal Sandbox (COMPUTER=modal), exactly as on a laptop.

Secret "school-bot" holds: ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, ANTHROPIC_MODEL (+ DEFAULT_*_MODEL),
SLACK_BOT_TOKEN, SLACK_APP_TOKEN, BOT_NAME, WEB_PASSWORD, optional SELFCHECK_CHANNEL.

Deploy: modal deploy host_modal.py      Stop: modal app stop school-bot      Logs: modal app logs school-bot
"""
import os
import subprocess
from pathlib import Path

import modal

ROOT = Path(__file__).parent
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("claude-agent-sdk", "slack-bolt>=1.20", "modal")
    .add_local_dir(ROOT, "/app", ignore=[".venv", "bots", ".env", "workspace", "**/__pycache__", ".pytest_cache", "tests"])
)
app = modal.App("school-bot", image=image)
state = modal.Dict.from_name("school-bot-state", create_if_missing=True)


def _selfcheck():
    """Post 'online (hosted)' once per deploy into SELFCHECK_CHANNEL, so you see the hosted bot works."""
    channel = os.environ.get("SELFCHECK_CHANNEL")
    version = os.environ.get("MODAL_IMAGE_ID", "") + os.environ.get("SELFCHECK_VERSION", "")
    if not channel or state.get("selfcheck") == version:
        return
    from slack_sdk import WebClient
    try:
        WebClient(token=os.environ["SLACK_BOT_TOKEN"]).chat_postMessage(
            channel=channel, text=f"{os.environ.get('BOT_NAME', 'bot')} is online (hosted)")
        state["selfcheck"] = version
        print("selfcheck: posted to", channel, flush=True)
    except Exception as e:
        print("selfcheck failed:", e, flush=True)


@app.cls(secrets=[modal.Secret.from_name("school-bot")], min_containers=1, max_containers=1,
         cpu=0.5, memory=1024, timeout=3600)
@modal.concurrent(max_inputs=50)
class Bot:
    @modal.enter()
    def start(self):
        env = {**os.environ, "COMPUTER": "modal", "PYTHONUNBUFFERED": "1"}
        # The Slack bot; restart it if it ever exits.
        subprocess.Popen(["bash", "-c", "while true; do python /app/agent/agent.py; echo 'slack bot exited, restart in 5 s'; sleep 5; done"],
                         env=env, cwd="/app")
        _selfcheck()

    @modal.web_server(port=8788, startup_timeout=120)
    def web(self):
        env = {**os.environ, "COMPUTER": "modal", "PYTHONUNBUFFERED": "1", "BOT_NAME": "web", "HOST": "0.0.0.0", "PORT": "8788"}
        subprocess.Popen(["python", "/app/web.py"], env=env, cwd="/app")

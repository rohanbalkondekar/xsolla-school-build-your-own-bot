"""Wake the bot on a schedule: every day at 09:00 it does TASK and posts the result to Slack.

No human message starts it; the clock does. The bot uses the same brain and the same computer as in Slack.
To continue, reply in its thread (in a channel, @mention the bot); the hosted bot (host_modal.py) answers.

Uses the same Modal secret as host_modal.py ("school-bot"). Set the channel when you run or deploy:

  CRON_CHANNEL=C0123456789 modal run cron_modal.py      # run it once now, to test
  CRON_CHANNEL=C0123456789 modal deploy cron_modal.py   # run it every day at 09:00
  modal app stop school-bot-cron                         # stop the schedule

CRON_CHANNEL: a channel ID (channel name > View channel details > bottom) or a DM ID.
Invite the bot to the channel first.

For a team of bots: make TASK mention your planner (`<@PLANNER_ID> ...`) and post it with another bot's token.
The planner then wakes up and hands the work to the others, as it does after a human message.
"""
import os
import re
from pathlib import Path

import modal

TASK = ("Open news.ycombinator.com, read the top 5 stories, and reply with their titles and links, "
        "plus one line on why each one matters to a game developer.")
SCHEDULE = modal.Cron("0 9 * * *", timezone="Asia/Kuala_Lumpur")  # minute hour day month weekday

ROOT = Path(__file__).parent
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("claude-agent-sdk", "slack-bolt>=1.20", "modal")
    .add_local_dir(ROOT, "/app", ignore=[".venv", "bots", ".env", "workspace", "**/__pycache__", ".pytest_cache", "tests"])
)
app = modal.App("school-bot-cron", image=image)
channel = modal.Secret.from_dict({"CRON_CHANNEL": os.environ.get("CRON_CHANNEL", "")})


@app.function(secrets=[modal.Secret.from_name("school-bot"), channel], schedule=SCHEDULE, timeout=20 * 60)
def daily():
    import sys
    os.environ["COMPUTER"] = "modal"
    sys.path.insert(0, "/app/agent")
    import agent
    from slack_sdk import WebClient

    slack, where = WebClient(token=os.environ["SLACK_BOT_TOKEN"]), os.environ["CRON_CHANNEL"]
    thread = slack.chat_postMessage(channel=where, text=f"Scheduled task: {TASK}")["ts"]

    def on_event(kind, data):
        if kind == "screenshot":  # show what the bot sees, as in a normal Slack thread
            slack.files_upload_v2(channel=where, thread_ts=thread, content=data,
                                  filename="screen.png", title=f"{agent.BOT_NAME}'s screen")

    reply = agent.think([{"role": "user", "content": TASK}], on_event)
    reply = re.sub(r"\s*\bDONE\.?\s*$", "", reply) or "Done."  # DONE is a signal for other bots
    slack.chat_postMessage(channel=where, thread_ts=thread, text=agent.to_slack(reply))


@app.local_entrypoint()
def main():
    daily.remote()

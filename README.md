# Build Your Own Bot

Reference code from the Xsolla School lecture **"Applied AI at Xsolla"** (3 Dec 2026): the one bot we built in class.

## What is in this repo

- `botfarm/` — Slack bot + minimal web UI. The bot runs on the Claude Agent SDK with its own computer (a local folder or a Modal desktop sandbox), plus `host_modal.py` for 24/7 hosting.
- `digit-demo/` — Classroom ML demo (draw a digit or letter, see how k-nearest neighbours classifies pixels). See `digit-demo/README.md` to download the MNIST/EMNIST data and run it.

## Quick start

1. **Claude Code + gateway key:** Install Claude Code and set `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, and `ANTHROPIC_MODEL` using the personal gateway key from your email. Verify `claude` works before starting.
2. **Bot setup:**
   ```bash
   cd botfarm
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env   # add your ANTHROPIC_AUTH_TOKEN from the email
   set -a; source .env; set +a
   python agent/agent.py --cli
   ```
3. **Modal (each bot's own computer):** Sign up at modal.com (free monthly credit), run `modal token new`, and keep `COMPUTER=modal` in `.env`. Open `python web.py` at http://localhost:8788 to chat with the bot and watch its live screen.
4. **Slack:** Follow `botfarm/SLACK-SETUP.md` to create a free Slack workspace, import `botfarm/slack-manifest.yml`, and copy your `xoxb-` and `xapp-` tokens. Put the tokens in `.env` and run `python agent/agent.py`.

## How it works

**In the terminal** (`python agent/agent.py --cli`): you type, the bot uses its tools, it answers.

![The bot in the terminal](examples/00-terminal-cli.png)

**In the web UI** (`python web.py`, then open http://localhost:8788): chat on the left, the bot's own computer on the right. Here it opened YouTube in its browser and read what is trending in gaming.

![Web UI: chat and live view](examples/00-web-ui-chat-and-live-view.png)

**In Slack**: the same brain answers in a thread and posts what it sees (setup: `botfarm/SLACK-SETUP.md`).

## Homework

Build a team of three bots that finish one real task together, with real tools and evals. The full brief is in the homework page you got by email.

This repo is one bot. Building the team is your job: use it for reference, and do not copy it, because you will explain your own code.

**Extra (optional): start on a schedule, not on a message.** Real agents often wake up on a signal: a time, a new ticket, a new file. `botfarm/cron_modal.py` is a working example: every day at 09:00 the bot does a task on its own computer and posts the result to Slack, with no human message.

```bash
cd botfarm
CRON_CHANNEL=C0123456789 modal run cron_modal.py      # run it once now, to test
CRON_CHANNEL=C0123456789 modal deploy cron_modal.py   # then every day at 09:00
modal app stop school-bot-cron                         # stop the schedule
```

It needs the Modal secret `school-bot` from hosting (see "Host it on Modal" in `botfarm/README.md`). Change `TASK` and `SCHEDULE` at the top of the file. For your team, let the schedule wake your first bot, and let it hand the work to the others. See the screenshots below.

## What it should look like

Screenshots from our own test runs in Slack. The links in them have expired.

**One bot builds a site and replies with a public link** (your homework must also share a live link):

![One bot builds a page and replies with a public link](examples/04-one-bot-site-with-public-link.png)

**A team of three bots (planner, coder, reviewer) after one human message:**

1. The planner splits the work and hands it to the coder and the reviewer.
   ![The planner hands off the work](examples/01-team-start.png)
2. The coder builds and serves the page; the reviewer opens it in its own browser and checks it.
   ![The coder builds, the reviewer checks](examples/02-team-build-and-review.png)
3. They agree on DONE, and the bot-to-bot limit stops the thread.
   ![The team says DONE](examples/03-team-done.png)

**A scheduled task: no human message, the clock starts it** (`botfarm/cron_modal.py`, run once to test):

1. At the set time the bot posts the task, opens the site on its own computer and shows its screen.
   ![A scheduled task starts](examples/05-scheduled-task-start.png)
2. It replies in the same thread with the result.
   ![The scheduled task result](examples/06-scheduled-task-result.png)

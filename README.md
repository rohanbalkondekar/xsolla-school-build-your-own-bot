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

## Homework

Build a team of three bots that finish one real task together, with real tools and evals. The full brief is in the homework page you got by email.

This repo is one bot. Building the team is your job: use it for reference, and do not copy it, because you will explain your own code.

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

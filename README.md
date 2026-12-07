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

See the homework page you got by email. This repo is one bot; building the team is your job. Use it for reference, and do not copy it: you will explain your own code.

# Bot farm — build your own Slack bot with its own computer

One bot = one Slack app + the agent loop + its own computer.

```
Slack thread  <->  agent.py (Claude Agent SDK runs the loop)  <->  its computer (folder or container)
                         |
                   your key (School LiteLLM gateway)
```

## Setup (15 min)

0. Claude Code installed and working with your key (step 0 of the lecture). The Agent SDK is Claude Code as a library.
1. `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. `cp .env.example .env` and put your key from the email in `ANTHROPIC_AUTH_TOKEN` (same values as for Claude Code).
3. Test the brain alone: `set -a; source .env; set +a; python agent/agent.py --cli`
   Ask: "write a python script that prints the first 10 primes, run it, show me the output".

## Make the Slack app (10 min)

Step-by-step guide with fixes for common errors: **SLACK-SETUP.md**. Short version:

1. https://api.slack.com/apps → Create New App → From a manifest → pick your own free Slack workspace (create one at slack.com/get-started) → paste `slack-manifest.yml` (change the name).
2. Install to workspace → copy the **Bot User OAuth Token** (`xoxb-…`).
3. Basic Information → App-Level Tokens → Generate, scope `connections:write` → copy (`xapp-…`).

## Run it

```bash
set -a; source .env; set +a   # SLACK_BOT_TOKEN, SLACK_APP_TOKEN, BOT_NAME
python agent/agent.py
```
Then DM the bot or `@mention` it in a channel.

## Bots talking to bots

A bot answers when it is mentioned, by a person or by another bot. After 6 bot messages in one thread they stop (`MAX_BOT_HOPS`).

## The brain

`agent/agent.py` does not write its own loop. It uses the **Claude Agent SDK** (`claude-agent-sdk`): the same harness as Claude Code. `query(prompt, options)` calls the model, runs the tools it asks for, feeds back the results and repeats (max 12 turns).

- Our tools (`run_shell`, `write_file`, `read_file`, and with Modal the screen tools) are plain Python functions, given to the SDK as an in-process MCP server named `computer` (`create_sdk_mcp_server` + `@tool`). Claude sees them as `mcp__computer__run_shell` and so on.
- `tools=[]` switches off Claude Code's own tools (Bash, Read, Write, WebFetch...), so every action happens on the bot's computer. `allowed_tools` lets our tools run without a permission prompt.
- Model and key come from the same env as Claude Code: `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_MODEL`.
- Screenshots go back to the model as images, and to Slack or the web UI through `on_event`.

## Files

- `agent/agent.py` — the bot: Slack in/out, the brain (Claude Agent SDK), its tools.
- `cron_modal.py` — runs a task on a schedule (every day at 09:00) and posts the result to Slack.
- `tests/` — offline test with a fake model: `pytest -q tests`.

## Safety

- The process runner is for your laptop only: `run_shell` runs real commands as you. Use `COMPUTER=modal` for anything shared.
- Never paste your key or tokens into Slack. `.env` and `bots/` are in `.gitignore`.

## A real computer: screen, browser, live view, deploy

With `COMPUTER=modal` each bot gets a Linux desktop on Modal (Xvfb + Chromium), like a person's computer:
- Tools: `open_url`, `screenshot` (the model sees the image), `click`, `type_text`, `press_key`, plus shell and files.
- **Live view:** `computer_links` gives a URL; open it to watch the bot's screen and click to take over.
- **Deploy:** anything the bot serves on port 3000 is public at the preview URL.
- In Slack, every screenshot is posted into the thread.

## Minimal web UI (no Slack needed)

`python web.py` → http://localhost:8788 : chat on the left, the bot's live screen on the right. Same brain as the Slack bot.

## Give each bot a computer on Modal (setup)

1. `modal token new` (`modal` is in requirements.txt) (sign in; a personal account has free monthly credit).
2. In `.env` set `COMPUTER=modal`.
3. Each bot now gets its own Modal Sandbox with its own disk (`/work`). It sleeps after 20 idle minutes and wakes on the next message; files stay.

## Host it on Modal (24/7, no laptop)

One always-on container runs the web UI (public URL, password) and the Slack bot (Socket Mode, no Slack config change). Bots' computers stay Modal Sandboxes.

```bash
# 1. secret with your values (keys never in the code; use a .env-style file you then delete)
modal secret create school-bot --from-dotenv hosted.env --force
#    hosted.env: ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, ANTHROPIC_MODEL,
#                SLACK_BOT_TOKEN, SLACK_APP_TOKEN, BOT_NAME, WEB_PASSWORD
# 2. deploy (prints the web URL; log in with any user name + WEB_PASSWORD)
modal deploy host_modal.py
# 3. watch, stop
modal app logs school-bot
modal app stop school-bot
```

Stop the laptop copy of the Slack bot when the hosted one runs. The always-on container costs money every hour (small: 0.5 CPU, 1 GB) until you stop it.

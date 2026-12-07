# Put your bot in Slack (about 15 minutes)

You need: the bot working in the terminal first (`python agent/agent.py --cli`, see README step 3).

## 1. A Slack workspace you control (3 min)

Use your own free workspace, not the company one: company workspaces need an admin to approve new apps.

1. Go to https://slack.com/get-started#/createnew
2. Enter your email, tick "I'm not a robot", then type the 6-digit code from the email.
3. Name the workspace (for example `yourname-bots`). Skip inviting people.

## 2. Make the Slack app from the manifest (3 min)

1. Go to https://api.slack.com/apps and click **Create New App**, then **From a manifest**.
2. Pick your workspace and click **Next**.
3. Choose **YAML**, delete the example, paste all of `slack-manifest.yml`, and change both `my-bot` names to your bot's name. Click **Next**, then **Create**.

The manifest asks Slack for exactly what the bot needs:

| Setting | Why |
|---|---|
| `chat:write` | reply in threads |
| `files:write` | post the bot's screenshots into the thread |
| `channels:history`, `groups:history`, `im:history` | read the thread, so the bot remembers the conversation after a restart |
| `app_mentions:read` | see `@my-bot` mentions |
| events `message.channels`, `message.groups`, `message.im` | Slack sends the bot every message; the code answers only DMs and messages that mention it |
| `socket_mode_enabled: true` | the bot connects out to Slack, so it runs on your laptop with no public URL |

## 3. Get the two tokens (3 min)

1. **Bot token:** left menu **OAuth & Permissions**, then **Install to Workspace**, then **Allow**. Copy the **Bot User OAuth Token** (starts with `xoxb-`).
2. **App token:** left menu **Basic Information**, scroll to **App-Level Tokens**, then **Generate Token and Scopes**. Name it `socket`, add the scope `connections:write`, then **Generate**. Copy the token (starts with `xapp-`).

Put both in `.env` (never in Slack, never in git; `.env` is in `.gitignore`):

```
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
```

## 4. Run it (1 min)

```bash
set -a; source .env; set +a
python agent/agent.py
```

You should see `my-bot is online as U0...`. Leave it running.

## 5. Talk to it (2 min)

- **DM:** in Slack, open **Apps** in the left sidebar (or search for your bot's name), then send: `make a page that says hello and give me the public link`.
- **In a channel:** type `/invite @my-bot` in the channel, then write `@my-bot what is on xsolla.com right now? take a screenshot`.
- The bot answers in a thread. With `COMPUTER=modal` its screenshots appear in the thread, and anything it serves on port 3000 is public at the preview link it gives you.

## If it does not work

| You see | Fix |
|---|---|
| `invalid_auth` or `not_authed` | wrong or old token; copy both again. A reinstall changes the `xoxb-` token. |
| bot is online but never answers in a channel | invite it to the channel (`/invite @my-bot`) and mention it |
| it answers in DMs only after you click "Messages" | in the app settings: **App Home**, then tick "Allow users to send messages" (the manifest already sets this) |
| `missing_scope` | add the scope in **OAuth & Permissions**, then **Reinstall to Workspace**, then copy the new `xoxb-` token |
| answers twice | do not add the `app_mention` event; the `message` events already cover mentions |
| 401 from the model | the key in `ANTHROPIC_AUTH_TOKEN` is wrong; test it with Claude Code first |

"""One Slack bot = one agent with its own computer (a workspace folder or a Modal Sandbox).

The brain is the Claude Agent SDK (Claude Code as a library): it runs the loop for us.
We switch off Claude Code's own tools and give it OUR tools, so every action happens on the bot's computer.

Env:
  ANTHROPIC_BASE_URL    the School LiteLLM gateway (same as for Claude Code)
  ANTHROPIC_AUTH_TOKEN  your personal key
  ANTHROPIC_MODEL       e.g. claude-sonnet
  SLACK_BOT_TOKEN       xoxb-...  (Slack app > OAuth & Permissions)
  SLACK_APP_TOKEN       xapp-...  (Slack app > Basic Information > App-Level Tokens, scope connections:write)
  BOT_NAME, BOT_ROLE    its name and its job description
  WORKDIR               the bot's computer in local mode: it may only touch files here
  COMPUTER              "local" (default: a folder on your laptop) or "modal" (a Modal Sandbox per bot)
  MAX_BOT_HOPS          how many bot-to-bot replies in one thread before it stops (default 6)

Run:  python agent.py          (Slack)
      python agent.py --cli    (talk to it in the terminal, no Slack needed)
"""
import asyncio
import base64
import json
import re
import os
import shlex
import subprocess
import sys
import threading
from pathlib import Path

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, ToolUseBlock, create_sdk_mcp_server, query, tool

WORKDIR = Path(os.environ.get("WORKDIR", "./workspace")).resolve()
WORKDIR.mkdir(parents=True, exist_ok=True)
BOT_NAME = os.environ.get("BOT_NAME", "helper")
BOT_ROLE = os.environ.get("BOT_ROLE", "a helpful engineering assistant")
MAX_TURNS = 12
MAX_BOT_HOPS = int(os.environ.get("MAX_BOT_HOPS", "6"))
COMPUTER = os.environ.get("COMPUTER", "local")
if COMPUTER == "modal":
    import modal_computer
    WORKDIR = Path("/work")

SYSTEM = f"""You are {BOT_NAME}, {BOT_ROLE}.
You live in Slack (and a small web UI) and you have your own Linux computer. Your files are in {WORKDIR}.
Use the tools to do real work: run commands, write files, check results.
""" + ("""Your computer has a screen with a Chromium browser. Use open_url, screenshot, click, type_text and
press_key to use it like a person: always take a screenshot to see the result of an action.
Every screenshot you take is shown to the human automatically (posted in the Slack thread or the web UI),
so never say you cannot attach it.
To deploy a web app, serve it on port 3000 (for example `nohup python3 -m http.server 3000 &`),
then call computer_links and share the preview URL. Share the live view URL when a human wants to watch.
""" if COMPUTER == "modal" else "") + """Other bots may be in the channel. To hand work to one, mention it as <@ID> in your reply
and say exactly what you need. When your part is done, say DONE and stop.
Keep replies short. Never print secrets."""

# name: (description, input schema). The model sees these; run_tool() does the work.
TOOLS = {
    "run_shell": ("Run a shell command on your computer (cwd = your workspace). Returns stdout+stderr.", {"command": str}),
    "write_file": ("Write a text file in your workspace.", {"path": str, "content": str}),
    "read_file": ("Read a text file from your workspace.", {"path": str}),
}
if COMPUTER == "modal":
    TOOLS |= {
        "open_url": ("Open a URL in your browser.", {"url": str}),
        "screenshot": ("See your screen (1280x800).", {}),
        "click": ("Click at x,y on your screen.", {"x": int, "y": int}),
        "type_text": ("Type text where the cursor is.", {"text": str}),
        "press_key": ("Press a key, e.g. Return, Tab, ctrl+l.", {"key": str}),
        "computer_links": ("Get your live view URL (humans watch and take over) and your preview URL (port 3000).", {}),
    }


def _safe(path: str) -> Path:
    p = (WORKDIR / path).resolve()
    if WORKDIR not in p.parents and p != WORKDIR:
        raise ValueError("path is outside your workspace")
    return p


def run_tool_modal(name: str, args: dict):
    path = shlex.quote(args.get("path", "."))
    if name == "run_shell":
        return modal_computer.run(BOT_NAME, args["command"])
    if name == "write_file":
        data = base64.b64encode(args["content"].encode())
        modal_computer.run(BOT_NAME, f"mkdir -p $(dirname {path}) && base64 -d > {path}", stdin=data)
        return f"wrote {len(args['content'])} chars to {args['path']}"
    if name == "read_file":
        return modal_computer.run(BOT_NAME, f"tail -c 8000 {path}")
    if name == "open_url":
        modal_computer.run(BOT_NAME, f"chromium --no-sandbox --user-data-dir=/work/.chromium {shlex.quote(args['url'])} "
                                     ">/dev/null 2>&1 & sleep 3")
        return {"text": f"opened {args['url']}", "image": modal_computer.screenshot(BOT_NAME)}
    if name == "screenshot":
        return {"text": "screenshot", "image": modal_computer.screenshot(BOT_NAME)}
    if name == "click":
        modal_computer.run(BOT_NAME, f"xdotool mousemove {int(args['x'])} {int(args['y'])} click 1; sleep 1")
        return {"text": f"clicked {args['x']},{args['y']}", "image": modal_computer.screenshot(BOT_NAME)}
    if name == "type_text":
        modal_computer.run(BOT_NAME, f"xdotool type --delay 20 -- {shlex.quote(args['text'])}")
        return f"typed {len(args['text'])} chars"
    if name == "press_key":
        modal_computer.run(BOT_NAME, f"xdotool key {shlex.quote(args['key'])}; sleep 1")
        return {"text": f"pressed {args['key']}", "image": modal_computer.screenshot(BOT_NAME)}
    if name == "computer_links":
        return json.dumps(modal_computer.urls(BOT_NAME))
    return f"unknown tool {name}"


def run_tool(name: str, args: dict):
    """Do one action on the bot's computer. Returns text, or {"text", "image"} when there is a screenshot."""
    try:
        if COMPUTER == "modal":
            return run_tool_modal(name, args)
        if name == "run_shell":
            r = subprocess.run(args["command"], shell=True, cwd=WORKDIR, capture_output=True, text=True, timeout=120)
            return (r.stdout + r.stderr)[-4000:] or f"(exit {r.returncode}, no output)"
        if name == "write_file":
            p = _safe(args["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"])
            return f"wrote {len(args['content'])} chars to {args['path']}"
        if name == "read_file":
            return _safe(args["path"]).read_text()[-8000:]
        return f"unknown tool {name}"
    except Exception as e:  # the model sees the error and can recover
        return f"error: {e}"


def computer(on_event):
    """Our tools as an in-process MCP server named "computer" (Claude sees them as mcp__computer__<name>)."""
    def make(name, description, schema):
        @tool(name, description, schema)
        async def handler(args):
            out = await asyncio.to_thread(run_tool, name, args)  # modal calls block, so run them in a thread
            if isinstance(out, dict):  # a screenshot: show it to the model and to the human
                on_event("screenshot", out["image"])
                return {"content": [{"type": "text", "text": out["text"]},
                                    {"type": "image", "data": base64.b64encode(out["image"]).decode(), "mimeType": "image/png"}]}
            return {"content": [{"type": "text", "text": out}]}
        return handler
    return create_sdk_mcp_server("computer", tools=[make(n, d, s) for n, (d, s) in TOOLS.items()])


async def _think(messages: list, on_event) -> str:
    # The SDK takes one prompt, so earlier turns go in as a transcript (Slack rebuilds them from the thread).
    *earlier, last = messages
    prompt = "".join(f"[{m['role']}]: {m['content']}\n\n" for m in earlier)
    prompt = (f"Conversation so far:\n\n{prompt}Now reply to the last message:\n\n" if earlier else "") + last["content"]
    options = ClaudeAgentOptions(
        system_prompt=SYSTEM,
        model=os.environ.get("ANTHROPIC_MODEL"),
        mcp_servers={"computer": computer(on_event)},
        tools=[],  # switch off Claude Code's own tools (Bash, Read, Write, WebFetch, ...)
        allowed_tools=[f"mcp__computer__{n}" for n in TOOLS],  # our tools run without asking
        setting_sources=[],  # ignore ~/.claude settings, hooks and CLAUDE.md on this machine
        max_turns=MAX_TURNS,
        cwd=str(WORKDIR) if COMPUTER == "local" else None,
    )
    reply = ""
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, ToolUseBlock):
                    on_event("tool", f"{block.name.removeprefix('mcp__computer__')} {json.dumps(block.input)[:200]}")
        if isinstance(msg, ResultMessage):
            reply = msg.result or ("I hit my step limit. Tell me what to try next." if msg.subtype == "error_max_turns" else "")
    return reply


def think(messages: list, on_event=None) -> str:
    """messages = [{"role": "user"|"assistant", "content": text}, ...], the last one is the new question.
    on_event(kind, data) lets Slack or the web UI show progress: ("tool", "name args") and ("screenshot", png)."""
    return asyncio.run(_think(messages, on_event or (lambda kind, data: None)))


def cli():
    messages = []
    while True:
        try:
            text = input("you> ")
        except EOFError:
            return
        messages.append({"role": "user", "content": text})
        reply = think(messages, lambda kind, data: print("   ⚙", data) if kind == "tool" else None)
        messages.append({"role": "assistant", "content": reply})
        print(f"{BOT_NAME}>", reply)


def to_slack(text: str) -> str:
    """Slack uses its own markup: *bold*, <url|label>. Convert the model's Markdown."""
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"<\2|\1>", text)
    return re.sub(r"(?m)^#{1,6} +(.+)$", r"*\1*", text)


def slack():
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    app = App(token=os.environ["SLACK_BOT_TOKEN"])
    busy = threading.Lock()
    me = app.client.auth_test()["user_id"]

    def history(channel, thread_ts):
        """Rebuild the conversation from the Slack thread, so the bot survives restarts."""
        msgs = app.client.conversations_replies(channel=channel, ts=thread_ts, limit=50)["messages"]
        out = [{"role": "user", "content": f"(Your Slack ID is <@{me}>.)"}]
        for m in msgs:
            role = "assistant" if m.get("user") == me else "user"
            who = m.get("user") or m.get("bot_id") or "someone"
            out.append({"role": role, "content": m.get("text", "") if role == "assistant" else f"<@{who}>: {m.get('text', '')}"})
        bot_hops = sum(1 for m in msgs if m.get("bot_id") and not m.get("files"))  # screenshots are not hand-offs
        return out, bot_hops

    # One handler for everything: DMs, channel mentions, and other bots that mention us.
    # (Subscribe to message.channels + message.im only; app_mention would double-reply.)
    @app.event("message")
    def on_message(event, say):
        if event.get("subtype") not in (None, "bot_message") or event.get("user") == me:
            return
        is_dm = event.get("channel_type") == "im"
        if not is_dm and f"<@{me}>" not in event.get("text", ""):
            return
        mentions = re.findall(r"<@(\w+)>", event.get("text", ""))
        if not is_dm and not event.get("bot_id") and mentions and mentions[0] != me:
            return  # a person wrote "@planner ... @coder ...": only the first bot answers, it hands off the rest
        thread = event.get("thread_ts") or event["ts"]
        messages, bot_hops = history(event["channel"], thread)
        if event.get("bot_id") and bot_hops >= MAX_BOT_HOPS:
            say(text=f"Stopping: {bot_hops} bot messages in this thread. A human must continue.", thread_ts=thread)
            return

        def on_event(kind, data):
            if kind == "screenshot":  # post what the bot sees into the thread
                app.client.files_upload_v2(channel=event["channel"], thread_ts=thread, content=data,
                                           filename="screen.png", title=f"{BOT_NAME}'s screen")

        with busy:  # one computer = one job at a time; a queued job re-reads the thread when its turn comes
            messages, _ = history(event["channel"], thread)
            if messages[-1]["role"] == "assistant":
                return  # I already answered everything that was waiting
            reply = to_slack(think(messages, on_event))
        if is_dm:  # "DONE" is a signal for other bots; people do not need it
            reply = re.sub(r"\s*\bDONE\.?\s*$", "", reply) or "Done."
        say(text=reply, thread_ts=thread)

    print(f"{BOT_NAME} is online as {me}, workspace {WORKDIR}")
    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()


if __name__ == "__main__":
    cli() if "--cli" in sys.argv else slack()

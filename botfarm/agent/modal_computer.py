"""The bot's own computer on Modal: a Linux desktop with a browser, one per bot.

What it has:
- A screen (Xvfb 1280x800) with a window manager and Chromium.
- A live view you open in your browser (noVNC). You see what the bot does and you can take over.
- A preview URL: anything the bot serves on port 3000 is public at that URL ("deploy").
- Its own disk (/work on a Modal Volume): files survive sleep and restart.
- It sleeps after IDLE minutes with no command and wakes on the next one. reset() = brand-new computer.

Needs `modal token new` once.
"""
import os

import modal

APP = "botfarm"
IDLE = int(os.environ.get("COMPUTER_IDLE_MINUTES", "20"))
DISPLAY = ":99"

IMAGE = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("xvfb", "x11vnc", "fluxbox", "novnc", "websockify", "chromium", "fonts-dejavu",
                 "scrot", "xdotool", "git", "curl", "procps")
    .pip_install("requests", "flask")
)

# Starts the desktop, the live view and the browser, then keeps the box alive.
START = f"""
export DISPLAY={DISPLAY}
Xvfb {DISPLAY} -screen 0 1280x800x24 >/tmp/xvfb.log 2>&1 &
sleep 1
fluxbox >/tmp/wm.log 2>&1 &
x11vnc -display {DISPLAY} -forever -shared -nopw -rfbport 5900 -quiet >/tmp/vnc.log 2>&1 &
websockify --web /usr/share/novnc 6080 localhost:5900 >/tmp/ws.log 2>&1 &
mkdir -p /work
chromium --no-sandbox --no-first-run --disable-dev-shm-usage --start-maximized \\
  --user-data-dir=/work/.chromium about:blank >/tmp/chromium.log 2>&1 &
tail -f /dev/null
"""


def _names(bot: str):
    safe = "".join(c if c.isalnum() or c == "-" else "-" for c in bot.lower())[:40]
    return f"bot-{safe}", f"botfarm-{safe}"


def _sandbox(bot: str) -> modal.Sandbox:
    sb_name, vol_name = _names(bot)
    app = modal.App.lookup(APP, create_if_missing=True)
    try:
        sb = modal.Sandbox.from_name(APP, sb_name)
        if sb.poll() is None:
            try:  # really alive? (a sandbox that is shutting down still says "running")
                sb.exec("true", timeout=20).wait()
                return sb
            except Exception:
                sb.wait(raise_on_termination=False)  # let it finish, then start a fresh one
    except modal.exception.NotFoundError:
        pass
    vol = modal.Volume.from_name(vol_name, create_if_missing=True)
    return modal.Sandbox.create("bash", "-c", START, app=app, image=IMAGE, name=sb_name,
                                volumes={"/work": vol}, workdir="/work", encrypted_ports=[6080, 3000],
                                cpu=2, memory=4096, timeout=24 * 3600, idle_timeout=IDLE * 60)


def run(bot: str, command: str, stdin: bytes | None = None, timeout: int = 120, text: bool = True):
    sb = _sandbox(bot)
    p = sb.exec("bash", "-c", f"export DISPLAY={DISPLAY}; {command}", workdir="/work", timeout=timeout, text=text)
    if stdin is not None:
        p.stdin.write(stdin)
        p.stdin.write_eof()
        p.stdin.drain()
    p.wait()
    out = p.stdout.read()
    err = p.stderr.read()
    sb.exec("sync", "/work").wait()  # commit files to the Volume
    if not text:
        return out
    return (out + err)[-4000:] or f"(exit {p.returncode}, no output)"


def screenshot(bot: str) -> bytes:
    """PNG of the bot's screen."""
    return run(bot, "scrot -o /tmp/shot.png >/dev/null 2>&1; cat /tmp/shot.png", text=False)


def urls(bot: str) -> dict:
    """Live view (watch + take over) and preview (port 3000) URLs."""
    sb = _sandbox(bot)
    sb.exec("bash", "-c", "for i in $(seq 30); do (exec 3<>/dev/tcp/127.0.0.1/6080) 2>/dev/null && break; sleep 1; done").wait()
    t = sb.tunnels()
    return {"live_view": t[6080].url + "/vnc.html?autoconnect=1&resize=scale&reconnect=1&reconnect_delay=2000",
            "preview": t[3000].url}


def reset(bot: str):
    sb_name, vol_name = _names(bot)
    try:
        sb = modal.Sandbox.from_name(APP, sb_name)
        sb.terminate()
        sb.wait(raise_on_termination=False)
    except modal.exception.NotFoundError:
        pass
    try:
        modal.Volume.objects.delete(vol_name)
    except modal.exception.NotFoundError:
        pass

"""Offline tests: the tools, the workspace fence, and think() with a fake SDK. No Slack, no network, no key."""
import asyncio, os, sys, tempfile
from pathlib import Path

os.environ["WORKDIR"] = tempfile.mkdtemp()
os.environ["COMPUTER"] = "local"
sys.path.insert(0, str(Path(__file__).parents[1] / "agent"))
import agent  # noqa: E402
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock  # noqa: E402


def test_tools_write_and_run():
    assert "wrote" in agent.run_tool("write_file", {"path": "hello.py", "content": "print(6*7)"})
    assert "42" in agent.run_tool("run_shell", {"command": f"{sys.executable} hello.py"})
    assert agent.run_tool("read_file", {"path": "hello.py"}) == "print(6*7)"


def test_workspace_escape_blocked():
    assert "outside your workspace" in agent.run_tool("read_file", {"path": "../../etc/passwd"})


def test_only_our_tools_are_offered():
    server = agent.computer(lambda kind, data: None)
    assert server["name"] == "computer"
    assert set(agent.TOOLS) == {"run_shell", "write_file", "read_file"}


def test_think_reports_tools_and_returns_answer(monkeypatch):
    seen = {}

    async def fake_query(prompt, options):
        seen["prompt"], seen["options"] = prompt, options
        yield AssistantMessage(content=[ToolUseBlock(id="1", name="mcp__computer__run_shell", input={"command": "echo 42"})],
                               model="fake")
        yield AssistantMessage(content=[TextBlock(text="42")], model="fake")
        yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=2,
                            session_id="s", result="The answer is 42. DONE")

    monkeypatch.setattr(agent, "query", fake_query)
    events = []
    out = agent.think([{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"},
                       {"role": "user", "content": "compute 6*7"}], lambda k, d: events.append((k, d)))
    assert out == "The answer is 42. DONE"
    assert events == [("tool", 'run_shell {"command": "echo 42"}')]
    assert seen["prompt"].endswith("compute 6*7") and "[assistant]: hello" in seen["prompt"]
    assert seen["options"].tools == [] and seen["options"].max_turns == 12
    assert seen["options"].allowed_tools == ["mcp__computer__run_shell", "mcp__computer__write_file", "mcp__computer__read_file"]


def test_screenshot_goes_to_model_and_human(monkeypatch):
    monkeypatch.setattr(agent, "run_tool", lambda name, args: {"text": "screenshot", "image": b"PNG"})
    captured = {}
    monkeypatch.setattr(agent, "create_sdk_mcp_server", lambda name, tools: captured.update({t.name: t for t in tools}))
    events = []
    agent.computer(lambda k, d: events.append((k, d)))
    result = asyncio.run(captured["run_shell"].handler({"command": "x"}))
    assert result["content"][1] == {"type": "image", "data": "UE5H", "mimeType": "image/png"}
    assert events == [("screenshot", b"PNG")]

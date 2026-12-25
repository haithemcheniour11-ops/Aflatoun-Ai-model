import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from video_assistant.mcp_adapter import (
    ApprovalDenied,
    MCPIntegrationError,
    Product,
    _tool_prompt,
    call_discovered_tool,
    make_tool_definitions,
    server_arguments,
    validate_tool_call,
)
from video_assistant.models import Shot


class FakeSession:
    def __init__(self):
        self.calls = []

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return SimpleNamespace(isError=False, content=[], structuredContent=None)


def fake_tool(name="board.write", readonly=False):
    return SimpleNamespace(
        name=name,
        description="Mutate a local board.",
        inputSchema={
            "type": "object",
            "properties": {"path": {"type": "string"}, "confirm": {"type": "boolean"}},
            "required": ["path", "confirm"],
            "additionalProperties": False,
        },
        annotations={"readOnlyHint": readonly, "destructiveHint": True},
    )


def test_mcp_schema_mapping_uses_only_discovered_schemas():
    tool = fake_tool()
    definitions, lookup = make_tool_definitions([tool])
    assert definitions[0]["function"]["name"] == "mcp_tool_0"
    assert definitions[0]["function"]["parameters"] == tool.inputSchema
    assert lookup["mcp_tool_0"].tool is tool


def test_effectcraft_prompt_carries_canvas_size_and_exact_caption():
    shot = Shot.model_validate(
        {
            "id": "tilcayo-intro",
            "duration_seconds": 9,
            "renderer": "effectcraft",
            "on_screen_text": ["KNOWN LOCALLY. NEW TO SCIENCE."],
            "design_notes": "Whiteboard line art, no photos.",
            "asset_searches": [],
            "narration": "Known by name in its home region.",
        }
    )
    prompt = _tool_prompt(
        Product("effectcraft", "EffectCraft", "effectcraft-cli.exe"),
        shot,
        Path(r"C:\isolated\output"),
        "",
        30,
        1920,
        1080,
    )
    assert "Canvas: 1920x1080 pixels, 30 fps" in prompt
    assert "Exact narration/caption text: Known by name in its home region." in prompt


def test_tool_call_rejects_unknown_name_and_invalid_arguments():
    _, lookup = make_tool_definitions([fake_tool()])
    with pytest.raises(MCPIntegrationError, match="not discovered"):
        validate_tool_call(lookup, "mcp_tool_1", {})
    with pytest.raises(MCPIntegrationError, match="invalid arguments"):
        validate_tool_call(lookup, "mcp_tool_0", {"path": "scene.anicraft"})


@pytest.mark.parametrize(
    "tool_name",
    ["anicraft.document.save", "effectcraft.composition.save"],
)
def test_mutation_denial_prevents_mcp_forwarding(tool_name):
    async def exercise():
        session = FakeSession()
        tool = fake_tool(tool_name)
        _, lookup = make_tool_definitions([tool])
        approvals = []

        async def deny(name, arguments, annotations):
            approvals.append((name, arguments, annotations))
            return False

        with pytest.raises(ApprovalDenied):
            await call_discovered_tool(
                session,
                lookup,
                "mcp_tool_0",
                {"path": "local.anicraft", "confirm": True},
                deny,
            )
        assert approvals[0][0] == tool_name
        assert session.calls == []

    asyncio.run(exercise())


def test_mutation_is_forwarded_only_after_exact_arguments_are_approved():
    async def exercise():
        session = FakeSession()
        tool = fake_tool("anicraft.document.save")
        _, lookup = make_tool_definitions([tool])
        expected = {"path": "isolated/scene.anicraft", "confirm": True}
        shown = []

        async def approve(name, arguments, annotations):
            shown.append((name, arguments, annotations))
            return True

        await call_discovered_tool(session, lookup, "mcp_tool_0", expected, approve)
        assert shown[0][1] == expected
        assert session.calls == [(tool.name, expected)]

    asyncio.run(exercise())


def test_read_only_tool_does_not_request_approval():
    async def exercise():
        session = FakeSession()
        tool = fake_tool("anicraft.document.inspect", readonly=True)
        _, lookup = make_tool_definitions([tool])

        async def unexpected_approval(*_args):
            raise AssertionError("Read-only tool should not ask for approval.")

        await call_discovered_tool(
            session,
            lookup,
            "mcp_tool_0",
            {"path": "board.anicraft", "confirm": False},
            unexpected_approval,
        )
        assert len(session.calls) == 1

    asyncio.run(exercise())


def test_publishing_command_is_blocked_even_after_discovery():
    tool = SimpleNamespace(
        name="anicraft_run",
        inputSchema={
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "params": {"type": "object"},
            },
            "required": ["command"],
        },
        annotations={"readOnlyHint": False},
    )
    _, lookup = make_tool_definitions([tool])
    with pytest.raises(MCPIntegrationError, match="disabled"):
        validate_tool_call(
            lookup,
            "mcp_tool_0",
            {"command": "account.connect", "params": {}},
        )


def test_anicraft_mcp_launch_uses_documented_roots(tmp_path):
    executable = tmp_path / "anicraft-cli.exe"
    executable.write_bytes(b"test")
    read_root = tmp_path / "read"
    write_root = tmp_path / "write"
    read_root.mkdir()
    write_root.mkdir()
    assert server_arguments("anicraft", str(executable), read_root, write_root) == [
        "mcp",
        "--automation-read-root",
        str(read_root.resolve()),
        "--automation-write-root",
        str(write_root.resolve()),
    ]

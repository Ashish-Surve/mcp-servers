"""
Tests for scripts/build_finetune_dataset.py.

Exercises process_file() against a small synthetic transcript fixture (NOT
real personal data) that mimics the real Claude Code JSONL schema confirmed
by hand: {"type": "user"|"assistant", "message": {"role", "content": [...]}}
with content blocks of type text/thinking/tool_use/tool_result.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from build_finetune_dataset import process_file  # noqa: E402


def _write_transcript(path, lines):
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")


def test_extracts_obsidian_tool_calls_with_history_and_success(tmp_path):
    lines = [
        {
            "type": "user",
            "isMeta": True,
            "message": {"role": "user", "content": "<local-command-caveat>ignore me</local-command-caveat>"},
            "uuid": "u0",
        },
        {
            "type": "user",
            "message": {"role": "user", "content": "what's today's date?"},
            "uuid": "u1",
            "sessionId": "sess-1",
        },
        {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": "internal reasoning, should be dropped"},
                    {"type": "tool_use", "id": "tu1", "name": "mcp__obsidian-daily-notes__get_today", "input": {}},
                ],
            },
            "uuid": "a1",
            "sessionId": "sess-1",
            "timestamp": "2026-01-01T00:00:00Z",
        },
        {
            "type": "user",
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "tu1", "content": '{"result":"2026-01-01"}', "is_error": False}],
            },
            "uuid": "u2",
        },
        {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": "Got it, setting priority now."},
                    {
                        "type": "tool_use",
                        "id": "tu2",
                        "name": "mcp__obsidian-daily-notes__set_priority",
                        "input": {"slot": 9, "task": "x"},
                    },
                ],
            },
            "uuid": "a2",
            "sessionId": "sess-1",
            "timestamp": "2026-01-01T00:01:00Z",
        },
        {
            "type": "user",
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "tu2", "content": "❌ Priority must be 1, 2, or 3", "is_error": True}],
            },
            "uuid": "u3",
        },
    ]
    path = tmp_path / "sess-1.jsonl"
    _write_transcript(path, lines)

    examples = list(process_file(path))

    assert len(examples) == 2

    ex1 = examples[0]
    assert ex1["meta"]["tool"] == "get_today"
    assert ex1["meta"]["success"] is True
    assert ex1["meta"]["session_id"] == "sess-1"
    # Meta/caveat message must be filtered out; real user text must be first.
    assert ex1["messages"][0] == {"role": "user", "content": "what's today's date?"}
    last = ex1["messages"][-1]
    assert last["role"] == "assistant" and last["content"] is None
    call = last["tool_calls"][0]["function"]
    assert call["name"] == "get_today"
    assert json.loads(call["arguments"]) == {}

    ex2 = examples[1]
    assert ex2["meta"]["tool"] == "set_priority"
    assert ex2["meta"]["success"] is False
    # History for the 2nd example includes the 1st tool call + its result.
    roles = [m["role"] for m in ex2["messages"]]
    assert roles == ["user", "assistant", "tool", "assistant"]
    call2 = ex2["messages"][-1]["tool_calls"][0]["function"]
    assert call2["name"] == "set_priority"
    assert json.loads(call2["arguments"]) == {"slot": 9, "task": "x"}
    assert ex2["messages"][-1]["content"] == "Got it, setting priority now."


def test_skips_malformed_lines_and_non_obsidian_tools(tmp_path):
    lines = [
        {"type": "user", "message": {"role": "user", "content": "hello"}},
        {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [{"type": "tool_use", "id": "tu1", "name": "Bash", "input": {"command": "ls"}}],
            },
        },
        {
            "type": "user",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu1", "content": "file.txt"}]},
        },
    ]
    path = tmp_path / "sess-2.jsonl"
    text = "\n".join(json.dumps(line) for line in lines) + "\nnot valid json at all\n"
    path.write_text(text, encoding="utf-8")

    examples = list(process_file(path))
    assert examples == []


def test_unknown_success_when_no_tool_result_found(tmp_path):
    lines = [
        {"type": "user", "message": {"role": "user", "content": "capture this idea"}},
        {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [{"type": "tool_use", "id": "tu1", "name": "mcp__obsidian-daily-notes__inbox_capture", "input": {"text": "idea"}}],
            },
            "sessionId": "sess-3",
            "timestamp": "2026-01-01T00:00:00Z",
        },
    ]
    path = tmp_path / "sess-3.jsonl"
    _write_transcript(path, lines)

    examples = list(process_file(path))
    assert len(examples) == 1
    assert examples[0]["meta"]["success"] is None

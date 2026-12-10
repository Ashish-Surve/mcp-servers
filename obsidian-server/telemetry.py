"""
telemetry.py — Structured JSONL logging of every MCP tool call.

Captures execution records (tool, arguments, result, latency, success) for
later use building a fine-tuning dataset. This module only ever sees the
already-decided (tool_name, arguments) — not the user request that led to
it — so it records *what ran*, not *why it was chosen*.

patch_fastmcp() must be called BEFORE instantiating FastMCP(...): FastMCP's
__init__ wires the low-level server's dispatch handler to the bound method
`self.call_tool` at construction time, so patching the instance afterwards
would be a no-op — the handler already captured the original method.
"""

import json
import os
import time
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from config import DATASET_LOG_PATH, log

_original_call_tool = FastMCP.call_tool


def _extract_text(result) -> str:
    # FastMCP.call_tool (with convert_result=True) actually returns a
    # (content_blocks, structured_dict) tuple at runtime, despite the type
    # hint reading `Sequence[ContentBlock] | dict[str, Any]` — handle that
    # shape first, falling back to the two hinted shapes for robustness.
    blocks, structured = (result, None)
    if isinstance(result, tuple) and len(result) == 2:
        blocks, structured = result

    try:
        text = "\n".join(block.text for block in blocks if hasattr(block, "text"))
    except TypeError:
        text = ""
    if text:
        return text

    if isinstance(structured, dict):
        return json.dumps(structured, default=str)
    if isinstance(result, dict):
        return json.dumps(result, default=str)
    return str(result)


def _write_record(record: dict) -> None:
    try:
        os.makedirs(os.path.dirname(DATASET_LOG_PATH) or ".", exist_ok=True)
        with open(DATASET_LOG_PATH, "a") as f:
            f.write(json.dumps(record, default=str) + "\n")
    except Exception as exc:
        log.warning(f"telemetry: failed to write tool-call record: {exc}")


async def _logged_call_tool(self, name, arguments):
    started = time.perf_counter()
    timestamp = datetime.now(timezone.utc).isoformat()
    result = None
    error = None
    try:
        result = await _original_call_tool(self, name, arguments)
        return result
    except Exception as exc:
        error = str(exc)
        raise
    finally:
        latency_ms = (time.perf_counter() - started) * 1000
        text = _extract_text(result) if result is not None else ""
        success = error is None and not text.lstrip().startswith("❌")
        _write_record({
            "timestamp": timestamp,
            "tool": name,
            "arguments": arguments,
            "result": text,
            "success": success,
            "error": error,
            "latency_ms": round(latency_ms, 2),
        })


def patch_fastmcp() -> None:
    """Install the tool-call logger. Call before any FastMCP(...) is constructed."""
    FastMCP.call_tool = _logged_call_tool

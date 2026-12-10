"""
Tests for telemetry.py — JSONL tool-call logging.

Exercises _logged_call_tool directly against a stubbed `_original_call_tool`
so no real FastMCP instance or Obsidian API is touched, and no patching of
the real FastMCP class leaks across tests.
"""

import json

import pytest


@pytest.fixture()
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch):
    monkeypatch.setenv("OBSIDIAN_API_KEY", "test-key")
    monkeypatch.setenv("OBSIDIAN_URL", "https://127.0.0.1:27124/")


@pytest.fixture()
def log_path(tmp_path, monkeypatch):
    import telemetry
    path = tmp_path / "tool_calls.jsonl"
    monkeypatch.setattr(telemetry, "DATASET_LOG_PATH", str(path), raising=False)
    return path


class _FakeContentBlock:
    def __init__(self, text):
        self.text = text


def _read_records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.mark.anyio
async def test_logs_success_call(monkeypatch, log_path):
    import telemetry

    async def fake_original(self, name, arguments):
        return [_FakeContentBlock("✅ Priority 1 set: write report")]

    monkeypatch.setattr(telemetry, "_original_call_tool", fake_original)

    result = await telemetry._logged_call_tool(object(), "set_priority", {"slot": 1, "task": "write report"})

    assert result[0].text.startswith("✅")
    records = _read_records(log_path)
    assert len(records) == 1
    record = records[0]
    assert record["tool"] == "set_priority"
    assert record["arguments"] == {"slot": 1, "task": "write report"}
    assert record["success"] is True
    assert record["error"] is None
    assert record["latency_ms"] >= 0


@pytest.mark.anyio
async def test_extracts_text_from_real_runtime_tuple_shape(monkeypatch, log_path):
    # FastMCP.call_tool(convert_result=True) actually returns a
    # (content_blocks, structured_dict) tuple at runtime, not a bare dict
    # or bare block sequence as the type hint suggests. Regression guard
    # for a bug where this shape silently logged an empty result.
    import telemetry

    async def fake_original(self, name, arguments):
        return ([_FakeContentBlock("2026-12-10")], {"result": "2026-12-10"})

    monkeypatch.setattr(telemetry, "_original_call_tool", fake_original)

    await telemetry._logged_call_tool(object(), "get_today", {})

    record = _read_records(log_path)[0]
    assert record["result"] == "2026-12-10"
    assert record["success"] is True


@pytest.mark.anyio
async def test_logs_domain_failure_as_unsuccessful(monkeypatch, log_path):
    import telemetry

    async def fake_original(self, name, arguments):
        return [_FakeContentBlock("❌ Priority must be 1, 2, or 3")]

    monkeypatch.setattr(telemetry, "_original_call_tool", fake_original)

    await telemetry._logged_call_tool(object(), "set_priority", {"slot": 9, "task": "x"})

    record = _read_records(log_path)[0]
    assert record["success"] is False
    assert record["error"] is None


@pytest.mark.anyio
async def test_logs_exception_and_reraises(monkeypatch, log_path):
    import telemetry

    async def fake_original(self, name, arguments):
        raise RuntimeError("boom")

    monkeypatch.setattr(telemetry, "_original_call_tool", fake_original)

    with pytest.raises(RuntimeError):
        await telemetry._logged_call_tool(object(), "vault_write", {"path": "x"})

    record = _read_records(log_path)[0]
    assert record["success"] is False
    assert record["error"] == "boom"


@pytest.mark.anyio
async def test_write_failure_does_not_break_tool_call(monkeypatch, log_path):
    import telemetry

    monkeypatch.setattr(telemetry, "DATASET_LOG_PATH", "/nonexistent/\0/path.jsonl", raising=False)

    async def fake_original(self, name, arguments):
        return [_FakeContentBlock("✅ ok")]

    monkeypatch.setattr(telemetry, "_original_call_tool", fake_original)

    result = await telemetry._logged_call_tool(object(), "get_today", {})
    assert result[0].text == "✅ ok"

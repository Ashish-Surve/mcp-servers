"""
Integration test harness — exercises the real server.py tool functions
end-to-end against a freshly scaffolded, real temp-directory vault.

Unlike the unit tests elsewhere in tests/ (which mock VaultClient), these
tests swap only the HTTP transport underneath the real httpx.Client used by
VaultClient: FakeObsidianTransport implements just enough of the Obsidian
Local REST API (GET/PUT/DELETE /vault/{path}, GET /vault/{folder}/ listing)
to serve real files under a temp directory. Every tool call still goes
through the real VaultClient -> DailyNote/CalendarManager/GoalsManager ->
server.py code path, so bugs in path construction, folder-name env vars,
or template rendering are caught the same way they'd surface on a real
machine with a real vault.

The temp vault is scaffolded with the project's own setup.py logic (same
folders + seed files a real `uv run setup.py` run produces), not a
hand-rolled fixture tree, so drift between setup.py and these tests is
caught automatically.
"""

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# Modules whose module-level state depends on env vars read at import time
# (config.py constants, and the vault/notes/events/goals/server singletons
# built from them). Reloaded fresh per test for full isolation.
#
# telemetry is deliberately NOT included: FastMCP.call_tool is patched once
# on the class the first time telemetry is imported, and server.py's
# `telemetry.patch_fastmcp()` call is idempotent on re-import — reloading
# telemetry itself would re-capture `_original_call_tool` as the
# *already-patched* method and stack wrappers on every test.
_RELOAD_MODULES = ("server", "config", "vault", "notes", "events", "goals")


def _load_setup_module():
    """Import setup.py standalone, the same way tests/test_setup.py does."""
    spec = importlib.util.spec_from_file_location("setup", REPO_ROOT / "setup.py")
    mod = importlib.util.module_from_spec(spec)
    with patch("dotenv.load_dotenv"):
        spec.loader.exec_module(mod)
    return mod


def scaffold_vault(root: Path) -> None:
    """Build a real vault directory tree using the project's own setup.py
    scaffolding logic (folders + seed files), mirroring `setup.py main()`."""
    setup = _load_setup_module()
    root.mkdir(parents=True, exist_ok=True)
    for folder in setup.FOLDERS:
        setup.ensure_folder(root, folder)
    setup.ensure_file(root / "08-Queue/Priority-Queue.md", setup.PRIORITY_QUEUE_CONTENT)
    setup.ensure_file(root / "02-Long-Term-Goals/Long-Term-Goals.md", setup.LONG_TERM_GOALS_CONTENT)
    setup.ensure_file(root / "01-Templates/Enhanced Daily Template.md", setup.DAILY_TEMPLATE_CONTENT)
    setup.ensure_file(root / "CLAUDE.md", setup.CLAUDE_MD_CONTENT)


class FakeObsidianTransport(httpx.BaseTransport):
    """Fakes just enough of the Obsidian Local REST API, backed by real
    files under `root` on disk, to let VaultClient's real HTTP code run
    without a live Obsidian instance."""

    def __init__(self, root: Path):
        self.root = root

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        url_path = request.url.path
        assert url_path.startswith("/vault"), f"unexpected path: {url_path}"
        rel = url_path[len("/vault"):].lstrip("/")
        is_dir_request = url_path.endswith("/")
        fs_path = (self.root / rel) if rel else self.root

        if request.method == "GET":
            if is_dir_request:
                if not fs_path.is_dir():
                    return httpx.Response(404)
                entries = sorted(
                    (child.name + "/" if child.is_dir() else child.name)
                    for child in fs_path.iterdir()
                )
                return httpx.Response(200, json={"files": entries})
            if not fs_path.is_file():
                return httpx.Response(404)
            return httpx.Response(200, text=fs_path.read_text())

        if request.method == "PUT":
            fs_path.parent.mkdir(parents=True, exist_ok=True)
            fs_path.write_bytes(request.content)
            return httpx.Response(200)

        if request.method == "DELETE":
            if not fs_path.is_file():
                return httpx.Response(404)
            fs_path.unlink()
            return httpx.Response(200)

        return httpx.Response(405)  # pragma: no cover


@pytest.fixture()
def mcp_server(tmp_path, monkeypatch):
    """Scaffold a fresh temp vault, import a clean server.py against it
    (real env vars, real folder names, real setup.py-generated templates),
    and swap in the fake HTTP transport so all file I/O hits real files
    under `vault_root`.

    Returns a namespace with `.server` (the imported server module — call
    its tool functions directly, e.g. ctx.server.get_today()) and
    `.vault_root` (Path, for asserting on real files written by a call).
    """
    vault_root = tmp_path / "vault"
    scaffold_vault(vault_root)

    monkeypatch.setenv("OBSIDIAN_API_KEY", "test-key")
    monkeypatch.setenv("OBSIDIAN_URL", "https://127.0.0.1:27124/")
    monkeypatch.setenv("DAILY_NOTES_FOLDER", "05-Daily-Notes")
    monkeypatch.setenv("CALENDAR_FOLDER", "06-Calendar-Events")
    monkeypatch.setenv("KNOWLEDGE_FOLDER", "10-Knowledge")
    monkeypatch.setenv("PLANNING_ROOT", "")
    monkeypatch.setenv("DATASET_LOG_PATH", str(tmp_path / "tool_calls.jsonl"))

    for name in list(sys.modules):
        if name in _RELOAD_MODULES:
            del sys.modules[name]

    import server as server_mod

    server_mod.vault._client = httpx.Client(
        transport=FakeObsidianTransport(vault_root),
        base_url="http://fake-obsidian",
    )

    return types.SimpleNamespace(server=server_mod, vault_root=vault_root)

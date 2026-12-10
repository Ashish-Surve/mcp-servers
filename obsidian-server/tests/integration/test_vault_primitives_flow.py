"""
End-to-end tests for the Vault Primitive tools (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""


def test_vault_read_missing_file(mcp_server):
    result = mcp_server.server.vault_read("nope/does-not-exist.md")
    assert result.startswith("❌")
    assert "not found" in result


def test_vault_write_creates_real_file(mcp_server):
    result = mcp_server.server.vault_write("scratch/note.md", "hello world")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "scratch" / "note.md"
    assert path.exists()
    assert path.read_text() == "hello world"


def test_vault_read_reads_back_written_content(mcp_server):
    mcp_server.server.vault_write("scratch/note.md", "hello world")
    result = mcp_server.server.vault_read("scratch/note.md")
    assert result == "hello world"


def test_vault_write_overwrites_existing_content(mcp_server):
    mcp_server.server.vault_write("scratch/note.md", "version 1")
    mcp_server.server.vault_write("scratch/note.md", "version 2")

    content = (mcp_server.vault_root / "scratch" / "note.md").read_text()
    assert content == "version 2"
    assert "version 1" not in content


def test_vault_append_creates_file_if_missing(mcp_server):
    result = mcp_server.server.vault_append("scratch/log.md", "first entry")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "scratch" / "log.md"
    assert path.exists()
    assert "first entry" in path.read_text()


def test_vault_append_adds_to_existing_content(mcp_server):
    mcp_server.server.vault_write("scratch/log.md", "line one")
    mcp_server.server.vault_append("scratch/log.md", "line two")

    content = (mcp_server.vault_root / "scratch" / "log.md").read_text()
    assert "line one" in content
    assert "line two" in content
    assert content.index("line one") < content.index("line two")


def test_vault_list_root_non_recursive(mcp_server):
    result = mcp_server.server.vault_list()
    assert "09-Inbox/" in result
    assert "08-Queue/" in result


def test_vault_list_missing_folder(mcp_server):
    result = mcp_server.server.vault_list(folder="does-not-exist")
    assert "No files found" in result


def test_vault_list_non_recursive_does_not_descend(mcp_server):
    mcp_server.server.vault_write("10-Knowledge/MOCs/Guitar.md", "x")
    result = mcp_server.server.vault_list(folder="10-Knowledge")
    assert "MOCs/" in result
    assert "Guitar.md" not in result


def test_vault_list_recursive_descends_into_subfolders(mcp_server):
    mcp_server.server.vault_write("10-Knowledge/MOCs/Guitar.md", "x")
    result = mcp_server.server.vault_list(folder="10-Knowledge", recursive=True)
    assert "10-Knowledge/MOCs/Guitar.md" in result

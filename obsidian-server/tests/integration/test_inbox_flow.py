"""
End-to-end tests for the Inbox tools (server.py) against a real scaffolded
temp vault — see tests/integration/conftest.py for the harness.
"""


def test_inbox_list_empty(mcp_server):
    result = mcp_server.server.inbox_list()
    assert "Inbox is empty" in result


def test_inbox_capture_writes_frontmatter_and_content(mcp_server):
    result = mcp_server.server.inbox_capture(content="Some raw thought", source_type="idea", title="My Idea")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "09-Inbox" / "My Idea.md"
    assert path.exists()
    content = path.read_text()
    assert "type: idea" in content
    assert "status: unprocessed" in content
    assert "Some raw thought" in content


def test_inbox_capture_auto_titles_from_timestamp_when_no_title(mcp_server):
    result = mcp_server.server.inbox_capture(content="dump content")
    assert result.startswith("✅")

    files = list((mcp_server.vault_root / "09-Inbox").iterdir())
    assert len(files) == 1
    assert "dump" in files[0].name


def test_inbox_list_reports_multiple_items(mcp_server):
    mcp_server.server.inbox_capture(content="First", title="Item One")
    mcp_server.server.inbox_capture(content="Second", title="Item Two")

    result = mcp_server.server.inbox_list()
    assert "2 item(s) in inbox" in result
    assert "Item One.md" in result
    assert "Item Two.md" in result

"""
End-to-end tests for the Knowledge Base tools (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""


def test_knowledge_create_in_root(mcp_server):
    result = mcp_server.server.knowledge_create(title="Gradient Descent", content="It descends gradients.")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "10-Knowledge" / "Gradient Descent.md"
    assert path.exists()
    content = path.read_text()
    assert "It descends gradients." in content


def test_knowledge_create_in_subfolder_auto_creates_folder(mcp_server):
    result = mcp_server.server.knowledge_create(
        title="Backprop", content="Chain rule.", subfolder="Data-Science"
    )
    assert result.startswith("✅")

    path = mcp_server.vault_root / "10-Knowledge" / "Data-Science" / "Backprop.md"
    assert path.exists()


def test_knowledge_create_formats_tags_as_yaml_list(mcp_server):
    mcp_server.server.knowledge_create(title="Tagged Note", content="x", tags="ml, python")
    content = (mcp_server.vault_root / "10-Knowledge" / "Tagged Note.md").read_text()
    assert "  - ml" in content
    assert "  - python" in content


def test_knowledge_create_unknown_moc_returns_exact_error(mcp_server):
    result = mcp_server.server.knowledge_create(title="Orphan", content="x", moc="NoSuchMOC")
    assert result == (
        "❌ Unknown MOC(s): NoSuchMOC. "
        "Existing MOCs: none. "
        "Use moc_create first, or pick from the list above."
    )
    # Must not have created the note when the MOC link is invalid.
    assert not (mcp_server.vault_root / "10-Knowledge" / "Orphan.md").exists()


def test_knowledge_create_unknown_moc_lists_existing_mocs(mcp_server):
    mcp_server.server.moc_create(title="DataScience")
    result = mcp_server.server.knowledge_create(title="Orphan", content="x", moc="Nope")
    assert "Existing MOCs: DataScience" in result


def test_knowledge_create_links_to_existing_moc_and_appends_backlink(mcp_server):
    mcp_server.server.moc_create(title="DataScience")
    result = mcp_server.server.knowledge_create(title="Backprop Basics", content="x", moc="DataScience")
    assert result.startswith("✅")

    note_content = (mcp_server.vault_root / "10-Knowledge" / "Backprop Basics.md").read_text()
    assert "[[DataScience]]" in note_content

    moc_content = (mcp_server.vault_root / "10-Knowledge" / "MOCs" / "DataScience.md").read_text()
    assert "- [[Backprop Basics]]" in moc_content


def test_knowledge_create_links_to_multiple_mocs(mcp_server):
    mcp_server.server.moc_create(title="DataScience")
    mcp_server.server.moc_create(title="Guitar")
    result = mcp_server.server.knowledge_create(
        title="Cross Topic", content="x", moc="DataScience, Guitar"
    )
    assert result.startswith("✅")

    ds_content = (mcp_server.vault_root / "10-Knowledge" / "MOCs" / "DataScience.md").read_text()
    guitar_content = (mcp_server.vault_root / "10-Knowledge" / "MOCs" / "Guitar.md").read_text()
    assert "- [[Cross Topic]]" in ds_content
    assert "- [[Cross Topic]]" in guitar_content


def test_moc_create_writes_real_file(mcp_server):
    result = mcp_server.server.moc_create(title="Investing", description="All things money.", tags="finance")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "10-Knowledge" / "MOCs" / "Investing.md"
    assert path.exists()
    content = path.read_text()
    assert "# Investing" in content
    assert "All things money." in content
    assert "- finance" in content


def test_moc_list_empty(mcp_server):
    result = mcp_server.server.moc_list()
    assert "No MOCs found" in result


def test_moc_list_reports_existing_mocs_sorted(mcp_server):
    mcp_server.server.moc_create(title="Zebra")
    mcp_server.server.moc_create(title="Apple")

    result = mcp_server.server.moc_list()
    assert result.index("Apple") < result.index("Zebra")

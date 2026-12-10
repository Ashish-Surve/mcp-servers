"""
End-to-end tests for inbox_process (server.py) against a real scaffolded
temp vault — see tests/integration/conftest.py for the harness. Covers
every `destination` branch and the duplicate-file guard.
"""


def _capture(mcp_server, content="Raw captured text", title="Captured Item", source_type="dump"):
    mcp_server.server.inbox_capture(content=content, source_type=source_type, title=title)
    return f"{title}.md"


def _inbox_path(mcp_server, filename):
    return mcp_server.vault_root / "09-Inbox" / filename


# ── knowledge ──────────────────────────────────────────────────────────────


def test_inbox_process_to_knowledge(mcp_server):
    filename = _capture(mcp_server, content="Interesting fact.", title="KFact")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="knowledge")
    assert result.startswith("✅")
    assert "10-Knowledge/KFact.md" in result

    knowledge_path = mcp_server.vault_root / "10-Knowledge" / "KFact.md"
    assert knowledge_path.exists()
    assert "Interesting fact." in knowledge_path.read_text()

    # Inbox item must be gone.
    assert not _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_knowledge_with_subfolder_and_moc(mcp_server):
    mcp_server.server.moc_create(title="DataScience")
    filename = _capture(mcp_server, content="DS note.", title="DSNote")
    result = mcp_server.server.inbox_process(
        inbox_filename=filename, destination="knowledge", subfolder="Data-Science", moc="DataScience"
    )
    assert result.startswith("✅")

    knowledge_path = mcp_server.vault_root / "10-Knowledge" / "Data-Science" / "DSNote.md"
    assert knowledge_path.exists()
    moc_content = (mcp_server.vault_root / "10-Knowledge" / "MOCs" / "DataScience.md").read_text()
    assert "[[DSNote]]" in moc_content


def test_inbox_process_to_knowledge_duplicate_guard(mcp_server):
    mcp_server.server.knowledge_create(title="Existing", content="already here")
    filename = _capture(mcp_server, content="dup content", title="Existing")

    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="knowledge")
    assert result.startswith("❌ Duplicate:")
    assert "10-Knowledge/Existing.md" in result

    # Must not have deleted the inbox item when routing failed.
    assert _inbox_path(mcp_server, filename).exists()
    # Must not have clobbered the existing knowledge note.
    assert "already here" in (mcp_server.vault_root / "10-Knowledge" / "Existing.md").read_text()


# ── reference ──────────────────────────────────────────────────────────────


def test_inbox_process_to_reference(mcp_server):
    filename = _capture(mcp_server, content="A citation.", title="RefNote", source_type="reference")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="reference")
    assert result.startswith("✅")

    ref_path = mcp_server.vault_root / "10-Knowledge" / "References" / "RefNote.md"
    assert ref_path.exists()
    assert "A citation." in ref_path.read_text()
    assert not _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_reference_duplicate_guard(mcp_server):
    mcp_server.server.knowledge_create(title="DupRef", content="first", subfolder="References")
    filename = _capture(mcp_server, content="second", title="DupRef")

    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="reference")
    assert result.startswith("❌ Duplicate:")
    assert _inbox_path(mcp_server, filename).exists()


# ── moc ────────────────────────────────────────────────────────────────────


def test_inbox_process_to_moc(mcp_server):
    filename = _capture(mcp_server, content="Hub description.", title="NewHub")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="moc")
    assert result.startswith("✅")

    moc_path = mcp_server.vault_root / "10-Knowledge" / "MOCs" / "NewHub.md"
    assert moc_path.exists()
    assert "Hub description." in moc_path.read_text()
    assert not _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_moc_duplicate_guard(mcp_server):
    mcp_server.server.moc_create(title="DupHub")
    filename = _capture(mcp_server, content="x", title="DupHub")

    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="moc")
    assert result.startswith("❌ Duplicate:")
    assert _inbox_path(mcp_server, filename).exists()


# ── project ────────────────────────────────────────────────────────────────


def test_inbox_process_to_project_requires_project_param(mcp_server):
    filename = _capture(mcp_server, content="x", title="NeedsProject")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="project")
    assert result.startswith("❌")
    assert "project" in result
    assert _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_project(mcp_server):
    filename = _capture(mcp_server, content="Project note body.", title="ProjNote")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="project", project="Alpha")
    assert result.startswith("✅")

    proj_path = mcp_server.vault_root / "Projects Information" / "Alpha" / "ProjNote.md"
    assert proj_path.exists()
    assert "Project note body." in proj_path.read_text()
    assert not _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_project_duplicate_guard(mcp_server):
    mcp_server.server.vault_write("Projects Information/Alpha/Dup.md", "existing")
    filename = _capture(mcp_server, content="x", title="Dup")

    result = mcp_server.server.inbox_process(
        inbox_filename=filename, destination="project", project="Alpha"
    )
    assert result.startswith("❌ Duplicate:")
    assert _inbox_path(mcp_server, filename).exists()


# ── queue ──────────────────────────────────────────────────────────────────


def test_inbox_process_to_queue(mcp_server):
    filename = _capture(mcp_server, content="Do the thing.", title="QueueItem")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="queue")
    assert result.startswith("✅")

    queue_content = (mcp_server.vault_root / "08-Queue" / "Priority-Queue.md").read_text()
    assert "- [ ] Do the thing." in queue_content
    assert not _inbox_path(mcp_server, filename).exists()


# ── daily ──────────────────────────────────────────────────────────────────


def test_inbox_process_to_daily_when_note_already_exists(mcp_server):
    today = mcp_server.server.get_today()
    mcp_server.server.get_daily_note()  # ensure today's note exists first
    filename = _capture(mcp_server, content="Daily musing.", title="DailyItem")

    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="daily")
    assert result.startswith("✅")

    content = mcp_server.server.get_daily_note(date=today)
    assert "Daily musing." in content
    assert not _inbox_path(mcp_server, filename).exists()


def test_inbox_process_to_daily_auto_creates_note_when_missing(mcp_server):
    # Regression guard: routing to "daily" before today's daily note exists
    # must not corrupt it into a raw, template-less file — it should be
    # created from the template first, just like set_priority/add_note do,
    # so later tools (set_priority, get_priorities, ...) still work on it.
    filename = _capture(mcp_server, content="First thing today.", title="FirstDaily")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="daily")
    assert result.startswith("✅")

    today = mcp_server.server.get_today()
    content = mcp_server.server.get_daily_note(date=today)
    assert "First thing today." in content
    # The template structure must still be intact.
    assert "### Priority 1" in content

    # A subsequent set_priority call on the same (now-templated) note must
    # still succeed — this would fail if inbox_process had written a raw,
    # template-less file instead of a proper daily note.
    set_result = mcp_server.server.set_priority(slot=1, task="Still works")
    assert set_result.startswith("✅")


# ── weekly ─────────────────────────────────────────────────────────────────


def test_inbox_process_to_weekly(mcp_server):
    filename = _capture(mcp_server, content="Weekly reflection.", title="WeeklyItem")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="weekly")
    assert result.startswith("✅")

    from goals import GoalsManager
    week_id = GoalsManager.current_week_id()
    weekly_path = mcp_server.vault_root / "04-Weekly" / f"{week_id}.md"
    assert weekly_path.exists()
    assert "Weekly reflection." in weekly_path.read_text()
    assert not _inbox_path(mcp_server, filename).exists()


# ── delete ─────────────────────────────────────────────────────────────────


def test_inbox_process_delete(mcp_server):
    filename = _capture(mcp_server, content="Throwaway.", title="Trash")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="delete")
    assert result.startswith("✅")
    assert not _inbox_path(mcp_server, filename).exists()


# ── unknown destination ──────────────────────────────────────────────────


def test_inbox_process_unknown_destination(mcp_server):
    filename = _capture(mcp_server, content="x", title="Mystery")
    result = mcp_server.server.inbox_process(inbox_filename=filename, destination="teleport")
    assert result.startswith("❌ Unknown destination: teleport")
    assert _inbox_path(mcp_server, filename).exists()


# ── missing inbox item ─────────────────────────────────────────────────────


def test_inbox_process_missing_inbox_item(mcp_server):
    result = mcp_server.server.inbox_process(inbox_filename="does-not-exist.md", destination="delete")
    assert result.startswith("❌")
    assert "not found" in result

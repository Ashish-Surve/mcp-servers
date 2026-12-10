"""
End-to-end tests for the Calendar tools (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""


def test_create_event_writes_real_event_file(mcp_server):
    result = mcp_server.server.create_event(
        title="Standup", start_time="09:00", end_time="09:15", category="Work", date="2026-03-02"
    )
    assert result.startswith("Calendar event created")

    event_path = mcp_server.vault_root / "06-Calendar-Events" / "Work" / "2026-03-02 Standup.md"
    assert event_path.exists()
    content = event_path.read_text()
    assert "title: Standup" in content
    assert 'startTime: "09:00"' in content


def test_create_event_rejects_invalid_category(mcp_server):
    result = mcp_server.server.create_event(
        title="Bad", start_time="09:00", end_time="10:00", category="Nonsense"
    )
    assert result.startswith("❌")


def test_create_event_links_to_existing_priority_slot(mcp_server):
    today = mcp_server.server.get_today()
    mcp_server.server.set_priority(slot=1, task="Deep work")
    result = mcp_server.server.create_event(
        title="Deep work block", start_time="10:00", end_time="11:00", category="Work",
        date=today, priority=1,
    )
    assert "Linked in Priority 1 time block" in result

    content = mcp_server.server.get_daily_note(date=today)
    assert "Deep work block" in content


def test_create_event_priority_link_warns_when_daily_note_missing(mcp_server):
    # No daily note has been created for this date yet, and create_event
    # (unlike set_priority) does not auto-create one before linking —
    # it should degrade gracefully rather than crash.
    result = mcp_server.server.create_event(
        title="Session", start_time="08:00", end_time="09:00", category="Guitar",
        date="2026-05-05", priority=2,
    )
    assert result.startswith("Calendar event created")
    assert "⚠️ Could not link to Priority 2" in result

    # The event itself must still have been created on disk.
    event_path = mcp_server.vault_root / "06-Calendar-Events" / "Guitar" / "2026-05-05 Session.md"
    assert event_path.exists()


def test_list_events_empty_category(mcp_server):
    result = mcp_server.server.list_events(category="Investing")
    assert "No events found in Investing" in result


def test_list_events_rejects_invalid_category(mcp_server):
    result = mcp_server.server.list_events(category="Nonsense")
    assert result.startswith("❌")


def test_list_events_filters_by_date_range(mcp_server):
    mcp_server.server.create_event(title="A", start_time="09:00", end_time="10:00", category="Habits", date="2026-01-10")
    mcp_server.server.create_event(title="B", start_time="09:00", end_time="10:00", category="Habits", date="2026-01-20")
    mcp_server.server.create_event(title="C", start_time="09:00", end_time="10:00", category="Habits", date="2026-02-01")

    result = mcp_server.server.list_events(category="Habits", date="2026-01-01", end_date="2026-01-31")
    assert "2026-01-10 A.md" in result
    assert "2026-01-20 B.md" in result
    assert "2026-02-01 C.md" not in result


def test_list_events_filters_by_single_date(mcp_server):
    mcp_server.server.create_event(title="A", start_time="09:00", end_time="10:00", category="Habits", date="2026-01-10")
    mcp_server.server.create_event(title="B", start_time="09:00", end_time="10:00", category="Habits", date="2026-01-20")

    result = mcp_server.server.list_events(category="Habits", date="2026-01-10")
    assert "2026-01-10 A.md" in result
    assert "2026-01-20 B.md" not in result


def test_delete_event_removes_real_file(mcp_server):
    mcp_server.server.create_event(title="Temp", start_time="09:00", end_time="10:00", category="Work", date="2026-04-01")
    event_path = mcp_server.vault_root / "06-Calendar-Events" / "Work" / "2026-04-01 Temp.md"
    assert event_path.exists()

    result = mcp_server.server.delete_event(title="Temp", category="Work", date="2026-04-01")
    assert result.startswith("✅")
    assert not event_path.exists()


def test_delete_event_nonexistent_returns_error(mcp_server):
    result = mcp_server.server.delete_event(title="Ghost", category="Work", date="2026-04-01")
    assert result.startswith("❌")
    assert "not found" in result


def test_delete_event_rejects_invalid_category(mcp_server):
    result = mcp_server.server.delete_event(title="Whatever", category="Nonsense")
    assert result.startswith("❌")

"""
End-to-end tests for the Daily Note tools (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""

from datetime import date


def test_get_today_returns_iso_date(mcp_server):
    result = mcp_server.server.get_today()
    assert result == date.today().isoformat()


def test_get_daily_note_auto_creates_on_first_read(mcp_server):
    today = mcp_server.server.get_today()
    content = mcp_server.server.get_daily_note()
    assert content
    assert "❌" not in content

    note_path = mcp_server.vault_root / "05-Daily-Notes" / today[:4] / today[5:7] / f"{today}.md"
    assert note_path.exists()


def test_set_priority_writes_task_into_real_note(mcp_server):
    result = mcp_server.server.set_priority(slot=1, task="Write the report", tag="work")
    assert result.startswith("✅")

    content = mcp_server.server.get_daily_note()
    assert "Write the report" in content
    assert "#work" in content


def test_set_priority_rejects_invalid_slot(mcp_server):
    result = mcp_server.server.set_priority(slot=9, task="x")
    assert result.startswith("❌")


def test_set_priority_with_scheduling_also_creates_calendar_event(mcp_server):
    result = mcp_server.server.set_priority(
        slot=2,
        task="Deep work block",
        start_time="09:00",
        end_time="10:00",
        category="Work",
    )
    assert result.startswith("✅")

    events_dir = mcp_server.vault_root / "06-Calendar-Events" / "Work"
    assert events_dir.is_dir()
    assert any(events_dir.iterdir())


def test_update_priority_requires_at_least_one_field(mcp_server):
    result = mcp_server.server.update_priority(slot=1)
    assert result.startswith("❌")


def test_update_priority_patches_existing_slot(mcp_server):
    mcp_server.server.set_priority(slot=1, task="Draft v1")
    result = mcp_server.server.update_priority(slot=1, task="Draft v2")
    assert result.startswith("✅")

    content = mcp_server.server.get_daily_note()
    assert "Draft v2" in content


def test_update_priority_auto_creates_daily_note_if_missing(mcp_server):
    # Regression guard: calling update_priority before any other tool has
    # touched today's note must not fail with "No daily note".
    result = mcp_server.server.update_priority(slot=1, task="First call of the day")
    assert result.startswith("✅")


def test_clear_priority_removes_task(mcp_server):
    mcp_server.server.set_priority(slot=1, task="Temp task")
    result = mcp_server.server.clear_priority(slot=1)
    assert result.startswith("✅")

    content = mcp_server.server.get_daily_note()
    assert "Temp task" not in content


def test_clear_priority_auto_creates_daily_note_if_missing(mcp_server):
    # Regression guard: calling clear_priority before any other tool has
    # touched today's note must not fail with "No daily note" — the slot
    # is simply reported as already empty.
    result = mcp_server.server.clear_priority(slot=1)
    assert "No daily note" not in result


def test_get_priorities_reports_empty_slots_by_default(mcp_server):
    mcp_server.server.get_daily_note()  # ensure note exists
    result = mcp_server.server.get_priorities()
    assert "empty" in result


def test_add_note_requires_valid_type(mcp_server):
    result = mcp_server.server.add_note(type="bogus", content="x")
    assert result.startswith("❌")


def test_add_note_appends_idea(mcp_server):
    # Regression guard: add_note must auto-create the daily note just like
    # set_priority does, not require some other tool to have created it
    # first (this was broken until now — see server.py add_note).
    result = mcp_server.server.add_note(type="idea", content="Build a thing")
    assert result.startswith("✅")

    content = mcp_server.server.get_daily_note()
    assert "Build a thing" in content


def test_plan_tomorrow_requires_slot_and_task_without_carry_over(mcp_server):
    result = mcp_server.server.plan_tomorrow()
    assert result.startswith("❌")


def test_plan_tomorrow_sets_tomorrow_slot(mcp_server):
    # Regression guard: plan_tomorrow must auto-create today's daily note
    # (it writes the Tomorrow Prep section of *today's* note) rather than
    # requiring some other tool to have created it first.
    result = mcp_server.server.plan_tomorrow(slot=1, task="Tomorrow's focus")
    assert result.startswith("✅")


def test_plan_tomorrow_carry_over_with_no_incomplete_priorities(mcp_server):
    mcp_server.server.get_daily_note()
    result = mcp_server.server.plan_tomorrow(carry_over=True)
    assert "No incomplete priorities" in result

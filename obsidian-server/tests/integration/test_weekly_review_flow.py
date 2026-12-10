"""
End-to-end tests for weekly_review_read (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""

from datetime import date, timedelta


def test_weekly_review_read_invalid_format(mcp_server):
    result = mcp_server.server.weekly_review_read(week="not-a-week")
    assert result.startswith("❌")
    assert "YYYY-WNN" in result


def test_weekly_review_read_current_week_with_no_notes(mcp_server):
    result = mcp_server.server.weekly_review_read()
    assert result == "No daily notes found for this week."


def test_weekly_review_read_explicit_week_with_no_notes(mcp_server):
    result = mcp_server.server.weekly_review_read(week="2026-W08")
    assert result == "No daily notes found for this week."


def test_weekly_review_read_combines_notes_created_this_week(mcp_server):
    today = date.today()
    monday = today - timedelta(days=today.weekday())

    # Create daily notes (via set_priority, which auto-creates them) for
    # two days in the current week so weekly_review_read has real content
    # to combine.
    day1 = monday.isoformat()
    day2 = (monday + timedelta(days=1)).isoformat()
    mcp_server.server.set_priority(slot=1, task="Task for day one", date=day1)
    mcp_server.server.set_priority(slot=1, task="Task for day two", date=day2)

    result = mcp_server.server.weekly_review_read()
    assert "Task for day one" in result
    assert "Task for day two" in result
    assert result.index("Task for day one") < result.index("Task for day two")
    # Days with no note must simply be omitted, not error.
    assert "---" in result


def test_weekly_review_read_explicit_week_matches_its_own_notes(mcp_server):
    # Monday of ISO week 2026-W08.
    monday = date.fromisocalendar(2026, 8, 1)
    day = monday.isoformat()
    mcp_server.server.set_priority(slot=1, task="Week eight task", date=day)

    result = mcp_server.server.weekly_review_read(week="2026-W08")
    assert "Week eight task" in result

    # A different week must not pick up notes from week 8.
    other_week_result = mcp_server.server.weekly_review_read(week="2026-W09")
    assert "Week eight task" not in other_week_result

"""
End-to-end tests for the Goal tools (server.py) against a real scaffolded
temp vault — see tests/integration/conftest.py for the harness.
"""


def test_get_goals_all_reports_missing_monthly_and_weekly(mcp_server):
    # Fresh vault: only Long-Term-Goals.md is seeded by setup.py.
    result = mcp_server.server.get_goals()
    assert "Long-Term Goals" in result
    assert "file not found" in result  # monthly + weekly


def test_get_goals_longterm_reads_seeded_file(mcp_server):
    result = mcp_server.server.get_goals(level="longterm")
    assert "Long-Term Goals" in result
    assert "Area 1" in result


def test_add_goal_longterm_appends_to_real_file(mcp_server):
    result = mcp_server.server.add_goal(level="longterm", code="DS", goal="Learn data science")
    assert result.startswith("✅")

    path = mcp_server.vault_root / "02-Long-Term-Goals" / "Long-Term-Goals.md"
    content = path.read_text()
    assert "### DS" in content
    assert "Learn data science" in content


def test_add_goal_monthly_auto_creates_file(mcp_server):
    # goals.py's add_goal() must create the monthly file first since a
    # fresh vault has none.
    result = mcp_server.server.add_goal(level="monthly", code="DS-M1", goal="Ship a model", feeds="DS")
    assert result.startswith("✅")

    from goals import GoalsManager
    month_id = GoalsManager.current_month_id()
    path = mcp_server.vault_root / "03-Monthly" / f"{month_id}.md"
    assert path.exists()
    content = path.read_text()
    assert "### DS-M1" in content
    assert "Ship a model" in content


def test_add_goal_weekly_auto_creates_file(mcp_server):
    result = mcp_server.server.add_goal(level="weekly", code="DS-W1", goal="Write report", feeds="DS-M1")
    assert result.startswith("✅")

    from goals import GoalsManager
    week_id = GoalsManager.current_week_id()
    path = mcp_server.vault_root / "04-Weekly" / f"{week_id}.md"
    assert path.exists()
    content = path.read_text()
    assert "### DS-W1" in content
    assert "- [ ] DS-W1" in content  # Done? checklist entry


def test_add_goal_rejects_invalid_level(mcp_server):
    result = mcp_server.server.add_goal(level="yearly", code="DS", goal="x")
    assert result.startswith("❌")
    assert "longterm" in result


def test_update_goal_status_monthly(mcp_server):
    mcp_server.server.add_goal(level="monthly", code="DS-M1", goal="Ship a model", feeds="DS")
    result = mcp_server.server.update_goal_status(code="DS-M1", level="monthly", status="in_progress")
    assert result.startswith("✅")

    from goals import GoalsManager
    month_id = GoalsManager.current_month_id()
    path = mcp_server.vault_root / "03-Monthly" / f"{month_id}.md"
    content = path.read_text()
    assert "**Status:** 🟡" in content


def test_update_goal_status_weekly_done_checks_checklist_box(mcp_server):
    mcp_server.server.add_goal(level="weekly", code="DS-W1", goal="Write report", feeds="DS-M1")
    result = mcp_server.server.update_goal_status(code="DS-W1", level="weekly", status="done")
    assert result.startswith("✅")

    from goals import GoalsManager
    week_id = GoalsManager.current_week_id()
    path = mcp_server.vault_root / "04-Weekly" / f"{week_id}.md"
    content = path.read_text()
    assert "**Status:** ✅" in content
    assert "- [x] DS-W1" in content


def test_update_goal_status_rejects_invalid_status(mcp_server):
    result = mcp_server.server.update_goal_status(code="DS-M1", level="monthly", status="bogus")
    assert result.startswith("❌")
    assert "not_started" in result


def test_update_goal_status_rejects_invalid_level(mcp_server):
    result = mcp_server.server.update_goal_status(code="DS-M1", level="yearly", status="done")
    assert result.startswith("❌")
    assert "monthly" in result and "weekly" in result


def test_update_goal_status_missing_file(mcp_server):
    # No monthly file created yet for this fresh vault.
    result = mcp_server.server.update_goal_status(code="DS-M1", level="monthly", status="done")
    assert result.startswith("❌")
    assert "not found" in result


def test_update_goal_status_unknown_code(mcp_server):
    mcp_server.server.add_goal(level="monthly", code="DS-M1", goal="Ship a model", feeds="DS")
    result = mcp_server.server.update_goal_status(code="NOPE", level="monthly", status="done")
    assert result.startswith("❌")
    assert "NOPE" in result

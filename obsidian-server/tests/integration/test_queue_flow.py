"""
End-to-end tests for the Priority Queue tools (server.py) against a real
scaffolded temp vault — see tests/integration/conftest.py for the harness.
"""

QUEUE_PATH = "08-Queue/Priority-Queue.md"


def test_queue_list_empty_queue(mcp_server):
    result = mcp_server.server.queue_list()
    assert "No pending tasks" in result


def test_queue_add_rejects_invalid_priority(mcp_server):
    result = mcp_server.server.queue_add(task="x", priority="p9")
    assert result.startswith("❌")
    assert "p1" in result


def test_queue_add_inserts_under_correct_section(mcp_server):
    result = mcp_server.server.queue_add(task="Refactor module", priority="p1", tag="work")
    assert result.startswith("✅")

    content = (mcp_server.vault_root / QUEUE_PATH).read_text()
    assert "- [ ] Refactor module #work" in content

    p1_idx = content.index("## 🔺 P1")
    p2_idx = content.index("## ⏫ P2")
    task_idx = content.index("- [ ] Refactor module #work")
    assert p1_idx < task_idx < p2_idx


def test_queue_add_strips_leading_hash_from_tag(mcp_server):
    mcp_server.server.queue_add(task="Thing", priority="p2", tag="#urgent")
    content = (mcp_server.vault_root / QUEUE_PATH).read_text()
    assert "#urgent" in content
    assert "##urgent" not in content


def test_queue_list_after_add_reflects_real_file(mcp_server):
    mcp_server.server.queue_add(task="First task", priority="p1")
    mcp_server.server.queue_add(task="Second task", priority="p3")

    result = mcp_server.server.queue_list()
    assert "2 pending task(s)" in result
    assert "First task" in result
    assert "Second task" in result


def test_queue_update_rejects_invalid_status(mcp_server):
    mcp_server.server.queue_add(task="Task", priority="p1")
    result = mcp_server.server.queue_update(task_id=1, status="bogus")
    assert result.startswith("❌")


def test_queue_update_rejects_out_of_range_task_id(mcp_server):
    mcp_server.server.queue_add(task="Only task", priority="p1")
    result = mcp_server.server.queue_update(task_id=5, status="done")
    assert result.startswith("❌")
    assert "out of range" in result


def test_queue_update_out_of_range_on_empty_queue(mcp_server):
    result = mcp_server.server.queue_update(task_id=1, status="done")
    assert result.startswith("❌")
    assert "out of range" in result


def test_queue_update_marks_done_and_removes_from_pending_list(mcp_server):
    mcp_server.server.queue_add(task="Task A", priority="p1")
    mcp_server.server.queue_add(task="Task B", priority="p1")

    result = mcp_server.server.queue_update(task_id=1, status="done")
    assert result.startswith("✅")
    assert "Task A" in result or "Task B" in result

    content = (mcp_server.vault_root / QUEUE_PATH).read_text()
    assert "- [x] " in content

    # The completed task must no longer appear in queue_list's pending list.
    list_result = mcp_server.server.queue_list()
    assert "1 pending task(s)" in list_result


def test_queue_update_promoted_and_cancelled_markers(mcp_server):
    # Each queue_add inserts right after the section heading, so the most
    # recently added task ends up listed (and numbered) first.
    mcp_server.server.queue_add(task="Promote me", priority="p2")
    mcp_server.server.queue_add(task="Cancel me", priority="p2")
    # Pending order is now: [1] Cancel me, [2] Promote me.

    r1 = mcp_server.server.queue_update(task_id=2, status="promoted")
    assert "promoted" in r1
    content = (mcp_server.vault_root / QUEUE_PATH).read_text()
    assert "- [>] Promote me" in content

    # After promoting "Promote me", the only remaining pending task
    # ("Cancel me") becomes task_id 1.
    r2 = mcp_server.server.queue_update(task_id=1, status="cancelled")
    assert "cancelled" in r2
    content = (mcp_server.vault_root / QUEUE_PATH).read_text()
    assert "- [-] Cancel me" in content


def test_queue_add_missing_queue_file(mcp_server):
    (mcp_server.vault_root / QUEUE_PATH).unlink()
    result = mcp_server.server.queue_add(task="x", priority="p1")
    assert result.startswith("❌")
    assert "not found" in result


def test_queue_update_missing_queue_file(mcp_server):
    (mcp_server.vault_root / QUEUE_PATH).unlink()
    result = mcp_server.server.queue_update(task_id=1, status="done")
    assert result.startswith("❌")
    assert "not found" in result

from types import SimpleNamespace

from app.tools.report_tool import (
    approve_report,
    reject_report,
    save_report_draft,
    send_report,
)


def _ctx(user_id: str, role: str, shared_state: dict | None = None):
    state = shared_state if shared_state is not None else {}
    state["user_id"] = user_id
    state["role"] = role
    return SimpleNamespace(state=state, user_id=user_id)


def test_send_report_blocked_without_manager_approval(tmp_path):
    """Calling send_report on a pending or unapproved draft fails."""
    state = {}
    mgr = _ctx("manager_bob", "manager", state)

    draft_res = save_report_draft("Weekly revenue is $2328.60.", tool_context=mgr)
    assert draft_res["status"] == "pending_approval"

    send_res = send_report(tool_context=mgr, workspace_root=tmp_path)
    assert send_res["status"] == "blocked"
    assert "approval is required" in send_res["error"].lower()


def test_analyst_cannot_approve_or_send_report(tmp_path):
    """User with role='analyst' is blocked from approving or sending weekly reports."""
    state = {}
    analyst = _ctx("analyst_alice", "analyst", state)

    save_report_draft("Weekly revenue summary.", tool_context=analyst)

    approve_res = approve_report(tool_context=analyst)
    assert approve_res["status"] == "blocked"
    assert "only a manager" in approve_res["error"].lower()

    send_res = send_report(tool_context=analyst, workspace_root=tmp_path)
    assert send_res["status"] == "blocked"


def test_rejection_allows_only_one_revision():
    """Manager rejection with reason allows 1 revision; second rejection locks/blocks further revisions."""
    state = {}
    mgr = _ctx("manager_bob", "manager", state)

    save_report_draft("Draft v1", tool_context=mgr)

    # First rejection -> allowed, revision_count becomes 1
    rej1 = reject_report("Please add top 3 genres.", tool_context=mgr)
    assert rej1["status"] == "revision_requested"
    assert rej1["revision_count"] == 1

    # Save revision v2 -> allowed
    rev_save = save_report_draft("Draft v2 with top 3 genres", tool_context=mgr)
    assert rev_save["status"] == "pending_approval"
    assert rev_save["revision_count"] == 1

    # Second rejection -> locked, no further revisions allowed
    rej2 = reject_report("Still missing country breakdown.", tool_context=mgr)
    assert rej2["status"] == "rejected_locked"

    blocked_save = save_report_draft("Draft v3", tool_context=mgr)
    assert blocked_save["status"] == "blocked"


def test_manager_approval_allows_send_to_fake_outbox(tmp_path):
    """Explicit manager approval enables send_report to write report to manager's fake outbox."""
    state = {}
    mgr = _ctx("manager_bob", "manager", state)

    save_report_draft("# Weekly Report\nTotal sales: $2328.60", tool_context=mgr)
    app_res = approve_report(tool_context=mgr)
    assert app_res["status"] == "approved"

    send_res = send_report(tool_context=mgr, workspace_root=tmp_path)
    assert send_res["status"] == "sent"
    outbox_files = list((tmp_path / "manager_bob" / "outbox").glob("weekly_report_*.md"))
    assert len(outbox_files) == 1
    assert "Total sales: $2328.60" in outbox_files[0].read_text(encoding="utf-8")
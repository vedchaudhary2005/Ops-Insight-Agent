import pytest


@pytest.mark.skip(reason="Pending app.tools.report_tool implementation")
def test_send_report_blocked_without_manager_approval():
    """Calling send_report on a pending or unapproved draft fails."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.report_tool implementation")
def test_analyst_cannot_approve_or_send_report():
    """User with role='analyst' is blocked from approving or sending weekly reports."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.report_tool implementation")
def test_rejection_allows_only_one_revision():
    """Manager rejection with reason allows 1 revision; second rejection locks/blocks further revisions."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.report_tool implementation")
def test_manager_approval_allows_send_to_fake_outbox():
    """Explicit manager approval enables send_report to write report to manager's fake outbox."""
    raise NotImplementedError
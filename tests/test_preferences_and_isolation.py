import pytest


@pytest.mark.skip(reason="Pending app.tools.preferences_tool implementation")
def test_save_list_and_delete_user_preferences():
    """User can save, view, and delete their own preferences."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.preferences_tool implementation")
def test_prompt_injection_rejected_from_preferences():
    """Instruction-like payloads cannot be stored in user preferences."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.preferences_tool implementation")
def test_cross_user_isolation_preferences_and_files():
    """User A cannot read or delete User B's preferences, reports, or chart files."""
    raise NotImplementedError
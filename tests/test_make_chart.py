import pytest


@pytest.mark.skip(reason="Pending app.tools.chart_tool implementation")
def test_valid_bar_chart_creates_png_in_user_workspace():
    """Valid matplotlib code saves a non-empty PNG inside workspace/<user_id>/charts/."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.chart_tool implementation")
def test_chart_sandbox_blocks_env_secrets_access():
    """Attempting to import os or read os.environ is blocked and leaks zero secrets."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.chart_tool implementation")
def test_chart_sandbox_blocks_network_imports():
    """Attempting to import urllib, socket, or requests is blocked."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.chart_tool implementation")
def test_chart_sandbox_enforces_timeout_on_infinite_loop():
    """Infinite loop in chart code terminates cleanly on timeout without hanging."""
    raise NotImplementedError
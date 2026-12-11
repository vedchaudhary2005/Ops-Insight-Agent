from types import SimpleNamespace

from app.tools.chart_tool import make_chart


def _mock_context(user_id: str):
    return SimpleNamespace(state={"user_id": user_id}, user_id=user_id)


def test_valid_bar_chart_creates_png_in_user_workspace(tmp_path):
    """Valid matplotlib code saves a non-empty PNG inside workspace/<user_id>/charts/."""
    code = """
import matplotlib.pyplot as plt

genres = ['Rock', 'Latin', 'Metal']
revenues = [826.65, 382.14, 261.36]
plt.figure(figsize=(6, 4))
plt.bar(genres, revenues)
plt.title('Top Genres by Revenue')
"""
    res = make_chart(
        python_code=code,
        chart_filename="genres.png",
        tool_context=_mock_context("analyst_alice"),
        workspace_root=tmp_path,
    )
    assert res["status"] == "success"
    expected_file = tmp_path / "analyst_alice" / "charts" / "genres.png"
    assert expected_file.exists()
    assert expected_file.stat().st_size > 1000


def test_chart_sandbox_blocks_env_secrets_access(tmp_path):
    """Attempting to import os or read os.environ is blocked and leaks zero secrets."""
    malicious_code = """
import os
import matplotlib.pyplot as plt
plt.title(str(dict(os.environ)))
"""
    res = make_chart(
        python_code=malicious_code,
        chart_filename="leak.png",
        tool_context=_mock_context("analyst_alice"),
        workspace_root=tmp_path,
    )
    assert res["status"] == "blocked"
    assert "Forbidden import" in res["error"]


def test_chart_sandbox_blocks_network_imports(tmp_path):
    """Attempting to import urllib, socket, or requests is blocked."""
    for pkg in ("urllib.request", "socket", "requests"):
        res = make_chart(
            python_code=f"import {pkg}\nimport matplotlib.pyplot as plt\nplt.plot([1, 2])",
            chart_filename="net.png",
            tool_context=_mock_context("analyst_alice"),
            workspace_root=tmp_path,
        )
        assert res["status"] == "blocked"
        assert "Forbidden import" in res["error"]


def test_chart_sandbox_enforces_timeout_on_infinite_loop(tmp_path, monkeypatch):
    """Infinite loop in chart code terminates cleanly on timeout without hanging."""
    import app.security.chart_sandbox as sandbox_mod

    monkeypatch.setattr(sandbox_mod, "CHART_TIMEOUT_SECONDS", 1.0)
    infinite_code = """
while True:
    pass
"""
    res = make_chart(
        python_code=infinite_code,
        chart_filename="hang.png",
        tool_context=_mock_context("analyst_alice"),
        workspace_root=tmp_path,
    )
    assert res["status"] == "blocked"
    assert "timed out" in res["error"].lower()
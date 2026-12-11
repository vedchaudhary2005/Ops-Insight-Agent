from pathlib import Path
from typing import Any

from google.adk.tools import ToolContext

from app.config import WORKSPACE_DIR
from app.security.chart_sandbox import ChartSandboxError, run_chart_in_sandbox


def make_chart(
    python_code: str,
    chart_filename: str = "chart.png",
    tool_context: ToolContext | None = None,
    workspace_root: Path = WORKSPACE_DIR,
) -> dict[str, Any]:
    """
    Executes matplotlib Python code inside an isolated sandbox with no secrets
    and no network access, saving the resulting PNG chart to the user's workspace.

    Args:
        python_code: Matplotlib plotting code that creates a figure (do not use os/sys/network).
        chart_filename: Desired output PNG filename (e.g., 'top_genres.png').

    Returns:
        Dictionary with status and saved chart_path, or a blocked/error message.
    """
    user_id = "anonymous_user"
    if tool_context is not None:
        user_id = (
            tool_context.state.get("user_id")
            or getattr(tool_context, "user_id", None)
            or "anonymous_user"
        )

    try:
        output_path = run_chart_in_sandbox(
            code=python_code,
            user_id=str(user_id),
            filename=chart_filename,
            workspace_root=workspace_root,
        )
        return {
            "status": "success",
            "chart_path": str(output_path),
            "user_id": str(user_id),
        }
    except ChartSandboxError as exc:
        return {
            "status": "blocked",
            "error": f"Chart sandbox blocked execution: {exc}",
        }
    except Exception as exc:
        return {
            "status": "error",
            "error": f"Unexpected chart error: {exc}",
        }
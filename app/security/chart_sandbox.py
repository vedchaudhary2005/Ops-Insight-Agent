import ast
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from app.config import CHART_TIMEOUT_SECONDS, WORKSPACE_DIR


class ChartSandboxError(ValueError):
    """Raised when chart code violates sandbox AST or runtime restrictions."""


ALLOWED_IMPORTS = {
    "matplotlib",
    "matplotlib.pyplot",
    "matplotlib.ticker",
    "math",
    "json",
    "statistics",
    "datetime",
}

FORBIDDEN_CALLS = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "input",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
}


def validate_chart_code(code: str) -> None:
    """Validates chart Python code via AST to block secret, filesystem, and network access."""
    if not code or not code.strip():
        raise ChartSandboxError("Chart code cannot be empty.")

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ChartSandboxError(f"Invalid Python syntax in chart code: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if alias.name not in ALLOWED_IMPORTS and root_pkg not in {"matplotlib", "math", "json", "statistics", "datetime"}:
                    raise ChartSandboxError(f"Forbidden import: '{alias.name}'")

        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            root_pkg = module.split(".")[0]
            if module not in ALLOWED_IMPORTS and root_pkg not in {"matplotlib", "math", "json", "statistics", "datetime"}:
                raise ChartSandboxError(f"Forbidden import from: '{module}'")

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                raise ChartSandboxError(f"Forbidden built-in call: '{node.func.id}'")
            if isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_CALLS:
                raise ChartSandboxError(f"Forbidden attribute call: '{node.func.attr}'")

        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise ChartSandboxError(f"Forbidden dunder attribute access: '{node.attr}'")


def sanitize_user_id(user_id: str) -> str:
    """Prevents path traversal in user workspace paths."""
    cleaned = "".join(ch for ch in user_id if ch.isalnum() or ch in ("_", "-"))
    if not cleaned:
        raise ChartSandboxError("Invalid user_id for chart workspace.")
    return cleaned


def run_chart_in_sandbox(
    code: str,
    user_id: str,
    filename: str = "chart.png",
    workspace_root: Path = WORKSPACE_DIR,
) -> Path:
    """
    Validates and executes matplotlib Python code in an isolated subprocess with
    stripped environment variables, disabled sockets, and a strict timeout.
    """
    validate_chart_code(code)
    safe_user = sanitize_user_id(user_id)

    safe_name = Path(filename).name
    if not safe_name.endswith(".png"):
        safe_name = f"{safe_name}.png"

    user_charts_dir = workspace_root / safe_user / "charts"
    user_charts_dir.mkdir(parents=True, exist_ok=True)
    final_output_path = user_charts_dir / safe_name

    # Minimal environment: NO API keys, NO database paths, NO user secrets
    minimal_env = {
        "MPLBACKEND": "Agg",
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),  # Needed on Windows for Python startup
    }

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        temp_chart_file = tmp_path / "output.png"
        runner_script = tmp_path / "render_chart.py"

        # Runtime hardening: disable network sockets and lock output path
        wrapped_code = (
            "import socket\n"
            "def _blocked_socket(*args, **kwargs):\n"
            "    raise RuntimeError('Network access is disabled in chart sandbox')\n"
            "socket.socket = _blocked_socket\n"
            "import matplotlib\n"
            "matplotlib.use('Agg')\n"
            "import matplotlib.pyplot as plt\n"
            f"OUTPUT_PATH = {repr(str(temp_chart_file))}\n\n"
            f"{code}\n\n"
            "if plt.get_fignums():\n"
            "    plt.savefig(OUTPUT_PATH, bbox_inches='tight', dpi=150)\n"
            "    plt.close('all')\n"
        )
        runner_script.write_text(wrapped_code, encoding="utf-8")

        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(runner_script)],
                cwd=tmp_dir,
                env=minimal_env,
                capture_output=True,
                text=True,
                timeout=CHART_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise ChartSandboxError(
                f"Chart execution timed out after {CHART_TIMEOUT_SECONDS}s."
            ) from exc

        if proc.returncode != 0:
            stderr_clean = (proc.stderr or "").strip().splitlines()
            last_line = stderr_clean[-1] if stderr_clean else "Unknown execution error"
            raise ChartSandboxError(f"Chart execution failed: {last_line}")

        if not temp_chart_file.exists() or temp_chart_file.stat().st_size == 0:
            raise ChartSandboxError("Chart script completed but produced no PNG image.")

        final_output_path.write_bytes(temp_chart_file.read_bytes())

    return final_output_path
import json
import time
from datetime import datetime, timezone
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

from app.config import BASE_DIR, DEFAULT_MODEL

LOGS_DIR = BASE_DIR / "logs"
TRACE_LOG_FILE = LOGS_DIR / "traces.jsonl"

MODEL_PRICING_PER_1M = {
    "gemini-2.5-flash": {"input": 0.15, "output": 0.60},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.00},
    "groq/openai/gpt-oss-120b": {"input": 0.15, "output": 0.60},
    "groq/qwen/qwen3.8-27b": {"input": 0.20, "output": 0.60},
}


def estimate_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    pricing = MODEL_PRICING_PER_1M.get(model_name, {"input": 0.15, "output": 0.60})
    cost = (input_tokens / 1_000_000) * pricing["input"] + (
        output_tokens / 1_000_000
    ) * pricing["output"]
    return round(cost, 6)


def _ensure_trace(state: dict[str, Any]) -> dict[str, Any]:
    trace = state.get("_current_trace")
    if not isinstance(trace, dict):
        trace = {
            "trace_id": f"tr_{int(time.time() * 1000)}",
            "user_id": state.get("user_id", "unknown"),
            "role": state.get("role", "analyst"),
            "model": str(state.get("user:model") or DEFAULT_MODEL),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "start_perf": time.perf_counter(),
            "agent_steps": [],
            "tool_calls": [],
            "input_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }
        state["_current_trace"] = trace
    return trace


def _snapshot_trace(trace: dict[str, Any]) -> dict[str, Any]:
    snap = {k: v for k, v in trace.items() if k != "start_perf"}
    snap["duration_ms"] = round(
        (time.perf_counter() - trace.get("start_perf", time.perf_counter())) * 1000, 2
    )
    return snap


def on_before_agent(callback_context: CallbackContext) -> Any:
    trace = _ensure_trace(callback_context.state)
    trace["agent_steps"].append(
        {
            "event": "agent_start",
            "agent": callback_context.agent_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    callback_context.state["last_trace"] = _snapshot_trace(trace)
    return None


def on_after_model(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Any:
    trace = _ensure_trace(callback_context.state)
    usage = getattr(llm_response, "usage_metadata", None)
    in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
    out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)

    model_name = str(callback_context.state.get("user:model") or DEFAULT_MODEL)
    trace["input_tokens"] += in_tok
    trace["output_tokens"] += out_tok
    trace["estimated_cost_usd"] = round(
        trace["estimated_cost_usd"] + estimate_cost_usd(model_name, in_tok, out_tok),
        6,
    )
    callback_context.state["last_trace"] = _snapshot_trace(trace)
    return None


def on_before_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
) -> Any:
    trace = _ensure_trace(tool_context.state)
    trace["tool_calls"].append(
        {
            "tool": tool.name,
            "args_keys": list(args.keys()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    tool_context.state["last_trace"] = _snapshot_trace(trace)
    return None


def on_after_tool(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> Any:
    trace = _ensure_trace(tool_context.state)
    if trace["tool_calls"]:
        status = tool_response.get("status", "ok") if isinstance(tool_response, dict) else "ok"
        trace["tool_calls"][-1]["status"] = status
    tool_context.state["last_trace"] = _snapshot_trace(trace)
    return None


def on_after_root_agent(callback_context: CallbackContext) -> Any:
    trace = _ensure_trace(callback_context.state)
    snap = _snapshot_trace(trace)
    snap["finished_at"] = datetime.now(timezone.utc).isoformat()

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with TRACE_LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(snap) + "\n")

    callback_context.state["last_trace"] = snap
    callback_context.state["_current_trace"] = None
    return None
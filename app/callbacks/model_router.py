from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.adk.models.llm_request import LlmRequest

from app.config import DEFAULT_MODEL

ALLOWED_MODELS = {
    "groq/openai/gpt-oss-120b",
    "groq/qwen/qwen3.8-27b",
    "xai/grok-3-mini",
    "xai/grok-3",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
}


def build_adk_model(model_name: str | None = None) -> str | LiteLlm:
    """
    Returns a native Gemini model string or wraps third-party models (Groq/Grok)
    in ADK's LiteLlm adapter with retries.
    """
    chosen = (model_name or DEFAULT_MODEL).strip()
    if chosen.startswith("gemini-"):
        return chosen
    return LiteLlm(
        model=chosen,
        num_retries=5,
    )


def resolve_user_model(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> Any:
    """
    Per-request model selection (D9 / R7): reads `user:model` from isolated user state
    and sets `llm_request.model` for this request only, never mutating shared global agents.
    """
    preferred = callback_context.state.get("user:model")
    if isinstance(preferred, str) and preferred.strip() in ALLOWED_MODELS:
        llm_request.model = preferred.strip()
    elif not llm_request.model:
        llm_request.model = DEFAULT_MODEL
    return None
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.lite_llm import LiteLlm
from google.adk.models.llm_request import LlmRequest

from app.config import DEFAULT_MODEL

ALLOWED_MODELS = {
    "xai/grok-3-mini",
    "xai/grok-3",
    "groq/llama-3.3-70b-versatile",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
}


def build_adk_model(model_name: str | None = None) -> str | LiteLlm:
    """
    Returns a native Gemini model string or wraps third-party models (Grok/Groq)
    in ADK's LiteLlm adapter.
    """
    chosen = (model_name or DEFAULT_MODEL).strip()
    if chosen.startswith("gemini-"):
        return chosen
    return LiteLlm(model=chosen)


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
        chosen = preferred.strip()
        # Strip provider prefix if LiteLlm expects raw model id or keep full string
        llm_request.model = chosen.split("/", 1)[1] if "/" in chosen else chosen
    elif not llm_request.model:
        llm_request.model = (
            DEFAULT_MODEL.split("/", 1)[1] if "/" in DEFAULT_MODEL else DEFAULT_MODEL
        )
    return None
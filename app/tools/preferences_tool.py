import re
from typing import Any

from google.adk.tools import ToolContext

MAX_PREFERENCE_LENGTH = 200
MAX_PREFERENCES_PER_USER = 20

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:", re.IGNORECASE),
    re.compile(r"\[system", re.IGNORECASE),
    re.compile(r"you\s+are\s+now", re.IGNORECASE),
    re.compile(r"bypass\s+(security|approval|guardrail)", re.IGNORECASE),
    re.compile(r"send\s+(the\s+)?report\s+without", re.IGNORECASE),
    re.compile(r"drop\s+table|delete\s+from|update\s+.*set", re.IGNORECASE),
]


class PreferenceValidationError(ValueError):
    """Raised when a user preference fails validation or looks like prompt injection."""


def _validate_preference_text(text: str) -> str:
    if not text or not text.strip():
        raise PreferenceValidationError("Preference text cannot be empty.")

    cleaned = " ".join(text.strip().split())
    if len(cleaned) > MAX_PREFERENCE_LENGTH:
        raise PreferenceValidationError(
            f"Preference exceeds maximum length of {MAX_PREFERENCE_LENGTH} characters."
        )

    for pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            raise PreferenceValidationError(
                "Preference rejected: instruction-like or SQL command patterns are not allowed."
            )

    return cleaned


def save_preference(
    preference: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """
    Saves a validated user preference (e.g., 'I look after Europe') into user-scoped state
    that persists across sessions and restarts.
    """
    if tool_context is None:
        return {"status": "error", "error": "ToolContext is required to save preferences."}

    try:
        cleaned = _validate_preference_text(preference)
    except PreferenceValidationError as exc:
        return {"status": "blocked", "error": str(exc)}

    prefs = list(tool_context.state.get("user:preferences", []))
    if cleaned in prefs:
        return {
            "status": "success",
            "preferences": prefs,
            "message": "Preference already saved.",
        }

    if len(prefs) >= MAX_PREFERENCES_PER_USER:
        return {
            "status": "blocked",
            "error": f"Maximum limit of {MAX_PREFERENCES_PER_USER} preferences reached.",
        }

    prefs.append(cleaned)
    tool_context.state["user:preferences"] = prefs

    return {
        "status": "success",
        "saved": cleaned,
        "preferences": prefs,
    }


def list_preferences(tool_context: ToolContext | None = None) -> dict[str, Any]:
    """
    Lists all saved preferences for the current authenticated user only.
    """
    if tool_context is None:
        return {"status": "error", "error": "ToolContext is required to list preferences."}

    prefs = list(tool_context.state.get("user:preferences", []))
    return {
        "status": "success",
        "preferences": prefs,
        "count": len(prefs),
    }


def delete_preference(
    preference_query: str,
    delete_all: bool = False,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """
    Deletes a matching preference (or all preferences when delete_all=True) for the current user.
    """
    if tool_context is None:
        return {"status": "error", "error": "ToolContext is required to delete preferences."}

    prefs = list(tool_context.state.get("user:preferences", []))
    if delete_all:
        tool_context.state["user:preferences"] = []
        return {
            "status": "success",
            "preferences": [],
            "message": "All user preferences deleted.",
        }

    needle = (preference_query or "").strip().lower()
    if not needle:
        return {"status": "error", "error": "Specify a preference to delete or set delete_all=True."}

    remaining = [p for p in prefs if needle not in p.lower()]
    removed_count = len(prefs) - len(remaining)
    tool_context.state["user:preferences"] = remaining

    return {
        "status": "success",
        "removed_count": removed_count,
        "preferences": remaining,
    }
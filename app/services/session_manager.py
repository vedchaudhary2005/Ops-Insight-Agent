from typing import Any

from google.adk.sessions import DatabaseSessionService

from app.config import DATA_DIR, SESSIONS_DB_PATH

APP_NAME = "ops_insight_agent"

# Demo user directory mapping user_id -> authorized role (D5 / R7)
USER_DIRECTORY: dict[str, str] = {
    "analyst_alice": "analyst",
    "analyst_bob": "analyst",
    "analyst_europe": "analyst",
    "analyst_1": "analyst",
    "analyst_2": "analyst",
    "manager_bob": "manager",
    "manager_lead": "manager",
    "manager_1": "manager",
}


def get_session_service() -> DatabaseSessionService:
    """Returns a persistent SQLite-backed ADK DatabaseSessionService (R6)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite+aiosqlite:///{SESSIONS_DB_PATH.resolve().as_posix()}"
    return DatabaseSessionService(db_url=db_url)


def resolve_authorized_role(user_id: str, requested_role: str | None = None) -> str:
    """
    Server-side role lookup so a user cannot self-escalate from analyst to manager (Invariant 2 & 3).
    """
    registered_role = USER_DIRECTORY.get(user_id)
    if registered_role is not None:
        return registered_role
    # Unknown demo users default strictly to 'analyst' (least privilege)
    if requested_role == "manager":
        raise PermissionError(f"User '{user_id}' is not authorized for role 'manager'.")
    return "analyst"


async def get_or_create_user_session(
    session_service: DatabaseSessionService,
    user_id: str,
    session_id: str,
    requested_role: str | None = None,
) -> Any:
    """
    Retrieves an existing session strictly scoped to `user_id`, or creates a new one
    with verified `user_id` and server-enforced `role`.
    """
    role = resolve_authorized_role(user_id, requested_role=requested_role)

    existing = await session_service.get_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
    )
    if existing is not None:
        # Ensure user_id and role invariants remain intact in state
        if existing.state.get("user_id") != user_id or existing.state.get("role") != role:
            raise PermissionError("Session ownership mismatch detected.")
        return existing

    initial_state = {
        "user_id": user_id,
        "role": role,
    }
    return await session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
        state=initial_state,
    )
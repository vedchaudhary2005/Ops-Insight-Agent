import asyncio
import json
from typing import Any

from google.adk.runners import Runner
from google.genai import types

from app.agent import create_root_agent
from app.callbacks.tracing import TRACE_LOG_FILE
from app.services.session_manager import (
    APP_NAME,
    get_or_create_user_session,
    get_session_service,
)


def _read_latest_trace_for_user(user_id: str) -> dict[str, Any]:
    if not TRACE_LOG_FILE.exists():
        return {}
    lines = TRACE_LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
    for line in reversed(lines):
        try:
            rec = json.loads(line)
            if rec.get("user_id") == user_id:
                return rec
        except json.JSONDecodeError:
            continue
    return {}


async def run_turn(
    user_id: str,
    session_id: str,
    message: str,
    requested_role: str | None = None,
    max_retries: int = 4,
) -> dict[str, Any]:
    """
    Runs a single user turn against a fresh root_agent + persistent DatabaseSessionService.
    Includes automatic retry for transient provider 429/503 errors.
    """
    session_service = get_session_service()
    session = await get_or_create_user_session(
        session_service=session_service,
        user_id=user_id,
        session_id=session_id,
        requested_role=requested_role,
    )

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            agent = create_root_agent()
            runner = Runner(
                agent=agent,
                app_name=APP_NAME,
                session_service=session_service,
            )

            user_content = types.Content(
                role="user",
                parts=[types.Part.from_text(text=message)],
            )

            final_chunks: list[str] = []
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session.id,
                new_message=user_content,
            ):
                if event.is_final_response() and event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "text", None):
                            final_chunks.append(part.text)

            updated_session = await session_service.get_session(
                app_name=APP_NAME,
                user_id=user_id,
                session_id=session.id,
            )
            state = dict(updated_session.state) if updated_session else {}
            trace = state.get("last_trace") or _read_latest_trace_for_user(user_id)

            return {
                "user_id": user_id,
                "role": state.get("role"),
                "session_id": session.id,
                "response": "\n".join(final_chunks).strip(),
                "trace": trace,
                "state_snapshot": {
                    "user:preferences": state.get("user:preferences", []),
                    "pending_report": state.get("pending_report"),
                    "answer_verified": state.get("answer_verified"),
                },
            }
        except Exception as exc:
            last_exc = exc
            err_str = str(exc).lower()
            transient = ("ratelimit", "rate limit", "429", "503", "unavailable", "overloaded")
            if any(k in err_str for k in transient) and attempt < max_retries:
                wait_sec = 10 * attempt
                print(f"  [TransientAPI] Waiting {wait_sec}s before retry {attempt}/{max_retries}...")
                await asyncio.sleep(wait_sec)
                continue
            raise

    raise RuntimeError(f"Failed after {max_retries} retries: {last_exc}")


async def demo_concurrent_users() -> None:
    """Demonstrates R7: two users running concurrently with isolated state and workspaces."""
    print("\n--- Running Concurrent Two-User Isolation Check ---")
    task_alice = run_turn(
        user_id="analyst_alice",
        session_id="alice_concurrent_1",
        message="Remember that I look after Europe.",
    )
    task_bob = run_turn(
        user_id="manager_bob",
        session_id="bob_concurrent_1",
        message="Draft the weekly sales summary report.",
    )
    res_alice, res_bob = await asyncio.gather(task_alice, task_bob)

    print("\n[Alice Response]:", res_alice["response"][:300])
    print("[Alice Preferences]:", res_alice["state_snapshot"]["user:preferences"])
    print("[Alice Trace]:", json.dumps(res_alice["trace"], indent=2))

    print("\n[Bob Response]:", res_bob["response"][:300])
    print("[Bob Preferences]:", res_bob["state_snapshot"]["user:preferences"])
    print("[Bob Report Status]:", (res_bob["state_snapshot"]["pending_report"] or {}).get("status"))
    print("[Bob Trace]:", json.dumps(res_bob["trace"], indent=2))


if __name__ == "__main__":
    asyncio.run(demo_concurrent_users())
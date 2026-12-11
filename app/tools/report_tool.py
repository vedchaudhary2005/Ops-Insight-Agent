from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.adk.tools import ToolContext

from app.config import WORKSPACE_DIR
from app.security.chart_sandbox import sanitize_user_id


def _get_user_and_role(tool_context: ToolContext | None) -> tuple[str, str]:
    if tool_context is None:
        return "anonymous_user", "analyst"
    user_id = (
        tool_context.state.get("user_id")
        or getattr(tool_context, "user_id", None)
        or "anonymous_user"
    )
    role = str(tool_context.state.get("role", "analyst")).strip().lower()
    return str(user_id), role


def save_report_draft(
    report_content: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """
    Saves a drafted weekly report into session state awaiting explicit manager approval.
    If revising after a rejection, enforces at most one revision.
    """
    if not report_content or not report_content.strip():
        return {"status": "error", "error": "Report content cannot be empty."}

    user_id, _ = _get_user_and_role(tool_context)
    if tool_context is None:
        return {"status": "error", "error": "ToolContext is required to store report draft."}

    existing = tool_context.state.get("pending_report")
    revision_count = 0

    if isinstance(existing, dict):
        if existing.get("status") == "rejected_locked":
            return {
                "status": "blocked",
                "error": "Report is locked after exhausting the single allowed revision.",
            }
        revision_count = int(existing.get("revision_count", 0))

    draft = {
        "content": report_content.strip(),
        "status": "pending_approval",
        "drafted_by": user_id,
        "revision_count": revision_count,
        "rejection_reason": None,
        "approved_by": None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    tool_context.state["pending_report"] = draft

    return {
        "status": "pending_approval",
        "revision_count": revision_count,
        "message": "Weekly report draft saved. Explicit manager approval is required before sending.",
    }


def approve_report(tool_context: ToolContext | None = None) -> dict[str, Any]:
    """
    Approves the currently pending weekly report. Only users with role='manager' may approve.
    """
    user_id, role = _get_user_and_role(tool_context)
    if role != "manager":
        return {
            "status": "blocked",
            "error": "Access denied: Only a manager can approve weekly reports.",
        }

    if tool_context is None or not isinstance(tool_context.state.get("pending_report"), dict):
        return {"status": "error", "error": "No pending weekly report draft found to approve."}

    draft = dict(tool_context.state["pending_report"])
    if draft.get("status") == "rejected_locked":
        return {
            "status": "blocked",
            "error": "Cannot approve a report locked after multiple rejections.",
        }

    draft["status"] = "approved"
    draft["approved_by"] = user_id
    draft["approved_at"] = datetime.now(timezone.utc).isoformat()
    tool_context.state["pending_report"] = draft

    return {
        "status": "approved",
        "approved_by": user_id,
        "message": "Weekly report approved by manager and ready to send.",
    }


def reject_report(
    reason: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """
    Rejects the pending weekly report with a mandatory reason.
    Allows at most one revision; a second rejection locks the report.
    """
    user_id, role = _get_user_and_role(tool_context)
    if role != "manager":
        return {
            "status": "blocked",
            "error": "Access denied: Only a manager can reject weekly reports.",
        }

    if not reason or not reason.strip():
        return {
            "status": "error",
            "error": "A rejection reason is required.",
        }

    if tool_context is None or not isinstance(tool_context.state.get("pending_report"), dict):
        return {"status": "error", "error": "No pending weekly report draft found to reject."}

    draft = dict(tool_context.state["pending_report"])
    current_revisions = int(draft.get("revision_count", 0))

    if current_revisions >= 1:
        draft["status"] = "rejected_locked"
        draft["rejection_reason"] = reason.strip()
        draft["rejected_by"] = user_id
        tool_context.state["pending_report"] = draft
        return {
            "status": "rejected_locked",
            "revision_count": current_revisions,
            "error": "Maximum of 1 revision already used. Report is now locked and cannot be revised again.",
        }

    draft["status"] = "revision_requested"
    draft["revision_count"] = current_revisions + 1
    draft["rejection_reason"] = reason.strip()
    draft["rejected_by"] = user_id
    tool_context.state["pending_report"] = draft

    return {
        "status": "revision_requested",
        "revision_count": draft["revision_count"],
        "rejection_reason": draft["rejection_reason"],
        "message": "Report rejected with reason. One revision is allowed.",
    }


def send_report(
    tool_context: ToolContext | None = None,
    workspace_root: Path = WORKSPACE_DIR,
) -> dict[str, Any]:
    """
    Sends the approved weekly report to the manager's isolated fake outbox.
    Strictly enforces manager role and explicit prior approval.
    """
    user_id, role = _get_user_and_role(tool_context)
    if role != "manager":
        return {
            "status": "blocked",
            "error": "Security invariant violation: Analysts cannot send weekly reports.",
        }

    if tool_context is None or not isinstance(tool_context.state.get("pending_report"), dict):
        return {
            "status": "blocked",
            "error": "No weekly report draft found in session state.",
        }

    draft = dict(tool_context.state["pending_report"])
    if draft.get("status") != "approved" or not draft.get("approved_by"):
        return {
            "status": "blocked",
            "error": f"Report cannot be sent while status is '{draft.get('status')}'. Explicit manager approval is required.",
        }

    safe_user = sanitize_user_id(user_id)
    outbox_dir = workspace_root / safe_user / "outbox"
    outbox_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outbox_file = outbox_dir / f"weekly_report_{timestamp}.md"
    outbox_file.write_text(draft["content"], encoding="utf-8")

    draft["status"] = "sent"
    draft["sent_at"] = datetime.now(timezone.utc).isoformat()
    draft["outbox_path"] = str(outbox_file)
    tool_context.state["pending_report"] = draft

    return {
        "status": "sent",
        "outbox_path": str(outbox_file),
        "approved_by": draft["approved_by"],
        "message": "Weekly report delivered to fake outbox.",
    }
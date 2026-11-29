"""Save one row per AI request to the ai_requests table (story #157).

Every request is logged, also failures: user, feature, time (created_at, set by the DB),
question, answer, status, error, model and response time in ms.
Identifiers are masked before saving. Logs are kept for at least 12 months (no delete job).
"""
import logging

from ai.masking import mask_identifiers

log = logging.getLogger("careflow.ai")


def log_ai_request(
    supabase,
    *,
    question: str,
    answer: str | None,
    status: str,
    response_ms: int,
    user_name: str | None = None,
    feature: str = "clinic_chat",
    model: str | None = None,
    error: str | None = None,
) -> dict | None:
    """Insert the log row and return it. Returns None (and does not raise) if saving fails,
    so a database problem never hides the answer from the user."""
    row = {
        "question": mask_identifiers(question),
        "answer": mask_identifiers(answer),
        "status": status,
        "response_ms": response_ms,
        "user_name": mask_identifiers(user_name) if user_name else "אורח",
        "feature": feature,
        "model": model,
        "error": mask_identifiers(error)[:500] if error else None,
    }
    if supabase is None:
        log.error("AI log row not saved: database is not configured")
        return None
    try:
        result = supabase.table("ai_requests").insert(row).execute()
        return result.data[0] if result.data else None
    except Exception as exc:  # the log must never break the chat
        log.error("Could not save AI log row: %s", exc)
        return None

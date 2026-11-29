"""Clinic AI assistant: answer a question and log every request.

POST /ai-requests -> mask identifiers -> ask Gemini (story #106) -> save a log row (story #157).
"""
import concurrent.futures
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai import client as ai_client
from ai.logger import log_ai_request
from ai.masking import mask_identifiers
from db import get_supabase

router = APIRouter(prefix="/ai-requests", tags=["AI assistant"])


class AIQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    user_name: str | None = Field(default=None, max_length=100)


UNSURE_MESSAGE = "לא בטוח, אעביר לנציג אנושי. אפשר ללחוץ על \"העבר לנציג\" או להתקשר למוקד *5555."
ERROR_MESSAGE = "מצטערים, העוזר אינו זמין כרגע. אפשר לנסות שוב בעוד רגע או להתקשר למוקד *5555."
TIMEOUT_MESSAGE = "העוזר לא ענה תוך 10 שניות. השאלה שלך נשארה בתיבה, אפשר לנסות שוב או להתקשר למוקד *5555."

AI_TIMEOUT_SECONDS = 10  # story #162: give up on the model after 10 seconds
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)


def get_answer(question: str) -> dict:
    """Ask the model. Never raises: a timeout or failure comes back as status 'timeout' / 'error'
    with a friendly Hebrew message, so the screen never crashes and every failure is logged."""
    model = ai_client.model_name()
    future = _executor.submit(ai_client.ask_model, question, timeout=AI_TIMEOUT_SECONDS)
    try:
        # total deadline for the whole call (connect + wait for the answer)
        text = future.result(timeout=AI_TIMEOUT_SECONDS)
    except (concurrent.futures.TimeoutError, ai_client.httpx.TimeoutException) as exc:
        future.cancel()
        error = f"No answer within {AI_TIMEOUT_SECONDS} seconds ({exc.__class__.__name__})"
        return {"answer": TIMEOUT_MESSAGE, "status": "timeout", "model": model, "error": error}
    except Exception as exc:
        return {"answer": ERROR_MESSAGE, "status": "error", "model": model, "error": str(exc) or exc.__class__.__name__}
    if ai_client.UNSURE_MARKER in text.upper():
        return {"answer": UNSURE_MESSAGE, "status": "unsure", "model": model, "error": None}
    return {"answer": text, "status": "ok", "model": model, "error": None}


@router.post("", status_code=201)
def create_ai_request(body: AIQuestion):
    """Answer the question and save one log row with the response time."""
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="השאלה לא יכולה להיות ריקה")
    try:
        supabase = get_supabase()
    except HTTPException:
        supabase = None  # no database in .env: still answer, the log step reports the problem

    masked_question = mask_identifiers(question)  # never send identifiers to the model
    start = time.perf_counter()
    result = get_answer(masked_question)
    response_ms = int((time.perf_counter() - start) * 1000)

    row = log_ai_request(
        supabase,
        question=masked_question,
        answer=result["answer"],
        status=result["status"],
        response_ms=response_ms,
        user_name=body.user_name,
        model=result["model"],
        error=result["error"],
    )
    return {
        "id": row["id"] if row else None,
        "question": masked_question,
        "answer": result["answer"],
        "status": result["status"],
        "response_ms": response_ms,
    }


@router.get("")
def list_ai_requests(limit: int = 10):
    """Return the latest log rows, newest first."""
    try:
        result = (
            get_supabase()
            .table("ai_requests")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"לא ניתן לטעון את היומן: {exc}")
    return result.data

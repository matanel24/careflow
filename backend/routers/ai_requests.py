"""Clinic AI assistant: answer a question and log every request.

POST /ai-requests -> mask identifiers -> get an answer -> save a log row (story #157).
"""
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai.logger import log_ai_request
from ai.masking import mask_identifiers
from db import get_supabase

router = APIRouter(prefix="/ai-requests", tags=["AI assistant"])


class AIQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    user_name: str | None = Field(default=None, max_length=100)


def get_answer(question: str) -> dict:
    """Placeholder until the real model is connected (story #106)."""
    return {"answer": None, "status": "ok", "model": None, "error": None}


@router.post("", status_code=201)
def create_ai_request(body: AIQuestion):
    """Answer the question and save one log row with the response time."""
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="השאלה לא יכולה להיות ריקה")
    supabase = get_supabase()  # 503 if .env is missing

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

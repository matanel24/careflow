"""Symptom checker for patients.

Story #133: red-flag symptoms get an emergency warning (101) BEFORE anything else,
and are never sent to the AI.
"""
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai.logger import log_ai_request
from ai.masking import mask_identifiers
from ai.red_flags import EMERGENCY_NUMBER, WARNING_MESSAGE, find_red_flags
from db import get_supabase

router = APIRouter(prefix="/ai/symptom-check", tags=["AI symptom checker"])

DISCLAIMER = "זו אינה אבחנה רפואית. במקרה של ספק או החמרה, פנו לרופא."
NO_RED_FLAG_MESSAGE = "לא זוהו סימני חירום. מומלץ לקבוע תור לרופא המשפחה."


class SymptomInput(BaseModel):
    symptoms: str = Field(min_length=1, max_length=1000)
    user_name: str | None = Field(default=None, max_length=100)


def _database():
    """The log must never block the answer: no database in .env -> still answer."""
    try:
        return get_supabase()
    except HTTPException:
        return None


@router.post("")
def check_symptoms(body: SymptomInput):
    symptoms = body.symptoms.strip()
    if not symptoms:
        raise HTTPException(status_code=422, detail="יש לתאר את התסמינים")
    masked = mask_identifiers(symptoms)
    start = time.perf_counter()

    flags = find_red_flags(symptoms)
    if flags:
        # Emergency first: no AI call and no booking suggestion.
        log_ai_request(
            _database(),
            question=masked,
            answer=WARNING_MESSAGE,
            status="ok",
            response_ms=int((time.perf_counter() - start) * 1000),
            user_name=body.user_name,
            feature="urgent_symptoms",
            model=None,
        )
        return {
            "red_flag": True,
            "matched": flags,
            "warning": WARNING_MESSAGE,
            "emergency_number": EMERGENCY_NUMBER,
            "specialty": None,
            "reason": None,
            "disclaimer": DISCLAIMER,
        }

    return {
        "red_flag": False,
        "matched": [],
        "warning": None,
        "emergency_number": EMERGENCY_NUMBER,
        "specialty": None,
        "reason": NO_RED_FLAG_MESSAGE,
        "disclaimer": DISCLAIMER,
    }

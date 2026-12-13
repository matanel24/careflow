"""Symptom checker for patients.

Story #133: red-flag symptoms get an emergency warning (101) BEFORE anything else,
and are never sent to the AI.
Story #9: other symptoms are masked and sent to the AI, which recommends one of the clinic's
specialties. The patient always sees a disclaimer that this is not a diagnosis.
"""
import concurrent.futures
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai import client as ai_client
from ai.logger import log_ai_request
from ai.masking import mask_identifiers
from ai.red_flags import EMERGENCY_NUMBER, WARNING_MESSAGE, find_red_flags
from ai.specialist import DEFAULT_REASON, DEFAULT_SPECIALTY, build_prompt, parse_recommendation
from db import get_supabase

router = APIRouter(prefix="/ai/symptom-check", tags=["AI symptom checker"])

DISCLAIMER = "זו אינה אבחנה רפואית. במקרה של ספק או החמרה, פנו לרופא."
FALLBACK_REASON = "העוזר לא זמין כרגע, ולכן ההמלצה היא רופא המשפחה. " + DEFAULT_REASON

AI_TIMEOUT_SECONDS = 10  # same deadline as the clinic chat (story #162)
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)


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
            "status": "red_flag",
        }

    recommendation, status, error = _recommend(masked)
    log_ai_request(
        _database(),
        question=masked,
        answer=f"{recommendation['specialty']}: {recommendation['reason']}",
        status=status,
        response_ms=int((time.perf_counter() - start) * 1000),
        user_name=body.user_name,
        feature="symptom_check",
        model=ai_client.model_name(),
        error=error,
    )
    return {
        "red_flag": False,
        "matched": [],
        "warning": None,
        "emergency_number": EMERGENCY_NUMBER,
        "specialty": recommendation["specialty"],
        "reason": recommendation["reason"],
        "disclaimer": DISCLAIMER,
        "status": status,
    }


def _recommend(masked_symptoms: str) -> tuple[dict, str, str | None]:
    """Ask the AI for a specialty. Never raises: on timeout or failure the patient is sent to
    family medicine, and the failure is logged (status 'timeout' / 'error')."""
    future = _executor.submit(
        ai_client.ask_model,
        masked_symptoms,
        timeout=AI_TIMEOUT_SECONDS,
        system_prompt=build_prompt(),
        json_output=True,
    )
    fallback = {"specialty": DEFAULT_SPECIALTY, "reason": FALLBACK_REASON}
    try:
        text = future.result(timeout=AI_TIMEOUT_SECONDS)
    except (concurrent.futures.TimeoutError, ai_client.httpx.TimeoutException) as exc:
        future.cancel()
        return fallback, "timeout", f"No answer within {AI_TIMEOUT_SECONDS} seconds ({exc.__class__.__name__})"
    except Exception as exc:
        return fallback, "error", str(exc) or exc.__class__.__name__
    recommendation = parse_recommendation(text)
    if not recommendation["valid"]:
        return recommendation, "unsure", f"Unusable AI answer: {text[:200]}"
    return recommendation, "ok", None

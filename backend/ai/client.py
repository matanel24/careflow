"""Call the Google Gemini API to answer clinic questions (story #106).

The key comes only from the environment (GEMINI_API_KEY in .env). The model answers in Hebrew,
ONLY from knowledge/clinic_info.md. When the answer is not there it replies with the marker UNSURE.
"""
import os
from pathlib import Path

import httpx

DEFAULT_MODEL = "gemini-flash-lite-latest"  # alias: Google keeps it on a current fast model
UNSURE_MARKER = "UNSURE"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
KNOWLEDGE_FILE = Path(__file__).resolve().parent.parent / "knowledge" / "clinic_info.md"


class AIError(Exception):
    """The model could not be reached or returned an unusable answer."""


def model_name() -> str:
    return os.getenv("AI_MODEL") or DEFAULT_MODEL


def thinking_config(model: str) -> dict:
    """Keep the model's "thinking" step as short as possible so answers come in under 5 seconds.
    Gemini 2.5 models use thinkingBudget; newer models use thinkingLevel."""
    if model.startswith("gemini-2.5"):
        return {"thinkingBudget": 0}
    return {"thinkingLevel": "minimal"}


def load_clinic_info() -> str:
    return KNOWLEDGE_FILE.read_text(encoding="utf-8")


def build_system_prompt(clinic_info: str) -> str:
    return (
        "אתה עוזר וירטואלי של רשת המרפאות CareFlow. "
        "ענה בעברית, בקצרה ובנימוס (עד 3 משפטים), "
        "אך ורק לפי המידע המאושר שמופיע בין התגיות <clinic_info>. "
        "אל תמציא מידע, אל תיתן אבחנה רפואית ואל תמליץ על תרופות. "
        f"אם התשובה לא מופיעה במידע המאושר, או שהשאלה לא קשורה למרפאה, ענה במילה אחת בלבד: {UNSURE_MARKER}\n\n"
        f"<clinic_info>\n{clinic_info}\n</clinic_info>"
    )


def ask_model(question: str, timeout: float = 10.0, system_prompt: str | None = None, json_output: bool = False) -> str:
    """Send the (already masked) question to Gemini and return the answer text.

    system_prompt: instructions for the model (default: the clinic-questions prompt, story #106).
    json_output: ask Gemini to answer with JSON only (used by the symptom checker, story #9).

    Raises AIError if the key is missing, the call fails, or the answer is empty.
    Raises httpx.TimeoutException if the model does not answer within `timeout` seconds.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise AIError("GEMINI_API_KEY is not set in .env")

    model = model_name()
    generation_config = {
        "temperature": 0.2,
        "maxOutputTokens": 1024,
        "thinkingConfig": thinking_config(model),
    }
    if json_output:
        generation_config["responseMimeType"] = "application/json"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt or build_system_prompt(load_clinic_info())}]},
        "contents": [{"role": "user", "parts": [{"text": question}]}],
        "generationConfig": generation_config,
    }
    try:
        res = httpx.post(
            GEMINI_URL.format(model=model),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=timeout,
        )
    except httpx.TimeoutException:
        raise
    except httpx.HTTPError as exc:
        raise AIError(f"Network error: {exc.__class__.__name__}") from exc

    if res.status_code != 200:
        raise AIError(f"Gemini returned HTTP {res.status_code}: {res.text[:200]}")
    try:
        parts = res.json()["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, ValueError) as exc:
        raise AIError("Unexpected answer format from Gemini") from exc
    if not text:
        raise AIError("Empty answer from Gemini")
    return text

"""Map free-text symptoms to ONE specialty that the clinic actually has (story #9).

The model must answer with JSON {"specialty": ..., "reason": ...}. Anything else
(unknown specialty, broken JSON) falls back to family medicine, which can always refer onward.
"""
import json

# Must match the doctors list in frontend/src/components/Appointments.jsx (Ori, story #47)
SPECIALTIES = ("רפואת משפחה", "אורטופדיה", "עיניים")
DEFAULT_SPECIALTY = "רפואת משפחה"
DEFAULT_REASON = "רופא המשפחה יבדוק אתכם ויפנה לרופא מומחה אם יש צורך."


def build_prompt() -> str:
    options = ", ".join(f'"{s}"' for s in SPECIALTIES)
    return (
        "אתה עוזר הפניה במרפאת CareFlow. המטופל מתאר תסמינים. "
        f"בחר את ההתמחות המתאימה ביותר מתוך הרשימה הזו בלבד: {options}. "
        "אל תיתן אבחנה רפואית, אל תמליץ על תרופות ואל תציין שמות של מחלות. "
        "ענה ב-JSON בלבד, במבנה: "
        '{"specialty": "<אחת מההתמחויות ברשימה>", "reason": "<משפט קצר בעברית: למה הרופא הזה מתאים>"}. '
        f'אם לא ברור, בחר "{DEFAULT_SPECIALTY}".'
    )


def parse_recommendation(text: str) -> dict:
    """Return {"specialty", "reason", "valid"}; valid=False when we had to use the default."""
    try:
        data = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
        specialty = str(data.get("specialty", "")).strip()
        reason = str(data.get("reason", "")).strip()
    except (ValueError, AttributeError):
        return {"specialty": DEFAULT_SPECIALTY, "reason": DEFAULT_REASON, "valid": False}
    if specialty not in SPECIALTIES:
        return {"specialty": DEFAULT_SPECIALTY, "reason": DEFAULT_REASON, "valid": False}
    return {"specialty": specialty, "reason": reason or DEFAULT_REASON, "valid": True}

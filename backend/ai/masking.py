"""Hide patient identifiers before text is sent to the AI model or saved to the log.

Masked: Israeli ID numbers (9 digits),
Israeli mobile/landline phone numbers (05X-XXXXXXX, 05XXXXXXXX, +972-5X..., 0X-XXXXXXX) and emails.
"""
import re

MASK = "***"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Phones: +972 or 0, then operator digits, optional dashes/spaces between groups
_PHONE = re.compile(r"(?<!\d)(?:\+972[-\s]?|0)(?:5\d|[2-489]|7\d)[-\s]?\d{3}[-\s]?\d{4}(?!\d)")
# Israeli ID: exactly 9 digits, possibly written with dashes (e.g. 12345678-9)
_ID_NUMBER = re.compile(r"(?<!\d)\d{8}-?\d(?!\d)")


def mask_identifiers(text: str | None) -> str | None:
    """Replace ID numbers, phone numbers and emails in text with ***."""
    if not text:
        return text
    text = _EMAIL.sub(MASK, text)
    text = _PHONE.sub(MASK, text)
    text = _ID_NUMBER.sub(MASK, text)
    return text

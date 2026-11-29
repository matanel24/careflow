import pytest

from ai.masking import mask_identifiers


@pytest.mark.parametrize(
    "text, expected",
    [
        ("ת״ז 123456782", "ת״ז ***"),
        ("ת.ז. 12345678-2", "ת.ז. ***"),
        ("הטלפון שלי 050-1234567", "הטלפון שלי ***"),
        ("הטלפון שלי 0501234567", "הטלפון שלי ***"),
        ("call +972-50-123-4567 please", "call *** please"),
        ("בית: 02-6543210", "בית: ***"),
        ("מייל dana.cohen@example.com תודה", "מייל *** תודה"),
        ("ת״ז 123456782, טלפון 054-7654321", "ת״ז ***, טלפון ***"),
    ],
)
def test_identifiers_are_masked(text, expected):
    assert mask_identifiers(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "מה שעות הפתיחה של המרפאה?",
        "יש לי תור ב-10:30 בתאריך 25/11/2026",
        "מנה של 500mg פעמיים ביום",
        "קוד הנחה 1234",
    ],
)
def test_normal_text_is_not_changed(text):
    assert mask_identifiers(text) == text


def test_empty_values():
    assert mask_identifiers("") == ""
    assert mask_identifiers(None) is None

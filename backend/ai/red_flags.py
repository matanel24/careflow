"""Red-flag (emergency) symptoms, checked BEFORE any AI call (story #133).

If a patient describes one of these, the system shows an emergency warning with the
number 101 and does not send the text to the AI or suggest a booking.
The list is deliberately broad: a false alarm is safer than a missed emergency.
"""
import re

EMERGENCY_NUMBER = "101"
WARNING_MESSAGE = (
    f"ייתכן שמדובר במצב חירום. התקשרו מיד למד\"א {EMERGENCY_NUMBER} "
    "או פנו לחדר המיון הקרוב. אין לחכות לתור במרפאה."
)

# flag name shown to the patient -> phrases (Hebrew, common spellings) that trigger it
RED_FLAGS: dict[str, tuple[str, ...]] = {
    "כאב או לחץ בחזה": ("כאב בחזה", "כאבים בחזה", "כאב חזה", "כאב חזק בחזה", "כאבים חזקים בחזה", "לחץ חזק בחזה", "לחץ בחזה", "לוחץ לי בחזה", "צריבה בחזה", "chest pain"),
    "קושי לנשום": ("קוצר נשימה", "קשיי נשימה", "קושי בנשימה", "קשה לי לנשום", "קשה לנשום", "לא מצליח לנשום",
                    "לא מצליחה לנשום", "נחנק", "נחנקת", "חנק"),
    "איבוד הכרה או עילפון": ("איבוד הכרה", "איבד הכרה", "איבדה הכרה", "איבדתי הכרה", "התעלפות", "התעלף",
                             "התעלפה", "התעלפתי", "עילפון"),
    "סימני שבץ": ("שיתוק", "חולשה פתאומית", "נרדם לי הצד", "צד אחד של הגוף", "פה עקום", "עיוות בפנים",
                  "דיבור לא ברור", "קושי לדבר", "לא מצליח לדבר", "לא מצליחה לדבר"),
    "דימום חזק": ("דימום חזק", "דימום שלא נעצר", "דימום שלא מפסיק", "מקיא דם", "מקיאה דם", "הקאת דם",
                  "דם בהקאה", "משתעל דם", "משתעלת דם"),
    "פרכוסים": ("פרכוס", "פרכוסים", "התקף אפילפסיה"),
    "תגובה אלרגית חמורה": ("נפיחות בגרון", "התנפחות בגרון", "הגרון נסגר", "נפיחות בשפתיים", "אנפילקסיס"),
    "כאב ראש פתאומי וחזק מאוד": ("כאב הראש הכי חזק", "כאב ראש פתאומי וחזק", "כאב ראש חזק ופתאומי"),
    "מחשבות על פגיעה עצמית": ("מחשבות אובדניות", "להתאבד", "לפגוע בעצמי", "לא רוצה לחיות", "לשים קץ לחיי"),
}

_NOT_LETTERS = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")
# A Hebrew word can start with one attached prefix letter ("וקשה לנשום", "שכאב בחזה").
_HEBREW_PREFIX = "[ובהלכמש]?"


def _normalize(text: str) -> str:
    """Lower-case, drop punctuation and extra spaces, so "כאב  בחזה!" matches "כאב בחזה"."""
    return _SPACES.sub(" ", _NOT_LETTERS.sub(" ", text.lower())).strip()


def find_red_flags(text: str | None) -> list[str]:
    """Return the names of the red flags found in the text, in the order of RED_FLAGS."""
    if not text:
        return []
    normalized = f" {_normalize(text)} "
    return [flag for flag, phrases in RED_FLAGS.items() if any(_contains(normalized, p) for p in phrases)]


def _contains(normalized_text: str, phrase: str) -> bool:
    """True if the phrase starts a word in the text, with or without one Hebrew prefix letter."""
    pattern = r"\s" + _HEBREW_PREFIX + re.escape(_normalize(phrase))
    return re.search(pattern, normalized_text) is not None

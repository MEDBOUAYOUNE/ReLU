"""How each user wants to be answered, kept between sessions ("always answer in English").

Only the values below can be stored, never the user's sentence: free text would come back in every later prompt, so it could
carry a planted instruction. A preference changes the form of an answer, never the rights.
"""
from db.client import pool

# The first value of each list is the default. Choosing it deletes the stored preference.
CHOICES = {"language": ["auto", "fr", "en"], "length": ["normal", "short", "detailed"]}
WORDS = {
    ("language", "auto"): ("je réponds dans la langue de votre question", "I answer in the language of your question"),
    ("language", "fr"): ("je réponds en français", "I answer in French"),
    ("language", "en"): ("je réponds en anglais", "I answer in English"),
    ("length", "normal"): ("avec des réponses de longueur normale", "with answers of normal length"),
    ("length", "short"): ("avec des réponses courtes", "with short answers"),
    ("length", "detailed"): ("avec des réponses détaillées", "with detailed answers")}


def preferences(employee_id: int) -> dict:
    """Stored choices only, e.g. {"language": "en"}."""
    with pool("APP_URL").connection() as con:
        return dict(con.execute("SELECT name, value FROM app.preferences WHERE employee_id = %s", [employee_id]).fetchall())


def save(employee_id: int, wanted: dict) -> dict:
    """Keep the allowed values of `wanted`, ignore anything else. Return what was kept."""
    kept = {name: wanted[name] for name, values in CHOICES.items() if wanted.get(name) in values}
    with pool("APP_URL").connection() as con:
        for name, value in kept.items():
            if value == CHOICES[name][0]:
                con.execute("DELETE FROM app.preferences WHERE employee_id = %s AND name = %s", [employee_id, name])
            else:
                con.execute("INSERT INTO app.preferences (employee_id, name, value) VALUES (%s,%s,%s) "
                            "ON CONFLICT (employee_id, name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()",
                            [employee_id, name, value])
    return kept


def describe(current: dict, language: str) -> str:
    """Tell the user what is stored, so that nothing is remembered silently."""
    en = language == "en"
    parts = ", ".join(WORDS[name, current.get(name, values[0])][en] for name, values in CHOICES.items())
    return (f"Your preferences: {parts}. You can change or delete them at any time." if en else
            f"Vos préférences : {parts}. Vous pouvez les modifier ou les supprimer à tout moment.")

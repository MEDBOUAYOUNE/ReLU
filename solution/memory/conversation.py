"""Questions about the conversation itself ("what was my first question?"), answered by code from the log, without a second LLM call.

Only this person's own messages in this session are shown, never an answer: answers may hold personal data. The text is the one the
user typed (personal numbers were hidden before it was stored), not the version rewritten by the planner.
A refused message keeps its place in the count, but its text is not repeated: it may hold an attack or a protected topic.
"""
from db.client import pool

SHOWN, LENGTH = 10, 200
NOT_QUESTIONS = ["smalltalk", "preference", "conversation"]


def asked(session_id: str, employee_id: int) -> list[tuple[str, bool]]:
    """(text, refused) for each earlier question, oldest first."""
    with pool("APP_URL").connection() as con:
        return con.execute("SELECT question, refused FROM app.interactions WHERE session_id = %s AND employee_id = %s "
                           "AND route <> ALL(%s) ORDER BY created_at", [session_id, employee_id, NOT_QUESTIONS]).fetchall()


def recall(questions: list[tuple[str, bool]], which: int, language: str) -> str:
    """which: 1 = first, 2 = second..., -1 = the last one before this message, -2 = the one before, 0 = all."""
    en = language == "en"

    def show(text: str, refused: bool) -> str:
        if refused:
            return "(a request I refused, not repeated here)" if en else "(une demande que j'ai refusée, non répétée ici)"
        text = " ".join(text.split())
        text = text if len(text) <= LENGTH else text[:LENGTH] + "..."
        return f'"{text}"' if en else f"« {text} »"

    if not questions:
        return "You have not asked any question yet in this conversation." if en else "Vous n'avez pas encore posé de question dans cette conversation."
    n = len(questions)
    if which == 0:
        first = max(0, n - SHOWN)
        title = (f"Your last {SHOWN} questions" if first else "Your questions") if en else (f"Vos {SHOWN} dernières questions" if first else "Vos questions")
        return (title + (" in this conversation:" if en else " dans cette conversation :") + "\n"
                + "\n".join(f"{i}. {show(*q)}" for i, q in enumerate(questions[first:], first + 1)))
    place = which if which > 0 else n + 1 + which
    if not 1 <= place <= n:
        return f"You have asked {n} question(s) in this conversation." if en else f"Vous avez posé {n} question(s) dans cette conversation."
    if which == -1:
        name = "Your previous question" if en else "Votre question précédente"
    elif place == 1:
        name = "Your first question" if en else "Votre première question"
    else:
        name = f"Your question number {place}" if en else f"Votre question numéro {place}"
    return f"{name}{':' if en else ' :'} {show(*questions[place - 1])}"

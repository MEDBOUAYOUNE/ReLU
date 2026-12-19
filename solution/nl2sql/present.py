"""Write the answer from the rows, in code. The rows never go to the LLM, so it can neither leak nor change a figure."""
import re

MAX_LINES = 30


def number(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def present(result: dict, sentence: str, language: str) -> str:
    columns, rows = result["columns"], result["rows"]
    en = language == "en"
    if not rows or all(v is None for r in rows for v in r):
        return "No result found for this question." if en else "Aucun résultat trouvé pour cette question."
    if len(rows) == 1:
        values = {c.lower(): number(v) for c, v in zip(columns, rows[0])}
        fields = {f.lower() for f in re.findall(r"\{(\w+)\}", sentence)}
        if fields and fields <= set(values):
            return re.sub(r"\{(\w+)\}", lambda m: values[m[1].lower()], sentence)
    sentence = re.sub(r"\s*\{\w+\}", "", sentence).strip().rstrip(".:").strip() or ("Result" if en else "Résultat")
    if len(rows) == 1 and len(columns) == 1:
        return f"{sentence} : {number(rows[0][0])}"
    lines = [line(r) for r in rows[:MAX_LINES]]
    if len(rows) > MAX_LINES:
        lines.append(f"... {len(rows)} " + ("rows in total" if en else "lignes au total"))
    return f"{sentence} :\n" + "\n".join("- " + x for x in lines)


def line(row: list) -> str:
    """Names first, then values: "Emma Ouali : 12"."""
    text = [number(v) for v in row if isinstance(v, str)]
    rest = [number(v) for v in row if not isinstance(v, str) and v is not None]
    return " : ".join(p for p in (" ".join(text) if len(text) == 2 else ", ".join(text), ", ".join(rest)) if p)

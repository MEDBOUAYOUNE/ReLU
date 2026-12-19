"""Parse every document of the manifest and store searchable chunks. One chunk per section, headings included."""
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from ingestion import html, ocr, pdf
from rag.models import embed
from rag.search import E5, vector

SCHEMA = """
DROP SCHEMA IF EXISTS docs CASCADE;
CREATE SCHEMA docs;
CREATE TEXT SEARCH CONFIGURATION docs.fr (COPY = french);
ALTER TEXT SEARCH CONFIGURATION docs.fr ALTER MAPPING FOR hword, hword_part, word WITH unaccent, french_stem;
CREATE TABLE docs.chunks (
  chunk_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, title TEXT NOT NULL, status TEXT NOT NULL, modified DATE, version TEXT,
  locator TEXT NOT NULL, heading TEXT NOT NULL, body TEXT NOT NULL, embedding public.vector(384),
  words TSVECTOR GENERATED ALWAYS AS (setweight(to_tsvector('docs.fr', heading), 'A') || to_tsvector('docs.fr', body)) STORED);
CREATE INDEX ON docs.chunks USING gin (words);
CREATE TABLE docs.dropped (source_id TEXT NOT NULL, place TEXT NOT NULL, reasons JSONB NOT NULL);
GRANT USAGE ON SCHEMA docs TO relu_app;
GRANT SELECT ON ALL TABLES IN SCHEMA docs TO relu_app;
"""


def table_text(rows: list[list[str]]) -> str:
    """Repeat the column names on every row: each line can be understood alone."""
    header, *body = rows
    return "\n".join("- " + " ; ".join(f"{h} : {c}" for h, c in zip(header, row) if c) for row in body)


def load_documents(cur, folder: Path) -> None:
    cur.execute(SCHEMA)
    manifest = json.loads((folder / "sharepoint_manifest.json").read_text(encoding="utf-8"))
    count = 0
    for doc in manifest:
        path = folder / doc["source_id"]
        parsed = (html if path.suffix == ".html" else pdf).parse(path)
        sections, dropped = parsed["sections"], parsed["dropped"]
        if parsed.get("needs_ocr"):
            extra = ocr.parse(path, parsed["needs_ocr"])
            sections, dropped = sections + extra["sections"], dropped + extra["dropped"]
        for i, s in enumerate(sections):
            body = "\n".join([s["text"]] + [table_text(t) for t in s["tables"] if len(t) > 1]).strip()
            if len(body) < 20:                       # a logo alone, not a passage
                continue
            cur.execute("INSERT INTO docs.chunks (chunk_id, source_id, title, status, modified, version, locator, heading, body) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        [f"{doc['source_id']}#{i}", doc["source_id"], doc["title"], doc["status"], doc["modified"], doc["version"],
                         s["locator"], " > ".join([doc["title"]] + s["headings"][1:]), body])
            count += 1
        for d in dropped:
            cur.execute("INSERT INTO docs.dropped VALUES (%s,%s,%s)", [doc["source_id"], d["where"], Jsonb(d["reasons"])])
    chunks = cur.execute("SELECT chunk_id, heading, body FROM docs.chunks").fetchall()
    for (chunk_id, *_), values in zip(chunks, embed(E5, [f"{h}\n{b}" for _, h, b in chunks], "passage")):
        cur.execute("UPDATE docs.chunks SET embedding = %s::public.vector WHERE chunk_id = %s", [vector(values), chunk_id])
    print(f"{len(manifest)} documents, {count} chunks")


def load_examples(cur, path: Path) -> None:
    cur.execute("DROP SCHEMA IF EXISTS kb CASCADE; CREATE SCHEMA kb; CREATE TABLE kb.examples (question TEXT PRIMARY KEY, sql TEXT NOT NULL);"
                "GRANT USAGE ON SCHEMA kb TO relu_app; GRANT SELECT ON kb.examples TO relu_app")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            cur.execute("INSERT INTO kb.examples VALUES (%s, %s)", [e["question"], e["sql"].rstrip("; ")])

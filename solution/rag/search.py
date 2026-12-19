"""Find passages with PostgreSQL full-text search. Archived documents are never used to answer."""
from db.client import pool


def search(query: str, k: int = 10) -> list[dict]:
    with pool("APP_URL").connection() as con:
        # Any word may match (OR); ts_rank_cd then puts passages with more of the words first.
        cur = con.execute("""
            WITH q AS (SELECT replace(plainto_tsquery('docs.fr', %s)::text, '&', '|')::tsquery AS q)
            SELECT chunk_id, source_id, title, locator, heading, body, modified::text, ts_rank_cd(words, q, 1) AS score
            FROM docs.chunks, q WHERE words @@ q AND status = 'published' ORDER BY score DESC, chunk_id LIMIT %s""", [query, k])
        names = [c.name for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

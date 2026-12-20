"""Ranking logic and models. The model tests are skipped when the files are not on this machine."""
import os

import numpy as np
import pytest

from rag.search import E5, RERANKER, fuse, vector
from rag.models import embed, rerank

needs_models = pytest.mark.skipif(not os.path.exists(f"{E5}/model.onnx"), reason="set MODELS_DIR to the folder of the models")


def test_fusion_prefers_passages_found_by_both_methods():
    assert fuse(["a", "b", "c"], ["c", "b", "d"])[0] in ("b", "c")
    assert set(fuse(["a"], ["b"])) == {"a", "b"} and fuse([], []) == []


def test_vector_format():
    assert vector(np.array([0.5, -1.0])) == "[0.500000,-1.000000]"


@needs_models
def test_models_understand_meaning_across_languages():
    texts = ["Indemnité de télétravail : 2,80 € par jour", "Le mot de passe contient 14 caractères"]
    question = "How much am I paid for working from home?"
    assert np.argmax(embed(E5, texts, "passage") @ embed(E5, [question], "query")[0]) == 0
    assert np.argmax(rerank(RERANKER, question, texts)) == 0


def test_small_batches_keep_the_order_of_the_passages(monkeypatch):
    import numpy as np
    from rag import models

    class Fake:
        def run(self, pairs):
            assert len(pairs) <= models.SMALL
            return np.array([[float(len(p))] for _, p in pairs]), None
    monkeypatch.setattr(models, "load", lambda folder: Fake())
    passages = ["x" * n for n in (50, 3, 20, 7, 90, 1, 12)]
    assert models.rerank("folder", "q", passages).tolist() == [50, 3, 20, 7, 90, 1, 12]
    assert len(models.rerank("folder", "q", [])) == 0


def test_neighbours_come_from_the_same_page_and_never_from_archives():
    from db.client import pool
    from rag.search import neighbours
    with pool("APP_URL").connection() as con:
        status = dict(con.execute("SELECT chunk_id, status FROM docs.chunks").fetchall())
    page = "Intranet/careers/internal-mobility.html"
    assert [p["chunk_id"] for p in neighbours([{"chunk_id": f"{page}#0"}, {"chunk_id": f"{page}#2"}])] == [f"{page}#1", f"{page}#3"]
    old = [c for c, s in status.items() if s != "published"]
    assert old and neighbours([{"chunk_id": c} for c in old], of_best=len(old)) == []
    assert neighbours([]) == []

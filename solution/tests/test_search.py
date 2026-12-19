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

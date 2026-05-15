from backend.app.services.retrieval import reciprocal_rank_fusion, tokenize


def test_tokenize_handles_mixed_english_and_chinese_terms():
    assert tokenize("FastAPI 检索 RAG-2026") == ["fastapi", "检", "索", "rag", "2026"]


def test_reciprocal_rank_fusion_promotes_items_seen_in_both_lists():
    vector_hits = [("a", 0.9), ("b", 0.8), ("c", 0.7)]
    bm25_hits = [("b", 12.0), ("d", 8.0), ("a", 3.0)]

    fused = reciprocal_rank_fusion(vector_hits, bm25_hits, limit=3)

    assert [item.chunk_id for item in fused] == ["b", "a", "d"]
    assert fused[0].score > fused[1].score

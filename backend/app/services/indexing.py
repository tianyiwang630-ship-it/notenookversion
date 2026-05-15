import json
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from backend.app.core.database import Database
from backend.app.services.llm import EmbeddingClient


class FaissStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def rebuild_notebook(
        self, notebook_id: str, chunks: list[dict[str, Any]], embedding_client: EmbeddingClient
    ) -> dict[str, int]:
        if not chunks:
            self._mapping_path(notebook_id).write_text("[]", encoding="utf-8")
            return {}

        embeddings = np.array(embedding_client.embed([chunk["text"] for chunk in chunks]), dtype="float32")
        faiss.normalize_L2(embeddings)
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)

        faiss.write_index(index, str(self._index_path(notebook_id)))
        mapping = [chunk["chunk_id"] for chunk in chunks]
        self._mapping_path(notebook_id).write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
        return {chunk_id: position for position, chunk_id in enumerate(mapping)}

    def search(
        self, notebook_id: str, query: str, embedding_client: EmbeddingClient, top_k: int = 8
    ) -> list[tuple[str, float]]:
        index_path = self._index_path(notebook_id)
        mapping_path = self._mapping_path(notebook_id)
        if not index_path.exists() or not mapping_path.exists():
            return []

        index = faiss.read_index(str(index_path))
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        if index.ntotal == 0 or not mapping:
            return []

        query_vector = np.array(embedding_client.embed([query]), dtype="float32")
        faiss.normalize_L2(query_vector)
        scores, positions = index.search(query_vector, min(top_k, index.ntotal))
        hits: list[tuple[str, float]] = []
        for position, score in zip(positions[0], scores[0]):
            if position >= 0 and position < len(mapping):
                hits.append((mapping[position], float(score)))
        return hits

    def _index_path(self, notebook_id: str) -> Path:
        return self.root / f"{notebook_id}.index"

    def _mapping_path(self, notebook_id: str) -> Path:
        return self.root / f"{notebook_id}.mapping.json"


def rebuild_faiss_for_notebook(
    db: Database, store: FaissStore, notebook_id: str, embedding_client: EmbeddingClient
) -> None:
    chunks = db.get_chunks_by_notebook(notebook_id)
    positions = store.rebuild_notebook(notebook_id, chunks, embedding_client)
    db.set_chunk_faiss_positions(positions)

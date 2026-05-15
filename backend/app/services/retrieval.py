import re
from dataclasses import dataclass
from typing import Iterable

from rank_bm25 import BM25Okapi


TOKEN_RE = re.compile(r"[a-zA-Z0-9]+|[\u4e00-\u9fff]")


@dataclass(frozen=True)
class RankedHit:
    chunk_id: str
    score: float


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


def reciprocal_rank_fusion(
    vector_hits: Iterable[tuple[str, float]],
    bm25_hits: Iterable[tuple[str, float]],
    limit: int = 6,
    k: int = 60,
) -> list[RankedHit]:
    scores: dict[str, float] = {}

    for hits in (list(vector_hits), list(bm25_hits)):
        for rank, (chunk_id, _score) in enumerate(hits, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)

    return [
        RankedHit(chunk_id=chunk_id, score=score)
        for chunk_id, score in sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
    ]


class NotebookBM25:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.tokens = [tokenize(chunk["text"]) for chunk in chunks]
        self.index = BM25Okapi(self.tokens) if self.tokens else None

    def search(self, query: str, top_k: int = 8) -> list[tuple[str, float]]:
        if self.index is None:
            return []
        scores = self.index.get_scores(tokenize(query))
        ranked = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)
        return [
            (self.chunks[index]["chunk_id"], float(score))
            for index, score in ranked[:top_k]
            if float(score) > 0
        ]

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from qdrant_client.models import FieldCondition, Filter, MatchValue
from rank_bm25 import BM25Okapi

from app.db.qdrant import COLLECTION_NAME, client
from app.ingestion.embedder import embed_query

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _tenant_filter(tenant_id: str) -> Filter:
    return Filter(
        must=[
            FieldCondition(
                key="tenant_id",
                match=MatchValue(value=tenant_id),
            )
        ]
    )


def _point_to_doc(point, *, vector_score=None, bm25_score=None, score=None) -> dict:
    payload = point.payload or {}
    return {
        "id": str(point.id),
        "text": payload.get("text") or "",
        "source": payload.get("source"),
        "tenant_id": payload.get("tenant_id"),
        "metadata": payload,
        "vector_score": vector_score,
        "bm25_score": bm25_score,
        "score": score,
    }


def _scroll_tenant_corpus(tenant_id: str, limit: int = 500) -> list:
    """Load tenant chunks for lexical search (capped for playground scale)."""
    points = []
    next_offset = None

    while len(points) < limit:
        batch, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=_tenant_filter(tenant_id),
            limit=min(128, limit - len(points)),
            offset=next_offset,
            with_payload=True,
            with_vectors=False,
        )
        points.extend(batch)
        if next_offset is None:
            break

    return points


def _vector_search(query: str, tenant_id: str, top_k: int) -> list[dict]:
    vector = embed_query(query)
    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=top_k,
        query_filter=_tenant_filter(tenant_id),
    )

    docs = []
    for p in results.points:
        score = float(p.score) if p.score is not None else None
        docs.append(_point_to_doc(p, vector_score=score, score=score))
    return docs


def _smoothed_lexical_scores(
    query_tokens: list[str],
    tokenized_corpus: list[list[str]],
) -> list[float]:
    """Fallback scorer when classic BM25 IDF collapses on tiny corpora."""
    n_docs = len(tokenized_corpus)
    doc_freq: dict[str, int] = defaultdict(int)
    for doc in tokenized_corpus:
        for token in set(doc):
            doc_freq[token] += 1

    scores: list[float] = []
    query_set = set(query_tokens)
    for doc in tokenized_corpus:
        tf = Counter(doc)
        score = 0.0
        for token in query_tokens:
            if token not in tf:
                continue
            idf = math.log(1.0 + (n_docs + 0.5) / (doc_freq[token] + 0.5))
            score += (1.0 + math.log(tf[token])) * idf
        overlap = len(query_set & set(doc)) / max(len(query_set), 1)
        scores.append(score + overlap)
    return scores


def _bm25_search(query: str, corpus_points: list, top_k: int) -> list[dict]:
    if not corpus_points:
        return []

    tokenized_corpus = [_tokenize(p.payload.get("text") or "") for p in corpus_points]
    if not any(tokenized_corpus):
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    bm25 = BM25Okapi(tokenized_corpus)
    raw_scores = [float(s) for s in bm25.get_scores(query_tokens)]

    # Tiny/duplicated corpora often zero-out BM25 IDF — use smoothed lexical fallback
    if max(raw_scores, default=0.0) <= 1e-12:
        raw_scores = _smoothed_lexical_scores(query_tokens, tokenized_corpus)

    ranked = sorted(
        zip(corpus_points, raw_scores),
        key=lambda item: float(item[1]),
        reverse=True,
    )[:top_k]

    docs = []
    for point, raw_score in ranked:
        lexical_score = float(raw_score)
        if lexical_score <= 0:
            continue
        docs.append(
            _point_to_doc(
                point,
                bm25_score=lexical_score,
                score=lexical_score,
            )
        )
    return docs


def _rrf_fuse(
    vector_docs: list[dict],
    bm25_docs: list[dict],
    *,
    top_k: int,
    bm25_weight: float,
    rrf_k: int = 60,
) -> list[dict]:
    """Reciprocal Rank Fusion with optional BM25 emphasis via bm25_weight."""
    vector_weight = max(0.0, 1.0 - bm25_weight)
    fused: dict[str, float] = defaultdict(float)
    by_id: dict[str, dict] = {}

    for rank, doc in enumerate(vector_docs):
        doc_id = doc["id"]
        fused[doc_id] += vector_weight * (1.0 / (rrf_k + rank + 1))
        existing = by_id.get(doc_id, {})
        by_id[doc_id] = {
            **existing,
            **doc,
            "vector_score": doc.get("vector_score", existing.get("vector_score")),
            "bm25_score": existing.get("bm25_score", doc.get("bm25_score")),
        }

    for rank, doc in enumerate(bm25_docs):
        doc_id = doc["id"]
        fused[doc_id] += bm25_weight * (1.0 / (rrf_k + rank + 1))
        existing = by_id.get(doc_id, {})
        by_id[doc_id] = {
            **existing,
            **doc,
            "bm25_score": doc.get("bm25_score", existing.get("bm25_score")),
            "vector_score": existing.get("vector_score", doc.get("vector_score")),
        }

    ranked_ids = sorted(fused.keys(), key=lambda i: fused[i], reverse=True)[:top_k]
    results = []
    for doc_id in ranked_ids:
        doc = by_id[doc_id]
        doc["score"] = round(fused[doc_id], 6)
        results.append(doc)
    return results


async def hybrid_search(
    query: str,
    tenant_id: str,
    top_k: int = 20,
    use_hybrid: bool = True,
    keyword_boost: float = 0.2,
) -> tuple[list[dict], str]:
    """
    Vector search by default.
    When use_hybrid=True: fuse vector + BM25/lexical ranks with Reciprocal Rank Fusion.
    keyword_boost controls BM25 weight in fusion (0=vector-heavy, 1=BM25-heavy).

    Returns (docs, retrieval_mode).
    """
    fetch_k = max(top_k, min(top_k * 2, 50))
    vector_docs = _vector_search(query, tenant_id, fetch_k)

    if not use_hybrid:
        return vector_docs[:top_k], "vector"

    corpus = _scroll_tenant_corpus(tenant_id, limit=500)
    bm25_docs = _bm25_search(query, corpus, top_k=fetch_k)
    bm25_weight = min(max(keyword_boost, 0.0), 1.0)

    if not bm25_docs:
        return vector_docs[:top_k], "vector_fallback"

    fused = _rrf_fuse(
        vector_docs,
        bm25_docs,
        top_k=top_k,
        bm25_weight=bm25_weight,
    )
    return fused, "hybrid_bm25"

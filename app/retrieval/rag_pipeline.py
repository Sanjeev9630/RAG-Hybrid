from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from app.core.redis_client import get_cache, set_cache
from app.llm.generator import generate_answer, generate_answer_stream
from app.models.playground import (
    DebugInfo,
    QueryResponse,
    RagConfig,
    SourceChunk,
)
from app.retrieval.reranker import rerank
from app.retrieval.search import hybrid_search


def _cache_key(tenant_id: str, query: str, config: RagConfig) -> str:
    payload = {
        "tenant_id": tenant_id,
        "query": query,
        "config": config.model_dump(),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()[:24]
    return f"rag:{tenant_id}:{digest}"


def _ms_since(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


def _to_sources(docs: list[dict]) -> list[SourceChunk]:
    return [
        SourceChunk(
            text=d.get("text") or "",
            score=d.get("score"),
            vector_score=d.get("vector_score"),
            bm25_score=d.get("bm25_score"),
            rerank_score=d.get("rerank_score"),
            source=d.get("source"),
            tenant_id=d.get("tenant_id"),
        )
        for d in docs
    ]


def _retrieval_mode(config: RagConfig) -> str:
    return "hybrid_bm25" if config.use_hybrid else "vector"


def _select_docs(query: str, docs: list[dict], config: RagConfig) -> list[dict]:
    if config.use_rerank:
        return rerank(query, docs, top_n=config.final_k)
    return docs[: config.final_k]


async def rag_pipeline(query: str, tenant_id: str, config: RagConfig | None = None) -> QueryResponse:
    config = config or RagConfig()
    timings: dict[str, float] = {}
    total_start = time.perf_counter()
    retrieval_mode = _retrieval_mode(config)

    cache_key = _cache_key(tenant_id, query, config)
    if config.use_cache:
        cached = get_cache(cache_key)
        if cached:
            response = QueryResponse.model_validate(cached)
            response.debug.cache_hit = True
            response.debug.timings_ms = {
                "total": _ms_since(total_start),
                "cache": _ms_since(total_start),
            }
            return response

    try:
        search_start = time.perf_counter()
        docs, retrieval_mode = await hybrid_search(
            query=query,
            tenant_id=tenant_id,
            top_k=config.top_k,
            use_hybrid=config.use_hybrid,
            keyword_boost=config.keyword_boost,
        )
        timings["retrieval"] = _ms_since(search_start)

        select_start = time.perf_counter()
        selected = _select_docs(query, docs, config)
        timings["rerank" if config.use_rerank else "select"] = _ms_since(select_start)

        context = "\n\n".join(d["text"] for d in selected if d.get("text"))
        llm_start = time.perf_counter()
        answer = generate_answer(
            query=query,
            context=context,
            model=config.model,
            temperature=config.temperature,
        )
        timings["llm"] = _ms_since(llm_start)
        timings["total"] = _ms_since(total_start)

        response = QueryResponse(
            answer=answer,
            sources=_to_sources(selected),
            debug=DebugInfo(
                cache_hit=False,
                timings_ms=timings,
                config=config,
                retrieved_count=len(docs),
                used_count=len(selected),
                retrieval_mode=retrieval_mode,
            ),
        )

        if config.use_cache:
            set_cache(cache_key, response.model_dump())

        return response

    except Exception as e:
        timings["total"] = _ms_since(total_start)
        return QueryResponse(
            answer=f"Error: {e}",
            sources=[],
            debug=DebugInfo(
                cache_hit=False,
                timings_ms=timings,
                config=config,
                retrieved_count=0,
                used_count=0,
                retrieval_mode=retrieval_mode,
            ),
        )


async def prepare_rag_context(
    query: str,
    tenant_id: str,
    config: RagConfig | None = None,
) -> dict[str, Any]:
    """Retrieve + select context for streaming answers."""
    config = config or RagConfig()
    timings: dict[str, float] = {}
    total_start = time.perf_counter()

    cache_key = _cache_key(tenant_id, query, config)
    if config.use_cache:
        cached = get_cache(cache_key)
        if cached:
            response = QueryResponse.model_validate(cached)
            return {
                "cached": True,
                "response": response,
                "cache_key": cache_key,
                "config": config,
            }

    search_start = time.perf_counter()
    docs, retrieval_mode = await hybrid_search(
        query=query,
        tenant_id=tenant_id,
        top_k=config.top_k,
        use_hybrid=config.use_hybrid,
        keyword_boost=config.keyword_boost,
    )
    timings["retrieval"] = _ms_since(search_start)

    select_start = time.perf_counter()
    selected = _select_docs(query, docs, config)
    timings["rerank" if config.use_rerank else "select"] = _ms_since(select_start)

    context = "\n\n".join(d["text"] for d in selected if d.get("text"))

    return {
        "cached": False,
        "cache_key": cache_key,
        "config": config,
        "docs": docs,
        "selected": selected,
        "context": context,
        "timings": timings,
        "total_start": total_start,
        "retrieval_mode": retrieval_mode,
    }


def finalize_streamed_response(
    answer: str,
    prepared: dict[str, Any],
) -> QueryResponse:
    config: RagConfig = prepared["config"]
    timings = dict(prepared["timings"])
    timings["total"] = _ms_since(prepared["total_start"])

    response = QueryResponse(
        answer=answer,
        sources=_to_sources(prepared["selected"]),
        debug=DebugInfo(
            cache_hit=False,
            timings_ms=timings,
            config=config,
            retrieved_count=len(prepared["docs"]),
            used_count=len(prepared["selected"]),
            retrieval_mode=prepared.get("retrieval_mode") or _retrieval_mode(config),
        ),
    )

    if config.use_cache:
        set_cache(prepared["cache_key"], response.model_dump())

    return response

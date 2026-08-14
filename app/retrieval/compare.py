from __future__ import annotations

import time

from app.models.playground import CompareResponse, ComparisonStats, QueryResponse, RagConfig
from app.retrieval.rag_pipeline import rag_pipeline


def _source_keys(response: QueryResponse) -> set[str]:
    keys = set()
    for source in response.sources:
        text = (source.text or "").strip()
        if text:
            keys.add(text[:180])
        elif source.source:
            keys.add(source.source)
    return keys


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


async def compare_configs(
    query: str,
    tenant_id: str,
    config_a: RagConfig,
    config_b: RagConfig,
    label_a: str = "A",
    label_b: str = "B",
) -> CompareResponse:
    """Run the same question through two configs and summarize differences."""
    total_start = time.perf_counter()

    # Disable cache for fair side-by-side unless both explicitly want it
    run_a = config_a.model_copy(deep=True)
    run_b = config_b.model_copy(deep=True)

    result_a = await rag_pipeline(query, tenant_id, run_a)
    result_b = await rag_pipeline(query, tenant_id, run_b)

    keys_a = _source_keys(result_a)
    keys_b = _source_keys(result_b)
    total_ms = round((time.perf_counter() - total_start) * 1000, 2)

    timing_a = result_a.debug.timings_ms.get("total")
    timing_b = result_b.debug.timings_ms.get("total")
    timing_delta = None
    if timing_a is not None and timing_b is not None:
        timing_delta = round(timing_a - timing_b, 2)

    stats = ComparisonStats(
        source_overlap=_jaccard(keys_a, keys_b),
        shared_sources=len(keys_a & keys_b),
        unique_to_a=len(keys_a - keys_b),
        unique_to_b=len(keys_b - keys_a),
        timing_delta_ms=timing_delta,
        total_compare_ms=total_ms,
        answers_identical=(result_a.answer or "").strip() == (result_b.answer or "").strip(),
    )

    return CompareResponse(
        query=query,
        label_a=label_a,
        label_b=label_b,
        a=result_a,
        b=result_b,
        comparison=stats,
    )

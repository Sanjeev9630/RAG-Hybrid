from __future__ import annotations

from app.models.playground import PresetInfo, RagConfig

PRESETS: dict[str, RagConfig] = {
    "balanced": RagConfig(
        top_k=10,
        final_k=4,
        use_rerank=False,
        use_hybrid=True,
        keyword_boost=0.35,
        model="gpt-4o-mini",
        temperature=0.2,
        use_cache=True,
    ),
    "precise": RagConfig(
        top_k=8,
        final_k=3,
        use_rerank=True,
        use_hybrid=True,
        keyword_boost=0.45,
        model="gpt-4o-mini",
        temperature=0.0,
        use_cache=False,
    ),
    "broad": RagConfig(
        top_k=25,
        final_k=8,
        use_rerank=False,
        use_hybrid=True,
        keyword_boost=0.25,
        model="gpt-4o-mini",
        temperature=0.3,
        use_cache=True,
    ),
    "vector_only": RagConfig(
        top_k=12,
        final_k=4,
        use_rerank=False,
        use_hybrid=False,
        keyword_boost=0.0,
        model="gpt-4o-mini",
        temperature=0.2,
        use_cache=True,
    ),
    "fast_cached": RagConfig(
        top_k=6,
        final_k=3,
        use_rerank=False,
        use_hybrid=True,
        keyword_boost=0.3,
        model="gpt-4o-mini",
        temperature=0.1,
        use_cache=True,
    ),
}

PRESET_DESCRIPTIONS: dict[str, str] = {
    "balanced": "Default playground mix of vector + BM25 fusion",
    "precise": "Tighter context, rerank on, no cache, low temperature",
    "broad": "Wider retrieval for exploratory questions",
    "vector_only": "Semantic search only (no BM25 fusion)",
    "fast_cached": "Smaller top-k, cache-friendly for demos",
}


def list_presets() -> list[PresetInfo]:
    return [
        PresetInfo(
            id=preset_id,
            name=preset_id.replace("_", " ").title(),
            description=PRESET_DESCRIPTIONS.get(preset_id, ""),
            config=config,
        )
        for preset_id, config in PRESETS.items()
    ]


def get_preset(preset_id: str) -> RagConfig | None:
    return PRESETS.get(preset_id)

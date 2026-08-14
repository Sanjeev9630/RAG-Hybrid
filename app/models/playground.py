from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RagConfig(BaseModel):
    """Tunable knobs for the RAG playground."""

    top_k: int = Field(20, ge=1, le=50, description="Candidates retrieved from vector search")
    final_k: int = Field(5, ge=1, le=20, description="Chunks passed to the LLM as context")
    use_rerank: bool = True
    use_hybrid: bool = True
    keyword_boost: float = Field(
        0.35,
        ge=0.0,
        le=1.0,
        description="BM25 weight in hybrid RRF fusion (0=vector-heavy, 1=BM25-heavy)",
    )
    model: str = "gpt-4o-mini"
    temperature: float = Field(0.2, ge=0.0, le=2.0)
    use_cache: bool = True


class QueryRequest(BaseModel):
    query: str
    tenant_id: str = Field(..., description="Workspace / tenant isolation key")
    config: RagConfig = Field(default_factory=RagConfig)


class SourceChunk(BaseModel):
    text: str
    score: Optional[float] = None
    vector_score: Optional[float] = None
    bm25_score: Optional[float] = None
    rerank_score: Optional[float] = None
    source: Optional[str] = None
    tenant_id: Optional[str] = None


class DebugInfo(BaseModel):
    cache_hit: bool
    timings_ms: dict[str, float]
    config: RagConfig
    retrieved_count: int
    used_count: int
    retrieval_mode: str = "vector"


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    debug: DebugInfo


class IngestResponse(BaseModel):
    status: str
    filename: str
    tenant_id: str
    chunks: int
    chunk_size: int
    chunk_overlap: int


class IngestOptions(BaseModel):
    chunk_size: int = Field(500, ge=100, le=4000)
    chunk_overlap: int = Field(50, ge=0, le=1000)


class DocumentInfo(BaseModel):
    filename: str
    chunks: int
    tenant_id: str


class DocumentListResponse(BaseModel):
    tenant_id: str
    documents: list[DocumentInfo]


class DeleteDocumentResponse(BaseModel):
    status: str
    filename: str
    tenant_id: str
    deleted_chunks: int


class PresetInfo(BaseModel):
    id: str
    name: str
    description: str
    config: RagConfig


class PresetListResponse(BaseModel):
    presets: list[PresetInfo]


class CompareRequest(BaseModel):
    query: str
    tenant_id: str
    config_a: RagConfig
    config_b: RagConfig
    label_a: str = "A"
    label_b: str = "B"


class ComparisonStats(BaseModel):
    source_overlap: float
    shared_sources: int
    unique_to_a: int
    unique_to_b: int
    timing_delta_ms: Optional[float] = None
    total_compare_ms: float
    answers_identical: bool


class CompareResponse(BaseModel):
    query: str
    label_a: str
    label_b: str
    a: QueryResponse
    b: QueryResponse
    comparison: ComparisonStats

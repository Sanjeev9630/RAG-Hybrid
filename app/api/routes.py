import json
import time

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import StreamingResponse

from app.db.documents import delete_document, list_documents
from app.ingestion.ingest import ingest_document
from app.llm.generator import generate_answer_stream
from app.models.playground import (
    CompareRequest,
    CompareResponse,
    DeleteDocumentResponse,
    DocumentListResponse,
    IngestResponse,
    PresetListResponse,
    QueryRequest,
    QueryResponse,
)
from app.retrieval.compare import compare_configs
from app.retrieval.presets import list_presets
from app.retrieval.rag_pipeline import (
    finalize_streamed_response,
    prepare_rag_context,
    rag_pipeline,
)

router = APIRouter()


@router.get("/health")
async def health():
    return {"status": "ok", "service": "docai-rag-playground"}


@router.get("/presets", response_model=PresetListResponse)
async def get_presets():
    return PresetListResponse(presets=list_presets())


@router.post("/query", response_model=QueryResponse)
async def query_docs(req: QueryRequest):
    return await rag_pipeline(req.query, req.tenant_id, req.config)


@router.post("/compare", response_model=CompareResponse)
async def compare_docs(req: CompareRequest):
    return await compare_configs(
        query=req.query,
        tenant_id=req.tenant_id,
        config_a=req.config_a,
        config_b=req.config_b,
        label_a=req.label_a,
        label_b=req.label_b,
    )


@router.get("/documents", response_model=DocumentListResponse)
async def get_documents(tenant_id: str):
    docs = list_documents(tenant_id)
    return DocumentListResponse(tenant_id=tenant_id, documents=docs)


@router.delete("/documents", response_model=DeleteDocumentResponse)
async def remove_document(tenant_id: str, filename: str):
    deleted = delete_document(tenant_id, filename)
    return DeleteDocumentResponse(
        status="deleted",
        filename=filename,
        tenant_id=tenant_id,
        deleted_chunks=deleted,
    )


@router.post("/ingest", response_model=IngestResponse)
async def ingest(
    file: UploadFile = File(...),
    tenant_id: str = Form(...),
    chunk_size: int = Form(500),
    chunk_overlap: int = Form(50),
):
    content = await file.read()
    result = await ingest_document(
        content=content,
        filename=file.filename or "upload.txt",
        tenant_id=tenant_id,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return IngestResponse(status="ingested", **result)


@router.post("/query-stream")
async def query_stream(req: QueryRequest):
    """
    Streams answer tokens as plain text, then a final JSON trailer line:

        [[DOC_AI_META]]{...QueryResponse without repeating full answer...}
    """

    async def stream():
        prepared = await prepare_rag_context(req.query, req.tenant_id, req.config)

        if prepared.get("cached"):
            response: QueryResponse = prepared["response"]
            yield response.answer
            meta = response.model_dump()
            meta["answer"] = ""
            yield "\n[[DOC_AI_META]]" + json.dumps(meta)
            return

        answer_parts: list[str] = []
        llm_start = time.perf_counter()
        for token in generate_answer_stream(
            query=req.query,
            context=prepared["context"],
            model=prepared["config"].model,
            temperature=prepared["config"].temperature,
        ):
            answer_parts.append(token)
            yield token

        answer = "".join(answer_parts)
        prepared["timings"]["llm"] = round((time.perf_counter() - llm_start) * 1000, 2)
        response = finalize_streamed_response(answer, prepared)
        meta = response.model_dump()
        meta["answer"] = ""
        yield "\n[[DOC_AI_META]]" + json.dumps(meta)

    return StreamingResponse(stream(), media_type="text/plain; charset=utf-8")

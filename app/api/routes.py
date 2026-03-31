from fastapi import APIRouter, UploadFile
from fastapi.responses import StreamingResponse
from app.retrieval.rag_pipeline import rag_pipeline
from app.ingestion.ingest import ingest_document
from app.db.query import QueryRequest

router = APIRouter()

@router.post("/query")
async def query_docs(req: QueryRequest):
    result = await rag_pipeline(req.query, req.tenant_id)
    return {"answer": result}


@router.post("/ingest")
async def ingest(file: UploadFile, tenant_id: str):
    content = await file.read()
    await ingest_document(content, file.filename, tenant_id)
    return {"status": "ingested"}


@router.post("/query-stream")
async def query_stream(req: QueryRequest):
    async def stream():
        result = await rag_pipeline(req.query, req.tenant_id)
        for word in result.split():
            yield word + " "

    return StreamingResponse(stream(), media_type="text/plain")
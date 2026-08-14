import os
import tempfile
import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from qdrant_client.models import PointStruct

from app.db.qdrant import COLLECTION_NAME, client
from app.ingestion.embedder import embed_texts


def extract_text(content: bytes, filename: str) -> str:
    lower = filename.lower()

    if lower.endswith(".pdf"):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            reader = PdfReader(tmp_path)
            return "".join(page.extract_text() or "" for page in reader.pages)
        finally:
            os.remove(tmp_path)

    if lower.endswith(".txt") or lower.endswith(".md"):
        return content.decode("utf-8", errors="ignore")

    raise ValueError("Unsupported file type. Use PDF, TXT, or MD.")


async def ingest_document(
    content: bytes,
    filename: str,
    tenant_id: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> dict:
    text = extract_text(content, filename)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    chunks = splitter.split_text(text)

    if not chunks:
        return {
            "filename": filename,
            "tenant_id": tenant_id,
            "chunks": 0,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
        }

    embeddings = embed_texts(chunks)

    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=embeddings[i],
            payload={
                "text": chunk,
                "tenant_id": tenant_id,
                "source": filename,
                "chunk_index": i,
            },
        )
        for i, chunk in enumerate(chunks)
    ]

    client.upsert(collection_name=COLLECTION_NAME, points=points)

    return {
        "filename": filename,
        "tenant_id": tenant_id,
        "chunks": len(chunks),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
    }

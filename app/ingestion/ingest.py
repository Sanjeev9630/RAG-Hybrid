import uuid
import tempfile
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.db.qdrant import client, COLLECTION_NAME
from app.ingestion.embedder import embed_texts
from pypdf import PdfReader


def extract_text(content: bytes, filename: str):
    if filename.endswith(".pdf"):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        reader = PdfReader(tmp_path)
        text = ""

        for page in reader.pages:
            text += page.extract_text() or ""

        os.remove(tmp_path)
        return text

    elif filename.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")

    else:
        raise ValueError("Unsupported file type")


async def ingest_document(content: bytes, filename: str, tenant_id: str):
    text = extract_text(content, filename)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )

    chunks = splitter.split_text(text)

    embeddings = embed_texts(chunks)

    points = []
    for i, chunk in enumerate(chunks):
        points.append({
            "id": str(uuid.uuid4()),
            "vector": embeddings[i],
            "payload": {
                "text": chunk,
                "tenant_id": tenant_id,
                "source": filename
            }
        })

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )
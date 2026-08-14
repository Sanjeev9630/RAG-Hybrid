from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from app.core.config import settings

if settings.QDRANT_URL:
    client = QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )
else:
    client = QdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
    )

COLLECTION_NAME = "documents"


def _ensure_payload_indexes():
    """Qdrant Cloud requires indexes for filtered fields like tenant_id."""
    for field_name in ("tenant_id", "source"):
        try:
            client.create_payload_index(
                collection_name=COLLECTION_NAME,
                field_name=field_name,
                field_schema=PayloadSchemaType.KEYWORD,
            )
            print(f"[ok] Payload index ready: {field_name}")
        except Exception as e:
            message = str(e).lower()
            if "already exists" in message or "conflict" in message:
                print(f"[ok] Payload index already exists: {field_name}")
            else:
                # Index may already exist under a different error shape
                print(f"[warn] Payload index {field_name}: {e}")


def init_qdrant():
    collections = client.get_collections().collections
    existing = [c.name for c in collections]

    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=1536,  # OpenAI text-embedding-3-small
                distance=Distance.COSINE,
            ),
        )
        print("[ok] Qdrant collection created")
    else:
        print("[ok] Qdrant collection already exists")

    _ensure_payload_indexes()

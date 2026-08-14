from __future__ import annotations

from collections import defaultdict

from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue

from app.db.qdrant import COLLECTION_NAME, client


def list_documents(tenant_id: str) -> list[dict]:
    """Aggregate unique source files for a tenant from Qdrant payloads."""
    counts: dict[str, int] = defaultdict(int)
    next_offset = None

    while True:
        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=Filter(
                must=[
                    FieldCondition(
                        key="tenant_id",
                        match=MatchValue(value=tenant_id),
                    )
                ]
            ),
            limit=256,
            offset=next_offset,
            with_payload=True,
            with_vectors=False,
        )

        for point in points:
            source = (point.payload or {}).get("source") or "unknown"
            counts[source] += 1

        if next_offset is None:
            break

    return [
        {"filename": name, "chunks": chunk_count, "tenant_id": tenant_id}
        for name, chunk_count in sorted(counts.items())
    ]


def delete_document(tenant_id: str, filename: str) -> int:
    """Delete all chunks for a tenant + source. Returns deleted point estimate."""
    before = list_documents(tenant_id)
    before_chunks = next((d["chunks"] for d in before if d["filename"] == filename), 0)

    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="tenant_id",
                        match=MatchValue(value=tenant_id),
                    ),
                    FieldCondition(
                        key="source",
                        match=MatchValue(value=filename),
                    ),
                ]
            )
        ),
    )
    return before_chunks

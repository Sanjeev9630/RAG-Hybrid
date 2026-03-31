from app.db.qdrant import client, COLLECTION_NAME
from app.ingestion.embedder import embed_query
from qdrant_client.models import Filter, FieldCondition, MatchValue

async def hybrid_search(query: str, tenant_id: str):
    vector = embed_query(query)

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=20,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="tenant_id",
                    match=MatchValue(value=tenant_id)
                )
            ]
        )
    )

    points = results.points

    # Simple keyword scoring boost
    for p in points:
        text = (p.payload.get("text") or "").lower()
        if query.lower() in text:
            p.score += 0.2

    return [
        {
            "text": p.payload["text"],
            "score": p.score,
            "metadata": p.payload
        }
        for p in points
    ]
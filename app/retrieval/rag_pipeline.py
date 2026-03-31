from app.retrieval.search import hybrid_search
from app.retrieval.reranker import rerank
from app.llm.generator import generate_answer
from app.core.redis_client import get_cache, set_cache

async def rag_pipeline(query: str, tenant_id: str):
    try:
        cache_key = f"{tenant_id}:{query}"

        cached = get_cache(cache_key)
        if cached:
            return cached

        docs = await hybrid_search(query, tenant_id)
        reranked_docs = rerank(query, docs)

        context = "\n\n".join(d["text"] for d in reranked_docs)

        answer = generate_answer(query, context)

        set_cache(cache_key, answer)

        return answer

    except Exception as e:
        return {"error": str(e)}
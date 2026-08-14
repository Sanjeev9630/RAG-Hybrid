_model = None


def _get_model():
    """Lazy-load CrossEncoder so the API can start without downloading weights."""
    global _model
    if _model is None:
        from sentence_transformers import CrossEncoder

        _model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _model


def rerank(query: str, docs: list[dict], top_n: int = 5) -> list[dict]:
    if not docs:
        return []

    if len(docs) == 1:
        return [{**docs[0], "rerank_score": None}]

    model = _get_model()
    pairs = [(query, d["text"]) for d in docs]
    scores = model.predict(pairs)

    ranked = sorted(
        zip(docs, scores),
        key=lambda x: float(x[1]),
        reverse=True,
    )

    return [
        {**doc, "rerank_score": float(score)}
        for doc, score in ranked[:top_n]
    ]

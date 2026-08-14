from collections.abc import Iterator

from app.llm.openai_client import client


SYSTEM_PROMPT = (
    "Answer the user's question using only the provided context. "
    "If the context is insufficient, say you do not have enough information."
)


def _build_messages(query: str, context: str) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Context:\n{context}\n\nQuestion:\n{query}",
        },
    ]


def generate_answer(
    query: str,
    context: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.2,
) -> str:
    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=_build_messages(query, context),
    )
    return response.choices[0].message.content or ""


def generate_answer_stream(
    query: str,
    context: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.2,
) -> Iterator[str]:
    stream = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=_build_messages(query, context),
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta

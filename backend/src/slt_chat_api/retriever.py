"""Find the product chunks closest to a question (SRS section 3.9.4).

Only chunks within MAX_DISTANCE count. When none is close enough the list is
empty and the agent replies "I don't know" without calling the LLM. This fix
came after the agent made up a price in week 13.
"""

import math

from sqlalchemy import select

from . import config, embeddings
from .db import SessionLocal, in_thread, is_postgres
from .models import Chunk, Document


def _row(chunk_content: str, doc: Document, distance: float) -> dict:
    return {
        "content": chunk_content,
        "document_id": doc.id,
        "title": doc.title,
        "url": doc.source_url,
        "source_type": doc.source_type,
        "updated_at": doc.updated_at.isoformat(),
        "distance": round(float(distance), 4),
    }


def _search_postgres(vector: list[float], k: int) -> list[dict]:
    distance = Chunk.embedding.cosine_distance(vector).label("distance")
    stmt = (
        select(Chunk.content, Document, distance)
        .join(Document, Document.id == Chunk.document_id)
        .order_by(distance)
        .limit(k)
    )
    with SessionLocal() as db:
        return [_row(content, doc, d) for content, doc, d in db.execute(stmt) if d <= config.MAX_DISTANCE]


def _cosine_distance(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1.0 - dot / norm if norm else 1.0


def _search_python(vector: list[float], k: int) -> list[dict]:
    """The same search in Python. Only the SQLite tests use it."""
    with SessionLocal() as db:
        rows = db.execute(select(Chunk.content, Chunk.embedding, Document).join(Document)).all()
    scored = sorted(((_cosine_distance(vector, emb), content, doc) for content, emb, doc in rows), key=lambda r: r[0])
    return [_row(content, doc, d) for d, content, doc in scored[:k] if d <= config.MAX_DISTANCE]


async def search(query: str, k: int | None = None) -> list[dict]:
    [vector] = await embeddings.embed([query], task="query")
    search_fn = _search_postgres if is_postgres() else _search_python
    return await in_thread(search_fn, vector, k or config.TOP_K)

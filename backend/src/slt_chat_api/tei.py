"""Client for Text Embeddings Inference (TEI) with BAAI/bge-m3.

TEI runs on our own server inside the Docker network. So embeddings cost
nothing per token (SRS section 3.6). The same model embeds the documents and
the questions. Vectors from two different models cannot be compared.
"""

import httpx

from . import config

TOKENIZE_BATCH = 32  # TEI refuses more inputs than --max-client-batch-size (32 by default)


class EmbeddingError(RuntimeError):
    pass


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=config.EMBEDDING_URL, timeout=60)


async def embed(texts: list[str]) -> list[list[float]]:
    """Return one normalised vector for each text. Sends batches of EMBED_BATCH."""
    vectors: list[list[float]] = []
    try:
        async with _client() as client:
            for start in range(0, len(texts), config.EMBED_BATCH):
                batch = texts[start : start + config.EMBED_BATCH]
                res = await client.post("/embed", json={"inputs": batch, "normalize": True, "truncate": True})
                res.raise_for_status()
                vectors += res.json()
    except httpx.HTTPError as exc:
        raise EmbeddingError(f"TEI embed failed: {exc.__class__.__name__}") from exc
    return vectors


async def count_tokens(texts: list[str]) -> list[int]:
    """Count bge-m3 tokens with the TEI tokenizer.

    The first splitter counted words. So some chunks went over 800 tokens
    (diary week 13). The TEI tokenizer gives the real count for the model.
    """
    counts: list[int] = []
    try:
        async with _client() as client:
            for start in range(0, len(texts), TOKENIZE_BATCH):
                batch = texts[start : start + TOKENIZE_BATCH]
                res = await client.post("/tokenize", json={"inputs": batch, "add_special_tokens": False})
                res.raise_for_status()
                counts += [len(tokens) for tokens in res.json()]
    except httpx.HTTPError as exc:
        raise EmbeddingError(f"TEI tokenize failed: {exc.__class__.__name__}") from exc
    return counts

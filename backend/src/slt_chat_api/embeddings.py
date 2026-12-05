"""Embeddings with the Gemini API (EMBEDDING_MODEL, gemini-embedding-001 by default).

The app already uses the Gemini API for the answers. So there is no embedding
server to run and no model to download. The same model embeds the documents
and the questions. Vectors from two different models cannot be compared.

Documents use the task type RETRIEVAL_DOCUMENT and questions RETRIEVAL_QUERY.
The model gives EMBEDDING_DIM numbers. The chunks table depends on that size.
"""

import asyncio
import math

from google import genai
from google.genai import types

from . import config

MAX_BATCH = 100  # the Gemini API takes at most 100 texts in one embed call
COUNT_CONCURRENCY = 8  # countTokens takes one text at a time

_client: genai.Client | None = None


class EmbeddingError(RuntimeError):
    pass


def _get_client() -> genai.Client:
    """Made on first use. So the API starts without GOOGLE_API_KEY."""
    global _client
    if _client is None:
        _client = genai.Client(
            api_key=config.GOOGLE_API_KEY,
            http_options=types.HttpOptions(timeout=int(config.EMBEDDING_TIMEOUT_S * 1000)),
        )
    return _client


def _normalise(values: list[float]) -> list[float]:
    # Gemini vectors with fewer than 3072 numbers are not normalised.
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


async def embed(texts: list[str], task: str = "document") -> list[list[float]]:
    """Return one normalised vector for each text. task is "document" or "query"."""
    task_type = "RETRIEVAL_QUERY" if task == "query" else "RETRIEVAL_DOCUMENT"
    embed_config = types.EmbedContentConfig(task_type=task_type, output_dimensionality=config.EMBEDDING_DIM)
    batch_size = max(1, min(config.EMBED_BATCH, MAX_BATCH))
    vectors: list[list[float]] = []
    try:
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            res = await _get_client().aio.models.embed_content(
                model=config.EMBEDDING_MODEL, contents=batch, config=embed_config
            )
            if not res.embeddings or len(res.embeddings) != len(batch):
                raise EmbeddingError("Gemini embed returned the wrong number of vectors")
            vectors += [_normalise(list(e.values or [])) for e in res.embeddings]
    except EmbeddingError:
        raise
    except Exception as exc:  # the SDK raises many error types (network, 4xx, 5xx)
        raise EmbeddingError(f"Gemini embed failed: {exc.__class__.__name__}") from exc
    return vectors


async def count_tokens(texts: list[str]) -> list[int]:
    """Count the real tokens of each text with the embedding model's tokenizer.

    A word count is not enough. Some chunks went over 800 tokens with it
    (diary week 13). countTokens costs nothing.
    """
    limit = asyncio.Semaphore(COUNT_CONCURRENCY)

    async def one(text: str) -> int:
        async with limit:
            res = await _get_client().aio.models.count_tokens(model=config.EMBEDDING_MODEL, contents=text)
            return res.total_tokens or 0

    try:
        return list(await asyncio.gather(*(one(t) for t in texts)))
    except Exception as exc:
        raise EmbeddingError(f"Gemini countTokens failed: {exc.__class__.__name__}") from exc

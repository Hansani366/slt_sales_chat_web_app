"""Split text into chunks of at most CHUNK_MAX_TOKENS tokens of the embedding model (FR-030).

1. Split by characters with a size that is usually under the limit.
2. Count the real tokens of every piece with the Gemini countTokens API.
3. Split again any piece that is still too long, with half the size.
"""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import config, embeddings

CHARS_PER_TOKEN = 3  # a safe guess for English. The token check below has the last word.
MIN_CHARS = 200


def _splitter(chunk_chars: int) -> RecursiveCharacterTextSplitter:
    overlap = min(config.CHUNK_OVERLAP_TOKENS * CHARS_PER_TOKEN, chunk_chars // 4)
    return RecursiveCharacterTextSplitter(chunk_size=chunk_chars, chunk_overlap=overlap)


async def _split(text: str, chunk_chars: int) -> list[str]:
    pieces = [p.strip() for p in _splitter(chunk_chars).split_text(text) if p.strip()]
    if not pieces:
        return []
    counts = await embeddings.count_tokens(pieces)
    result: list[str] = []
    for piece, count in zip(pieces, counts):
        if count <= config.CHUNK_MAX_TOKENS or chunk_chars <= MIN_CHARS:
            result.append(piece)
        else:
            result += await _split(piece, max(chunk_chars // 2, MIN_CHARS))
    return result


async def split_text(text: str) -> list[str]:
    """Return the chunks in reading order without repeats."""
    text = text.strip()
    if not text:
        return []
    chunks = await _split(text, config.CHUNK_MAX_TOKENS * CHARS_PER_TOKEN)
    return list(dict.fromkeys(chunks))  # drop repeated chunks in one document

"""Load documents into the knowledge base (FR-028 to FR-032).

Steps for one document:

1. Split the text into chunks (chunking.py).
2. Hash each chunk. Skip the chunks whose hash is already saved for it.
3. Embed only the new chunks with Gemini. This happens before the transaction.
   So an embedding error keeps the old chunks in place.
4. In one transaction remove the old chunks that are gone and add the new ones.
   So the agent never reads a half-updated document.
"""

import hashlib
import io
from dataclasses import dataclass
from datetime import datetime

from pypdf import PdfReader
from sqlalchemy import delete, select

from . import chunking, embeddings
from .db import SessionLocal, in_thread
from .models import Chunk, Document, utcnow

FILE_TYPES = {"pdf": "pdf", "txt": "txt", "md": "md", "markdown": "md"}


class UnreadableFile(ValueError):
    pass


@dataclass
class SaveResult:
    chunks_added: int
    chunks_removed: int


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def file_type_of(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in FILE_TYPES:
        raise UnreadableFile("unsupported_file_type")
    return FILE_TYPES[ext]


def read_file(filename: str, data: bytes) -> tuple[str, str]:
    """Return (file_type, text). A scanned PDF has no text, so it is refused."""
    file_type = file_type_of(filename)
    if file_type == "pdf":
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:  # pypdf raises many error types
            raise UnreadableFile("unreadable_pdf") from exc
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnreadableFile("not_utf8_text") from exc
    if len(text.split()) < 5:
        raise UnreadableFile("no_text_in_file")
    return file_type, text


async def save_document(document_id: int, text: str, updated_at: datetime | None = None) -> SaveResult:
    """Update the chunks of one document so they match `text`."""
    chunks = await chunking.split_text(text)
    hashes = [sha(c) for c in chunks]

    def known_hashes() -> set[str]:
        with SessionLocal() as db:
            return set(db.scalars(select(Chunk.content_sha).where(Chunk.document_id == document_id)))

    known = await in_thread(known_hashes)
    new = [c for c in chunks if sha(c) not in known]
    vectors = await embeddings.embed(new) if new else []  # embed first: an embedding error keeps the old chunks

    def apply() -> SaveResult:
        with SessionLocal() as db, db.begin():
            doc = db.get(Document, document_id)
            if doc is None:
                return SaveResult(0, 0)
            source = doc.source_url or doc.title
            removed = db.execute(
                delete(Chunk).where(Chunk.document_id == document_id, Chunk.content_sha.not_in(hashes))
            ).rowcount
            for content, vector in zip(new, vectors):
                db.add(
                    Chunk(
                        document_id=document_id,
                        source=source,
                        content=content,
                        content_sha=sha(content),
                        embedding=vector,
                    )
                )
            doc.content_sha = sha(text)
            doc.word_count = len(text.split())
            doc.updated_at = updated_at or utcnow()
            return SaveResult(len(new), removed or 0)

    return await in_thread(apply)


def remove_document(document_id: int) -> bool:
    """Remove a document and its chunks in one transaction (FR-032)."""
    with SessionLocal() as db, db.begin():
        doc = db.get(Document, document_id)
        if doc is None:
            return False
        db.execute(delete(Chunk).where(Chunk.document_id == document_id))
        db.delete(doc)
        return True

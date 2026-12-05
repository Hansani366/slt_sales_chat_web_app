"""Admin pages: users and the knowledge base and the scraper (FR-003, FR-004, FR-028 to FR-034).

Only the admin can change documents or start the scraper (ISD-010).
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config, embeddings, ingest, scraper
from ..db import SessionLocal, get_db, in_thread
from ..models import ROLES, Chunk, Document, Message, ScrapeRun, User
from ..schemas import UserOut
from ..security import hash_password, require_role

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_role("admin"))])
log = logging.getLogger("slt_chat_api.admin")


# ---------- Users (FR-003 and FR-004) ----------
class UserIn(BaseModel):
    email: EmailStr
    full_name: str = Field(default="", max_length=120)
    role: str = Field(pattern="^(" + "|".join(ROLES) + ")$")
    password: str = Field(min_length=10, max_length=72)


class UserPatch(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    role: str | None = Field(default=None, pattern="^(" + "|".join(ROLES) + ")$")
    is_active: bool | None = None


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.email)).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "email_exists")
    user = User(email=email, full_name=body.full_name.strip(), role=body.role, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserPatch, db: Session = Depends(get_db), admin: User = Depends(require_role("admin"))):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "user_not_found")
    if user.id == admin.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "cannot_change_own_admin_account")
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active  # the next request of a disabled user is refused
    db.commit()
    return user


# ---------- Knowledge base (FR-028 to FR-033) ----------
class DocumentOut(BaseModel):
    id: int
    title: str
    source_type: str
    source_url: str | None
    file_type: str
    word_count: int
    chunk_count: int
    updated_at: datetime


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Chunk.document_id, func.count()).group_by(Chunk.document_id)).all())
    docs = db.scalars(select(Document).order_by(Document.source_type.desc(), Document.title)).all()
    return [
        DocumentOut(
            id=d.id,
            title=d.title,
            source_type=d.source_type,
            source_url=d.source_url,
            file_type=d.file_type,
            word_count=d.word_count,
            chunk_count=counts.get(d.id, 0),
            updated_at=d.updated_at,
        )
        for d in docs
    ]


async def _read_upload(file: UploadFile) -> tuple[str, str, str]:
    data = await file.read(config.UPLOAD_MAX_MB * 1024 * 1024 + 1)
    if len(data) > config.UPLOAD_MAX_MB * 1024 * 1024:
        raise HTTPException(413, "file_too_large")
    filename = (file.filename or "document").rsplit("/", 1)[-1][:300]
    try:
        file_type, text = await in_thread(ingest.read_file, filename, data)
    except ingest.UnreadableFile as exc:
        raise HTTPException(400, str(exc)) from None
    return filename, file_type, text


async def _load(document_id: int, text: str, is_new: bool) -> None:
    try:
        await ingest.save_document(document_id, text)
    except embeddings.EmbeddingError:
        if is_new:
            await in_thread(ingest.remove_document, document_id)
        raise HTTPException(502, "embedding_service_unavailable") from None


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload_document(file: UploadFile = File(...)):
    """Upload a price list or another product document (FR-028)."""
    filename, file_type, text = await _read_upload(file)

    def create() -> int:
        with SessionLocal() as db, db.begin():
            doc = Document(title=filename, source_type="upload", file_type=file_type)
            db.add(doc)
            db.flush()
            return doc.id

    document_id = await in_thread(create)
    await _load(document_id, text, is_new=True)
    return await in_thread(_document_out, document_id)


@router.put("/documents/{document_id}", response_model=DocumentOut)
async def replace_document(document_id: int, file: UploadFile = File(...)):
    """Replace a document with a new version (FR-031). Only changed chunks are embedded."""
    found = await in_thread(_get_document, document_id)
    if found is None or found.source_type != "upload":
        raise HTTPException(404, "document_not_found")  # web pages change only through the scraper
    filename, file_type, text = await _read_upload(file)
    await _load(document_id, text, is_new=False)

    def rename() -> None:
        with SessionLocal() as db, db.begin():
            doc = db.get(Document, document_id)
            doc.title = filename
            doc.file_type = file_type

    await in_thread(rename)
    return await in_thread(_document_out, document_id)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int):
    """Remove a document. The agent stops using it at once (FR-032)."""
    if not ingest.remove_document(document_id):
        raise HTTPException(404, "document_not_found")


def _get_document(document_id: int) -> Document | None:
    with SessionLocal() as db:
        return db.get(Document, document_id)


def _document_out(document_id: int) -> DocumentOut:
    with SessionLocal() as db:
        d = db.get(Document, document_id)
        chunk_count = db.scalar(select(func.count()).select_from(Chunk).where(Chunk.document_id == d.id))
        return DocumentOut(
            id=d.id,
            title=d.title,
            source_type=d.source_type,
            source_url=d.source_url,
            file_type=d.file_type,
            word_count=d.word_count,
            chunk_count=chunk_count or 0,
            updated_at=d.updated_at,
        )


# ---------- Website scraper (FR-029 and FR-045) ----------
class ScrapeRunOut(BaseModel):
    id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    pages_added: int
    pages_changed: int
    pages_removed: int
    pages_failed: int
    report: dict


@router.post("/scrape", response_model=ScrapeRunOut, status_code=202)
async def start_scrape_route():
    """Async because start_in_background needs the running event loop."""
    run_id = await in_thread(scraper.start_run)
    if run_id is None:
        raise HTTPException(409, "scrape_already_running")
    scraper.start_in_background(run_id)
    return await in_thread(_run_out, run_id)


def _run_out(run_id: int) -> ScrapeRunOut:
    with SessionLocal() as db:
        return ScrapeRunOut.model_validate(db.get(ScrapeRun, run_id), from_attributes=True)


@router.get("/scrape/runs", response_model=list[ScrapeRunOut])
def list_scrape_runs(db: Session = Depends(get_db)):
    runs = db.scalars(select(ScrapeRun).order_by(ScrapeRun.id.desc()).limit(10)).all()
    return [ScrapeRunOut.model_validate(r, from_attributes=True) for r in runs]


# ---------- Answers with a thumbs down (FR-034) ----------
class DownvotedOut(BaseModel):
    message_id: int
    question: str
    answer: str
    sources: list
    created_at: datetime


@router.get("/feedback/down", response_model=list[DownvotedOut])
def downvoted_answers(db: Session = Depends(get_db)):
    """The answers and their questions. The user is not shown."""
    answers = db.scalars(
        select(Message).where(Message.feedback == "down", Message.sender == "agent").order_by(Message.id.desc()).limit(100)
    ).all()
    result = []
    for a in answers:
        question = db.scalar(
            select(Message.text)
            .where(Message.chat_id == a.chat_id, Message.sender == "user", Message.id < a.id)
            .order_by(Message.id.desc())
            .limit(1)
        )
        result.append(
            DownvotedOut(message_id=a.id, question=question or "", answer=a.text, sources=a.sources, created_at=a.created_at)
        )
    return result

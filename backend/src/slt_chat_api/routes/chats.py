"""Chats and messages (FR-007 to FR-027).

Every route checks that the chat belongs to the logged-in user (NFR-012). In
week 12 code review found that user A could open a chat of user B by its URL.
Another user's chat gets the same 404 as a chat that does not exist.
"""

import json
import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.callbacks import UsageMetadataCallbackHandler
from pydantic import BaseModel, Field
from sqlalchemy import delete, exists, or_, select
from sqlalchemy.orm import Session

from .. import agent, config, prompts, usage
from ..db import SessionLocal, get_db, in_thread
from ..models import Chat, Customer, Message, User, utcnow
from ..security import current_user, limiter

router = APIRouter(prefix="/api", tags=["chats"])
log = logging.getLogger("slt_chat_api.chat")

NEW_CHAT_TITLE = "New chat"


# ---------- Shapes ----------
class ChatIn(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    customer_id: int | None = None


class ChatPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    customer_id: int | None = None
    unlink_customer: bool = False


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=config.MAX_QUESTION_CHARS)
    retry: bool = False  # answer the last saved question again after an error


class FeedbackIn(BaseModel):
    feedback: Literal["up", "down"] | None


class ChatOut(BaseModel):
    id: int
    title: str
    customer_id: int | None
    customer_name: str | None
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: int
    sender: str
    text: str
    sources: list
    feedback: str | None
    created_at: datetime


class ChatDetail(ChatOut):
    messages: list[MessageOut]


# ---------- Helpers ----------
def own_chat(db: Session, chat_id: int, user: User) -> Chat:
    chat = db.get(Chat, chat_id)
    if chat is None or chat.user_id != user.id:
        raise HTTPException(404, "chat_not_found")
    return chat


def own_customer(db: Session, customer_id: int, user: User) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.user_id != user.id:
        raise HTTPException(404, "customer_not_found")
    return customer


def chat_out(db: Session, chat: Chat) -> ChatOut:
    customer = db.get(Customer, chat.customer_id) if chat.customer_id else None
    return ChatOut(
        id=chat.id,
        title=chat.title,
        customer_id=chat.customer_id,
        customer_name=customer.name if customer else None,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
    )


def short_title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= 60 else line[:57].rstrip() + "..."


def sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


# ---------- Chats ----------
@router.get("/chats", response_model=list[ChatOut])
def list_chats(q: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The user's own chats, newest first. `q` searches titles and message text (FR-021)."""
    stmt = select(Chat).where(Chat.user_id == user.id)
    if q.strip():
        pattern = f"%{q.strip()}%"
        in_messages = exists().where(Message.chat_id == Chat.id, Message.text.ilike(pattern))
        stmt = stmt.where(or_(Chat.title.ilike(pattern), in_messages))
    chats = db.scalars(stmt.order_by(Chat.updated_at.desc()).limit(200)).all()
    return [chat_out(db, c) for c in chats]


@router.post("/chats", response_model=ChatOut, status_code=201)
def create_chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.customer_id is not None:
        own_customer(db, body.customer_id, user)
    chat = Chat(user_id=user.id, title=body.title or NEW_CHAT_TITLE, customer_id=body.customer_id)
    db.add(chat)
    db.commit()
    return chat_out(db, chat)


@router.get("/chats/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    chat = own_chat(db, chat_id, user)
    messages = db.scalars(select(Message).where(Message.chat_id == chat.id).order_by(Message.id)).all()
    return ChatDetail(
        **chat_out(db, chat).model_dump(),
        messages=[MessageOut.model_validate(m, from_attributes=True) for m in messages],
    )


@router.patch("/chats/{chat_id}", response_model=ChatOut)
def update_chat(chat_id: int, body: ChatPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Rename a chat (FR-022) or link it to a customer (FR-024)."""
    chat = own_chat(db, chat_id, user)
    if body.title is not None:
        chat.title = body.title.strip()
    if body.customer_id is not None:
        chat.customer_id = own_customer(db, body.customer_id, user).id
    if body.unlink_customer:
        chat.customer_id = None
    db.commit()
    return chat_out(db, chat)


@router.delete("/chats/{chat_id}", status_code=204)
def delete_chat(chat_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    chat = own_chat(db, chat_id, user)
    db.execute(delete(Message).where(Message.chat_id == chat.id))
    db.delete(chat)
    db.commit()


@router.post("/messages/{message_id}/feedback")
def give_feedback(message_id: int, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Thumbs up or down on an answer (FR-018)."""
    message = db.get(Message, message_id)
    if message is None or message.sender != "agent":
        raise HTTPException(404, "message_not_found")
    own_chat(db, message.chat_id, user)
    message.feedback = body.feedback
    db.commit()
    return {"ok": True}


# ---------- Ask the agent ----------
@router.post("/chats/{chat_id}/messages")
async def send_message(chat_id: int, body: MessageIn, user: User = Depends(current_user)):
    """Save the question and stream the answer as server-sent events.

    Events: {"type": "text"} pieces, then {"type": "sources"}, then {"type": "done"}.
    On an LLM error: {"type": "error"}. The question stays saved (NFR-006).
    """
    if not limiter.allow(f"chat:{user.id}", config.MESSAGES_PER_MINUTE):
        raise HTTPException(429, "too_many_messages")  # ISD-012
    if await in_thread(usage.over_budget):
        raise HTTPException(503, "daily_budget_reached")  # ISD-011

    def save_question() -> list[tuple[str, str]]:
        with SessionLocal() as db, db.begin():
            chat = own_chat(db, chat_id, user)
            rows = db.scalars(
                select(Message).where(Message.chat_id == chat.id).order_by(Message.id.desc()).limit(config.HISTORY_LIMIT + 1)
            ).all()[::-1]
            if body.retry and rows and rows[-1].sender == "user" and rows[-1].text == body.text:
                history = rows[:-1]
            else:
                history = rows[-config.HISTORY_LIMIT :] if config.HISTORY_LIMIT else []
                db.add(Message(chat_id=chat.id, sender="user", text=body.text, sources=[]))
                if chat.title == NEW_CHAT_TITLE:
                    chat.title = short_title(body.text)
            chat.updated_at = utcnow()
            return [(m.sender, m.text) for m in history]

    history = await in_thread(save_question)
    state = {"question": body.text, "history": agent.to_history(history)}
    return StreamingResponse(
        _answer_stream(chat_id, state),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _answer_stream(chat_id: int, state: dict):
    handler = UsageMetadataCallbackHandler()
    route = ""
    chunks: list[dict] = []
    final = ""
    streamed = False
    try:
        async for mode, data in agent.get_graph().astream(
            state, {"callbacks": [handler], "recursion_limit": 10}, stream_mode=["messages", "updates"]
        ):
            if mode == "messages":
                piece, meta = data
                text = agent.text_of(piece)
                if meta.get("langgraph_node") == "answer" and text:
                    if not streamed and route == "draft":
                        yield sse({"type": "text", "text": prompts.DRAFT_LABEL})
                    streamed = True
                    yield sse({"type": "text", "text": text})
                continue
            for node, update in data.items():
                update = update or {}
                if node == "route":
                    route = update.get("route", "")
                elif node == "retrieve":
                    chunks = update.get("chunks", [])
                elif node in ("answer", "fixed_reply"):
                    final = update.get("answer", "")
                    if not streamed and final:  # fixed replies do not stream
                        yield sse({"type": "text", "text": final})
    except Exception as exc:
        # Never log the question or the answer text (NFR-013).
        log.warning("Answer failed in chat %s: %s", chat_id, exc.__class__.__name__)
        await _record_usage(handler)
        yield sse({"type": "error", "error": "answer_failed"})
        return

    if streamed and route == "draft":
        final = prompts.DRAFT_LABEL + final
    sources, _ = agent.group_sources(chunks)
    sources = agent.cited_sources(final, sources) if streamed else []

    def save_answer() -> int:
        with SessionLocal() as db, db.begin():
            message = Message(chat_id=chat_id, sender="agent", text=final, sources=sources)
            db.add(message)
            db.flush()
            return message.id

    message_id = await in_thread(save_answer)
    await _record_usage(handler)
    yield sse({"type": "sources", "sources": sources})
    yield sse({"type": "done", "message_id": message_id, "route": route})


async def _record_usage(handler: UsageMetadataCallbackHandler) -> None:
    try:
        await in_thread(usage.record, dict(handler.usage_metadata))
    except Exception as exc:
        log.error("Could not record LLM usage: %s", exc.__class__.__name__)

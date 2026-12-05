"""Test setup. The tests use SQLite and a fake embedding API and fake LLMs.

So they cost nothing and need no network. The real pgvector search and the
real LLM are checked by QA on the test server (see docs/how_to_run_and_test.md).
"""

import hashlib
import json
import math
import os
import re
import tempfile
from collections.abc import Callable

DB_FILE = os.path.join(tempfile.gettempdir(), f"slt_chat_test_{os.getpid()}.db")
os.environ.update(
    DATABASE_URL=f"sqlite:///{DB_FILE}",
    JWT_SECRET="test-secret-that-is-long-enough-for-hs256",
    COOKIE_SECURE="false",
    EMAIL_PROVIDER="console",
    SCRAPER_DELAY_S="0",
    DAILY_COST_LIMIT_USD="0",
    GOOGLE_API_KEY="test",
)

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import Field

from slt_chat_api import agent, config, embeddings
from slt_chat_api.db import Base, SessionLocal, engine
from slt_chat_api.main import app
from slt_chat_api.models import User
from slt_chat_api.security import hash_password, limiter

PASSWORD = "correct-horse-battery"


# ---------- Fake embedding API ----------
def fake_vector(text: str) -> list[float]:
    """Bag of words hashed into 1024 numbers. Texts that share words are close."""
    vec = [0.0] * config.EMBEDDING_DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % config.EMBEDDING_DIM] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class FakeEmbeddings:
    def __init__(self) -> None:
        self.embedded: list[str] = []
        self.fail = False

    async def embed(self, texts: list[str], task: str = "document") -> list[list[float]]:
        if self.fail:
            raise embeddings.EmbeddingError("Gemini embed failed: ConnectError")
        self.embedded += texts
        return [fake_vector(t) for t in texts]

    async def count_tokens(self, texts: list[str]) -> list[int]:
        return [math.ceil(len(t) / 4) for t in texts]  # about 4 characters per token


# ---------- Fake LLM ----------
class RuleModel(BaseChatModel):
    """Replies with reply_fn(messages). Streams word by word like the real model."""

    reply_fn: Callable[[list[BaseMessage]], str]
    calls: list = Field(default_factory=list)
    error: bool = False

    @property
    def _llm_type(self) -> str:
        return "rule-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.calls.append(messages)
        if self.error:
            raise RuntimeError("Incorrect API key provided")
        return ChatResult(generations=[ChatGeneration(message=AIMessage(self.reply_fn(messages)))])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(messages)
        if self.error:
            raise RuntimeError("Incorrect API key provided")
        words = self.reply_fn(messages).split(" ")
        for i, word in enumerate(words):
            piece = word if i == 0 else " " + word
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=piece))
            if run_manager:
                run_manager.on_llm_new_token(piece, chunk=chunk)
            yield chunk


class Models:
    def __init__(self) -> None:
        self.route = "product"
        self.answer = "The **Fibre 100 Mbps** package costs Rs. 5000 a month (sample) [1]."
        self.router = RuleModel(reply_fn=lambda _m: self.route, calls=[])
        self.answerer = RuleModel(reply_fn=lambda _m: self.answer, calls=[])
        agent.set_models(self.router, self.answerer)


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    yield


@pytest.fixture
def fake_embeddings(monkeypatch) -> FakeEmbeddings:
    fake = FakeEmbeddings()
    monkeypatch.setattr(embeddings, "embed", fake.embed)
    monkeypatch.setattr(embeddings, "count_tokens", fake.count_tokens)
    monkeypatch.setattr(config, "MAX_DISTANCE", 0.9)  # the fake vectors are less close than real Gemini vectors
    return fake


@pytest.fixture
def models() -> Models:
    return Models()


def make_user(email: str, role: str = "sales_person", active: bool = True) -> User:
    with SessionLocal() as db, db.begin():
        user = User(email=email, full_name=email.split("@")[0], role=role, is_active=active, password_hash=hash_password(PASSWORD))
        db.add(user)
        db.flush()
        db.expunge(user)
        return user


def login(email: str, role: str = "sales_person") -> TestClient:
    make_user(email, role)
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return client


@pytest.fixture
def sales(fake_embeddings, models) -> TestClient:
    with login("sales@example.lk") as client:
        yield client


@pytest.fixture
def admin(fake_embeddings, models) -> TestClient:
    with login("admin@example.lk", "admin") as client:
        yield client


def read_stream(res) -> tuple[str, list[dict]]:
    """Return the answer text and all events of a server-sent event stream."""
    events = [json.loads(line[6:]) for line in res.text.splitlines() if line.startswith("data: ")]
    text = "".join(e["text"] for e in events if e["type"] == "text")
    return text, events


def upload(client: TestClient, name: str, text: str) -> dict:
    res = client.post("/api/admin/documents", files={"file": (name, text.encode(), "text/plain")})
    assert res.status_code == 201, res.text
    return res.json()


FIBRE_DOC = """Fibre Business Packages (sample prices for tests)

The Fibre 100 Mbps business package costs Rs. 5000 a month. It has unlimited data and a static IP address.

The Fibre 300 Mbps business package costs Rs. 9000 a month. It has unlimited data and two static IP addresses.
"""

"""Knowledge base upload and replace and remove (FR-028 to FR-033)."""

import pytest

from slt_chat_api import chunking, config, prompts
from slt_chat_api.db import SessionLocal
from slt_chat_api.models import Chunk

from .conftest import FIBRE_DOC, read_stream, upload


def ask(client, text: str) -> str:
    chat_id = client.post("/api/chats", json={}).json()["id"]
    return read_stream(client.post(f"/api/chats/{chat_id}/messages", json={"text": text}))[0]


def test_upload_and_answer(sales, admin, models):  # TC-023
    doc = upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    assert doc["chunk_count"] >= 1 and doc["source_type"] == "upload"
    assert ask(sales, "Fibre 300 Mbps business package price") == models.answer


def test_only_admin_can_upload(sales):  # ISD-010
    res = sales.post("/api/admin/documents", files={"file": ("x.txt", FIBRE_DOC.encode(), "text/plain")})
    assert res.status_code == 403


@pytest.mark.parametrize(
    ("name", "data", "error"),
    [("prices.xlsx", b"abc", "unsupported_file_type"), ("empty.txt", b"  ", "no_text_in_file"), ("scan.pdf", b"%PDF-1.4 broken", "unreadable_pdf")],
)
def test_bad_files_are_refused(admin, name, data, error):
    res = admin.post("/api/admin/documents", files={"file": (name, data, "application/octet-stream")})
    assert res.status_code == 400 and res.json()["detail"] == error


async def test_chunks_stay_under_the_token_limit(fake_embeddings, monkeypatch):  # TC-025
    monkeypatch.setattr(config, "CHUNK_MAX_TOKENS", 50)
    text = "\n\n".join(" ".join(f"Fibre package {p}-{n} has unlimited data." for n in range(40)) for p in range(5))
    chunks = await chunking.split_text(text)
    counts = await fake_embeddings.count_tokens(chunks)
    assert len(chunks) > 5 and max(counts) <= 50
    assert len(chunks) == len(set(chunks))


def test_replace_embeds_only_changed_chunks(admin, fake_embeddings):  # TC-026 and FR-031
    doc = upload(admin, "Prices.txt", FIBRE_DOC + "\n\n" + "Cloud backup costs Rs. 2000 a month. " * 200)
    fake_embeddings.embedded.clear()
    new_text = FIBRE_DOC.replace("Rs. 5000", "Rs. 5500") + "\n\n" + "Cloud backup costs Rs. 2000 a month. " * 200
    res = admin.put(f"/api/admin/documents/{doc['id']}", files={"file": ("Prices v2.txt", new_text.encode(), "text/plain")})
    assert res.status_code == 200
    assert res.json()["title"] == "Prices v2.txt" and res.json()["updated_at"] >= doc["updated_at"]
    assert len(fake_embeddings.embedded) == 1 and "Rs. 5500" in fake_embeddings.embedded[0]  # one changed chunk only
    with SessionLocal() as db:
        contents = [c.content for c in db.query(Chunk).filter_by(document_id=doc["id"])]
    assert not any("Rs. 5000" in c for c in contents)


def test_embedding_error_keeps_old_chunks(admin, fake_embeddings):  # the agent never reads a half-updated document
    doc = upload(admin, "Prices.txt", FIBRE_DOC)
    fake_embeddings.fail = True
    res = admin.put(f"/api/admin/documents/{doc['id']}", files={"file": ("Prices.txt", b"Totally new text here for the price list", "text/plain")})
    assert res.status_code == 502
    assert admin.get("/api/admin/documents").json()[0]["chunk_count"] == doc["chunk_count"]
    assert admin.post("/api/admin/documents", files={"file": ("New.txt", FIBRE_DOC.encode(), "text/plain")}).status_code == 502
    assert len(admin.get("/api/admin/documents").json()) == 1  # the failed new document is not left behind


def test_remove_document(sales, admin):  # TC-027 and FR-032
    doc = upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    assert admin.delete(f"/api/admin/documents/{doc['id']}").status_code == 204
    assert ask(sales, "Fibre 300 Mbps business package price") == prompts.NO_ANSWER_REPLY
    with SessionLocal() as db:
        assert db.query(Chunk).count() == 0

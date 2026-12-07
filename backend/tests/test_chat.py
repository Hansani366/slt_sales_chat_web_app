"""The chat AI agent and chat history (FR-007 to FR-027, NFR-006, NFR-012, ISD-011 to ISD-014)."""

from slt_chat_api import config, prompts, usage
from slt_chat_api.db import SessionLocal
from slt_chat_api.models import Message, UsageCost

from .conftest import FIBRE_DOC, login, read_stream, upload


def new_chat(client) -> int:
    res = client.post("/api/chats", json={})
    assert res.status_code == 201
    return res.json()["id"]


def ask(client, chat_id: int, text: str, **extra):
    return client.post(f"/api/chats/{chat_id}/messages", json={"text": text, **extra})


def test_answer_streams_with_source(sales, admin, models):  # TC-007 and FR-013
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    res = ask(sales, chat_id, "What is the price of the Fibre 100 Mbps business package?")
    assert res.status_code == 200
    text, events = read_stream(res)
    assert text == models.answer
    assert len([e for e in events if e["type"] == "text"]) > 3  # word by word
    [sources] = [e["sources"] for e in events if e["type"] == "sources"]
    assert sources[0]["title"] == "Fibre Business Packages.txt" and sources[0]["updated_at"]
    chat = sales.get(f"/api/chats/{chat_id}").json()
    assert chat["title"].startswith("What is the price")
    assert [m["sender"] for m in chat["messages"]] == ["user", "agent"]
    assert chat["messages"][1]["sources"] == sources
    # The LLM got the chunk as data inside the documents block
    last = models.answerer.calls[-1][-1].content
    assert last.startswith("<documents>") and "Rs. 5000" in last


def test_unknown_product_says_i_dont_know_without_llm(sales, admin, models):  # TC-009 and the week 13 fix
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    text, events = read_stream(ask(sales, chat_id, "Satellite uplink quotation please"))
    assert text == prompts.NO_ANSWER_REPLY
    assert models.answerer.calls == []
    assert next(e for e in events if e["type"] == "sources")["sources"] == []


def test_follow_up_uses_only_recent_history(sales, admin, models, monkeypatch):  # TC-010 and the cost fix
    monkeypatch.setattr(config, "HISTORY_LIMIT", 4)
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    for n in range(4):
        read_stream(ask(sales, chat_id, f"Fibre 100 Mbps business package question {n}"))
    read_stream(ask(sales, chat_id, "and the 300 one?"))
    sent = models.answerer.calls[-1]
    assert len(sent) == 1 + 4 + 1  # system prompt and 4 history messages and the new question
    assert "question 3" in sent[-3].content and "question 0" not in str(sent)


def test_draft_is_marked(sales, admin, models):  # FR-015 and ISD-014
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    read_stream(ask(sales, chat_id, "Fibre 100 Mbps business package price?"))
    models.route = "draft"
    models.answer = "Subject: Fibre 100 Mbps for [Customer name] [1]"
    text, _ = read_stream(ask(sales, chat_id, "Write a follow-up email for this customer"))
    assert text.startswith(prompts.DRAFT_LABEL)
    saved = sales.get(f"/api/chats/{chat_id}").json()["messages"][-1]["text"]
    assert saved.startswith(prompts.DRAFT_LABEL)
    assert "# Drafts" in models.answerer.calls[-1][0].content


def test_greeting_and_off_topic_cost_no_answer_tokens(sales, models):
    chat_id = new_chat(sales)
    models.route = "greeting"
    assert read_stream(ask(sales, chat_id, "hi"))[0] == prompts.GREETING_REPLY
    models.route = "off_topic"
    assert read_stream(ask(sales, chat_id, "What is the weather today?"))[0] == prompts.OFF_TOPIC_REPLY
    assert models.answerer.calls == []


def test_llm_error_keeps_the_question_and_retry_does_not_repeat_it(sales, admin, models):  # TC-033 and NFR-006
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    models.answerer.error = True
    _, events = read_stream(ask(sales, chat_id, "Fibre 100 Mbps price?"))
    assert events[-1] == {"type": "error", "error": "answer_failed"}
    assert [m["sender"] for m in sales.get(f"/api/chats/{chat_id}").json()["messages"]] == ["user"]
    models.answerer.error = False
    text, _ = read_stream(ask(sales, chat_id, "Fibre 100 Mbps price?", retry=True))
    assert text == models.answer
    assert [m["sender"] for m in sales.get(f"/api/chats/{chat_id}").json()["messages"]] == ["user", "agent"]


def test_other_users_chat_is_refused(sales):  # TC-034 and NFR-012
    other = login("other@example.lk")
    chat_id = new_chat(other)
    assert sales.get(f"/api/chats/{chat_id}").status_code == 404
    assert ask(sales, chat_id, "hello").status_code == 404
    assert sales.patch(f"/api/chats/{chat_id}", json={"title": "x"}).status_code == 404
    assert sales.delete(f"/api/chats/{chat_id}").status_code == 404


def test_owner_check_has_no_role_bypass(sales, admin):  # NFR-012 and the week 12 review finding
    """Only the owner sees a chat or a customer. The admin role does not open them either."""
    chat_id = new_chat(sales)
    customer = sales.post("/api/customers", json={"name": "Owner Test (Pvt) Ltd"}).json()
    assert admin.get(f"/api/chats/{chat_id}").status_code == 404
    assert chat_id not in [c["id"] for c in admin.get("/api/chats").json()]
    assert admin.post("/api/chats", json={"customer_id": customer["id"]}).status_code == 404
    assert admin.patch(f"/api/customers/{customer['id']}", json={"notes": "x"}).status_code == 404
    assert admin.delete(f"/api/customers/{customer['id']}").status_code == 404
    assert sales.get(f"/api/customers/{customer['id']}").json()["notes"] == ""


def test_rate_limit(sales, models, monkeypatch):  # ISD-012
    monkeypatch.setattr(config, "MESSAGES_PER_MINUTE", 3)
    models.route = "greeting"
    chat_id = new_chat(sales)
    codes = [ask(sales, chat_id, "hi").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_daily_budget(sales, monkeypatch):  # ISD-011
    monkeypatch.setattr(config, "DAILY_COST_LIMIT_USD", 1.0)
    usage.record({config.ANSWER_MODEL: {"input_tokens": 1_000_000, "output_tokens": 500_000}})
    assert ask(sales, new_chat(sales), "hi").status_code == 503


def test_usage_record_adds_up():  # TC-029 and FR-035
    usage.record({config.ROUTER_MODEL: {"input_tokens": 1000, "output_tokens": 100}})
    usage.record({"models/" + config.ROUTER_MODEL: {"input_tokens": 500, "output_tokens": 50}})
    usage.record({"gemini-answer-test": {"input_tokens": 2000, "output_tokens": 200}})
    with SessionLocal() as db:
        [row] = db.query(UsageCost).all()
    assert (row.tokens_in, row.tokens_out) == (3500, 350)
    expected = (1500 * config.ROUTER_PRICE_IN + 150 * config.ROUTER_PRICE_OUT + 2000 * config.ANSWER_PRICE_IN + 200 * config.ANSWER_PRICE_OUT) / 1e6
    assert abs(row.cost_usd - expected) < 1e-9


def test_feedback_shows_in_admin_list(sales, admin):  # TC-017 and FR-034
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = new_chat(sales)
    _, events = read_stream(ask(sales, chat_id, "Fibre 100 Mbps business package price?"))
    message_id = events[-1]["message_id"]
    assert sales.post(f"/api/messages/{message_id}/feedback", json={"feedback": "down"}).status_code == 200
    [item] = admin.get("/api/admin/feedback/down").json()
    assert item["question"] == "Fibre 100 Mbps business package price?"
    other = login("other@example.lk")
    assert other.post(f"/api/messages/{message_id}/feedback", json={"feedback": "up"}).status_code == 404


def test_search_rename_delete(sales, models):  # TC-020
    models.route = "greeting"
    first, second = new_chat(sales), new_chat(sales)
    read_stream(ask(sales, first, "hello about cloud backup"))
    read_stream(ask(sales, second, "hello about fibre"))
    assert [c["id"] for c in sales.get("/api/chats", params={"q": "cloud"}).json()] == [first]
    assert sales.patch(f"/api/chats/{first}", json={"title": "Cloud meeting"}).json()["title"] == "Cloud meeting"
    assert sales.delete(f"/api/chats/{first}").status_code == 204
    assert [c["id"] for c in sales.get("/api/chats").json()] == [second]
    with SessionLocal() as db:
        assert db.query(Message).filter_by(chat_id=first).count() == 0


def test_customer_link_and_notes(sales):  # TC-021
    customer = sales.post("/api/customers", json={"name": "Test Company (Pvt) Ltd", "notes": "Wants fibre"}).json()
    chat_id = new_chat(sales)
    res = sales.patch(f"/api/chats/{chat_id}", json={"customer_id": customer["id"]})
    assert res.json()["customer_name"] == "Test Company (Pvt) Ltd"
    sales.patch(f"/api/customers/{customer['id']}", json={"notes": "Wants fibre. Call on Monday."})
    detail = sales.get(f"/api/customers/{customer['id']}").json()
    assert detail["notes"].endswith("Monday.") and [c["id"] for c in detail["chats"]] == [chat_id]
    other = login("other@example.lk")
    assert other.get(f"/api/customers/{customer['id']}").status_code == 404
    assert other.patch(f"/api/chats/{new_chat(other)}", json={"customer_id": customer["id"]}).status_code == 404

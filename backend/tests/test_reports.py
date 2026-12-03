"""Usage reports (FR-035 to FR-037, TC-028)."""

from slt_chat_api import config, usage

from .conftest import FIBRE_DOC, login, read_stream, upload


def test_summary(sales, admin, models):
    upload(admin, "Fibre Business Packages.txt", FIBRE_DOC)
    chat_id = sales.post("/api/chats", json={}).json()["id"]
    read_stream(sales.post(f"/api/chats/{chat_id}/messages", json={"text": "Fibre 100 Mbps business package price?"}))
    usage.record({config.ANSWER_MODEL: {"input_tokens": 1000, "output_tokens": 100}})

    manager = login("boss@example.lk", "sales_manager")
    data = manager.get("/api/reports/summary").json()
    assert len(data["weeks"]) == 8
    row = next(r for r in data["chats_per_user"] if r["user"] == "sales")
    assert row["counts"][-1] == 1
    assert data["cost_per_day"][0]["tokens_in"] == 1000
    assert data["top_products"] == [{"title": "Fibre Business Packages.txt", "answers": 1}]
    assert "text" not in str(data["chats_per_user"])  # numbers only, no chat text

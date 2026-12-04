"""Run the answer test set against a running app (TC-008 and NFR-005).

Each line of the question file is one JSON object:

    {"question": "Which fibre packages are there for small businesses?", "must_include": ["100 Mbps"], "expect": "answer"}
    {"question": "What is the price of the satellite package?", "expect": "i_dont_know"}

Run it from backend/ so it uses the backend virtual environment:

    uv run python ../scripts/run_question_set.py --url https://slt-chat.example.lk \
        --email qa@example.lk --questions ../samples/question_set_sample.jsonl --out report.csv

The script asks for the password. It writes one CSV row per question with the
result and the time to the first word (NFR-003). It does not judge meaning.
A QA tester reads every row that failed and marks the final result by hand.
Use a QA account. The questions go through the real LLM and cost tokens.
"""

import argparse
import csv
import getpass
import json
import sys
import time

import httpx

NO_ANSWER = "I don't know"


def ask(client: httpx.Client, question: str) -> tuple[str, list, float | None]:
    chat_id = client.post("/api/chats", json={"title": "QA question set"}).raise_for_status().json()["id"]
    text, sources, first = "", [], None
    start = time.perf_counter()
    with client.stream("POST", f"/api/chats/{chat_id}/messages", json={"text": question}, timeout=120) as res:
        res.raise_for_status()
        for line in res.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            if event["type"] == "text":
                first = first if first is not None else time.perf_counter() - start
                text += event["text"]
            elif event["type"] == "sources":
                sources = event["sources"]
            elif event["type"] == "error":
                text = f"ERROR: {event['error']}"
    client.delete(f"/api/chats/{chat_id}")
    return text, sources, first


def check(case: dict, text: str, sources: list) -> str:
    if text.startswith("ERROR"):
        return "error"
    if case.get("expect") == "i_dont_know":
        return "pass" if text.startswith(NO_ANSWER) else "fail"
    if text.startswith(NO_ANSWER) or not sources:
        return "fail"
    missing = [m for m in case.get("must_include", []) if m.lower() not in text.lower()]
    return "fail" if missing else "pass"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--questions", required=True)
    parser.add_argument("--out", default="question_set_report.csv")
    parser.add_argument("--pause", type=float, default=3.5, help="seconds between questions (stay under the rate limit)")
    args = parser.parse_args()

    with open(args.questions, encoding="utf-8") as f:
        cases = [json.loads(line) for line in f if line.strip()]
    client = httpx.Client(base_url=args.url.rstrip("/"), timeout=30)
    client.post("/api/auth/login", json={"email": args.email, "password": getpass.getpass("Password: ")}).raise_for_status()

    passed, fast = 0, 0
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["n", "question", "result", "first_word_s", "sources", "answer"])
        for n, case in enumerate(cases, 1):
            text, sources, first = ask(client, case["question"])
            result = check(case, text, sources)
            passed += result == "pass"
            fast += first is not None and first <= 3.0
            writer.writerow([n, case["question"], result, f"{first:.2f}" if first else "", " | ".join(s["title"] for s in sources), text])
            print(f"{n:>3} {result:<5} {first or 0:5.2f}s  {case['question'][:70]}")
            time.sleep(args.pause)

    total = len(cases)
    print(f"\nPassed {passed} of {total} ({passed / total:.0%}). Target: 90% (NFR-005).")
    print(f"First word within 3 seconds: {fast} of {total} ({fast / total:.0%}). Target: 95% (NFR-003).")
    print(f"Report: {args.out}")
    sys.exit(0 if passed / total >= 0.9 else 1)


if __name__ == "__main__":
    main()

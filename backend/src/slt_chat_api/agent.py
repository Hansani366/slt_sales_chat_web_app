"""The chat AI agent as a LangGraph graph.

    START -> route -> product or draft -> retrieve -> answer -> END
                   -> greeting or off_topic -> fixed_reply -> END

| Node        | What it does                                         | Model          |
| ----------- | ---------------------------------------------------- | -------------- |
| route       | Sorts the message                                    | ROUTER_MODEL   |
| retrieve    | Finds the closest chunks with pgvector               | EMBEDDING_MODEL|
| answer      | Writes the answer from the chunks only               | ANSWER_MODEL   |
| fixed_reply | Greeting and off-topic replies                       | none           |

The app keeps the full chat in the messages table. The graph gets only the
last HISTORY_LIMIT messages. Long chats used many tokens before (diary week 13).
"""

import re
from datetime import datetime
from typing import TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from . import config, prompts, retriever

ROUTES = ("product", "draft", "greeting", "off_topic")
SHORT_QUESTION_WORDS = 8  # a short follow-up such as "and the second one?" needs the earlier question to search


class ChatState(TypedDict, total=False):
    question: str
    history: list[BaseMessage]
    route: str
    chunks: list[dict]
    answer: str


def text_of(message) -> str:
    content = message.content if hasattr(message, "content") else message
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)


def parse_route(text: str) -> str:
    word = re.sub(r"[^a-z_]", "", text.strip().lower().split()[0]) if text.strip() else ""
    return word if word in ROUTES else "product"  # when unsure, search the knowledge base


def format_date(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d-%m-%Y")


def group_sources(chunks: list[dict]) -> tuple[list[dict], str]:
    """Give each document one number. Return the sources and the <documents> block."""
    sources: list[dict] = []
    numbers: dict[int, int] = {}
    parts: list[str] = []
    for chunk in chunks:
        if chunk["document_id"] not in numbers:
            numbers[chunk["document_id"]] = len(sources) + 1
            sources.append(
                {
                    "n": len(sources) + 1,
                    "document_id": chunk["document_id"],
                    "title": chunk["title"],
                    "url": chunk["url"],
                    "source_type": chunk["source_type"],
                    "updated_at": chunk["updated_at"],
                }
            )
        n = numbers[chunk["document_id"]]
        parts.append(f"[{n}] {chunk['title']} (updated {format_date(chunk['updated_at'])})\n{chunk['content']}")
    return sources, "<documents>\n" + "\n\n".join(parts) + "\n</documents>"


def cited_sources(answer: str, sources: list[dict]) -> list[dict]:
    """Show the sources that the answer cites. Show none for "I don't know"."""
    if answer.startswith("I don't know"):
        return []
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    chosen = [s for s in sources if s["n"] in cited]
    return chosen or sources


def build_graph(router_llm: BaseChatModel, answer_llm: BaseChatModel):
    async def route(state: ChatState) -> dict:
        recent = [m.__class__(content=text_of(m)[:300]) for m in state["history"][-2:]]
        reply = await router_llm.ainvoke([SystemMessage(prompts.ROUTER_PROMPT), *recent, HumanMessage(state["question"])])
        return {"route": parse_route(text_of(reply))}

    async def retrieve(state: ChatState) -> dict:
        query = state["question"]
        if state["route"] == "draft" or len(query.split()) < SHORT_QUESTION_WORDS:
            earlier = [text_of(m) for m in state["history"] if isinstance(m, HumanMessage)]
            if earlier:
                query = f"{earlier[-1]}\n{query}"
        return {"chunks": await retriever.search(query)}

    async def answer(state: ChatState) -> dict:
        has_earlier_answers = any(isinstance(m, AIMessage) for m in state["history"])
        if not state["chunks"] and not (state["route"] == "draft" and has_earlier_answers):
            return {"answer": prompts.NO_ANSWER_REPLY}  # no LLM call: the agent must not guess
        system = prompts.ANSWER_PROMPT + (prompts.DRAFT_PROMPT if state["route"] == "draft" else "")
        _, documents = group_sources(state["chunks"])
        last = HumanMessage(f"{documents}\n\nQuestion: {state['question']}")
        reply = await answer_llm.ainvoke([SystemMessage(system), *state["history"], last])
        return {"answer": text_of(reply).strip()}

    async def fixed_reply(state: ChatState) -> dict:
        text = prompts.GREETING_REPLY if state["route"] == "greeting" else prompts.OFF_TOPIC_REPLY
        return {"answer": text}

    graph = StateGraph(ChatState)
    graph.add_node("route", route)
    graph.add_node("retrieve", retrieve)
    graph.add_node("answer", answer)
    graph.add_node("fixed_reply", fixed_reply)
    graph.add_edge(START, "route")
    graph.add_conditional_edges(
        "route",
        lambda s: s["route"],
        {"product": "retrieve", "draft": "retrieve", "greeting": "fixed_reply", "off_topic": "fixed_reply"},
    )
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", END)
    graph.add_edge("fixed_reply", END)
    return graph.compile()


_graph = None


def make_gemini_models() -> tuple[BaseChatModel, BaseChatModel]:
    from langchain_google_genai import ChatGoogleGenerativeAI

    common = {
        "timeout": config.LLM_TIMEOUT_S,
        "max_retries": 1,
        "google_api_key": config.GOOGLE_API_KEY or None,
        # least thinking: fast first words and lower cost. Gemini 3 models refuse thinking_budget=0.
        "thinking_level": "minimal",
    }
    router_llm = ChatGoogleGenerativeAI(model=config.ROUTER_MODEL, temperature=0, max_output_tokens=20, **common)
    answer_llm = ChatGoogleGenerativeAI(
        model=config.ANSWER_MODEL, temperature=0.2, max_output_tokens=config.MAX_OUTPUT_TOKENS, **common
    )
    return router_llm, answer_llm


def get_graph():
    """Build the graph once. The models are made on first use so the API starts without a key."""
    global _graph
    if _graph is None:
        _graph = build_graph(*make_gemini_models())
    return _graph


def set_models(router_llm: BaseChatModel, answer_llm: BaseChatModel) -> None:
    """Tests use this to put in fake models."""
    global _graph
    _graph = build_graph(router_llm, answer_llm)


def to_history(rows: list[tuple[str, str]]) -> list[BaseMessage]:
    return [HumanMessage(text) if sender == "user" else AIMessage(text) for sender, text in rows]

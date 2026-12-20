"""LangGraph retrieve → generate / refuse flow."""

from __future__ import annotations

import re
from typing import TypedDict

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from gsc_seo_rag import config
from gsc_seo_rag.ingest import get_vectorstore
from gsc_seo_rag.llm import get_chat_model
from gsc_seo_rag.prompts import SYSTEM_PROMPT, USER_PROMPT

SHEET_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("Queries", ("query", "queries", "keyword", "keywords", "search term")),
    ("Pages", ("page", "pages", "url", "urls", "landing")),
    ("Countries", ("country", "countries", "geo", "nation")),
    ("Devices", ("device", "devices", "mobile", "desktop", "tablet")),
    ("Dates", ("date", "dates", "daily", "trend", "over time", "by day")),
    (
        "Search appearance",
        ("search appearance", "rich result", "snippet", "appearance"),
    ),
]


class RagState(TypedDict):
    question: str
    context_docs: list[Document]
    answer: str
    refused: bool


def _format_context(docs: list[Document]) -> str:
    if not docs:
        return "(no documents retrieved)"
    blocks = []
    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", f"chunk-{i}")
        sheet = doc.metadata.get("sheet", "unknown")
        blocks.append(f"[{i}] source={source} sheet={sheet}\n{doc.page_content}")
    return "\n\n".join(blocks)


def _preferred_sheets(question: str) -> list[str]:
    q = question.lower()
    hits = []
    for sheet, terms in SHEET_HINTS:
        if any(term in q for term in terms):
            hits.append(sheet)
    return hits


def _wants_top_rows(question: str) -> bool:
    q = question.lower()
    return bool(
        re.search(r"\b(top|most|highest|best|biggest|largest)\b", q)
    )


def _wants_site_total(question: str) -> bool:
    q = question.lower()
    metric = bool(re.search(r"\b(click|clicks|impression|impressions|ctr|traffic)\b", q))
    totalish = bool(
        re.search(r"\b(total|overall|sum|aggregate|combined|how many)\b", q)
    )
    reportish = "performance report" in q or "export" in q
    return metric and (totalish or reportish)


def _rank_docs(question: str, docs: list[Document]) -> list[Document]:
    preferred = set(_preferred_sheets(question))
    if _wants_site_total(question):
        preferred.update({"overview", "Dates", "Devices"})
    top_bias = _wants_top_rows(question)

    def score(doc: Document) -> tuple:
        sheet = str(doc.metadata.get("sheet", ""))
        row_start = int(doc.metadata.get("row_start") or 9999)
        preferred_hit = 0 if sheet in preferred else 1
        # For "top/most" questions, prefer early rows (GSC exports are click-sorted)
        row_key = row_start if top_bias else 0
        # Keep overview totals ahead of partial daily chunks for sitewide questions
        overview_hit = 0 if sheet == "overview" else 1
        return (preferred_hit, overview_hit, row_key, sheet)

    # Stable unique by source
    seen: set[str] = set()
    unique: list[Document] = []
    for doc in sorted(docs, key=score):
        key = str(doc.metadata.get("source") or id(doc))
        if key in seen:
            continue
        seen.add(key)
        unique.append(doc)
    return unique[: config.RETRIEVE_K]


def retrieve_node(state: RagState) -> dict:
    store = get_vectorstore()
    question = state["question"]
    preferred = _preferred_sheets(question)

    # Pull a wider candidate set, then re-rank with sheet / top-row heuristics
    search_query = question
    if preferred:
        search_query = f"{question}\nFocus on GSC sheet(s): {', '.join(preferred)}"

    candidates = store.similarity_search(search_query, k=max(config.RETRIEVE_K * 4, 16))

    # Also fetch preferred sheets explicitly when possible
    for sheet in preferred:
        try:
            filtered = store.similarity_search(
                question,
                k=config.RETRIEVE_K,
                filter={"sheet": sheet},
            )
            candidates.extend(filtered)
        except Exception:
            # Some Chroma configs reject metadata filters; ranking still helps.
            pass

    # Sitewide totals need the overview chunk and every Dates slice, not a partial top-k.
    if _wants_site_total(question):
        for sheet, k in (("overview", 2), ("Dates", 12), ("Devices", 2)):
            try:
                candidates.extend(
                    store.similarity_search(question, k=k, filter={"sheet": sheet})
                )
            except Exception:
                pass

    docs = _rank_docs(question, candidates)
    if _wants_site_total(question):
        # Allow a slightly wider context so all daily rows can be present for summing.
        docs = _rank_docs_keep(question, candidates, limit=12)
    return {"context_docs": docs}


def _rank_docs_keep(question: str, docs: list[Document], *, limit: int) -> list[Document]:
    preferred = set(_preferred_sheets(question))
    if _wants_site_total(question):
        preferred.update({"overview", "Dates", "Devices"})

    def score(doc: Document) -> tuple:
        sheet = str(doc.metadata.get("sheet", ""))
        row_start = int(doc.metadata.get("row_start") or 9999)
        preferred_hit = 0 if sheet in preferred else 1
        overview_hit = 0 if sheet == "overview" else 1
        return (preferred_hit, overview_hit, row_start, sheet)

    seen: set[str] = set()
    unique: list[Document] = []
    for doc in sorted(docs, key=score):
        key = str(doc.metadata.get("source") or id(doc))
        if key in seen:
            continue
        seen.add(key)
        unique.append(doc)
    return unique[:limit]


def generate_node(state: RagState) -> dict:
    docs = state.get("context_docs") or []
    if not docs:
        return {
            "answer": (
                "I don't have enough information in the ingested GSC export to answer that. "
                "Try a question about queries, pages, countries, devices, or dates in this file."
            ),
            "refused": True,
        }

    llm = get_chat_model()
    prompt = USER_PROMPT.format(
        question=state["question"],
        context=_format_context(docs),
    )
    response = llm.invoke(
        [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
    )
    text = response.content if isinstance(response.content, str) else str(response.content)
    refused = any(
        phrase in text.lower()
        for phrase in (
            "don't have",
            "do not have",
            "not in the",
            "not available in",
            "cannot find",
            "no evidence",
            "insufficient",
        )
    )
    return {"answer": text.strip(), "refused": refused}


def build_graph():
    graph = StateGraph(RagState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("generate", generate_node)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


def ask(question: str) -> dict:
    app = build_graph()
    result = app.invoke(
        {
            "question": question,
            "context_docs": [],
            "answer": "",
            "refused": False,
        }
    )
    return {
        "answer": result["answer"],
        "refused": result["refused"],
        "sources": [
            {
                "source": d.metadata.get("source"),
                "sheet": d.metadata.get("sheet"),
                "preview": d.page_content[:240].replace("\n", " "),
            }
            for d in result.get("context_docs") or []
        ],
    }

"""
GSC SEO Performance Assistant — Week 1 dashboard + Week 2 RAG chat.
Same export powers charts and grounded Q&A.
"""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from gsc_seo_rag import config
from gsc_seo_rag.dashboard import (
    load_workbook_from_bytes,
    property_label_from_filename,
    render_dashboard,
    validate_gsc_sheets,
)
from gsc_seo_rag.graph import ask
from gsc_seo_rag.ingest import chroma_index_ready, ingest_workbook

DEFAULT_EXPORT = Path(
    "/Users/kvelasquez/Projects/gsc-week1-dashboard/data/"
    "antarestech.com-Performance-on-Search-2025-09-14.xlsx"
)

st.set_page_config(
    page_title="GSC SEO Performance Assistant",
    page_icon="🔎",
    layout="wide",
)


def chroma_ready() -> bool:
    return chroma_index_ready()


def file_fingerprint(data: bytes, name: str) -> str:
    digest = hashlib.sha256(data).hexdigest()[:16]
    return f"{name}:{digest}"


def ensure_workbook_on_disk(name: str, data: bytes) -> Path:
    """Persist upload (or cached bytes) so the RAG ingest path can read it."""
    cache_dir = config.ROOT / "data" / "raw"
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / Path(name).name
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
    return path


SUGGESTED_PROMPTS = (
    "Which queries drove the most clicks?",
    "Which pages have high impressions but low CTR?",
    "Are there country or device gaps worth noting?",
    "What was performance in January 2020?",
)


def _inject_chat_styles() -> None:
    st.markdown(
        """
        <style>
          .rag-panel-marker { display: none; }
          .rag-thread-marker { display: none; }

          /* Dark messenger panel only — do not match ancestor page blocks */
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker) {
            border: 1px solid #2a2a32 !important;
            border-radius: 18px !important;
            background: #101014 !important;
            padding: 0 !important;
            overflow: hidden !important;
            gap: 0 !important;
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.16);
          }

          .rag-chat-header {
            display: flex;
            flex-direction: column;
            align-items: flex-start;
            gap: 0.2rem;
            padding: 0.95rem 1.1rem 0.85rem;
            border-bottom: 1px solid #2a2a32;
            background: #16161c;
            margin: 0;
          }
          .rag-chat-title {
            font-size: 1rem;
            font-weight: 650;
            color: #f5f5f7;
            letter-spacing: -0.01em;
            line-height: 1.25;
          }
          .rag-chat-meta {
            font-size: 0.75rem;
            color: #9a9aa3;
            line-height: 1.35;
          }
          .rag-empty-wrap {
            min-height: 340px;
            height: 340px;
            display: flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            padding: 1rem;
            box-sizing: border-box;
          }
          .rag-empty {
            border: 1px dashed #3a3a44;
            border-radius: 14px;
            padding: 1.1rem 1.15rem;
            color: #b4b4be;
            font-size: 0.9rem;
            line-height: 1.45;
            background: #1a1a22;
            text-align: center;
            max-width: 22rem;
          }
          .rag-row {
            display: flex;
            width: 100%;
            margin: 0.65rem 0;
            height: auto !important;
            overflow: visible !important;
          }
          .rag-row.user { justify-content: flex-end; }
          .rag-row.assistant { justify-content: flex-start; }
          .rag-bubble {
            max-width: 92%;
            padding: 0.85rem 1rem;
            font-size: 0.95rem;
            line-height: 1.55;
            word-wrap: break-word;
            overflow-wrap: anywhere;
            word-break: break-word;
            white-space: normal;
            height: auto !important;
            max-height: none !important;
            overflow: visible !important;
          }
          .rag-bubble.user {
            background: #3d6fff;
            color: #ffffff;
            border-radius: 18px 18px 5px 18px;
          }
          .rag-bubble.assistant {
            background: #3a3a46;
            color: #f7f7fa;
            border-radius: 18px 18px 18px 5px;
          }
          .rag-bubble.assistant strong {
            color: #ffffff;
          }
          .rag-bubble.assistant.refused {
            background: #3a2a1c;
            color: #ffd7a8;
          }
          .rag-bubble.loading {
            background: #2a2a32;
            color: #c7c7d0;
            min-width: 7.5rem;
            text-align: center;
            font-size: 0.85rem;
          }
          .rag-loading-wrap {
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 1.25rem 0 0.5rem;
            width: 100%;
          }
          .rag-dot {
            display: inline-block;
            width: 7px;
            height: 7px;
            margin: 0 3px;
            border-radius: 50%;
            background: #8e8e93;
            animation: rag-bounce 1.2s infinite ease-in-out;
          }
          .rag-dot:nth-child(2) { animation-delay: 0.15s; }
          .rag-dot:nth-child(3) { animation-delay: 0.3s; }
          @keyframes rag-bounce {
            0%, 80%, 100% { transform: translateY(0); opacity: 0.45; }
            40% { transform: translateY(-4px); opacity: 1; }
          }
          .rag-sources {
            margin-top: 0.55rem;
            padding-top: 0.45rem;
            border-top: 1px solid rgba(255,255,255,0.12);
            font-size: 0.72rem;
            color: #c4c4cc;
            line-height: 1.35;
          }
          .rag-bubble code {
            background: rgba(255,255,255,0.08);
            padding: 0.05rem 0.3rem;
            border-radius: 4px;
            font-size: 0.85em;
          }

          /* Thread + composer sit inside the dark panel */
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            [data-testid="stVerticalBlock"] {
            background: #101014 !important;
          }
          /* Fixed-height message thread must scroll — never force overflow visible here */
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-thread-marker) {
            background: #101014 !important;
            padding: 1.05rem 1rem 1.15rem !important;
            overflow-y: auto !important;
            overflow-x: hidden !important;
            scrollbar-width: thin;
            scrollbar-color: #5c5c68 #101014;
          }
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            .rag-empty-wrap {
            min-height: 320px;
            height: 320px;
          }
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            [data-testid="stForm"] {
            background: #16161c !important;
            border: none !important;
            border-top: 1px solid #2a2a32 !important;
            border-radius: 0 !important;
            padding: 0.75rem 0.9rem 0.85rem !important;
            margin: 0 !important;
          }
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            [data-testid="stTextInputField"] {
            background: #1c1c24 !important;
            color: #f5f5f7 !important;
            border: 1px solid #34343e !important;
            border-radius: 12px !important;
            min-height: 42px !important;
          }
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            [data-testid="stTextInputField"]::placeholder {
            color: #8b8b96 !important;
          }
          div[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .rag-panel-marker)
            [data-testid="stFormSubmitButton"] button {
            min-height: 42px !important;
            border-radius: 12px !important;
            background: #3d6fff !important;
            border: none !important;
            color: #fff !important;
            font-weight: 600 !important;
          }
          /* Bubbles can grow; the thread container (not these wrappers) owns scrolling */
          div[data-testid="stMarkdownContainer"]:has(.rag-bubble),
          div[data-testid="stMarkdownContainer"]:has(.rag-row) {
            overflow: visible !important;
            height: auto !important;
          }
          .rag-status {
            font-size: 0.85rem;
            color: #374151;
            margin: 0.35rem 0 0.75rem;
          }
          .rag-status.ok { color: #047857; }
          .rag-status.warn { color: #b45309; }
          .rag-status.muted { color: #6b7280; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _text_to_bubble_html(text: str) -> str:
    """Escape and lightly format markdown-ish text for inside a bubble."""
    safe = html.escape(text.strip())
    safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
    safe = re.sub(r"`([^`]+)`", r"<code>\1</code>", safe)
    # Keep list-ish lines readable inside the bubble
    lines = safe.split("\n")
    rendered: list[str] = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^(\d+\.|[-•])\s+", stripped):
            rendered.append(
                f'<div style="margin:0.35rem 0 0.15rem 0.2rem">{line}</div>'
            )
        elif stripped == "":
            rendered.append('<div style="height:0.55rem"></div>')
        else:
            rendered.append(
                f'<div style="margin:0.12rem 0">{line}</div>'
            )
    return "".join(rendered)


def _queue_prompt(prompt: str) -> None:
    prompt = prompt.strip()
    if not prompt or st.session_state.get("rag_pending"):
        return
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.rag_pending = prompt


def _resolve_pending_if_any() -> None:
    pending = st.session_state.get("rag_pending")
    if not pending:
        return
    result = ask(pending)
    prefix = "Not in this export.\n\n" if result["refused"] else ""
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": f"{prefix}{result['answer']}",
            "sources": result["sources"],
            "refused": result["refused"],
        }
    )
    st.session_state.rag_pending = None


def _render_message_bubble(message: dict) -> None:
    role = message["role"]
    refused = bool(message.get("refused"))
    body = _text_to_bubble_html(message["content"])
    if role == "user":
        st.markdown(
            f'<div class="rag-row user"><div class="rag-bubble user">{body}</div></div>',
            unsafe_allow_html=True,
        )
        return

    cls = "rag-bubble assistant refused" if refused else "rag-bubble assistant"
    sources = message.get("sources") or []
    source_html = ""
    if sources:
        bits = " · ".join(
            html.escape(f"[{s.get('sheet')}] {s.get('source')}") for s in sources[:4]
        )
        source_html = f'<div class="rag-sources">{bits}</div>'
    st.markdown(
        f'<div class="rag-row assistant"><div class="{cls}">{body}{source_html}</div></div>',
        unsafe_allow_html=True,
    )


def render_ask_tab(workbook_path: Path, source_label: str) -> None:
    _inject_chat_styles()

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "rag_pending" not in st.session_state:
        st.session_state.rag_pending = None

    indexed_fp = st.session_state.get("rag_indexed_fp")
    current_fp = st.session_state.get("workbook_fp")
    index_ok = chroma_ready() and indexed_fp == current_fp
    pending = bool(st.session_state.rag_pending)

    left, right = st.columns([0.95, 1.35], gap="large")

    with left:
        st.markdown("##### Performance Q&A")
        st.caption(
            f"Grounded answers from `{source_label}` — same file as the Dashboard."
        )

        if index_ok:
            st.markdown(
                '<div class="rag-status ok">Ready to chat — index matches this export.</div>',
                unsafe_allow_html=True,
            )
        elif chroma_ready():
            st.markdown(
                '<div class="rag-status warn">Index may be from another file — re-index before demos.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="rag-status muted">Index this export once, then ask performance questions.</div>',
                unsafe_allow_html=True,
            )

        st.caption(
            f"Models · chat `{config.OPENROUTER_CHAT_MODEL}` · "
            f"embed `{config.OPENROUTER_EMBEDDING_MODEL}`"
        )

        if st.button(
            "Index / re-index for chat",
            type="primary",
            use_container_width=True,
            disabled=pending,
        ):
            st.session_state.rag_indexing = True
            st.rerun()

        if st.session_state.get("rag_indexing"):
            placeholder = st.empty()
            placeholder.markdown(
                '<div class="rag-status muted">Indexing export…</div>',
                unsafe_allow_html=True,
            )
            try:
                count = ingest_workbook(workbook_path, reset=True)
                st.session_state.rag_indexed_fp = current_fp
                st.session_state.messages = []
                st.session_state.rag_pending = None
                st.session_state.rag_index_note = f"Indexed {count} chunks"
            except Exception as exc:  # noqa: BLE001 - surface friendly ingest errors
                st.session_state.rag_index_error = (
                    "Couldn’t rebuild the chat index. "
                    "Refresh the page and try Index again. "
                    f"({type(exc).__name__}: {exc})"
                )
            finally:
                st.session_state.rag_indexing = False
                placeholder.empty()
            st.rerun()

        if st.session_state.get("rag_index_error"):
            st.error(st.session_state.pop("rag_index_error"))

        if st.session_state.get("rag_index_note"):
            st.caption(st.session_state.pop("rag_index_note"))

        st.markdown("**Suggested questions**")
        for i, suggestion in enumerate(SUGGESTED_PROMPTS):
            if st.button(
                suggestion,
                key=f"suggest_{i}",
                use_container_width=True,
                disabled=(not chroma_ready()) or pending,
            ):
                _queue_prompt(suggestion)
                st.rerun()

        if st.session_state.messages and st.button(
            "Clear conversation",
            use_container_width=True,
            disabled=pending,
        ):
            st.session_state.messages = []
            st.session_state.rag_pending = None
            st.rerun()

    with right:
        with st.container(border=True):
            st.markdown('<div class="rag-panel-marker"></div>', unsafe_allow_html=True)
            st.markdown(
                """
                <div class="rag-chat-header">
                  <div class="rag-chat-title">Ask about performance</div>
                  <div class="rag-chat-meta">Answers from your export · says when it doesn’t know</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if not chroma_ready():
                st.markdown(
                    '<div class="rag-empty-wrap"><div class="rag-empty">'
                    "Index the export on the left to unlock chat."
                    "</div></div>",
                    unsafe_allow_html=True,
                )
            else:
                # Scrollable thread so long answers stay readable inside the panel
                thread = st.container(height=560, border=False)
                with thread:
                    st.markdown(
                        '<div class="rag-thread-marker"></div>',
                        unsafe_allow_html=True,
                    )
                    if not st.session_state.messages and not pending:
                        st.markdown(
                            '<div class="rag-empty-wrap"><div class="rag-empty">'
                            "Ask about queries, pages, CTR opportunities, countries, "
                            "or devices. Answers stay grounded in the ingested export."
                            "</div></div>",
                            unsafe_allow_html=True,
                        )
                    for message in st.session_state.messages:
                        _render_message_bubble(message)

                    if pending:
                        # Paint centered loading in the thread, then resolve (no extra icons)
                        st.markdown(
                            """
                            <div class="rag-loading-wrap">
                              <div class="rag-bubble loading">
                                <span class="rag-dot"></span>
                                <span class="rag-dot"></span>
                                <span class="rag-dot"></span>
                                <div style="margin-top:0.45rem">Thinking…</div>
                              </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        _resolve_pending_if_any()
                        st.rerun()

                with st.form("rag_chat_form", clear_on_submit=True):
                    in_col, send_col = st.columns([5.2, 1.15], vertical_alignment="center")
                    with in_col:
                        prompt = st.text_input(
                            "Message",
                            placeholder="Ask an SEO performance question…",
                            label_visibility="collapsed",
                            disabled=pending,
                        )
                    with send_col:
                        sent = st.form_submit_button(
                            "Send",
                            type="primary",
                            use_container_width=True,
                            disabled=pending,
                        )
                if sent and prompt.strip():
                    _queue_prompt(prompt)
                    st.rerun()


def main() -> None:
    st.title("GSC SEO Performance Assistant")
    st.caption(
        "Week 1 charts + Week 2 RAG on the same Google Search Console export — "
        "see the data, then ask grounded questions."
    )

    with st.sidebar:
        st.header("Dataset")
        use_demo = st.checkbox(
            "Use local Antares demo export",
            value=DEFAULT_EXPORT.exists(),
            help="Preloads the Week 1 antarestech.com Performance on Search workbook.",
        )
        uploaded = st.file_uploader(
            "Or upload a GSC export",
            type=["xlsx", "xls"],
            help=(
                "Performance on Search Excel from Google Search Console "
                "(Queries, Pages, Countries, Devices, Dates, Filters)."
            ),
        )

        workbook_bytes: bytes | None = None
        source_name: str | None = None
        workbook_path: Path | None = None

        if uploaded is not None:
            workbook_bytes = uploaded.getvalue()
            source_name = uploaded.name
            workbook_path = ensure_workbook_on_disk(source_name, workbook_bytes)
        elif use_demo and DEFAULT_EXPORT.exists():
            workbook_path = DEFAULT_EXPORT
            workbook_bytes = DEFAULT_EXPORT.read_bytes()
            source_name = DEFAULT_EXPORT.name
        else:
            st.info("Upload a GSC `.xlsx` or enable the local demo export.")
            st.stop()

        try:
            sheets = load_workbook_from_bytes(workbook_bytes)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not read that Excel file: {exc}")
            st.stop()

        missing = validate_gsc_sheets(sheets)
        if missing:
            st.error(
                "This workbook doesn’t look like a GSC Performance on Search export. "
                f"Missing sheet(s): {', '.join(missing)}"
            )
            st.stop()

        st.session_state.workbook_fp = file_fingerprint(workbook_bytes, source_name)

        queries = sheets["Queries"]
        pages = sheets["Pages"]
        countries = sheets["Countries"]
        dates = sheets["Dates"].copy()
        filters_meta = sheets["Filters"]

        meta = {row["Filter"]: row["Value"] for _, row in filters_meta.iterrows()}
        date_label = meta.get("Date", "Unknown range")
        search_type = meta.get("Search type", "Web")
        property_name = property_label_from_filename(source_name)

        st.write(f"**File:** {source_name}")
        st.write(f"**Property:** {property_name}")
        st.write(f"Queries: {len(queries):,} · Pages: {len(pages):,}")
        st.write(f"Countries: {len(countries):,} · Days: {len(dates):,}")
        if chroma_ready():
            st.success("RAG index present")
        else:
            st.caption("RAG index: not built yet (use Ask tab)")

        st.divider()
        st.header("Dashboard filters")
        dates["Date"] = pd.to_datetime(dates["Date"])
        min_date = dates["Date"].min().date()
        max_date = dates["Date"].max().date()
        date_range = st.date_input(
            "Date range (time series & overview)",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        top_n = st.slider(
            "Top N for rankings charts", min_value=5, max_value=50, value=15, step=5
        )
        query_search = st.text_input("Search queries", placeholder="e.g. autotune")
        page_search = st.text_input("Search pages", placeholder="e.g. /products/")
        country_search = st.text_input("Search countries", placeholder="e.g. United")

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date, end_date = min_date, max_date

    tab_dash, tab_ask = st.tabs(["Dashboard", "Ask (RAG)"])

    with tab_dash:
        render_dashboard(
            sheets,
            property_name=property_name,
            search_type=search_type,
            date_label=date_label,
            top_n=top_n,
            query_search=query_search,
            page_search=page_search,
            country_search=country_search,
            start_date=start_date,
            end_date=end_date,
        )

    with tab_ask:
        assert workbook_path is not None
        render_ask_tab(workbook_path, source_name)


if __name__ == "__main__":
    main()

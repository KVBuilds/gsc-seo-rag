"""OpenRouter-backed chat + embeddings (OpenAI-compatible)."""

from __future__ import annotations

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from gsc_seo_rag import config


def default_headers() -> dict[str, str]:
    return {
        "HTTP-Referer": config.OPENROUTER_HTTP_REFERER,
        "X-Title": config.OPENROUTER_APP_TITLE,
    }


def get_chat_model() -> ChatOpenAI:
    config.require_api_key()
    return ChatOpenAI(
        model=config.OPENROUTER_CHAT_MODEL,
        api_key=config.OPENROUTER_API_KEY,
        base_url=config.OPENROUTER_BASE_URL,
        temperature=0,
        default_headers=default_headers(),
    )


def get_embeddings() -> OpenAIEmbeddings:
    config.require_api_key()
    return OpenAIEmbeddings(
        model=config.OPENROUTER_EMBEDDING_MODEL,
        api_key=config.OPENROUTER_API_KEY,
        base_url=config.OPENROUTER_BASE_URL,
        check_embedding_ctx_length=False,
        default_headers=default_headers(),
    )

"""Environment and path configuration."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_CHAT_MODEL = os.getenv("OPENROUTER_CHAT_MODEL", "openai/gpt-4o-mini")
OPENROUTER_EMBEDDING_MODEL = os.getenv(
    "OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small"
)
OPENROUTER_HTTP_REFERER = os.getenv(
    "OPENROUTER_HTTP_REFERER", "https://github.com/KVBuilds/gsc-seo-rag"
)
OPENROUTER_APP_TITLE = os.getenv("OPENROUTER_APP_TITLE", "GSC SEO Performance Assistant")

CHROMA_ROOT = ROOT / "data" / "chroma"
CHROMA_ACTIVE_FILE = CHROMA_ROOT / ".active"
# Back-compat alias; prefer get_active_chroma_dir() in ingest/graph.
CHROMA_DIR = CHROMA_ROOT
COLLECTION_NAME = "gsc_seo_performance"

# Rows per chunk for tabular sheets (headers preserved in each chunk)
ROWS_PER_CHUNK = 20
RETRIEVE_K = 6


def require_api_key() -> str:
    if not OPENROUTER_API_KEY:
        raise SystemExit(
            "Missing OPENROUTER_API_KEY. Copy .env.example to .env and add your key."
        )
    return OPENROUTER_API_KEY

"""Load GSC Performance on Search workbooks into Chroma."""

from __future__ import annotations

import gc
import re
import shutil
import time
from pathlib import Path

import pandas as pd
from langchain_chroma import Chroma
from langchain_core.documents import Document

from gsc_seo_rag import config
from gsc_seo_rag.llm import get_embeddings

METRIC_SHEETS = (
    "Queries",
    "Pages",
    "Countries",
    "Devices",
    "Search appearance",
    "Dates",
)


def _safe_str(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def extract_date_window(sheets: dict[str, pd.DataFrame]) -> str:
    """Best-effort date window from Filters or Dates sheets."""
    filters = sheets.get("Filters")
    if filters is not None and not filters.empty:
        blob = " ".join(
            _safe_str(v) for v in filters.astype(str).to_numpy().ravel().tolist()
        )
        # Common GSC export phrasing
        match = re.search(
            r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}).{0,40}?(\d{4}[-/]\d{1,2}[-/]\d{1,2})",
            blob,
        )
        if match:
            return f"{match.group(1)} to {match.group(2)}"
        # Fallback: dump first few filter cells
        preview = "; ".join(
            _safe_str(v)
            for v in filters.astype(str).to_numpy().ravel().tolist()[:8]
            if _safe_str(v)
        )
        if preview:
            return preview

    dates = sheets.get("Dates")
    if dates is not None and "Date" in dates.columns and not dates.empty:
        series = pd.to_datetime(dates["Date"], errors="coerce").dropna()
        if not series.empty:
            return f"{series.min().date()} to {series.max().date()}"
    return "unknown"


def property_label_from_path(path: Path) -> str:
    stem = path.stem
    if "-Performance-on-Search" in stem:
        return stem.split("-Performance-on-Search")[0]
    return stem


def load_workbook(path: Path) -> dict[str, pd.DataFrame]:
    xl = pd.ExcelFile(path)
    return {name: pd.read_excel(xl, sheet_name=name) for name in xl.sheet_names}


def _format_row(row: pd.Series) -> str:
    parts = []
    for col, val in row.items():
        text = _safe_str(val)
        if text:
            parts.append(f"{col}: {text}")
    return " | ".join(parts)


def dataframe_to_documents(
    sheet_name: str,
    df: pd.DataFrame,
    *,
    property_name: str,
    date_window: str,
    rows_per_chunk: int = config.ROWS_PER_CHUNK,
) -> list[Document]:
    if df.empty:
        return []

    docs: list[Document] = []
    columns = ", ".join(str(c) for c in df.columns)
    total = len(df)

    for start in range(0, total, rows_per_chunk):
        chunk = df.iloc[start : start + rows_per_chunk]
        lines = [_format_row(row) for _, row in chunk.iterrows()]
        body = "\n".join(lines)
        text = (
            f"Property: {property_name}\n"
            f"Export date window: {date_window}\n"
            f"Sheet: {sheet_name}\n"
            f"Columns: {columns}\n"
            f"Rows {start + 1}-{start + len(chunk)} of {total}:\n"
            f"{body}"
        )
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "sheet": sheet_name,
                    "property": property_name,
                    "date_window": date_window,
                    "row_start": start + 1,
                    "row_end": start + len(chunk),
                    "source": f"{sheet_name}:{start + 1}-{start + len(chunk)}",
                },
            )
        )
    return docs


def notes_to_documents(
    notes_path: Path,
    *,
    property_name: str,
    date_window: str,
) -> list[Document]:
    text = notes_path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    return [
        Document(
            page_content=(
                f"Property: {property_name}\n"
                f"Export date window: {date_window}\n"
                f"Sheet: audit_notes\n"
                f"{text}"
            ),
            metadata={
                "sheet": "audit_notes",
                "property": property_name,
                "date_window": date_window,
                "source": notes_path.name,
            },
        )
    ]


def _weighted_position(df: pd.DataFrame) -> float:
    if df.empty or float(df["Impressions"].sum()) == 0:
        return 0.0
    return float((df["Position"] * df["Impressions"]).sum() / df["Impressions"].sum())


def overview_document(
    sheets: dict[str, pd.DataFrame],
    *,
    property_name: str,
    date_window: str,
) -> Document | None:
    """
    Sitewide totals computed from the Dates sheet.

    GSC query/page tables are top-N slices, so summing those sheets is not the
    report total. Dates (and Devices/Countries) cover the full export window.
    """
    dates = sheets.get("Dates")
    if dates is None or dates.empty or "Clicks" not in dates.columns:
        return None

    clicks = int(dates["Clicks"].sum())
    impressions = int(dates["Impressions"].sum())
    ctr = (clicks / impressions) if impressions else 0.0
    position = _weighted_position(dates)

    device_lines = []
    devices = sheets.get("Devices")
    if devices is not None and not devices.empty:
        for _, row in devices.iterrows():
            device_lines.append(
                f"{row.get('Device')}: clicks={int(row.get('Clicks') or 0)}, "
                f"impressions={int(row.get('Impressions') or 0)}"
            )

    text = (
        f"Property: {property_name}\n"
        f"Export date window: {date_window}\n"
        f"Sheet: overview\n"
        f"Sitewide totals calculated from the Dates sheet for the full export window.\n"
        f"Do not treat Queries or Pages row sums as the site total — those sheets are top-N slices.\n"
        f"Total clicks: {clicks}\n"
        f"Total impressions: {impressions}\n"
        f"Overall CTR: {ctr:.4f}\n"
        f"Impression-weighted average position: {position:.2f}\n"
        f"Days in export: {len(dates)}\n"
    )
    if device_lines:
        text += "Device split:\n" + "\n".join(device_lines) + "\n"

    return Document(
        page_content=text,
        metadata={
            "sheet": "overview",
            "property": property_name,
            "date_window": date_window,
            "row_start": 1,
            "row_end": 1,
            "source": "overview:totals",
        },
    )


def build_documents(
    workbook_path: Path,
    notes_path: Path | None = None,
) -> list[Document]:
    sheets = load_workbook(workbook_path)
    property_name = property_label_from_path(workbook_path)
    date_window = extract_date_window(sheets)

    docs: list[Document] = []
    overview = overview_document(
        sheets, property_name=property_name, date_window=date_window
    )
    if overview is not None:
        docs.append(overview)

    for name in METRIC_SHEETS:
        if name in sheets:
            docs.extend(
                dataframe_to_documents(
                    name,
                    sheets[name],
                    property_name=property_name,
                    date_window=date_window,
                )
            )

    # Keep Filters as a small context doc
    if "Filters" in sheets and not sheets["Filters"].empty:
        docs.extend(
            dataframe_to_documents(
                "Filters",
                sheets["Filters"],
                property_name=property_name,
                date_window=date_window,
                rows_per_chunk=50,
            )
        )

    if notes_path and notes_path.exists():
        docs.extend(
            notes_to_documents(
                notes_path,
                property_name=property_name,
                date_window=date_window,
            )
        )

    if not docs:
        raise ValueError(f"No documents produced from {workbook_path}")
    return docs


def get_active_chroma_dir() -> Path:
    """Return the current on-disk Chroma persist directory."""
    config.CHROMA_ROOT.mkdir(parents=True, exist_ok=True)
    if config.CHROMA_ACTIVE_FILE.exists():
        rel = config.CHROMA_ACTIVE_FILE.read_text(encoding="utf-8").strip()
        if rel:
            path = config.CHROMA_ROOT / rel
            if path.exists():
                return path
    # Legacy flat layout or first run
    return config.CHROMA_ROOT


def set_active_chroma_dir(path: Path) -> None:
    config.CHROMA_ROOT.mkdir(parents=True, exist_ok=True)
    rel = path.name if path.parent == config.CHROMA_ROOT else str(path)
    config.CHROMA_ACTIVE_FILE.write_text(rel, encoding="utf-8")


def chroma_index_ready() -> bool:
    active = get_active_chroma_dir()
    if not active.exists():
        return False
    # New-layout run dirs or legacy sqlite in root
    if any(active.glob("chroma.sqlite3")):
        return True
    if any(active.iterdir()):
        return True
    return False


def new_chroma_dir() -> Path:
    """Fresh persist dir so re-index never writes into a locked SQLite file."""
    import uuid

    config.CHROMA_ROOT.mkdir(parents=True, exist_ok=True)
    path = config.CHROMA_ROOT / f"run_{uuid.uuid4().hex[:10]}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_vectorstore(*, create: bool = False, persist_directory: Path | None = None) -> Chroma:
    persist = persist_directory or get_active_chroma_dir()
    persist.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=config.COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(persist),
    )


def ingest_workbook(
    workbook_path: Path,
    notes_path: Path | None = None,
    *,
    reset: bool = True,
) -> int:
    """
    Chunk + embed the GSC export into Chroma for chat.

    This re-processes the selected workbook (demo file or upload) into the
    vector index. On reset, writes to a *new* folder so Streamlit's open
    Chroma handle cannot mark the DB readonly.
    """
    workbook_path = workbook_path.expanduser().resolve()
    if not workbook_path.exists():
        raise FileNotFoundError(workbook_path)

    docs = build_documents(
        workbook_path,
        notes_path.expanduser().resolve() if notes_path else None,
    )

    if reset:
        persist = new_chroma_dir()
    else:
        persist = get_active_chroma_dir()

    store = get_vectorstore(create=True, persist_directory=persist)
    batch_size = 32
    for i in range(0, len(docs), batch_size):
        store.add_documents(docs[i : i + batch_size])

    set_active_chroma_dir(persist)
    # Best-effort cleanup of older run dirs (ignore locked ones)
    _cleanup_old_runs(keep=persist)
    return len(docs)


def _cleanup_old_runs(*, keep: Path, keep_last: int = 2) -> None:
    runs = sorted(
        [p for p in config.CHROMA_ROOT.glob("run_*") if p.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for path in runs:
        if path == keep:
            continue
        # Keep a couple recent runs; drop the rest when unlocked
        if keep_last > 0:
            keep_last -= 1
            continue
        shutil.rmtree(path, ignore_errors=True)
    gc.collect()
    time.sleep(0.05)

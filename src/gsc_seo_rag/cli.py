"""CLI: ingest a GSC export, then chat with grounded answers."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from gsc_seo_rag import config
from gsc_seo_rag.graph import ask
from gsc_seo_rag.ingest import ingest_workbook

app = typer.Typer(
    add_completion=False,
    help="GSC SEO Performance Assistant — Week 2 RAG CLI",
)
console = Console()

DEFAULT_EXPORT = Path(
    "/Users/kvelasquez/Projects/gsc-week1-dashboard/data/"
    "antarestech.com-Performance-on-Search-2025-09-14.xlsx"
)


@app.command()
def ingest(
    workbook: Path = typer.Argument(
        DEFAULT_EXPORT,
        help="Path to GSC Performance on Search .xlsx export",
    ),
    notes: Optional[Path] = typer.Option(
        None,
        "--notes",
        help="Optional markdown/text audit notes to include in the corpus",
    ),
    keep: bool = typer.Option(
        False,
        "--keep",
        help="Append to existing Chroma store instead of resetting",
    ),
) -> None:
    """Chunk + embed a GSC workbook into local Chroma."""
    console.print(Panel.fit("Ingesting GSC export → Chroma", title="ingest"))
    console.print(f"Workbook: {workbook}")
    if notes:
        console.print(f"Notes:   {notes}")
    console.print(
        f"Embed model: {config.OPENROUTER_EMBEDDING_MODEL} via OpenRouter"
    )

    count = ingest_workbook(workbook, notes, reset=not keep)
    console.print(
        f"[green]Indexed {count} chunks[/green] → {config.CHROMA_DIR}"
    )


@app.command()
def chat(
    question: Optional[str] = typer.Option(
        None,
        "--question",
        "-q",
        help="Ask a single question and exit (non-interactive)",
    ),
) -> None:
    """Ask SEO questions against the ingested Chroma index."""
    if not config.CHROMA_DIR.exists() or not any(config.CHROMA_DIR.iterdir()):
        console.print(
            "[red]No Chroma index found.[/red] Run: "
            "[bold]python -m gsc_seo_rag.cli ingest[/bold]"
        )
        raise typer.Exit(code=1)

    console.print(
        Panel.fit(
            f"Chat model: {config.OPENROUTER_CHAT_MODEL}\n"
            "Type a question (or 'exit' / 'quit').",
            title="GSC SEO RAG",
        )
    )

    if question:
        _print_answer(question)
        return

    while True:
        try:
            q = console.input("[bold cyan]You>[/bold cyan] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\nBye.")
            break
        if not q:
            continue
        if q.lower() in {"exit", "quit", "q"}:
            console.print("Bye.")
            break
        _print_answer(q)


def _print_answer(question: str) -> None:
    with console.status("Retrieving + generating..."):
        result = ask(question)
    label = "refused" if result["refused"] else "answer"
    console.print(Panel(Markdown(result["answer"]), title=label))
    if result["sources"]:
        console.print("[dim]Sources:[/dim]")
        for s in result["sources"][: config.RETRIEVE_K]:
            console.print(
                f"  • [{s.get('sheet')}] {s.get('source')} — {s.get('preview')}…"
            )


@app.command("ask")
def ask_once(
    question: str = typer.Argument(..., help="Question to ask"),
) -> None:
    """Alias for a one-shot question."""
    chat(question=question)


if __name__ == "__main__":
    app()

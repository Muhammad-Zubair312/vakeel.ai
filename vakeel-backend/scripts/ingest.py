#!/usr/bin/env python
"""CLI for running the Vakeel.ai ingestion pipeline.

Usage:
    python scripts/ingest.py --source courtlistener --type bia --limit 200
    python scripts/ingest.py --source courtlistener --type circuit --limit 200
    python scripts/ingest.py --source uscis --url https://www.uscis.gov/policy-manual/...
    python scripts/ingest.py --source pdf --path ./data/immigration_docs/
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import chromadb
import click
from neo4j import AsyncGraphDatabase
from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

# Allow `python scripts/ingest.py` to find the `app` package when run
# directly (not installed as a package).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.ingestion.models import IngestSummary  # noqa: E402
from app.ingestion.pipeline import IngestionPipeline  # noqa: E402

console = Console()


@click.command()
@click.option(
    "--source",
    type=click.Choice(["courtlistener", "uscis", "pdf"]),
    required=True,
    help="Where to ingest documents from.",
)
@click.option(
    "--type",
    "doc_type",
    default=None,
    help="courtlistener: 'bia' | 'circuit'. pdf: any label (e.g. 'ina_statute').",
)
@click.option("--limit", default=200, show_default=True, help="Max documents to pull from CourtListener.")
@click.option("--path", "pdf_path", default=None, type=click.Path(exists=True), help="PDF file or directory (--source pdf).")
@click.option("--url", default=None, help="Policy Manual page URL (--source uscis).")
def main(source: str, doc_type: Optional[str], limit: int, pdf_path: Optional[str], url: Optional[str]) -> None:
    """Ingest US immigration legal documents into the Vakeel.ai knowledge graph."""
    asyncio.run(_run(source=source, doc_type=doc_type, limit=limit, pdf_path=pdf_path, url=url))


async def _run(
    source: str, doc_type: Optional[str], limit: int, pdf_path: Optional[str], url: Optional[str]
) -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI, auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD)
    )
    chroma_client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)

    pipeline = IngestionPipeline(driver=driver, chroma_client=chroma_client, settings=settings)
    summary = IngestSummary()

    try:
        if source == "courtlistener":
            await _ingest_courtlistener(pipeline, doc_type, limit, summary)
        elif source == "uscis":
            await _ingest_uscis(pipeline, url, summary)
        elif source == "pdf":
            await _ingest_pdf_path(pipeline, pdf_path, doc_type, summary)
    finally:
        await pipeline.aclose()
        await driver.close()

    _print_summary(summary)

    if summary.errors:
        raise SystemExit(1)


def _progress() -> Progress:
    return Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
    )


async def _ingest_courtlistener(
    pipeline: IngestionPipeline, doc_type: Optional[str], limit: int, summary: IngestSummary
) -> None:
    if doc_type == "circuit":
        opinions = await pipeline.courtlistener.search_immigration_opinions(limit=limit)
    else:
        opinions = await pipeline.courtlistener.get_bia_precedent_decisions(limit=limit)

    with _progress() as progress:
        task = progress.add_task(f"Ingesting {len(opinions)} CourtListener opinions", total=len(opinions))
        for opinion in opinions:
            result = await pipeline.ingest_opinion(opinion.id, opinion=opinion)
            summary.add(result)
            progress.advance(task)


async def _ingest_uscis(pipeline: IngestionPipeline, url: Optional[str], summary: IngestSummary) -> None:
    if not url:
        console.print("[red]--url is required for --source uscis[/red]")
        raise SystemExit(1)

    result = await pipeline.ingest_uscis_policy_manual(url)
    summary.add(result)


async def _ingest_pdf_path(
    pipeline: IngestionPipeline, pdf_path: Optional[str], doc_type: Optional[str], summary: IngestSummary
) -> None:
    if not pdf_path:
        console.print("[red]--path is required for --source pdf[/red]")
        raise SystemExit(1)

    target = Path(pdf_path)
    files = [target] if target.is_file() else sorted(target.glob("*.pdf"))

    if not files:
        console.print(f"[yellow]No PDF files found at {pdf_path}[/yellow]")
        return

    with _progress() as progress:
        task = progress.add_task(f"Ingesting {len(files)} PDFs", total=len(files))
        for file_path in files:
            result = await pipeline.ingest_pdf(str(file_path), doc_type=doc_type or "pdf")
            summary.add(result)
            progress.advance(task)


def _print_summary(summary: IngestSummary) -> None:
    table = Table(title="Ingestion Summary")
    table.add_column("Metric")
    table.add_column("Value", justify="right")

    table.add_row("Documents ingested", str(summary.documents_processed))
    table.add_row("Documents skipped (already ingested)", str(summary.documents_skipped))
    table.add_row("Entities created", str(summary.entities_created))
    table.add_row("Chunks created", str(summary.chunks_created))
    table.add_row("Relationships created", str(summary.relationships_created))
    table.add_row("Estimated cost", f"${summary.total_cost_usd:.4f}")

    console.print(table)

    if summary.errors:
        console.print(f"[red]{len(summary.errors)} error(s):[/red]")
        for error in summary.errors:
            console.print(f"  - {error}")


if __name__ == "__main__":
    main()
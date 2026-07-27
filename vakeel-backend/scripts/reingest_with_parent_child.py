#!/usr/bin/env python
"""Re-ingestion script with parent-child chunking upgrade.

Clears the old ChromaDB collection and Neo4j KB namespace, then
re-ingests all documents with the new parent-child chunker.

Usage (run from vakeel-backend/ directory):
    python scripts/reingest_with_parent_child.py
"""

import asyncio
import sys
from pathlib import Path

import chromadb
from neo4j import AsyncGraphDatabase
from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.ingestion.pipeline import IngestionPipeline, _KB_FIRM_ID, _KB_SESSION_ID, _CHROMA_COLLECTION  # noqa: E402
from app.ingestion.models import IngestSummary  # noqa: E402
from app.graph.context_graph import ContextGraphManager  # noqa: E402

console = Console()

# ── Document targets ────────────────────────────────────────────────────────
# BIA precedential decisions — 25 total for a strong knowledge base.
# The V4 search API already embeds snippet text so no follow-up call needed.
BIA_LIMIT = 25


async def main() -> None:
    settings = get_settings()

    console.rule("[bold yellow]Vakeel.ai — Parent-Child Re-ingestion")
    console.print()

    # ── 1. Connect ──────────────────────────────────────────────────────────
    console.print("[cyan]Connecting to Neo4j and ChromaDB…[/cyan]")
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
    )
    chroma_client = await chromadb.AsyncHttpClient(
        host=settings.CHROMA_HOST, port=settings.CHROMA_PORT
    )

    # ── 2. Wipe the old KB so we start fresh ────────────────────────────────
    console.print("[cyan]Clearing old ChromaDB collection…[/cyan]")
    try:
        await chroma_client.delete_collection(_CHROMA_COLLECTION)
        console.print(f"  [OK] Deleted collection '{_CHROMA_COLLECTION}'")
    except Exception:
        console.print(f"  [-] Collection '{_CHROMA_COLLECTION}' did not exist — nothing to delete")

    console.print("[cyan]Clearing old Neo4j KB namespace…[/cyan]")
    kb_graph = ContextGraphManager(driver, firm_id=_KB_FIRM_ID, session_id=_KB_SESSION_ID)
    await kb_graph.clear_session()
    console.print("  [OK] Neo4j KB cleared")
    console.print()

    # ── 3. Build pipeline and ingest ────────────────────────────────────────
    pipeline = IngestionPipeline(driver=driver, chroma_client=chroma_client, settings=settings)
    summary = IngestSummary()

    try:
        # BIA precedential decisions
        console.rule(f"[bold green]Phase 1 — BIA Precedential Decisions (up to {BIA_LIMIT})")
        bia_opinions = await pipeline.courtlistener.get_bia_precedent_decisions(limit=BIA_LIMIT)
        console.print(f"  Fetched {len(bia_opinions)} BIA opinions from CourtListener")

        for i, opinion in enumerate(bia_opinions, 1):
            console.print(f"  [{i}/{len(bia_opinions)}] Ingesting: [bold]{opinion.case_name}[/bold]")
            try:
                if not opinion.plain_text:
                    opinion.plain_text = await pipeline.courtlistener.get_opinion_text(opinion.id, raw_data=opinion.raw)
                
                if not opinion.plain_text:
                    console.print(f"         [yellow]-> no text available even after fetch, skipping[/yellow]")
                    continue
                result = await pipeline.ingest_opinion(opinion.id, opinion=opinion)
                summary.add(result)
                if result.skipped:
                    console.print(f"         [yellow]-> skipped (already ingested)[/yellow]")
                else:
                    console.print(
                        f"         [green]-> {result.chunks_created} chunks, "
                        f"{result.entities_created} entities, "
                        f"{result.relationships_created} relationships[/green]"
                    )
            except Exception as exc:
                console.print(f"         [red]-> ERROR: {exc}[/red]")

        # (Phase 2 removed — BIA-only corpus is more focused for immigration research)

    finally:
        await pipeline.aclose()
        await driver.close()

    # ── 4. Print summary ────────────────────────────────────────────────────
    console.print()
    console.rule("[bold green]Re-ingestion Complete")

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
        console.print(f"\n[red]{len(summary.errors)} error(s):[/red]")
        for error in summary.errors:
            console.print(f"  - {error}")
        raise SystemExit(1)

    console.print("\n[bold green][OK] Re-ingestion complete! Restart the backend to apply changes.[/bold green]")


if __name__ == "__main__":
    asyncio.run(main())

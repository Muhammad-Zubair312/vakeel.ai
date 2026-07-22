#!/usr/bin/env python
"""CLI for running the golden-set regression eval against real infra.

Usage:
    python scripts/run_eval_regression.py [--sample-size N] [--use-judge]

Report-only by design: app/evals/golden_set.py's own docstring flags it as a
~25-item starter set that hasn't had attorney review of its ground truth
yet, so this always exits 0 regardless of pass/fail counts — see the CI
workflow's eval-regression job for why it doesn't gate merges. In CI, Neo4j/
ChromaDB start with no legal corpus ingested, so citation recall and
accuracy here reflect an empty knowledge base, not agent quality — this is
about confirming the harness runs end-to-end, not grading the agent yet.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import chromadb
import click
from neo4j import AsyncGraphDatabase

# Allow `python scripts/run_eval_regression.py` to find the `app` package
# when run directly (not installed as a package).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.evals.runner import EvalRunner  # noqa: E402


@click.command()
@click.option("--sample-size", default=None, type=int, help="Limit to the first N golden-set items.")
@click.option(
    "--use-judge",
    is_flag=True,
    default=False,
    help="Also score with the LLM-as-judge (slower, extra API calls). Off by default to keep CI runs cheap.",
)
def main(sample_size: Optional[int], use_judge: bool) -> None:
    """Run the immigration-law golden set through the live agent pipeline."""
    asyncio.run(_run(sample_size, use_judge))


async def _run(sample_size: Optional[int], use_judge: bool) -> None:
    settings = get_settings()
    neo4j_driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI, auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD)
    )
    chroma_client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)

    try:
        runner = EvalRunner(neo4j_driver=neo4j_driver, chroma_client=chroma_client, settings=settings)
        report = await runner.run_golden_set(sample_size=sample_size, use_judge=use_judge)

        print(f"## Eval regression report ({report.total_queries} queries)\n")
        print(
            "> No legal corpus is seeded in this environment — Neo4j/ChromaDB start empty, "
            "so citation recall and accuracy below reflect an empty knowledge base, not agent "
            "quality. This job is report-only and never fails the build.\n"
        )
        print(f"- Accuracy (phrase match): {report.accuracy_rate:.0%}")
        print(f"- Avg citation recall: {report.avg_citation_recall:.0%}")
        print(f"- Circuit-split detection rate: {report.circuit_split_detection_rate:.0%}")
        print(f"- Avg confidence calibration error: {report.avg_confidence_calibration_error:.2f}")
        print(f"- Latency p50/p95/p99 (ms): {report.latency_percentiles_ms}")
        print(f"- Total cost: ${report.total_cost_usd:.4f}")

        if report.errors:
            print(f"\n### {len(report.errors)} item(s) errored\n")
            for r in report.errors:
                print(f"- `{r.qa_id}` ({r.category}): {r.error}")
    finally:
        await neo4j_driver.close()


if __name__ == "__main__":
    main()

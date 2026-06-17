"""CLI to populate the Israeli legal knowledge base.

Run from the backend/ directory (so `app` and `ingestion` are importable):

    python -m ingestion.load_corpus --source seed
    python -m ingestion.load_corpus --source wikisource --max-docs 100
    python -m ingestion.load_corpus --source levmuchnik --max-docs 2000 --hf-token hf_xxx

Records are chunked + embedded via the same code path as the app, then stored in
legal_corpus / legal_corpus_chunks. Ingestion is idempotent (sha1 content hash).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path

from app.core.db import SessionLocal
from app.services.corpus_ingest import ingest_records

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("ingestion")

SEED_FILE = Path(__file__).parent / "seed_corpus.jsonl"


def _load_seed() -> list[dict]:
    records = []
    with SEED_FILE.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _collect(source: str, max_docs: int, hf_token: str | None) -> list[dict]:
    if source == "seed":
        return _load_seed()

    # Live connectors are imported lazily so `--source seed` needs no network deps.
    from ingestion.connectors import (
        DataGovILLegal,
        HebrewWikisourceLaws,
        LevMuchnikSupremeCourt,
    )
    from ingestion.polite_client import PoliteClient

    records: list[dict] = []
    if source in ("wikisource", "all"):
        client = PoliteClient()
        records += list(HebrewWikisourceLaws(client, max_laws=max_docs).collect())
    if source in ("datagov", "all"):
        client = PoliteClient()
        records += list(DataGovILLegal(client).collect())
    if source in ("levmuchnik", "all"):
        records += list(
            LevMuchnikSupremeCourt(max_docs=max_docs, hf_token=hf_token).collect()
        )
    return records


async def _run(source: str, max_docs: int, hf_token: str | None) -> None:
    records = _collect(source, max_docs, hf_token)
    logger.info("Collected %d records from source=%s", len(records), source)
    if not records:
        logger.warning("No records collected — nothing to ingest.")
        return
    async with SessionLocal() as db:
        added = await ingest_records(db, records)
    logger.info("Ingested %d new corpus documents (duplicates skipped).", added)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the Israeli legal knowledge base.")
    parser.add_argument(
        "--source",
        default="seed",
        choices=["seed", "wikisource", "datagov", "levmuchnik", "all"],
    )
    parser.add_argument("--max-docs", type=int, default=200)
    parser.add_argument("--hf-token", default=None, help="HuggingFace token for LevMuchnik")
    args = parser.parse_args()
    asyncio.run(_run(args.source, args.max_docs, args.hf_token))


if __name__ == "__main__":
    main()

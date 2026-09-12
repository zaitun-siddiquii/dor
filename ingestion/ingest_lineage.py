"""CLI: run the reusable lineage-ingestion path over LINEAGE_SEEDS.

Run:
    python -m ingestion.ingest_lineage

Real writes, idempotent -- safe to re-run.
"""
import logging
import sys

from db.connection import get_connection
from ingestion.lineage_ingest import ingest_lineage_record
from ingestion.lineage_seeds import LINEAGE_SEEDS

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("ingest_lineage")


def run():
    conn = get_connection()
    for seed in LINEAGE_SEEDS:
        relationship_id = ingest_lineage_record(
            conn,
            source=seed["source"],
            target=seed["target"],
            relation_type=seed["relation_type"],
            evidence_sources=seed["evidence"],
            raw_label=seed.get("raw_label"),
        )
        log.info(
            "%s -> %s (%s) = relationship id %s [%d evidence source(s)]",
            seed["source"]["title"],
            seed["target"]["title"],
            seed["relation_type"],
            relationship_id,
            len(seed["evidence"]),
        )


if __name__ == "__main__":
    sys.exit(run() or 0)
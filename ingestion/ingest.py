"""Milestone 1 ingestion CLI.

For each seed query: search MusicBrainz for the recording, fetch it with
relationship includes, normalize the relationships into edges, and upsert
both the entities and edges into Postgres.

Run:
    python -m ingestion.ingest

This makes real network calls to the MusicBrainz API (rate-limited to
~1 req/sec by musicbrainzngs) and real writes to whatever DATABASE_URL
points at. Nothing here is mocked.
"""
import logging
import sys
import time

from db.connection import get_connection, apply_schema
from ingestion import musicbrainz_client as mb
from ingestion.normalize import extract_edges, entity_row
from ingestion.seeds import SEED_QUERIES

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("ingest")


def upsert_entity(conn, mbid, entity_type, entity_data):
    row = entity_row(mbid, entity_type, entity_data)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO entities (mbid, entity_type, name, disambiguation, raw)
            VALUES (%(mbid)s, %(entity_type)s, %(name)s, %(disambiguation)s, %(raw)s)
            ON CONFLICT (mbid) DO UPDATE SET
                name = EXCLUDED.name,
                disambiguation = EXCLUDED.disambiguation,
                raw = EXCLUDED.raw
            """,
            {**row, "raw": _to_json(row["raw"])},
        )
    conn.commit()


def upsert_edge(conn, edge):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO relationships
                (source_mbid, target_mbid, source_entity_type, target_entity_type,
                 relation_type, direction, attributes, evidence_url)
            VALUES
                (%(source_mbid)s, %(target_mbid)s, %(source_entity_type)s, %(target_entity_type)s,
                 %(relation_type)s, %(direction)s, %(attributes)s, %(evidence_url)s)
            ON CONFLICT (source_mbid, target_mbid, relation_type) DO NOTHING
            """,
            {**edge.as_row(), "attributes": _to_json(edge.attributes)},
        )
    conn.commit()


def _to_json(value):
    import json

    return json.dumps(value)


def ingest_recording(conn, mbid, title_hint=""):
    response = mb.get_recording_with_relations(mbid)
    recording = response["recording"]
    upsert_entity(conn, mbid, "recording", recording)

    edges = extract_edges(mbid, "recording", recording)
    log.info("  %s -> %d relationship(s) found", title_hint or mbid, len(edges))
    for edge in edges:
        upsert_edge(conn, edge)
    return edges


def run():
    conn = get_connection()
    apply_schema(conn)

    total_edges = 0
    for title, artist in SEED_QUERIES:
        log.info("Searching MusicBrainz: %r by %r", title, artist)
        try:
            results = mb.search_recording(title, artist=artist, limit=3)
        except Exception as exc:  # noqa: BLE001 - surface real API errors, don't swallow
            log.error("  search failed: %s", exc)
            continue

        candidates = results.get("recording-list", [])
        if not candidates:
            log.warning("  no candidates found for %r / %r", title, artist)
            continue

        best = candidates[0]
        mbid = best["id"]
        log.info(
            "  best match: %s (%s) [mbid=%s]",
            best.get("title"),
            best.get("artist-credit-phrase", ""),
            mbid,
        )
        edges = ingest_recording(conn, mbid, title_hint=title)
        total_edges += len(edges)
        time.sleep(1)  # stay well inside MusicBrainz's rate limit

    log.info("Done. %d total relationship(s) ingested across %d seeds.", total_edges, len(SEED_QUERIES))


if __name__ == "__main__":
    sys.exit(run() or 0)

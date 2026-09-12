"""Ingestion CLI: MusicBrainz as DOR's metadata/entity backbone.

For each seed query: search MusicBrainz, fetch the best-match recording,
and upsert it into `tracks` with an `evidence` row recording MusicBrainz
as the source. This does NOT write to `relationships` -- MusicBrainz's
relationship data (performance, vocal, etc.) isn't lineage-relevant for
this domain (confirmed against real ingested data). Populating
`relationships` is a separate ingestion path against an actual lineage
source (WhoSampled, Wikipedia, ...), not built yet.

Run:
    python -m ingestion.ingest

Real network calls, real writes. Nothing mocked.
"""
import json
import logging
import sys
import time

from db.connection import get_connection
from ingestion import musicbrainz_client as mb
from ingestion.normalize import track_row, evidence_row
from ingestion.seeds import SEED_QUERIES

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("ingest")


def upsert_track(conn, mbid, recording_data):
    """Insert or update a track, matched on external_ids->>'mbid'.

    No DB-level unique constraint on external_ids (it's a flexible jsonb
    crosswalk, not an identity key) -- so identity is resolved here,
    consistent with the model's "app-level matching, no fuzzy logic yet"
    decision.
    """
    row = track_row(mbid, recording_data)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM tracks WHERE external_ids->>'mbid' = %(mbid)s",
            {"mbid": mbid},
        )
        existing = cur.fetchone()
        if existing:
            track_id = existing["id"]
            cur.execute(
                """
                UPDATE tracks SET title = %(title)s,
                                   normalized_title = %(normalized_title)s,
                                   artists = %(artists)s
                WHERE id = %(id)s
                """,
                {**row, "id": track_id},
            )
        else:
            cur.execute(
                """
                INSERT INTO tracks (title, normalized_title, artists, external_ids)
                VALUES (%(title)s, %(normalized_title)s, %(artists)s, %(external_ids)s)
                RETURNING id
                """,
                {**row, "external_ids": json.dumps(row["external_ids"])},
            )
            track_id = cur.fetchone()["id"]
    conn.commit()
    return track_id


def record_evidence(conn, subject_type, subject_id, mbid):
    row = evidence_row(subject_type, subject_id, mbid)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id FROM evidence
            WHERE subject_type = %(subject_type)s AND subject_id = %(subject_id)s
              AND source_name = %(source_name)s
            """,
            row,
        )
        if cur.fetchone():
            return
        cur.execute(
            """
            INSERT INTO evidence (subject_type, subject_id, source_name, source_url)
            VALUES (%(subject_type)s, %(subject_id)s, %(source_name)s, %(source_url)s)
            """,
            row,
        )
    conn.commit()


def ingest_recording(conn, mbid, title_hint=""):
    response = mb.get_recording_with_relations(mbid)
    recording = response["recording"]
    track_id = upsert_track(conn, mbid, recording)
    record_evidence(conn, "track", track_id, mbid)
    log.info("  %s -> track id %s upserted", title_hint or mbid, track_id)
    return track_id


def run():
    conn = get_connection()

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
        ingest_recording(conn, mbid, title_hint=title)
        time.sleep(1)  # stay well inside MusicBrainz's rate limit

    log.info("Done.")


if __name__ == "__main__":
    sys.exit(run() or 0)
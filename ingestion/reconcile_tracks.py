"""CLI: attempt MusicBrainz reconciliation for every unreconciled DOR track.

Run:
    python -m ingestion.reconcile_tracks

Only tracks with no external_ids.mbid are considered. Each is updated
only on an unambiguous MusicBrainz match; ambiguous or no-match tracks
are logged and left untouched. Real network calls, real writes.
"""
import logging
import sys
import time

from db.connection import get_connection
from ingestion.reconcile import reconcile_track

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("reconcile_tracks")


def get_unreconciled_tracks(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, title, artists FROM tracks WHERE external_ids IS NULL OR NOT (external_ids ? 'mbid')"
        )
        return cur.fetchall()


def run():
    conn = get_connection()
    tracks = get_unreconciled_tracks(conn)
    log.info("Found %d unreconciled track(s).", len(tracks))

    for track in tracks:
        artist = track["artists"][0] if track["artists"] else None
        mbid = reconcile_track(conn, track["id"], track["title"], artist)
        if mbid:
            log.info("  RECONCILED: %r -> mbid %s", track["title"], mbid)
        else:
            log.info("  left untouched (no unambiguous match): %r", track["title"])
        time.sleep(1)  # stay well inside MusicBrainz's rate limit


if __name__ == "__main__":
    sys.exit(run() or 0)
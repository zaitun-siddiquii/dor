"""MusicBrainz reconciliation for lineage-created stub tracks.

Searches MusicBrainz for a stub track's title (+ artist when known) and
updates the track's external_ids only when the match is unambiguous.
Deliberately conservative: a wrong automatic merge is worse than a track
staying unreconciled, so anything genuinely ambiguous is left untouched.

"Unambiguous" means: after filtering MusicBrainz's candidates to those
whose title matches exactly (normalized), either exactly one remains, or
-- if more than one does -- the given artist appears in exactly one of
their artist credits. Anything else (no match, or still tied) returns
None and nothing is changed.
"""
import json
from typing import Any, Dict, List, Optional

from ingestion import musicbrainz_client as mb
from ingestion.lineage_ingest import record_evidence
from ingestion.normalize import normalize_title


def find_unambiguous_match(title: str, artist: Optional[str] = None, limit: int = 5) -> Optional[Dict[str, Any]]:
    """Return the single unambiguous MusicBrainz recording candidate, or None."""
    results = mb.search_recording(title, artist=artist, limit=limit)
    candidates = results.get("recording-list", [])

    normalized = normalize_title(title)
    title_matches = [c for c in candidates if normalize_title(c.get("title", "")) == normalized]

    if len(title_matches) == 1:
        return title_matches[0]
    if len(title_matches) > 1 and artist:
        artist_matches = [
            c for c in title_matches
            if artist.lower() in (c.get("artist-credit-phrase") or "").lower()
        ]
        if len(artist_matches) == 1:
            return artist_matches[0]

    return None  # no match, or still genuinely ambiguous -- leave the stub alone


def reconcile_track(conn, track_id: int, title: str, artist: Optional[str] = None) -> Optional[str]:
    """Attempt to reconcile one stub track. Returns the matched mbid, or None if untouched."""
    match = find_unambiguous_match(title, artist)
    if not match:
        return None

    mbid = match["id"]
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE tracks SET external_ids = COALESCE(external_ids, '{}'::jsonb) || %(patch)s::jsonb
            WHERE id = %(id)s
            """,
            {"patch": json.dumps({"mbid": mbid}), "id": track_id},
        )
    conn.commit()
    record_evidence(
        conn, "track", track_id,
        [{"source_name": "musicbrainz", "source_url": f"https://musicbrainz.org/recording/{mbid}"}],
    )
    return mbid
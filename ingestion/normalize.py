"""Normalize MusicBrainz recording payloads into DOR's canonical Track rows.

MusicBrainz is used as DOR's metadata/entity backbone only (see README):
Milestone 1 found its recording/work/artist relationships aren't
lineage-relevant for Indian film music (the real data returned only
`performance` and `vocal` relations, neither of which belongs in DOR's
relation_type vocabulary). This module therefore builds Track and Evidence
rows only -- it does not attempt to map MB relationships onto
`relationships`, since none of the relationship types MB actually returns
here fit that table.

Kept dependency-free (no network, no DB) so it's unit-testable directly.
"""
from typing import Any, Dict, List, Optional


def normalize_title(title: str) -> str:
    """Lowercase + collapse whitespace, for cross-source title matching."""
    return " ".join(title.strip().lower().split())


def _extract_artists(recording_data: Dict[str, Any]) -> Optional[List[str]]:
    credits = recording_data.get("artist-credit", [])
    artists = [
        credit["artist"]["name"]
        for credit in credits
        if isinstance(credit, dict) and "artist" in credit
    ]
    return artists or None


def track_row(mbid: str, recording_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build a `tracks` table row from a MusicBrainz recording payload.

    Only title/artists/external_ids are populated -- composer, lyricist,
    film_or_album, year, language, and industry aren't reliably available
    from a plain recording lookup and are left null rather than guessed.
    """
    title = recording_data.get("title", "")
    return {
        "title": title,
        "normalized_title": normalize_title(title),
        "artists": _extract_artists(recording_data),
        "external_ids": {"mbid": mbid},
    }


def evidence_row(subject_type: str, subject_id: int, mbid: str) -> Dict[str, Any]:
    """Build an `evidence` table row recording MusicBrainz as the source of a track."""
    return {
        "subject_type": subject_type,
        "subject_id": subject_id,
        "source_name": "musicbrainz",
        "source_url": f"https://musicbrainz.org/recording/{mbid}",
    }
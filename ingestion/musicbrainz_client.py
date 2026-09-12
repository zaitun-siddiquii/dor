"""Thin wrapper around the MusicBrainz API via `musicbrainzngs`.

MusicBrainz requires a descriptive User-Agent and a max of 1 request/second
for unauthenticated use (https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting).
`musicbrainzngs` enforces the rate limit internally, so we only need to set
a proper user agent and ask for the relationship includes DOR cares about.
"""
import os

import musicbrainzngs

REL_INCLUDES = [
    "recording-rels",       # recording <-> recording (remix, samples, mashup)
    "work-rels",            # recording -> work (composition), and work <-> work
    "artist-rels",          # recording/work -> artist (remixer, arranger, etc.)
    "artist-credits",
]


def configure():
    musicbrainzngs.set_useragent(
        os.environ.get("MB_APP_NAME", "DOR-FollowTheThread"),
        os.environ.get("MB_APP_VERSION", "0.1"),
        os.environ.get("MB_CONTACT", "https://github.com/zaitun-siddiquii/dor"),
    )


def search_recording(title, artist=None, limit=5):
    """Search for candidate recordings by title (+ optional artist).

    Returns the raw MusicBrainz search response so the caller can decide
    which candidate is the right match (title search is fuzzy).
    """
    configure()
    query = {"recording": title}
    if artist:
        query["artist"] = artist
    return musicbrainzngs.search_recordings(limit=limit, **query)


def get_recording_with_relations(mbid):
    """Fetch a recording with all relationship includes DOR needs."""
    configure()
    return musicbrainzngs.get_recording_by_id(mbid, includes=REL_INCLUDES)


def get_work_with_relations(mbid):
    """Fetch a work with relationship includes (works link recording covers/adaptations)."""
    configure()
    return musicbrainzngs.get_work_by_id(
        mbid, includes=["recording-rels", "work-rels", "artist-rels"]
    )

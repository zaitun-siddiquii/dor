"""Tests for MusicBrainz reconciliation: matching logic (find_unambiguous_match,
no network) and the update path (reconcile_track, fake in-memory DB).
"""
import json

from ingestion.reconcile import find_unambiguous_match, reconcile_track


def result(recordings):
    return {"recording-list": recordings}


def test_single_exact_title_match_is_accepted(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [{"id": "mbid-1", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan"}]
        ),
    )
    match = find_unambiguous_match("Saaki")
    assert match["id"] == "mbid-1"


def test_no_title_match_returns_none(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [{"id": "mbid-1", "title": "Completely Different Song", "artist-credit-phrase": "Someone"}]
        ),
    )
    assert find_unambiguous_match("Saaki") is None


def test_multiple_title_matches_with_no_artist_given_is_ambiguous(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [
                {"id": "mbid-1", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan"},
                {"id": "mbid-2", "title": "Saaki", "artist-credit-phrase": "Someone Else"},
            ]
        ),
    )
    assert find_unambiguous_match("Saaki") is None


def test_artist_breaks_the_tie_between_multiple_title_matches(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [
                {"id": "mbid-1", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan"},
                {"id": "mbid-2", "title": "Saaki", "artist-credit-phrase": "Someone Else"},
            ]
        ),
    )
    match = find_unambiguous_match("Saaki", artist="Sunidhi Chauhan")
    assert match["id"] == "mbid-1"


def test_still_ambiguous_even_with_artist_given_returns_none(monkeypatch):
    # Both candidates' artist-credit-phrase contain "Sunidhi Chauhan" --
    # the artist doesn't uniquely break the tie, so this stays ambiguous.
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [
                {"id": "mbid-1", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan, Someone Else"},
                {"id": "mbid-2", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan Band"},
            ]
        ),
    )
    assert find_unambiguous_match("Saaki", artist="Sunidhi Chauhan") is None


# --- reconcile_track: fake in-memory DB, no real Postgres ---

class FakeCursor:
    def __init__(self, db):
        self.db = db
        self._result = None

    def execute(self, sql, params=None):
        params = params or {}
        if "evidence" in sql:
            rows = self.db["evidence"]
            if "INSERT" in sql:
                row = {
                    "id": len(rows) + 1,
                    "subject_type": params["subject_type"],
                    "subject_id": params["subject_id"],
                    "source_name": params["source_name"],
                    "source_url": params.get("source_url"),
                }
                rows.append(row)
                self._result = {"id": row["id"]}
            else:  # dedup SELECT
                matches = [
                    e for e in rows
                    if e["subject_type"] == params["subject_type"]
                    and e["subject_id"] == params["subject_id"]
                    and e["source_name"] == params["source_name"]
                ]
                self._result = {"id": matches[0]["id"]} if matches else None
        elif "UPDATE tracks" in sql:
            track = next(t for t in self.db["tracks"] if t["id"] == params["id"])
            track["external_ids"] = json.loads(params["patch"])
            self._result = None

    def fetchone(self):
        return self._result

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConnection:
    def __init__(self, tracks):
        self.db = {"tracks": tracks, "evidence": []}

    def cursor(self):
        return FakeCursor(self.db)

    def commit(self):
        pass


def test_reconcile_track_updates_external_ids_and_records_evidence_on_match(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [{"id": "mbid-xyz", "title": "Saaki", "artist-credit-phrase": "Sunidhi Chauhan"}]
        ),
    )
    conn = FakeConnection(tracks=[{"id": 11, "title": "Saaki", "external_ids": None}])

    mbid = reconcile_track(conn, 11, "Saaki", artist="Sunidhi Chauhan")

    assert mbid == "mbid-xyz"
    assert conn.db["tracks"][0]["external_ids"] == {"mbid": "mbid-xyz"}
    evidence = [e for e in conn.db["evidence"] if e["subject_type"] == "track" and e["subject_id"] == 11]
    assert len(evidence) == 1
    assert evidence[0]["source_name"] == "musicbrainz"


def test_reconcile_track_leaves_stub_untouched_when_ambiguous(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result(
            [
                {"id": "mbid-1", "title": "Saaki", "artist-credit-phrase": "Someone"},
                {"id": "mbid-2", "title": "Saaki", "artist-credit-phrase": "Someone Else"},
            ]
        ),
    )
    conn = FakeConnection(tracks=[{"id": 11, "title": "Saaki", "external_ids": None}])

    mbid = reconcile_track(conn, 11, "Saaki")  # no artist available to break the tie

    assert mbid is None
    assert conn.db["tracks"][0]["external_ids"] is None
    assert conn.db["evidence"] == []


def test_reconcile_track_leaves_stub_untouched_when_no_match(monkeypatch):
    monkeypatch.setattr(
        "ingestion.reconcile.mb.search_recording",
        lambda title, artist=None, limit=5: result([]),
    )
    conn = FakeConnection(tracks=[{"id": 11, "title": "Saaki", "external_ids": None}])

    mbid = reconcile_track(conn, 11, "Saaki")

    assert mbid is None
    assert conn.db["tracks"][0]["external_ids"] is None
    assert conn.db["evidence"] == []
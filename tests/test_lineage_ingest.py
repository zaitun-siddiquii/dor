"""Unit tests for resolve_track's disambiguation and evidence-on-creation logic.

Uses a minimal in-memory fake connection (no real DB) that models the
same filter semantics as the real SQL: match on normalized_title, plus
artist/year/film_or_album only when those keys are present in the query
params. Distinguishes the tracks/evidence tables and INSERT/SELECT by
the SQL text, since that's simpler and more robust here than sniffing
param keys across two tables.
"""
from ingestion.lineage_ingest import resolve_track


class FakeCursor:
    def __init__(self, db):
        self.db = db  # {"tracks": [...], "evidence": [...]}
        self._result = None

    def execute(self, sql, params=None):
        params = params or {}
        table = "evidence" if "evidence" in sql else "tracks"
        rows = self.db[table]

        if "INSERT" in sql:
            if table == "tracks":
                row = {
                    "id": len(rows) + 1,
                    "title": params["title"],
                    "normalized_title": params["normalized"],
                    "artists": params.get("artists"),
                    "year": params.get("year"),
                    "film_or_album": params.get("film"),
                }
            else:
                row = {
                    "id": len(rows) + 1,
                    "subject_type": params["subject_type"],
                    "subject_id": params["subject_id"],
                    "source_name": params["source_name"],
                    "source_url": params.get("source_url"),
                }
            rows.append(row)
            self._result = {"id": row["id"]}
        else:  # SELECT
            if table == "tracks":
                matches = [
                    t for t in rows
                    if t["normalized_title"] == params["normalized"]
                    and ("artist" not in params or (t["artists"] and params["artist"] in t["artists"]))
                    and ("year" not in params or t["year"] == params["year"])
                    and ("film" not in params or t["film_or_album"] == params["film"])
                ]
            else:
                matches = [
                    e for e in rows
                    if e["subject_type"] == params["subject_type"]
                    and e["subject_id"] == params["subject_id"]
                    and e["source_name"] == params["source_name"]
                ]
            self._result = {"id": matches[0]["id"]} if matches else None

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

    @property
    def tracks(self):
        return self.db["tracks"]

    @property
    def evidence(self):
        return self.db["evidence"]


def make_conn():
    # Mirrors the real, ambiguous Supabase state: the 1994 original, with
    # no year/film_or_album populated (MusicBrainz ingestion never filled
    # those in).
    return FakeConnection([
        {
            "id": 7, "title": "Tip Tip Barsa Pani", "normalized_title": "tip tip barsa pani",
            "artists": ["Alka Yagnik", "Udit Narayan"], "year": None, "film_or_album": None,
        }
    ])


def test_resolve_track_without_disambiguation_keeps_old_loose_match():
    # Backward compatibility: no year/film given -> existing artist-only
    # match behavior, unchanged.
    conn = make_conn()
    track_id = resolve_track(conn, "Tip Tip Barsa Pani", artist="Udit Narayan")
    assert track_id == 7


def test_resolve_track_with_mismatched_year_does_not_collapse_onto_existing_track():
    # The exact bug this fixes: Sooryavanshi's 2021 recreation reused the
    # same singers as the 1994 original. Providing year/film must NOT let
    # it fall back to the loose artist-only match that would incorrectly
    # return track 7.
    conn = make_conn()
    track_id = resolve_track(
        conn, "Tip Tip Barsa Pani", artist="Udit Narayan", year=2021, film_or_album="Sooryavanshi"
    )
    assert track_id != 7
    new_row = next(t for t in conn.tracks if t["id"] == track_id)
    assert new_row["year"] == 2021
    assert new_row["film_or_album"] == "Sooryavanshi"


def test_resolve_track_disambiguated_lookup_is_idempotent():
    conn = make_conn()
    first = resolve_track(conn, "Tip Tip Barsa Pani", artist="Udit Narayan", year=2021, film_or_album="Sooryavanshi")
    second = resolve_track(conn, "Tip Tip Barsa Pani", artist="Udit Narayan", year=2021, film_or_album="Sooryavanshi")
    assert first == second
    assert len(conn.tracks) == 2  # original + the one new disambiguated track, no duplicate


def test_resolve_track_records_evidence_when_creating_a_new_stub():
    conn = make_conn()
    evidence_sources = [{"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Example"}]
    track_id = resolve_track(conn, "A Brand New Song", artist="Someone", evidence_sources=evidence_sources)

    track_evidence = [e for e in conn.evidence if e["subject_type"] == "track" and e["subject_id"] == track_id]
    assert len(track_evidence) == 1
    assert track_evidence[0]["source_name"] == "wikipedia"


def test_resolve_track_does_not_record_evidence_when_matching_an_existing_track():
    # Track 7 already exists (from MusicBrainz, in the real case) -- resolving
    # it shouldn't attribute lineage-source evidence to an existing track.
    conn = make_conn()
    evidence_sources = [{"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Example"}]
    track_id = resolve_track(conn, "Tip Tip Barsa Pani", artist="Udit Narayan", evidence_sources=evidence_sources)
    assert track_id == 7
    assert conn.evidence == []


def test_resolve_track_evidence_on_creation_is_idempotent():
    conn = make_conn()
    evidence_sources = [{"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Example"}]
    first = resolve_track(conn, "A Brand New Song", artist="Someone", evidence_sources=evidence_sources)
    # Re-resolving the same (now-existing) track with the same evidence
    # source must not duplicate the evidence row.
    second = resolve_track(conn, "A Brand New Song", artist="Someone", evidence_sources=evidence_sources)
    assert first == second
    assert len(conn.evidence) == 1
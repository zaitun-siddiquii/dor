"""Unit tests for resolve_track's disambiguation logic.

Uses a minimal in-memory fake connection (no real DB) that models the
same filter semantics as the real SQL: match on normalized_title, plus
artist/year/film_or_album only when those keys are present in the query
params. This lets us test the exact ambiguity scenario that motivated
the fix -- a same-title, same-singers recreation -- without a live DB.
"""
from ingestion.lineage_ingest import resolve_track


class FakeCursor:
    def __init__(self, tracks):
        self.tracks = tracks  # shared list of dicts, mutated in place
        self._result = None

    def execute(self, sql, params=None):
        params = params or {}
        if "title" in params:  # INSERT path
            row = {
                "id": len(self.tracks) + 1,
                "title": params["title"],
                "normalized_title": params["normalized"],
                "artists": params.get("artists"),
                "year": params.get("year"),
                "film_or_album": params.get("film"),
            }
            self.tracks.append(row)
            self._result = {"id": row["id"]}
        else:  # SELECT path
            matches = [
                t for t in self.tracks
                if t["normalized_title"] == params["normalized"]
                and ("artist" not in params or (t["artists"] and params["artist"] in t["artists"]))
                and ("year" not in params or t["year"] == params["year"])
                and ("film" not in params or t["film_or_album"] == params["film"])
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
        self.tracks = tracks

    def cursor(self):
        return FakeCursor(self.tracks)

    def commit(self):
        pass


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
from ingestion.normalize import normalize_title, track_row, evidence_row


def test_normalize_title_lowercases_and_collapses_whitespace():
    assert normalize_title("  Tamma  Tamma Again ") == "tamma tamma again"


def test_track_row_extracts_title_and_artists():
    recording_data = {
        "title": "Ek Do Teen",
        "artist-credit": [
            {"artist": {"id": "a1", "name": "Shreya Ghoshal"}},
            {"artist": {"id": "a2", "name": "Parry G"}},
        ],
    }
    row = track_row("mbid-123", recording_data)
    assert row["title"] == "Ek Do Teen"
    assert row["normalized_title"] == "ek do teen"
    assert row["artists"] == ["Shreya Ghoshal", "Parry G"]
    assert row["external_ids"] == {"mbid": "mbid-123"}


def test_track_row_handles_missing_artist_credit():
    row = track_row("mbid-456", {"title": "No Credits"})
    assert row["artists"] is None


def test_evidence_row_points_at_musicbrainz_recording_url():
    row = evidence_row("track", 42, "mbid-789")
    assert row == {
        "subject_type": "track",
        "subject_id": 42,
        "source_name": "musicbrainz",
        "source_url": "https://musicbrainz.org/recording/mbid-789",
    }
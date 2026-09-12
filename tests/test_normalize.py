import json
import os

from ingestion.normalize import extract_edges, entity_row

FIXTURE_PATH = os.path.join(
    os.path.dirname(__file__), "fixtures", "recording_with_relations.json"
)


def load_fixture():
    with open(FIXTURE_PATH) as f:
        return json.load(f)


def test_extract_edges_finds_all_relation_types():
    data = load_fixture()
    recording = data["recording"]
    edges = extract_edges(recording["id"], "recording", recording)

    relation_types = {e.relation_type for e in edges}
    assert relation_types == {"remix", "samples material", "performance", "remixer"}
    assert len(edges) == 4


def test_extract_edges_captures_target_entity_type_and_evidence_url():
    data = load_fixture()
    recording = data["recording"]
    edges = extract_edges(recording["id"], "recording", recording)

    remix_edge = next(e for e in edges if e.relation_type == "remix")
    assert remix_edge.target_entity_type == "recording"
    assert remix_edge.target_mbid == "22222222-2222-2222-2222-222222222222"
    assert remix_edge.direction == "backward"
    assert remix_edge.evidence_url.endswith(remix_edge.target_mbid)

    work_edge = next(e for e in edges if e.relation_type == "performance")
    assert work_edge.target_entity_type == "work"
    assert work_edge.attributes == ["cover"]


def test_extract_edges_returns_empty_list_when_no_relations_present():
    bare_recording = {"id": "99999999-9999-9999-9999-999999999999", "title": "No relations"}
    edges = extract_edges(bare_recording["id"], "recording", bare_recording)
    assert edges == []


def test_extract_edges_skips_malformed_relation_missing_target_entity():
    recording = {
        "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "recording-relation-list": [
            {"type": "remix", "target": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"}
            # missing nested "recording" dict -> should be skipped, not crash
        ],
    }
    edges = extract_edges(recording["id"], "recording", recording)
    assert edges == []


def test_entity_row_prefers_title_then_name():
    row = entity_row("id-1", "recording", {"title": "A Song"})
    assert row["name"] == "A Song"

    row2 = entity_row("id-2", "artist", {"name": "An Artist"})
    assert row2["name"] == "An Artist"

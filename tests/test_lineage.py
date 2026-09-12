from query.lineage import bfs_lineage

# In-memory adjacency for a small lineage graph:
#   A --remake_of--> B --sampled_by--> C
#   A --cover_of--> D
GRAPH = {
    "A": [
        {"neighbor_mbid": "B", "relation_type": "remake_of", "direction": "forward",
         "neighbor_entity_type": "recording", "evidence_url": "http://example/B"},
        {"neighbor_mbid": "D", "relation_type": "cover_of", "direction": "forward",
         "neighbor_entity_type": "recording", "evidence_url": "http://example/D"},
    ],
    "B": [
        {"neighbor_mbid": "A", "relation_type": "remake_of", "direction": "backward",
         "neighbor_entity_type": "recording", "evidence_url": "http://example/A"},
        {"neighbor_mbid": "C", "relation_type": "sampled_by", "direction": "forward",
         "neighbor_entity_type": "recording", "evidence_url": "http://example/C"},
    ],
    "C": [],
    "D": [],
}


def fake_fetch(mbid):
    return GRAPH.get(mbid, [])


def test_bfs_finds_direct_neighbors_at_depth_1():
    edges = bfs_lineage("A", fake_fetch, max_depth=1)
    depth1 = [e for e in edges if e["depth"] == 1]
    assert {e["neighbor_mbid"] for e in depth1} == {"B", "D"}


def test_bfs_traverses_multiple_hops():
    edges = bfs_lineage("A", fake_fetch, max_depth=3)
    assert any(e["neighbor_mbid"] == "C" and e["depth"] == 2 for e in edges)


def test_bfs_does_not_revisit_nodes():
    edges = bfs_lineage("A", fake_fetch, max_depth=5)
    # A and B point back at each other; traversal must terminate and not loop forever
    from_b_to_a = [e for e in edges if e["from_mbid"] == "B" and e["neighbor_mbid"] == "A"]
    assert len(from_b_to_a) == 1


def test_bfs_respects_max_depth():
    edges = bfs_lineage("A", fake_fetch, max_depth=1)
    assert all(e["depth"] <= 1 for e in edges)
    assert not any(e["neighbor_mbid"] == "C" for e in edges)


def test_bfs_on_isolated_node_returns_no_edges():
    edges = bfs_lineage("C", fake_fetch, max_depth=3)
    assert edges == []

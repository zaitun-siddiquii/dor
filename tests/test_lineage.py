from query.lineage import bfs_lineage

# In-memory adjacency for a small lineage graph, keyed by (entity_type, id):
#   ('track',1) --remake--> ('track',2) --sample--> ('track',3)
#   ('track',1) --adaptation--> ('composition',1)
GRAPH = {
    ("track", 1): [
        {"neighbor_type": "track", "neighbor_id": 2, "relation_type": "remake",
         "raw_label": "recreation", "direction": "forward"},
        {"neighbor_type": "composition", "neighbor_id": 1, "relation_type": "adaptation",
         "raw_label": "based on", "direction": "forward"},
    ],
    ("track", 2): [
        {"neighbor_type": "track", "neighbor_id": 1, "relation_type": "remake",
         "raw_label": "recreation", "direction": "backward"},
        {"neighbor_type": "track", "neighbor_id": 3, "relation_type": "sample",
         "raw_label": "samples", "direction": "forward"},
    ],
    ("track", 3): [],
    ("composition", 1): [],
}


def fake_fetch(node):
    return GRAPH.get(node, [])


def test_bfs_finds_direct_neighbors_at_depth_1():
    edges = bfs_lineage(("track", 1), fake_fetch, max_depth=1)
    depth1 = [e for e in edges if e["depth"] == 1]
    neighbors = {(e["neighbor_type"], e["neighbor_id"]) for e in depth1}
    assert neighbors == {("track", 2), ("composition", 1)}


def test_bfs_traverses_multiple_hops():
    edges = bfs_lineage(("track", 1), fake_fetch, max_depth=3)
    assert any(
        e["neighbor_type"] == "track" and e["neighbor_id"] == 3 and e["depth"] == 2
        for e in edges
    )


def test_bfs_does_not_revisit_nodes():
    # track 1 and track 2 point back at each other; traversal must terminate
    # (not loop) and must never report track 1 -- the start node -- as a
    # discovered neighbor.
    edges = bfs_lineage(("track", 1), fake_fetch, max_depth=5)
    assert not any(e["neighbor_type"] == "track" and e["neighbor_id"] == 1 for e in edges)


def test_bfs_respects_max_depth():
    edges = bfs_lineage(("track", 1), fake_fetch, max_depth=1)
    assert all(e["depth"] <= 1 for e in edges)
    assert not any(e["neighbor_type"] == "track" and e["neighbor_id"] == 3 for e in edges)


def test_bfs_on_isolated_node_returns_no_edges():
    edges = bfs_lineage(("track", 3), fake_fetch, max_depth=3)
    assert edges == []


def test_bfs_does_not_reflect_edge_back_to_already_visited_node():
    # Starting from track 2 (the "far" end of the track1<->track2 remake edge):
    # depth 1 discovers track 1 (via the backward remake edge) and track 3.
    # At depth 2, track 1's own neighbor list points right back to track 2 --
    # that must NOT be re-reported, since it's the same relationship already
    # recorded at depth 1, just walked from the other side.
    edges = bfs_lineage(("track", 2), fake_fetch, max_depth=2)
    remake_edges = [e for e in edges if e["relation_type"] == "remake"]
    assert len(remake_edges) == 1
    assert not any(e["depth"] == 2 and e["neighbor_id"] == 2 for e in edges)


def test_bfs_distinguishes_track_and_composition_with_same_id():
    # ('track', 1) and ('composition', 1) share an id but are different nodes
    edges = bfs_lineage(("track", 1), fake_fetch, max_depth=1)
    comp_edges = [e for e in edges if e["neighbor_type"] == "composition"]
    assert len(comp_edges) == 1
    assert comp_edges[0]["neighbor_id"] == 1
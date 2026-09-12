"""Trace lineage (remakes/covers/samples/etc.) starting from a given MBID.

The traversal algorithm (`bfs_lineage`) is deliberately decoupled from the
database: it takes a `fetch_neighbors(mbid) -> list[dict]` callable, so the
graph-walking logic can be unit tested with an in-memory fake instead of a
real Postgres connection. `fetch_neighbors_pg` is the real implementation
used at runtime.

A plain BFS with per-node SELECTs is enough at Milestone 1 scale (dozens to
low-thousands of edges). A recursive CTE would be a reasonable next step if
traversal becomes a bottleneck — not needed yet.
"""
from typing import Callable, Dict, List


def fetch_neighbors_pg(conn, mbid: str) -> List[Dict]:
    """Real neighbor fetcher: both directions of the relationships table."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT target_mbid AS neighbor_mbid, relation_type, direction,
                   target_entity_type AS neighbor_entity_type, evidence_url
            FROM relationships WHERE source_mbid = %(mbid)s
            UNION ALL
            SELECT source_mbid AS neighbor_mbid, relation_type, direction,
                   source_entity_type AS neighbor_entity_type, evidence_url
            FROM relationships WHERE target_mbid = %(mbid)s
            """,
            {"mbid": mbid},
        )
        return [dict(row) for row in cur.fetchall()]


def bfs_lineage(
    start_mbid: str,
    fetch_neighbors: Callable[[str], List[Dict]],
    max_depth: int = 3,
) -> List[Dict]:
    """Breadth-first traversal collecting every edge reachable within max_depth hops."""
    visited = {start_mbid}
    frontier = [start_mbid]
    edges = []

    for depth in range(max_depth):
        next_frontier = []
        for mbid in frontier:
            for neighbor in fetch_neighbors(mbid):
                edges.append({"from_mbid": mbid, "depth": depth + 1, **neighbor})
                neighbor_mbid = neighbor["neighbor_mbid"]
                if neighbor_mbid not in visited:
                    visited.add(neighbor_mbid)
                    next_frontier.append(neighbor_mbid)
        if not next_frontier:
            break
        frontier = next_frontier

    return edges


def trace(conn, start_mbid: str, max_depth: int = 3) -> List[Dict]:
    return bfs_lineage(start_mbid, lambda mbid: fetch_neighbors_pg(conn, mbid), max_depth)


if __name__ == "__main__":
    import sys

    from db.connection import get_connection

    if len(sys.argv) != 2:
        print("Usage: python -m query.lineage <mbid>")
        sys.exit(1)

    conn = get_connection()
    for edge in trace(conn, sys.argv[1]):
        print(
            f"[depth {edge['depth']}] {edge['from_mbid']} "
            f"--{edge['relation_type']}({edge['direction']})--> "
            f"{edge['neighbor_mbid']} ({edge['neighbor_entity_type']}) {edge['evidence_url']}"
        )

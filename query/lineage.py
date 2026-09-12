"""Trace lineage (remakes/covers/samples/etc.) from a Track or Composition.

Node identity is (entity_type, id) -- 'track' and 'composition' each have
their own SERIAL id sequence, so an id alone isn't unique across the two;
relationships are polymorphic on both ends, so traversal has to carry the
type through.

The traversal algorithm (`bfs_lineage`) stays decoupled from the database:
it takes a `fetch_neighbors(node) -> list[dict]` callable, so it's still
unit-testable with an in-memory fake. `fetch_neighbors_pg` is the real
implementation used at runtime.
"""
from typing import Callable, Dict, List, Tuple

Node = Tuple[str, int]  # (entity_type, id) -- entity_type is 'track' or 'composition'


def fetch_neighbors_pg(conn, node: Node) -> List[Dict]:
    """Real neighbor fetcher: both directions of the relationships table."""
    entity_type, entity_id = node
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT target_type AS neighbor_type, target_id AS neighbor_id,
                   relation_type, raw_label, 'forward' AS direction
            FROM relationships
            WHERE source_type = %(type)s AND source_id = %(id)s
            UNION ALL
            SELECT source_type AS neighbor_type, source_id AS neighbor_id,
                   relation_type, raw_label, 'backward' AS direction
            FROM relationships
            WHERE target_type = %(type)s AND target_id = %(id)s
            """,
            {"type": entity_type, "id": entity_id},
        )
        return [dict(row) for row in cur.fetchall()]


def bfs_lineage(
    start: Node,
    fetch_neighbors: Callable[[Node], List[Dict]],
    max_depth: int = 3,
) -> List[Dict]:
    """Breadth-first traversal collecting every edge reachable within max_depth hops."""
    visited = {start}
    frontier = [start]
    edges = []

    for depth in range(max_depth):
        next_frontier = []
        for node in frontier:
            for neighbor in fetch_neighbors(node):
                neighbor_node = (neighbor["neighbor_type"], neighbor["neighbor_id"])
                if neighbor_node in visited:
                    continue  # already discovered -- this is the same edge seen from the other side
                visited.add(neighbor_node)
                edges.append(
                    {"from_type": node[0], "from_id": node[1], "depth": depth + 1, **neighbor}
                )
                next_frontier.append(neighbor_node)
        if not next_frontier:
            break
        frontier = next_frontier

    return edges


def trace(conn, start: Node, max_depth: int = 3) -> List[Dict]:
    return bfs_lineage(start, lambda node: fetch_neighbors_pg(conn, node), max_depth)


def get_title(conn, node: Node) -> str:
    entity_type, entity_id = node
    table = "tracks" if entity_type == "track" else "compositions"
    with conn.cursor() as cur:
        cur.execute(f"SELECT title FROM {table} WHERE id = %(id)s", {"id": entity_id})
        row = cur.fetchone()
        return row["title"] if row else "?"


if __name__ == "__main__":
    import sys

    from db.connection import get_connection

    if len(sys.argv) != 3 or sys.argv[1] not in ("track", "composition"):
        print("Usage: python -m query.lineage <track|composition> <id>")
        sys.exit(1)

    conn = get_connection()
    start: Node = (sys.argv[1], int(sys.argv[2]))
    print(f"Lineage from {start[0]} #{start[1]} ({get_title(conn, start)}):")
    for edge in trace(conn, start):
        neighbor: Node = (edge["neighbor_type"], edge["neighbor_id"])
        print(
            f"[depth {edge['depth']}] {edge['from_type']}#{edge['from_id']} "
            f"--{edge['relation_type']} ({edge['raw_label']}, {edge['direction']})--> "
            f"{neighbor[0]}#{neighbor[1]} ({get_title(conn, neighbor)})"
        )
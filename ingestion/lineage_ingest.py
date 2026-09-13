"""Reusable lineage-ingestion path.

Given an external, evidence-backed lineage claim -- two endpoint
descriptions, a canonical relation_type, and one or more evidence
sources -- resolve each endpoint to a DOR Track or Composition, then
upsert the Relationship and its Evidence rows. Idempotent: re-running
the same claim returns the same relationship id and doesn't duplicate
evidence.

Endpoint resolution is deliberately simple: exact match on
normalized_title (+ artist, if given), create a minimal row if nothing
matches. No fuzzy matching -- per the model decision, that's only worth
building once real duplicate collisions show up.
"""
from typing import Any, Dict, List, Optional, Tuple

from ingestion.normalize import normalize_title

Endpoint = Dict[str, Any]  # {"kind": "track"|"composition", "title": ..., "artist"/"attributed_to": ...}
EvidenceSource = Dict[str, str]  # {"source_name": ..., "source_url": ...}


def resolve_track(
    conn,
    title: str,
    artist: Optional[str] = None,
    year: Optional[int] = None,
    film_or_album: Optional[str] = None,
    evidence_sources: Optional[List[EvidenceSource]] = None,
) -> int:
    """Resolve a track by title (+ optional artist), or year/film_or_album
    when given.

    year/film_or_album are opt-in disambiguation: providing either one
    switches to an exact match on every provided field, with NO fallback
    to the looser artist/title-only match. A mismatch there means this is
    a genuinely different recording (e.g. a same-title, same-singers
    recreation), not a lookup failure -- falling back would silently
    collapse two distinct tracks into one, which is exactly the bug this
    is fixing.

    If nothing matches, a minimal stub track is created. When
    evidence_sources is given, that stub immediately gets an evidence
    trail (same as MusicBrainz-ingested tracks already get) -- so a
    title-only stub isn't just data with no explanation for why it
    exists, and can later be matched against MusicBrainz by its title
    and artist without needing anything else added first.
    """
    normalized = normalize_title(title)
    disambiguated = year is not None or film_or_album is not None

    with conn.cursor() as cur:
        if disambiguated:
            conditions = ["normalized_title = %(normalized)s"]
            params = {"normalized": normalized}
            if artist:
                conditions.append("%(artist)s = ANY(artists)")
                params["artist"] = artist
            if year is not None:
                conditions.append("year = %(year)s")
                params["year"] = year
            if film_or_album:
                conditions.append("film_or_album = %(film)s")
                params["film"] = film_or_album

            cur.execute(f"SELECT id FROM tracks WHERE {' AND '.join(conditions)}", params)
            row = cur.fetchone()
            if row:
                return row["id"]
            # No exact match on the given year/film -- fall through to
            # create, not to a looser lookup.
        else:
            if artist:
                cur.execute(
                    "SELECT id FROM tracks WHERE normalized_title = %(normalized)s AND %(artist)s = ANY(artists)",
                    {"normalized": normalized, "artist": artist},
                )
                row = cur.fetchone()
                if row:
                    return row["id"]

            cur.execute(
                "SELECT id FROM tracks WHERE normalized_title = %(normalized)s",
                {"normalized": normalized},
            )
            row = cur.fetchone()
            if row:
                return row["id"]

        # No match -- create a minimal stub from what this source told us.
        cur.execute(
            """
            INSERT INTO tracks (title, normalized_title, artists, year, film_or_album)
            VALUES (%(title)s, %(normalized)s, %(artists)s, %(year)s, %(film)s)
            RETURNING id
            """,
            {
                "title": title,
                "normalized": normalized,
                "artists": [artist] if artist else None,
                "year": year,
                "film": film_or_album,
            },
        )
        track_id = cur.fetchone()["id"]
    conn.commit()
    if evidence_sources:
        record_evidence(conn, "track", track_id, evidence_sources)
    return track_id


def resolve_composition(
    conn, title: str, attributed_to: Optional[str] = None, evidence_sources: Optional[List[EvidenceSource]] = None
) -> int:
    normalized = normalize_title(title)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM compositions WHERE normalized_title = %(normalized)s",
            {"normalized": normalized},
        )
        row = cur.fetchone()
        if row:
            return row["id"]

        cur.execute(
            """
            INSERT INTO compositions (title, normalized_title, attributed_to)
            VALUES (%(title)s, %(normalized)s, %(attributed_to)s)
            RETURNING id
            """,
            {"title": title, "normalized": normalized, "attributed_to": attributed_to},
        )
        comp_id = cur.fetchone()["id"]
    conn.commit()
    if evidence_sources:
        record_evidence(conn, "composition", comp_id, evidence_sources)
    return comp_id


def resolve_endpoint(
    conn, endpoint: Endpoint, evidence_sources: Optional[List[EvidenceSource]] = None
) -> Tuple[str, int]:
    kind = endpoint["kind"]
    if kind == "track":
        return "track", resolve_track(
            conn,
            endpoint["title"],
            endpoint.get("artist"),
            endpoint.get("year"),
            endpoint.get("film_or_album"),
            evidence_sources,
        )
    if kind == "composition":
        return "composition", resolve_composition(
            conn, endpoint["title"], endpoint.get("attributed_to"), evidence_sources
        )
    raise ValueError(f"Unknown endpoint kind: {kind!r}")


def upsert_relationship(
    conn, source: Tuple[str, int], target: Tuple[str, int], relation_type: str, raw_label: Optional[str] = None
) -> int:
    source_type, source_id = source
    target_type, target_id = target
    params = {
        "source_type": source_type, "source_id": source_id,
        "target_type": target_type, "target_id": target_id,
        "relation_type": relation_type,
    }
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id FROM relationships
            WHERE source_type = %(source_type)s AND source_id = %(source_id)s
              AND target_type = %(target_type)s AND target_id = %(target_id)s
              AND relation_type = %(relation_type)s
            """,
            params,
        )
        row = cur.fetchone()
        if row:
            return row["id"]

        cur.execute(
            """
            INSERT INTO relationships (source_id, source_type, target_id, target_type, relation_type, raw_label)
            VALUES (%(source_id)s, %(source_type)s, %(target_id)s, %(target_type)s, %(relation_type)s, %(raw_label)s)
            RETURNING id
            """,
            {**params, "raw_label": raw_label},
        )
        rel_id = cur.fetchone()["id"]
    conn.commit()
    return rel_id


def record_evidence(conn, subject_type: str, subject_id: int, evidence_sources: List[EvidenceSource]):
    """Record evidence rows for a track, composition, or relationship. Idempotent."""
    with conn.cursor() as cur:
        for src in evidence_sources:
            cur.execute(
                """
                SELECT id FROM evidence
                WHERE subject_type = %(subject_type)s AND subject_id = %(subject_id)s AND source_name = %(source_name)s
                """,
                {"subject_type": subject_type, "subject_id": subject_id, "source_name": src["source_name"]},
            )
            if cur.fetchone():
                continue
            cur.execute(
                """
                INSERT INTO evidence (subject_type, subject_id, source_name, source_url)
                VALUES (%(subject_type)s, %(subject_id)s, %(source_name)s, %(source_url)s)
                """,
                {
                    "subject_type": subject_type,
                    "subject_id": subject_id,
                    "source_name": src["source_name"],
                    "source_url": src.get("source_url"),
                },
            )
    conn.commit()


def record_relationship_evidence(conn, relationship_id: int, evidence_sources: List[EvidenceSource]):
    record_evidence(conn, "relationship", relationship_id, evidence_sources)


def ingest_lineage_record(
    conn,
    source: Endpoint,
    target: Endpoint,
    relation_type: str,
    evidence_sources: List[EvidenceSource],
    raw_label: Optional[str] = None,
) -> int:
    """Resolve both endpoints and upsert the Relationship + its Evidence. Idempotent."""
    source_node = resolve_endpoint(conn, source, evidence_sources)
    target_node = resolve_endpoint(conn, target, evidence_sources)
    relationship_id = upsert_relationship(conn, source_node, target_node, relation_type, raw_label)
    record_relationship_evidence(conn, relationship_id, evidence_sources)
    return relationship_id
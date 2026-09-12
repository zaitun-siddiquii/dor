"""Normalize MusicBrainz API responses (as returned by musicbrainzngs) into
DOR's edge model.

Kept dependency-free (no network, no DB) so it can be unit tested directly
against fixture payloads.

musicbrainzngs represents each relationship list as a key named
"<target-type>-relation-list" (e.g. "recording-relation-list",
"work-relation-list", "artist-relation-list") on the source entity dict.
Each relation item carries a "type" (relation type, e.g. "cover", "remix",
"samples"), an optional "direction" ("backward" if the source is the target
of the relationship in MB's canonical direction), an "attribute-list", and a
nested dict for the target entity keyed by its type (e.g. "recording",
"work", "artist").
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

RELATION_LIST_SUFFIX = "-relation-list"


@dataclass
class Edge:
    source_mbid: str
    target_mbid: str
    source_entity_type: str
    target_entity_type: str
    relation_type: str
    direction: str = "forward"
    attributes: List[str] = field(default_factory=list)
    evidence_url: Optional[str] = None

    def as_row(self):
        return {
            "source_mbid": self.source_mbid,
            "target_mbid": self.target_mbid,
            "source_entity_type": self.source_entity_type,
            "target_entity_type": self.target_entity_type,
            "relation_type": self.relation_type,
            "direction": self.direction,
            "attributes": self.attributes,
            "evidence_url": self.evidence_url,
        }


def extract_edges(
    source_mbid: str, source_entity_type: str, entity_data: Dict[str, Any]
) -> List[Edge]:
    """Extract every relationship found on a single MusicBrainz entity payload.

    `entity_data` is the inner entity dict, e.g. `response["recording"]`.
    Returns an empty list if the entity has no relationships included or
    none exist — that absence is itself meaningful signal for DOR (it tells
    us MusicBrainz has no recorded lineage for this entity).
    """
    edges = []
    for key, relation_list in entity_data.items():
        if not key.endswith(RELATION_LIST_SUFFIX):
            continue
        target_entity_type = key[: -len(RELATION_LIST_SUFFIX)]
        for relation in relation_list:
            target = relation.get(target_entity_type)
            if not target or "id" not in target:
                continue
            direction = relation.get("direction", "forward")
            attributes = relation.get("attribute-list", [])
            edges.append(
                Edge(
                    source_mbid=source_mbid,
                    target_mbid=target["id"],
                    source_entity_type=source_entity_type,
                    target_entity_type=target_entity_type,
                    relation_type=relation.get("type", "unknown"),
                    direction=direction,
                    attributes=attributes,
                    evidence_url=f"https://musicbrainz.org/{target_entity_type}/{target['id']}",
                )
            )
    return edges


def entity_row(mbid: str, entity_type: str, entity_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build the `entities` table row for a fetched entity."""
    return {
        "mbid": mbid,
        "entity_type": entity_type,
        "name": entity_data.get("title") or entity_data.get("name") or "",
        "disambiguation": entity_data.get("disambiguation"),
        "raw": entity_data,
    }

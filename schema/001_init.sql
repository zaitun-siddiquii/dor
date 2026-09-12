-- DOR — Follow the Thread
-- Milestone 1 schema: minimal entity + relationship (edge) model.
--
-- Design choice: a single directed edge table rather than a graph database.
-- At this stage we don't yet know real query patterns or data volume, and
-- Postgres (Supabase) handles shallow graph traversal fine via repeated
-- lookups or recursive CTEs. Revisit only if this becomes a bottleneck.

CREATE TABLE IF NOT EXISTS entities (
    id              SERIAL PRIMARY KEY,
    mbid            UUID NOT NULL UNIQUE,
    entity_type     TEXT NOT NULL,       -- 'recording' | 'work' | 'artist' | 'release-group'
    name            TEXT NOT NULL,
    disambiguation  TEXT,
    raw             JSONB,               -- full MusicBrainz payload for this entity, for audit/reprocessing
    first_seen_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS relationships (
    id                SERIAL PRIMARY KEY,
    source_mbid       UUID NOT NULL,
    target_mbid       UUID NOT NULL,
    source_entity_type TEXT NOT NULL,
    target_entity_type TEXT NOT NULL,
    relation_type     TEXT NOT NULL,      -- e.g. 'cover', 'remix', 'samples', 'mashup', 'performance'
    direction         TEXT NOT NULL DEFAULT 'forward',
    attributes        JSONB,              -- MB relationship attributes (e.g. translated, instrumental)
    evidence_url      TEXT,               -- link back to the MusicBrainz relationship/entity for verification
    ingested_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_mbid, target_mbid, relation_type)
);

CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships (source_mbid);
CREATE INDEX IF NOT EXISTS idx_relationships_target ON relationships (target_mbid);
CREATE INDEX IF NOT EXISTS idx_entities_type ON entities (entity_type);

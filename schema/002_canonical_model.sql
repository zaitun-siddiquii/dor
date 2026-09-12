-- DOR — Follow the Thread
-- Canonical data model, source-agnostic (see README for the reasoning).
--
-- Supersedes 001_init.sql's `entities` / `relationships` tables, which were
-- a MusicBrainz-only raw cache built to test coverage during Milestone 1.
-- That test is done and its finding (MB lineage coverage for Indian film
-- music is too sparse to build on) is why this model exists. The old
-- tables held no data worth preserving (7 rows, none of them actual
-- lineage edges), so this migration drops and replaces them rather than
-- keeping both around.
--
-- Four entities: Track, Composition, Relationship, Evidence. Relationship
-- endpoints are polymorphic (track or composition) because a lineage edge
-- can point at either a specific recording or, for classical/traditional
-- material with no canonical recording, an underlying composition.

DROP TABLE IF EXISTS relationships;
DROP TABLE IF EXISTS entities;

-- Recording-level entity: the default endpoint for lineage edges.
CREATE TABLE IF NOT EXISTS tracks (
    id                SERIAL PRIMARY KEY,
    title             TEXT NOT NULL,
    normalized_title  TEXT NOT NULL,
    artists           TEXT[],
    composer          TEXT,
    lyricist          TEXT,
    film_or_album     TEXT,
    year              INTEGER,
    language          TEXT,
    industry          TEXT,          -- e.g. Bollywood, Tollywood, Kollywood
    external_ids      JSONB,         -- {"mbid": "...", "whosampled_url": "...", ...} -- crosswalk, not source of truth
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_tracks_normalized_title ON tracks (normalized_title);
CREATE INDEX IF NOT EXISTS idx_tracks_external_ids ON tracks USING GIN (external_ids);

-- Composition: minimal, deliberately thin. Only exists to be a valid
-- relationship endpoint when there's no canonical recording to point to
-- (a raga, a traditional/folk composition, an anonymous tune).
CREATE TABLE IF NOT EXISTS compositions (
    id                SERIAL PRIMARY KEY,
    title             TEXT NOT NULL,
    normalized_title  TEXT NOT NULL,
    attributed_to     TEXT,          -- composer name, or 'traditional' / 'anonymous'
    tradition         TEXT,          -- e.g. 'Carnatic', 'Hindustani classical', 'Punjabi folk'
    external_ids      JSONB,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_compositions_normalized_title ON compositions (normalized_title);

-- Lineage edge. Polymorphic on both ends: 'track' or 'composition'.
-- No FK constraint on source_id/target_id since they can reference either
-- table -- integrity is enforced at the application layer, the standard
-- trade-off for a polymorphic association in Postgres.
CREATE TABLE IF NOT EXISTS relationships (
    id             SERIAL PRIMARY KEY,
    source_id      INTEGER NOT NULL,
    source_type    TEXT NOT NULL CHECK (source_type IN ('track', 'composition')),
    target_id      INTEGER NOT NULL,
    target_type    TEXT NOT NULL CHECK (target_type IN ('track', 'composition')),
    relation_type  TEXT NOT NULL CHECK (
        relation_type IN ('remake', 'cover', 'sample', 'interpolation', 'remix', 'adaptation', 'influence')
    ),
    raw_label      TEXT,             -- the source's own wording, e.g. "recreation", "samples material"
    attributes     JSONB,            -- e.g. sample timestamps, language pair, arranger
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, source_type, target_id, target_type, relation_type)
);

CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships (source_id, source_type);
CREATE INDEX IF NOT EXISTS idx_relationships_target ON relationships (target_id, target_type);

-- Provenance for a Track, a Composition, or a Relationship. A claim's
-- trust level is derived (unverified = 1 source, corroborated = 2+
-- independent sources), not stored -- no single source, including
-- WhoSampled, is treated as authoritative by itself.
CREATE TABLE IF NOT EXISTS evidence (
    id            SERIAL PRIMARY KEY,
    subject_type  TEXT NOT NULL CHECK (subject_type IN ('track', 'composition', 'relationship')),
    subject_id    INTEGER NOT NULL,
    source_name   TEXT NOT NULL,     -- e.g. 'musicbrainz', 'whosampled', 'wikipedia', 'manual'
    source_url    TEXT,
    retrieved_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_evidence_subject ON evidence (subject_type, subject_id);
# DOR — Follow the Thread

Evidence-backed music lineage and discovery platform for Indian music: tracing
how songs connect across generations, languages, artists, films, and
industries through remakes, recreations, samples, interpolations, covers,
adaptations, and influences.

This repository is the fresh, from-scratch implementation. No frontend yet.

## Milestone 1 — real lineage data, end to end

**Goal:** prove we can pull real relationship data from MusicBrainz for
Indian film music, normalize it into a lineage schema, store it, and query
"what is this song connected to." No UI, no mock data.

**Scope:**
- `ingestion/` — MusicBrainz client + normalizer + a CLI that ingests a seed
  set of real songs into Postgres.
- `schema/` — Postgres schema: entities + a directed relationships (edge) table.
- `query/` — lineage traversal (BFS) over the edge table.
- `tests/` — unit tests for normalization and traversal logic, no network or DB required.

**Deliberately out of scope for now:** frontend, auth, deployment, a graph
database, any data source beyond MusicBrainz. See "Open question" below —
we need real ingestion results before deciding any of that is warranted.

## Why this schema, why Postgres

Lineage is a graph, but at this scale (a few hundred to low-thousands of
edges) a plain directed edge table in Postgres — `entities` +
`relationships` — is sufficient, with traversal done via BFS (see
`query/lineage.py`) or a recursive CTE later if that becomes a bottleneck.
Introducing a dedicated graph database now would be solving a scale problem
we don't have yet.

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL (Supabase) and MB_CONTACT
```

## Run ingestion

```bash
python -m ingestion.ingest
```

This makes real, rate-limited calls to the MusicBrainz API for the seed
songs in `ingestion/seeds.py`, applies `schema/001_init.sql` if needed, and
upserts entities + relationships into Postgres. It logs how many
relationships MusicBrainz actually has for each seed — including zero,
which is a real and expected possible outcome.

## Query lineage

```bash
python -m query.lineage <musicbrainz-recording-mbid>
```

Prints every relationship reachable within 3 hops of that recording.

## Tests

```bash
pytest
```

Tests cover normalization (MusicBrainz payload → edges) and BFS traversal
logic against fixtures/in-memory data — no live API calls or database
required, so they run anywhere including CI.

## Open question this milestone answers

MusicBrainz's relationship model covers what DOR needs conceptually (cover,
remix, samples, mashup, performance/work relationships). What's unverified
is **coverage depth for Indian film music** specifically, since MusicBrainz's
contributor base skews toward Western catalogs. Running `ingestion/ingest.py`
against the seed list is the actual test of that — the log output (edges
found per seed) tells us whether MusicBrainz alone is a viable foundation or
whether we need a second source (e.g. Wikipedia infoboxes, Discogs) sooner
than planned.

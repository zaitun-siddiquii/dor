"""Seed lineage records for the reusable ingestion path (ingestion/lineage_ingest.py).

Each record is an external, evidence-backed lineage claim: two endpoint
descriptions (resolved to existing or new Track/Composition rows), a
canonical relation_type, the source's own wording, and the evidence
backing the claim.
"""
LINEAGE_SEEDS = [
    {
        # Matches the existing MusicBrainz-ingested tracks exactly (see
        # README): "Tamma Tamma (instrumental)" is the real stored title
        # for the original -- exact-match resolution, no fuzzy matching.
        "source": {"kind": "track", "title": "Tamma Tamma Again", "artist": "Badshah"},
        "target": {"kind": "track", "title": "Tamma Tamma (instrumental)"},
        "relation_type": "remake",
        "raw_label": "recreation",
        "evidence": [
            {"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Badrinath_Ki_Dulhania"},
            {
                "source_name": "whosampled",
                "source_url": "https://www.whosampled.com/remix/776024/Bappi-Lahiri-Badshah-Anuradha-Paudwal-Tamma-Tamma-Again-Anuradha-Paudwal-Bappi-Lahiri-Tamma-Tamma-Loge/",
            },
        ],
    },
]
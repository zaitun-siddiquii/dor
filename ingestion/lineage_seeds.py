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
{
        "source": {"kind": "track", "title": "Ek Do Teen", "artist": "Shreya Ghoshal"},
        "target": {"kind": "track", "title": "Ek Do Teen Char"},
        "relation_type": "remake",
        "raw_label": "remake",
        "evidence": [
            {"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Ek_Do_Teen_(song)"},
            {"source_name": "journalism", "source_url": "https://gulfnews.com/entertainment/bollywood/jacqueline-fernandez-on-madhuri-dixits-ek-do-teen-1.2188944"},
        ],
    },
{
        # New stub: "The Humma Song" doesn't exist as a MusicBrainz-ingested
        # track. Title is deliberately distinct from the original "Humma
        # Humma" to avoid the resolver collapsing both onto one track.
        "source": {"kind": "track", "title": "The Humma Song", "artist": "Badshah"},
        "target": {"kind": "track", "title": "Humma Humma"},
        "relation_type": "cover",
        "raw_label": "cover version",
        "evidence": [
            {"source_name": "wikipedia", "source_url": "https://en.wikipedia.org/wiki/Ok_Jaanu"},
            {"source_name": "journalism", "source_url": "https://scroll.in/reel/824873/sorry-folks-the-uproar-over-the-reworked-humma-humma-in-ok-jaanu-is-misplaced"},
        ],
    },
{
        # Deliberately NOT the Sooryavanshi recreation: that version reused
        # the same singers as the 1994 original, which our exact-match
        # resolver can't disambiguate without year/film matching (not
        # built yet). This is a different, cleanly-distinct cover instead.
        "source": {"kind": "track", "title": "Tip Tip", "artist": "Badshah"},
        "target": {"kind": "track", "title": "Tip Tip Barsa Pani"},
        "relation_type": "cover",
        "raw_label": "cover",
        "evidence": [
            {"source_name": "whosampled", "source_url": "https://www.whosampled.com/cover/979469/Badshah-Jonita-Gandhi-Tip-Tip-Viju-Shah-Alka-Yagnik-Udit-Narayan-Tip-Tip-Barsa-Paani/"},
            {"source_name": "journalism", "source_url": "https://www.bollywoodlife.com/news-gossip/badshah-and-jonita-gandhis-rendition-of-tip-tip-barsa-pani-for-zee5-lockdown-will-get-you-grooving-watch-video-1258710/"},
        ],
    },
{
        # New stub: the real original title is "Saaki" (Musafir, 2004),
        # not "Saki Saki" -- verified before writing, not assumed.
        "source": {"kind": "track", "title": "O Saki Saki", "artist": "Neha Kakkar"},
        "target": {"kind": "track", "title": "Saaki"},
        "relation_type": "remake",
        "raw_label": "remake",
        "evidence": [
            {"source_name": "whosampled", "source_url": "https://www.whosampled.com/sample/849025/Neha-Kakkar-Tulsi-Kumar-Vishal-Shekhar-Tanishk-Bagchi-B-Praak-O-Saki-Saki-Vishal-Shekhar-Sukhwinder-Singh-Sunidhi-Chauhan-Saaki/"},
            {"source_name": "other", "source_url": "https://tabs.ultimate-guitar.com/tab/misc-soundtrack/batla-house-o-saki-saki-chords-2785408"},
        ],
    },
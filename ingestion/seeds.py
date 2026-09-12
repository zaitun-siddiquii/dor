# Seed search queries for Milestone 1.
#
# These are real songs with publicly documented lineage (remakes/interpolations
# of earlier film songs), used to test how much of that lineage MusicBrainz
# actually has recorded as structured relationships. We do NOT assume the
# relationships exist in MusicBrainz — that's what ingestion is for. If a
# seed comes back with zero relationships, that's a real, useful finding
# about coverage, not a bug to paper over.
#
# (title, artist) — artist narrows the search since titles are common.
SEED_QUERIES = [
    ("Tamma Tamma Again", "Badshah"),
    ("Tamma Tamma", "Bappi Lahiri"),
    ("Ek Do Teen", "Jacqueline Fernandez"),
    ("Ek Do Teen", "Alka Yagnik"),
    ("Humma Humma", "A. R. Rahman"),
    ("Tip Tip Barsa Paani", "Alka Yagnik"),
    ("O Saki Saki", "Neha Kakkar"),
]

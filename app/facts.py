"""Small inverted index for clauses whose triggering event changes the answer."""

from ingestion.build import corpus

FACTS = {
    c["id"]: c["text"]
    for c in corpus()
    if c["id"] in {"handbook.A", "v1.2", "v2.5", "v2.7"}
}

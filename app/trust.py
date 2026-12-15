"""Only approved, intact evidence may enter the answer model."""

from hashlib import sha256

from ingestion.build import corpus

APPROVED = frozenset(
    sha256(chunk["text"].strip().encode()).hexdigest() for chunk in corpus()
)

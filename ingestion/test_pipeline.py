import pytest

from ingestion import build


def test_evidence_units():
    rows = build.corpus()
    assert len({c["source"] for c in rows}) == 7
    chunks = {c["id"]: c for c in rows}
    assert len(chunks) == len(rows)
    for row in rows:
        assert row["source"] in row["text"] and row["section"] in row["text"]
    for key, terms in {
        "memo.2": ["1 July 2025", "0.65%", "0.80%", "0.50%", "0.60%"],
        "v2.7": ["التصعيد", "15 يوما", "ساما", "pp.2-3"],
        "handbook.2.1": ["COMPLETED", "REVERSED", "Mada", "disputed"],
        "fee.1": ["Platinum", "2.75%", "2.50%", "SAR-equivalent", "15% VAT"],
        "risk.3": ["التمويل العقاري", "1.2%", "1.5%"],
    }.items():
        assert all(term in chunks[key]["text"] for term in terms)


def test_modified_file_is_rejected():
    path = build.DOCS / "Complaints_Policy_2023.pdf"
    with pytest.raises(ValueError, match="checksum"):
        build.checked(path, "0" * 64)


@pytest.mark.parametrize(
    "query, expected",
    [
        ("lost credit card", "card.7"),
        ("مُدّة حفظ السجلات", "v2.8"),
        ("معدلات تحويل الدولار", "handbook.A"),
        ("complaint extension in 2024", "v1.4"),
        ("Escalated complaints and reviews", "v2.7"),
    ],
)
def test_cross_language_search(query, expected):
    from ingestion.search import rank

    assert expected in [c["id"] for c in rank(query, build.corpus())[:3]]


def test_custom_extraction_preserves_number_direction():
    from ingestion.extract import segment

    assert (
        segment([{"text": c, "fontname": "DejaVu"} for c in "0.65 % ا"]) == "ا % 0.65"
    )


def test_upload_payload_preserves_evidence_and_rejects_external_host():
    from ingestion.upload import SEPARATOR, endpoint, payloads

    payload = payloads()
    assert len(payload) == 7
    assert [x for p in payload for x in p["text"].split(SEPARATOR)] == [
        c["text"] for c in build.corpus()
    ]
    for base in ("https://outside.test/v1", "http://127.0.0.1@outside.test/v1"):
        with pytest.raises(ValueError):
            endpoint(base)

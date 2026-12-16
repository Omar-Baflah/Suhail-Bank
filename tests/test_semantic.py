"""Isolated policy primitives. No model calls or dialogue replay."""

import pytest

from app import evidence, ground, query


@pytest.mark.parametrize(
    "terms, key, expected",
    [
        ("complaint review deadline", "v2.7", "15 calendar days"),
        ("رسوم شكوى معالجة ٢٠٢٤", "v1.2", "7 calendar days"),
        ("fraud complaint resolution deadline", "v2.5", "3 calendar days"),
        ("GBP reporting FX", "handbook.A", "4.75 SAR"),
        ("سعر صرف الدرهم", "handbook.A", "1.02 SAR"),
    ],
)
def test_bound_values(terms, key, expected):
    context = evidence.main(terms, [])["context"]
    assert evidence.FACTS[key].splitlines()[0] in context
    assert expected in evidence.main(terms, [])["direct"]


def test_event_mismatch_and_invalid_dates():
    for tokens in (
        "complaint review deadline 2024",
        "complaint review policy cycle",
        "GBP reporting FX 2022",
        "complaint retention period",
    ):
        assert evidence.main(tokens, [])["context"] == ""


def test_expansion_preserves_iso_and_event():
    assert "GBP" in query.main("الجنيه الإسترليني")["search"]
    assert "تاريخ الإغلاق" in query.main("complaint review")["search"]


def test_deadline_is_not_interchangeable_with_retention_or_extension():
    context = evidence.FACTS["v2.7"] + "\n" + evidence.FACTS["v2.5"]
    draft = '{"answer":"Review within 3 days from closure.","sources":[1,2]}'
    assert "Insufficient" in ground.main(context, draft, "en")["answer"]


def test_policy_start_date_and_calendar():
    assert not evidence.main("fraud complaint deadline 2023-02-01", [])["context"]
    assert "تقويميا" in evidence.main("مراجعة الشكوى مهلة", [], "ar")["direct"]

from app.query import main


def test_cardholder_alone_does_not_imply_dispute():
    query = main("cardholder cancellation and refund")["search"]
    assert "إلغاء البطاقة" in query
    assert "الاعتراض" not in query


def test_fraud_deadline_uses_policy_heading():
    assert "المدد الزمنية" in main("شكوى احتيال")["search"]

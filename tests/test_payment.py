import json

from app.verify_answer import main


def test_excess_balance_is_not_a_fee():
    evidence = (
        "[الشروط_والأحكام_البطاقات_الائتمانية.pdf §4 p.1]\nمبالغ متجاوزة للحد الائتماني"
    )
    draft = json.dumps(
        {"answer": "Include overdue and over-the-limit charges.", "sources": [1]}
    )
    assert "over-limit amounts" in main(evidence, draft, "en")["answer"]
    assert "charges" in main("[elsewhere]\nOther clause", draft, "en")["answer"]

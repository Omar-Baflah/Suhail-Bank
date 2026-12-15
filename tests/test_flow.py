from app.route import main


def test_followup():
    state = '{"language":"ar","action":"compute_kpi","params":{"period":"2025-Q2","metric":"dispute_rate"}}'
    r = main("Q3?", "{}", state)
    assert (
        r["language"] == "ar"
        and "2025-Q3" in r["payload"]
        and r["action"] == "compute_kpi"
    )

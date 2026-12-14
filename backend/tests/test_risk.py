from datetime import date, timedelta
from backend.app.risk import assess

DAY = date(2026, 4, 1)


def test_thresholds():
    assert assess(DAY, DAY + timedelta(days=30), 100, 70, 2, DAY)["score"] == 30
    result = assess(DAY, DAY, 100, 69, 3, DAY - timedelta(days=14))
    assert (result["score"], result["category"]) == (100, "High Risk")


def test_absence_and_expiry():
    result = assess(DAY, DAY - timedelta(days=1), 0, 12, 0, None)
    assert result["score"] == 0
    assert len(result["warnings"]) == 3

from decimal import Decimal

from app.modules.reporting.kpi import cure_rate, roll_rate


def test_cure_rate_reports_known_denominator_and_missing_end():
    rows = [
        ("A", "EARLY", "CURRENT", Decimal("0")),
        ("B", "EARLY", "MID", Decimal("200")),
        ("C", "EARLY", "EARLY", Decimal("150")),
        ("D", "LATE", "CURRENT", Decimal("0")),
        ("E", "MID", None, None),
    ]
    result = cure_rate(rows)
    assert result == {"numerator": 2, "denominator": 4, "rate": "0.5000", "missing_end": 1}


def test_roll_rate_includes_zero_cells_and_unknown_end():
    rows = [("A", "EARLY", "CURRENT"), ("B", "EARLY", "MID"), ("C", "LATE", None)]
    result = roll_rate(rows, ["CURRENT", "EARLY", "MID", "LATE"])
    assert result["EARLY"] == {"CURRENT": 1, "EARLY": 0, "MID": 1, "LATE": 0, "UNKNOWN": 0}
    assert result["LATE"] == {"CURRENT": 0, "EARLY": 0, "MID": 0, "LATE": 0, "UNKNOWN": 1}

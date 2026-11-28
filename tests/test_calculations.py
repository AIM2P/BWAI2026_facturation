from decimal import Decimal

from src.calculations import compute_totals, line_ht, money, to_decimal


def test_line_rounding_half_up():
    assert line_ht("3", "0.5") == Decimal("2")  # 1.5 -> 2
    assert money("2.5") == Decimal("3")


def test_totals_per_line_vat():
    items = [
        {"quantite": 3, "prixUnitaire": 645000, "tva": 18},
        {"quantite": 3, "prixUnitaire": 340000, "tva": 9},
    ]
    t = compute_totals(items)
    assert t["totalHT"] == Decimal("2955000")
    assert t["totalTVA"] == Decimal("348300") + Decimal("91800")
    assert t["totalTTC"] == t["totalHT"] + t["totalTVA"]


def test_discount_before_tax_rounded_per_line():
    # 12 × 24 500 = 294 000 ; remise 5 % = 14 700 ; HT 279 300 ; TVA 18 % = 50 274
    t = compute_totals([{"quantite": 12, "prixUnitaire": 24500, "tva": 18, "remise": 5}])
    assert (t["totalHT"], t["totalRemise"], t["totalTVA"]) == (Decimal("279300"), Decimal("14700"), Decimal("50274"))
    assert line_ht(3, "333", "10") == Decimal("899")  # brut 999, remise 99,9 -> 100


def test_to_decimal_formats():
    assert to_decimal("1 935 000") == Decimal("1935000")
    assert to_decimal("1.935.000") == Decimal("1935000")
    assert to_decimal("12,5") == Decimal("12.5")
    assert to_decimal("645 000 FCFA") == Decimal("645000")
    assert to_decimal("") is None and to_decimal("abc") is None

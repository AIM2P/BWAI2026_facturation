from datetime import date
from decimal import Decimal

import pytest

from src.dunning import classify, draft_reminder, overdue_days
from src.extractor import extract_invoice_fields
from src.fiscal_benin import validate_benin_document

GOOD = """Société Atlantique SARL
IFU : 3202600123456
Facture N° FAC-2026-001
Date : 2026-10-01
Total HT : 250 000
TVA 18 % : 45 000
Total TTC : 295 000
Code MECeF : BJ-MECEF-9921A
"""


def test_extractor_and_conforme():
    f = extract_invoice_fields(GOOD)
    assert f["ifu"] == "3202600123456" and f["montant_ht"] == "250000" and f["tva_18"] == "45000"
    assert validate_benin_document(f)["statut"] == "CONFORME"


def test_wrong_tva_and_missing_mecef_flagged():
    f = extract_invoice_fields(GOOD.replace("45 000", "30 000").replace("Code MECeF : BJ-MECEF-9921A", ""))
    r = validate_benin_document(f)
    codes = {a.code for a in r["anomalies"]}
    assert r["statut"] == "A_VERIFIER" and {"TVA_ECART", "MECEF_ABSENT", "TTC_INCOHERENT"} <= codes


def test_tolerance_and_aib():
    f = {"montant_ht": "100000", "tva_18": "18005", "aib": "1000", "montant_ttc": "119005", "code_mecef": "BJ-MECEF-1234"}
    assert validate_benin_document(f)["statut"] == "CONFORME"


@pytest.mark.parametrize("days,level", [(0, 0), (1, 1), (14, 1), (15, 2), (29, 2), (30, 3), (99, 3)])
def test_levels(days, level):
    assert classify(days)["niveau"] == level


def test_overdue_days():
    assert overdue_days("2026-10-15", date(2026, 11, 24)) == 40


def test_reminder_contains_exact_amount():
    d = draft_reminder("Client X", "FAC-1", Decimal("295000"), 40)
    assert d["niveau"] == 3 and "295 000" in d["brouillon"] and d["source"] == "template"


def test_ollama_down_falls_back():
    d = draft_reminder("C", "F", Decimal("1000"), 5, use_ollama=True, url="http://127.0.0.1:9/x")
    assert d["source"] == "template"

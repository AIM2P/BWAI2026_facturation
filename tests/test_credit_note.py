"""Avoirs : correction d'une facture émise sans jamais la modifier (T12 du plan de tests)."""
import json
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from src.invoice_service import InvoiceService, ServiceError

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
YEAR = date.today().year
# inv-001 (émise) : 12 × 645 000 + 3 × 385 000, TVA 18 % -> TTC 10 496 100
INV, TTC = "inv-001", 10_496_100


@pytest.fixture
def svc(tmp_path):
    s = InvoiceService(str(tmp_path / "t.db"), str(tmp_path / "up"), use_llm=False)
    s.seed(SEED)
    return s


def test_total_credit_note(svc):
    av = svc.create_credit_note(INV, None, "Commande annulée par le client", "Awa Traoré")
    assert av["numero"] == f"AV-{YEAR}-00001" and av["statut"] == "emise" and av["typeDocument"] == "avoir"
    assert av["avoirDe"] == INV and av["motif"] == "Commande annulée par le client"
    assert av["totals"]["totalTTC"] == -TTC
    assert all(it["quantite"] < 0 for it in av["items"])
    orig = svc.get_invoice(INV)
    assert orig["resteDu"] == 0 and orig["montantCredite"] == TTC and orig["avoirs"][0]["numero"] == av["numero"]
    assert orig["items"][0]["quantite"] == 12  # la facture d'origine n'a pas bougé
    with pytest.raises(ServiceError, match="Rien à créditer"):
        svc.create_credit_note(INV, None, "encore", "Awa Traoré")
    with pytest.raises(ServiceError, match="soldée"):
        svc.record_payment(INV, None, "Awa Traoré")
    assert all(r["invoiceId"] != INV for r in svc.reminders(date(2026, 11, 24)))


def test_partial_credit_note_and_cap(svc):
    av = svc.create_credit_note(INV, [{"ligneId": "inv-001-1", "quantite": 2}], "2 PC retournés", "a")
    assert av["totals"]["totalTTC"] == -(2 * 645_000 * 118 // 100)
    orig = svc.get_invoice(INV)
    assert orig["resteDu"] == TTC - 1_522_200
    relance = next(r for r in svc.reminders(date(2026, 11, 24)) if r["invoiceId"] == INV)
    assert relance["montantTTC"] == TTC - 1_522_200
    with pytest.raises(ServiceError, match="10 restant"):
        svc.create_credit_note(INV, [{"ligneId": "inv-001-1", "quantite": 11}], "trop", "a")
    second = svc.create_credit_note(INV, [{"ligneId": "inv-001-1", "quantite": 10}], "reste des PC", "a")
    assert second["numero"] == f"AV-{YEAR}-00002"
    assert len(svc.get_invoice(INV)["avoirs"]) == 2


def test_refusals(svc):
    with pytest.raises(ServiceError, match="facture émise"):
        svc.create_credit_note("inv-005", None, "x", "a")  # pas encore émise : on la modifie, pas d'avoir
    with pytest.raises(ServiceError, match="motif"):
        svc.create_credit_note(INV, None, "   ", "a")
    with pytest.raises(ServiceError, match="Rien à créditer"):
        svc.create_credit_note(INV, [{"ligneId": "inv-001-1", "quantite": 0}], "x", "a")
    with pytest.raises(ServiceError, match="invalide"):
        svc.create_credit_note(INV, [{"ligneId": "inv-001-1", "quantite": -1}], "x", "a")
    av = svc.create_credit_note(INV, None, "x", "a")
    with pytest.raises(ServiceError, match="avoir sur un avoir"):
        svc.create_credit_note(av["id"], None, "x", "a")
    with pytest.raises(ServiceError):
        svc.update_invoice(av["id"], {"objet": "y"}, "a")
    with pytest.raises(ServiceError, match="avoir"):
        svc.record_payment(av["id"], None, "a")


def test_idempotency_key(svc):
    a = svc.create_credit_note(INV, [{"ligneId": "inv-001-2", "quantite": 1}], "x", "a", idempotency_key="k-1")
    b = svc.create_credit_note(INV, [{"ligneId": "inv-001-2", "quantite": 1}], "x", "a", idempotency_key="k-1")
    assert a["id"] == b["id"]
    assert sum(1 for i in svc.list_invoices() if i["typeDocument"] == "avoir") == 1
    assert any("Rejeu ignoré" in e["libelle"] for e in svc.list_audit())


def test_credit_note_pdf_and_audit(svc):
    av = svc.create_credit_note(INV, None, "Erreur de client", "Awa Traoré")
    text = "".join(p.get_text() for p in fitz.open(stream=svc.pdf(av["id"])[0], filetype="pdf"))
    assert "AVOIR" in text and "FAC-" in text and "Erreur de client" in text and "-10 496 100" in text
    orig_text = "".join(p.get_text() for p in fitz.open(stream=svc.pdf(INV)[0], filetype="pdf"))
    assert av["numero"] in orig_text
    e = next(e for e in svc.list_audit() if e["action"] == "avoir")
    assert e["utilisateur"] == "Awa Traoré" and "Avoir total" in e["libelle"]


def test_credit_note_api(tmp_path):
    client = TestClient(create_app(str(tmp_path / "a.db"), str(tmp_path / "up"), dist=str(tmp_path / "nodist")))
    assert client.post("/api/auth/login", json={"login": "awa", "motDePasse": "awa-bwai2026"}).status_code == 200
    r = client.post(f"/api/invoices/{INV}/credit-note",
                    json={"motif": "Retour", "lignes": [{"ligneId": "inv-001-2", "quantite": 3}], "cleIdempotence": "u1"})
    assert r.status_code == 200 and r.json()["numero"].startswith("AV-")
    again = client.post(f"/api/invoices/{INV}/credit-note",
                        json={"motif": "Retour", "lignes": [{"ligneId": "inv-001-2", "quantite": 3}], "cleIdempotence": "u1"})
    assert again.json()["id"] == r.json()["id"]
    refused = client.post("/api/invoices/inv-005/credit-note", json={"motif": "x"})
    assert refused.status_code == 409

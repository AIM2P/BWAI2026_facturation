"""Plan de tests métier (docs/TEST_PLAN.md) sur le service, avec les PDF de démonstration."""
import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from scripts.make_demo_pdfs import DEMO_DOCS
from src.document_parser import parse_with_ollama
from src.invoice_service import InvoiceService, ServiceError
from src.pdf_generator import make_source_pdf

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
VALID, ANOMALIES, DEVIS = DEMO_DOCS.keys()


@pytest.fixture
def svc(tmp_path):
    s = InvoiceService(str(tmp_path / "t.db"), str(tmp_path / "up"), use_llm=False)
    s.seed(SEED)
    return s


def upload(svc, name=None, spec=None, filename=None):
    data = make_source_pdf(spec or DEMO_DOCS[name])
    return svc.import_document(filename or name or "doc.pdf", data, "Awa Traoré")


def anomalies_of(svc, inv_id):
    return {a["code"]: a for a in svc.list_anomalies() if a["invoiceId"] == inv_id}


def to_invoice(svc, name=None, spec=None):
    doc, _ = upload(svc, name, spec)
    return doc, svc.create_invoice_from_document(doc["id"], None, "Awa Traoré")


# --- T01 parcours nominal --------------------------------------------------------------
def test_t01_valid_document_full_cycle(svc):
    doc, inv = to_invoice(svc, VALID)
    ext = doc["extraction"]
    assert doc["statutExtraction"] == "termine" and doc["type"] == "facture_fournisseur"
    assert ext["client"] == {"value": "Ministère des Finances Publics", "confidence": "valide",
                             "source": "Client : Ministère des Finances Publics", "page": 1}
    assert ext["totalTTCCalcule"] == (3 * 645000 + 1200000) * 118 // 100  # 3 699 300
    assert inv["statut"] == "en_attente_validation" and inv["numero"].startswith("PROV-")
    assert inv["anomalieCount"] == 0
    assert svc.approve(inv["id"], "Awa Traoré")["statut"] == "approuvee"
    emitted = svc.emit(inv["id"], "Awa Traoré")
    assert emitted["statut"] == "emise" and emitted["numero"] == f"FAC-{date.today().year}-00005"
    assert emitted["numeroProvisoire"] == inv["numero"]


# --- T02 / T03 / T04 : devis avec client inconnu, article inconnu, quantité manquante ---
def test_t02_t03_t04_devis_blocked(svc):
    doc, inv = to_invoice(svc, DEVIS)
    ext = doc["extraction"]
    assert doc["type"] == "devis"
    assert ext["client"]["confidence"] == "a_verifier" and "référentiel" in ext["client"]["message"]
    assert ext["items"][1]["designation"]["confidence"] == "a_verifier"
    assert ext["items"][1]["quantite"] == {"value": 0, "confidence": "a_verifier", "message": "Quantité absente",
                                           "source": ext["items"][1]["quantite"]["source"], "page": 1}
    an = anomalies_of(svc, inv["id"])
    assert an["CLIENT_INCONNU"]["severite"] == "majeure"
    assert an["PRODUIT_INCONNU"]["severite"] == "mineure"
    assert an["QUANTITE_INVALIDE"]["severite"] == "critique"
    with pytest.raises(ServiceError, match="bloquante"):
        svc.approve(inv["id"], "Awa Traoré")
    with pytest.raises(ServiceError, match="critique"):
        svc.set_anomaly_status(an["QUANTITE_INVALIDE"]["id"], "acceptee", "Awa Traoré")


def test_t05_missing_price(svc):
    spec = dict(DEMO_DOCS[VALID], numero="TS-PRIX-ABSENT", lines=[("MAT-PC-PRO", 'Ordinateur portable professionnel 15"', 2, None, 18)])
    doc, inv = to_invoice(svc, spec=spec)
    assert doc["extraction"]["items"][0]["prixUnitaire"]["message"] == "Prix unitaire absent"
    assert anomalies_of(svc, inv["id"])["PRIX_INVALIDE"]["severite"] == "critique"


# --- T06 / T08 : prix hors tolérance, TVA, total imprimé faux ---------------------------
def test_t06_t08_price_vat_and_total(svc):
    doc, inv = to_invoice(svc, ANOMALIES)
    ext = doc["extraction"]
    assert ext["items"][0]["prixUnitaire"]["confidence"] == "incoherent"
    assert ext["items"][1]["tva"]["confidence"] == "incoherent"
    assert ext["totalTTCOcr"]["confidence"] == "incoherent" and "4 300" in ext["totalTTCOcr"]["message"]
    assert ext["dateEcheance"]["confidence"] == "a_verifier"
    an = anomalies_of(svc, inv["id"])
    assert {"PRIX_HORS_TOLERANCE", "TVA_DIFFERENTE", "TOTAL_SOURCE_INCOHERENT", "ECHEANCE_MANQUANTE",
            "MECEF_ABSENT"} <= set(an)
    # l'humain accepte les écarts majeurs justifiés -> ils ne bloquent plus ; le reste bloque encore
    svc.set_anomaly_status(an["PRIX_HORS_TOLERANCE"]["id"], "acceptee", "Awa Traoré")
    with pytest.raises(ServiceError):
        svc.approve(inv["id"], "Awa Traoré")


def test_correction_resolves_anomaly_automatically(svc):
    _, inv = to_invoice(svc, DEVIS)
    items = inv["items"]
    items[1]["quantite"] = 3
    updated = svc.update_invoice(inv["id"], {"items": items}, "Awa Traoré")
    an = {a["code"]: a for a in svc.list_anomalies() if a["invoiceId"] == inv["id"]}
    assert an["QUANTITE_INVALIDE"]["statut"] == "corrigee"
    assert updated["statut"] == "en_attente_validation"
    # création du client dans le référentiel -> l'anomalie « client inconnu » se résout aussi
    svc.save_partner({"type": "client", "nom": "Boutique Nouvelle Vision"}, "Awa Traoré")
    an = {a["code"]: a for a in svc.list_anomalies() if a["invoiceId"] == inv["id"]}
    assert an["CLIENT_INCONNU"]["statut"] == "corrigee"


def test_manual_corrected_refused_while_still_detected(svc):
    _, inv = to_invoice(svc, DEVIS)
    an = anomalies_of(svc, inv["id"])
    with pytest.raises(ServiceError, match="toujours"):
        svc.set_anomaly_status(an["CLIENT_INCONNU"]["id"], "corrigee", "Awa Traoré")


# --- T07 doublons -------------------------------------------------------------------------
def test_t07_same_pdf_twice(svc):
    data = make_source_pdf(DEMO_DOCS[VALID])  # mêmes octets (ReportLab horodate chaque génération)
    d1, dup1 = svc.import_document(VALID, data, "Awa Traoré")
    d2, dup2 = svc.import_document("copie.pdf", data, "Awa Traoré")
    assert d1["id"] == d2["id"] and not dup1 and dup2
    assert len(svc.list_documents()) == 1


def test_duplicate_source_number_other_file(svc):
    _, first = to_invoice(svc, VALID)
    doc, second = to_invoice(svc, spec=dict(DEMO_DOCS[VALID], date="2026-11-21"))  # autre fichier, même n°
    assert doc["extraction"]["numeroFacture"]["confidence"] == "incoherent"
    assert anomalies_of(svc, second["id"])["DOUBLON"]["severite"] == "critique"
    assert first["id"] != second["id"]


def test_one_invoice_per_document(svc):
    doc, inv = to_invoice(svc, VALID)
    again = svc.create_invoice_from_document(doc["id"], None, "Awa Traoré")
    assert again["id"] == inv["id"]
    with pytest.raises(ServiceError):
        svc.save_extraction(doc["id"], doc["extraction"], "Awa Traoré")


def test_extraction_correction_rechecks_totals(svc):
    doc, _ = upload(svc, ANOMALIES)
    ext = doc["extraction"]
    ext["items"][1]["tva"] = {"value": 18, "confidence": "valide"}
    saved = svc.save_extraction(doc["id"], ext, "Awa Traoré")["extraction"]
    # papier : 12 × 24 500 = 294 000, remise 5 % lue sur le document -> 279 300 HT
    assert ext["items"][1]["remise"]["value"] == 5
    assert saved["totalTVACalcule"] == 2040000 * 18 // 100 + 279300 * 18 // 100
    assert any(e["action"] == "correction" for e in svc.list_audit())


# --- T10 / T11 / T12 ----------------------------------------------------------------------
def test_t10_double_emit_single_number(svc):
    _, inv = to_invoice(svc, VALID)
    svc.approve(inv["id"], "a")
    a, b = svc.emit(inv["id"], "a"), svc.emit(inv["id"], "a")
    assert a["numero"] == b["numero"]
    assert sum(1 for i in svc.list_invoices() if i["numero"] == a["numero"]) == 1
    assert any("Rejeu ignoré" in e["libelle"] for e in svc.list_audit())


def test_minor_anomalies_accepted_at_emission(svc):
    doc, _ = upload(svc, ANOMALIES)
    ext = doc["extraction"]
    ext["items"][1]["tva"] = {"value": 18, "confidence": "valide"}
    ext["dateEcheance"] = {"value": "2026-12-21", "confidence": "valide"}
    inv = svc.create_invoice_from_document(doc["id"], ext, "Awa Traoré")
    for a in anomalies_of(svc, inv["id"]).values():
        if a["severite"] == "majeure":
            svc.set_anomaly_status(a["id"], "acceptee", "Awa Traoré")
    svc.approve(inv["id"], "Awa Traoré")
    emitted = svc.emit(inv["id"], "Awa Traoré")
    assert emitted["anomalieCount"] == 0
    assert anomalies_of(svc, inv["id"])["MECEF_ABSENT"]["statut"] == "acceptee"
    assert any("acceptée à l'émission" in e["libelle"] and e["utilisateur"] == "Awa Traoré" for e in svc.list_audit())


def test_emit_requires_approval(svc):
    _, inv = to_invoice(svc, VALID)
    with pytest.raises(ServiceError, match="approuvée"):
        svc.emit(inv["id"], "a")


def test_edit_after_approval_requires_new_approval(svc):
    _, inv = to_invoice(svc, VALID)
    svc.approve(inv["id"], "a")
    assert svc.update_invoice(inv["id"], {"objet": "modifié"}, "a")["statut"] == "en_attente_validation"


def test_t11_restart_restores_state(tmp_path):
    s1 = InvoiceService(str(tmp_path / "r.db"), str(tmp_path / "up"), use_llm=False)
    s1.seed(SEED)
    s1.approve("inv-005", "a")
    s2 = InvoiceService(str(tmp_path / "r.db"), str(tmp_path / "up"), use_llm=False)
    assert s2.seed(SEED) is False
    assert s2.get_invoice("inv-005")["statut"] == "approuvee"


def test_t12_emitted_invoice_immutable(svc):
    with pytest.raises(ServiceError, match="avoir"):
        svc.update_invoice("inv-001", {"objet": "x"}, "a")
    with pytest.raises(sqlite3.DatabaseError):
        svc.db.execute("UPDATE invoices SET data='{}' WHERE id='inv-001'")
    with pytest.raises(sqlite3.DatabaseError):
        svc.db.execute("DELETE FROM invoices WHERE id='inv-001'")


def test_audit_append_only(svc):
    with pytest.raises(sqlite3.DatabaseError):
        svc.db.execute("DELETE FROM audit")
    with pytest.raises(sqlite3.DatabaseError):
        svc.db.execute("UPDATE audit SET libelle='x'")


# --- jeu de démonstration, relances, PDF, extraction locale ----------------------------------
def test_seed_anomalies_are_computed_not_hardcoded(svc):
    assert anomalies_of(svc, "inv-005") == {}
    assert anomalies_of(svc, "inv-006")["PRIX_HORS_TOLERANCE"]["statut"] == "nouvelle"
    assert anomalies_of(svc, "inv-011")["ECHEANCE_MANQUANTE"]["severite"] == "majeure"


def test_reminders_levels_and_approval(svc):
    r = {x["numero"]: x for x in svc.reminders(date(2026, 11, 24))}
    levels = sorted((x["joursRetard"], x["niveau"]) for x in r.values())
    assert levels == [(7, 1), (21, 2), (40, 3)]  # la facture payée n'apparaît pas
    target = next(x for x in r.values() if x["niveau"] == 3)
    assert f"{target['montantTTC']:,}".replace(",", " ") in target["brouillon"]
    svc.approve_reminder(target["invoiceId"], target["brouillon"], "Awa Traoré")
    assert any(e["action"] == "relance" for e in svc.list_audit())
    with pytest.raises(ServiceError):
        svc.approve_reminder(target["invoiceId"], "   ", "Awa Traoré")


def test_payment_removes_reminder(svc):
    svc.record_payment("inv-003", "2026-11-24", "a")
    assert all(x["invoiceId"] != "inv-003" for x in svc.reminders(date(2026, 11, 24)))


def test_invoice_pdf(svc):
    content, numero = svc.pdf("inv-005")
    assert content.startswith(b"%PDF") and numero.startswith("PROV-")


def test_ollama_unavailable_falls_back_to_rules():
    pages = ["FACTURE N° X-1\nClient : A"]
    raw = parse_with_ollama(pages, url="http://127.0.0.1:9/api/generate", timeout=2)
    assert "repli" in raw["extracteur"] and raw["numeroFacture"]["value"] == "X-1"

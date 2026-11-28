"""Exigences du socle obligatoire du TDR (cas 2) ajoutées après lecture du TDR :
validations concurrentes, pièce de livraison (T09), remises, canal d'émission, facture rectificative,
conditions de paiement, contrôle des quatre yeux."""
import json
import threading
from pathlib import Path

import pytest

from scripts.make_demo_pdfs import DELIVERY_DOCS, DEMO_DOCS
from src.document_parser import echeance_from_terms, parse_terms
from src.invoice_service import InvoiceService, ServiceError
from src.pdf_generator import make_delivery_pdf, make_source_pdf

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
VALID, ANOMALIES, _DEVIS = DEMO_DOCS.keys()


@pytest.fixture
def svc(tmp_path):
    s = InvoiceService(str(tmp_path / "t.db"), str(tmp_path / "up"), use_llm=False)
    s.seed(SEED)
    s.seed_users(SEED["users"])
    return s


def anomalies_of(svc, inv_id, statut="nouvelle"):
    return {a["code"]: a for a in svc.list_anomalies() if a["invoiceId"] == inv_id and a["statut"] == statut}


def invoice_from(svc, name):
    doc, _ = svc.import_document(name, make_source_pdf(DEMO_DOCS[name]), "Koffi Mensah")
    return svc.create_invoice_from_document(doc["id"], None, "Koffi Mensah")


# --- 1. validations concurrentes -----------------------------------------------------------------
def test_stale_version_is_refused_and_audited(svc):
    inv = svc.get_invoice("inv-005")
    v = inv["version"]
    svc.update_invoice("inv-005", {"objet": "modifiée", "version": v}, "Koffi Mensah")
    with pytest.raises(ServiceError, match="modifiée entre-temps"):
        svc.approve("inv-005", "Awa Traoré", version=v)
    assert any("version périmée" in e["libelle"] and e["statut"] == "echec" for e in svc.list_audit())
    assert svc.get_invoice("inv-005")["statut"] == "en_attente_validation"


def test_concurrent_reject_and_approve_only_one_wins(svc):
    v = svc.get_invoice("inv-005")["version"]
    results, start = {}, threading.Barrier(2)

    def run(name, fn):
        start.wait()
        try:
            results[name] = fn()["statut"]
        except ServiceError as exc:
            results[name] = f"refus: {exc}"

    t1 = threading.Thread(target=run, args=("approve", lambda: svc.approve("inv-005", "Awa Traoré", version=v)))
    t2 = threading.Thread(target=run, args=("reject", lambda: svc.reject("inv-005", "doublon", "Awa Traoré", version=v)))
    t1.start(), t2.start(), t1.join(), t2.join()
    gagnants = [k for k, r in results.items() if not r.startswith("refus")]
    assert len(gagnants) == 1, results
    assert svc.get_invoice("inv-005")["statut"] == {"approve": "approuvee", "reject": "rejetee"}[gagnants[0]]


def test_concurrent_emissions_single_number(svc):
    svc.approve("inv-005", "Awa Traoré")
    out = []
    threads = [threading.Thread(target=lambda: out.append(svc.emit("inv-005", "Awa Traoré")["numero"])) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(set(out)) == 1 and out[0].startswith("FAC-")


# --- 2. pièce de livraison (T09) -------------------------------------------------------------------
def test_t09_delivered_quantity_differs_blocks_until_resolved(svc):
    inv = invoice_from(svc, VALID)
    bl = make_delivery_pdf({"numero": "BL-TS-0477", "fournisseur": "TECHNO-SERVE Informatique",
                            "client": "Ministère des Finances Publics", "date": "2026-11-20",
                            "lines": [("MAT-PC-PRO", 'Ordinateur portable professionnel 15"', 3, 2),
                                      ("SRV-MAINT-ANN", "Contrat de maintenance annuel", 1, 1)]})
    inv = svc.attach_delivery(inv["id"], "bl.pdf", bl, "Koffi Mensah")
    an = anomalies_of(svc, inv["id"])
    assert an["QUANTITE_LIVREE_DIFFERENTE"]["severite"] == "majeure"
    assert "facturé 3 / livré 2" == an["QUANTITE_LIVREE_DIFFERENTE"]["valeurDetectee"]
    with pytest.raises(ServiceError, match="bloquante"):
        svc.approve(inv["id"], "Awa Traoré")
    items = inv["items"]
    items[0]["quantite"] = 2  # on ne facture que ce qui a été livré
    svc.update_invoice(inv["id"], {"items": items}, "Koffi Mensah")
    an = anomalies_of(svc, inv["id"])
    assert "QUANTITE_LIVREE_DIFFERENTE" not in an
    # le total imprimé sur la pièce source ne correspond plus : écart signalé, justifié par l'approbateur
    svc.set_anomaly_status(an["TOTAL_SOURCE_INCOHERENT"]["id"], "acceptee", "Awa Traoré")
    assert svc.approve(inv["id"], "Awa Traoré")["statut"] == "approuvee"


def test_delivery_inconsistent_pieces(svc):
    inv = invoice_from(svc, ANOMALIES)
    name, spec = next(iter(DELIVERY_DOCS.items()))
    bad = dict(spec, client="Cabinet Dossou & Associés", lines=spec["lines"] + [("SRV-CONSEIL", "Prestation de conseil (jour)", 1, 1)])
    svc.attach_delivery(inv["id"], name, make_delivery_pdf(bad), "Koffi Mensah")
    an = anomalies_of(svc, inv["id"])
    assert {"QUANTITE_LIVREE_DIFFERENTE", "PIECES_INCOHERENTES", "ARTICLE_LIVRE_NON_FACTURE"} <= set(an)


def test_delivery_refused_on_emitted_invoice(svc):
    name, spec = next(iter(DELIVERY_DOCS.items()))
    with pytest.raises(ServiceError, match="plus modifiable"):
        svc.attach_delivery("inv-001", name, make_delivery_pdf(spec), "Koffi Mensah")


# --- 3. remises ---------------------------------------------------------------------------------------
def test_discount_extracted_recalculated_and_controlled(svc):
    inv = invoice_from(svc, ANOMALIES)
    papier = inv["items"][1]
    assert papier["remise"] == 5
    assert inv["totals"]["totalRemise"] == 14700  # 5 % de 294 000
    items = inv["items"]
    items[0]["remise"] = 25
    svc.update_invoice(inv["id"], {"items": items}, "Koffi Mensah")
    assert anomalies_of(svc, inv["id"])["REMISE_INHABITUELLE"]["severite"] == "majeure"
    items[0]["remise"] = 120
    svc.update_invoice(inv["id"], {"items": items}, "Koffi Mensah")
    assert anomalies_of(svc, inv["id"])["REMISE_INVALIDE"]["severite"] == "critique"


def test_credit_note_keeps_line_discount(svc):
    inv = svc.get_invoice("inv-008")  # licences ERP, remise 10 %
    svc.approve("inv-008", "Awa Traoré") if inv["statut"] != "approuvee" else None
    emitted = svc.emit("inv-008", "Awa Traoré")
    avoir = svc.create_credit_note(emitted["id"], [{"ligneId": emitted["items"][0]["id"], "quantite": 1}], "licence en trop",
                                   "Awa Traoré")
    assert avoir["totals"]["totalHT"] == -801000  # 890 000 − 10 %


# --- 5. canal d'émission ------------------------------------------------------------------------------
def test_emission_channel_and_fictive_mobile_money(svc):
    svc.approve("inv-005", "Awa Traoré")
    inv = svc.emit("inv-005", "Awa Traoré", canal="sms")
    em = inv["emission"]
    assert em["canal"] == "sms" and em["destinataire"] == "+229 01 20 21 18 30" and em["simule"]
    assert em["referencePaiement"] == f"MOMO-FICTIF-{inv['numero']}" and "FICTIVE" in em["message"]
    with pytest.raises(ServiceError):
        svc.emit("inv-011", "Awa Traoré", canal="pigeon")


# --- 6. facture rectificative ------------------------------------------------------------------------
def test_rectificative_requires_credit_note_and_is_idempotent(svc):
    with pytest.raises(ServiceError, match="avoir"):
        svc.create_rectificative("inv-001", "Awa Traoré")
    svc.create_credit_note("inv-001", None, "client erroné", "Awa Traoré")
    r1 = svc.create_rectificative("inv-001", "Awa Traoré")
    r2 = svc.create_rectificative("inv-001", "Awa Traoré")
    assert r1["id"] == r2["id"] and r1["statut"] == "brouillon" and r1["rectifie"] == "inv-001"
    assert r1["avoirsLies"] and r1["items"][0]["designation"] == svc.get_invoice("inv-001")["items"][0]["designation"]
    assert svc.get_invoice("inv-001")["rectifieePar"][0]["id"] == r1["id"]


# --- 7. conditions de paiement -----------------------------------------------------------------------
def test_payment_terms_parsing_and_due_date():
    assert parse_terms("30 jours fin de mois") == {"jours": 30, "finDeMois": True}
    assert parse_terms("Paiement à réception") == {"jours": 0, "finDeMois": False}
    assert echeance_from_terms("2026-11-21", parse_terms("30 jours fin de mois")) == "2026-12-31"
    assert echeance_from_terms("2026-12-02", parse_terms("45 jours fin de mois")) == "2027-01-31"
    assert echeance_from_terms("2026-11-08", parse_terms("30 jours")) == "2026-12-08"


def test_due_date_computed_from_terms_when_absent(svc):
    spec = dict(DEMO_DOCS[VALID], numero="TS-COND-1", echeance=None, conditions="30 jours fin de mois")
    doc, _ = svc.import_document("c.pdf", make_source_pdf(spec), "Koffi Mensah")
    ech = doc["extraction"]["dateEcheance"]
    assert ech["value"] == "2026-12-31" and ech["confidence"] == "a_verifier" and ech["calculee"]


def test_due_date_inconsistent_with_terms_is_flagged(svc):
    spec = dict(DEMO_DOCS[VALID], numero="TS-COND-2", echeance="2026-12-05", conditions="30 jours")
    doc, _ = svc.import_document("d.pdf", make_source_pdf(spec), "Koffi Mensah")
    assert doc["extraction"]["dateEcheance"]["confidence"] == "incoherent"
    inv = svc.create_invoice_from_document(doc["id"], None, "Koffi Mensah")
    assert anomalies_of(svc, inv["id"])["ECHEANCE_CONDITIONS"]["valeurAttendue"] == "2026-12-20"


# --- 4. comptes, rôles, quatre yeux -------------------------------------------------------------------
def test_passwords_hashed_and_login(svc):
    row = svc.db.execute("SELECT * FROM users WHERE login='awa'").fetchone()
    assert row["empreinte"] != "awa-bwai2026" and len(row["sel"]) == 32
    jeton, user = svc.login("AWA", "awa-bwai2026")
    assert user["role"] == "approbation" and svc.user_from_token(jeton)["nom"] == "Awa Traoré"


def test_four_eyes_option(svc, monkeypatch):
    monkeypatch.setenv("NOVA_QUATRE_YEUX", "1")
    inv = invoice_from(svc, VALID)
    with pytest.raises(ServiceError, match="quatre yeux"):
        svc.approve(inv["id"], "Koffi Mensah")
    assert svc.approve(inv["id"], "Awa Traoré")["statut"] == "approuvee"

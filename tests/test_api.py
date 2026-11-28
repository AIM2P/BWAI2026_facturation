"""Tests de bout en bout par HTTP (ce que fait l'interface React), avec session et rôles."""
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from scripts.make_demo_pdfs import DELIVERY_DOCS, DEMO_DOCS
from src.pdf_generator import make_delivery_pdf, make_source_pdf

COMPTES = {"awa": "awa-bwai2026", "koffi": "koffi-bwai2026", "afi": "afi-bwai2026"}  # comptes de test (seed.json)


@pytest.fixture
def app(tmp_path):
    return create_app(str(tmp_path / "api.db"), str(tmp_path / "up"), dist=str(tmp_path / "nodist"))


def connecte(app, login="awa") -> TestClient:
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"login": login, "motDePasse": COMPTES[login]})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def client(app):
    return connecte(app, "awa")


def test_health_public_state_requires_login(app):
    anon = TestClient(app)
    assert anon.get("/api/health").json()["ok"] is True
    assert anon.get("/api/state").status_code == 401
    assert anon.get("/api/invoices/inv-001/pdf").status_code == 401


def test_login_sets_httponly_cookie_and_me(app):
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"login": "koffi", "motDePasse": COMPTES["koffi"]})
    assert r.json() == {"login": "koffi", "nom": "Koffi Mensah", "role": "saisie", "roleLibelle": "Saisie (comptable)"}
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert c.get("/api/auth/me").json()["login"] == "koffi"
    c.post("/api/auth/logout")
    assert c.get("/api/auth/me").status_code == 401


def test_bad_password_audited_and_locked(app):
    c = TestClient(app)
    for _ in range(5):
        assert c.post("/api/auth/login", json={"login": "awa", "motDePasse": "faux"}).status_code == 401
    r = c.post("/api/auth/login", json={"login": "awa", "motDePasse": COMPTES["awa"]})
    assert r.status_code == 401 and "Trop de tentatives" in r.json()["detail"]
    audit = connecte(app, "afi").get("/api/state").json()["audit"]
    assert sum(1 for a in audit if a["action"] == "connexion" and a["statut"] == "echec") >= 5


def test_roles_are_enforced(app):
    saisie, lecture = connecte(app, "koffi"), connecte(app, "afi")
    r = saisie.post("/api/invoices/inv-005/approve", json={})
    assert r.status_code == 403 and "Approbation" in r.json()["detail"]
    assert lecture.post("/api/invoices", json={"objet": "x"}).status_code == 403
    assert lecture.get("/api/state").status_code == 200
    anomalie = next(a for a in lecture.get("/api/state").json()["anomalies"] if a["invoiceId"] == "inv-006")
    assert saisie.post(f"/api/anomalies/{anomalie['id']}/status", json={"statut": "acceptee"}).status_code == 403
    audit = lecture.get("/api/state").json()["audit"]
    assert any("Accès refusé" in a["libelle"] and a["utilisateur"] == "Koffi Mensah" for a in audit)


def test_actor_comes_from_session_not_from_client(client):
    client.post("/api/invoices", json={"objet": "Test"}, headers={"X-Utilisateur": "Usurpateur"})
    audit = client.get("/api/state").json()["audit"]
    assert audit[0]["utilisateur"] == "Awa Traoré"


def test_upload_review_approve_emit(client):
    name = "1_facture_technoserve_valide.pdf"
    pdf = make_source_pdf(DEMO_DOCS[name])
    r = client.post("/api/documents", files={"file": (name, pdf, "application/pdf")})
    assert r.status_code == 200 and r.json()["duplicate"] is False
    doc = r.json()["document"]
    assert client.get(f"/api/documents/{doc['id']}/file").headers["content-type"] == "application/pdf"
    assert doc["extraction"]["conditionsPaiement"]["value"] == "30 jours"

    again = client.post("/api/documents", files={"file": ("copie.pdf", pdf, "application/pdf")}).json()
    assert again["duplicate"] is True and again["document"]["id"] == doc["id"]

    inv = client.post(f"/api/documents/{doc['id']}/invoice", json={"extraction": doc["extraction"]}).json()
    assert inv["dateEcheance"] == "2026-12-20" and inv["statut"] == "en_attente_validation"
    assert inv["conditionsPaiement"] == "30 jours"

    approved = client.post(f"/api/invoices/{inv['id']}/approve", json={"version": inv["version"]}).json()
    assert approved["statut"] == "approuvee"
    e1 = client.post(f"/api/invoices/{inv['id']}/emit", json={"version": approved["version"], "canal": "whatsapp"}).json()
    e2 = client.post(f"/api/invoices/{inv['id']}/emit", json={"version": approved["version"], "canal": "sms"}).json()
    assert e1["numero"] == e2["numero"] and e1["numero"].startswith("FAC-")
    assert e2["emission"]["canal"] == "whatsapp" and e2["emission"]["destinataire"].startswith("+229")
    assert e1["emission"]["referencePaiement"].startswith("MOMO-FICTIF-") and e1["emission"]["referenceFictive"]
    assert client.put(f"/api/invoices/{inv['id']}", json={"objet": "x"}).status_code == 409

    paid = client.post(f"/api/invoices/{inv['id']}/payment", json={"mode": "mobile_money"}).json()
    assert paid["paiement"]["mode"] == "mobile_money" and paid["paiement"]["reference"].startswith("MOMO-FICTIF-")

    pdf_resp = client.get(f"/api/invoices/{inv['id']}/pdf")
    assert pdf_resp.status_code == 200 and pdf_resp.content.startswith(b"%PDF")
    audit = client.get("/api/state").json()["audit"]
    assert any(a["utilisateur"] == "Awa Traoré" and "WhatsApp" in a["libelle"] for a in audit)


def test_stale_version_refused_409(client):
    inv = client.get("/api/state").json()["invoices"]
    inv5 = next(i for i in inv if i["id"] == "inv-005")
    client.put("/api/invoices/inv-005", json={"objet": "modifiée par quelqu'un d'autre", "version": inv5["version"]})
    r = client.post("/api/invoices/inv-005/approve", json={"version": inv5["version"]})
    assert r.status_code == 409 and "modifiée entre-temps" in r.json()["detail"]


def test_delivery_note_upload_and_correction(client):
    name = "2_facture_globaloffice_anomalies.pdf"
    doc = client.post("/api/documents", files={"file": (name, make_source_pdf(DEMO_DOCS[name]), "application/pdf")}).json()
    inv = client.post(f"/api/documents/{doc['document']['id']}/invoice", json={}).json()
    bl_name, bl_spec = next(iter(DELIVERY_DOCS.items()))
    r = client.post(f"/api/invoices/{inv['id']}/delivery?version={inv['version']}",
                    files={"file": (bl_name, make_delivery_pdf(bl_spec), "application/pdf")})
    assert r.status_code == 200, r.text
    inv = r.json()
    assert inv["livraison"]["numero"] == "BL-GO-8821" and inv["livraison"]["lignes"][0]["quantiteLivree"] == 3
    codes = {a["code"] for a in client.get("/api/state").json()["anomalies"] if a["invoiceId"] == inv["id"]
             and a["statut"] == "nouvelle"}
    assert "QUANTITE_LIVREE_DIFFERENTE" in codes
    assert client.get(f"/api/invoices/{inv['id']}/delivery/file").content.startswith(b"%PDF")
    fixed = client.put(f"/api/invoices/{inv['id']}/delivery",
                       json={"version": inv["version"], "lignes": [{"index": 0, "quantiteLivree": 4}]}).json()
    codes = {a["code"] for a in client.get("/api/state").json()["anomalies"] if a["invoiceId"] == fixed["id"]
             and a["statut"] == "nouvelle"}
    assert "QUANTITE_LIVREE_DIFFERENTE" not in codes


def test_blocked_approval_returns_409_with_reason(client):
    r = client.post("/api/invoices/inv-006/approve", json={})
    assert r.status_code == 409 and "bloquante" in r.json()["detail"]


def test_bad_upload_400(client):
    r = client.post("/api/documents", files={"file": ("x.pdf", b"pas un pdf", "application/pdf")})
    assert r.status_code == 400 and "PDF" in r.json()["detail"]


def test_unknown_invoice_404(client):
    assert client.post("/api/invoices/nope/approve", json={}).status_code == 404


def test_manual_invoice_and_referentials(client):
    inv = client.post("/api/invoices", json={"objet": "Test", "items": []}).json()
    assert inv["statut"] == "brouillon" and inv["numero"].startswith("PROV-")
    p = client.post("/api/partners", json={"type": "client", "nom": "Nouveau Client SA"}).json()
    assert client.post(f"/api/partners/{p['id']}/toggle").json()["actif"] is False
    dup = client.post("/api/products", json={"reference": "SRV-CONSEIL", "designation": "x", "prixUnitaire": 1, "tva": 18})
    assert dup.status_code == 409

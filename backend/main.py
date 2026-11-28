"""API FastAPI de NOVA FACTURE (connecte l'interface React au moteur Python).

Lancement :  python -m uvicorn backend.main:app --port 8000
Variables : NOVA_DB, NOVA_UPLOADS, NOVA_SEED,
            NOVA_EXTRACTION = hybride (défaut) | regles | ollama, NOVA_OLLAMA_MODEL (défaut qwen2.5:3b),
            NOVA_OLLAMA_URL (défaut http://127.0.0.1:11434), NOVA_QUATRE_YEUX=1 (facultatif)
Si Interface/dist existe (npm run build), l'interface est servie sur la même adresse.

Accès : toutes les routes /api (sauf /api/health et /api/auth/login) exigent une session ouverte par
/api/auth/login (cookie HttpOnly, SameSite=Strict). L'auteur inscrit au journal est l'utilisateur de la
session : il ne peut plus être choisi par le client. Rôles : lecture < saisie < approbation.
"""
import json
import os
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.document_parser import ollama_status
from src.invoice_service import ROLE_LABELS, ROLES, AuthError, InvoiceService, NotFound, ServiceError, four_eyes
from src.ocr_pipeline import ocr_available
from src.pdf_extraction import MAX_BYTES, PdfError
from src.schemas import (AnomalyStatusIn, CreditNoteIn, DeliveryLinesIn, EmitIn, InvoiceFromDocumentIn, InvoiceIn,
                         LoginIn, PartnerIn, PaymentIn, ProductIn, RejectIn, ReminderApproveIn, VersionIn)

ROOT = Path(__file__).resolve().parent.parent
COOKIE = "nova_session"


def _inline(filename: str) -> dict:
    return {"Content-Disposition": f"inline; filename*=UTF-8''{quote(filename)}"}


def create_app(db_path: str | None = None, uploads: str | None = None, seed_path: str | None = None,
               dist: str | None = None) -> FastAPI:
    db_path = db_path or os.environ.get("NOVA_DB", str(ROOT / "var" / "nova.db"))
    uploads = uploads or os.environ.get("NOVA_UPLOADS", str(ROOT / "var" / "uploads"))
    seed_path = seed_path or os.environ.get("NOVA_SEED", str(ROOT / "data" / "seed.json"))
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    svc = InvoiceService(db_path, uploads)
    if Path(seed_path).exists():
        seed = json.loads(Path(seed_path).read_text(encoding="utf-8"))
        svc.seed(seed)
        svc.seed_users(seed.get("users", []))

    app = FastAPI(title="NOVA FACTURE API", version="1.1")
    app.state.svc = svc

    @app.exception_handler(ServiceError)
    async def _conflict(_req: Request, exc: ServiceError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(NotFound)
    async def _missing(_req: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(PdfError)
    async def _bad_pdf(_req: Request, exc: PdfError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(AuthError)
    async def _auth(_req: Request, exc: AuthError):
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    # -- accès ------------------------------------------------------------------
    def current_user(request: Request) -> dict:
        user = svc.user_from_token(request.cookies.get(COOKIE))
        if not user:
            raise HTTPException(status_code=401, detail="Connexion requise.")
        return user

    def role(minimum: str):
        def check(request: Request, user: dict = Depends(current_user)) -> dict:
            if ROLES[user["role"]] < ROLES[minimum]:
                svc._audit_alone(user["nom"], "connexion", f"Accès refusé : {request.method} {request.url.path} "
                                 f"réservé au rôle « {ROLE_LABELS[minimum]} »", statut="echec")
                raise HTTPException(status_code=403, detail=f"Action réservée au rôle « {ROLE_LABELS[minimum]} » "
                                    f"(vous êtes « {user['roleLibelle']} »).")
            return user
        return check

    LECTURE, SAISIE, APPROBATION = Depends(role("lecture")), Depends(role("saisie")), Depends(role("approbation"))

    @app.get("/api/health")
    def health():
        modele = ollama_status() if svc.mode != "regles" else None
        return {"ok": True, "ocr": ocr_available(), "extraction": svc.mode, "modele": modele,
                "db": Path(db_path).name, "quatreYeux": four_eyes()}

    @app.post("/api/auth/login")
    def login(body: LoginIn, response: Response):
        jeton, user = svc.login(body.login, body.motDePasse)
        response.set_cookie(COOKIE, jeton, httponly=True, samesite="strict", max_age=8 * 3600, path="/")
        return user

    @app.get("/api/auth/me")
    def me(user: dict = Depends(current_user)):
        return user

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response, user: dict = Depends(current_user)):
        svc.logout(request.cookies.get(COOKIE), user["nom"])
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/state")
    def state(_u: dict = LECTURE):
        return svc.state()

    # -- documents -----------------------------------------------------------
    @app.post("/api/documents")
    async def upload(file: UploadFile = File(...), u: dict = SAISIE):
        data = await file.read(MAX_BYTES + 1)
        doc, duplicate = svc.import_document(file.filename or "document.pdf", data, u["nom"])
        return {"document": doc, "duplicate": duplicate}

    @app.get("/api/documents/{doc_id}/file")
    def document_file(doc_id: str, _u: dict = LECTURE):
        path, nom = svc.document_file(doc_id)
        return FileResponse(path, media_type="application/pdf", headers=_inline(nom))

    @app.put("/api/documents/{doc_id}/extraction")
    def save_extraction(doc_id: str, extraction: dict, u: dict = SAISIE):
        return svc.save_extraction(doc_id, extraction, u["nom"])

    @app.post("/api/documents/{doc_id}/invoice")
    def invoice_from_document(doc_id: str, body: InvoiceFromDocumentIn, u: dict = SAISIE):
        return svc.create_invoice_from_document(doc_id, body.extraction, u["nom"])

    # -- factures ------------------------------------------------------------
    @app.post("/api/invoices")
    def create_invoice(body: InvoiceIn, u: dict = SAISIE):
        return svc.create_invoice(body.model_dump(exclude={"version"}), u["nom"])

    @app.put("/api/invoices/{invoice_id}")
    def update_invoice(invoice_id: str, body: InvoiceIn, u: dict = SAISIE):
        return svc.update_invoice(invoice_id, body.model_dump(exclude_unset=True), u["nom"])

    @app.post("/api/invoices/{invoice_id}/approve")
    def approve(invoice_id: str, body: VersionIn | None = None, u: dict = APPROBATION):
        return svc.approve(invoice_id, u["nom"], body.version if body else None)

    @app.post("/api/invoices/{invoice_id}/reject")
    def reject(invoice_id: str, body: RejectIn, u: dict = APPROBATION):
        return svc.reject(invoice_id, body.motif, u["nom"], body.version)

    @app.post("/api/invoices/{invoice_id}/emit")
    def emit(invoice_id: str, body: EmitIn | None = None, u: dict = APPROBATION):
        body = body or EmitIn()
        return svc.emit(invoice_id, u["nom"], body.version, body.canal)

    @app.post("/api/invoices/{invoice_id}/payment")
    def payment(invoice_id: str, body: PaymentIn, u: dict = SAISIE):
        return svc.record_payment(invoice_id, body.date, u["nom"], body.mode, body.reference)

    @app.post("/api/invoices/{invoice_id}/credit-note")
    def credit_note(invoice_id: str, body: CreditNoteIn, u: dict = APPROBATION):
        lignes = [l.model_dump() for l in body.lignes] if body.lignes is not None else None
        return svc.create_credit_note(invoice_id, lignes, body.motif, u["nom"], body.cleIdempotence)

    @app.post("/api/invoices/{invoice_id}/rectificative")
    def rectificative(invoice_id: str, u: dict = APPROBATION):
        return svc.create_rectificative(invoice_id, u["nom"])

    @app.post("/api/invoices/{invoice_id}/delivery")
    async def delivery(invoice_id: str, file: UploadFile = File(...), version: int | None = None, u: dict = SAISIE):
        data = await file.read(MAX_BYTES + 1)
        return svc.attach_delivery(invoice_id, file.filename or "bon_livraison.pdf", data, u["nom"], version)

    @app.put("/api/invoices/{invoice_id}/delivery")
    def delivery_quantities(invoice_id: str, body: DeliveryLinesIn, u: dict = SAISIE):
        return svc.set_delivered_quantities(invoice_id, [l.model_dump() for l in body.lignes], u["nom"], body.version)

    @app.get("/api/invoices/{invoice_id}/delivery/file")
    def delivery_file(invoice_id: str, _u: dict = LECTURE):
        path, nom = svc.delivery_file(invoice_id)
        return FileResponse(path, media_type="application/pdf", headers=_inline(nom))

    @app.get("/api/invoices/{invoice_id}/pdf")
    def invoice_pdf(invoice_id: str, _u: dict = LECTURE):
        content, numero = svc.pdf(invoice_id)
        return Response(content, media_type="application/pdf", headers=_inline(f"{numero}.pdf"))

    # -- anomalies, référentiels, relances ------------------------------------
    @app.post("/api/anomalies/{anomaly_id}/status")
    def anomaly_status(anomaly_id: str, body: AnomalyStatusIn, request: Request, u: dict = SAISIE):
        # Accepter (justifier) ou rejeter (fausse alerte) une anomalie lève un blocage : décision d'approbateur.
        if body.statut in ("acceptee", "rejetee"):
            role("approbation")(request, u)
        return svc.set_anomaly_status(anomaly_id, body.statut, u["nom"])

    @app.post("/api/partners")
    def save_partner(body: PartnerIn, u: dict = APPROBATION):
        return svc.save_partner(body.model_dump(), u["nom"])

    @app.post("/api/partners/{pid}/toggle")
    def toggle_partner(pid: str, u: dict = APPROBATION):
        return svc.toggle_partner(pid, u["nom"])

    @app.post("/api/products")
    def save_product(body: ProductIn, u: dict = APPROBATION):
        return svc.save_product(body.model_dump(), u["nom"])

    @app.post("/api/products/{pid}/toggle")
    def toggle_product(pid: str, u: dict = APPROBATION):
        return svc.toggle_product(pid, u["nom"])

    @app.post("/api/reminders/{invoice_id}/approve")
    def approve_reminder(invoice_id: str, body: ReminderApproveIn, u: dict = APPROBATION):
        return svc.approve_reminder(invoice_id, body.texte, u["nom"])

    # -- interface compilée (facultatif) --------------------------------------
    dist_dir = Path(dist or os.environ.get("NOVA_DIST", str(ROOT / "Interface" / "dist")))
    if (dist_dir / "index.html").exists():
        if (dist_dir / "assets").exists():
            app.mount("/assets", StaticFiles(directory=dist_dir / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            target = dist_dir / path
            if path and not path.startswith("api/") and target.is_file():
                return FileResponse(target)
            if path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "Route API inconnue"})
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()

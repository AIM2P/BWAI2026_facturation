"""Service métier persistant (SQLite) au format de l'interface NOVA FACTURE.

Cycle : brouillon -> en_attente_validation -> approuvee -> emise   (ou rejetee)
- toute modification renvoie en « en_attente_validation » (une approbation porte sur un contenu) ;
- approbation et émission recontrôlent la facture ; anomalies bloquantes = refus ;
- le numéro définitif FAC-AAAA-NNNNN est attribué À L'ÉMISSION, dans une transaction ;
- double émission = même facture (idempotent) ; facture émise immuable (trigger SQL) ;
- une facture émise se corrige par un AVOIR (AV-AAAA-NNNNN) : document distinct, lignes en quantités
  négatives, plafonné aux quantités restant à créditer, motif obligatoire, idempotent ;
- journal d'audit append-only (triggers SQL), écrit dans la même transaction que l'action.
"""
import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .calculations import as_number, compute_totals, to_decimal
from .document_parser import (apply_totals, build_extraction, count_issues, extraction_mode, find_partner,
                              parse_delivery, parse_document)
from .dunning import draft_reminder, overdue_days
from .ocr_pipeline import ocr_available, ocr_scanned_pdf
from .pdf_extraction import PdfError, extract_pages, sha256, validate_pdf_bytes
from .pdf_generator import invoice_pdf
from .validation import CRITIQUE, analyze_invoice, blocking

SCHEMA = """
CREATE TABLE IF NOT EXISTS partners (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS products (id TEXT PRIMARY KEY, reference TEXT UNIQUE NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, sha256 TEXT UNIQUE NOT NULL, nom TEXT NOT NULL, type TEXT NOT NULL,
  taille INTEGER NOT NULL, pages INTEGER NOT NULL DEFAULT 0, statut TEXT NOT NULL, date_upload TEXT NOT NULL,
  file_path TEXT NOT NULL, raw_text TEXT, extraction TEXT, erreur TEXT);
CREATE TABLE IF NOT EXISTS invoices (
  id TEXT PRIMARY KEY, numero TEXT UNIQUE NOT NULL, statut TEXT NOT NULL, data TEXT NOT NULL,
  document_id TEXT UNIQUE, date_emission TEXT, date_paiement TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS anomalies (
  id TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, akey TEXT NOT NULL, statut TEXT NOT NULL,
  data TEXT NOT NULL, date_detection TEXT NOT NULL, UNIQUE(invoice_id, akey));
CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_id TEXT NOT NULL, niveau INTEGER NOT NULL,
  texte TEXT NOT NULL, utilisateur TEXT NOT NULL, date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, invoice_id TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users (
  login TEXT PRIMARY KEY, nom TEXT NOT NULL, role TEXT NOT NULL, sel TEXT NOT NULL, empreinte TEXT NOT NULL,
  actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions (jeton TEXT PRIMARY KEY, login TEXT NOT NULL, expire TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, utilisateur TEXT NOT NULL, action TEXT NOT NULL,
  libelle TEXT NOT NULL, document_nom TEXT, entite TEXT, statut TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
  BEGIN SELECT RAISE(ABORT, 'journal d''audit append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
  BEGIN SELECT RAISE(ABORT, 'journal d''audit append-only'); END;
CREATE TRIGGER IF NOT EXISTS invoice_emise_immuable BEFORE UPDATE ON invoices
  WHEN OLD.statut = 'emise' AND (NEW.data IS NOT OLD.data OR NEW.numero IS NOT OLD.numero OR NEW.statut IS NOT OLD.statut)
  BEGIN SELECT RAISE(ABORT, 'facture émise immuable : établir un avoir'); END;
CREATE TRIGGER IF NOT EXISTS invoice_emise_no_delete BEFORE DELETE ON invoices WHEN OLD.statut = 'emise'
  BEGIN SELECT RAISE(ABORT, 'facture émise non supprimable'); END;
"""

EDITABLE_FIELDS = ("objet", "dateFacture", "dateEcheance", "clientNom", "fournisseurNom", "conditionsPaiement")
SYSTEM = "Système"
CANAUX = {"courriel": "courriel", "sms": "SMS", "whatsapp": "WhatsApp"}
MODES_PAIEMENT = {"virement": "virement", "especes": "espèces", "cheque": "chèque", "mobile_money": "mobile money"}


ROLES = {"lecture": 1, "saisie": 2, "approbation": 3}
ROLE_LABELS = {"lecture": "Lecture (audit)", "saisie": "Saisie (comptable)", "approbation": "Approbation (responsable)"}
SESSION_HOURS = 8
MAX_FAILED_LOGINS, LOCK_SECONDS = 5, 300


def four_eyes() -> bool:
    """Contrôle des quatre yeux (facultatif) : l'approbateur doit être différent de la dernière personne qui a saisi."""
    return os.environ.get("NOVA_QUATRE_YEUX", "0") == "1"


def hash_password(password: str, sel: str | None = None) -> tuple[str, str]:
    sel = sel or secrets.token_hex(16)
    empreinte = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(sel), 200_000).hex()
    return sel, empreinte


class ServiceError(Exception):
    """Règle métier refusée (HTTP 409)."""


class AuthError(Exception):
    """Identification refusée (HTTP 401)."""


class NotFound(Exception):
    """Ressource absente (HTTP 404)."""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _num(v):
    d = to_decimal(v)
    return as_number(d) if d is not None else 0


def _clean_items(items) -> list[dict]:
    out = []
    for i, it in enumerate(items or []):
        clean = {
            "id": str(it.get("id") or f"it-{i + 1}"),
            "reference": (it.get("reference") or None),
            "designation": str(it.get("designation") or "").strip(),
            "quantite": _num(it.get("quantite")),
            "prixUnitaire": _num(it.get("prixUnitaire")),
            "tva": _num(it.get("tva")),
            "remise": _num(it.get("remise")),
        }
        if it.get("ligneOrigine"):
            clean["ligneOrigine"] = it["ligneOrigine"]
        out.append(clean)
    return out


def _totals(items) -> dict:
    calc = compute_totals([{"quantite": _num(i["quantite"]), "prixUnitaire": _num(i["prixUnitaire"]),
                            "tva": _num(i["tva"]), "remise": _num(i.get("remise"))} for i in items])
    return {k: as_number(v) for k, v in calc.items()}


def _fmt_fcfa(v) -> str:
    return f"{Decimal(str(v)):,.0f}".replace(",", " ") + " FCFA"


class InvoiceService:
    def __init__(self, db_path: str, uploads_dir: str, use_llm: bool | None = None, mode: str | None = None):
        """mode : 'regles' | 'hybride' | 'ollama' (défaut : variable NOVA_EXTRACTION, sinon 'hybride').
        use_llm (compatibilité) : False -> 'regles', True -> 'ollama'."""
        self.uploads = Path(uploads_dir)
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(invoices)")}
        if "paiement" not in cols:  # base créée par une version antérieure
            self.db.execute("ALTER TABLE invoices ADD COLUMN paiement TEXT")
        self.lock = threading.RLock()
        self.failed_logins: dict[str, list[float]] = {}
        if mode is None and use_llm is not None:
            mode = "ollama" if use_llm else "regles"
        self.mode = mode or extraction_mode()

    def close(self):
        with self.lock:
            self.db.close()

    # ------------------------------------------------------------------ outils
    @contextmanager
    def tx(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def audit(self, utilisateur, action, libelle, document_nom=None, entite=None, statut="succes"):
        self.db.execute(
            "INSERT INTO audit(date,utilisateur,action,libelle,document_nom,entite,statut) VALUES(?,?,?,?,?,?,?)",
            (_now(), utilisateur or SYSTEM, action, libelle, document_nom, entite, statut))

    def _audit_alone(self, *args, **kwargs):
        """Trace d'un refus : écrite dans sa propre transaction (l'action, elle, est annulée)."""
        with self.tx():
            self.audit(*args, **kwargs)

    def _next(self, name: str) -> int:
        self.db.execute("INSERT INTO counters(name,value) VALUES(?,1) "
                        "ON CONFLICT(name) DO UPDATE SET value = value + 1", (name,))
        return self.db.execute("SELECT value FROM counters WHERE name=?", (name,)).fetchone()[0]

    def _provisional_number(self) -> str:
        return f"PROV-{self._next('prov'):05d}"

    def _final_number(self) -> str:
        year = date.today().year
        return f"FAC-{year}-{self._next(f'fac-{year}'):05d}"

    def _credit_note_number(self) -> str:
        year = date.today().year
        return f"AV-{year}-{self._next(f'av-{year}'):05d}"

    # ------------------------------------------------------------ référentiels
    def partners(self) -> list[dict]:
        return [json.loads(r["data"]) for r in self.db.execute("SELECT data FROM partners ORDER BY rowid DESC")]

    def products(self) -> list[dict]:
        return [json.loads(r["data"]) for r in self.db.execute("SELECT data FROM products ORDER BY rowid DESC")]

    def save_partner(self, p: dict, actor: str) -> dict:
        nom = (p.get("nom") or "").strip()
        if not nom or p.get("type") not in ("client", "fournisseur"):
            raise ServiceError("Tiers invalide : nom et type (client/fournisseur) obligatoires.")
        fields = ("type", "nom", "nif", "email", "telephone", "adresse", "ville", "categorie", "actif")
        data = {k: p.get(k, "" if k != "actif" else True) for k in fields}
        data["nom"] = nom
        with self.tx():
            if p.get("id") and self.db.execute("SELECT 1 FROM partners WHERE id=?", (p["id"],)).fetchone():
                data["id"] = p["id"]
                self.db.execute("UPDATE partners SET data=? WHERE id=?", (json.dumps(data), data["id"]))
                self.audit(actor, "modification", f"Modification du tiers « {nom} »", entite=nom)
            else:
                data["id"] = _new_id("p")
                self.db.execute("INSERT INTO partners(id,data) VALUES(?,?)", (data["id"], json.dumps(data)))
                self.audit(actor, "creation", f"Création du {data['type']} « {nom} »", entite=nom)
            self._resync_open_invoices()
        return data

    def toggle_partner(self, pid: str, actor: str) -> dict:
        with self.tx():
            row = self.db.execute("SELECT data FROM partners WHERE id=?", (pid,)).fetchone()
            if not row:
                raise NotFound("Tiers introuvable")
            data = json.loads(row["data"])
            data["actif"] = not data.get("actif", True)
            self.db.execute("UPDATE partners SET data=? WHERE id=?", (json.dumps(data), pid))
            self.audit(actor, "modification", f"Tiers « {data['nom']} » {'activé' if data['actif'] else 'désactivé'}",
                       entite=data["nom"])
            self._resync_open_invoices()
        return data

    def save_product(self, p: dict, actor: str) -> dict:
        ref = (p.get("reference") or "").strip().upper()
        prix, tva = to_decimal(p.get("prixUnitaire")), to_decimal(p.get("tva"))
        if not ref or not (p.get("designation") or "").strip() or prix is None or prix < 0 or tva is None or tva < 0:
            raise ServiceError("Produit invalide : référence, désignation, prix ≥ 0 et TVA ≥ 0 obligatoires.")
        data = {"reference": ref, "designation": p["designation"].strip(), "categorie": p.get("categorie", ""),
                "prixUnitaire": as_number(prix), "tva": as_number(tva), "unite": p.get("unite", ""),
                "actif": p.get("actif", True)}
        with self.tx():
            clash = self.db.execute("SELECT id FROM products WHERE reference=?", (ref,)).fetchone()
            if p.get("id") and self.db.execute("SELECT 1 FROM products WHERE id=?", (p["id"],)).fetchone():
                if clash and clash["id"] != p["id"]:
                    raise ServiceError(f"La référence {ref} existe déjà.")
                data["id"] = p["id"]
                self.db.execute("UPDATE products SET reference=?, data=? WHERE id=?", (ref, json.dumps(data), data["id"]))
                self.audit(actor, "modification", f"Modification du produit « {data['designation']} »", entite=ref)
            else:
                if clash:
                    raise ServiceError(f"La référence {ref} existe déjà.")
                data["id"] = _new_id("pr")
                self.db.execute("INSERT INTO products(id,reference,data) VALUES(?,?,?)", (data["id"], ref, json.dumps(data)))
                self.audit(actor, "creation", f"Création du produit « {data['designation']} »", entite=ref)
            self._resync_open_invoices()
        return data

    def toggle_product(self, pid: str, actor: str) -> dict:
        with self.tx():
            row = self.db.execute("SELECT data FROM products WHERE id=?", (pid,)).fetchone()
            if not row:
                raise NotFound("Produit introuvable")
            data = json.loads(row["data"])
            data["actif"] = not data.get("actif", True)
            self.db.execute("UPDATE products SET data=? WHERE id=?", (json.dumps(data), pid))
            self.audit(actor, "modification",
                       f"Produit « {data['designation']} » {'activé' if data['actif'] else 'désactivé'}",
                       entite=data["reference"])
            self._resync_open_invoices()
        return data

    # ---------------------------------------------------------------- factures
    def _load(self, row) -> dict:
        inv = json.loads(row["data"])
        inv.update(id=row["id"], numero=row["numero"], statut=row["statut"], documentId=row["document_id"],
                   dateEmission=row["date_emission"], datePaiement=row["date_paiement"],
                   paiement=json.loads(row["paiement"]) if row["paiement"] else None)
        inv.setdefault("version", 1)
        return inv

    def _get(self, invoice_id: str) -> dict:
        row = self.db.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        if not row:
            raise NotFound("Facture introuvable")
        return self._load(row)

    def _all_internal(self) -> list[dict]:
        return [self._load(r) for r in self.db.execute("SELECT * FROM invoices")]

    def _out(self, inv: dict, all_invoices: list[dict] | None = None) -> dict:
        n = self.db.execute("SELECT COUNT(*) FROM anomalies WHERE invoice_id=? AND statut='nouvelle'",
                            (inv["id"],)).fetchone()[0]
        out = {k: inv.get(k) for k in ("id", "numero", "objet", "dateFacture", "dateEcheance", "clientNom",
                                       "fournisseurNom", "items", "statut", "documentId", "refSource",
                                       "numeroProvisoire", "dateEmission", "datePaiement",
                                       "avoirDe", "avoirDeNumero", "motif", "version", "conditionsPaiement",
                                       "livraison", "emission", "paiement", "rectifie", "rectifieNumero",
                                       "avoirsLies", "modifiePar")}
        out["dateEcheance"] = out["dateEcheance"] or ""
        out["conditionsPaiement"] = out["conditionsPaiement"] or ""
        out["totals"] = _totals(inv.get("items") or [])
        out["anomalieCount"] = n
        out["typeDocument"] = inv.get("typeDocument") or "facture"
        if out["typeDocument"] == "facture":
            pool = all_invoices if all_invoices is not None else self._all_internal()
            out["rectifieePar"] = [{"id": r["id"], "numero": r["numero"], "statut": r["statut"]} for r in pool
                                   if r.get("rectifie") == inv["id"] and r["statut"] != "rejetee"]
        if out["typeDocument"] == "facture" and inv["statut"] == "emise":
            avoirs = self._credit_notes_of(inv["id"], all_invoices)
            credited = sum((Decimal(str(_totals(a["items"])["totalTTC"])) for a in avoirs), Decimal("0"))
            out["avoirs"] = [{"id": a["id"], "numero": a["numero"], "date": a.get("dateFacture"),
                              "motif": a.get("motif"), "totalTTC": _totals(a["items"])["totalTTC"]} for a in avoirs]
            out["montantCredite"] = as_number(-credited)
            out["resteDu"] = as_number(Decimal(str(out["totals"]["totalTTC"])) + credited)
        return out

    def get_invoice(self, invoice_id: str) -> dict:
        with self.lock:
            return self._out(self._get(invoice_id))

    def list_invoices(self) -> list[dict]:
        with self.lock:
            all_inv = self._all_internal()
            return [self._out(i, all_inv) for i in all_inv]

    def _credit_notes_of(self, invoice_id: str, all_invoices: list[dict] | None = None) -> list[dict]:
        pool = all_invoices if all_invoices is not None else self._all_internal()
        return sorted((a for a in pool if a.get("typeDocument") == "avoir" and a.get("avoirDe") == invoice_id),
                      key=lambda a: a["numero"])

    def _remaining_quantities(self, inv: dict) -> dict[str, Decimal]:
        """Quantité restant à créditer par ligne de la facture (facturée − déjà créditée par avoir)."""
        remaining = {it["id"]: Decimal(str(it["quantite"])) for it in inv["items"]}
        for avoir in self._credit_notes_of(inv["id"]):
            for it in avoir["items"]:
                if it.get("ligneOrigine") in remaining:
                    remaining[it["ligneOrigine"]] += Decimal(str(it["quantite"]))  # quantités négatives
        return remaining

    def _remaining_due(self, inv: dict) -> Decimal:
        total = Decimal(str(_totals(inv["items"])["totalTTC"]))
        return total + sum((Decimal(str(_totals(a["items"])["totalTTC"])) for a in self._credit_notes_of(inv["id"])),
                           Decimal("0"))

    _COLUMNS = ("id", "numero", "statut", "documentId", "dateEmission", "datePaiement", "paiement")

    def _write(self, inv: dict, statut: str | None = None):
        """Toute écriture d'une facture incrémente sa version (contrôle des validations concurrentes)."""
        inv["version"] = int(inv.get("version") or 1) + 1
        data = {k: v for k, v in inv.items() if k not in self._COLUMNS}
        self.db.execute("UPDATE invoices SET data=?, statut=? WHERE id=?",
                        (json.dumps(data), statut or inv["statut"], inv["id"]))
        if statut:
            inv["statut"] = statut

    def _insert(self, inv: dict, statut: str, numero: str, document_id=None):
        inv.setdefault("version", 1)
        data = {k: v for k, v in inv.items() if k not in self._COLUMNS}
        self.db.execute("INSERT INTO invoices(id,numero,statut,data,document_id,created_at) VALUES(?,?,?,?,?,?)",
                        (inv["id"], numero, statut, json.dumps(data), document_id, _now()))

    @staticmethod
    def _stale(inv: dict, version, verbe: str) -> str | None:
        """Message de refus si l'action porte sur une version périmée de la facture (sinon None)."""
        if version in (None, ""):
            return None
        current = int(inv.get("version") or 1)
        if int(version) == current:
            return None
        return (f"Action refusée : {inv['numero']} a été modifiée entre-temps (vous voyiez la version {version}, "
                f"la version enregistrée est la {current}). Rechargez la facture et vérifiez-la avant de {verbe}.")

    def _refuse_stale(self, inv: dict, actor: str, action: str, libelle: str, message: str) -> str:
        self.audit(actor, action, f"{libelle} refusée pour {inv['numero']} : version périmée (action concurrente)",
                   entite=inv["numero"], statut="echec")
        return message

    def create_invoice(self, draft: dict, actor: str) -> dict:
        """Nouvelle facture saisie à la main : brouillon, numéro provisoire."""
        with self.tx():
            numero = self._provisional_number()
            inv = {"id": _new_id("inv"), "objet": draft.get("objet") or "Nouvelle facture",
                   "dateFacture": draft.get("dateFacture") or date.today().isoformat(),
                   "dateEcheance": draft.get("dateEcheance") or "", "clientNom": draft.get("clientNom") or "",
                   "fournisseurNom": draft.get("fournisseurNom") or "", "items": _clean_items(draft.get("items")),
                   "conditionsPaiement": draft.get("conditionsPaiement") or "",
                   "numeroProvisoire": numero, "kind": "manuelle", "modifiePar": actor}
            self._insert(inv, "brouillon", numero)
            self.audit(actor, "creation", f"Création du brouillon {numero}", entite=numero)
        return self.get_invoice(inv["id"])

    def update_invoice(self, invoice_id: str, draft: dict, actor: str, version=None) -> dict:
        draft = dict(draft)
        version = draft.pop("version", version)
        stale = None
        with self.tx():
            inv = self._get(invoice_id)
            if inv["statut"] == "emise":
                raise ServiceError("Facture émise : modification interdite. Une correction passe par un avoir.")
            if inv["statut"] == "rejetee":
                raise ServiceError("Facture rejetée : modification impossible.")
            stale = self._stale(inv, version, "l'enregistrer")
            if stale:
                self._refuse_stale(inv, actor, "modification", "Modification", stale)
            else:
                before = inv["statut"]
                for k in EDITABLE_FIELDS:
                    if k in draft:
                        inv[k] = draft[k] or ""
                if "items" in draft:
                    inv["items"] = _clean_items(draft["items"])
                inv["modifiePar"] = actor
                self._write(inv, "en_attente_validation")
                note = " — approbation précédente annulée" if before == "approuvee" else ""
                self.audit(actor, "modification", f"Modification de la facture {inv['numero']}, soumise à validation{note}",
                           entite=inv["numero"])
                self._sync_anomalies(inv)
        if stale:
            raise ServiceError(stale)
        return self.get_invoice(invoice_id)

    def approve(self, invoice_id: str, actor: str, version=None) -> dict:
        refused = stale = None
        with self.tx():
            inv = self._get(invoice_id)
            if inv["statut"] == "approuvee" and (version is None or int(version) + 1 == int(inv["version"])):
                return self._out(inv)  # double clic sur « Approuver » : même décision, rien à refaire
            stale = self._stale(inv, version, "l'approuver")
            if stale:
                self._refuse_stale(inv, actor, "validation", "Approbation", stale)
            else:
                if inv["statut"] != "en_attente_validation":
                    raise ServiceError(f"Approbation impossible depuis le statut « {inv['statut']} ».")
                if four_eyes() and inv.get("modifiePar") == actor:
                    self.audit(actor, "validation", f"Approbation refusée pour {inv['numero']} : contrôle des quatre "
                               "yeux (même personne que la saisie)", entite=inv["numero"], statut="echec")
                    stale = ("Contrôle des quatre yeux : la personne qui a saisi ou modifié la facture ne peut pas "
                             "l'approuver. Demandez à une autre personne habilitée.")
                else:
                    rows = self._sync_anomalies(inv)  # recontrôle juste avant la décision
                    bl = blocking(rows)
                    if bl:
                        refused = bl
                        self.audit(actor, "validation", f"Approbation refusée pour {inv['numero']} : {len(bl)} "
                                   "anomalie(s) bloquante(s) non traitée(s)", entite=inv["numero"], statut="echec")
                    else:
                        self._write(inv, "approuvee")
                        self.audit(actor, "validation", f"Approbation humaine de la facture {inv['numero']}",
                                   entite=inv["numero"])
        if stale:
            raise ServiceError(stale)
        if refused:
            titres = " ; ".join(a["titre"] for a in refused[:4])
            raise ServiceError(f"Approbation refusée : {len(refused)} anomalie(s) bloquante(s) à traiter d'abord — {titres}.")
        return self.get_invoice(invoice_id)

    def reject(self, invoice_id: str, motif: str, actor: str, version=None) -> dict:
        stale = None
        with self.tx():
            inv = self._get(invoice_id)
            if inv["statut"] in ("emise", "rejetee"):
                raise ServiceError(f"Rejet impossible : facture déjà « {inv['statut']} ».")
            stale = self._stale(inv, version, "la rejeter")
            if stale:
                self._refuse_stale(inv, actor, "rejet", "Rejet", stale)
            else:
                self._write(inv, "rejetee")
                self.audit(actor, "rejet", f"Rejet de la facture {inv['numero']}" + (f" — motif : {motif}" if motif else ""),
                           entite=inv["numero"])
        if stale:
            raise ServiceError(stale)
        return self.get_invoice(invoice_id)

    def _emission_message(self, inv: dict, numero: str, canal: str) -> dict:
        """Message d'émission simulé ; la référence de paiement mobile money est FICTIVE et signalée comme telle."""
        client = find_partner([p for p in self.partners() if p.get("actif", True)], inv.get("clientNom"), "client")
        contact = (client or {}).get("email" if canal == "courriel" else "telephone") or ""
        ttc = _totals(inv["items"])["totalTTC"]
        ref = f"MOMO-FICTIF-{numero}"
        echeance = inv.get("dateEcheance") or "—"
        message = (f"Bonjour {inv.get('clientNom') or 'Madame, Monsieur'}, veuillez trouver la facture {numero} "
                   f"du {inv.get('dateFacture') or '—'} : {_fmt_fcfa(ttc)} TTC, à régler avant le {echeance}. "
                   f"Paiement possible par mobile money, référence {ref} (référence FICTIVE de démonstration). "
                   f"{inv.get('fournisseurNom') or ''}")
        return {"canal": canal, "canalLibelle": CANAUX[canal],
                "destinataire": contact or "coordonnées absentes du référentiel",
                "message": message.strip(), "referencePaiement": ref, "referenceFictive": True, "simule": True,
                "date": _now()}

    def emit(self, invoice_id: str, actor: str, version=None, canal: str = "courriel") -> dict:
        """Émission simulée, idempotente. Le numéro définitif est attribué ici, une seule fois.

        canal : courriel | sms | whatsapp (envoi simulé : rien ne sort du poste)."""
        if canal not in CANAUX:
            raise ServiceError("Canal d'émission inconnu : courriel, sms ou whatsapp.")
        refused = stale = None
        with self.tx():
            inv = self._get(invoice_id)
            if inv["statut"] == "emise":
                self.audit(actor, "emission", f"Rejeu ignoré : {inv['numero']} déjà émise (aucun nouveau numéro, "
                           "aucun second envoi)", entite=inv["numero"], statut="avertissement")
                return self._out(inv)
            stale = self._stale(inv, version, "l'émettre")
            if stale:
                self._refuse_stale(inv, actor, "emission", "Émission", stale)
            elif inv["statut"] != "approuvee":
                raise ServiceError("Émission refusée : la facture doit d'abord être approuvée par un humain.")
            else:
                bl = blocking(self._sync_anomalies(inv))
                if bl:
                    self._write(inv, "en_attente_validation")
                    self.audit(actor, "emission", f"Émission refusée pour {inv['numero']} : nouvelle anomalie bloquante",
                               entite=inv["numero"], statut="echec")
                    refused = bl
                else:
                    provisoire = inv["numero"]
                    numero = self._final_number()
                    inv["numeroProvisoire"] = provisoire
                    inv["emission"] = self._emission_message(inv, numero, canal)
                    inv["version"] = int(inv.get("version") or 1) + 1
                    data = {k: v for k, v in inv.items() if k not in self._COLUMNS}
                    self.db.execute("UPDATE invoices SET numero=?, statut='emise', data=?, date_emission=? WHERE id=?",
                                    (numero, json.dumps(data), _now(), invoice_id))
                    em = inv["emission"]
                    self.audit(actor, "emission", f"Émission simulée par {em['canalLibelle']} "
                               f"({em['destinataire']}) : {provisoire} → numéro définitif {numero} (aucun envoi réel)",
                               entite=numero)
                    # Seules des anomalies non bloquantes (mineures) peuvent rester : la personne qui émet les accepte.
                    for r in self.db.execute("SELECT id, data FROM anomalies WHERE invoice_id=? AND statut='nouvelle'",
                                             (invoice_id,)).fetchall():
                        self.db.execute("UPDATE anomalies SET statut='acceptee' WHERE id=?", (r["id"],))
                        self.audit(actor, "anomalie_resolue", f"Anomalie mineure « {json.loads(r['data'])['titre']} » "
                                   f"acceptée à l'émission de {numero} (non bloquante)", entite=numero)
        if stale:
            raise ServiceError(stale)
        if refused:
            raise ServiceError("Émission refusée : une anomalie bloquante est apparue au recontrôle. "
                               "La facture repasse en attente de validation.")
        return self.get_invoice(invoice_id)

    def record_payment(self, invoice_id: str, paid_on: str | None, actor: str, mode: str = "virement",
                       reference: str | None = None) -> dict:
        """Règlement simulé (aucun flux réel). Mode : virement, espèces, chèque ou mobile money."""
        if mode not in MODES_PAIEMENT:
            raise ServiceError("Mode de paiement inconnu : virement, especes, cheque ou mobile_money.")
        with self.tx():
            inv = self._get(invoice_id)
            if inv.get("typeDocument") == "avoir":
                raise ServiceError("Un avoir ne se « paie » pas : il réduit le montant dû de la facture d'origine.")
            if inv["statut"] != "emise":
                raise ServiceError("Seule une facture émise peut être marquée payée.")
            if inv.get("datePaiement"):
                return self._out(inv)  # rejeu : un seul règlement enregistré
            du = self._remaining_due(inv)
            if du <= 0:
                raise ServiceError("Rien à encaisser : la facture est entièrement soldée par avoir.")
            d = paid_on or date.today().isoformat()
            ref = (reference or "").strip() or ((inv.get("emission") or {}).get("referencePaiement") or "")
            paiement = {"mode": mode, "modeLibelle": MODES_PAIEMENT[mode], "reference": ref, "montant": as_number(du),
                        "simule": True, "referenceFictive": mode == "mobile_money"}
            self.db.execute("UPDATE invoices SET date_paiement=?, paiement=? WHERE id=?",
                            (d, json.dumps(paiement), invoice_id))
            self.audit(actor, "paiement", f"Règlement simulé de {inv['numero']} le {d} : {_fmt_fcfa(du)} par "
                       f"{MODES_PAIEMENT[mode]}" + (f" (réf. {ref})" if ref else ""), entite=inv["numero"])
        return self.get_invoice(invoice_id)

    def create_credit_note(self, invoice_id: str, lignes: list[dict] | None, motif: str, actor: str,
                           idempotency_key: str | None = None) -> dict:
        """Établit et émet (simulation) un avoir sur une facture émise.

        lignes : [{ligneId, quantite}] à créditer ; None = tout le restant (avoir total).
        Plafonné par ligne à la quantité facturée moins les avoirs déjà émis. Motif obligatoire.
        Même clé d'idempotence = même avoir (double clic, rejeu réseau).
        """
        motif = (motif or "").strip()
        if not motif:
            raise ServiceError("Le motif de l'avoir est obligatoire.")
        with self.tx():
            if idempotency_key:
                done = self.db.execute("SELECT invoice_id FROM idempotency WHERE key=?", (idempotency_key,)).fetchone()
                if done:
                    avoir = self._get(done["invoice_id"])
                    self.audit(actor, "avoir", f"Rejeu ignoré : avoir {avoir['numero']} déjà émis (aucun doublon)",
                               entite=avoir["numero"], statut="avertissement")
                    return self._out(avoir)
            inv = self._get(invoice_id)
            if inv.get("typeDocument") == "avoir":
                raise ServiceError("Impossible d'établir un avoir sur un avoir.")
            if inv["statut"] != "emise":
                raise ServiceError("Un avoir ne porte que sur une facture émise. Avant émission, modifiez ou rejetez "
                                   "la facture.")
            remaining = self._remaining_quantities(inv)
            by_id = {it["id"]: it for it in inv["items"]}
            if lignes is None:
                requested = {lid: q for lid, q in remaining.items() if q > 0}
            else:
                requested = {}
                for ligne in lignes:
                    lid, q = ligne.get("ligneId"), to_decimal(ligne.get("quantite"))
                    if lid not in by_id:
                        raise ServiceError("Ligne inconnue sur la facture d'origine.")
                    if q is None or q < 0:
                        raise ServiceError(f"« {by_id[lid]['designation']} » : quantité à créditer invalide.")
                    if q == 0:
                        continue
                    if q > remaining[lid]:
                        raise ServiceError(f"« {by_id[lid]['designation']} » : {as_number(q)} demandé(s) mais "
                                           f"{as_number(remaining[lid])} restant(s) à créditer.")
                    requested[lid] = q
            if not requested:
                raise ServiceError("Rien à créditer : indiquez au moins une quantité "
                                   "(ou la facture est déjà entièrement couverte par des avoirs).")

            avoir_id = _new_id("av")
            items = [{"id": f"{avoir_id}-{i + 1}", "reference": by_id[lid].get("reference"),
                      "designation": by_id[lid]["designation"], "quantite": as_number(-q),
                      "prixUnitaire": by_id[lid]["prixUnitaire"], "tva": by_id[lid]["tva"],
                      "remise": by_id[lid].get("remise", 0), "ligneOrigine": lid}
                     for i, (lid, q) in enumerate(requested.items())]
            numero = self._credit_note_number()
            avoir = {"id": avoir_id, "objet": f"Avoir sur {inv['numero']} — {motif}",
                     "dateFacture": date.today().isoformat(), "dateEcheance": "",
                     "clientNom": inv.get("clientNom") or "", "fournisseurNom": inv.get("fournisseurNom") or "",
                     "items": items, "typeDocument": "avoir", "kind": "avoir", "avoirDe": inv["id"],
                     "avoirDeNumero": inv["numero"], "motif": motif}
            self._insert(avoir, "emise", numero)
            self.db.execute("UPDATE invoices SET date_emission=? WHERE id=?", (_now(), avoir_id))
            if idempotency_key:
                self.db.execute("INSERT INTO idempotency(key,invoice_id,created_at) VALUES(?,?,?)",
                                (idempotency_key, avoir_id, _now()))
            ttc = _totals(items)["totalTTC"]
            solde = all(remaining[lid] - requested.get(lid, 0) == 0 for lid in remaining)
            self.audit(actor, "avoir", f"Avoir {'total' if solde else 'partiel'} {numero} émis sur {inv['numero']} : "
                       f"{f'{ttc:,}'.replace(',', ' ')} FCFA TTC — motif : {motif} (émission simulée)", entite=numero)
        return self.get_invoice(avoir_id)

    def create_rectificative(self, invoice_id: str, actor: str) -> dict:
        """Nouvelle facture (brouillon) liée à une facture émise déjà corrigée par avoir.

        Idempotent : une seule rectificative ouverte par facture d'origine. Elle reprend client, fournisseur et lignes
        de l'original comme point de départ ; elle suit ensuite le circuit normal (contrôles, approbation, émission)."""
        with self.tx():
            inv = self._get(invoice_id)
            if inv.get("typeDocument") == "avoir" or inv["statut"] != "emise":
                raise ServiceError("Une facture rectificative ne s'établit que sur une facture émise.")
            avoirs = self._credit_notes_of(inv["id"])
            if not avoirs:
                raise ServiceError("Établissez d'abord un avoir : la facture d'origine reste due tant qu'elle n'est "
                                   "pas annulée, la refacturer créerait un double paiement.")
            for other in self._all_internal():
                if other.get("rectifie") == inv["id"] and other["statut"] != "rejetee":
                    self.audit(actor, "creation", f"Rejeu ignoré : rectificative {other['numero']} déjà ouverte pour "
                               f"{inv['numero']}", entite=other["numero"], statut="avertissement")
                    return self._out(other)
            numero = self._provisional_number()
            new = {"id": _new_id("inv"), "objet": f"Facture rectificative de {inv['numero']} — {inv.get('objet') or ''}",
                   "dateFacture": date.today().isoformat(), "dateEcheance": "",
                   "clientNom": inv.get("clientNom") or "", "fournisseurNom": inv.get("fournisseurNom") or "",
                   "conditionsPaiement": inv.get("conditionsPaiement") or "",
                   "items": _clean_items([{**it, "id": f"it-{i + 1}"} for i, it in enumerate(inv["items"])]),
                   "numeroProvisoire": numero, "kind": "rectificative", "rectifie": inv["id"],
                   "rectifieNumero": inv["numero"], "avoirsLies": [a["numero"] for a in avoirs], "modifiePar": actor}
            self._insert(new, "brouillon", numero)
            self.audit(actor, "creation", f"Facture rectificative {numero} créée pour {inv['numero']} "
                       f"(après avoir {', '.join(new['avoirsLies'])}) — à compléter puis soumettre à validation",
                       entite=numero)
        return self.get_invoice(new["id"])

    # ------------------------------------------------------- pièce de livraison
    def _open_for_change(self, inv: dict):
        if inv.get("typeDocument") == "avoir" or inv["statut"] in ("emise", "rejetee"):
            raise ServiceError("Facture émise ou rejetée : le dossier n'est plus modifiable.")

    def attach_delivery(self, invoice_id: str, filename: str, data: bytes, actor: str, version=None) -> dict:
        """Rattache un bon de livraison (PDF) : les quantités livrées sont comparées aux quantités facturées."""
        validate_pdf_bytes(data)
        pages = extract_pages(data)  # PdfError -> HTTP 400
        bl = parse_delivery(pages)
        if not bl["lignes"]:
            raise ServiceError("Aucune ligne lue sur le bon de livraison (format attendu : "
                               "« Réf | Désignation | Qté commandée | Qté livrée »). Saisissez les quantités livrées.")
        stale = None
        with self.tx():
            inv = self._get(invoice_id)
            self._open_for_change(inv)
            stale = self._stale(inv, version, "rattacher le bon de livraison")
            if stale:
                self._refuse_stale(inv, actor, "modification", "Rattachement du bon de livraison", stale)
            else:
                h = sha256(data)
                path = self.uploads / f"bl-{inv['id']}-{h[:12]}.pdf"
                path.write_bytes(data)
                bl.update(fichier=path.name, sha256=h, documentNom=Path(filename or "bon_livraison.pdf").name,
                          source="pdf", date_import=_now())
                inv["livraison"] = bl
                inv["modifiePar"] = actor
                self._write(inv, "en_attente_validation" if inv["statut"] != "brouillon" else "brouillon")
                self.audit(actor, "upload", f"Bon de livraison {bl.get('numero') or '(sans numéro)'} rattaché à "
                           f"{inv['numero']} : {len(bl['lignes'])} ligne(s) lue(s), comparaison commandé / livré",
                           document_nom=bl["documentNom"], entite=inv["numero"])
                self._sync_anomalies(inv)
        if stale:
            raise ServiceError(stale)
        return self.get_invoice(invoice_id)

    def set_delivered_quantities(self, invoice_id: str, lignes: list[dict], actor: str, version=None) -> dict:
        """Correction humaine des quantités livrées (lecture du bon erronée, ou bon saisi à la main)."""
        stale = None
        with self.tx():
            inv = self._get(invoice_id)
            self._open_for_change(inv)
            stale = self._stale(inv, version, "corriger les quantités livrées")
            if stale:
                self._refuse_stale(inv, actor, "correction", "Correction des quantités livrées", stale)
            else:
                bl = inv.get("livraison") or {"numero": None, "lignes": [], "source": "saisie"}
                changes = []
                for ligne in lignes:
                    q = to_decimal(ligne.get("quantiteLivree"))
                    if q is None or q < 0:
                        raise ServiceError("Quantité livrée invalide (nombre ≥ 0 attendu).")
                    idx = ligne.get("index")
                    if idx is not None and 0 <= int(idx) < len(bl["lignes"]):
                        old = bl["lignes"][int(idx)]
                        if Decimal(str(old.get("quantiteLivree"))) != q:
                            changes.append(f"{old.get('designation') or old.get('reference')} : "
                                           f"{old.get('quantiteLivree')} → {as_number(q)}")
                        old["quantiteLivree"] = as_number(q)
                        old["corrigee"] = True
                    else:
                        bl["lignes"].append({"reference": ligne.get("reference"), "designation": ligne.get("designation"),
                                             "quantiteCommandee": None, "quantiteLivree": as_number(q),
                                             "source": "saisie manuelle", "corrigee": True})
                        changes.append(f"{ligne.get('designation') or ligne.get('reference')} : {as_number(q)} (ajout)")
                inv["livraison"] = bl
                inv["modifiePar"] = actor
                self._write(inv, "en_attente_validation" if inv["statut"] != "brouillon" else "brouillon")
                self.audit(actor, "correction", f"Correction manuelle des quantités livrées sur {inv['numero']} : "
                           + ("; ".join(changes) or "aucun changement"), entite=inv["numero"])
                self._sync_anomalies(inv)
        if stale:
            raise ServiceError(stale)
        return self.get_invoice(invoice_id)

    def delivery_file(self, invoice_id: str) -> tuple[Path, str]:
        inv = self._get(invoice_id)
        bl = inv.get("livraison") or {}
        if not bl.get("fichier"):
            raise NotFound("Aucun bon de livraison importé pour cette facture")
        return self.uploads / bl["fichier"], bl.get("documentNom") or "bon_livraison.pdf"

    # ----------------------------------------------------------- comptes de test
    def seed_users(self, users: list[dict]) -> int:
        """Crée les comptes de test (mots de passe hachés PBKDF2) si aucun compte n'existe."""
        with self.tx():
            if self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                return 0
            for u in users:
                if u["role"] not in ROLES:
                    raise ServiceError(f"Rôle inconnu : {u['role']}")
                sel, empreinte = hash_password(u["motDePasse"])
                self.db.execute("INSERT INTO users(login,nom,role,sel,empreinte,actif) VALUES(?,?,?,?,?,1)",
                                (u["login"].lower(), u["nom"], u["role"], sel, empreinte))
            self.audit(SYSTEM, "creation", f"{len(users)} compte(s) de test créé(s) (mots de passe hachés)")
        return len(users)

    @staticmethod
    def _user_out(row) -> dict:
        return {"login": row["login"], "nom": row["nom"], "role": row["role"], "roleLibelle": ROLE_LABELS[row["role"]]}

    def login(self, login: str, password: str) -> tuple[str, dict]:
        login = (login or "").strip().lower()
        now = time.time()
        recent = [t for t in self.failed_logins.get(login, []) if now - t < LOCK_SECONDS]
        self.failed_logins[login] = recent
        if len(recent) >= MAX_FAILED_LOGINS:
            self._audit_alone(login or "inconnu", "connexion", "Connexion bloquée : trop d'échecs successifs",
                              statut="echec")
            raise AuthError("Trop de tentatives échouées : réessayez dans quelques minutes.")
        row = self.db.execute("SELECT * FROM users WHERE login=? AND actif=1", (login,)).fetchone()
        ok = row is not None and secrets.compare_digest(hash_password(password or "", row["sel"])[1], row["empreinte"])
        if not ok:
            recent.append(now)
            self._audit_alone(login or "inconnu", "connexion", "Échec de connexion (identifiant ou mot de passe "
                              "incorrect)", statut="echec")
            raise AuthError("Identifiant ou mot de passe incorrect.")
        self.failed_logins.pop(login, None)
        jeton = secrets.token_urlsafe(32)
        expire = datetime.fromtimestamp(now + SESSION_HOURS * 3600).isoformat(timespec="seconds")
        with self.tx():
            self.db.execute("INSERT INTO sessions(jeton,login,expire) VALUES(?,?,?)",
                            (hashlib.sha256(jeton.encode()).hexdigest(), login, expire))
            self.audit(row["nom"], "connexion", f"Connexion ({ROLE_LABELS[row['role']]})")
        return jeton, self._user_out(row)

    def user_from_token(self, jeton: str | None) -> dict | None:
        if not jeton:
            return None
        with self.lock:
            row = self.db.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.login = s.login "
                "WHERE s.jeton=? AND s.expire > ? AND u.actif=1",
                (hashlib.sha256(jeton.encode()).hexdigest(), _now())).fetchone()
        return self._user_out(row) if row else None

    def logout(self, jeton: str | None, actor: str):
        if not jeton:
            return
        with self.tx():
            self.db.execute("DELETE FROM sessions WHERE jeton=?", (hashlib.sha256(jeton.encode()).hexdigest(),))
            self.audit(actor, "connexion", "Déconnexion")

    def pdf(self, invoice_id: str) -> tuple[bytes, str]:
        inv = self.get_invoice(invoice_id)
        return invoice_pdf(inv), inv["numero"]

    # --------------------------------------------------------------- anomalies
    def _anomaly_out(self, row) -> dict:
        d = json.loads(row["data"])
        d.update(id=row["id"], statut=row["statut"], invoiceId=row["invoice_id"], dateDetection=row["date_detection"])
        return d

    def list_anomalies(self) -> list[dict]:
        with self.lock:
            return [self._anomaly_out(r) for r in
                    self.db.execute("SELECT * FROM anomalies ORDER BY date_detection DESC, rowid DESC")]

    def _sync_anomalies(self, inv: dict) -> list[dict]:
        """Recalcule les anomalies de la facture et les rapproche de l'existant. Retourne les lignes à jour."""
        findings = analyze_invoice(inv, self.partners(), self.products(), self._all_internal())
        existing = {r["akey"]: r for r in self.db.execute("SELECT * FROM anomalies WHERE invoice_id=?", (inv["id"],))}
        seen = set()
        for f in findings:
            seen.add(f.key)
            data = {"type": f.type, "severite": f.severite, "titre": f.titre, "description": f.description,
                    "champ": f.champ, "valeurDetectee": f.valeur_detectee, "valeurAttendue": f.valeur_attendue,
                    "documentId": inv.get("documentId"), "code": f.code}
            row = existing.get(f.key)
            if row is None:
                self.db.execute("INSERT INTO anomalies(id,invoice_id,akey,statut,data,date_detection) VALUES(?,?,?,?,?,?)",
                                (_new_id("an"), inv["id"], f.key, "nouvelle", json.dumps(data), _now()))
                continue
            statut = row["statut"]
            old = json.loads(row["data"])
            # « corrigée » alors que toujours détectée, ou valeur changée depuis la décision humaine : réouverture
            if statut == "corrigee" or (statut in ("acceptee", "rejetee") and old.get("valeurDetectee") != f.valeur_detectee):
                statut = "nouvelle"
            self.db.execute("UPDATE anomalies SET data=?, statut=? WHERE id=?", (json.dumps(data), statut, row["id"]))
        for key, row in existing.items():
            if key not in seen and row["statut"] == "nouvelle":
                self.db.execute("UPDATE anomalies SET statut='corrigee' WHERE id=?", (row["id"],))
                titre = json.loads(row["data"])["titre"]
                self.audit(SYSTEM, "anomalie_resolue", f"Anomalie « {titre} » résolue après correction des données",
                           entite=inv["numero"])
        return [dict(r) | json.loads(r["data"]) for r in
                self.db.execute("SELECT * FROM anomalies WHERE invoice_id=?", (inv["id"],))]

    def _resync_open_invoices(self):
        for inv in self._all_internal():
            if inv["statut"] in ("en_attente_validation", "approuvee", "en_traitement"):
                self._sync_anomalies(inv)

    def set_anomaly_status(self, anomaly_id: str, statut: str, actor: str) -> dict:
        if statut not in ("nouvelle", "corrigee", "acceptee", "rejetee"):
            raise ServiceError("Statut d'anomalie invalide.")
        with self.tx():
            row = self.db.execute("SELECT * FROM anomalies WHERE id=?", (anomaly_id,)).fetchone()
            if not row:
                raise NotFound("Anomalie introuvable")
            data = json.loads(row["data"])
            inv = self._get(row["invoice_id"])
            if inv["statut"] in ("emise", "rejetee"):
                raise ServiceError("La facture est clôturée : l'anomalie n'est plus modifiable.")
            if data["severite"] == CRITIQUE and statut in ("acceptee", "rejetee"):
                raise ServiceError("Anomalie critique : elle ne peut pas être acceptée ni ignorée. "
                                   "Corrigez la facture ; l'anomalie disparaîtra au recontrôle.")
            if statut == "corrigee":
                still = any(f.key == row["akey"] for f in
                            analyze_invoice(inv, self.partners(), self.products(), self._all_internal()))
                if still:
                    raise ServiceError("Le contrôle détecte toujours cette anomalie : corrigez d'abord la facture "
                                       "ou le référentiel.")
            self.db.execute("UPDATE anomalies SET statut=? WHERE id=?", (statut, anomaly_id))
            libelles = {"acceptee": "acceptée (justifiée par l'opérateur)", "rejetee": "rejetée (fausse alerte)",
                        "corrigee": "corrigée", "nouvelle": "rouverte"}
            self.audit(actor, "anomalie_resolue", f"Anomalie « {data['titre']} » {libelles[statut]}",
                       entite=inv["numero"], statut="avertissement" if statut == "rejetee" else "succes")
            out = self._anomaly_out(self.db.execute("SELECT * FROM anomalies WHERE id=?", (anomaly_id,)).fetchone())
        return out

    # --------------------------------------------------------------- documents
    def _doc_out(self, row) -> dict:
        inv = self.db.execute("SELECT id FROM invoices WHERE document_id=?", (row["id"],)).fetchone()
        return {"id": row["id"], "nom": row["nom"], "type": row["type"], "taille": row["taille"],
                "pages": row["pages"], "statutExtraction": row["statut"], "dateUpload": row["date_upload"],
                "extraction": json.loads(row["extraction"]) if row["extraction"] else None,
                "erreur": row["erreur"], "invoiceId": inv["id"] if inv else None}

    def list_documents(self) -> list[dict]:
        with self.lock:
            return [self._doc_out(r) for r in self.db.execute("SELECT * FROM documents ORDER BY date_upload DESC")]

    def document_file(self, doc_id: str) -> tuple[Path, str]:
        row = self.db.execute("SELECT file_path, nom FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row:
            raise NotFound("Document introuvable")
        return Path(row["file_path"]), row["nom"]

    def _dup_number(self, numero: str, fournisseur: str) -> str | None:
        for inv in self._all_internal():
            if (inv["statut"] != "rejetee" and (inv.get("refSource") or "").lower() == numero.lower()
                    and (inv.get("fournisseurNom") or "").lower() == fournisseur.lower()):
                return inv["numero"]
        return None

    def import_document(self, filename: str, data: bytes, actor: str) -> tuple[dict, bool]:
        """Import idempotent (empreinte SHA-256) + extraction. Retourne (document, doublon?)."""
        validate_pdf_bytes(data)  # PdfError -> HTTP 400
        h = sha256(data)
        nom = Path(filename or "document.pdf").name
        with self.tx():
            row = self.db.execute("SELECT * FROM documents WHERE sha256=?", (h,)).fetchone()
            if row:
                self.audit(actor, "upload", f"Document déjà importé ({row['nom']}) : dossier existant réutilisé, "
                           "aucun doublon créé", document_nom=nom, statut="avertissement")
                return self._doc_out(row), True
            doc_id = _new_id("doc")
            path = self.uploads / f"{doc_id}.pdf"
            path.write_bytes(data)
            self.db.execute("INSERT INTO documents(id,sha256,nom,type,taille,statut,date_upload,file_path) "
                            "VALUES(?,?,?,?,?,?,?,?)",
                            (doc_id, h, nom, "facture_fournisseur", len(data), "en_cours", _now(), str(path)))
            self.audit(actor, "upload", f"Import du document {nom} (empreinte {h[:12]}…)", document_nom=nom)

        try:
            pages = extract_pages(data)
            via = None
        except PdfError as exc:
            if "scanné" in str(exc) and ocr_available():
                pages, via = ocr_scanned_pdf(data)["pages"], "ocr"
            else:
                with self.tx():
                    self.db.execute("UPDATE documents SET statut='echec', erreur=? WHERE id=?", (str(exc), doc_id))
                    self.audit(SYSTEM, "extraction", f"Échec d'extraction : {exc}", document_nom=nom, statut="echec")
                return self._doc_out(self.db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()), False

        raw = parse_document(pages, self.mode)  # hors transaction : le modèle local peut prendre ~30 s
        if via:
            raw["extracteur"] = f"ocr + {raw['extracteur']}"
        with self.tx():
            extraction = build_extraction(raw, doc_id, self.partners(), self.products(), self._dup_number)
            dtype = "devis" if extraction["kind"] == "devis" else "facture_fournisseur"
            self.db.execute("UPDATE documents SET statut='termine', pages=?, type=?, raw_text=?, extraction=? WHERE id=?",
                            (len(pages), dtype, "\n".join(pages), json.dumps(extraction), doc_id))
            n = count_issues(extraction)
            self.audit(SYSTEM, "extraction", f"Extraction terminée ({extraction['extracteur']}) — "
                       f"{n} champ(s) à vérifier par un humain", document_nom=nom,
                       statut="avertissement" if n else "succes")
            return self._doc_out(self.db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()), False

    def _save_extraction(self, doc_id: str, new: dict, actor: str):
        row = self.db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row or not row["extraction"]:
            raise NotFound("Extraction introuvable")
        if self.db.execute("SELECT 1 FROM invoices WHERE document_id=?", (doc_id,)).fetchone():
            raise ServiceError("Une facture a déjà été créée depuis ce document : modifiez la facture.")
        old = json.loads(row["extraction"])
        merged = dict(old)  # champs système (kind, fiscal, totaux imprimés…) conservés côté serveur
        changes = []
        for k in ("numeroFacture", "dateFacture", "dateEcheance", "client", "fournisseur", "conditionsPaiement"):
            if k in new and isinstance(new[k], dict) and k in old:
                if new[k].get("value") != old[k].get("value") or new[k].get("confidence") != old[k].get("confidence"):
                    changes.append(k)
                merged[k] = {**old[k], "value": new[k].get("value", ""), "confidence": new[k].get("confidence", "a_verifier"),
                             "message": new[k].get("message")}
        if "items" in new:
            items = []
            for it in new["items"]:
                clean = {"id": it.get("id") or _new_id("ex-it"), "reference": it.get("reference")}
                for k in ("designation", "quantite", "prixUnitaire", "tva", "remise"):
                    f = it.get(k) or ({"value": 0, "confidence": "valide"} if k == "remise" else {})
                    val = f.get("value", "")
                    clean[k] = {**f, "value": (str(val) if k == "designation" else _num(val))}
                items.append(clean)
            if json.dumps(items, sort_keys=True) != json.dumps(old["items"], sort_keys=True):
                changes.append("lignes")
            merged["items"] = items
        # re-comparaison des totaux imprimés avec le nouveau recalcul
        printed = {key: ({"value": merged[name]["value"], "source": merged[name].get("source"),
                          "page": merged[name].get("page")} if merged[name].get("source") else None)
                   for key, name in (("totalHT", "totalHTOcr"), ("totalTVA", "totalTVAOcr"), ("totalTTC", "totalTTCOcr"))}
        merged = apply_totals(merged, printed)
        self.db.execute("UPDATE documents SET extraction=? WHERE id=?", (json.dumps(merged), doc_id))
        if changes:
            self.audit(actor, "correction", "Correction manuelle : " + ", ".join(changes), document_nom=row["nom"])
        return merged

    def save_extraction(self, doc_id: str, extraction: dict, actor: str) -> dict:
        with self.tx():
            self._save_extraction(doc_id, extraction, actor)
            return self._doc_out(self.db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone())

    def create_invoice_from_document(self, doc_id: str, extraction: dict | None, actor: str) -> dict:
        """Idempotent : un document ne produit qu'une facture."""
        with self.tx():
            existing = self.db.execute("SELECT id, numero FROM invoices WHERE document_id=?", (doc_id,)).fetchone()
            if existing:
                self.audit(actor, "validation", f"Facture {existing['numero']} déjà créée depuis ce document "
                           "(rejeu ignoré)", entite=existing["numero"], statut="avertissement")
                inv_id = existing["id"]
            else:
                ext = self._save_extraction(doc_id, extraction, actor) if extraction else None
                row = self.db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
                if not row or not row["extraction"]:
                    raise NotFound("Extraction introuvable")
                ext = ext or json.loads(row["extraction"])
                numero = self._provisional_number()
                kind = ext.get("kind", "facture")
                ref = ext["numeroFacture"]["value"] or None
                printed = {k: (ext[n]["value"] if ext[n].get("source") else None)
                           for k, n in (("totalHT", "totalHTOcr"), ("totalTVA", "totalTVAOcr"), ("totalTTC", "totalTTCOcr"))}
                inv = {
                    "id": _new_id("inv"),
                    "objet": f"{'Devis' if kind == 'devis' else 'Facture'} {ref or 'sans numéro'} — {row['nom']}",
                    "dateFacture": (date.today().isoformat() if kind == "devis" else ext["dateFacture"]["value"]) or "",
                    "dateEcheance": ext["dateEcheance"]["value"] or "",
                    "clientNom": ext["client"]["value"] or "", "fournisseurNom": ext["fournisseur"]["value"] or "",
                    "items": _clean_items([{"id": it["id"], "reference": it.get("reference"),
                                            "designation": it["designation"]["value"],
                                            "quantite": it["quantite"]["value"], "prixUnitaire": it["prixUnitaire"]["value"],
                                            "tva": it["tva"]["value"],
                                            "remise": (it.get("remise") or {}).get("value", 0)} for it in ext["items"]]),
                    "conditionsPaiement": (ext.get("conditionsPaiement") or {}).get("value") or "",
                    "refSource": ref, "sourceTotals": printed, "kind": kind, "fiscal": ext.get("fiscal", {}),
                    "numeroProvisoire": numero, "documentId": doc_id, "modifiePar": actor,
                }
                self._insert(inv, "en_attente_validation", numero, doc_id)
                inv.update(numero=numero, statut="en_attente_validation", version=1)
                self.audit(actor, "validation", f"Facture {numero} créée depuis {row['nom']} et soumise à validation",
                           document_nom=row["nom"], entite=numero)
                self._sync_anomalies(inv)
                inv_id = inv["id"]
        return self.get_invoice(inv_id)

    # ------------------------------------------------------------------ relances
    def reminders(self, today: date | None = None) -> list[dict]:
        out = []
        with self.lock:
            for inv in self._all_internal():
                if (inv["statut"] != "emise" or inv.get("typeDocument") == "avoir" or inv.get("datePaiement")
                        or not inv.get("dateEcheance")):
                    continue
                days = overdue_days(inv["dateEcheance"], today)
                if days <= 0:
                    continue
                ttc = self._remaining_due(inv)  # TTC diminué des avoirs émis
                if ttc <= 0:
                    continue
                d = draft_reminder(inv.get("clientNom") or "Client", inv["numero"], ttc, days)
                last = self.db.execute("SELECT niveau, date, utilisateur FROM reminders WHERE invoice_id=? "
                                       "ORDER BY id DESC LIMIT 1", (inv["id"],)).fetchone()
                out.append({"invoiceId": inv["id"], "numero": inv["numero"], "clientNom": inv.get("clientNom"),
                            "montantTTC": as_number(ttc), "dateEcheance": inv["dateEcheance"], "joursRetard": days,
                            "niveau": d["niveau"], "ton": d["ton"], "brouillon": d["brouillon"], "source": d["source"],
                            "derniereRelance": dict(last) if last else None})
        return sorted(out, key=lambda r: -r["joursRetard"])

    def approve_reminder(self, invoice_id: str, texte: str, actor: str) -> dict:
        if not (texte or "").strip():
            raise ServiceError("Le texte de la relance est vide.")
        r = next((x for x in self.reminders() if x["invoiceId"] == invoice_id), None)
        if not r:
            raise ServiceError("Aucune relance due pour cette facture (non émise, payée ou non échue).")
        with self.tx():
            self.db.execute("INSERT INTO reminders(invoice_id,niveau,texte,utilisateur,date) VALUES(?,?,?,?,?)",
                            (invoice_id, r["niveau"], texte.strip(), actor, _now()))
            self.audit(actor, "relance", f"Relance niveau {r['niveau']} ({r['ton'].lower()}) approuvée pour "
                       f"{r['numero']} — {r['joursRetard']} j de retard — envoi simulé", entite=r["numero"])
        return r

    # ---------------------------------------------------------------- lecture
    def list_audit(self) -> list[dict]:
        with self.lock:
            return [{"id": f"au-{r['id']}", "utilisateur": r["utilisateur"], "action": r["action"],
                     "libelle": r["libelle"], "documentNom": r["document_nom"], "entite": r["entite"],
                     "statut": r["statut"], "date": r["date"]}
                    for r in self.db.execute("SELECT * FROM audit ORDER BY id DESC")]

    def state(self) -> dict:
        with self.lock:
            return {"invoices": self.list_invoices(), "documents": self.list_documents(),
                    "anomalies": self.list_anomalies(), "partners": self.partners(), "products": self.products(),
                    "audit": self.list_audit(), "reminders": self.reminders()}

    # ------------------------------------------------------------- démonstration
    def seed(self, seed: dict) -> bool:
        """Charge le jeu de démonstration si la base est vide."""
        with self.tx():
            if self.db.execute("SELECT COUNT(*) FROM partners").fetchone()[0]:
                return False
            for p in seed["partners"]:
                self.db.execute("INSERT INTO partners(id,data) VALUES(?,?)", (p["id"], json.dumps(p)))
            for p in seed["products"]:
                self.db.execute("INSERT INTO products(id,reference,data) VALUES(?,?,?)",
                                (p["id"], p["reference"], json.dumps(p)))
            for s in seed["invoices"]:
                inv = {"id": s["id"], "objet": s["objet"], "dateFacture": s["dateFacture"],
                       "dateEcheance": s.get("dateEcheance", ""), "clientNom": s["clientNom"],
                       "fournisseurNom": s["fournisseurNom"], "kind": "manuelle",
                       "conditionsPaiement": s.get("conditionsPaiement", ""),
                       "items": _clean_items([{"id": f"{s['id']}-{j + 1}", "reference": ln[0], "designation": ln[1],
                                               "quantite": ln[2], "prixUnitaire": ln[3], "tva": ln[4],
                                               "remise": ln[5] if len(ln) > 5 else 0}
                                              for j, ln in enumerate(s["items"])])}
                provisoire = self._provisional_number()
                inv["numeroProvisoire"] = provisoire
                numero = self._final_number() if s["statut"] == "emise" else provisoire
                self._insert(inv, s["statut"], numero)
                if s["statut"] == "emise":
                    self.db.execute("UPDATE invoices SET date_emission=?, date_paiement=? WHERE id=?",
                                    (s["dateFacture"] + "T10:00:00", s.get("datePaiement"), s["id"]))
            self.audit(SYSTEM, "creation", "Initialisation du jeu de démonstration (données 100 % fictives)")
            self._resync_open_invoices()
        return True

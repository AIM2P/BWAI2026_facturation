"""Texte d'un devis/facture -> extraction structurée au format de l'interface (ExtractedDocument).

Deux étapes :
1. `parse_text` : lecture déterministe par règles (format documenté ci-dessous). Chaque valeur
   garde son extrait source et sa page. Une valeur absente reste None : rien n'est inventé.
   `parse_with_ollama` (optionnel) produit la même structure ; toute valeur non retrouvée
   telle quelle dans le texte source est marquée « à vérifier ».
2. `build_extraction` : confronte les valeurs au référentiel et au recalcul (Decimal) et
   attribue un niveau de confiance : valide | a_verifier | incoherent.

Format reconnu par les règles (une information par ligne) :
    FACTURE N° FAC-2026-0477          (ou « DEVIS DEV-2026-001 »)
    Fournisseur : TECHNO-SERVE Informatique
    Client : Ministère des Finances Publics
    Date : 2026-11-20                 (ou 20/11/2026)
    Échéance : 2026-12-20
    MAT-PC-PRO | Ordinateur portable | 3 | 645 000 | 18      (réf | désignation | qté | PU HT | TVA %)
    MAT-PC-PRO | Ordinateur portable | 3 | 645 000 | 18 | 5  (6e colonne facultative : remise %)
    Conditions de paiement : 30 jours fin de mois             (ou « Paiement à réception », « Paiement à 45 jours »)
    Total HT : 1 935 000   /   TVA : 348 300   /   Total TTC : 2 283 300

Bon de livraison (parse_delivery) :
    BON DE LIVRAISON N° BL-GO-8821 / Client : … / Date de livraison : … / Commande : GO-8821
    MAT-MOB-BUREAU | Bureau direction | 4 | 3                 (réf | désignation | qté commandée | qté livrée)
"""
import json
import os
import re
import time
import unicodedata
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from .calculations import as_number, compute_totals, to_decimal
from .extractor import extract_invoice_fields
from .fiscal_benin import TVA_RATE_PERCENT

PRICE_TOLERANCE_PERCENT = Decimal("10")
DISCOUNT_REVIEW_PERCENT = Decimal("15")  # au-delà : remise inhabituelle, revue humaine (paramètre)
STANDARD_VAT_RATES = {Decimal("0"), TVA_RATE_PERCENT}  # paramètres à confirmer (CGI Bénin)

_DIGIT_ID = r"([A-Z0-9/\-]*\d[A-Z0-9/\-]*)"
HEADER_PATTERNS = {
    "numeroFacture": [
        r"^(?:FACTURE|DEVIS)\s*(?:N[°o]\.?\s*)?[:#\-]?\s*" + _DIGIT_ID + r"\s*$",
        r"^N[°o]\.?\s*(?:de\s+)?(?:la\s+)?(?:facture|devis)\s*[:\-]?\s*" + _DIGIT_ID,
    ],
    "dateFacture": [r"^Date(?:\s+(?:de\s+(?:la\s+)?facture|du\s+devis|d['’]\s*[ée]mission))?\s*[:\-]\s*(.+)$"],
    "dateEcheance": [r"^(?:Date\s+d['’]\s*)?[ÉEé]ch[ée]ance\s*[:\-]\s*(.+)$"],
    "client": [r"^(?:Client|Factur[ée]\s+[àa]|Destinataire)\s*[:\-]\s*(.+)$"],
    "fournisseur": [r"^(?:Fournisseur|[ÉE]metteur|Vendeur)\s*[:\-]\s*(.+)$"],
    "totalHT": [r"^Total\s+HT\s*[:\-]?\s*(.+)$"],
    "totalTVA": [r"^(?:Total\s+)?TVA(?:\s*\([^)]*\))?\s*[:\-]\s*(.+)$"],
    "totalTTC": [r"^(?:Total\s+TTC|Net\s+[àa]\s+payer)\s*[:\-]?\s*(.+)$"],
    "conditionsPaiement": [r"^Conditions?\s+de\s+(?:paiement|r[èe]glement)\s*[:\-]\s*(.+)$",
                           r"^((?:Paiement|R[èe]glement)\s+(?:[àa]\s+|comptant|sous\s+|net\s+).*?)\.?$"],
}
LINE_RE = re.compile(r"^([A-Z0-9][A-Z0-9_.\-]*)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)"
                     r"(?:\s*\|\s*(.*?))?\s*$", re.IGNORECASE)
DELIVERY_LINE_RE = re.compile(r"^([A-Z0-9][A-Z0-9_.\-]*)\s*\|\s*(.*?)\s*\|\s*(.*?)(?:\s*\|\s*(.*?))?\s*$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# 1. Lecture du texte
# ---------------------------------------------------------------------------

def _src(value, line, page):
    return {"value": value, "source": line, "page": page}


def parse_text(pages: list[str]) -> dict:
    raw: dict = {"items": [], "kind": None, "extracteur": "règles déterministes"}
    for page_no, text in enumerate(pages, start=1):
        for line in (ln.strip() for ln in text.splitlines()):
            if not line:
                continue
            if raw["kind"] is None:
                if re.match(r"^DEVIS\b", line, re.IGNORECASE):
                    raw["kind"] = "devis"
                elif re.match(r"^FACTURE\b", line, re.IGNORECASE):
                    raw["kind"] = "facture"
            for field, patterns in HEADER_PATTERNS.items():
                if field in raw:
                    continue
                for pat in patterns:
                    m = re.match(pat, line, re.IGNORECASE)
                    if m and m.group(1).strip():
                        raw[field] = _src(m.group(1).strip(), line, page_no)
                        break
            m = LINE_RE.match(line)
            if m:
                ref, desig, qty, pu, tva, rem = ((g or "").strip() for g in m.groups())
                if desig.lower().startswith(("désignation", "designation")):
                    continue
                raw["items"].append({
                    "reference": ref, "designation": desig or None,
                    "quantite": to_decimal(qty), "prixUnitaire": to_decimal(pu),
                    "tva": to_decimal(tva.replace("%", "")),
                    "remise": to_decimal(rem.replace("%", "")) if rem else None, "remise_colonne": bool(m.group(6)),
                    "source": line, "page": page_no,
                })
    fiscal = extract_invoice_fields("\n".join(pages))
    raw["fiscal"] = {"ifu": fiscal.get("ifu"), "codeMecef": fiscal.get("code_mecef")}
    return raw


DELIVERY_HEADER = {
    "numero": r"^BON\s+DE\s+LIVRAISON\s*(?:N[°o]\.?\s*)?[:#\-]?\s*" + _DIGIT_ID + r"\s*$",
    "date": r"^Date(?:\s+de\s+livraison)?\s*[:\-]\s*(.+)$",
    "clientNom": r"^(?:Client|Livr[ée]\s+[àa]|Destinataire)\s*[:\-]\s*(.+)$",
    "fournisseurNom": r"^(?:Fournisseur|[ÉE]metteur|Exp[ée]diteur)\s*[:\-]\s*(.+)$",
    "commande": r"^(?:Commande|Bon\s+de\s+commande|R[ée]f\.?\s*commande)\s*(?:N[°o]\.?)?\s*[:\-]\s*(.+)$",
}


def parse_delivery(pages: list[str]) -> dict:
    """Bon de livraison (règles) : quantités livrées par article, avec extrait source. Rien n'est inventé."""
    bl: dict = {"numero": None, "date": None, "clientNom": None, "fournisseurNom": None, "commande": None, "lignes": []}
    for page_no, text in enumerate(pages, start=1):
        for line in (ln.strip() for ln in text.splitlines()):
            if not line:
                continue
            for key, pat in DELIVERY_HEADER.items():
                m = re.match(pat, line, re.IGNORECASE)
                if bl[key] is None and m and m.group(1).strip():
                    val = m.group(1).strip()
                    bl[key] = (parse_date(val) or val) if key == "date" else val
            cells = [c.strip() for c in line.split("|")]
            if len(cells) in (3, 4) and re.match(r"^[A-Z0-9][A-Z0-9_.\-]*$", cells[0], re.IGNORECASE):
                if cells[1].lower().startswith(("désignation", "designation")):
                    continue
                commandee = to_decimal(cells[2]) if len(cells) == 4 else None
                livree = to_decimal(cells[-1])
                bl["lignes"].append({"reference": cells[0], "designation": cells[1] or None,
                                     "quantiteCommandee": as_number(commandee) if commandee is not None else None,
                                     "quantiteLivree": as_number(livree) if livree is not None else None,
                                     "source": line, "page": page_no})
    return bl


def parse_terms(text: str | None) -> dict | None:
    """« 30 jours fin de mois », « à 45 jours », « à réception », « comptant » -> {jours, finDeMois}. Sinon None."""
    t = _norm(text)
    if not t:
        return None
    if re.search(r"\b(reception|comptant|a la commande|immediat)\b", t):
        return {"jours": 0, "finDeMois": False}
    m = re.search(r"\b(\d{1,3})\s*j(?:ours?)?\b(\s+fin\s+de\s+mois)?", t)
    if m:
        return {"jours": int(m.group(1)), "finDeMois": bool(m.group(2))}
    return None


def echeance_from_terms(date_iso: str | None, terms: dict | None) -> str | None:
    """Échéance déterministe : date + N jours, puis fin du mois si « fin de mois »."""
    if not date_iso or not terms:
        return None
    try:
        d = date.fromisoformat(date_iso) + timedelta(days=terms["jours"])
    except ValueError:
        return None
    if terms["finDeMois"]:
        nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        d = nxt - timedelta(days=1)
    return d.isoformat()


# ---------------------------------------------------------------------------
# 1 bis. Modèle de langue local (Ollama) : IA ciblée, sous garde-fou
# ---------------------------------------------------------------------------
# Modes (variable NOVA_EXTRACTION) :
#   regles  : règles seules ;
#   hybride : règles d'abord ; le modèle n'est appelé que si les règles n'ont lu aucune ligne
#             ou l'un des champs essentiels, et ne complète QUE ce qui manque (défaut) ;
#   ollama  : modèle seul (comparaison / évaluation).
# Garde-fou : le modèle propose, le code vérifie. Une date ou un nombre proposé n'est repris que
# s'il est écrit dans le document (dans la ligne de l'article pour les quantités et prix) ;
# sinon il est écarté et la raison est affichée. Tout champ issu du modèle est « à vérifier ».

MODES = ("regles", "hybride", "ollama")
PAYMENT_WORDS = re.compile(r"\b(paiement|payer|payable|reglement|regler|reception|comptant|echeance)\b")
MODEL_DEFAULT = "qwen2.5:3b"
ESSENTIAL_FIELDS = ("numeroFacture", "dateFacture", "client", "fournisseur")
HEADER_FIELDS = ("numeroFacture", "dateFacture", "dateEcheance", "client", "fournisseur",
                 "totalHT", "totalTVA", "totalTTC", "conditionsPaiement")
_MODEL_KEYS = (("numero", "numeroFacture"), ("date", "dateFacture"), ("echeance", "dateEcheance"),
               ("client", "client"), ("fournisseur", "fournisseur"), ("total_ht", "totalHT"),
               ("total_tva", "totalTVA"), ("total_ttc", "totalTTC"), ("conditions_paiement", "conditionsPaiement"))

PROMPT = """Tu lis un devis, une facture ou un bon de commande rédigé en français.
Réponds uniquement par un objet JSON de cette forme :
{"numero": null, "date": null, "echeance": null, "conditions_paiement": null, "client": null, "fournisseur": null,
 "total_ht": null, "total_tva": null, "total_ttc": null,
 "lignes": [{"reference": null, "designation": null, "quantite": null, "prix_unitaire": null, "tva": null, "remise": null}]}
Règles :
- Recopie chaque valeur exactement comme elle est écrite dans le document.
- Si une valeur n'est pas écrite dans le document, mets null. N'invente rien, ne calcule rien, ne déduis rien.
- "fournisseur" = l'entreprise qui émet le document ; "client" = celle qui doit payer.
- "echeance" = date limite de paiement, seulement si une date est écrite.
- "conditions_paiement" = la phrase des conditions de paiement, seulement si elle est écrite.
- "quantite" et "prix_unitaire" : le nombre seul, sans unité ni devise. "tva" et "remise" : le taux en %, sans le signe %.
- Une entrée de "lignes" par article facturé.
Document :
---
"""


def extraction_mode() -> str:
    mode = (os.environ.get("NOVA_EXTRACTION") or "hybride").strip().lower()
    return mode if mode in MODES else "hybride"


def ollama_model() -> str:
    return os.environ.get("NOVA_OLLAMA_MODEL", MODEL_DEFAULT)


def _ollama_base(url: str | None = None) -> str:
    base = (url or os.environ.get("NOVA_OLLAMA_URL") or "http://127.0.0.1:11434").rstrip("/")
    return base[: -len("/api/generate")] if base.endswith("/api/generate") else base


_STATUS_CACHE: dict = {}


def ollama_status(timeout: float = 1.5, model: str | None = None, url: str | None = None) -> dict:
    """État du modèle local (mis en cache 30 s) : {disponible, modele, detail}."""
    base, model = _ollama_base(url), model or ollama_model()
    key, now = (base, model), time.monotonic()
    cached = _STATUS_CACHE.get(key)
    if cached and now - cached[0] < 30:
        return cached[1]
    try:
        with urllib.request.urlopen(base + "/api/tags", timeout=timeout) as r:
            names = {m.get("name") for m in json.loads(r.read()).get("models", [])}
        ok = model in names or f"{model}:latest" in names
        detail = "prêt" if ok else f"modèle {model} non installé (ollama pull {model})"
    except Exception:  # noqa: BLE001
        ok, detail = False, "Ollama injoignable"
    val = {"disponible": ok, "modele": model, "detail": detail}
    _STATUS_CACHE[key] = (now, val)
    return val


def ask_model(text: str, model: str | None = None, url: str | None = None, timeout: int = 240) -> dict:
    """Appelle le modèle local. Lève une exception si indisponible ou si la réponse n'est pas le JSON attendu."""
    body = json.dumps({"model": model or ollama_model(), "prompt": PROMPT + text, "format": "json",
                       "stream": False, "options": {"temperature": 0, "seed": 7}}).encode()
    req = urllib.request.Request(_ollama_base(url) + "/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(json.loads(r.read())["response"])
    if not isinstance(data, dict) or not isinstance(data.get("lignes"), list):
        raise ValueError("Réponse du modèle hors schéma")
    return data


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).casefold()
    return " ".join(re.sub(r"[^0-9a-z]+", " ", s).split())


_NUM_GROUPS = re.compile(r"\d+(?:[   .]\d{3})*(?:,\d+)?")


def numbers_in(text: str | None) -> set:
    """Tous les nombres lisibles dans un texte, y compris « 1 935 000 », « 1.935.000 », « 24 500,50 ».
    Les groupes collés (« 2 150 000 » = quantité 2 puis prix 150 000) donnent toutes les lectures possibles."""
    out: set = set()
    for m in _NUM_GROUPS.finditer(text or ""):
        tok, dec = (m.group(0).split(",", 1) + [""])[:2]
        groups = re.split(r"[   .]", tok)
        for s in range(len(groups)):
            for e in range(s, len(groups)):
                val = "".join(groups[s:e + 1])
                out.add(Decimal(val))
                if dec and e == len(groups) - 1:
                    out.add(Decimal(f"{val}.{dec}"))
    out.update(Decimal(m.group(0)) for m in re.finditer(r"\d+\.\d+", text or ""))
    return out


def dates_in(text: str | None) -> set:
    """Dates lisibles dans un texte, au format ISO (AAAA-MM-JJ)."""
    found = set()
    for m in re.finditer(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4})\b", text or ""):
        iso = parse_date(m.group(1))
        if iso:
            found.add(iso)
    for m in re.finditer(r"\b(\d{1,2})(?:er)?\s+([A-Za-zÀ-ÿ]+)\s+(\d{4})\b", text or ""):
        iso = parse_date(m.group(0))
        if iso:
            found.add(iso)
    return found


def _lines(pages: list[str]) -> list[tuple[str, int]]:
    return [(ln.strip(), p) for p, page in enumerate(pages, start=1) for ln in page.splitlines() if ln.strip()]


def _locate_text(value, lines) -> int | None:
    """Indice de la ligne qui contient la valeur (comparaison sans casse ni accents), sinon None."""
    needle = _norm(value)
    if not needle:
        return None
    for i, (ln, _p) in enumerate(lines):
        if needle in _norm(ln):
            return i
    words = set(needle.split())
    best, best_score = None, 0.0
    for i, (ln, _p) in enumerate(lines):
        w = set(_norm(ln).split())
        score = len(words & w) / len(words | w) if w else 0
        if score > best_score:
            best, best_score = i, score
    return best if best_score >= 0.6 else None


def _verified_raw(data: dict, pages: list[str], model: str) -> dict:
    """Transforme la proposition du modèle en extraction brute, en ne gardant que ce qui est écrit."""
    lines = _lines(pages)
    text = "\n".join(pages)
    raw: dict = {"items": [], "kind": "devis" if re.search(r"^\s*DEVIS\b", text, re.I | re.M) else "facture",
                 "extracteur": f"modèle local {model}", "ia_champs": [], "ia_rejets": {}, "unverified": []}
    for key, field in _MODEL_KEYS:
        val = data.get(key)
        if val in (None, "") or isinstance(val, (dict, list)):
            continue
        val = str(val).strip()
        if field in ("dateFacture", "dateEcheance"):
            iso = parse_date(val)
            idx = next((i for i, (ln, _p) in enumerate(lines) if iso and iso in dates_in(ln)), None)
            if idx is None:
                raw["ia_rejets"][field] = val
                continue
        elif field.startswith("total"):
            amount = to_decimal(val)
            idx = next((i for i, (ln, _p) in enumerate(lines) if amount is not None and amount in numbers_in(ln)), None)
            if idx is None:
                raw["ia_rejets"][field] = val
                continue
        elif field == "conditionsPaiement":
            # sert à calculer l'échéance : repris seulement s'il est écrit dans le document, s'il s'interprète comme
            # un délai de paiement et si sa ligne parle de paiement (sinon le modèle peut y mettre n'importe quelle ligne)
            idx = _locate_text(val, lines)
            if idx is None or parse_terms(val) is None or not PAYMENT_WORDS.search(_norm(lines[idx][0])):
                raw["ia_rejets"][field] = val
                continue
        else:
            idx = _locate_text(val, lines)
            if idx is None:
                raw["unverified"].append(field)
        raw[field] = _src(val, lines[idx][0] if idx is not None else None, lines[idx][1] if idx is not None else None)
        raw["ia_champs"].append(field)

    anchors = [_locate_text(ln.get("designation"), lines) if isinstance(ln, dict) else None for ln in data["lignes"]]
    tva_lines = " ".join(ln for ln, _p in lines if "tva" in ln.lower())
    for n, ln in enumerate(data["lignes"]):
        if not isinstance(ln, dict) or not any(ln.get(k) not in (None, "") for k in ("designation", "quantite", "prix_unitaire")):
            continue
        a = anchors[n]
        if a is not None:
            later = [x for x in anchors if x is not None and x > a]
            end = min([a + 6] + later)
            window = [lines[i][0] for i in range(a, min(end, len(lines)))]
        else:
            window = []
        window_text = " ".join(window)
        nums = numbers_in(window_text)
        item = {"reference": None, "designation": ln.get("designation") or None, "quantite": None,
                "prixUnitaire": None, "tva": None, "remise": None, "source": " · ".join(window) or None,
                "page": lines[a][1] if a is not None else None, "ia": True, "ia_rejets": {},
                "ia_designation_non_retrouvee": a is None}
        ref = str(ln.get("reference") or "").strip()
        if ref and _norm(ref) and _norm(ref) in _norm(window_text):
            item["reference"] = ref
        for key, field in (("quantite", "quantite"), ("prix_unitaire", "prixUnitaire"), ("remise", "remise")):
            v = ln.get(key)
            if v in (None, "") or (key == "remise" and to_decimal(str(v).replace("%", "")) == 0):
                continue  # « remise 0 » = pas de remise : rien à vérifier
            d = to_decimal(str(v).replace("%", ""))
            if d is not None and d in nums:
                item[field] = d
            else:
                item["ia_rejets"][field] = str(v)
        v = ln.get("tva")
        if v not in (None, ""):
            d = to_decimal(str(v).replace("%", ""))
            if d is not None and (d in nums or d in numbers_in(tva_lines)):
                item["tva"] = d
            else:
                item["ia_rejets"]["tva"] = str(v)
        raw["items"].append(item)
    fiscal = extract_invoice_fields(text)
    raw["fiscal"] = {"ifu": fiscal.get("ifu"), "codeMecef": fiscal.get("code_mecef")}
    return raw


def parse_with_ollama(pages: list[str], model: str | None = None, url: str | None = None, timeout: int = 240) -> dict:
    """Extraction par le modèle seul (comparaison). Repli automatique sur les règles si indisponible."""
    model = model or ollama_model()
    try:
        data = ask_model("\n".join(pages), model, url, timeout)
    except Exception:  # noqa: BLE001 — modèle absent ou réponse invalide : on reste sur les règles
        raw = parse_text(pages)
        raw["extracteur"] = "règles déterministes (repli : modèle local indisponible)"
        return raw
    return _verified_raw(data, pages, model)


def rules_incomplete(raw: dict) -> bool:
    return not raw.get("items") or any(f not in raw for f in ESSENTIAL_FIELDS)


def parse_hybrid(pages: list[str], model: str | None = None, url: str | None = None, timeout: int = 240) -> dict:
    """Règles d'abord ; le modèle local complète uniquement ce que les règles n'ont pas lu."""
    raw = parse_text(pages)
    if not rules_incomplete(raw):
        return raw
    model = model or ollama_model()
    status = ollama_status(model=model, url=url)
    if not status["disponible"]:
        raw["extracteur"] = f"règles déterministes (modèle local non utilisé : {status['detail']})"
        return raw
    try:
        data = ask_model("\n".join(pages), model, url, timeout)
    except Exception:  # noqa: BLE001
        raw["extracteur"] = "règles déterministes (repli : réponse du modèle local inexploitable)"
        return raw
    proposal = _verified_raw(data, pages, model)
    filled = []
    for field in HEADER_FIELDS:
        if field not in raw and field in proposal:
            raw[field] = proposal[field]
            filled.append(field)
        elif field not in raw and field in proposal["ia_rejets"]:
            raw.setdefault("ia_rejets", {})[field] = proposal["ia_rejets"][field]
    raw["ia_champs"] = [f for f in filled if f in proposal["ia_champs"]]
    raw["unverified"] = [f for f in filled if f in proposal["unverified"]]
    if not raw["items"] and proposal["items"]:
        raw["items"] = proposal["items"]
        filled.append("lignes")
    raw["extracteur"] = (f"règles + modèle local {model} ({', '.join(_LABELS.get(f, f) for f in filled)})"
                         if filled else f"règles déterministes (le modèle local {model} n'a rien trouvé de plus)")
    return raw


_LABELS = {"numeroFacture": "numéro", "dateFacture": "date", "dateEcheance": "échéance", "client": "client",
           "fournisseur": "fournisseur", "totalHT": "total HT", "totalTVA": "TVA", "totalTTC": "total TTC",
           "conditionsPaiement": "conditions de paiement", "lignes": "lignes"}


def parse_document(pages: list[str], mode: str | None = None) -> dict:
    mode = mode or extraction_mode()
    if mode == "regles":
        return parse_text(pages)
    if mode == "ollama":
        return parse_with_ollama(pages)
    return parse_hybrid(pages)


# ---------------------------------------------------------------------------
# 2. Contrôles et niveaux de confiance
# ---------------------------------------------------------------------------

MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}


def parse_date(value: str | None) -> str | None:
    """« 2026-11-20 », « 20/11/2026 », « 20-11-2026 », « 20.11.2026 » ou « 20 novembre 2026 » -> ISO."""
    if not value:
        return None
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.fullmatch(r"(?:le\s+)?(\d{1,2})(?:er)?\s+([A-Za-zÀ-ÿ]+)\s+(\d{4})", s, re.IGNORECASE)
    if m and _norm(m.group(2)) in MOIS:
        try:
            return date(int(m.group(3)), MOIS[_norm(m.group(2))], int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def _field(value, confidence="valide", message=None, source=None, page=None):
    f = {"value": value, "confidence": confidence}
    if message:
        f["message"] = message
    if source:
        f["source"] = source
    if page:
        f["page"] = page
    return f


def _fmt(d: Decimal) -> str:
    return f"{d:,.0f}".replace(",", " ")


def find_product(products: list[dict], reference: str | None, designation: str | None) -> dict | None:
    ref = (reference or "").strip().upper()
    des = (designation or "").strip().lower()
    for p in products:
        if ref and p["reference"].upper() == ref:
            return p
    for p in products:
        if des and p["designation"].strip().lower() == des:
            return p
    return None


def find_partner(partners: list[dict], nom: str | None, type_: str) -> dict | None:
    n = (nom or "").strip().lower()
    return next((p for p in partners if p["type"] == type_ and p["nom"].strip().lower() == n), None) if n else None


def check_price(price: Decimal, product: dict) -> tuple[str, str | None]:
    ref_price = Decimal(str(product["prixUnitaire"]))
    if price == ref_price:
        return "valide", None
    ecart = (abs(price - ref_price) / ref_price * 100) if ref_price else Decimal("100")
    msg = f"Prix catalogue : {_fmt(ref_price)} FCFA — écart de {ecart:.1f} %".replace(".", ",")
    return ("a_verifier" if ecart <= PRICE_TOLERANCE_PERCENT else "incoherent"), msg


def build_extraction(raw: dict, document_id: str, partners: list[dict], products: list[dict],
                     is_duplicate_number=lambda numero, fournisseur: None) -> dict:
    """Construit l'ExtractedDocument (format interface) avec confiance et messages."""
    def hdr(name):
        return raw.get(name) or {}

    unverified = set(raw.get("unverified", []))
    rejets = raw.get("ia_rejets", {})

    def base(name, value, missing_msg):
        h = hdr(name)
        if h.get("value") in (None, ""):
            if name in rejets:
                missing_msg += f" (le modèle local proposait « {rejets[name]} », absent du document : non repris)"
            return _field("" if name not in ("totalHT", "totalTVA", "totalTTC") else 0, "a_verifier", missing_msg)
        f = _field(value, "valide", None, h.get("source"), h.get("page"))
        if name in unverified:
            f.update(confidence="a_verifier", message="Proposé par le modèle local, non retrouvé tel quel dans le document")
        return f

    # -- en-tête -----------------------------------------------------------------
    numero = base("numeroFacture", hdr("numeroFacture").get("value"), "Numéro absent du document")
    fournisseur = base("fournisseur", hdr("fournisseur").get("value"), "Fournisseur absent du document")
    client = base("client", hdr("client").get("value"), "Client absent du document")

    raw_date = hdr("dateFacture").get("value")
    date_f = base("dateFacture", parse_date(raw_date) or raw_date, "Date absente du document")
    if raw_date and not parse_date(raw_date):
        date_f.update(value="", confidence="incoherent", message=f"Date illisible : « {raw_date} »")
    raw_ech = hdr("dateEcheance").get("value")
    echeance = base("dateEcheance", parse_date(raw_ech) or raw_ech, "Date d’échéance absente du document")
    if raw_ech and not parse_date(raw_ech):
        echeance.update(value="", confidence="incoherent", message=f"Date illisible : « {raw_ech} »")
    elif echeance["value"] and date_f["value"] and echeance["value"] < date_f["value"]:
        echeance.update(confidence="incoherent", message="Échéance antérieure à la date de facture")

    # -- conditions de paiement : échéance déduite de façon déterministe, jamais par le modèle ------------
    conditions = base("conditionsPaiement", hdr("conditionsPaiement").get("value"), "")
    if not conditions["value"]:
        conditions = _field("", "valide")  # absence normale : rien à signaler
    terms = parse_terms(conditions["value"])
    if conditions["value"] and terms is None:
        conditions.update(confidence="a_verifier", message="Conditions non interprétées : saisir l’échéance à la main")
    attendue = echeance_from_terms(date_f["value"] or None, terms)
    if attendue and not echeance["value"]:
        echeance.update(value=attendue, confidence="a_verifier", calculee=True,
                        message=f"Calculée depuis les conditions « {conditions['value']} » : à confirmer")
    elif attendue and echeance["value"] and echeance["confidence"] == "valide" and echeance["value"] != attendue:
        echeance.update(confidence="incoherent",
                        message=f"Incohérente avec les conditions « {conditions['value']} » (attendu {attendue})")

    if client["value"] and client["confidence"] == "valide" and not find_partner(partners, client["value"], "client"):
        client.update(confidence="a_verifier", message="Client absent du référentiel")
    if fournisseur["value"] and fournisseur["confidence"] == "valide" and not find_partner(partners, fournisseur["value"], "fournisseur"):
        fournisseur.update(confidence="a_verifier", message="Fournisseur absent du référentiel")
    if numero["value"] and fournisseur["value"]:
        dup = is_duplicate_number(numero["value"], fournisseur["value"])
        if dup:
            numero.update(confidence="incoherent", message=f"Doublon : ce numéro est déjà enregistré ({dup})")
    ia_champs = set(raw.get("ia_champs", []))
    for name, f in (("numeroFacture", numero), ("fournisseur", fournisseur), ("client", client),
                    ("dateFacture", date_f), ("dateEcheance", echeance), ("conditionsPaiement", conditions)):
        if name in ia_champs:
            mark_ia(f)

    # -- lignes ------------------------------------------------------------------
    items = []
    for i, it in enumerate(raw.get("items", []), start=1):
        src, page = it.get("source"), it.get("page")
        product = find_product(products, it.get("reference"), it.get("designation"))
        desig = _field(it.get("designation") or "", "valide", None, src, page)
        if not it.get("designation"):
            desig.update(confidence="a_verifier", message="Désignation absente")
        elif not product:
            desig.update(confidence="a_verifier", message=f"Produit absent du catalogue (réf. {it.get('reference') or '—'})")
        elif not product.get("actif", True):
            desig.update(confidence="a_verifier", message="Produit inactif dans le catalogue")

        q = it.get("quantite")
        qte = _field(as_number(q) if q is not None else 0, "valide", None, src, page)
        if q is None:
            qte.update(confidence="a_verifier", message="Quantité absente")
        elif q <= 0:
            qte.update(confidence="incoherent", message="Quantité nulle ou négative")

        p = it.get("prixUnitaire")
        prix = _field(as_number(p) if p is not None else 0, "valide", None, src, page)
        if p is None:
            prix.update(confidence="a_verifier", message="Prix unitaire absent")
        elif product:
            conf, msg = check_price(p, product)
            prix.update(confidence=conf, message=msg)

        t = it.get("tva")
        tva = _field(as_number(t) if t is not None else 0, "valide", None, src, page)
        if t is None:
            hint = f" — taux catalogue : {product['tva']} %" if product else ""
            tva.update(confidence="a_verifier", message="Taux de TVA absent" + hint)
        elif product and Decimal(str(product["tva"])) != t:
            tva.update(confidence="incoherent",
                       message=f"Taux catalogue : {product['tva']} % — le document indique {as_number(t)} %")
        elif not product and t not in STANDARD_VAT_RATES:
            tva.update(confidence="a_verifier",
                       message=f"Taux inhabituel (taux standard paramétré : {as_number(TVA_RATE_PERCENT)} %)")

        r = it.get("remise")
        rem = _field(as_number(r) if r is not None else 0, "valide", None, src if r is not None else None,
                     page if r is not None else None)
        if r is not None and (r < 0 or r >= 100):
            rem.update(confidence="incoherent", message="Remise invalide (attendu : de 0 à moins de 100 %)")
        elif r is not None and r > DISCOUNT_REVIEW_PERCENT:
            rem.update(confidence="a_verifier",
                       message=f"Remise inhabituelle (au-delà de {as_number(DISCOUNT_REVIEW_PERCENT)} %) : à justifier")
        if it.get("ia"):
            if it.get("ia_designation_non_retrouvee"):
                desig.update(confidence="a_verifier",
                             message="Proposé par le modèle local, non retrouvé tel quel dans le document")
            for name, f in (("quantite", qte), ("prixUnitaire", prix), ("tva", tva), ("remise", rem)):
                if name in it.get("ia_rejets", {}):
                    f["message"] = (f.get("message") or "Valeur absente") + \
                        f" (le modèle local proposait « {it['ia_rejets'][name]} », absent de la ligne : non repris)"
            for f in (desig, qte, prix, tva) + ((rem,) if r is not None else ()):
                mark_ia(f)
        items.append({"id": f"ex-it-{i}", "reference": (product or {}).get("reference") or it.get("reference"),
                      "designation": desig, "quantite": qte, "prixUnitaire": prix, "tva": tva, "remise": rem})

    extraction = {
        "id": f"ext-{uuid.uuid4().hex[:8]}", "documentId": document_id,
        "numeroFacture": numero, "dateFacture": date_f, "dateEcheance": echeance,
        "conditionsPaiement": conditions,
        "client": client, "fournisseur": fournisseur, "items": items,
        "kind": raw.get("kind") or "facture", "extracteur": raw.get("extracteur", "règles déterministes"),
        "fiscal": raw.get("fiscal", {}),
    }
    return apply_totals(extraction, raw)


def apply_totals(extraction: dict, raw: dict | None = None) -> dict:
    """(Re)calcule les totaux déterministes et compare aux totaux imprimés sur le document."""
    lines = [{"quantite": to_decimal(it["quantite"]["value"]) or 0,
              "prixUnitaire": to_decimal(it["prixUnitaire"]["value"]) or 0,
              "tva": to_decimal(it["tva"]["value"]) or 0,
              "remise": to_decimal((it.get("remise") or {}).get("value")) or 0} for it in extraction["items"]]
    calc = compute_totals(lines)
    extraction["totalHTCalcule"] = as_number(calc["totalHT"])
    extraction["totalTVACalcule"] = as_number(calc["totalTVA"])
    extraction["totalTTCCalcule"] = as_number(calc["totalTTC"])
    if raw is None:
        return extraction
    tolerance = Decimal(max(1, len(lines)))  # écarts d'arrondi ligne à ligne
    for key, name in (("totalHT", "totalHTOcr"), ("totalTVA", "totalTVAOcr"), ("totalTTC", "totalTTCOcr")):
        h = raw.get(key) or {}
        printed = to_decimal(h.get("value"))
        if printed is None:
            extraction[name] = _field(0, "a_verifier", "Total absent du document")
            continue
        f = _field(as_number(printed), "valide", None, h.get("source"), h.get("page"))
        diff = printed - calc[key]
        if abs(diff) > tolerance:
            f.update(confidence="incoherent", message=f"Écart de {_fmt(abs(diff))} FCFA avec le recalcul")
        if key in raw.get("ia_champs", []):
            mark_ia(f)
        extraction[name] = f
    return extraction


IA_MESSAGE = "Repéré par le modèle local dans le document — à confirmer"


def mark_ia(f: dict) -> None:
    """Seuil de revue humaine : toute valeur issue du modèle est « à vérifier », jamais « validée » d'office."""
    if f["value"] in ("", 0, None) and f["confidence"] != "valide":
        return  # valeur absente : déjà signalée
    if f["confidence"] == "valide":
        f.update(confidence="a_verifier", message=IA_MESSAGE)
    elif "modèle local" not in (f.get("message") or ""):
        f["message"] = (f.get("message") or "") + " · valeur repérée par le modèle local"


def count_issues(extraction: dict) -> int:
    fields = [extraction[k] for k in ("numeroFacture", "dateFacture", "dateEcheance", "client", "fournisseur",
                                       "totalHTOcr", "totalTVAOcr", "totalTTCOcr", "conditionsPaiement")
              if k in extraction]
    for it in extraction["items"]:
        fields += [it[k] for k in ("designation", "quantite", "prixUnitaire", "tva", "remise") if k in it]
    return sum(1 for f in fields if f["confidence"] != "valide")


def today_iso() -> str:
    return date.today().isoformat()

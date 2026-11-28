"""Contrôles métier déterministes d'une facture -> anomalies (format interface).

Sévérités :
- critique : bloque l'approbation ; ne disparaît que si la donnée est réellement corrigée ;
- majeure  : bloque tant qu'un humain ne l'a pas examinée (acceptée / rejetée / corrigée) ;
- mineure  : information, ne bloque pas.
"""
from dataclasses import dataclass
from decimal import Decimal

from .calculations import compute_totals, to_decimal
from .document_parser import (DISCOUNT_REVIEW_PERCENT, PRICE_TOLERANCE_PERCENT, _norm, echeance_from_terms,
                              find_partner, find_product, parse_terms)

CRITIQUE, MAJEURE, MINEURE = "critique", "majeure", "mineure"
BLOCKING_SEVERITIES = {CRITIQUE, MAJEURE}


@dataclass
class Finding:
    code: str
    type: str
    severite: str
    titre: str
    description: str
    champ: str | None = None
    valeur_detectee: str | None = None
    valeur_attendue: str | None = None

    @property
    def key(self) -> str:
        return f"{self.code}:{self.champ or ''}"


def _fmt(v) -> str:
    return f"{Decimal(str(v)):,.0f}".replace(",", " ") + " FCFA"


def analyze_invoice(inv: dict, partners: list[dict], products: list[dict], others: list[dict]) -> list[Finding]:
    """inv : facture au format interface + champs internes (refSource, sourceTotals, kind, fiscal)."""
    out: list[Finding] = []

    client = (inv.get("clientNom") or "").strip()
    if not client:
        out.append(Finding("CLIENT_MANQUANT", "information_manquante", CRITIQUE, "Client manquant",
                           "La facture n'indique aucun client.", "clientNom", "—", "Client du référentiel"))
    elif not find_partner([p for p in partners if p.get("actif", True)], client, "client"):
        out.append(Finding("CLIENT_INCONNU", "client_inconnu", MAJEURE, "Client absent du référentiel",
                           f"Le client « {client} » n'existe pas (ou est inactif) dans le référentiel.",
                           "clientNom", client, "Client actif du référentiel"))

    fournisseur = (inv.get("fournisseurNom") or "").strip()
    if not fournisseur:
        out.append(Finding("FOURNISSEUR_MANQUANT", "information_manquante", MAJEURE, "Fournisseur manquant",
                           "La facture n'indique aucun fournisseur / émetteur.", "fournisseurNom", "—", "Renseigné"))
    elif not find_partner([p for p in partners if p.get("actif", True)], fournisseur, "fournisseur"):
        out.append(Finding("FOURNISSEUR_INCONNU", "fournisseur_inconnu", MAJEURE, "Fournisseur non identifié",
                           f"Le fournisseur « {fournisseur} » n'existe pas (ou est inactif) dans le référentiel.",
                           "fournisseurNom", fournisseur, "Fournisseur actif du référentiel"))

    if not inv.get("dateFacture"):
        out.append(Finding("DATE_MANQUANTE", "information_manquante", CRITIQUE, "Date de facture absente",
                           "Une facture doit être datée.", "dateFacture", "—", "Date obligatoire"))
    if not inv.get("dateEcheance"):
        out.append(Finding("ECHEANCE_MANQUANTE", "information_manquante", MAJEURE, "Date d’échéance absente",
                           "Aucune date d’échéance : la relance des impayés sera impossible.",
                           "dateEcheance", "—", "Date obligatoire"))
    elif inv.get("dateFacture") and inv["dateEcheance"] < inv["dateFacture"]:
        out.append(Finding("ECHEANCE_INVALIDE", "date_invalide", MAJEURE, "Échéance antérieure à la date de facture",
                           f"Échéance {inv['dateEcheance']} avant la date de facture {inv['dateFacture']}.",
                           "dateEcheance", inv["dateEcheance"], f"≥ {inv['dateFacture']}"))
    else:
        conditions = (inv.get("conditionsPaiement") or "").strip()
        attendue = echeance_from_terms(inv.get("dateFacture"), parse_terms(conditions))
        if attendue and attendue != inv["dateEcheance"]:
            out.append(Finding("ECHEANCE_CONDITIONS", "date_invalide", MAJEURE,
                               "Échéance incohérente avec les conditions de paiement",
                               f"Conditions « {conditions} » : échéance attendue le {attendue}, "
                               f"la facture indique le {inv['dateEcheance']}.",
                               "dateEcheance", inv["dateEcheance"], attendue))

    items = inv.get("items") or []
    if not items:
        out.append(Finding("AUCUNE_LIGNE", "information_manquante", CRITIQUE, "Aucune ligne d'article",
                           "La facture ne contient aucune ligne.", "items", "0 ligne", "≥ 1 ligne"))
    for i, it in enumerate(items):
        label = it.get("designation") or f"ligne {i + 1}"
        q, p, t = to_decimal(it.get("quantite")), to_decimal(it.get("prixUnitaire")), to_decimal(it.get("tva"))
        if not (it.get("designation") or "").strip():
            out.append(Finding("DESIGNATION_MANQUANTE", "information_manquante", CRITIQUE, "Désignation manquante",
                               f"La ligne {i + 1} n'a pas de désignation.", f"items[{i}].designation", "—", "Renseignée"))
        if q is None or q <= 0:
            out.append(Finding("QUANTITE_INVALIDE", "information_manquante", CRITIQUE, "Quantité manquante ou nulle",
                               f"« {label} » : quantité absente ou ≤ 0.", f"items[{i}].quantite", str(q), "> 0"))
        if p is None or p <= 0:
            out.append(Finding("PRIX_INVALIDE", "information_manquante", CRITIQUE, "Prix unitaire manquant ou nul",
                               f"« {label} » : prix unitaire absent ou ≤ 0.", f"items[{i}].prixUnitaire", str(p), "> 0"))
        product = find_product(products, it.get("reference"), it.get("designation"))
        if it.get("designation") and not product:
            out.append(Finding("PRODUIT_INCONNU", "produit_inconnu", MINEURE, "Produit absent du catalogue",
                               f"« {label} » ne figure pas au catalogue : le prix saisi doit être confirmé.",
                               f"items[{i}].designation", label, "Référence catalogue"))
        if product and p is not None and p > 0:
            ref_p = Decimal(str(product["prixUnitaire"]))
            ecart = abs(p - ref_p) / ref_p * 100 if ref_p else Decimal("100")
            if ecart > PRICE_TOLERANCE_PERCENT:
                ecart_s = f"{ecart:.1f}".replace(".", ",")
                out.append(Finding("PRIX_HORS_TOLERANCE", "montant_inhabituel", MAJEURE, "Prix hors tolérance catalogue",
                                   f"« {label} » : {_fmt(p)} contre {_fmt(ref_p)} au catalogue "
                                   f"(écart {ecart_s} %, tolérance {PRICE_TOLERANCE_PERCENT} %).",
                                   f"items[{i}].prixUnitaire", _fmt(p), f"{_fmt(ref_p)} ± {PRICE_TOLERANCE_PERCENT} %"))
        if product and t is not None and Decimal(str(product["tva"])) != t:
            out.append(Finding("TVA_DIFFERENTE", "calcul", MAJEURE, "Taux de TVA différent du catalogue",
                               f"« {label} » : TVA {t} % au lieu de {product['tva']} % au catalogue.",
                               f"items[{i}].tva", f"{t} %", f"{product['tva']} %"))
        r = to_decimal(it.get("remise")) or Decimal("0")
        if r < 0 or r >= 100:
            out.append(Finding("REMISE_INVALIDE", "calcul", CRITIQUE, "Remise invalide",
                               f"« {label} » : remise de {r} % (attendu : de 0 à moins de 100 %).",
                               f"items[{i}].remise", f"{r} %", "0 à 99 %"))
        elif r > DISCOUNT_REVIEW_PERCENT and (it.get("quantite") or 0) > 0:
            out.append(Finding("REMISE_INHABITUELLE", "montant_inhabituel", MAJEURE, "Remise inhabituelle",
                               f"« {label} » : remise de {r} %, au-delà du seuil de revue ({DISCOUNT_REVIEW_PERCENT} %). "
                               "Une remise élevée doit être justifiée.", f"items[{i}].remise", f"{r} %",
                               f"≤ {DISCOUNT_REVIEW_PERCENT} %"))

    # Pièce de livraison : quantités commandées (facture) / livrées (bon de livraison), incohérence entre pièces
    bl = inv.get("livraison") or {}
    if bl.get("lignes") and inv.get("typeDocument") != "avoir":
        ref_bl = bl.get("numero") or "bon de livraison"
        used = set()

        def match(it):
            for j, ln in enumerate(bl["lignes"]):
                if j not in used and it.get("reference") and (ln.get("reference") or "").upper() == it["reference"].upper():
                    return j
            for j, ln in enumerate(bl["lignes"]):
                if j not in used and _norm(ln.get("designation")) and _norm(ln.get("designation")) == _norm(it.get("designation")):
                    return j
            return None

        for i, it in enumerate(items):
            label = it.get("designation") or f"ligne {i + 1}"
            j = match(it)
            if j is None:
                out.append(Finding("ARTICLE_NON_LIVRE", "livraison", MAJEURE, "Article facturé absent du bon de livraison",
                                   f"« {label} » est facturé mais ne figure pas sur le {ref_bl}.",
                                   f"items[{i}].quantite", f"facturé {it.get('quantite')}", "livré"))
                continue
            used.add(j)
            livree = to_decimal(bl["lignes"][j].get("quantiteLivree"))
            facturee = to_decimal(it.get("quantite"))
            if livree is None or facturee is None or livree != facturee:
                out.append(Finding("QUANTITE_LIVREE_DIFFERENTE", "livraison", MAJEURE,
                                   "Quantité facturée différente de la quantité livrée",
                                   f"« {label} » : {facturee} facturé(s), {livree if livree is not None else '?'} livré(s) "
                                   f"selon le {ref_bl}. Corriger la quantité facturée ou justifier l'écart.",
                                   f"items[{i}].quantite", f"facturé {facturee} / livré {livree}",
                                   f"{livree} (livré)"))
        for j, ln in enumerate(bl["lignes"]):
            if j not in used and (to_decimal(ln.get("quantiteLivree")) or 0) > 0:
                out.append(Finding("ARTICLE_LIVRE_NON_FACTURE", "livraison", MINEURE, "Article livré non facturé",
                                   f"« {ln.get('designation') or ln.get('reference')} » figure sur le {ref_bl} "
                                   "mais pas sur la facture.", f"livraison[{j}]", str(ln.get("quantiteLivree")), "facturé"))
        if bl.get("clientNom") and client and _norm(bl["clientNom"]) != _norm(client):
            out.append(Finding("PIECES_INCOHERENTES", "livraison", MAJEURE, "Pièces incohérentes (client)",
                               f"Le {ref_bl} concerne « {bl['clientNom']} », la facture « {client} ».",
                               "clientNom", bl["clientNom"], client))

    # Totaux imprimés sur le document source vs recalcul des lignes actuelles
    src = inv.get("sourceTotals") or {}
    if src.get("totalTTC") is not None and items:
        try:
            calc = compute_totals(items)
            printed = Decimal(str(src["totalTTC"]))
            if abs(printed - calc["totalTTC"]) > max(1, len(items)):
                out.append(Finding("TOTAL_SOURCE_INCOHERENT", "calcul", MAJEURE, "Total TTC du document incohérent",
                                   f"Le document source indique {_fmt(printed)} ; la somme HT + TVA des lignes donne "
                                   f"{_fmt(calc['totalTTC'])}. Les montants facturés sont ceux du recalcul.",
                                   "totalTTC", _fmt(printed), _fmt(calc["totalTTC"])))
        except Exception:  # noqa: BLE001 — lignes invalides déjà signalées ci-dessus
            pass

    # Doublon : même numéro source chez le même fournisseur, sur une autre facture non rejetée
    ref_source = (inv.get("refSource") or "").strip()
    if ref_source:
        for o in others:
            if (o["id"] != inv.get("id") and o.get("statut") != "rejetee"
                    and (o.get("refSource") or "").strip().lower() == ref_source.lower()
                    and (o.get("fournisseurNom") or "").strip().lower() == fournisseur.lower()):
                out.append(Finding("DOUBLON", "doublon", CRITIQUE, "Facture potentiellement dupliquée",
                                   f"Le numéro source « {ref_source} » de {fournisseur} est déjà enregistré "
                                   f"(facture {o['numero']}).", "numeroFacture", ref_source, "Numéro unique"))
                break

    # Contrôle fiscal (synthèse Gemini, obligation à confirmer) : code MECeF sur facture fournisseur
    if inv.get("kind") == "facture" and inv.get("documentId") and not (inv.get("fiscal") or {}).get("codeMecef"):
        out.append(Finding("MECEF_ABSENT", "information_manquante", MINEURE, "Code MECeF/DGI non détecté",
                           "Aucun code MECeF/DGI lisible sur la pièce source (exigence à confirmer pour ce cas).",
                           "codeMecef", "—", "Code MECeF/DGI"))
    return out


def blocking(findings_or_rows) -> list:
    """Anomalies non traitées qui bloquent l'approbation."""
    res = []
    for a in findings_or_rows:
        sev = a.severite if isinstance(a, Finding) else a["severite"]
        statut = "nouvelle" if isinstance(a, Finding) else a["statut"]
        if sev in BLOCKING_SEVERITIES and statut == "nouvelle":
            res.append(a)
    return res

"""Contrôle fiscal déterministe (Decimal) inspiré de la synthèse Gemini.

HYPOTHÈSES À CONFIRMER avec le Code Général des Impôts (non vérifiées ici) :
- taux TVA standard 18 % ; AIB : taux paramétrable (il dépend du cas) ;
- présence du code MECeF/DGI exigée sur une pièce normalisée.
Ces valeurs sont des paramètres, pas une affirmation juridique.
"""
from dataclasses import dataclass
from decimal import Decimal

from .calculations import money, to_decimal

TVA_RATE_PERCENT = Decimal("18")
TOLERANCE = Decimal("10")  # FCFA, tolérance d'arrondi


@dataclass
class FiscalIssue:
    code: str
    message: str


def validate_benin_document(fields: dict, tva_rate=TVA_RATE_PERCENT, tolerance=TOLERANCE) -> dict:
    ht, tva, ttc = (to_decimal(fields.get(k)) for k in ("montant_ht", "tva_18", "montant_ttc"))
    aib = to_decimal(fields.get("aib")) or Decimal("0")
    an: list[FiscalIssue] = []
    checks = {"mecef_present": bool(fields.get("code_mecef")), "tva_coherente": False, "ttc_coherent": False}

    if not checks["mecef_present"]:
        an.append(FiscalIssue("MECEF_ABSENT", "Code MECeF/DGI non détecté sur la pièce."))

    if ht is None or tva is None:
        an.append(FiscalIssue("HT_TVA_MANQUANT", "Montant HT ou TVA manquant."))
    else:
        expected = money(ht * Decimal(tva_rate) / 100)
        if abs(tva - expected) <= tolerance:
            checks["tva_coherente"] = True
        elif tva == 0:
            an.append(FiscalIssue("TVA_ZERO", "TVA à 0 : vérifier une éventuelle exonération légale."))
        else:
            an.append(FiscalIssue("TVA_ECART", f"TVA {tva} ≠ attendu {expected} ({tva_rate} % de {ht})."))

    if None in (ht, tva, ttc):
        an.append(FiscalIssue("TTC_INCOMPLET", "Rapprochement TTC impossible (données incomplètes)."))
    else:
        with_aib, without_aib = money(ht + tva + aib), money(ht + tva)
        if min(abs(ttc - with_aib), abs(ttc - without_aib)) <= tolerance:
            checks["ttc_coherent"] = True
        else:
            an.append(FiscalIssue("TTC_INCOHERENT", f"TTC {ttc} ≠ calculé {with_aib}."))

    return {"statut": "CONFORME" if all(checks.values()) else "A_VERIFIER", "checks": checks, "anomalies": an}

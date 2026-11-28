"""Extraction par regex de pièces fiscales (facture fournisseur) : IFU, MECeF, montants.
Toute valeur absente reste None. Les montants sont conservés en str (convertis en Decimal ensuite).
"""
import re

AMT = r"([\d  .,]+)"


def _amount(raw):
    if raw is None:
        return None
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", "."))
    return cleaned or None


def _find(pattern, text, group=1):
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(group).strip() if m else None


def extract_invoice_fields(text: str) -> dict:
    first = next((ln.strip() for ln in text.splitlines() if len(ln.strip()) > 3), None)
    aib = _amount(_find(r"AIB(?:\s*\(?\d+(?:[.,]\d+)?\s*%\)?)?\s*[:\-]?\s*" + AMT, text))
    return {
        "fournisseur": first,
        "ifu": _find(r"(?:IFU|N°\s*IFU)\s*[:\-]?\s*(\d{13})", text),
        "numero_facture": _find(r"(?:Facture\s*(?:N°|No|#)|N°\s*Facture)\s*[:\-]?\s*([A-Z0-9\-/]+)", text),
        "date_facture": _find(r"\b(\d{2}[/\-]\d{2}[/\-]\d{4}|\d{4}-\d{2}-\d{2})\b", text),
        "code_mecef": _find(r"(?:Code\s*MECeF(?:/DGI)?|MECeF)\s*[:\-]?\s*([A-Z0-9\-]{8,32})", text),
        "montant_ht": _amount(_find(r"(?:Total\s*(?:Net\s*)?HT|Montant\s*HT)\s*[:\-]?\s*" + AMT, text)),
        "tva_18": _amount(_find(r"TVA\s*(?:\(?18\s*%\)?)?\s*[:\-]?\s*" + AMT, text)),
        "aib": aib or "0",
        "montant_ttc": _amount(_find(r"(?:Total\s*TTC(?:\s*Pay[ée])?|Net\s*[àa]\s*payer)\s*[:\-]?\s*" + AMT, text)),
    }

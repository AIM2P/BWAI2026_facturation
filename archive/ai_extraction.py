"""Extraction structurée du texte d'un devis.

Deux modes :
- parseur déterministe (par défaut) : limité au format de devis de démonstration ;
  déclaré honnêtement comme tel. Toute valeur absente reste None.
- Ollama local (optionnel, extract_with_ollama) : JSON strict, repli sur le parseur.
Chaque champ conserve source_excerpt + page. Le LLM ne calcule jamais de montant.
"""
import json
import re
import urllib.request

LABELS = {
    "quote_number": r"^DEVIS\s+(\S+)",
    "customer_name": r"^Client\s*:\s*(.+)$",
    "quote_date": r"^Date\s*:\s*(.+)$",
    "currency": r"^Devise\s*:\s*(.+)$",
    "payment_terms": r"^Conditions\s*:\s*(.+)$",
    "declared_subtotal": r"^Sous-total\s*:\s*(.+)$",
    "declared_total": r"^Total\s*:\s*(.+)$",
}
LINE_RE = re.compile(r"^(ART-\S+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)(?:\s*\|\s*(.*))?$")


def _clean(v):
    v = (v or "").strip()
    return v or None


def parse_quote_text(pages: list[str]) -> dict:
    quote: dict = {"items": [], "sources": {}}
    for page_no, text in enumerate(pages, start=1):
        for raw in text.splitlines():
            line = raw.strip()
            for field, pattern in LABELS.items():
                m = re.match(pattern, line, re.IGNORECASE)
                if m and field not in quote:
                    quote[field] = _clean(m.group(1))
                    quote["sources"][field] = {"excerpt": line, "page": page_no}
            m = LINE_RE.match(line)
            if m:
                sku, desc, qty, price, disc, delivered = m.groups()
                quote["items"].append({
                    "sku": sku, "description": _clean(desc),
                    "quantity": _clean(qty), "unit_price": _clean(price),
                    "discount_percent": _clean(disc) or "0",
                    "delivered_quantity": _clean(delivered),
                    "source_excerpt": line, "page": page_no,
                })
    for f in LABELS:
        quote.setdefault(f, None)
    quote["document_id"] = quote.get("quote_number")
    quote["tax_rate_percent_demo_only"] = "0"
    return quote


def extract_with_ollama(pages: list[str], prompt: str, model: str = "qwen2.5:1.5b-instruct",
                        url: str = "http://localhost:11434/api/generate", timeout: int = 60) -> dict:
    """Appel local facultatif. Repli sur le parseur déterministe si indisponible ou invalide."""
    text = "\n".join(pages)
    body = json.dumps({"model": model, "prompt": f"{prompt}\n\n---\n{text}",
                       "format": "json", "stream": False}).encode()
    try:
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(json.loads(r.read())["response"])
        if not isinstance(data.get("items"), list):
            raise ValueError("JSON invalide")
        data.setdefault("sources", {})
        data["extractor"] = "ollama"
        return data
    except Exception:  # noqa: BLE001
        q = parse_quote_text(pages)
        q["extractor"] = "deterministic_fallback"
        return q

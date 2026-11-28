"""Relances graduées d'impayés. Niveaux inspirés de la synthèse Gemini :
N1 courtois J+1..14, N2 ferme J+15..29, N3 dernier avis J+30+.
Montants en Decimal ; rédaction par gabarits (repli) ou Ollama ; VALIDATION HUMAINE obligatoire.
"""
import json
import urllib.request
from datetime import date, datetime
from decimal import Decimal


def overdue_days(due_date: str, today: date | None = None) -> int:
    return ((today or date.today()) - datetime.strptime(due_date, "%Y-%m-%d").date()).days


def classify(days: int) -> dict:
    if days <= 0:
        return {"niveau": 0, "ton": "Aucun retard"}
    if days <= 14:
        return {"niveau": 1, "ton": "Courtois"}
    if days <= 29:
        return {"niveau": 2, "ton": "Ferme"}
    return {"niveau": 3, "ton": "Dernier avis"}


def template(client: str, number: str, amount: Decimal, days: int, level: int) -> str:
    a = f"{amount:,.0f}".replace(",", " ")
    if level == 1:
        return (f"Objet : Rappel — facture {number}\n\nBonjour {client},\n\nSauf erreur de notre part, la facture "
                f"{number} de {a} FCFA TTC est échue depuis {days} jour(s). Merci de régulariser ou de nous "
                f"transmettre la preuve de paiement.\n\nCordialement,\nService Comptabilité")
    if level == 2:
        return (f"Objet : Seconde relance — facture {number}\n\nBonjour {client},\n\nMalgré notre rappel, la facture "
                f"{number} ({a} FCFA TTC) reste impayée ({days} jours de retard). Merci de régulariser sous "
                f"5 jours ouvrés.\n\nCordialement,\nDirection Financière")
    return (f"Objet : Dernier avis avant recouvrement — facture {number}\n\nMadame, Monsieur ({client}),\n\n"
            f"La facture {number} de {a} FCFA TTC accuse {days} jours de retard. Sans règlement sous 48 h, "
            f"le dossier pourra être transmis au contentieux.\n\nLa Direction")


def draft_reminder(client, number, amount: Decimal, days: int, use_ollama=False,
                   model="qwen2.5:1.5b", url="http://localhost:11434/api/chat") -> dict:
    lv = classify(days)
    if lv["niveau"] == 0:
        return {**lv, "brouillon": "Facture non échue : aucune relance.", "source": "none"}
    if use_ollama:
        prompt = (f"Rédige un e-mail de relance en français, poli et concis. Client: {client}. Facture: {number}. "
                  f"Montant: {amount:,.0f} FCFA TTC. Retard: {days} jours. Ton: {lv['ton']}. "
                  f"N'invente aucun autre chiffre. Objet + corps uniquement.")
        body = json.dumps({"model": model, "stream": False, "options": {"temperature": 0.2},
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        try:
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                txt = json.loads(r.read())["message"]["content"].strip()
            # garde-fou : le montant exact doit figurer dans le texte, sinon on retombe sur le gabarit
            if txt and f"{amount:,.0f}".replace(",", " ") in txt.replace(" ", " ").replace("\xa0", " "):
                return {**lv, "brouillon": txt, "source": "ollama"}
        except Exception:  # noqa: BLE001
            pass
    return {**lv, "brouillon": template(client, number, amount, days, lv["niveau"]), "source": "template"}

"""Garde-fou de l'IA ciblée : le modèle propose, le code vérifie que chaque valeur est écrite dans le document.

Le modèle est remplacé par une réponse simulée : ces tests ne dépendent ni d'Ollama ni du réseau.
"""
from decimal import Decimal

import pytest

from src import document_parser as dp

PRODUCTS = [{"reference": "SRV-CONSEIL", "designation": "Prestation de conseil (jour)", "prixUnitaire": 150000,
             "tva": 18, "actif": True}]
PARTNERS = [{"type": "client", "nom": "Cabinet Dossou & Associés"},
            {"type": "fournisseur", "nom": "TECHNO-SERVE Informatique"}]

HORS_FORMAT = ["FACTURE N° HF-2026-12\nFournisseur : TECHNO-SERVE Informatique\n"
               "Facturé à : Cabinet Dossou & Associés\nCotonou, le 23 novembre 2026\n"
               "Désignation ; Qté ; PU HT ; TVA\nPrestation de conseil (jour) ; 2 ; 150 000 FCFA ; 18 %\n"
               "Total HT : 300 000 FCFA\nTVA : 54 000 FCFA\nTotal TTC : 354 000 FCFA"]


def fake_model(answer):
    def _ask(text, model=None, url=None, timeout=240):
        return answer
    return _ask


@pytest.fixture
def model_ready(monkeypatch):
    monkeypatch.setattr(dp, "ollama_status", lambda **kw: {"disponible": True, "modele": "faux", "detail": "prêt"})


def test_numbers_and_french_dates():
    assert {Decimal(2), Decimal(150000), Decimal(2150000)} <= dp.numbers_in("conseil 2 150 000 18")
    assert Decimal(1935000) in dp.numbers_in("1.935.000 F CFA")
    assert dp.parse_date("3 décembre 2026") == "2026-12-03"
    assert dp.parse_date("1er janvier 2027") == "2027-01-01"
    assert "2026-11-23" in dp.dates_in("Cotonou, le 23 novembre 2026")


def test_hybrid_does_not_call_model_when_rules_are_complete(monkeypatch, model_ready):
    def boom(*a, **k):
        raise AssertionError("le modèle ne doit pas être appelé")
    monkeypatch.setattr(dp, "ask_model", boom)
    pages = ["FACTURE N° X-1\nFournisseur : TECHNO-SERVE Informatique\nClient : Cabinet Dossou & Associés\n"
             "Date : 2026-11-20\nSRV-CONSEIL | Prestation de conseil (jour) | 2 | 150 000 | 18"]
    raw = dp.parse_hybrid(pages)
    assert raw["extracteur"] == "règles déterministes" and len(raw["items"]) == 1


def test_hybrid_fills_only_missing_fields_and_flags_them(monkeypatch, model_ready):
    monkeypatch.setattr(dp, "ask_model", fake_model({
        "numero": "AUTRE-999", "date": "23 novembre 2026", "client": "Cabinet Dossou & Associés",
        "fournisseur": "TECHNO-SERVE Informatique",
        "lignes": [{"reference": None, "designation": "Prestation de conseil (jour)", "quantite": "2",
                    "prix_unitaire": "150 000", "tva": "18"}]}))
    raw = dp.parse_hybrid(HORS_FORMAT)
    assert raw["numeroFacture"]["value"] == "HF-2026-12"  # lu par les règles : le modèle ne l'écrase pas
    assert raw["dateFacture"]["value"] == "23 novembre 2026" and "dateFacture" in raw["ia_champs"]
    ext = dp.build_extraction(raw, "doc-1", PARTNERS, PRODUCTS)
    it = ext["items"][0]
    assert (it["quantite"]["value"], it["prixUnitaire"]["value"], it["tva"]["value"]) == (2, 150000, 18)
    assert all(it[k]["confidence"] == "a_verifier" for k in ("designation", "quantite", "prixUnitaire", "tva"))
    assert ext["dateFacture"]["value"] == "2026-11-23" and ext["dateFacture"]["confidence"] == "a_verifier"
    assert ext["numeroFacture"]["confidence"] == "valide"  # champ des règles inchangé
    assert ext["totalTTCCalcule"] == 354000


def test_invented_values_are_rejected_not_copied(monkeypatch, model_ready):
    monkeypatch.setattr(dp, "ask_model", fake_model({
        "date": "2026-11-23", "echeance": "2026-12-23",  # échéance absente du document
        "lignes": [{"designation": "Prestation de conseil (jour)", "quantite": "7",  # 7 n'est pas écrit
                    "prix_unitaire": "150000", "tva": "18"}]}))
    raw = dp.parse_hybrid(HORS_FORMAT)
    assert "dateEcheance" not in raw and raw["ia_rejets"]["dateEcheance"] == "2026-12-23"
    ext = dp.build_extraction(raw, "doc-1", PARTNERS, PRODUCTS)
    q = ext["items"][0]["quantite"]
    assert q["value"] == 0 and q["confidence"] == "a_verifier" and "non repris" in q["message"]
    assert ext["dateEcheance"]["value"] == "" and "non repris" in ext["dateEcheance"]["message"]


def test_invented_payment_terms_rejected(monkeypatch, model_ready):
    # défaut observé sur le jeu de test : le modèle recopiait des conditions absentes du document
    monkeypatch.setattr(dp, "ask_model", fake_model({
        "conditions_paiement": "30 jours fin de mois",
        "lignes": [{"designation": "Prestation de conseil (jour)", "quantite": "2", "prix_unitaire": "150000"}]}))
    raw = dp.parse_hybrid(HORS_FORMAT)
    assert "conditionsPaiement" not in raw and raw["ia_rejets"]["conditionsPaiement"] == "30 jours fin de mois"
    ext = dp.build_extraction(raw, "doc-1", PARTNERS, PRODUCTS)
    assert ext["conditionsPaiement"]["value"] == "" and not ext["dateEcheance"].get("calculee")


@pytest.mark.parametrize("proposition", ["Désignation ; Qté ; PU HT ; TVA", "Prestation de conseil (jour) ; 2 ; 150 000 FCFA ; 18 %"])
def test_document_line_that_is_not_a_payment_term_rejected(monkeypatch, model_ready, proposition):
    # autre défaut observé : une ligne quelconque du document proposée comme « conditions de paiement »
    monkeypatch.setattr(dp, "ask_model", fake_model({"conditions_paiement": proposition, "lignes": []}))
    raw = dp.parse_hybrid(HORS_FORMAT)
    assert "conditionsPaiement" not in raw


def test_written_payment_term_from_model_kept(monkeypatch, model_ready):
    pages = [HORS_FORMAT[0] + "\nTVA 18 % en sus. Paiement à 30 jours fin de mois."]
    monkeypatch.setattr(dp, "ask_model", fake_model({"conditions_paiement": "30 jours fin de mois", "lignes": []}))
    raw = dp.parse_hybrid(pages)
    assert raw["conditionsPaiement"]["value"] == "30 jours fin de mois" and "conditionsPaiement" in raw["ia_champs"]


def test_model_unavailable_keeps_rules(monkeypatch):
    monkeypatch.setattr(dp, "ollama_status", lambda **kw: {"disponible": False, "modele": "x", "detail": "Ollama injoignable"})
    raw = dp.parse_hybrid(HORS_FORMAT)
    assert raw["items"] == [] and "modèle local non utilisé" in raw["extracteur"]

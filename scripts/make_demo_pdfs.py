"""Génère les documents source fictifs de la démo dans data/demo_pdfs/.

Usage : python -m scripts.make_demo_pdfs
"""
from pathlib import Path

from src.pdf_generator import make_delivery_pdf, make_source_pdf

OUT = Path(__file__).resolve().parent.parent / "data" / "demo_pdfs"

DEMO_DOCS = {
    # 1. Parcours nominal : tout est cohérent avec le référentiel -> aucune anomalie bloquante.
    #    Conditions « 30 jours » cohérentes avec l'échéance imprimée.
    "1_facture_technoserve_valide.pdf": {
        "kind": "facture", "numero": "TS-2026-0477", "fournisseur": "TECHNO-SERVE Informatique",
        "ifu": "3202600123456", "client": "Ministère des Finances Publics", "date": "2026-11-20",
        "echeance": "2026-12-20", "conditions": "30 jours", "mecef": "BJ-MECEF-9921A",
        "lines": [("MAT-PC-PRO", 'Ordinateur portable professionnel 15"', 3, 645000, 18),
                  ("SRV-MAINT-ANN", "Contrat de maintenance annuel", 1, 1200000, 18)],
    },
    # 2. Anomalies : prix hors tolérance, TVA différente du catalogue, total imprimé faux (+4 300 FCFA),
    #    échéance absente, pas de code MECeF. Remise de 5 % sur le papier (recalculée avant TVA).
    "2_facture_globaloffice_anomalies.pdf": {
        "kind": "facture", "numero": "GO-8821", "fournisseur": "GLOBAL OFFICE Équipements",
        "client": "Pharmacie du Centre", "date": "21/11/2026",
        "lines": [("MAT-MOB-BUREAU", "Bureau direction + fauteuil ergonomique", 4, 510000, 18, None),
                  ("FRN-PAPIER-A4", "Ramette papier A4 80g (carton de 10)", 12, 24500, 9, 5)],
        "totals": {"ht": 2319300, "tva": 392337, "ttc": 2715937},
    },
    # 3. Devis (cas 2 du TDR) : client inconnu, article hors catalogue, quantité manquante
    "3_devis_client_inconnu.pdf": {
        "kind": "devis", "numero": "DEV-2026-031", "fournisseur": "PAPETERIE UNION",
        "client": "Boutique Nouvelle Vision", "date": "2026-11-22", "echeance": "2026-12-22",
        "lines": [("FRN-TONER-BLK", "Toner noir haute capacité", 5, 62000, 18),
                  ("FRN-CLASSEUR", "Classeurs à levier (lot de 20)", None, 18000, 18)],
    },
}

# Pièce de livraison du document 2 : 3 bureaux livrés sur 4 commandés (test T09 du plan de tests)
DELIVERY_DOCS = {
    "2b_bon_livraison_globaloffice.pdf": {
        "numero": "BL-GO-8821", "fournisseur": "GLOBAL OFFICE Équipements", "client": "Pharmacie du Centre",
        "date": "21/11/2026", "commande": "GO-8821", "reserves": "1 bureau manquant, livraison du solde à confirmer",
        "lines": [("MAT-MOB-BUREAU", "Bureau direction + fauteuil ergonomique", 4, 3),
                  ("FRN-PAPIER-A4", "Ramette papier A4 80g (carton de 10)", 12, 12)],
    },
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, spec in DEMO_DOCS.items():
        (OUT / name).write_bytes(make_source_pdf(spec))
        print("écrit", OUT / name)
    for name, spec in DELIVERY_DOCS.items():
        (OUT / name).write_bytes(make_delivery_pdf(spec))
        print("écrit", OUT / name)


if __name__ == "__main__":
    main()

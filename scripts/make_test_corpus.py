"""Corpus d'évaluation de l'IA, en deux jeux séparés (fiche IA du TDR : « données et séparation des jeux »).

- dev  : documents utilisés pendant la mise au point des règles, du prompt et du garde-fou
         (les 3 PDF de démo + le document hors format du rapport).
- test : 9 documents rédigés avant toute exécution du modèle sur eux, dans des mises en forme que les
         règles ne visent pas (tableau en colonnes, montants à points, message WhatsApp transcrit,
         en-tête sur deux colonnes, libellés différents, colonnes alignées par espaces, remise et
         conditions de paiement). Le prompt et le garde-fou ne sont pas modifiés en fonction des
         résultats sur ce jeu (le 9e document et les champs remise / conditions ont été ajoutés avec
         ces fonctions, avant leur première exécution).

Vérité terrain (data/corpus_ia/<jeu>/verite.json) : ce qui est écrit sur le document.
Une valeur non écrite vaut null (ex. échéance absente, quantité manquante) : l'extraire serait une invention.
Un taux de TVA écrit une seule fois pour tout le document s'applique à chaque ligne.

Usage : python -m scripts.make_test_corpus
"""
import io
import json
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from scripts.evaluate import HORS_FORMAT, hors_format_pdf
from scripts.make_demo_pdfs import DEMO_DOCS
from src.pdf_generator import make_source_pdf

OUT = Path(__file__).resolve().parent.parent / "data" / "corpus_ia"


def draw(rows: list) -> bytes:
    """rows : chaîne (ligne à x=50), liste de (x, texte) sur une même ligne, ou ("B", texte) en gras."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for row in rows:
        if isinstance(row, tuple) and row[0] == "B":
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y, row[1])
        elif isinstance(row, list):
            c.setFont("Helvetica", 10)
            for x, txt in row:
                c.drawString(x, y, txt)
        else:
            c.setFont("Helvetica", 10)
            c.drawString(50, y, row)
        y -= 18
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, "Document fictif — corpus d'évaluation NOVA FACTURE (BWAI 2026)")
    c.save()
    return buf.getvalue()


def truth(numero, date, echeance, client, fournisseur, lignes, conditions=None):
    """lignes : (désignation, qté, PU, TVA[, remise %]). conditions : texte des conditions de paiement écrites."""
    return {"numero": numero, "date": date, "echeance": echeance, "client": client, "fournisseur": fournisseur,
            "conditions": conditions,
            "lignes": [{"designation": ln[0], "quantite": ln[1], "prix_unitaire": ln[2], "tva": ln[3],
                        "remise": (ln[4] if len(ln) > 4 and ln[4] else None)} for ln in lignes]}


TEST_DOCS = {
    "t1_facture_tableau.pdf": (draw([
        ("B", "FACTURE"), "N° : TS-2026-0512", "Cotonou, le 3 décembre 2026",
        "Fournisseur : TECHNO-SERVE Informatique", "Client : KORA INDUSTRIE SARL", "Échéance : 2 janvier 2027", "",
        [(50, "Réf."), (130, "Désignation"), (370, "Qté"), (410, "Prix unitaire HT"), (510, "TVA")],
        [(50, "MAT-IMPR-LASER"), (130, "Imprimante laser multifonction"), (370, "2"), (410, "385 000"), (510, "18 %")],
        [(50, "SRV-FORM-JOUR"), (130, "Session de formation (jour)"), (370, "3"), (410, "200 000"), (510, "18 %")], "",
        "Total HT : 1 370 000", "TVA 18 % : 246 600", "Total TTC : 1 616 600"]),
        truth("TS-2026-0512", "2026-12-03", "2027-01-02", "KORA INDUSTRIE SARL", "TECHNO-SERVE Informatique",
              [("Imprimante laser multifonction", 2, 385000, 18), ("Session de formation (jour)", 3, 200000, 18)])),

    "t2_devis_montants_a_points.pdf": (draw([
        ("B", "DEVIS N° DV-2026-114"), "Émetteur : GLOBAL OFFICE Équipements", "Destinataire : Pharmacie du Centre",
        "Date d'émission : 05/12/2026", "Offre valable jusqu'au 04/01/2027", "",
        "3 x Bureau direction + fauteuil ergonomique à 425.000 F CFA = 1.275.000 F CFA",
        "10 x Ramette papier A4 80g (carton de 10) à 24.500 F CFA = 245.000 F CFA", "",
        "TVA applicable : 18 %", "Montant HT : 1.520.000 F CFA", "TVA : 273.600 F CFA", "Net à payer : 1.793.600 F CFA"]),
        truth("DV-2026-114", "2026-12-05", None, "Pharmacie du Centre", "GLOBAL OFFICE Équipements",
              [("Bureau direction + fauteuil ergonomique", 3, 425000, 18),
               ("Ramette papier A4 80g (carton de 10)", 10, 24500, 18)])),

    "t3_commande_whatsapp.pdf": (draw([
        ("B", "Message WhatsApp reçu — transcription"), "Bonjour PAPETERIE UNION,",
        "ici la Pharmacie du Centre. Voici notre bon de commande BC-2026-0098 du 28/11/2026.",
        "Merci de nous livrer :",
        "- 10 cartons de Ramette papier A4 80g (carton de 10) à 24 500 F le carton",
        "- 4 Toner noir haute capacité à 62 000 F pièce",
        "TVA 18 % en sus. Paiement à 30 jours fin de mois.", "Cordialement, la gérante"]),
        truth("BC-2026-0098", "2026-11-28", None, "Pharmacie du Centre", "PAPETERIE UNION",
              [("Ramette papier A4 80g (carton de 10)", 10, 24500, 18), ("Toner noir haute capacité", 4, 62000, 18)],
              conditions="30 jours fin de mois")),

    "t4_facture_deux_colonnes.pdf": (draw([
        [(50, "ÉMETTEUR"), (320, "DESTINATAIRE")],
        [(50, "ÉNERGIE PRO Services"), (320, "Ministère des Finances Publics")],
        [(50, "Fidjrossè, Cotonou"), (320, "Quartier Ganhi, Cotonou")], "",
        ("B", "Facture n° EP-2026-0077"), "Date de facture : 30/11/2026", "Date d'échéance : 15/12/2026", "",
        "Libellé ; Quantité ; Prix unitaire ; TVA", "Abonnement électricité — mensuel ; 3 ; 340 000 ; 9 %", "",
        "Total HT : 1 020 000", "TVA : 91 800", "Total TTC : 1 111 800"]),
        truth("EP-2026-0077", "2026-11-30", "2026-12-15", "Ministère des Finances Publics", "ÉNERGIE PRO Services",
              [("Abonnement électricité — mensuel", 3, 340000, 9)])),

    "t5_facture_quantite_manquante.pdf": (draw([
        ("B", "FACTURE N° SL-2026-0331"), "Fournisseur : SOTRANS LOGistique", "Client : KORA INDUSTRIE SARL",
        "Date : 2026-11-26", "Échéance : 2026-12-11", "", "Prestations :",
        "Transport de marchandises (forfait) — prix unitaire 75 000 — TVA 18 %",
        "Prestation de conseil (jour) — 2 jours — prix unitaire 150 000 — TVA 18 %", "",
        "Montants : à établir après confirmation des quantités"]),
        truth("SL-2026-0331", "2026-11-26", "2026-12-11", "KORA INDUSTRIE SARL", "SOTRANS LOGistique",
              [("Transport de marchandises (forfait)", None, 75000, 18), ("Prestation de conseil (jour)", 2, 150000, 18)])),

    "t6_facture_libelles_differents.pdf": (draw([
        ("B", "FACTURE"), "Réf. facture : GO-2026-9034", "Établie le : 1er décembre 2026",
        "À régler avant le : 31 décembre 2026", "Doit : Cabinet Dossou & Associés",
        "Prestataire : GLOBAL OFFICE Équipements", "",
        "Imprimante laser multifonction .......... 1 unité x 385 000 = 385 000 (TVA 18 %)",
        "Toner noir haute capacité .......... 6 unités x 62 000 = 372 000 (TVA 18 %)", "",
        "Total TTC : 893 260"]),
        truth("GO-2026-9034", "2026-12-01", "2026-12-31", "Cabinet Dossou & Associés", "GLOBAL OFFICE Équipements",
              [("Imprimante laser multifonction", 1, 385000, 18), ("Toner noir haute capacité", 6, 62000, 18)])),

    "t7_devis_colonnes_espaces.pdf": (draw([
        ("B", "DEVIS DEV-BTP-2026-07"), "BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi",
        "À l'attention de : Coopérative Les Palmiers", "Date : 02/12/2026", "",
        "Désignation                              Qté        PU HT        TVA",
        "Étude géotechnique de parcelle            1        850 000        18",
        "Plan d'exécution béton armé               2        420 000        18", "",
        "Total HT : 1 690 000"]),
        truth("DEV-BTP-2026-07", "2026-12-02", None, "Coopérative Les Palmiers", "BTP CONSEIL Ingénierie",
              [("Étude géotechnique de parcelle", 1, 850000, 18), ("Plan d'exécution béton armé", 2, 420000, 18)])),

    "t8_facture_format_cible.pdf": (make_source_pdf({
        "kind": "facture", "numero": "PU-2026-0450", "fournisseur": "PAPETERIE UNION",
        "client": "Cabinet Dossou & Associés", "date": "2026-12-04", "echeance": "2027-01-03",
        "lines": [("FRN-PAPIER-A4", "Ramette papier A4 80g (carton de 10)", 20, 24500, 18),
                  ("FRN-TONER-BLK", "Toner noir haute capacité", 8, 62000, 18),
                  ("FRN-CLASSEUR", "Classeurs à levier (lot de 20)", 5, 18000, 18)]}),
        truth("PU-2026-0450", "2026-12-04", "2027-01-03", "Cabinet Dossou & Associés", "PAPETERIE UNION",
              [("Ramette papier A4 80g (carton de 10)", 20, 24500, 18), ("Toner noir haute capacité", 8, 62000, 18),
               ("Classeurs à levier (lot de 20)", 5, 18000, 18)])),

    # Ajouté avec les remises et les conditions de paiement (rédigé avant toute exécution du modèle sur lui)
    "t9_facture_remise_conditions.pdf": (draw([
        ("B", "FACTURE N° EP-2026-0102"), "Émetteur : ÉNERGIE PRO Services", "Facturé à : KORA INDUSTRIE SARL",
        "Date de facture : 02/12/2026", "Conditions de règlement : 45 jours fin de mois", "",
        "Désignation ; Qté ; Prix unitaire HT ; Remise ; TVA",
        "Abonnement électricité — mensuel ; 2 ; 340 000 ; 10 % ; 9 %",
        "Session de formation (jour) ; 1 ; 200 000 ; — ; 18 %", "",
        "Total HT : 812 000", "TVA : 91 080", "Total TTC : 903 080"]),
        truth("EP-2026-0102", "2026-12-02", None, "KORA INDUSTRIE SARL", "ÉNERGIE PRO Services",
              [("Abonnement électricité — mensuel", 2, 340000, 9, 10), ("Session de formation (jour)", 1, 200000, 18)],
              conditions="45 jours fin de mois")),
}


def _iso(d):
    if d and "/" in d:
        j, m, a = d.split("/")
        return f"{a}-{m}-{j}"
    return d


def dev_docs() -> dict:
    docs = {}
    for name, spec in DEMO_DOCS.items():
        docs[name] = (make_source_pdf(spec), truth(spec["numero"], _iso(spec.get("date")), _iso(spec.get("echeance")),
                                                   spec.get("client"), spec.get("fournisseur"),
                                                   [tuple(ln[1:]) for ln in spec["lines"]], spec.get("conditions")))
    s = HORS_FORMAT
    docs["4_hors_format.pdf"] = (hors_format_pdf(), truth(s["numero"], s["date"], s["echeance"], s["client"],
                                                           s["fournisseur"], [tuple(ln[1:]) for ln in s["lines"]]))
    return docs


def corpus() -> dict:
    return {"dev": dev_docs(), "test": TEST_DOCS}


def main():
    for jeu, docs in corpus().items():
        d = OUT / jeu
        d.mkdir(parents=True, exist_ok=True)
        for name, (data, _t) in docs.items():
            (d / name).write_bytes(data)
        (d / "verite.json").write_text(json.dumps({n: t for n, (_d, t) in docs.items()}, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
        print(f"{jeu} : {len(docs)} documents -> {d}")


if __name__ == "__main__":
    main()

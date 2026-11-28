"""Évaluation reproductible sur le corpus de démonstration (résultats du rapport).

Usage : python -m scripts.evaluate      -> écrit docs/RESULTATS_EVALUATION.md et docs/resultats_evaluation.json

Mesure séparément :
1. l'extraction (champ par champ, contre la vérité terrain = contenu imprimé du document) ;
2. les contrôles métier (anomalies attendues annotées à la main, décision de blocage) ;
3. le temps machine (import + extraction + création de la facture), hors temps humain.
Limite assumée : les documents 1 à 3 sont générés dans le format ciblé par l'extracteur ; le
document 4 est volontairement hors format pour mesurer le comportement en dehors de ce format.
"""
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path

from scripts.make_demo_pdfs import DELIVERY_DOCS, DEMO_DOCS
from src.invoice_service import InvoiceService, ServiceError
from src.pdf_generator import make_delivery_pdf, make_source_pdf

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))

# Document hors format : séparateurs « ; », libellés et montants différents (non vu par l'extracteur)
HORS_FORMAT = {
    "kind": "facture", "numero": "HF-2026-12", "fournisseur": "TECHNO-SERVE Informatique",
    "client": "Cabinet Dossou & Associés", "date": "2026-11-23", "echeance": "2026-12-23", "mecef": "BJ-MECEF-7781Z",
    "lines": [("SRV-CONSEIL", "Prestation de conseil (jour)", 2, 150000, 18)],
}

# Anomalies attendues (annotation manuelle) et décision attendue
ATTENDU = {
    "1_facture_technoserve_valide.pdf": {"anomalies": set(), "bloque": False},
    # + bon de livraison rattaché : 3 bureaux livrés sur 4 facturés (T09)
    "2_facture_globaloffice_anomalies.pdf": {
        "anomalies": {"PRIX_HORS_TOLERANCE", "TVA_DIFFERENTE", "TOTAL_SOURCE_INCOHERENT", "ECHEANCE_MANQUANTE",
                      "MECEF_ABSENT", "QUANTITE_LIVREE_DIFFERENTE"}, "bloque": True},
    "3_devis_client_inconnu.pdf": {"anomalies": {"CLIENT_INCONNU", "PRODUIT_INCONNU", "QUANTITE_INVALIDE"},
                                   "bloque": True},
    "4_hors_format.pdf": {"anomalies": {"AUCUNE_LIGNE"}, "bloque": True},
}


def hors_format_pdf() -> bytes:
    """Même contenu, autre mise en forme : « ; » au lieu de « | », montants suffixés « FCFA »."""
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for txt in ["FACTURE N° HF-2026-12", "Fournisseur : TECHNO-SERVE Informatique", "Facturé à : Cabinet Dossou & Associés",
                "Date : 2026-11-23", "Échéance : 2026-12-23", "Désignation ; Qté ; PU HT ; TVA",
                "Prestation de conseil (jour) ; 2 ; 150 000 FCFA ; 18 %", "Total HT : 300 000 FCFA",
                "TVA : 54 000 FCFA", "Total TTC : 354 000 FCFA", "Code MECeF/DGI : BJ-MECEF-7781Z"]:
        c.drawString(50, y, txt)
        y -= 17
    c.save()
    return buf.getvalue()


def verite(spec: dict) -> dict:
    """Valeurs attendues après extraction (None = absente du document)."""
    def iso(d):
        if d and "/" in d:
            j, m, a = d.split("/")
            return f"{a}-{m}-{j}"
        return d
    v = {"numeroFacture": spec["numero"], "dateFacture": iso(spec.get("date")), "dateEcheance": iso(spec.get("echeance")),
         "client": spec.get("client"), "fournisseur": spec.get("fournisseur")}
    for i, ln in enumerate(spec["lines"]):
        _ref, des, q, pu, tva = ln[:5]
        v.update({f"l{i}.designation": des, f"l{i}.quantite": q, f"l{i}.prixUnitaire": pu, f"l{i}.tva": tva})
        if len(ln) > 5 and ln[5]:
            v[f"l{i}.remise"] = ln[5]
    return v


def extrait(ext: dict) -> dict:
    v = {k: ext[k] for k in ("numeroFacture", "dateFacture", "dateEcheance", "client", "fournisseur")}
    for i, it in enumerate(ext["items"]):
        for k in ("designation", "quantite", "prixUnitaire", "tva", "remise"):
            v[f"l{i}.{k}"] = it[k]
    return v


def comparer(attendu: dict, obtenu: dict) -> list[dict]:
    lignes = []
    for champ, val in attendu.items():
        f = obtenu.get(champ)
        if val is None:  # absente : correcte si laissée vide ET signalée (rien d'inventé)
            ok = f is not None and f["value"] in ("", 0, None) and f["confidence"] != "valide"
        else:
            ok = f is not None and str(f["value"]) == str(val)
        lignes.append({"champ": champ, "attendu": val, "obtenu": None if f is None else f["value"],
                       "confiance": None if f is None else f["confidence"], "correct": ok})
    return lignes


def main(repetitions: int = 15):
    docs = {name: (make_source_pdf(spec), spec) for name, spec in DEMO_DOCS.items()}
    docs["4_hors_format.pdf"] = (hors_format_pdf(), HORS_FORMAT)
    resultats, temps = [], {n: [] for n in docs}

    with tempfile.TemporaryDirectory() as tmp:
        svc = InvoiceService(str(Path(tmp) / "eval.db"), str(Path(tmp) / "up"), use_llm=False)
        svc.seed(SEED)
        for name, (data, spec) in docs.items():
            doc, _ = svc.import_document(name, data, "évaluation")
            inv = svc.create_invoice_from_document(doc["id"], None, "évaluation")
            if name.startswith("2_"):  # pièce de livraison rattachée à la facture 2
                bl_name, bl_spec = next(iter(DELIVERY_DOCS.items()))
                svc.attach_delivery(inv["id"], bl_name, make_delivery_pdf(bl_spec), "évaluation")
            champs = comparer(verite(spec), extrait(doc["extraction"]))
            detectees = {a["code"] for a in svc.list_anomalies() if a["invoiceId"] == inv["id"]}
            try:
                svc.approve(inv["id"], "évaluation")
                bloque = False
            except ServiceError:
                bloque = True
            att = ATTENDU[name]
            resultats.append({
                "document": name, "champs": champs, "champs_corrects": sum(c["correct"] for c in champs),
                "champs_evalues": len(champs), "anomalies_attendues": sorted(att["anomalies"]),
                "anomalies_detectees": sorted(detectees), "vrais_positifs": len(att["anomalies"] & detectees),
                "faux_positifs": sorted(detectees - att["anomalies"]), "manquees": sorted(att["anomalies"] - detectees),
                "blocage_attendu": att["bloque"], "blocage_obtenu": bloque,
                "champs_a_verifier": sum(1 for c in champs if c["confiance"] != "valide"),
            })
        svc.close()

    # Temps machine : nouvelle base à chaque répétition pour mesurer un premier import (pas le cache doublon)
    for _ in range(repetitions):
        with tempfile.TemporaryDirectory() as tmp:
            svc = InvoiceService(str(Path(tmp) / "t.db"), str(Path(tmp) / "up"), use_llm=False)
            svc.seed(SEED)
            for name, (data, _spec) in docs.items():
                t0 = time.perf_counter()
                doc, _ = svc.import_document(name, data, "évaluation")
                svc.create_invoice_from_document(doc["id"], None, "évaluation")
                temps[name].append((time.perf_counter() - t0) * 1000)
            svc.close()

    corrects = sum(r["champs_corrects"] for r in resultats[:3])
    evalues = sum(r["champs_evalues"] for r in resultats[:3])
    vp = sum(r["vrais_positifs"] for r in resultats)
    fp = sum(len(r["faux_positifs"]) for r in resultats)
    fn = sum(len(r["manquees"]) for r in resultats)
    synthese = {
        "machine": f"{platform.processor() or platform.machine()} — {platform.system()} {platform.release()}, Python {platform.python_version()}",
        "repetitions_temps": repetitions,
        "extraction_format_cible": {"corrects": corrects, "evalues": evalues},
        "extraction_hors_format": {"corrects": resultats[3]["champs_corrects"], "evalues": resultats[3]["champs_evalues"]},
        "anomalies": {"vrais_positifs": vp, "faux_positifs": fp, "manquees": fn,
                      "precision": round(vp / (vp + fp), 3) if vp + fp else None,
                      "rappel": round(vp / (vp + fn), 3) if vp + fn else None},
        "blocages": {"corrects": sum(r["blocage_attendu"] == r["blocage_obtenu"] for r in resultats),
                     "documents": len(resultats)},
        "temps_ms_mediane": {n: round(statistics.median(v), 1) for n, v in temps.items()},
        "temps_ms_max": {n: round(max(v), 1) for n, v in temps.items()},
    }
    out = {"synthese": synthese, "documents": resultats}
    (ROOT / "docs" / "resultats_evaluation.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    ecrire_markdown(out)
    print(json.dumps(synthese, ensure_ascii=False, indent=2))


def ecrire_markdown(out: dict):
    s = out["synthese"]
    md = ["# Résultats d'évaluation (générés par `python -m scripts.evaluate`)", "",
          f"Machine : {s['machine']}. Temps : médiane sur {s['repetitions_temps']} répétitions.", "",
          "| Document | Champs corrects | Champs signalés « à vérifier » | Anomalies attendues | Détectées en plus | Manquées | Blocage attendu / obtenu | Temps médian |",
          "|---|---|---|---|---|---|---|---|"]
    for r in out["documents"]:
        md.append(f"| {r['document']} | {r['champs_corrects']}/{r['champs_evalues']} | {r['champs_a_verifier']} | "
                  f"{', '.join(r['anomalies_attendues']) or '—'} | {', '.join(r['faux_positifs']) or '—'} | "
                  f"{', '.join(r['manquees']) or '—'} | {'oui' if r['blocage_attendu'] else 'non'} / "
                  f"{'oui' if r['blocage_obtenu'] else 'non'} | {s['temps_ms_mediane'][r['document']]} ms |")
    md += ["", "## Détail des champs", ""]
    for r in out["documents"]:
        md.append(f"**{r['document']}**")
        md.append("")
        md.append("| Champ | Attendu | Obtenu | Confiance | Correct |")
        md.append("|---|---|---|---|---|")
        for c in r["champs"]:
            md.append(f"| {c['champ']} | {c['attendu']} | {c['obtenu']} | {c['confiance']} | {'oui' if c['correct'] else 'NON'} |")
        md.append("")
    (ROOT / "docs" / "RESULTATS_EVALUATION.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()

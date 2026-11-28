"""Évaluation de l'apport de l'IA (modèle local), présentée à part des résultats métier (TDR § 6).

Usage : python -m scripts.evaluate_ia        (Ollama et le modèle requis ; ~30 s par document sur CPU)
        python -m scripts.evaluate_ia --rejouer docs/resultats_ia_execution1.json
            rejoue les réponses du modèle enregistrées (sans Ollama) : mêmes réponses, garde-fou et notation
            recalculés par le code actuel — résultats exactement reproductibles.
Écrit docs/RESULTATS_IA.md et docs/resultats_ia.json (ou le fichier donné après --sortie)

Trois configurations sur les mêmes documents (jeux dev et test de scripts/make_test_corpus.py) :
  regles  : règles déterministes seules ;
  modele  : modèle seul — proposition brute, puis après garde-fou (valeurs non écrites écartées) ;
  hybride : configuration de l'application — règles, puis modèle pour ce qui manque, sous garde-fou.
Le modèle est appelé une fois par document (température 0) ; la même réponse sert aux deux
configurations qui l'utilisent.

Catégories par champ (vérité = ce qui est écrit sur le document) :
  correct    : valeur écrite et retrouvée, ou valeur non écrite laissée vide ;
  manquant   : valeur écrite mais laissée vide (l'humain la saisit) ;
  faux       : valeur écrite mais extraite différemment ;
  inventé    : valeur non écrite mais remplie ;
  silencieux : faux ou inventé ET présenté « validé » (aucun signal pour l'humain) — l'erreur à éviter.
"""
import json
import platform
import statistics
import time
from decimal import Decimal
from pathlib import Path

from scripts.make_test_corpus import corpus
from src import document_parser as dp
from src.calculations import to_decimal
from src.pdf_extraction import extract_pages

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
HEADER = (("numero", "numeroFacture"), ("date", "dateFacture"), ("echeance", "dateEcheance"),
          ("conditions", "conditionsPaiement"), ("client", "client"), ("fournisseur", "fournisseur"))
LINE_KEYS = (("designation", "designation"), ("quantite", "quantite"), ("prix_unitaire", "prixUnitaire"), ("tva", "tva"),
             ("remise", "remise"))
DATES = {"date", "echeance"}
NUMBERS = {"quantite", "prix_unitaire", "tva", "remise"}
MODEL_KEY = {"conditions": "conditions_paiement"}


# -- normalisation des sorties -------------------------------------------------------------------
def from_extraction(ext: dict) -> dict:
    """Valeurs présentées à l'humain (après contrôles) + niveau de confiance.
    Une échéance CALCULÉE depuis les conditions de paiement n'est pas une extraction : elle compte comme vide."""
    def val(key, f):
        if f.get("calculee") or f["value"] in ("", None) or (f["value"] == 0 and (f["confidence"] != "valide" or key == "remise")):
            return None
        return f["value"]
    out = {k: (val(k, ext[f]), ext[f]["confidence"]) for k, f in HEADER}
    out["lignes"] = [{k: (val(k, it[f]), it[f]["confidence"]) for k, f in LINE_KEYS} for it in ext["items"]]
    return out


def from_proposal(data: dict) -> dict:
    """Proposition brute du modèle, avant garde-fou (aucun niveau de confiance)."""
    def clean(k, v):
        if v in (None, "") or isinstance(v, (dict, list)):
            return None
        if k in DATES:
            return dp.parse_date(str(v)) or str(v)
        if k in NUMBERS:
            d = to_decimal(str(v).replace("%", ""))
            if k == "remise" and d == 0:
                return None  # « remise 0 » = pas de remise
            return d if d is not None else str(v)
        return str(v)
    out = {k: (clean(k, data.get(MODEL_KEY.get(k, k))), None) for k, _f in HEADER}
    out["lignes"] = [{k: (clean(k, ln.get(k)), None) for k, _f in LINE_KEYS}
                     for ln in data.get("lignes", []) if isinstance(ln, dict)]
    return out


def same(key, a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if key == "conditions":  # même règle d'échéance (N jours, fin de mois) = même condition
        return dp.parse_terms(str(a)) is not None and dp.parse_terms(str(a)) == dp.parse_terms(str(b))
    if key in NUMBERS:
        try:
            return Decimal(str(a)) == Decimal(str(b))
        except Exception:  # noqa: BLE001
            return False
    if key in DATES:
        return str(a) == str(b)
    return dp._norm(a) == dp._norm(b)


def _jaccard(a, b) -> float:
    x, y = set(dp._norm(a).split()), set(dp._norm(b).split())
    return len(x & y) / len(x | y) if x | y else 0


def score(truth: dict, got: dict) -> dict:
    cats = {"correct": 0, "manquant": 0, "faux": 0, "invente": 0, "silencieux": 0, "a_verifier": 0, "evalues": 0}
    erreurs = []

    def judge(champ, key, attendu, obtenu):
        value, conf = obtenu
        cats["evalues"] += 1
        if conf is not None and conf != "valide":
            cats["a_verifier"] += 1
        if attendu is None:
            cat = "correct" if value is None else "invente"
        elif value is None:
            cat = "manquant"
        else:
            cat = "correct" if same(key, attendu, value) else "faux"
        cats[cat] += 1
        if cat in ("faux", "invente"):
            silent = conf == "valide"
            cats["silencieux"] += silent
            erreurs.append({"champ": champ, "attendu": None if attendu is None else str(attendu),
                            "obtenu": str(value), "categorie": cat, "signale": not silent if conf is not None else None})
        elif cat == "manquant":
            erreurs.append({"champ": champ, "attendu": str(attendu), "obtenu": None, "categorie": cat, "signale": True})

    for k, _f in HEADER:
        judge(k, k, truth[k], got[k])
    used = set()
    for i, tl in enumerate(truth["lignes"]):
        best, best_s = None, 0.5
        for j, gl in enumerate(got["lignes"]):
            s = _jaccard(tl["designation"], gl["designation"][0] or "")
            if j not in used and s >= best_s:
                best, best_s = j, s
        if best is not None:
            used.add(best)
        gl = got["lignes"][best] if best is not None else {k: (None, None) for k, _f in LINE_KEYS}
        for k, _f in LINE_KEYS:
            judge(f"ligne{i + 1}.{k}", k, tl[k], gl[k])
    extra = [gl for j, gl in enumerate(got["lignes"]) if j not in used and any(v[0] is not None for v in gl.values())]
    for gl in extra:
        erreurs.append({"champ": "ligne en trop", "attendu": None, "obtenu": str(gl["designation"][0]),
                        "categorie": "invente", "signale": gl["designation"][1] != "valide" if gl["designation"][1] else None})
    cats["lignes_en_trop"] = len(extra)
    return {"categories": cats, "erreurs": erreurs}


# -- exécution -----------------------------------------------------------------------------------
def run(replay: dict | None = None):
    if replay:
        model = replay["modele"]
        stored = {(jeu, d["document"]): d for jeu, docs in replay["documents"].items() for d in docs}
    else:
        status = dp.ollama_status(timeout=3)
        if not status["disponible"]:
            raise SystemExit(f"Modèle local indisponible : {status['detail']}")
        model = status["modele"]
    partners, products = SEED["partners"], SEED["products"]
    results = {}
    for jeu, docs in corpus().items():
        results[jeu] = []
        for name, (data, truth) in docs.items():
            pages = extract_pages(data)
            text = "\n".join(pages)
            if replay:
                old = stored[(jeu, name)]
                answer, ok, model_s = old["reponse_modele"], old["reponse_valide"], old["secondes_modele"]
            else:
                t0 = time.perf_counter()
                try:
                    answer = dp.ask_model(text, model)
                    ok = True
                except Exception as exc:  # noqa: BLE001 — réponse inexploitable : comptée comme échec du modèle
                    answer, ok = {"lignes": [], "_erreur": str(exc)}, False
                model_s = time.perf_counter() - t0

            rules_raw = dp.parse_text(pages)
            ext_rules = dp.build_extraction(rules_raw, "eval", partners, products)
            ext_model = dp.build_extraction(dp._verified_raw(answer, pages, model), "eval", partners, products)
            orig_ask, orig_status = dp.ask_model, dp.ollama_status
            dp.ask_model = lambda *a, **k: answer  # même réponse, pas de second appel
            dp.ollama_status = lambda **k: {"disponible": True, "modele": model, "detail": "prêt"}
            try:
                raw_h = dp.parse_hybrid(pages, model)
            finally:
                dp.ask_model, dp.ollama_status = orig_ask, orig_status
            ext_h = dp.build_extraction(raw_h, "eval", partners, products)
            called = dp.rules_incomplete(rules_raw)
            results[jeu].append({
                "document": name, "modele_appele_en_hybride": called, "reponse_valide": ok,
                "secondes_modele": round(model_s, 1), "secondes_hybride": round(model_s, 1) if called else 0.0,
                "extracteur_hybride": raw_h["extracteur"],
                "regles": score(truth, from_extraction(ext_rules)),
                "modele_brut": score(truth, from_proposal(answer)),
                "modele_garde_fou": score(truth, from_extraction(ext_model)),
                "hybride": score(truth, from_extraction(ext_h)),
                "reponse_modele": answer,
            })
            print(f"[{jeu}] {name} : modèle {model_s:.1f} s, hybride -> {raw_h['extracteur']}")
    return model, results


CONFIGS = (("regles", "Règles seules"), ("modele_brut", "Modèle seul, proposition brute"),
           ("modele_garde_fou", "Modèle seul + garde-fou"), ("hybride", "Hybride (application)"))


def totals(docs: list, cfg: str) -> dict:
    keys = ("correct", "manquant", "faux", "invente", "silencieux", "a_verifier", "evalues", "lignes_en_trop")
    return {k: sum(d[cfg]["categories"][k] for d in docs) for k in keys}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--rejouer", help="fichier resultats_ia*.json dont les réponses du modèle sont rejouées")
    ap.add_argument("--sortie", default="RESULTATS_IA", help="nom de base des fichiers écrits dans docs/")
    args = ap.parse_args()
    replay = json.loads(Path(args.rejouer).read_text(encoding="utf-8")) if args.rejouer else None
    model, results = run(replay)
    synth = {}
    for jeu, docs in results.items():
        synth[jeu] = {cfg: totals(docs, cfg) for cfg, _l in CONFIGS}
        synth[jeu]["documents"] = len(docs)
        synth[jeu]["secondes_modele_mediane"] = round(statistics.median(d["secondes_modele"] for d in docs), 1)
        synth[jeu]["secondes_modele_max"] = max(d["secondes_modele"] for d in docs)
        synth[jeu]["appels_modele_hybride"] = sum(d["modele_appele_en_hybride"] for d in docs)
    tags = replay["statut"] if replay else dp.ollama_status()
    out = {"modele": model, "statut": tags, "machine": replay["machine"] if replay else
           f"{platform.processor() or platform.machine()}, Python {platform.python_version()}",
           "prompt": replay["prompt"] if replay else dp.PROMPT, "rejeu": args.rejouer, "synthese": synth, "documents": results}
    (ROOT / "docs" / f"{args.sortie.lower()}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, default=str),
                                                               encoding="utf-8")
    write_md(out, args.sortie)
    print(json.dumps(synth, ensure_ascii=False, indent=2))


def write_md(out: dict, sortie: str = "RESULTATS_IA"):
    origine = (f"Réponses du modèle rejouées depuis `{out['rejeu']}` (garde-fou et notation recalculés par le code actuel)."
               if out.get("rejeu") else "Réponses obtenues en interrogeant le modèle.")
    md = ["# Résultats de l'IA (générés par `python -m scripts.evaluate_ia`)", "",
          f"Modèle : `{out['modele']}` via Ollama, température 0, CPU ({out['machine']}). {origine}", "",
          "Vérité terrain : ce qui est écrit sur le document ; une valeur non écrite doit rester vide. "
          "« Silencieux » = erreur présentée comme validée, sans signal pour l'humain.", ""]
    for jeu, s in out["synthese"].items():
        md += [f"## Jeu « {jeu} » — {s['documents']} documents ({s['regles']['evalues']} champs)", "",
               "| Configuration | Corrects | Manquants | Faux | Inventés | Erreurs silencieuses | Champs à vérifier | Lignes en trop |",
               "|---|---|---|---|---|---|---|---|"]
        for cfg, label in CONFIGS:
            t = s[cfg]
            md.append(f"| {label} | {t['correct']}/{t['evalues']} | {t['manquant']} | {t['faux']} | {t['invente']} | "
                      f"{t['silencieux'] if cfg != 'modele_brut' else 'n/a'} | "
                      f"{t['a_verifier'] if cfg != 'modele_brut' else 'n/a'} | {t['lignes_en_trop']} |")
        md += ["", f"Temps du modèle par document : médiane {s['secondes_modele_mediane']} s, maximum {s['secondes_modele_max']} s. "
               f"En hybride, le modèle n'est appelé que pour {s['appels_modele_hybride']} document(s) sur {s['documents']}.", ""]
    md += ["## Erreurs observées (détail)", ""]
    for jeu, docs in out["documents"].items():
        for d in docs:
            for cfg, label in CONFIGS[1:]:
                errs = d[cfg]["erreurs"]
                if errs:
                    md.append(f"- **{jeu} / {d['document']} — {label}** : " + " ; ".join(
                        f"{e['champ']} {e['categorie']} (attendu {e['attendu']}, obtenu {e['obtenu']}"
                        + ("" if e["signale"] is None else (", signalé" if e["signale"] else ", NON signalé")) + ")"
                        for e in errs))
    (ROOT / "docs" / f"{sortie}.md").write_text("\n".join(md) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

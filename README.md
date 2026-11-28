# NOVA FACTURE — BWAI 2026, cas pratique 2 : automatisation de la facturation

Prototype local : un devis ou une facture PDF est importé, ses champs sont extraits avec leur source,
contrôlés, corrigés et validés par un humain ; la facture reçoit un numéro définitif à l'émission (simulée),
tout est journalisé, et les impayés font l'objet de relances graduées approuvées par un humain.

> **Règle d'or.** L'extraction propose. Le code vérifie et calcule (Decimal). L'humain corrige et valide.
> Le système journalise. Aucun montant ne dépend d'une sortie libre de modèle.

## Lancer la démo

Prérequis : **Python 3.14** (seule version testée ; versions exactes des bibliothèques dans `requirements.txt`).
L'interface compilée (`Interface/dist`) est fournie : **Node.js n'est nécessaire que pour la modifier**.
Facultatif : [Ollama](https://ollama.com) avec le modèle `qwen2.5:3b` pour l'IA ciblée (sans lui, les règles seules s'appliquent).

```powershell
python -m pip install -r requirements.txt
ollama pull qwen2.5:3b  # facultatif (1,9 Go) : extraction des documents hors format
.\lancer.ps1            # Windows ; macOS/Linux : sh lancer.sh
```
Ouvrir **http://127.0.0.1:8000**. Remettre la démo à zéro : arrêter le serveur (Ctrl+C) puis `.\reinitialiser.ps1`
(supprime `var\` ; le jeu fictif est rechargé au lancement suivant et la numérotation repart de zéro).

### Configuration (variables d'environnement, toutes facultatives)
| Variable | Défaut | Rôle |
|---|---|---|
| `NOVA_EXTRACTION` | `hybride` | `regles` (règles seules), `hybride` (règles puis modèle local pour ce qui manque), `ollama` (modèle seul) |
| `NOVA_OLLAMA_MODEL` | `qwen2.5:3b` | modèle Ollama utilisé |
| `NOVA_OLLAMA_URL` | `http://127.0.0.1:11434` | adresse locale d'Ollama |
| `NOVA_DB`, `NOVA_UPLOADS` | `var/nova.db`, `var/uploads` | base SQLite et fichiers importés |
| `NOVA_SEED` | `data/seed.json` | jeu fictif chargé quand la base est vide (dont les comptes de test) |
| `NOVA_QUATRE_YEUX` | `0` | `1` : la personne qui a saisi ou modifié une facture ne peut pas l'approuver |

### Comptes de test (fictifs, créés au premier lancement depuis `data/seed.json`)
| Identifiant | Mot de passe (test) | Personne fictive | Rôle | Peut |
|---|---|---|---|---|
| `awa` | `awa-bwai2026` | Awa Traoré | approbation | tout : saisie + approuver, rejeter, émettre, avoirs, rectificatives, relances, référentiels, accepter/rejeter une anomalie |
| `koffi` | `koffi-bwai2026` | Koffi Mensah | saisie | importer, corriger, créer et modifier les factures, rattacher un bon de livraison, enregistrer un paiement |
| `afi` | `afi-bwai2026` | Afi Houngbo | lecture | consulter (factures, pièces, journal), sans rien modifier |

Les mots de passe sont stockés hachés (PBKDF2-SHA256, sel aléatoire) ; la session est un cookie HttpOnly
(SameSite=Strict, 8 h) ; 5 échecs de connexion bloquent l'identifiant 5 minutes ; l'auteur inscrit au journal est
toujours l'utilisateur de la session ; un accès refusé (rôle insuffisant) est journalisé.
Toutes les données (comptes, tiers, IFU, téléphones, courriels `exemple.bj`, factures) sont fictives.

Les PDF de démonstration sont dans `data/demo_pdfs/` :

| Fichier | Ce qu'il montre |
|---|---|
| `1_facture_technoserve_valide.pdf` | Parcours nominal : aucune anomalie → approbation → émission → numéro `FAC-2026-…` |
| `1_facture_technoserve_valide.pdf` (suite) | Conditions « 30 jours » lues et cohérentes avec l'échéance |
| `2_facture_globaloffice_anomalies.pdf` | Prix +20 % vs catalogue, TVA 9 % au lieu de 18 %, remise de 5 % lue et recalculée, total imprimé faux de 4 300 FCFA, échéance et MECeF absents → approbation refusée |
| `2b_bon_livraison_globaloffice.pdf` | Bon de livraison de la facture 2 : 3 bureaux livrés sur 4 → écart bloquant (T09) |
| `3_devis_client_inconnu.pdf` | Devis : client inconnu, article hors catalogue, quantité manquante (critique, non acceptable) |
| `data/corpus_ia/test/*.pdf` | 9 documents dans d'autres mises en forme (tableau, message WhatsApp transcrit, montants à points, remise et conditions…) : les règles n'y lisent pas les lignes, le modèle local les complète (≈ 25 s), chaque valeur proposée reste « à vérifier » |

### Reproduire les scénarios
1. **Parcours nominal** : importer le PDF 1 → « Vérifier l'extraction » → « Valider et créer la facture » → Approuver → Émettre (choisir le canal simulé : courriel, SMS ou WhatsApp).
2. **Exceptions et pièce de livraison** (déroulé détaillé avec les numéros attendus : `docs/DEMO_SCRIPT.md`) : connecté
   comme `koffi`, importer le PDF 2, corriger la TVA et l'échéance, créer la facture, rattacher le bon `2b_…` → écart
   « facturé 4 / livré 3 » qui bloque ; corriger la quantité. Le bouton « Approuver » n'apparaît pas pour le rôle saisie.
   Connecté comme `awa` : approbation refusée (anomalies bloquantes) → examiner les anomalies → approuver → émettre par
   WhatsApp (référence mobile money **fictive**) → avoir partiel → « Facture rectificative » si la facture doit être refaite.
3. **Doublon** : réimporter le même PDF → dossier existant réutilisé ; double clic sur « Émettre » → un seul numéro.
4. **Validations concurrentes** : ouvrir la même facture dans deux navigateurs (ex. `koffi` et `awa`), la modifier dans
   le premier, puis approuver dans le second → refus « modifiée entre-temps » (chaque décision porte sur une version).
5. **Reprise après interruption** : créer une facture et l'approuver, arrêter le serveur (Ctrl+C), relancer `.\lancer.ps1` :
   la facture, ses anomalies et le journal sont intacts (SQLite, transactions) ; « Émettre » attribue le numéro une seule
   fois, même si la requête est rejouée. Couvert par les tests T10, T11 et les tests de concurrence.
6. **IA ciblée** : importer `data/corpus_ia/test/t3_commande_whatsapp.pdf` (Ollama démarré) → lignes proposées par le modèle,
   marquées « Repéré par le modèle local — à confirmer ».

Mode développement (rechargement à chaud de l'interface) : deux terminaux
```powershell
python -m uvicorn backend.main:app --port 8000 --reload
cd Interface; npm install; npm run dev      # http://localhost:5173 (le proxy Vite relaie /api)
```

## Tests et mesures
```powershell
python -m pytest -q              # 81 tests : calculs, plan T01–T12, socle TDR (concurrence, livraison, remises, canal,
                                 # rectificative, conditions), comptes et rôles, API HTTP, garde-fou de l'IA, relances
python -m scripts.evaluate       # résultats métier (règles, contrôles, blocages, temps) -> docs/RESULTATS_EVALUATION.md
python -m scripts.make_test_corpus   # régénère le corpus IA (jeux dev et test séparés) -> data/corpus_ia/
python -m scripts.evaluate_ia    # résultats IA (Ollama requis, ~7 min) -> docs/RESULTATS_IA.md
python -m scripts.evaluate_ia --rejouer docs/resultats_ia.json   # même résultat sans Ollama (réponses enregistrées)
python -m scripts.test_interface # parcours de la vidéo rejoué en cliquant l'interface (Edge sans fenêtre, 17 étapes)
python -m scripts.build_report   # docs/RAPPORT.md -> docs/RAPPORT.pdf (Microsoft Edge requis)
cd Interface; npm run typecheck; npm run lint; npm run build
```
Les tests n'appellent jamais le modèle (mode `regles` forcé, garde-fou testé avec un faux modèle) : ils sont déterministes.

## Architecture
```
Interface/ (React + Vite + Tailwind, maquette Bolt)      backend/main.py (FastAPI)
  services/api.ts  ── fetch /api/* ─────────────────▶     src/invoice_service.py  (SQLite, cycle de vie, audit)
  cache local + abonnement (useSyncStore)                  src/document_parser.py  (règles + modèle local sous garde-fou)
                                                           src/validation.py       (anomalies critique/majeure/mineure)
                                                           src/calculations.py     (Decimal, arrondi à l'unité)
                                                           src/pdf_extraction.py   (PyMuPDF) · src/ocr_pipeline.py (optionnel)
                                                           src/pdf_generator.py    (ReportLab) · src/dunning.py (relances)
                                                           src/fiscal_benin.py, src/extractor.py (apport Gemini)
```
Garanties appliquées par le serveur (et testées) :
- **Accès** : session obligatoire, trois rôles (lecture, saisie, approbation) vérifiés par le serveur ; option « quatre yeux ».
- **Validations concurrentes** : chaque modification incrémente la version de la facture ; approuver, rejeter, émettre ou modifier une version périmée est refusé (409) et journalisé.
- **Totaux** toujours recalculés (base, remise avant TVA, HT ligne arrondi, TVA par ligne, TTC) ; le total imprimé n'est qu'un point de contrôle.
- **Pièces** : bon de livraison comparé à la facture (quantité livrée ≠ facturée, article non livré, client différent → blocage) ; conditions de paiement → échéance calculée ou contrôlée.
- **Doublons** : même fichier (SHA-256) → dossier existant réutilisé ; même n° source chez le même fournisseur → anomalie critique.
- **Anomalies** : critique = bloque tant que la donnée n'est pas corrigée ; majeure = bloque tant qu'un humain ne l'a pas examinée ; mineure = information. Recontrôle à chaque modification, approbation et émission.
- **Cycle** : brouillon → en attente de validation → approuvée → émise. Toute modification annule l'approbation.
- **Numéro définitif** `FAC-AAAA-NNNNN` attribué à l'émission dans une transaction ; double clic = même numéro.
- **Immuabilité** : facture émise non modifiable ni supprimable (triggers SQL) ; journal d'audit append-only (triggers SQL).
- **Avoir** : seule correction possible d'une facture émise. Document distinct `AV-AAAA-NNNNN`, lignes en quantités négatives, total ou partiel, plafonné au restant à créditer par ligne, motif obligatoire, idempotent (clé envoyée par l'interface). Le reste dû de la facture, les relances et le tableau de bord en tiennent compte. Si nécessaire, une **facture rectificative** liée (brouillon, une seule par facture d'origine) reprend le circuit normal.
- **Émission et règlement simulés** : canal courriel, SMS ou WhatsApp vers les coordonnées du référentiel, référence mobile money **fictive** signalée comme telle ; règlement par virement, espèces, chèque ou mobile money (simulé).
- **Relances** : J+1–14 courtois, J+15–29 ferme, J+30+ dernier avis ; texte modifiable, approbation journalisée, envoi simulé.

## Limites connues (à dire au jury)
- L'extraction par règles ne lit que le format documenté dans `src/document_parser.py` (celui des PDF de démo). Hors de ce format, le modèle local `qwen2.5:3b` complète (résultats mesurés : `docs/RESULTATS_IA.md`) ; il demande environ 30 s par document sur CPU et sa licence (Qwen Research) interdit l'usage commercial.
- OCR des PDF scannés : optionnel (RapidOCR, Python < 3.13), non installé ni testé ici.
- L'avoir crédite des quantités de lignes ; un avoir sur un montant libre (remise commerciale après coup) n'est pas prévu.
- Le bon de livraison est lu par règles (format « Réf | Désignation | Qté commandée | Qté livrée ») ; sinon, saisie manuelle des quantités livrées.
- TVA 18 % et exigence MECeF : paramètres issus de la synthèse Gemini, **à confirmer** au Code général des impôts.
- Comptes de démonstration : pas de changement de mot de passe, pas de HTTPS (exécution locale), pas de gestion des comptes dans l'interface.

## Licences
Code du prototype : MIT (`LICENSE`). Dépendances et modèle : voir `docs/RAPPORT.md`, annexe B
(PyMuPDF en AGPL-3.0 ; Qwen2.5-3B sous Qwen Research License, usage non commercial).
Maquette d'interface initiale générée avec Bolt (composant préexistant, déclaré).

## Version remise et archive
Version identifiée par le tag Git **`bwai2026-final`** (empreinte : `git rev-parse --short bwai2026-final`).
Archive de remise, produite depuis le commit (sans `node_modules`, `var/`, caches ; avec l'interface compilée) :
```powershell
git archive --format=zip --prefix=NOVA_FACTURE/ -o livraison/NOVA_FACTURE_BWAI2026.zip bwai2026-final
```
Après décompression : `python -m pip install -r requirements.txt`, puis `.\lancer.ps1` (ou `sh lancer.sh`).

## Arborescence
- `backend/` API FastAPI · `src/` moteur métier · `tests/` tests pytest (81) · `scripts/` démo, évaluations, test d'interface, rapport
- `Interface/` interface React (Bolt) connectée à l'API, `Interface/dist` compilée et fournie · `lancer.ps1` / `lancer.sh` lancement en une commande · `reinitialiser.ps1` remise à zéro
- `data/seed.json` jeu de démonstration fictif (Bénin, comptes de test) · `data/demo_pdfs/` documents à importer · `data/corpus_ia/` corpus d'évaluation de l'IA (dev / test + vérité terrain)
- `docs/RAPPORT.pdf` (source `RAPPORT.md`) : rapport jury, 5 pages + annexes (fiche IA, licences) · `docs/DEMO_SCRIPT.md` : script de la vidéo 2 min 55 · `docs/QUESTIONS_JURY.md` : réponses aux questions probables
- `docs/RESULTATS_EVALUATION.md` (métier) · `docs/RESULTATS_IA.md`, `docs/RESULTATS_IA_execution1.md` (IA, réponses du modèle enregistrées) · `docs/captures/` : captures et figures
- `docs/` (suite) : architecture, plan de tests, définition de fini, `SYNTHESE_GEMINI.md`, sources · `TDR_Hackathon_BWAI2026.pdf` : termes de référence
- `ROADMAP_48H.md`, `SUIVI_48H.md` : planning et suivi · `archive/` : fichiers du premier prototype (Streamlit), conservés pour référence

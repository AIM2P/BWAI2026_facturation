# Architecture technique (état réalisé)

## Principe
Architecture locale, modulaire et explicable. Le modèle de langue n'est jamais la source de vérité :
il propose des champs que le code vérifie (présence dans le document), recalcule et contrôle ; l'humain confirme.

```text
Navigateur : interface React (Interface/, maquette Bolt)        Poste local, hors ligne
   │  fetch /api/*  (cookie de session HttpOnly ; rôle lecture / saisie / approbation)
   ▼
API FastAPI (backend/main.py) ── sert aussi Interface/dist sur http://127.0.0.1:8000
   │  contrôle d'accès par rôle ; l'auteur journalisé est l'utilisateur de la session
   │
   ▼
Service métier (src/invoice_service.py) ── SQLite (var/nova.db) : transactions BEGIN IMMEDIATE,
   │                                          triggers d'immuabilité et d'audit append-only
   ├─ Import PDF : validation (type, 10 Mo) → empreinte SHA-256 (doublon = dossier réutilisé)
   ├─ Texte : PyMuPDF (src/pdf_extraction.py) ; OCR RapidOCR facultatif (src/ocr_pipeline.py)
   ├─ Extraction (src/document_parser.py), mode NOVA_EXTRACTION :
   │     regles  : règles déterministes, extrait source + page par champ
   │     hybride : règles d'abord ; si lignes ou champ essentiel non lus → modèle local (Ollama,
   │               qwen2.5:3b) pour CE QUI MANQUE ; garde-fou : date/nombre repris seulement s'il est
   │               écrit dans le document (dans la ligne de l'article) ; tout champ du modèle « à vérifier »
   │     ollama  : modèle seul (évaluation)
   ├─ Confiance par champ : valide / à vérifier / incohérent (référentiel, catalogue, recalcul)
   ├─ ✋ Correction humaine de l'extraction → facture brouillon (PROV-NNNNN), version 1
   ├─ Bon de livraison (PDF ou saisie) : quantités livrées comparées aux quantités facturées
   ├─ Contrôles (src/validation.py) : anomalies critique / majeure / mineure, rejouées à chaque modification
   ├─ Calculs (src/calculations.py) : Decimal, remise avant TVA, arrondi à l'unité (FCFA), TVA par ligne
   ├─ ✋ Approbation sur une version donnée (refusée si anomalie bloquante ou version périmée)
   ├─ Émission simulée (courriel / SMS / WhatsApp), numéro FAC-AAAA-NNNNN, référence mobile money fictive
   ├─ ✋ Avoir AV-AAAA-NNNNN (lignes négatives, motif, plafond, idempotence) → facture rectificative liée si besoin
   ├─ Règlement simulé (virement, espèces, chèque, mobile money)
   ├─ ✋ Relances graduées (src/dunning.py), approbation humaine, envoi simulé
   └─ PDF brouillon / facture / avoir (src/pdf_generator.py, ReportLab)
```

## Modules
| Fichier | Rôle |
|---|---|
| `backend/main.py` | API REST, erreurs métier → 409/404/400, sert l'interface compilée |
| `src/invoice_service.py` | cycle de vie, transactions, idempotence, audit, numérotation, avoirs, relances |
| `src/document_parser.py` | règles d'extraction, modèle local + garde-fou, niveaux de confiance |
| `src/validation.py` | anomalies (client/fournisseur inconnu, prix, TVA, totaux, doublon, échéance, MECeF) |
| `src/calculations.py` | calculs exacts en `Decimal` |
| `src/pdf_extraction.py` · `src/ocr_pipeline.py` | texte des PDF ; OCR facultatif |
| `src/pdf_generator.py` | PDF brouillon (filigrane), facture et avoir simulés ; PDF de démo |
| `src/dunning.py` · `src/fiscal_benin.py` · `src/extractor.py` | relances ; contrôles fiscaux paramétrés (à confirmer) |
| `src/schemas.py` | modèles Pydantic des requêtes |
| `Interface/src/services/api.ts` | client de l'API, cache local et abonnement des écrans |

## Statuts
`brouillon` → `en_attente_validation` → `approuvee` → `emise`, ou `rejetee`.
Toute modification d'une facture approuvée la ramène à `en_attente_validation`.
Une facture émise est immuable (trigger SQL) ; la correction passe par un avoir lié.

## Contrôles
- **Critique** (bloque, non acceptable : seule la correction lève) : client, date, lignes, quantité ou prix manquants ; doublon de n° source chez le même fournisseur.
- **Majeure** (bloque tant qu'un humain ne l'a pas examinée) : client/fournisseur inconnu, prix hors tolérance (± 10 %), TVA différente du catalogue, total imprimé ≠ recalcul, échéance absente ou antérieure.
- **Mineure** (information, acceptée à l'émission au nom de l'émetteur) : produit hors catalogue, code MECeF non détecté.

## Idempotence
- Import : `sha256(octets du PDF)` unique → même fichier = même dossier.
- Un document ne produit qu'une facture.
- Émission : vérification du statut, attribution du numéro, changement de statut et audit dans la même transaction ; un second appel renvoie la facture déjà émise.
- Avoir : clé d'idempotence envoyée par l'interface (table `idempotency`).
- Contraintes `UNIQUE` sur les numéros définitifs.

## Sécurité minimale
- Données exclusivement fictives ; aucun secret dans le dépôt.
- Fichier refusé s'il n'est pas un PDF ou dépasse 10 Mo.
- Stockage local ; aucun appel réseau externe (le modèle tourne sur `127.0.0.1`).
- Journal d'audit non modifiable (triggers SQL), y compris pour les refus, échecs de connexion et accès refusés.
- Comptes : mots de passe hachés (PBKDF2-SHA256), session 8 h en cookie HttpOnly SameSite=Strict, blocage après 5 échecs.
- Rôles vérifiés par le serveur : lecture < saisie < approbation ; accepter/rejeter une anomalie = approbation ; option quatre yeux.
- Validations concurrentes : chaque écriture incrémente la version ; une décision sur une version périmée est refusée.
- Limites : pas de HTTPS (exécution locale), pas de gestion des comptes dans l'interface.

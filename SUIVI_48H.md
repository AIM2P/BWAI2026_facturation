# Suivi de sprint — à cocher

## Jour 1
- [ ] H0–H1 Cadrage + dépôt Git (le dossier n'est pas encore un dépôt Git)
- [x] H1–H3 Schémas + données (`data/seed.json`, `src/schemas.py`)
- [x] H3–H5 Extraction PDF (PyMuPDF)
- [x] H5–H8 Extraction structurée (règles + source + confiance ; Ollama branché, non testé)
- [x] H8–H10 Calculs + contrôles
- [ ] H10–H12 Tests + tag day1-core (tests OK, tag à faire après `git init`)

## Jour 2
- [x] H12–H14 Interface (maquette Bolt connectée à l'API FastAPI ; Streamlit supprimé)
- [x] H14–H16 PDF brouillon / facture
- [x] H16–H18 Validation + émission simulée
- [x] H18–H20 Idempotence + audit
- [x] H20–H21 Tests E2E (API HTTP) — reste : vérification manuelle dans le navigateur
- [x] H21–H22 Mesures machine (`scripts/evaluate.py`) — [ ] reste : référence manuelle chronométrée (tableau du rapport § 5)
- [x] H22–H23 Rapport (`docs/RAPPORT.pdf`) et script vidéo (`docs/DEMO_SCRIPT.md`) — [ ] reste : enregistrer la vidéo, compléter le nom de l'équipe et confirmer la fiche IA
- [ ] H23–H24 Gel final + ZIP

## Ajouts issus de Gemini
- [x] Contrôle TVA / MECeF intégré aux anomalies
- [x] Relances graduées + approbation humaine (page « Relances »)
- [x] OCR optionnel (non installé ni testé)
- [ ] Confirmer taux TVA/AIB et exigence MECeF au CGI
- [ ] Corpus de test réel + mesures

## Ajouts après connexion de l'interface
- [x] Avoir total ou partiel depuis une facture émise (numéro AV-…, motif, plafond, idempotence, reste dû)

## Reste à faire — plan complet (24/11/2026)
Ordre imposé : tout changement de code ou de données (phases 1–2) AVANT le rapport final et la vidéo (phases 3–4).

### Phase 0 — Cadrage de la remise
- [x] Lire le TDR (`TDR_Hackathon_BWAI2026.pdf`) : livrables § 6, grille § 8. L'heure limite et l'accès au dépôt n'y figurent pas (« précisés avant le lancement ») : **à demander aux organisateurs**
- [x] Arrêter le serveur lancé en arrière-plan par Claude (port 8000)

### Phase 1 — Corrections techniques
- [x] Retirer `@supabase/supabase-js` (inutilisé) ; annexe B à jour
- [x] Figer les versions testées dans `requirements.txt` ; ajouter `markdown`
- [x] Docs périmés : `docs/ARCHITECTURE.md` réécrit, `TEAM_SPLIT`, `RESOURCES`, `ROADMAP` corrigés, `DEFINITION_OF_DONE` cochée (+ écarts TDR), `REPORT_TEMPLATE` archivé
- [x] `LICENSE` (MIT) + annexe B
- [x] Paquet renommé `nova-facture-interface` ; `lancer.sh` ; `reinitialiser.ps1` (données réinitialisables, TDR § 6) ; `.bolt/` conservé (trace du composant préexistant déclaré)
- [x] README : configuration, comptes de test, reproduction des scénarios, reprise après interruption, licences

### Phase 2 — Décisions de l'équipe
- [x] Licence du prototype : MIT (modifiable avant la remise)
- [x] PyMuPDF : gardé, AGPL déclarée
- [x] Modèle local : `qwen2.5:3b` (déjà installé ; `qwen2.5:1.5b` absent du poste). Mode hybride par défaut + garde-fou + corpus dev/test séparé + `scripts/evaluate_ia.py`
- [x] Jeu de démo localisé au Bénin (seed, IFU, +229, libellés IFU dans l'interface). Captures, figures et chiffres du script **à refaire en fin de développement**
- [x] `Interface/dist` versionné (retiré du `.gitignore` de l'interface)

### Phase 2 bis — Écarts au socle obligatoire du TDR (cas 2) — fait le 25/11/2026
- [x] Validations concurrentes : version par facture, refus 409 + audit, tests avec fils concurrents
- [x] Pièce de livraison : bon de livraison PDF ou saisie, écart commandé / livré bloquant (T09), pièces incohérentes
- [x] Remises : colonne lue, recalcul avant TVA, remise inhabituelle (> 15 %) / invalide
- [x] Comptes de test et rôles : lecture / saisie / approbation, session HttpOnly, PBKDF2, blocage après 5 échecs, option quatre yeux
- [x] Émission simulée sur un canal (courriel, SMS, WhatsApp), référence mobile money fictive ; règlement simulé avec mode
- [x] Facture rectificative liée à un avoir
- [x] Conditions de paiement → échéance calculée (à confirmer) ou contrôlée
- [x] Défauts trouvés sur le jeu de test IA (conditions recopiées depuis l'exemple du prompt, puis prises sur une autre ligne) : corrigés, déclarés dans la fiche IA ; résultats rejoués sur les mêmes réponses du modèle (`--rejouer`)
- [x] Captures, figures, PDF du rapport (5 pages + 2 annexes) et chiffres du script vidéo refaits sur une base neuve (25/11/2026)
- [ ] **Avant tout usage : `.\reinitialiser.ps1`** — la base `var\` existante date d'avant la localisation et les comptes

### Phase 3 — Rapport
- [x] Fiche IA restructurée selon le TDR (modèle, tâche, jeux dev/test, méthode, erreurs, seuils, limites) avec les résultats mesurés
- [x] Date de remise (26/11/2026), `python -m scripts.build_report` : 5 pages + 2 annexes
- [ ] **Équipe** : nom de l'équipe et membres (`docs/RAPPORT.md`, ligne 4)
- [ ] **Fiche IA** : confirmer les outils d'IA utilisés pendant le développement (annexe A, dernière ligne)
- [ ] **Mesure manuelle** vs assistée (§ 5) ; sinon remplacer le tableau vide par « non mesuré » ; si un gain est mesuré, ajuster § 5 et « À ne pas dire » du script vidéo
- [ ] Après ces trois points : `python -m scripts.build_report`, relecture, nouveau commit et nouveau ZIP (voir Phase 5)

### Phase 4 — Vidéo
- [x] Parcours de la vidéo vérifié en cliquant l'interface : `python -m scripts.test_interface` (17/17 étapes, 26/11/2026)
- [ ] `.\reinitialiser.ps1`, répétition à blanc, `.\reinitialiser.ps1`, prise définitive + prise de secours (`docs/DEMO_SCRIPT.md`)
- [ ] Vérifier durée 2–3 min, son, numéros affichés ; exporter en MP4 ; déposer selon les modalités des organisateurs

### Phase 5 — Gel et remise
- [x] `python -m pytest -q` (81), `npm run typecheck`, `npm run lint`, `npm run build`, `python -m scripts.test_interface`
- [x] Dépôt Git local, commit et tag `bwai2026-final` (le tag `day1-core` ne peut plus être posé a posteriori)
- [x] ZIP de remise depuis le commit (`git archive`) dans `livraison/` ; contrôle d'installation depuis le ZIP (tests + serveur + connexion)
- [ ] **Heure limite et modalités de dépôt** : à demander aux organisateurs (absentes du TDR)
- [ ] (si les organisateurs l'exigent) pousser le dépôt en ligne
- [ ] Après toute modification : `git commit`, `git tag -f bwai2026-final`, refaire le ZIP (commande dans le README)
- [ ] Remise avant l'heure limite, garder la preuve de dépôt

### Phase 6 — Oral (si prévu)
- [x] Réponses aux questions prévisibles : `docs/QUESTIONS_JURY.md`

### Après le hackathon (déclaré au rapport § 7, pas avant la remise)
- Corpus réel annoté (30–50 documents) et mesure par un tiers, OCR (venv Python 3.12), avoir sur montant libre, comptes reliés à un annuaire + HTTPS, validation fiscale par un comptable, envoi réel des relances

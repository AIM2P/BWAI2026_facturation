# Roadmap rigoureuse — 48 heures

## Décision de périmètre
**Cas 2 : Automatisation de la facturation.** Un seul format d'entrée pour sécuriser le délai : **devis PDF contenant du texte**. Ajouter l'OCR d'un PDF scanné uniquement si le parcours principal fonctionne avant la fin du sprint.

### Démonstration attendue
Importer un devis fictif → extraire les champs → afficher chaque champ et son extrait source → corriger/compléter → vérifier le client, les articles, les quantités et les prix → recalculer → afficher les anomalies → créer un brouillon PDF → validation humaine → numéro de facture unique → émission simulée → audit trail.

## Jour 1 — rendre le parcours fiable

### H0–H1 : cadrage et gel du périmètre
- Créer le dépôt Git et le tableau de tâches.
- Lire le TDR et retenir le cas 2 uniquement.
- Décider du PDF texte comme seul format MVP.
- Écrire 5 scénarios de démonstration et 10 cas de test.
- Interdire tout service payant ou API externe dans le chemin critique.

**Livrable :** périmètre gelé + dépôt initial.

### H1–H3 : données et règles métier
- Définir les schémas : client, article, document source, ligne, brouillon, facture, événement d'audit.
- Créer un jeu fictif cohérent : 3 clients, 5 articles, 2 devis valides, 1 devis avec anomalie.
- Définir les taxes et arrondis comme paramètres explicites ; ne pas inventer de taux légal.
- Écrire les règles : client inconnu = revue ; article inconnu = revue ; quantité/prix manquant = blocage ; prix hors référentiel = revue ; doublon = blocage ; quantités commandées/livrées différentes = blocage si les deux sources existent.

**Livrable :** JSON de référence + schémas validés.

### H3–H5 : extraction PDF
- Implémenter le chargement local et la validation du type/taille du fichier.
- Extraire le texte avec PyMuPDF.
- Conserver le texte brut et les pages.
- Préparer une stratégie de repli claire : si aucun texte n'est extrait, afficher « PDF scanné non pris en charge dans le MVP » ou activer Tesseract si le temps le permet.

**Livrable :** texte extrait et affichage de la source.

### H5–H8 : extraction structurée assistée par IA
- Utiliser un modèle local via Ollama si disponible ; sinon utiliser un parseur déterministe limité au jeu de démonstration et déclarer honnêtement cette limite.
- Demander un JSON strict : client, date, devise, lignes, quantités, prix unitaires, remises, conditions.
- Pour chaque champ, conserver `source_excerpt`, `page`, `confidence`, `needs_review`.
- Toute valeur absente reste `null`. Le modèle ne doit jamais compléter une valeur supposée.
- Valider la sortie avec Pydantic ; si invalide, demander une seule correction de format puis basculer en revue humaine.

**Livrable :** JSON extrait, reproductible et traçable.

### H8–H10 : calculs et contrôles déterministes
- Implémenter bases, remises, taxes paramétrables, arrondis et totaux en Decimal.
- Comparer montants extraits et montants recalculés.
- Contrôler client/article, doublons, prix inhabituel, champs manquants.
- Bloquer la validation si une anomalie bloquante demeure.

**Livrable :** résultats de calcul + liste d'anomalies.

### H10–H12 : checkpoint de fin de jour 1
- Exécuter les tests.
- Faire une démonstration sans interface : PDF → extraction → contrôles → calcul.
- Geler les règles métier ; ouvrir une liste courte de bugs P0/P1.
- Commit Git tag `day1-core`.

**Critère :** le moteur métier fonctionne sans dépendre de l'interface ni du LLM.

---

## Jour 2 — interface, facture, audit et preuves

### H12–H14 : interface (prévue en Streamlit ; réalisée en React à partir de la maquette Bolt, connectée à une API FastAPI)
Créer les écrans :
1. Import du devis ;
2. champs extraits + extrait source ;
3. formulaire de correction ;
4. anomalies ;
5. récapitulatif calculé.

Garder une interface simple, lisible et stable. Ne pas consacrer du temps aux animations ou au design avancé.

### H14–H16 : brouillon PDF
- Générer un PDF marqué **BROUILLON — NON VALABLE**.
- Afficher les informations du client, les lignes, les montants et les conditions.
- Ajouter un identifiant de brouillon et l'empreinte du document source.

### H16–H18 : validation humaine et émission simulée
- Bouton de validation explicite.
- Recalculer et recontrôler juste avant validation.
- Attribuer un numéro unique dans une transaction SQLite.
- Simuler l'émission : statut `EMISE_SIMULEE`, sans envoi externe.
- Une facture émise devient immuable dans le prototype. Une correction crée un avoir lié ou une nouvelle version selon le scénario pédagogique.

### H18–H20 : idempotence et journal d'audit
- Utiliser une clé d'idempotence stable pour l'import et l'émission.
- Empêcher deux émissions pour le même brouillon validé.
- Journaliser : acteur, horodatage, action, ancien/nouveau statut, référence source.
- Tester double-clic, rechargement et reprise après arrêt.

### H20–H21 : tests de bout en bout
Exécuter tous les tests de `docs/TEST_PLAN.md`.
Ne pas masquer les échecs. Corriger les P0 ; documenter les limites restantes.

### H21–H22 : mesures et comparaison
Comparer à une référence manuelle sur le même petit corpus :
- temps de saisie manuel vs temps du parcours assisté ;
- champs exacts / champs évalués ;
- erreurs détectées ;
- anomalies correctement bloquées ;
- temps de revue humaine.
Présenter le nombre de documents testés et les limites. Ne pas généraliser un petit échantillon.

### H22–H23 : documentation et vidéo
- Compléter le README avec versions, commandes, comptes fictifs, configuration.
- Compléter le rapport 3–5 pages.
- Ajouter la fiche IA.
- Enregistrer une vidéo de 2–3 minutes.

### H23–H24 : gel final
- Nettoyer les secrets et fichiers temporaires.
- Vérifier l'installation sur un environnement propre si possible.
- Exécuter les tests une dernière fois.
- Commit final et tag `bwai2026-final`.
- Préparer le ZIP et vérifier son contenu.

## Si tu prends du retard
Ordre de priorité :
1. calculs exacts ;
2. contrôles et blocages ;
3. validation humaine ;
4. journal d'audit et idempotence ;
5. extraction PDF ;
6. interface ;
7. PDF facture ;
8. OCR des scans et sophistication IA.

**À sacrifier en premier :** WhatsApp réel, paiement réel, multi-format, authentification complexe, analytics avancées, fine-tuning, déploiement cloud.

## Rythme de travail
Travaille par blocs de 50 minutes + 10 minutes de pause. À chaque checkpoint, fais un commit exécutable. Ne commence pas une fonctionnalité nouvelle tant que le parcours précédent n'est pas démontrable.

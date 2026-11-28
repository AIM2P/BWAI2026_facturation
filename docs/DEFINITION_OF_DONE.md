# Definition of Done — checklist (état au 24/11/2026)

## Parcours principal
- [x] Importer un devis PDF texte fictif.
- [x] Afficher le texte extrait et la page d'origine (extrait source + page pour chaque champ).
- [x] Afficher les champs structurés et leur extrait source.
- [x] Permettre la correction humaine des champs.
- [x] Refuser d'inventer une donnée manquante (valeur vide + signalée ; valeur proposée par le modèle non retrouvée dans le texte = « à vérifier »).
- [x] Vérifier client et articles contre les référentiels.
- [x] Recalculer les montants indépendamment de l'IA (Decimal).
- [x] Afficher les écarts et les anomalies.
- [x] Bloquer la validation si une anomalie bloquante subsiste.
- [x] Générer un PDF marqué BROUILLON.
- [x] Exiger une validation humaine explicite.
- [x] Attribuer un numéro unique après validation.
- [x] Simuler l'émission sans réseau externe.
- [x] Conserver un journal d'audit (append-only, triggers SQL).

## Robustesse
- [x] Réimporter le même PDF ne crée pas de doublon.
- [x] Double-cliquer sur Émettre ne crée pas deux factures.
- [x] Une facture émise ne peut pas être modifiée directement (correction par avoir lié).
- [x] Un redémarrage permet de retrouver l'état (test T11).
- [x] Les tests automatisés passent.

## Livrables jury (TDR § 6)
- [ ] Dépôt Git et commit/tag final.
- [x] README installation et reproduction.
- [x] Données fictives réinitialisables (`reinitialiser.ps1`).
- [x] Rapport de 3 à 5 pages.
- [x] Fiche IA (annexe A du rapport).
- [x] Résultats de tests et protocole (`scripts/evaluate.py`, `docs/RESULTATS_EVALUATION.md`).
- [ ] Comparaison avec une référence manuelle (protocole écrit, mesure à faire).
- [ ] Vidéo de 2–3 minutes.
- [x] Déclaration des composants, modèles et licences (annexe B, `LICENSE`).

## Exigences du TDR (socle obligatoire du cas 2) ajoutées le 25/11/2026
- [x] Validations concurrentes : refus d'approuver, rejeter, émettre ou modifier une version périmée (n° de version), testé avec des fils concurrents.
- [x] Pièce de livraison : comparaison quantités commandées / livrées, blocage tant que l'écart n'est pas résolu (T09).
- [x] Incohérence entre pièces signalée (article non livré, article livré non facturé, client différent).
- [x] Remises : extraction (règles et modèle), recalcul avant TVA, contrôle (remise inhabituelle > 15 %, remise invalide).
- [x] Accès protégés et comptes de test : session, trois rôles (lecture, saisie, approbation), mots de passe hachés, échecs journalisés, option quatre yeux.
- [x] Émission simulée sur un canal choisi (courriel, SMS ou WhatsApp) ; référence mobile money fictive signalée ; règlement simulé avec mode.
- [x] Facture rectificative liée à un avoir (brouillon, une seule par facture d'origine).
- [x] Conditions de paiement extraites ; échéance calculée (à confirmer) ou contrôlée (incohérence bloquante).

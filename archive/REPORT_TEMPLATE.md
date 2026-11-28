# Rapport technique — BWAI 2026
*(À compléter ; viser 3 à 5 pages.)*

## 1. Problème et utilisateurs
Décrire la ressaisie des devis et les risques : erreurs, doublons, incohérences, temps de traitement. Préciser le périmètre retenu : devis PDF texte, données fictives, émission simulée.

## 2. Solution et parcours
Décrire le parcours de bout en bout et montrer où intervient l'humain. Ajouter 2–3 captures d'écran.

## 3. Architecture et choix techniques
Présenter les composants, leurs versions, le flux de données et les raisons des choix. Décrire les règles déterministes, les statuts, l'idempotence et l'audit.

## 4. Contrôles, sécurité et limites
Lister les blocages, alertes, validations humaines, limites des PDF scannés, limites linguistiques et limites du modèle. Confirmer qu'aucun paiement ni envoi réel n'est effectué.

## 5. Protocole et résultats
Décrire le corpus, la référence manuelle, les métriques, les résultats d'extraction, les erreurs observées, les calculs et les tests. Séparer résultats IA et résultats métier.

## 6. Coûts estimatifs
Indiquer le coût logiciel du prototype : 0 € en utilisant les outils locaux open source, hors matériel, électricité et temps humain. Signaler les éventuels coûts futurs de déploiement, maintenance et support sans inventer de devis.

## 7. Suite possible
Proposer une expérimentation limitée, avec consentement, données minimisées, validation comptable, sécurité, contrôle de conformité et suivi des erreurs.

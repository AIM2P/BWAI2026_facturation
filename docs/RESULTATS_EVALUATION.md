# Résultats d'évaluation (générés par `python -m scripts.evaluate`)

Machine : Intel64 Family 6 Model 186 Stepping 3, GenuineIntel — Windows 11, Python 3.14.7. Temps : médiane sur 15 répétitions.

| Document | Champs corrects | Champs signalés « à vérifier » | Anomalies attendues | Détectées en plus | Manquées | Blocage attendu / obtenu | Temps médian |
|---|---|---|---|---|---|---|---|
| 1_facture_technoserve_valide.pdf | 13/13 | 0 | — | — | — | non / non | 4.7 ms |
| 2_facture_globaloffice_anomalies.pdf | 14/14 | 3 | ECHEANCE_MANQUANTE, MECEF_ABSENT, PRIX_HORS_TOLERANCE, QUANTITE_LIVREE_DIFFERENTE, TOTAL_SOURCE_INCOHERENT, TVA_DIFFERENTE | — | — | oui / oui | 4.8 ms |
| 3_devis_client_inconnu.pdf | 13/13 | 3 | CLIENT_INCONNU, PRODUIT_INCONNU, QUANTITE_INVALIDE | — | — | oui / oui | 4.6 ms |
| 4_hors_format.pdf | 5/9 | 4 | AUCUNE_LIGNE | — | — | oui / oui | 3.5 ms |

## Détail des champs

**1_facture_technoserve_valide.pdf**

| Champ | Attendu | Obtenu | Confiance | Correct |
|---|---|---|---|---|
| numeroFacture | TS-2026-0477 | TS-2026-0477 | valide | oui |
| dateFacture | 2026-11-20 | 2026-11-20 | valide | oui |
| dateEcheance | 2026-12-20 | 2026-12-20 | valide | oui |
| client | Ministère des Finances Publics | Ministère des Finances Publics | valide | oui |
| fournisseur | TECHNO-SERVE Informatique | TECHNO-SERVE Informatique | valide | oui |
| l0.designation | Ordinateur portable professionnel 15" | Ordinateur portable professionnel 15" | valide | oui |
| l0.quantite | 3 | 3 | valide | oui |
| l0.prixUnitaire | 645000 | 645000 | valide | oui |
| l0.tva | 18 | 18 | valide | oui |
| l1.designation | Contrat de maintenance annuel | Contrat de maintenance annuel | valide | oui |
| l1.quantite | 1 | 1 | valide | oui |
| l1.prixUnitaire | 1200000 | 1200000 | valide | oui |
| l1.tva | 18 | 18 | valide | oui |

**2_facture_globaloffice_anomalies.pdf**

| Champ | Attendu | Obtenu | Confiance | Correct |
|---|---|---|---|---|
| numeroFacture | GO-8821 | GO-8821 | valide | oui |
| dateFacture | 2026-11-21 | 2026-11-21 | valide | oui |
| dateEcheance | None |  | a_verifier | oui |
| client | Pharmacie du Centre | Pharmacie du Centre | valide | oui |
| fournisseur | GLOBAL OFFICE Équipements | GLOBAL OFFICE Équipements | valide | oui |
| l0.designation | Bureau direction + fauteuil ergonomique | Bureau direction + fauteuil ergonomique | valide | oui |
| l0.quantite | 4 | 4 | valide | oui |
| l0.prixUnitaire | 510000 | 510000 | incoherent | oui |
| l0.tva | 18 | 18 | valide | oui |
| l1.designation | Ramette papier A4 80g (carton de 10) | Ramette papier A4 80g (carton de 10) | valide | oui |
| l1.quantite | 12 | 12 | valide | oui |
| l1.prixUnitaire | 24500 | 24500 | valide | oui |
| l1.tva | 9 | 9 | incoherent | oui |
| l1.remise | 5 | 5 | valide | oui |

**3_devis_client_inconnu.pdf**

| Champ | Attendu | Obtenu | Confiance | Correct |
|---|---|---|---|---|
| numeroFacture | DEV-2026-031 | DEV-2026-031 | valide | oui |
| dateFacture | 2026-11-22 | 2026-11-22 | valide | oui |
| dateEcheance | 2026-12-22 | 2026-12-22 | valide | oui |
| client | Boutique Nouvelle Vision | Boutique Nouvelle Vision | a_verifier | oui |
| fournisseur | PAPETERIE UNION | PAPETERIE UNION | valide | oui |
| l0.designation | Toner noir haute capacité | Toner noir haute capacité | valide | oui |
| l0.quantite | 5 | 5 | valide | oui |
| l0.prixUnitaire | 62000 | 62000 | valide | oui |
| l0.tva | 18 | 18 | valide | oui |
| l1.designation | Classeurs à levier (lot de 20) | Classeurs à levier (lot de 20) | a_verifier | oui |
| l1.quantite | None | 0 | a_verifier | oui |
| l1.prixUnitaire | 18000 | 18000 | valide | oui |
| l1.tva | 18 | 18 | valide | oui |

**4_hors_format.pdf**

| Champ | Attendu | Obtenu | Confiance | Correct |
|---|---|---|---|---|
| numeroFacture | HF-2026-12 | HF-2026-12 | valide | oui |
| dateFacture | 2026-11-23 | 2026-11-23 | valide | oui |
| dateEcheance | 2026-12-23 | 2026-12-23 | valide | oui |
| client | Cabinet Dossou & Associés | Cabinet Dossou & Associés | valide | oui |
| fournisseur | TECHNO-SERVE Informatique | TECHNO-SERVE Informatique | valide | oui |
| l0.designation | Prestation de conseil (jour) | None | None | NON |
| l0.quantite | 2 | None | None | NON |
| l0.prixUnitaire | 150000 | None | None | NON |
| l0.tva | 18 | None | None | NON |

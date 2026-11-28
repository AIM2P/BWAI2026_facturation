# Résultats de l'IA (générés par `python -m scripts.evaluate_ia`)

Modèle : `qwen2.5:3b` via Ollama, température 0, CPU (Intel64 Family 6 Model 186 Stepping 3, GenuineIntel, Python 3.14.7). Réponses du modèle rejouées depuis `docs/resultats_ia_execution1.json` (garde-fou et notation recalculés par le code actuel).

Vérité terrain : ce qui est écrit sur le document ; une valeur non écrite doit rester vide. « Silencieux » = erreur présentée comme validée, sans signal pour l'humain.

## Jeu « dev » — 4 documents (59 champs)

| Configuration | Corrects | Manquants | Faux | Inventés | Erreurs silencieuses | Champs à vérifier | Lignes en trop |
|---|---|---|---|---|---|---|---|
| Règles seules | 55/59 | 4 | 0 | 0 | 0 | 6 | 0 |
| Modèle seul, proposition brute | 53/59 | 3 | 0 | 3 | n/a | n/a | 0 |
| Modèle seul + garde-fou | 56/59 | 3 | 0 | 0 | 0 | 49 | 0 |
| Hybride (application) | 59/59 | 0 | 0 | 0 | 0 | 10 | 0 |

Temps du modèle par document : médiane 34.2 s, maximum 40.1 s. En hybride, le modèle n'est appelé que pour 1 document(s) sur 4.

## Jeu « test » — 9 documents (144 champs)

| Configuration | Corrects | Manquants | Faux | Inventés | Erreurs silencieuses | Champs à vérifier | Lignes en trop |
|---|---|---|---|---|---|---|---|
| Règles seules | 68/144 | 76 | 0 | 0 | 0 | 20 | 0 |
| Modèle seul, proposition brute | 126/144 | 9 | 3 | 6 | n/a | n/a | 0 |
| Modèle seul + garde-fou | 132/144 | 10 | 2 | 0 | 0 | 120 | 0 |
| Hybride (application) | 132/144 | 10 | 2 | 0 | 0 | 82 | 0 |

Temps du modèle par document : médiane 28.9 s, maximum 45.8 s. En hybride, le modèle n'est appelé que pour 8 document(s) sur 9.

## Erreurs observées (détail)

- **dev / 1_facture_technoserve_valide.pdf — Modèle seul, proposition brute** : ligne1.prix_unitaire manquant (attendu 645000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 1200000, obtenu None, signalé)
- **dev / 1_facture_technoserve_valide.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 645000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 1200000, obtenu None, signalé)
- **dev / 2_facture_globaloffice_anomalies.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA incluse) ; ligne2.remise manquant (attendu 5, obtenu None, signalé)
- **dev / 2_facture_globaloffice_anomalies.pdf — Modèle seul + garde-fou** : ligne2.remise manquant (attendu 5, obtenu None, signalé)
- **dev / 3_devis_client_inconnu.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA comprise, paiement dans les 30 jours)
- **dev / 4_hors_format.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Désignation ; Qté ; PU HT ; TVA)
- **test / t1_facture_tableau.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Réf. Désignation Qté Prix unitaire HT TVA MAT-IMPR-LASERImprimante laser multifonction 2 385 000 18 % SRV-FORM-JOURSession de formation (jour) 3 200 000 18 %)
- **test / t2_devis_montants_a_points.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Offre valable jusqu'au 04/01/2027) ; ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t2_devis_montants_a_points.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t2_devis_montants_a_points.pdf — Hybride (application)** : ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t3_commande_whatsapp.pdf — Modèle seul, proposition brute** : ligne1.prix_unitaire faux (attendu 24500, obtenu 2450)
- **test / t3_commande_whatsapp.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t3_commande_whatsapp.pdf — Hybride (application)** : ligne1.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t4_facture_deux_colonnes.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Document fictif — corpus d'évaluation NOVA FACTURE (BWAI 2026)) ; client manquant (attendu Ministère des Finances Publics, obtenu None, signalé) ; ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité)
- **test / t4_facture_deux_colonnes.pdf — Modèle seul + garde-fou** : client manquant (attendu Ministère des Finances Publics, obtenu None, signalé) ; ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité, signalé)
- **test / t4_facture_deux_colonnes.pdf — Hybride (application)** : client manquant (attendu Ministère des Finances Publics, obtenu None, signalé) ; ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité, signalé)
- **test / t5_facture_quantite_manquante.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Prestations : Transport de marchandises (forfait) — prix unitaire 75 000 — TVA 18 %, Prestation de conseil (jour) — 2 jours — prix unitaire 150 000 — TVA 18 %) ; ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t5_facture_quantite_manquante.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t5_facture_quantite_manquante.pdf — Hybride (application)** : ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t6_facture_libelles_differents.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Doit)
- **test / t7_devis_colonnes_espaces.pdf — Modèle seul, proposition brute** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi)
- **test / t7_devis_colonnes_espaces.pdf — Modèle seul + garde-fou** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi, signalé)
- **test / t7_devis_colonnes_espaces.pdf — Hybride (application)** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi, signalé)
- **test / t8_facture_format_cible.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA incluse. Frais de port inclus. Paiement dans les 30 jours.)
- **test / t9_facture_remise_conditions.pdf — Modèle seul, proposition brute** : ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé)
- **test / t9_facture_remise_conditions.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé)
- **test / t9_facture_remise_conditions.pdf — Hybride (application)** : ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé)

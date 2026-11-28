# Résultats de l'IA (générés par `python -m scripts.evaluate_ia`)

Modèle : `qwen2.5:3b` via Ollama, température 0, CPU (Intel64 Family 6 Model 186 Stepping 3, GenuineIntel, Python 3.14.7). Réponses du modèle rejouées depuis `docs/resultats_ia.json` (garde-fou et notation recalculés par le code actuel).

Vérité terrain : ce qui est écrit sur le document ; une valeur non écrite doit rester vide. « Silencieux » = erreur présentée comme validée, sans signal pour l'humain.

## Jeu « dev » — 4 documents (59 champs)

| Configuration | Corrects | Manquants | Faux | Inventés | Erreurs silencieuses | Champs à vérifier | Lignes en trop |
|---|---|---|---|---|---|---|---|
| Règles seules | 55/59 | 4 | 0 | 0 | 0 | 6 | 0 |
| Modèle seul, proposition brute | 55/59 | 1 | 0 | 3 | n/a | n/a | 0 |
| Modèle seul + garde-fou | 58/59 | 1 | 0 | 0 | 0 | 49 | 0 |
| Hybride (application) | 59/59 | 0 | 0 | 0 | 0 | 10 | 0 |

Temps du modèle par document : médiane 27.8 s, maximum 28.0 s. En hybride, le modèle n'est appelé que pour 1 document(s) sur 4.

## Jeu « test » — 9 documents (144 champs)

| Configuration | Corrects | Manquants | Faux | Inventés | Erreurs silencieuses | Champs à vérifier | Lignes en trop |
|---|---|---|---|---|---|---|---|
| Règles seules | 68/144 | 76 | 0 | 0 | 0 | 20 | 0 |
| Modèle seul, proposition brute | 114/144 | 19 | 5 | 6 | n/a | n/a | 2 |
| Modèle seul + garde-fou | 120/144 | 19 | 5 | 0 | 0 | 111 | 2 |
| Hybride (application) | 124/144 | 16 | 4 | 0 | 0 | 73 | 2 |

Temps du modèle par document : médiane 27.6 s, maximum 36.1 s. En hybride, le modèle n'est appelé que pour 8 document(s) sur 9.

## Erreurs observées (détail)

- **dev / 2_facture_globaloffice_anomalies.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA incluse) ; ligne2.remise manquant (attendu 5, obtenu None, signalé)
- **dev / 2_facture_globaloffice_anomalies.pdf — Modèle seul + garde-fou** : ligne2.remise manquant (attendu 5, obtenu None, signalé)
- **dev / 3_devis_client_inconnu.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA comprise)
- **dev / 4_hors_format.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Désignation ; Qté ; PU HT ; TVA)
- **test / t1_facture_tableau.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Réf. Désignation Qté Prix unitaire HT TVA MAT-IMPR-LASERImprimante laser multifonction 2 385 000 18 % SRV-FORM-JOURSession de formation (jour) 3 200 000 18 %)
- **test / t2_devis_montants_a_points.pdf — Modèle seul, proposition brute** : numero faux (attendu DV-2026-114, obtenu DEVIS N° DV-2026-114) ; conditions invente (attendu None, obtenu Offre valable jusqu'au 04/01/2027) ; ligne1.designation faux (attendu Bureau direction + fauteuil ergonomique, obtenu 3 x Bureau direction + fauteuil ergonomique) ; ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.designation faux (attendu Ramette papier A4 80g (carton de 10), obtenu 10 x Ramette papier A4 80g (carton de 10)) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t2_devis_montants_a_points.pdf — Modèle seul + garde-fou** : numero faux (attendu DV-2026-114, obtenu DEVIS N° DV-2026-114, signalé) ; ligne1.designation faux (attendu Bureau direction + fauteuil ergonomique, obtenu 3 x Bureau direction + fauteuil ergonomique, signalé) ; ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.designation faux (attendu Ramette papier A4 80g (carton de 10), obtenu 10 x Ramette papier A4 80g (carton de 10), signalé) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t2_devis_montants_a_points.pdf — Hybride (application)** : ligne1.designation faux (attendu Bureau direction + fauteuil ergonomique, obtenu 3 x Bureau direction + fauteuil ergonomique, signalé) ; ligne1.prix_unitaire manquant (attendu 425000, obtenu None, signalé) ; ligne2.designation faux (attendu Ramette papier A4 80g (carton de 10), obtenu 10 x Ramette papier A4 80g (carton de 10), signalé) ; ligne2.prix_unitaire manquant (attendu 24500, obtenu None, signalé)
- **test / t3_commande_whatsapp.pdf — Modèle seul, proposition brute** : client manquant (attendu Pharmacie du Centre, obtenu None, signalé)
- **test / t3_commande_whatsapp.pdf — Modèle seul + garde-fou** : client manquant (attendu Pharmacie du Centre, obtenu None, signalé)
- **test / t3_commande_whatsapp.pdf — Hybride (application)** : client manquant (attendu Pharmacie du Centre, obtenu None, signalé)
- **test / t4_facture_deux_colonnes.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Document fictif — corpus d'évaluation NOVA FACTURE (BWAI 2026)) ; ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité)
- **test / t4_facture_deux_colonnes.pdf — Modèle seul + garde-fou** : ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité, signalé)
- **test / t4_facture_deux_colonnes.pdf — Hybride (application)** : ligne1.designation faux (attendu Abonnement électricité — mensuel, obtenu Abonnement électricité, signalé)
- **test / t5_facture_quantite_manquante.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Prestations : Transport de marchandises (forfait) — prix unitaire 75 000 — TVA 18 %, Prestation de conseil (jour) — 2 jours — prix unitaire 150 000 — TVA 18 %) ; ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t5_facture_quantite_manquante.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t5_facture_quantite_manquante.pdf — Hybride (application)** : ligne1.prix_unitaire manquant (attendu 75000, obtenu None, signalé) ; ligne1.tva manquant (attendu 18, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 150000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé)
- **test / t6_facture_libelles_differents.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu Doit)
- **test / t7_devis_colonnes_espaces.pdf — Modèle seul, proposition brute** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi)
- **test / t7_devis_colonnes_espaces.pdf — Modèle seul + garde-fou** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi, signalé)
- **test / t7_devis_colonnes_espaces.pdf — Hybride (application)** : fournisseur faux (attendu BTP CONSEIL Ingénierie, obtenu BTP CONSEIL Ingénierie — Godomey, Abomey-Calavi, signalé)
- **test / t8_facture_format_cible.pdf — Modèle seul, proposition brute** : conditions invente (attendu None, obtenu TVA incluse. Frais de port inclus. Paiement dans les 30 jours après réception du bon de commande.) ; ligne1.prix_unitaire manquant (attendu 24500, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 62000, obtenu None, signalé) ; ligne3.prix_unitaire manquant (attendu 18000, obtenu None, signalé)
- **test / t8_facture_format_cible.pdf — Modèle seul + garde-fou** : ligne1.prix_unitaire manquant (attendu 24500, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 62000, obtenu None, signalé) ; ligne3.prix_unitaire manquant (attendu 18000, obtenu None, signalé)
- **test / t9_facture_remise_conditions.pdf — Modèle seul, proposition brute** : ligne1.designation manquant (attendu Abonnement électricité — mensuel, obtenu None, signalé) ; ligne1.quantite manquant (attendu 2, obtenu None, signalé) ; ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne1.tva manquant (attendu 9, obtenu None, signalé) ; ligne1.remise manquant (attendu 10, obtenu None, signalé) ; ligne2.designation manquant (attendu Session de formation (jour), obtenu None, signalé) ; ligne2.quantite manquant (attendu 1, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé) ; ligne en trop invente (attendu None, obtenu 2) ; ligne en trop invente (attendu None, obtenu 1)
- **test / t9_facture_remise_conditions.pdf — Modèle seul + garde-fou** : ligne1.designation manquant (attendu Abonnement électricité — mensuel, obtenu None, signalé) ; ligne1.quantite manquant (attendu 2, obtenu None, signalé) ; ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne1.tva manquant (attendu 9, obtenu None, signalé) ; ligne1.remise manquant (attendu 10, obtenu None, signalé) ; ligne2.designation manquant (attendu Session de formation (jour), obtenu None, signalé) ; ligne2.quantite manquant (attendu 1, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé) ; ligne en trop invente (attendu None, obtenu 2, signalé) ; ligne en trop invente (attendu None, obtenu 1, signalé)
- **test / t9_facture_remise_conditions.pdf — Hybride (application)** : ligne1.designation manquant (attendu Abonnement électricité — mensuel, obtenu None, signalé) ; ligne1.quantite manquant (attendu 2, obtenu None, signalé) ; ligne1.prix_unitaire manquant (attendu 340000, obtenu None, signalé) ; ligne1.tva manquant (attendu 9, obtenu None, signalé) ; ligne1.remise manquant (attendu 10, obtenu None, signalé) ; ligne2.designation manquant (attendu Session de formation (jour), obtenu None, signalé) ; ligne2.quantite manquant (attendu 1, obtenu None, signalé) ; ligne2.prix_unitaire manquant (attendu 200000, obtenu None, signalé) ; ligne2.tva manquant (attendu 18, obtenu None, signalé) ; ligne en trop invente (attendu None, obtenu 2, signalé) ; ligne en trop invente (attendu None, obtenu 1, signalé)

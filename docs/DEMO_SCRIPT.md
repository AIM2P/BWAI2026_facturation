# Script vidéo — NOVA FACTURE (2 min 55 ; le TDR demande 2 à 3 minutes)

Message à faire passer : **l'outil prépare la facture et repère les erreurs ; l'IA ne sert que là où les règles échouent, sous contrôle ; chaque rôle ne fait que ce qu'il a le droit de faire ; l'humain décide ; tout est tracé.**
Numéros et montants vérifiés en rejouant ce parcours sur une base neuve le 25/11/2026 (`docs/captures/parcours.json`).

## Avant d'enregistrer (10 min)

1. **Base neuve** (sinon les numéros diffèrent) : arrêter le serveur (Ctrl+C), `.\reinitialiser.ps1`, puis `.\lancer.ps1`.
2. **Démarrer Ollama** (icône de la barre des tâches, ou `ollama list`) ; dans Paramètres, vérifier « qwen2.5:3b · prêt ».
   Faire un import à blanc d'un document du corpus **avant** la réinitialisation finale : le premier appel charge le modèle.
3. Navigateur à environ 1440 × 900, zoom 100 %, autres onglets et notifications fermés. Explorateur ouvert sur `data\demo_pdfs\` (et `data\corpus_ia\test\`).
4. Comptes de test (README) : `koffi` (saisie) puis `awa` (approbation).
5. OBS Studio, 1080p, 30 i/s, micro testé. **Une répétition à blanc**, puis `.\reinitialiser.ps1` avant la prise définitive.
6. Les jours de retard des relances dépendent de la date (41 j le 25/11/2026) : dire le chiffre affiché.

## Déroulé

| Temps | À l'écran (actions) | Voix off |
|---|---|---|
| **0:00–0:12** | Écran de connexion → se connecter comme **koffi**. En bas à gauche : « Koffi Mensah — Saisie (comptable) ». Tableau de bord. | « Dans une PME, devis et factures sont ressaisis à la main : erreurs de prix, de TVA, doublons, livraisons incomplètes facturées. NOVA FACTURE prépare la facture, repère les erreurs, et chacun n'agit que selon son rôle. Koffi saisit. » |
| **0:12–0:24** | **Documents** → glisser `2_facture_globaloffice_anomalies.pdf`, puis **le même fichier** : bandeau « déjà importé : le dossier existant est réutilisé (aucun doublon créé) ». | « J'importe la facture. Tout reste sur ce poste. Si je l'importe deux fois, aucun doublon. » |
| **0:24–0:48** | **« Vérifier l'extraction »** : le PDF à gauche, les champs à droite avec « Source p.1 : « … » ». Pointer : prix **510 000** incohérent (« écart de 20,0 % »), **remise 5 %** lue, TVA **9 %** incohérente (« Taux catalogue : 18 % »), échéance absente. Corriger la TVA → **18**, saisir l'échéance **21/12/2026**. Totaux : TTC recalculé **2 736 774 FCFA** (le total imprimé reste « Incohérent »). **« Valider et créer la facture »** → **PROV-00012**. | « Chaque valeur montre la ligne du document dont elle vient. Le code compare au catalogue : bureau 20 % trop cher, TVA à 9 % au lieu de 18. La remise de 5 % est appliquée avant la TVA. Je corrige ; les totaux sont recalculés par le code, jamais lus sur le papier. » |
| **0:48–1:05** | Sur PROV-00012 : **« Rattacher un bon de livraison (PDF) »** → `2b_bon_livraison_globaloffice.pdf`. Tableau : Bureau **4 facturés / 3 livrés** → « Écart : bloque l'approbation ». **« Modifier »** → quantité du bureau **3** → **« Enregistrer et soumettre à validation »** → « Conforme », TTC **2 134 974 FCFA**. Montrer qu'il n'y a **pas de bouton « Approuver »** pour Koffi. | « Le bon de livraison dit 3 bureaux livrés sur 4 : l'outil bloque. On ne facture que ce qui est livré. Koffi corrige, mais il ne peut pas approuver : ce n'est pas son rôle. » |
| **1:05–1:12** | Se déconnecter (icône en bas à gauche) → se connecter comme **awa** (« Approbation (responsable) »). | « Awa, la responsable, prend le relais. » |
| **1:12–1:24** | Factures → **PROV-00012** → **« Approuver »** : bandeau rouge « Approbation refusée : 2 anomalie(s) bloquante(s) à traiter d'abord — Prix hors tolérance catalogue ; Total TTC du document incohérent. » | « Le serveur recontrôle tout avant d'approuver, et refuse : deux anomalies n'ont pas été examinées. » |
| **1:24–1:36** | **Anomalies** : sur PROV-00012, **« Accepter »** « Prix hors tolérance catalogue », puis « Total TTC du document incohérent ». | « Le prix est justifié, c'est un nouveau modèle : Awa l'accepte, et c'est journalisé à son nom. Une anomalie critique, elle, ne pourrait pas être acceptée : il faudrait corriger la donnée. » |
| **1:36–1:54** | Retour à la facture → **« Approuver »** → choisir **WhatsApp** → **« Émettre (simulé) »** : **FAC-2026-00005** (« ex-PROV-00012 »), bandeau « émise (simulation) par WhatsApp à +229 01 23 61 22 87. Aucun envoi réel. » Montrer la carte « Envoi simulé » et la référence **MOMO-FICTIF-FAC-2026-00005** marquée fictive. | « Chaque décision porte sur une version précise : si quelqu'un avait modifié la facture entre-temps, l'approbation serait refusée. À l'émission, le numéro définitif est attribué une seule fois, et l'envoi par WhatsApp est simulé, avec une référence mobile money fictive. » |
| **1:54–2:10** | **« Établir un avoir »** → ligne Bureau : **1** ; motif « 1 bureau livré endommagé » ; aperçu **−601 800 FCFA** → **« Émettre l'avoir (simulé) »** : **AV-2026-00001**. Revenir à la facture : **Reste dû 1 533 174 FCFA** ; montrer le bouton « Facture rectificative ». | « Une facture émise ne se modifie plus : on la corrige par un avoir, avec un motif. Si elle devait être refaite, une facture rectificative liée repasserait par le même circuit. » |
| **2:10–2:30** | **Documents** → glisser `data\corpus_ia\test\t3_commande_whatsapp.pdf` (≈ 25 s : **couper au montage**). **« Vérifier l'extraction »** : bandeau « règles + modèle local qwen2.5:3b (…) », champs en orange « Repéré par le modèle local dans le document — à confirmer », échéance « Calculée par le code à partir des conditions de paiement ». La réponse du modèle varie d'un import à l'autre : montrer ce qui s'affiche. Ne pas créer la facture. | « Ce bon de commande arrive par WhatsApp, dans un format que nos règles ne lisent pas. Un petit modèle d'IA, sur ce portable et sans Internet, repère les champs. Le code vérifie que chaque nombre est bien écrit dans le message, sinon il l'écarte, et tout reste à confirmer. Sur nos 9 documents de test, on passe de 68 à plus de 120 champs justes sur 144, sans aucune valeur inventée retenue. » |
| **2:30–2:45** | **Relances** : FAC-2026-00001, **niveau 3, 41 j** → **« Approuver la relance (envoi simulé) »**. Puis **Historique et audit** : faire défiler (accès refusé à Koffi, refus d'approbation, acceptations, émission WhatsApp, rejeu ignoré, avoir). | « Les impayés sont relancés selon le retard, après approbation. Et chaque action, y compris les refus et les accès refusés, est inscrite dans un journal non modifiable. » |
| **2:45–2:55** | Revenir au **Tableau de bord**. | « L'outil prépare, le code vérifie et calcule, l'humain décide selon son rôle, et tout est tracé. Gratuit, local, prêt pour un essai encadré avec une vraie PME. » |

## À ne pas dire (le rapport ne le démontre pas)

- « L'IA lit n'importe quelle facture » : mesuré sur 9 documents de test rédigés par l'équipe (124 à 132 champs justes sur 144 selon l'exécution, le reste signalé) ; aucune vraie facture testée.
- « Nous faisons gagner X % de temps » : la comparaison avec une saisie manuelle n'a pas encore été mesurée.
- « Conforme à la DGI » : le taux de 18 % et l'exigence MECeF sont des paramètres à confirmer.
- « Sécurisé pour la production » : comptes de démonstration, pas de HTTPS.

## Plan B

- **Si l'import échoue** : vérifier que le terminal du serveur est ouvert. Sinon, montrer « Maintenance parc informatique 2027 » (déjà en attente, sans anomalie) pour approbation et émission, et « Mobilier de bureau — nouveau siège » pour le refus d'approbation.
- **Si Ollama ne répond pas** : la séquence IA affiche « modèle local non utilisé » ; la couper (la vidéo fait alors 2:35).
- **Si le temps dépasse 3:00** : couper les relances (2:30–2:45) et terminer sur le journal d'audit.
- Garder une **prise de secours** enregistrée la veille.

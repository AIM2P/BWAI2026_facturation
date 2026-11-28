# Questions probables du jury — réponses courtes et vérifiables

Chaque réponse renvoie à une preuve du dépôt. Ne rien affirmer au-delà.

**1. Où est l'IA ?**
Un modèle local (`qwen2.5:3b` via Ollama, sur CPU, hors ligne) complète l'extraction quand les règles ne reconnaissent pas
la mise en forme. Il propose ; le code vérifie que chaque date, nombre ou condition de paiement est écrit dans le document,
sinon il l'écarte ; tout reste « à vérifier ». Preuve : `docs/RESULTATS_IA.md`, fiche IA (annexe A du rapport).

**2. Est-ce que ça marche sur une vraie facture ?**
Pas encore mesuré : le corpus (13 documents) est fictif et rédigé par l'équipe. Sur 9 documents de test dans d'autres
mises en forme, l'hybride lit 124 à 132 champs sur 144 (règles seules : 68), sans valeur inventée retenue. Étape suivante :
30 à 50 vraies pièces annotées par un tiers (rapport, § 7).

**3. Pourquoi ne pas tout confier au modèle ?**
Parce qu'il se trompe et varie : 6 valeurs inventées par exécution, réponses différentes pour 5 documents sur 9 malgré une
température nulle, environ 28 s par document. Les règles sont exactes et instantanées sur un format connu (40/40).

**4. Combien de temps faites-vous gagner ?**
Non mesuré à ce jour (protocole écrit au § 5 du rapport). Nous ne revendiquons aucun gain.
*(Si la mesure a été faite : citer les chiffres du tableau du § 5 et préciser une seule personne, trois documents.)*

**5. Comment évitez-vous les erreurs de montant ?**
Le serveur recalcule tout en `Decimal` (base, remise avant TVA, arrondi à l'unité, TVA par ligne) ; le total imprimé n'est
qu'un point de contrôle. Preuve : `src/calculations.py`, `tests/test_calculations.py`.

**6. Que se passe-t-il si deux personnes valident en même temps ?**
Chaque facture a une version ; une approbation, un rejet ou une émission sur une version périmée est refusé et journalisé.
Une seule émission, un seul numéro. Preuve : `tests/test_tdr_socle.py` (fils simultanés).

**7. Et si on clique deux fois sur « Émettre » ou si le réseau rejoue la requête ?**
Même numéro, aucun second envoi ; l'avoir est protégé par une clé d'idempotence. Le journal note « rejeu ignoré ».

**8. Comment corrige-t-on une facture déjà émise ?**
Jamais directement (trigger SQL) : avoir lié avec motif, puis facture rectificative si nécessaire, qui repasse par les
contrôles et l'approbation.

**9. Quantités livrées différentes des quantités commandées ?**
Le bon de livraison est comparé à la facture ; un écart bloque l'approbation jusqu'à correction ou justification par
l'approbateur (test T09).

**10. Qui peut faire quoi ?**
Trois rôles vérifiés par le serveur : lecture, saisie, approbation. Accepter une anomalie, approuver, émettre, établir un
avoir : approbation uniquement. Option « quatre yeux ». Mots de passe hachés, session HttpOnly, échecs journalisés.

**11. Les données sortent-elles du poste ?**
Non : serveur, base et modèle tournent localement ; envois (courriel, SMS, WhatsApp) et paiements mobile money simulés,
références marquées fictives. Fonctionne sans connexion.

**12. Et la conformité fiscale (TVA 18 %, MECeF) ?**
Paramètres à confirmer auprès du Code général des impôts ; aucune affirmation de conformité. L'absence de code MECeF est
signalée comme anomalie mineure.

**13. Combien ça coûte ?**
0 € de logiciel (tout est libre et local), hors matériel et temps humain. En production : hébergement, sécurisation,
maintenance, et licence à revoir pour PyMuPDF (AGPL) et pour le modèle (Qwen Research, non commercial).

**14. Qu'avez-vous appris en évaluant l'IA ?**
Que le garde-fou doit être testé sur des données qu'on n'a pas vues : deux défauts (conditions de paiement inventées) ont
été trouvés sur le jeu de test, corrigés et déclarés ; les résultats ont été rejoués sur les mêmes réponses du modèle.

**15. Comment reproduire vos résultats ?**
`python -m pytest -q` (81 tests), `python -m scripts.evaluate`, `python -m scripts.evaluate_ia --rejouer docs/resultats_ia.json`
(sans Ollama), `python -m scripts.test_interface` (parcours complet par l'interface).

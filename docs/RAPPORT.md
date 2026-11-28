# NOVA FACTURE — Préparation assistée des factures, décision humaine

**BWAI 2026 · Cas pratique 2 : automatisation de la facturation**<br>
Équipe : *[nom de l'équipe et membres à compléter]* · 26 novembre 2026 · Code, tests et données : dépôt du projet (`README.md`)

> L'extraction propose. Le code vérifie et calcule. L'humain corrige et décide. Le système journalise.
> Aucun montant ne dépend d'une sortie libre de modèle ; aucune facture, aucun paiement, aucun message n'est réellement envoyé.

## 1. Problème et utilisateurs

Dans une PME, un devis accepté ou une facture fournisseur reçue en PDF est ressaisi à la main dans l'outil de facturation. Cette ressaisie coûte du temps et produit des erreurs coûteuses : prix différent du tarif convenu, taux de TVA erroné, total imprimé qui ne correspond pas aux lignes, même pièce enregistrée deux fois, facture émise sans contrôle, impayés relancés trop tard ou pas du tout.

**Utilisateurs visés.** La personne qui saisit et vérifie (rôle *saisie* : comptable, assistant·e de gestion), la personne qui approuve et émet (rôle *approbation*) et une personne qui consulte (rôle *lecture*, audit). Trois comptes de test fictifs sont fournis.

**Périmètre retenu pour 48 h.** Devis et factures **PDF contenant du texte**, données **100 % fictives** (PME béninoises), émission, avoirs et relances **simulés**. Un modèle de langue local complète l'extraction quand les règles échouent ; les PDF scannés (OCR) sont branchés en option mais non évalués (§ 4).

## 2. Solution et parcours

Le parcours suit le document de son import à son archivage ; chaque étape où l'humain décide est marquée ✋.

1. **Import** du PDF. Empreinte SHA-256 : le même fichier importé deux fois réutilise le dossier existant.
2. **Extraction** du texte (PyMuPDF), puis des champs (numéro, dates, conditions de paiement, client, fournisseur, lignes avec quantité, prix, remise et TVA, totaux imprimés) par des **règles**. Si la mise en forme n'est pas reconnue, un **modèle local** complète uniquement ce qui manque ; une date, un nombre ou une condition de paiement qu'il propose n'est repris que s'il est écrit dans le document. Chaque valeur garde **l'extrait et la page** dont elle provient ; une valeur absente reste vide et signalée, jamais devinée. Une échéance non écrite peut être **calculée** à partir des conditions (« 30 jours fin de mois ») et reste à confirmer.
3. **Contrôles** : chaque champ reçoit un niveau *validé / à vérifier / incohérent* par comparaison au référentiel clients, fournisseurs et produits, et au recalcul des totaux.
4. ✋ **Correction** des champs signalés, à côté du document source (figure 1), puis création de la facture avec un **numéro provisoire** (`PROV-…`).
5. ✋ **Bon de livraison** (facultatif) : les quantités livrées sont comparées aux quantités facturées ; un écart bloque l'approbation jusqu'à résolution.
6. ✋ **Approbation** (rôle approbation). Le serveur recontrôle la facture et **refuse** tant qu'une anomalie critique n'est pas corrigée, qu'une anomalie majeure n'a pas été examinée, ou si la facture a été modifiée entre-temps par quelqu'un d'autre.
7. **Émission simulée** sur le canal choisi (courriel, SMS ou WhatsApp) : **numéro définitif** `FAC-AAAA-NNNNN` attribué dans une transaction, référence mobile money **fictive** ; la facture devient immuable (figure 2).
8. ✋ **Avoir** si une facture émise doit être corrigée (document distinct `AV-…`, motif obligatoire), puis, si nécessaire, **facture rectificative** liée ; **règlements** simulés.
9. ✋ **Relances** des factures échues (J+1, J+15, J+30) : brouillon modifiable, approbation obligatoire, envoi simulé.
10. **Journal d'audit** de chaque action, refus compris, avec son auteur et son résultat (figure 3).

<div class="figure"><table class="fig"><tr>
<td style="width:56%"><img src="captures/fig1a_document_source.png" alt="Document source"></td>
<td style="width:44%"><img src="captures/fig1b_extraction.png" alt="Colonne de vérification de l'extraction"></td>
</tr></table>
<p class="caption">Figure 1 — À gauche, le document source <code>2_facture_globaloffice_anomalies.pdf</code> (rendu de la page). À droite, la colonne de vérification (en-tête, puis ligne « papier ») : chaque champ affiche sa source ; l'échéance absente est à vérifier ; la remise de 5 % est lue et appliquée avant TVA ; la TVA de 9 % est incohérente avec le catalogue (18 %). La ligne « bureau » (non montrée) porte un prix incohérent (510 000 FCFA, catalogue 425 000, écart 20 %).</p></div>

<div class="figure"><table class="fig2"><tr><td style="width:53%"><img src="captures/fig2_facture_avoir.png" alt="Facture émise avec avoir et bon de livraison"></td><td style="width:47%"><img src="captures/fig3_audit.png" alt="Journal d'audit"></td></tr></table>
<p class="caption"><b>Figure 2 (à gauche)</b> — En bas, avant correction : le bon de livraison BL-GO-8821 indique 3 bureaux livrés pour 4 facturés, ce qui bloque l'approbation. En haut, après correction par le rôle saisie (TVA 18 %, échéance, 3 bureaux) et examen des deux anomalies majeures par le rôle approbation : facture émise sous le numéro définitif FAC-2026-00005 (ex-PROV-00012), envoi simulé par WhatsApp avec une référence mobile money fictive ; un avoir partiel AV-2026-00001 (−601 800 FCFA, « 1 bureau livré endommagé ») ramène le reste dû à 1 533 174 FCFA. <b>Figure 3 (à droite)</b> — Journal d'audit du parcours de la figure 2 (le plus récent en haut ; colonne date retirée). Lu de bas en haut : tentative d'approbation par le rôle saisie, refusée (« Accès refusé », échec) → correction de la quantité par Koffi Mensah → écart de livraison résolu → connexion d'Awa Traoré (approbation) → approbation refusée (2 anomalies bloquantes, échec) → deux acceptations justifiées → approbation → émission par WhatsApp → anomalie mineure acceptée à l'émission → second appel d'émission ignoré (aucun nouveau numéro, aucun second envoi) → avoir partiel.</p></div>

## 3. Architecture et choix techniques

**Composants** (versions testées) : interface **React 18.3 + Vite 5.4 + Tailwind 3.4** (maquette conçue avec Bolt) ; API **FastAPI 0.165** (Uvicorn 0.54) sous **Python 3.14** ; base **SQLite 3.50** (un seul fichier) ; extraction PDF **PyMuPDF 1.28** ; génération PDF **ReportLab 5.1** ; validation **Pydantic 2.14** ; tests **pytest 9.1**. Le serveur sert l'API et l'interface compilée sur une même adresse locale : la démo se lance en une commande (`lancer.ps1`) et fonctionne hors ligne.

**Flux.** Interface → `/api/*` → service métier (`src/invoice_service.py`) → SQLite. L'interface ne calcule rien qui fasse foi : elle affiche l'état renvoyé par le serveur et lui transmet les décisions.

**Pourquoi ces choix.**

- **Règles d'abord, IA ciblée ensuite** : sur un format connu, les règles sont exactes, explicables et instantanées (quelques ms). Le modèle local (`qwen2.5:3b` via Ollama, CPU) n'est appelé que pour ce qu'elles n'ont pas lu, car il demande environ 30 s par document. Il propose, le code vérifie, l'humain confirme.
- **`Decimal` et arrondi explicite** : base arrondie à l'unité (le FCFA n'a pas de centimes), remise arrondie puis déduite avant la TVA, TVA calculée ligne par ligne, TTC = HT + TVA. Le total imprimé sur le document sert seulement de point de contrôle.
- **Local et gratuit** : aucune donnée ne quitte le poste ; aucun service payant dans le chemin critique.

**Statuts.** `brouillon → en_attente_validation → approuvee → emise`, ou `rejetee`. Toute modification d'une facture approuvée annule l'approbation.

**Idempotence, validations concurrentes et intégrité.**

- Même fichier importé deux fois : un seul dossier (empreinte SHA-256). Un document ne produit qu'une facture.
- Double clic ou appels simultanés sur « Émettre » : un seul numéro, un seul envoi simulé.
- Chaque écriture incrémente la **version** de la facture ; approuver, rejeter, émettre ou modifier une version périmée est **refusé** et journalisé (testé avec des requêtes concurrentes).
- Avoir : clé d'idempotence ; une seule facture rectificative ouverte par facture d'origine.
- Numéros définitifs attribués par compteur dans une transaction `BEGIN IMMEDIATE`, sous contrainte `UNIQUE`.

**Audit.** Le journal est écrit dans la même transaction que l'action. Des **triggers SQL** interdisent toute modification ou suppression du journal, ainsi que toute modification ou suppression d'une facture émise. Un refus d'approbation est lui-même journalisé, avec le résultat « échec ».

## 4. Contrôles, sécurité et limites

| Sévérité | Exemples de contrôles | Effet |
|---|---|---|
| **Critique** | client, date, quantité, prix ou lignes manquants ; remise invalide ; doublon (même n° source chez le même fournisseur) | bloque l'approbation ; ne peut être ni acceptée ni ignorée : seule la correction des données la lève |
| **Majeure** | client ou fournisseur inconnu ; prix hors tolérance (± 10 %) ; TVA différente du catalogue ; remise > 15 % ; total imprimé ≠ recalcul ; échéance absente, antérieure ou contraire aux conditions de paiement ; **quantité facturée ≠ livrée**, article non livré, client du bon de livraison différent | bloque tant qu'une personne habilitée (rôle approbation) ne l'a pas acceptée (justifiée) ou rejetée (fausse alerte), ou que la donnée n'est pas corrigée |
| **Mineure** | produit hors catalogue ; article livré non facturé ; code MECeF/DGI non détecté | information ; acceptée à l'émission, au nom de la personne qui émet |

Les contrôles sont rejoués à chaque création, modification, approbation et émission, et quand le référentiel change. Une anomalie déclarée « corrigée » alors qu'elle est toujours détectée est rouverte.

**Sécurité et maîtrise des actions.** Exécution locale, y compris le modèle (`127.0.0.1`) : aucune donnée ne quitte le poste, ce qui convient aussi à une connectivité faible. Connexion obligatoire : mots de passe hachés (PBKDF2), session en cookie HttpOnly, blocage après 5 échecs ; trois rôles vérifiés par le serveur (lecture, saisie, approbation) ; l'auteur journalisé est l'utilisateur de la session ; accès refusés et échecs de connexion journalisés ; option « quatre yeux » (l'approbateur doit différer de la personne qui a saisi). Fichier refusé s'il n'est pas un PDF ou dépasse 10 Mo. Aucun secret dans le code.

**Limites connues.**

1. Les règles ne lisent que le **format documenté** (une information par ligne, articles séparés par `|`) ; ailleurs, le modèle local complète, avec les erreurs mesurées au § 5 et environ 28 s par document. Sans Ollama, l'application reste sur les règles.
2. **OCR** (RapidOCR) des PDF scannés : branché avec repli automatique, **ni installé ni évalué**. Le modèle `qwen2.5:3b` est sous licence de recherche (usage non commercial ; annexe B).
3. **Français uniquement** ; formats de date `AAAA-MM-JJ` et `JJ/MM/AAAA`.
4. Taux de TVA standard de 18 % et exigence du code MECeF : **paramètres à confirmer** auprès du Code général des impôts du Bénin ; aucune affirmation fiscale n'est faite.
5. Le bon de livraison n'est lu que par règles (sinon saisie des quantités livrées). L'avoir crédite des quantités de lignes, pas un montant libre. Pas de HTTPS ni de gestion des comptes dans l'interface (démonstration locale).
6. Référentiel fictif (tiers à Cotonou, Porto-Novo, Parakou ; IFU inventés) : à remplacer par le référentiel réel de la PME pour un essai.

## 5. Protocole et résultats

Comme le demande le TDR, les résultats **métier** (règles, contrôles, calculs) et **IA** (modèle local) sont mesurés séparément. La vérité terrain est le contenu imprimé ; tout est rejouable (`python -m scripts.evaluate`, `python -m scripts.evaluate_ia`).

**Résultats métier — corpus.** Quatre documents fictifs.

- Trois sont au format ciblé : une facture conforme ; une facture comportant 5 anomalies volontaires et une remise, à laquelle on rattache un bon de livraison (3 bureaux livrés sur 4) ; un devis comportant un client inconnu, un article hors catalogue et une quantité manquante.
- Le quatrième est **hors format** : séparateurs `;` et montants suffixés « FCFA ».

Les anomalies attendues ont été annotées à la main.

| Mesure (règles seules) | Résultat |
|---|---|
| **Extraction** — champs exacts, format ciblé | **40 / 40** (remise comprise) |
| **Extraction** — champs exacts, document hors format | **5 / 9** : en-tête lu ; lignes non lues, laissées vides, rien d'inventé |
| **Contrôles métier** — anomalies attendues détectées | **10 / 10** (dont l'écart facturé / livré), aucune anomalie en trop |
| **Décision** — blocage correct (bloquer / laisser approuver) | **4 / 4** : seule la facture conforme est approuvable |
| **Calculs, cycle de vie, robustesse, accès** | **81 tests automatisés réussis** : T01–T12, remises, validations concurrentes (fils simultanés), livraison, rectificative, rôles et sessions, API HTTP de bout en bout, journal non modifiable, garde-fou de l'IA ; **parcours complet rejoué en cliquant l'interface : 17/17 étapes** |
| **Temps machine** — import + extraction + contrôles + création | médiane **4 à 5 ms** par document, maximum 6 ms (15 répétitions, i7-1355U) |

Le 40/40 prouve la conformité au format ciblé, **pas** la lecture de factures variées : hors format, les règles échouent sur les lignes, mais **en sécurité** (facture bloquée pour « aucune ligne », rien d'inventé).

**Résultats IA — jeu de test séparé** de 9 documents dans d'autres mises en forme (tableau en colonnes, montants à points, message WhatsApp transcrit, en-tête sur deux colonnes, remise et conditions de paiement…), 144 champs (protocole et erreurs : annexe A).

| Configuration (2 exécutions) | Champs corrects sur 144 | Valeurs inventées retenues | Erreurs non signalées | Champs à vérifier |
|---|---|---|---|---|
| Règles seules | 68 ; 68 | 0 ; 0 | 0 ; 0 | 20 |
| Modèle seul, proposition brute | 126 ; 114 | 6 ; 6 | — | — |
| **Hybride** (configuration de l'application) | **132 ; 124** | **0 ; 0** | **0 ; 0** | 82 ; 73 |

L'apport de l'IA est réel hors format : de 68 à 124–132 champs corrects. Le garde-fou a écarté les 6 valeurs inventées de chaque exécution (des conditions de paiement absentes du document ou prises sur une autre ligne), sans jamais retirer une valeur juste. Les champs restants sont manquants (laissés vides) ou faux, mais **tous signalés** à l'humain ; à la 2e exécution, 2 lignes parasites (signalées) ont été proposées. Cet apport a un prix : environ 28 s par document sur CPU (médiane), et 73 à 82 champs sur 144 à confirmer à la main. Malgré une température nulle, le modèle a répondu différemment pour 5 documents sur 9 d'une exécution à l'autre ; les règles, elles, sont identiques. **Limite de la séparation des jeux** : deux défauts du garde-fou sur les conditions de paiement ont été trouvés en analysant le jeu de test, puis corrigés ; les chiffres rejouent les mêmes réponses du modèle avec le garde-fou corrigé (annexe A). Les documents et leur vérité terrain ont été écrits par l'équipe : un corpus réel annoté par un tiers reste nécessaire.

**Référence manuelle — non encore mesurée.** Protocole :

1. Une personne non impliquée dans le développement saisit les 3 documents du format ciblé dans un tableur vierge, puis les traite dans NOVA FACTURE.
2. Le temps est chronométré du fichier ouvert à la facture prête à approuver.
3. On compte les erreurs de saisie, les anomalies repérées et les corrections faites.
4. L'ordre des deux méthodes est inversé d'un document à l'autre.

Résultats à reporter ici :

| Document | Temps manuel | Temps assisté | Erreurs manuelles | Anomalies repérées à la main / par l'outil |
|---|---|---|---|---|
| 1 | *à mesurer* | *à mesurer* | *à mesurer* | *à mesurer* |
| 2 | *à mesurer* | *à mesurer* | *à mesurer* | *à mesurer* |
| 3 | *à mesurer* | *à mesurer* | *à mesurer* | *à mesurer* |

Aucun gain de temps n'est revendiqué tant que cette mesure n'est pas faite. Avec une seule personne et trois documents, elle restera indicative.

## 6. Coûts estimatifs

**Coût logiciel du prototype : 0 €.** Tous les composants sont gratuits et s'exécutent localement (annexe B). Ce chiffre exclut le matériel (ordinateur portable i7, 16 Go), l'électricité et le temps humain. Une mise en service ajouterait des coûts non chiffrés ici, faute de devis :

- hébergement et sauvegardes ;
- sécurisation (authentification, chiffrement) ;
- maintenance et support ;
- accompagnement comptable ;
- intégration éventuelle à la plateforme officielle de facturation normalisée ;
- éventuelle licence commerciale de PyMuPDF (annexe B).

## 7. Suite possible

Une **expérimentation limitée** :

- **Cadre** : une PME volontaire, consentement écrit, durée de 4 à 6 semaines.
- **Données** : réelles mais **minimisées** (pseudonymisation des tiers), conservées localement.
- **Mise en œuvre** :
    1. Annoter 30 à 50 documents réels représentatifs et mesurer l'extraction ; décider sur cette base entre règles élargies, OCR et modèle local.
    2. Faire valider les règles fiscales et le paramétrage TVA, AIB et MECeF par un comptable ; étudier la conformité avec la facturation normalisée de la DGI.
    3. Relier les comptes à l'annuaire de la PME (rôles déjà en place), activer HTTPS, les sauvegardes et le chiffrement de la base.
    4. Suivre chaque semaine les erreurs : faux blocages, anomalies manquées, corrections humaines par document, temps de traitement.
- **Garde-fous maintenus** : l'émission reste soumise à une approbation humaine, et l'outil s'arrête au moindre doute sur un montant.

---

## Annexe A — Fiche IA

| Élément | Déclaration |
|---|---|
| Modèle et version | `qwen2.5:3b` (Qwen2.5-3B-Instruct, quantification Q4_K_M, empreinte `357c53fb659c`), servi localement par Ollama 0.40.14 sur CPU (100 % CPU, contexte 4 096 jetons), température 0, graine fixe. Pré-entraîné, **aucun entraînement ni ajustement** par l'équipe. Licence Qwen Research (non commerciale). |
| Tâche | Repérer dans le texte d'un PDF les champs que les règles n'ont pas lus : numéro, dates, conditions de paiement, client, fournisseur, lignes (quantité, prix, remise, TVA). Le modèle ne calcule rien et ne décide rien. Il n'est appelé (mode `hybride`, par défaut) que si les règles n'ont lu aucune ligne ou un champ essentiel, et ne complète que ces champs. |
| Données et séparation des jeux | 13 documents fictifs (`data/corpus_ia/`). **Dev** (4) : les 3 PDF de démo et le document hors format, utilisés pour écrire les règles, le prompt et le garde-fou. **Test** (9) : d'autres mises en forme, écrites avant la première exécution du modèle sur elles (le 9e, avec remise et conditions de paiement, ajouté avec ces fonctions). Vérité terrain : ce qui est imprimé ; une valeur non imprimée doit rester vide. **Écart à la séparation** : le garde-fou des conditions de paiement a été corrigé deux fois après analyse du jeu de test (voir « Erreurs observées »). |
| Méthode d'évaluation | Champ par champ (6 d'en-tête + 5 par ligne, 144 champs en test), lignes appariées par désignation. Catégories : correct, manquant, faux, inventé, erreur non signalée (fausse mais présentée « validée »). Quatre configurations sur les mêmes documents : règles, modèle brut, modèle + garde-fou, hybride. Les réponses du modèle sont enregistrées : `python -m scripts.evaluate_ia --rejouer <fichier>` recalcule garde-fou et notation sans Ollama (résultats exactement reproductibles). Détail : `docs/RESULTATS_IA.md`, `docs/RESULTATS_IA_execution1.md`. |
| Résultats (jeu test, 2 exécutions) | Hybride : **132 puis 124/144** corrects (règles seules : 68/144), **0 valeur inventée retenue, 0 erreur non signalée**, 82 puis 73 champs à confirmer, 2 lignes parasites signalées à la 2e exécution. Modèle brut : 126 puis 114/144, 6 valeurs inventées à chaque exécution. Le garde-fou n'a retiré aucune valeur juste. Temps du modèle : médiane 28 s, maximum 46 s par document. Jeu dev : hybride 59/59, modèle appelé pour 1 document sur 4. Réponses différentes pour 5 documents sur 9 d'une exécution à l'autre malgré la température nulle. |
| Erreurs observées | **Conditions de paiement inventées** : avec un exemple dans le prompt, le modèle le recopiait sur 5 documents qui n'en portaient pas ; sans exemple, il y plaçait une autre ligne (en-tête de tableau, pied de page, « Doit », phrase sans délai). Corrigé : exemple retiré, et une condition n'est reprise que si elle est écrite, s'interprète comme un délai et figure sur une ligne qui parle de paiement. Autres erreurs, toutes signalées : prix non rendus (tableau en colonnes, montants « 425.000 F CFA »), désignation préfixée de la quantité (« 3 x Bureau… ») ou tronquée, fournisseur suivi de son adresse, client non trouvé (en-tête sur deux colonnes, message WhatsApp), champs décalés d'une colonne (désignation « 2 »). |
| Seuils de revue humaine | Toute valeur issue du modèle est « à vérifier », jamais validée d'office. Une date, un nombre ou une condition de paiement n'est repris que s'il figure dans le document (dans la ligne de l'article pour quantité, prix et remise) ; sinon il est écarté et la raison est affichée. Un texte non retrouvé tel quel est signalé. Une échéance déduite des conditions est calculée par le code et marquée « calculée, à confirmer ». Les anomalies, le blocage de l'approbation et la validation humaine s'appliquent ensuite comme pour les règles. |
| Limites | Corpus petit et rédigé par l'équipe (pas de vraies factures, pas d'annotation par un tiers) ; séparation dev/test entamée pour les conditions de paiement. Environ 28 s par document sur CPU, résultats variables d'une exécution à l'autre. Contexte de 4 096 jetons (documents d'une page). PDF scannés non couverts (OCR non évalué). Français uniquement. Pour un usage commercial, changer de modèle (Qwen2.5-1.5B ou 7B, Apache-2.0) et refaire l'évaluation. |
| Relances | Gabarits déterministes ; si un modèle rédige, le texte est rejeté s'il ne contient pas le montant exact. Approbation humaine, envoi simulé. |
| Outils d'IA utilisés pendant le développement | *[à confirmer par l'équipe]* ChatGPT et Gemini (cadrage, recherche, planification), Claude (assistance à l'écriture du code et de la documentation). Le code produit est couvert par les 81 tests automatisés et a été relu. |

<div style="break-before: page; page-break-before: always"></div>

## Annexe B — Composants et licences (à vérifier sur les fiches officielles avant la remise)

| Composant | Version | Licence |
|---|---|---|
| FastAPI / Starlette / Uvicorn | 0.165.0 / 1.10.0 / 0.54.0 | MIT / BSD-3 / BSD-3 |
| Pydantic · python-multipart | 2.14.4 · 0.0.34 | MIT · Apache-2.0 |
| **PyMuPDF** | 1.28.2 | **AGPL-3.0** ou licence commerciale : à revoir avant toute diffusion en service hébergé (alternatives : pypdf, BSD ; pdfplumber, MIT) |
| ReportLab (édition libre) | 5.1.0 | BSD |
| SQLite | 3.50.4 | domaine public |
| pytest · httpx | 9.1.1 · 0.28.1 | MIT · BSD-3 |
| React · React Router · Recharts | 18.3.1 · 7.18.6 · 3.11.1 | MIT |
| Vite · Tailwind CSS · TypeScript · lucide-react | 5.4.8 · 3.4.17 · 5.6.3 · 0.446.0 | MIT · MIT · Apache-2.0 · ISC |
| Ollama (serveur de modèle local, facultatif) | 0.40.14 | MIT |
| **Modèle `qwen2.5:3b`** (Qwen2.5-3B-Instruct, GGUF Q4_K_M, empreinte `357c53fb659c`) | — | **Qwen Research License** : usage non commercial. Pour un usage commercial, passer à Qwen2.5-1.5B ou 7B (Apache-2.0) et refaire l'évaluation |
| Markdown (génération du rapport) | 3.11.3 | BSD-3 |
| Maquette d'interface (composant préexistant) | — | générée avec Bolt puis reprise et connectée à l'API par l'équipe |
| **Code du prototype** | 1.0.0 | **MIT** (fichier `LICENSE`) |

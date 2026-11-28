# Plan de tests et protocole d'évaluation

## Tests métier obligatoires

| ID | Scénario | Résultat attendu |
|---|---|---|
| T01 | Devis valide, client et articles connus | Brouillon calculé correctement |
| T02 | Client inconnu | Validation bloquée, revue demandée |
| T03 | Article inconnu | Ligne signalée, validation bloquée |
| T04 | Quantité manquante | Valeur null, blocage |
| T05 | Prix unitaire absent | Valeur null, blocage |
| T06 | Prix hors tolérance du référentiel | Alerte de revue humaine |
| T07 | Même PDF importé deux fois | Un seul dossier source |
| T08 | Total extrait différent du total recalculé | Écart affiché |
| T09 | Quantité livrée différente de la quantité commandée | Blocage jusqu'à résolution (bon de livraison rattaché : `tests/test_tdr_socle.py`) |
| T10 | Double clic sur émission | Un seul numéro et une seule émission |
| T11 | Redémarrage après brouillon | État restauré |
| T12 | Modification après émission | Refus ; correction via avoir lié |

## Calculs
- Utiliser `Decimal`, jamais `float`, pour les montants.
- Définir explicitement la règle d'arrondi.
- Définir si la remise s'applique avant ou après taxe.
- Le taux de taxe est un paramètre de démonstration, pas une affirmation sur la fiscalité béninoise.
- Vérifier chaque sous-total, remise, base taxable, taxe et total.

## Mesures
Sur un corpus de démonstration documenté :
- Exactitude champ par champ : champs correctement extraits / champs évalués.
- Précision et rappel des anomalies si les annotations de référence existent.
- Taux de documents bloqués à juste titre.
- Taux de faux blocages.
- Temps moyen de traitement assisté.
- Temps moyen de saisie manuelle sur les mêmes documents.
- Nombre de corrections humaines par document.

Ne pas présenter un score IA sans préciser le nombre de documents, la méthode d'annotation et les champs évalués. Séparer :
1. qualité de l'extraction IA ;
2. exactitude des calculs métier ;
3. gain de temps observé.

## Référence manuelle
Demander à une personne de saisir les mêmes documents dans un tableur vierge, chronométrer et compter les erreurs. Répéter sur les mêmes documents et publier la méthode. Si une seule personne est disponible, le signaler comme limite.

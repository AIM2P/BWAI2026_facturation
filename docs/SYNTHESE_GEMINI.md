# Synthèse du travail Gemini (source : docs/sources/Solutions et Roadmap BWAI 2026.docx)

## Contexte
- BWAI 2026 = Benin Workshop on AI, IFRI-UAC, 23–27 nov. 2026. Aucun règlement de hackathon public trouvé par Gemini : se baser sur le TDR reçu.
- Critères observés dans des compétitions voisines : problème local vérifiable, prototype fonctionnel, dépôt documenté, vidéo de secours, souveraineté des données, fonctionnement hors ligne.

## État de l'art (déclaré par Gemini, à revérifier avant citation)
Aucune solution open source Python unifiée OCR → conformité fiscale béninoise → facture PDF → relances. Briques isolées : connecteurs e-MECeF (Node/Java/PHP), logiciels PHP de facturation, bots de relance. Ceilow = SaaS propriétaire de notes de frais.
Pièges de licence : Qwen2.5-3B (Research License) ; RapidOCRLite v5 (OpenRAIL-M modifiée) ; Invoice Ninja (Elastic 2.0), Akaunting (BSL).

## Ce qui a été intégré (fusion)
| Apport Gemini | Où | Adaptation |
|---|---|---|
| Contrôle TVA 18 % / AIB / MECeF | `src/fiscal_benin.py` | Réécrit en Decimal, paramètres marqués « à confirmer au CGI » |
| Extraction regex IFU/MECeF/montants | `src/extractor.py` | Decimal-compatible, regex sans débordement de ligne |
| OCR local | `src/ocr_pipeline.py` | Optionnel, import différé ; classe `RapidOCR` (pas `TextSystem`) ; Python < 3.13 |
| Relances N1/N2/N3 | `src/dunning.py` + onglet 5 | Decimal, garde-fou : montant exact exigé dans le texte LLM, sinon gabarit ; approbation humaine journalisée |
| Créances impayées | table `receivables` | Persistées, idempotentes, auditées |

## Écarts volontaires
- `float` pour les montants (Gemini) → `Decimal` (règle d'or du jury).
- WeasyPrint (dépendances GTK lourdes sous Windows) → ReportLab conservé.
- Paquet `rapidocr-onnxruntime` non installable sous Python 3.14 → OCR optionnel.
- GLiNER non retenu dans le chemin critique (modèle à télécharger, gain faible vs regex).
- Le « code MECeF » est uniquement contrôlé en présence ; aucun appel réel à l'API DGI/SyGMEF.

## Pitch (3 min) suggéré
Problème PME béninoises (saisie, erreurs TVA/MECeF, impayés) → démo : devis PDF → extraction avec sources → blocages → brouillon → validation humaine → numéro unique → audit → audit fiscal d'une pièce → relance graduée validée.

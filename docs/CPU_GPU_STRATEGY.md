# Stratégie matérielle — CPU local + GPU distant facultatif

## Décision
Le prototype de jury doit fonctionner entièrement sur CPU, hors connexion après installation et téléchargement des dépendances/modèles. Aucun GPU local ou cloud ne doit être requis au lancement.

## Inférence locale
- Commencer par Qwen2.5-1.5B-Instruct quantifié en GGUF Q4_K_M.
- Lancer via Ollama ou llama.cpp.
- Limiter le contexte et la longueur de sortie : extraction JSON courte, un document à la fois.
- Vérifier l'utilisation CPU avec `ollama ps`.
- Si les performances sont insuffisantes, essayer un modèle encore plus petit ou un parseur ciblé, et mesurer le compromis précision/latence.
- Ne pas promettre un temps de réponse avant d'avoir mesuré sur le laptop réel.

### Commandes Ollama
```powershell
ollama pull qwen2.5:1.5b
ollama run qwen2.5:1.5b
ollama ps
```

## GPU distant
Utiliser Kaggle Notebooks ou Google Colab gratuit seulement pour :
- comparer plusieurs modèles ;
- tester un fine-tuning LoRA/QLoRA sur un corpus d'exemples autorisé ;
- mesurer l'amélioration sur un jeu de validation séparé ;
- exporter éventuellement un adaptateur ou un modèle quantifié compatible CPU.

Les GPU gratuits sont soumis aux quotas, à la disponibilité et aux interruptions. Ils ne constituent donc pas une infrastructure garantie.

## Entraîner ou ne pas entraîner ?
Pour le MVP de 48 h, **ne pas entraîner** sauf si le modèle pré-entraîné échoue sur un besoin clairement identifié. Un fine-tuning prend du temps et exige des données annotées de qualité. Priorités :
1. définir un schéma JSON strict ;
2. obtenir des extraits sources par champ ;
3. mesurer l'extraction sur des documents fictifs ;
4. corriger par validation humaine ;
5. vérifier les montants par code déterministe.

## Licence
Attention : Qwen2.5-1.5B-Instruct est indiqué sous Apache 2.0 ; Qwen2.5-3B-Instruct relève de la Qwen Research License. Vérifier la fiche et le fichier de licence du modèle exact au moment du gel final. Ne pas affirmer que tous les modèles Qwen2.5 ont la même licence.

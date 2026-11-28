# Ressources gratuites et open source

Toutes les ressources ci-dessous disposent d'une documentation publique gratuite. Vérifier la licence de chaque version et du modèle retenu avant la remise.

## Outils
- Python : https://www.python.org/
- FastAPI : https://fastapi.tiangolo.com/
- React : https://react.dev/ · Vite : https://vite.dev/
- PyMuPDF : https://pymupdf.readthedocs.io/
- Tesseract OCR : https://github.com/tesseract-ocr/tesseract
- pytesseract : https://github.com/madmaze/pytesseract
- Ollama : https://ollama.com/ et https://github.com/ollama/ollama
- Qwen2.5-1.5B-Instruct (modèle CPU de départ) : https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct
- Qwen2.5-3B-Instruct (plus lourd ; licence Qwen Research) : https://huggingface.co/Qwen/Qwen2.5-3B-Instruct
- llama.cpp : https://github.com/ggml-org/llama.cpp
- Pydantic : https://docs.pydantic.dev/
- SQLite : https://www.sqlite.org/docs.html
- ReportLab : https://docs.reportlab.com/
- pytest : https://docs.pytest.org/
- Git : https://git-scm.com/doc

## Modèles et usage
- Commencer par Qwen2.5-1.5B-Instruct quantifié en GGUF Q4 (par exemple Q4_K_M) via Ollama ou llama.cpp. Cela réduit les besoins mémoire, mais la vitesse dépend du processeur et de la RAM.
- Qwen2.5-3B-Instruct est une option plus lourde et sa licence est Qwen Research ; ne pas la présenter comme Apache 2.0.
- Ollama peut afficher le processeur utilisé avec `ollama ps`. Vérifier que la colonne PROCESSOR indique `100% CPU` lors du test CPU.
- Le modèle propose des champs structurés ; Pydantic valide le format ; le moteur métier calcule.
- Si Ollama n'est pas prêt au bout de 45 minutes, ne bloquez pas le sprint : utilisez un parseur limité au corpus de démo et déclarez clairement qu'il s'agit d'une baseline, pas d'une IA généralisable.

## Installation locale possible
```bash
# Installer Ollama depuis le site officiel, puis :
ollama pull qwen2.5:1.5b
ollama run qwen2.5:1.5b
```

## Conseil de licence
Déclarer séparément :
- code du prototype et sa licence ;
- bibliothèques Python et leurs licences ;
- modèle et sa licence ;
- éventuels jeux de données et leurs licences.
Ne pas supposer qu'un outil open source implique que tous les modèles téléchargés ont la même licence.


## GPU distant gratuit (facultatif)
- Kaggle Notebooks : https://www.kaggle.com/docs/notebooks — GPU gratuit selon disponibilité et quotas du compte ; les sessions peuvent être en file d'attente.
- Google Colab : https://colab.research.google.com/ — accès GPU gratuit soumis aux quotas et à la disponibilité.
- Utiliser ces environnements pour des expériences ou un fine-tuning LoRA uniquement si un besoin mesuré le justifie. Ne pas dépendre de ces sessions pour la démonstration finale.

## Stratégie recommandée
Le hackathon dure 48 h : **ne pas entraîner de modèle au départ**. Utiliser un modèle pré-entraîné quantifié sur CPU, un prompt strict et une validation humaine. Garder les calculs et contrôles dans du code Python déterministe. Le GPU distant est une option de recherche, pas une dépendance du MVP.

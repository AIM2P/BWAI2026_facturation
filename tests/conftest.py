import os
import tempfile

# L'import de backend.main crée l'application par défaut : on l'isole dans un dossier temporaire
_TMP = tempfile.mkdtemp(prefix="nova-tests-")
os.environ.setdefault("NOVA_DB", os.path.join(_TMP, "default.db"))
os.environ.setdefault("NOVA_UPLOADS", os.path.join(_TMP, "uploads"))
os.environ.setdefault("NOVA_DIST", os.path.join(_TMP, "no-dist"))
# Tests déterministes : jamais d'appel au modèle local (le mode hybride est testé avec un faux modèle)
os.environ.setdefault("NOVA_EXTRACTION", "regles")

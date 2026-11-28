#!/usr/bin/env sh
# Lance NOVA FACTURE en une commande (macOS / Linux) :  sh lancer.sh
# - compile l'interface si nécessaire (Interface/dist)
# - démarre le serveur FastAPI qui sert l'API ET l'interface sur http://127.0.0.1:8000
set -e
cd "$(dirname "$0")"

if [ ! -f Interface/dist/index.html ]; then
  echo "Compilation de l'interface (première fois)..."
  (cd Interface && { [ -d node_modules ] || npm install --no-audit --no-fund; } && npm run build)
fi

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
echo "NOVA FACTURE : ouvrez http://127.0.0.1:8000  (Ctrl+C pour arrêter)"
exec "$PY" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

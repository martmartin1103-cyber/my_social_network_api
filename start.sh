#!/usr/bin/env bash
# Lancement en une commande (macOS / Linux) : ./start.sh
set -e
cd "$(dirname "$0")"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then
  echo "[ERREUR] Python 3.11+ est introuvable : https://www.python.org/downloads/" >&2
  exit 1
fi

[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installation des dépendances..."
python -m pip install --quiet --disable-pip-version-check -r requirements.txt

echo "Chargement des données de démo (base remise à zéro)..."
python -m scripts.seed --reset > /dev/null

cat <<'EOF'

============================================================
 API lancée : http://127.0.0.1:8000/docs
 Comptes : alice@example.com / bob@example.com / carol@example.com
 Mot de passe : motdepasse123
 Ctrl+C pour arrêter
============================================================

EOF
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

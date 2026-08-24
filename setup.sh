#!/usr/bin/env bash
# Bootstrap the Mailchimp CLI: create venv, install deps, prepare .env.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> Creating virtual environment (.venv)"
"$PYTHON" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate

echo "==> Installing dependencies"
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Creating .env from .env.example (fill in your API key)"
  cp .env.example .env
  chmod 600 .env
else
  echo "==> .env already exists — leaving it untouched"
fi

echo ""
echo "Done. Next steps:"
echo "  1) Edit .env and fill in MAILCHIMP_API_KEY (the usXX suffix sets the server)"
echo "  2) ./run.sh ping          # health check"
echo "  3) ./run.sh audiences     # first live read + slug cache"

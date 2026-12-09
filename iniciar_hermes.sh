#!/usr/bin/env bash
# Liga o HERMES com o motor de dedilhado em http://localhost:8000
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "A preparar o HERMES pela primeira vez (alguns minutos)..."
  python3 -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
fi
echo "HERMES a funcionar em http://localhost:8000 (Ctrl+C para desligar)"
( sleep 3; (command -v xdg-open >/dev/null && xdg-open http://localhost:8000/) || (command -v open >/dev/null && open http://localhost:8000/) || true ) &
exec .venv/bin/python -m violin_annotator.server --porta 8000

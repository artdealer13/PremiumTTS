#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  echo "❌ .venv not found. Run setup first: ./scripts/setup_ubuntu.sh"
  exit 1
fi

# shellcheck source=/dev/null
source .venv/bin/activate

echo "🔎 1/2 Web-layer contracts"
pytest -q tests/test_web_layer_contracts.py

echo "🧪 2/2 API contract health"
pytest -q tests/test_api.py -k "not integration"

echo "✅ WEB LAYER CHECK PASSED"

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

./scripts/safe_check.sh

echo "🧪 Full test suite"
pytest -q tests/

echo "✅ FULL CHECK PASSED"

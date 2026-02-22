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

echo "🔎 1/4 Ruff lint"
ruff check app tests manage.py run_app.py

echo "🎨 2/4 Ruff format check (changed files only)"
CHANGED_PY=$(git diff --name-only -- '*.py' || true)
if [[ -n "${CHANGED_PY}" ]]; then
  # shellcheck disable=SC2086
  ruff format --check ${CHANGED_PY}
else
  echo "No changed Python files — format check skipped"
fi

echo "🧪 3/4 Critical mixed-mode regressions"
pytest -q tests/test_mixed_language.py tests/test_mixed_golden_set.py tests/test_synthesis.py tests/test_api.py -k "mixed or golden or synthesize_v2_mixed_language_boundaries_regression"

echo "🧪 4/4 Core API health"
pytest -q tests/test_api.py -k "not integration"

echo "✅ SAFE CHECK PASSED"

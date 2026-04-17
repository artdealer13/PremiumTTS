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

echo "🔎 1/5 Ruff lint"
ruff check app tests manage.py run_app.py

echo "🎨 2/5 Ruff format check (changed files only)"
CHANGED_PY=$(git diff --name-only -- '*.py' || true)
if [[ -n "${CHANGED_PY}" ]]; then
  EXISTING_CHANGED_PY=""
  while IFS= read -r file; do
    [[ -f "$file" ]] && EXISTING_CHANGED_PY+="$file "$'\n'
  done <<< "${CHANGED_PY}"

  if [[ -n "${EXISTING_CHANGED_PY//[[:space:]]/}" ]]; then
    # shellcheck disable=SC2086
    ruff format --check ${EXISTING_CHANGED_PY}
  else
    echo "No existing changed Python files — format check skipped"
  fi
else
  echo "No changed Python files — format check skipped"
fi

echo "🧪 3/5 Critical mixed-mode regressions (backend)"
pytest -q tests/test_mixed_language.py tests/test_mixed_golden_set.py tests/test_synthesis.py tests/test_api.py -k "mixed or golden or synthesize_v2_mixed_language_boundaries_regression"

echo "🧪 4/5 Core API health (backend)"
pytest -q tests/test_api.py -k "not integration"

echo "🛡️ 5/5 Frontend shields (vitest regression guards + smoke tests)"
npx vitest run tests/unit/app-state-guard.unit.test.js tests/unit/event-bus.unit.test.js tests/integration/smoke-critical-paths.smoke.test.js || {
    echo "❌ Frontend tests failed"
    exit 1
}

echo "✅ SAFE CHECK PASSED"

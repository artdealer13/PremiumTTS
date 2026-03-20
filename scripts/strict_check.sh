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

if [[ ! -d ".git" ]]; then
  echo "❌ .git not found. Run strict_check inside git repo."
  exit 1
fi

STAGED_FILES=()
while IFS= read -r line; do
  STAGED_FILES+=("$line")
done < <(git diff --name-only --cached | awk 'NF' | sort -u)

CHANGED_FILES=()
STRICT_ENFORCE_UNSTAGED="${STRICT_ENFORCE_UNSTAGED:-0}"

if (( ${#STAGED_FILES[@]} > 0 )); then
  CHANGED_FILES=("${STAGED_FILES[@]}")
  echo "ℹ️ Strict scope source: staged files"
elif [[ "$STRICT_ENFORCE_UNSTAGED" == "1" ]]; then
  while IFS= read -r line; do
    CHANGED_FILES+=("$line")
  done < <(
    {
      git diff --name-only HEAD || true
      git ls-files --others --exclude-standard || true
    } | awk 'NF' | sort -u
  )
  echo "ℹ️ Strict scope source: workspace (STRICT_ENFORCE_UNSTAGED=1)"
else
  echo "ℹ️ No staged files — strict scope guard skipped (stage files to enforce scope)"
fi

is_core_touched=false
for file in "${CHANGED_FILES[@]:-}"; do
  if [[ "$file" == "app/language_detector.py" || "$file" == "app/synthesis.py" || "$file" == "app/tts_service.py" ]]; then
    is_core_touched=true
    break
  fi
done

if (( ${#CHANGED_FILES[@]} > 0 )) && [[ "$is_core_touched" == true ]]; then
  echo "🔒 Strict scope check for core modules"

  ALLOWED_PATTERNS=(
    "app/language_detector.py"
    "app/synthesis.py"
    "app/tts_service.py"
    "tests/test_language_detector.py"
    "tests/test_synthesis.py"
    "tests/test_mixed_language.py"
    "tests/test_mixed_golden_set.py"
    "tests/test_api.py"
    "tests/data/mixed_golden_cases.json"
    "scripts/strict_check.sh"
    "AGENTS.md"
    ".github/copilot-instructions.md"
    "prompts/STRICT_AGENT_TASK_TEMPLATE.md"
    "prompts/STRICT_CHAT_PREFIX.md"
    "README.md"
  )

  DISALLOWED=()
  for file in "${CHANGED_FILES[@]:-}"; do
    allowed=false
    for pattern in "${ALLOWED_PATTERNS[@]}"; do
      if [[ "$file" == $pattern ]]; then
        allowed=true
        break
      fi
    done
    if [[ "$allowed" == false ]]; then
      DISALLOWED+=("$file")
    fi
  done

  if (( ${#DISALLOWED[@]} > 0 )); then
    echo "❌ Strict scope violation: core changed, but extra files were touched:"
    printf ' - %s\n' "${DISALLOWED[@]}"
    exit 1
  fi

  if printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -qx "app/language_detector.py"; then
    if ! printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -Eq '^(tests/test_language_detector.py|tests/test_mixed_language.py|tests/test_mixed_golden_set.py|tests/test_api.py|tests/data/mixed_golden_cases.json)$'; then
      echo "❌ language_detector.py changed without required test/golden updates"
      exit 1
    fi
  fi

  if printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -qx "app/synthesis.py"; then
    if ! printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -Eq '^(tests/test_synthesis.py|tests/test_api.py)$'; then
      echo "❌ synthesis.py changed without required test updates"
      exit 1
    fi
  fi

  if printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -qx "app/tts_service.py"; then
    if ! printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -Eq '^tests/test_api.py$'; then
      echo "❌ tts_service.py changed without required API test updates"
      exit 1
    fi
  fi
else
  echo "ℹ️ Core modules not changed — strict scope guard skipped"
fi

echo "🧪 Running critical regressions"
pytest --no-cov -q tests/test_mixed_language.py tests/test_mixed_golden_set.py tests/test_synthesis.py tests/test_api.py -k "(mixed or golden) and not synthesize_v2_mixed_language_boundaries_regression"

echo "✅ STRICT CHECK PASSED"

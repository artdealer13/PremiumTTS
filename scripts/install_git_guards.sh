#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOKS_DIR="$ROOT_DIR/.git/hooks"
MODE="${1:-safe}"

if [[ ! -d "$HOOKS_DIR" ]]; then
  echo "❌ .git/hooks not found. Run inside git repo."
  exit 1
fi

if [[ "$MODE" != "safe" && "$MODE" != "strict" ]]; then
  echo "❌ Unknown mode: $MODE"
  echo "Usage: ./scripts/install_git_guards.sh [safe|strict]"
  exit 1
fi

CHECK_CMD="./scripts/safe_check.sh"
if [[ "$MODE" == "strict" ]]; then
  CHECK_CMD="./scripts/strict_check.sh"
fi

cat > "$HOOKS_DIR/pre-push" <<'HOOK'
#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(git rev-parse --show-toplevel)"
cd "$ROOT_DIR"

echo "🔐 pre-push guard: running __CHECK_CMD__"
__CHECK_CMD__
HOOK

sed -i.bak "s|__CHECK_CMD__|$CHECK_CMD|g" "$HOOKS_DIR/pre-push"
rm -f "$HOOKS_DIR/pre-push.bak"

chmod +x "$HOOKS_DIR/pre-push"

echo "✅ pre-push guard installed"
echo "Now every git push will run: $CHECK_CMD"

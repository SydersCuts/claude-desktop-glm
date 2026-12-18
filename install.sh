#!/bin/bash
# Usage: ./install.sh [--lang en|pt-BR|es] [--no-hook] [--no-mcp]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local/share/claude-desktop-glm}"
PYTHON="${PYTHON:-/usr/bin/python3}"
APPS="${APPS:-/Applications}"
LANG_CODE=""
HOOK=on
MCP=on

while [ $# -gt 0 ]; do
  case "$1" in
    --lang) LANG_CODE="${2:-}"; shift 2 ;;
    --no-hook) HOOK=off; shift ;;
    --no-mcp) MCP=off; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

if [ "$(uname)" != Darwin ]; then
  echo "This only works on macOS." >&2
  exit 1
fi
if ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
  echo "Python 3.8 or newer is needed. Install Apple's command line tools with: xcode-select --install" >&2
  exit 1
fi
if [ ! -w "$APPS" ]; then
  APPS="$HOME/Applications"
fi
mkdir -p "$APPS" "$(dirname "$PREFIX")"

# Copy into a fresh folder and swap it in, so a failed copy leaves the old install alone.
rm -rf "$PREFIX.new"
mkdir -p "$PREFIX.new"
cp -R "$HERE/src" "$HERE/locales" "$HERE/apps" "$HERE/LICENSE" "$PREFIX.new/"
rm -rf "$PREFIX"
mv "$PREFIX.new" "$PREFIX"

ctl() { CDG_PYTHON="$PYTHON" "$PYTHON" "$PREFIX/src/glmctl.py" "$@"; }

if [ -n "$LANG_CODE" ]; then
  ctl lang "$LANG_CODE"
fi

build_app() {
  local source="$1" name="$2" tmp
  tmp="$(mktemp -t cdg).js"
  "$PYTHON" - "$source" "$tmp" "$PREFIX" "$PYTHON" "$APPS" <<'PY'
import sys
src, dst, root, python, apps = sys.argv[1:]
text = open(src, encoding="utf-8").read()
for placeholder, value in (("__ROOT__", root), ("__PYTHON__", python), ("__APPS__", apps)):
    text = text.replace(placeholder, value.replace("\\", "\\\\").replace("'", "\\'"))
open(dst, "w", encoding="utf-8").write(text)
PY
  rm -rf "$APPS/$name.app"
  osacompile -l JavaScript -o "$APPS/$name.app" "$tmp"
  rm -f "$tmp"
}

build_app "$PREFIX/apps/setup.js" "GLM Setup"
build_app "$PREFIX/apps/switch.js" "Claude-GLM Switch"

ctl hook "$HOOK" >/dev/null
[ "$HOOK" = on ] && ctl t install.hook
ctl mcp "$MCP" >/dev/null
[ "$MCP" = on ] && ctl t install.mcp
ctl t install.done "apps=$APPS"

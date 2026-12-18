#!/bin/bash
set -euo pipefail

PREFIX="${PREFIX:-$HOME/.local/share/claude-desktop-glm}"
PYTHON="${PYTHON:-/usr/bin/python3}"

if [ -f "$PREFIX/src/glmctl.py" ]; then
  "$PYTHON" "$PREFIX/src/glmctl.py" hook off >/dev/null
  "$PYTHON" "$PREFIX/src/glmctl.py" mcp off >/dev/null
  message="$("$PYTHON" "$PREFIX/src/glmctl.py" t uninstall.done)"
else
  message="Removed. Your Z.ai key is still in Keychain. To delete it too:"
fi

for dir in /Applications "$HOME/Applications"; do
  rm -rf "$dir/GLM Setup.app" "$dir/Claude-GLM Switch.app"
done
rm -rf "$PREFIX" "$HOME/.config/claude-desktop-glm"

echo "$message"
echo "  security delete-generic-password -s claude-desktop-glm"

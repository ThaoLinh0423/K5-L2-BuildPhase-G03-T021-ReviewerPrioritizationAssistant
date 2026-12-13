set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROFILE_DIR="${1:-$REPO_ROOT/.hermes-t021}"
VENV_PY="$REPO_ROOT/.venv/bin/python"
PLUGIN_DEST="$PROFILE_DIR/plugins/t021_quality"

if [ ! -x "$VENV_PY" ]; then
  python3 -m venv "$REPO_ROOT/.venv"
fi

"$VENV_PY" -m pip install -r "$REPO_ROOT/src/agent/requirements.txt"

mkdir -p "$PROFILE_DIR" "$PLUGIN_DEST"
cp "$REPO_ROOT/src/agent/hermes/config.yaml" "$PROFILE_DIR/config.yaml"
cp "$REPO_ROOT/src/agent/hermes/system_prompt.md" "$PROFILE_DIR/system_prompt.md"
cp "$REPO_ROOT/src/agent/hermes/plugins/t021_quality/plugin.yaml" "$PLUGIN_DEST/plugin.yaml"
cp "$REPO_ROOT/src/agent/hermes/plugins/t021_quality/__init__.py" "$PLUGIN_DEST/__init__.py"
printf '{"repo_root":"%s","python_exe":"%s"}\n' "$REPO_ROOT" "$VENV_PY" > "$PLUGIN_DEST/plugin_config.json"

printf 'Prepared isolated profile and t021_quality plugin at %s without modifying personal Hermes config.\n' "$PROFILE_DIR"

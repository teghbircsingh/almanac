#!/bin/zsh
# Double-click in Finder, or run ./start.command in Terminal.
set -e
# Work out the backup's full path before changing folders.
if [[ "$1" == restore && -n "$2" ]]; then set -- restore "${2:A}"; fi
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:$PATH"
for tool in uv npm; do
  command -v $tool >/dev/null || { echo "Missing '$tool'. See docs/SETUP.md."; exit 1; }
done
uv sync --quiet --project backend
# Rebuild the interface only when its source changed.
if [[ ! -f frontend/dist/index.html || -n "$(find frontend/src frontend/index.html frontend/package.json -newer frontend/dist/index.html -print -quit)" ]]; then
  echo "Preparing the interface…"
  [[ -d frontend/node_modules ]] || npm --prefix frontend ci --no-fund --no-audit
  npm --prefix frontend run build --silent -- --logLevel warn
fi
cd backend
exec uv run --quiet python -m app "$@"

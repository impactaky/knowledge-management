#!/usr/bin/env bash
# Start the UI from a checkout. All options are handled by knowledge_ui/cli.py.
set -euo pipefail

ui_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export UV_CACHE_DIR=${UV_CACHE_DIR:-"$ui_dir/../../../.cache/uv"}
exec uv run --locked --project "$ui_dir" python "$ui_dir/knowledge_ui/cli.py" --no-browser "$@"

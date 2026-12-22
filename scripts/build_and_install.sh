#!/usr/bin/env bash
# Build the frontend and Python wheel, then install into the local
# Mopidy `uv tool` environment and restart the Mopidy service.
# Intended to run on the target server (called by deploy_to_server.sh
# or manually).
set -euo pipefail

# Build frontend
cd mowecl_react
pnpm install
pnpm build
cd ..

# Build Python wheel
uv build

# Find the wheel that was just built
WHEEL=$(ls -t dist/*.whl | head -1)
echo "Built: $WHEEL"

# Install into the mopidy `uv tool` environment
export PATH="$HOME/.local/bin:$PATH"
TOOL_PYTHON="$(uv tool dir)/mopidy/bin/python"
uv pip install --quiet --python "$TOOL_PYTHON" \
    --reinstall-package mopidy-mowecl "./$WHEEL"
echo "Installed mopidy-mowecl $("$TOOL_PYTHON" -c 'from importlib.metadata import version; print(version("mopidy-mowecl"))')"
systemctl --user restart mopidy
echo "Mopidy restarted."
systemctl --user status mopidy --no-pager

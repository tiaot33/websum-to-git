#!/bin/bash
set -euo pipefail

exec /app/.venv/bin/python -m websum_to_git.cli "$@"

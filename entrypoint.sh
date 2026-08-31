#!/bin/bash
set -euo pipefail

exec /app/.venv/bin/python src/main.py --config /app/config.yaml

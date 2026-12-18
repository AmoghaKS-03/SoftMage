#!/usr/bin/env bash
set -euo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
command -v python3.12 >/dev/null 2>&1 || {
  echo "Python 3.12 is required." >&2
  exit 1
}

python3.12 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install "$repo"
"$repo/.venv/bin/softmage" install --path "$PWD"

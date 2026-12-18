#!/usr/bin/env bash
set -euo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "$repo/.venv/bin/softmage" ]]; then
  exec "$repo/.venv/bin/softmage" uninstall "$@"
fi
exec softmage uninstall "$@"

#!/usr/bin/env bash
# verify_current.sh — compara aso-pipeline/current/ vs a listagem LIVE da ASC (uma plataforma, default IOS).
#
#   ./scripts/verify_current.sh                    # diff legível (exit 1 em divergência)
#   ./scripts/verify_current.sh --pull             # reescreve current/metadata + current/asc_app.json
#   ./scripts/verify_current.sh --platform MAC_OS  # a listagem do Mac (app universal, #85b)
#
# Exit 2 = não consegui ler a ASC (nunca 0).

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$SCRIPT_DIR/verify_current.py" "$@"

#!/usr/bin/env bash
# validate_proposed.sh — pre-deploy gate of proposed/metadata/ (wrapper of validate_proposed.py).
#
# BLOCKER: not-a-locale (variants go in proposed/variants/), length, format, stopword, app-token,
# dup (accent-folded, and against name/subtitle), term-not-in-research (new token without a
# measured research source), too-many-new (> 3), trademark (unless aso-pipeline/brand_exceptions.json
# approves it -> WARN trademark-approved). WARN: category-dup, accent, subtitle-dup, short-token.
#
#   ./scripts/validate_proposed.sh iterations/2026-05-22_iter-01-text-pt-BR-keywords
#
# Exit 0 if no blocker, 1 otherwise.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$SCRIPT_DIR/validate_proposed.py" "$@"

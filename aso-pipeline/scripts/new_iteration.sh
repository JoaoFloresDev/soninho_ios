#!/usr/bin/env bash
# new_iteration.sh — scaffold a new ASO iteration with a schema-v2 meta.json.
#
# Usage:
#   ./scripts/new_iteration.sh text pt-BR keywords
#   ./scripts/new_iteration.sh text de-DE keywords --mode small
#   ./scripts/new_iteration.sh text all
#
# --mode comes from `pull_analytics.py mode --country <CC>` (standard = >= 100
# installs 1*/30d in the target country; small = < 100, measured by POSITION).
#
# Creates iterations/<YYYY-MM-DD>_iter-<NN>-<type>[-<locale>][-<field>]/ with
#   meta.json   schema v2 (mode, cadence ISO, quarantine 14/30, targets.positions)
#               — must pass scripts/meta_schema.py; the reporter fills the rest
#   proposed/ research/ metrics/   empty — written by the agents of the chain
#
# No research stub is seeded: the old keyword_candidates.md stub carried a
# "popularity >= 30" filter that contradicts the ranking playbook §4 (F06), and
# a stub nobody fills becomes a second, wrong keyword_candidates.md.

set -euo pipefail

cd "$(dirname "$0")/.."

MODE="standard"
POS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --mode) MODE="${2:?--mode needs standard|small}"; shift 2;;
    --mode=*) MODE="${1#--mode=}"; shift;;
    -h|--help) sed -n '2,20p' "$0"; exit 0;;
    *) POS+=("$1"); shift;;
  esac
done
case "$MODE" in standard|small) ;; *) echo "ERROR: --mode must be standard or small"; exit 1;; esac

TYPE=${POS[0]:?Usage: $0 <text|description|ppo> [<locale>] [<field>] [--mode standard|small]}
LOCALE=${POS[1]:-all}
FIELD=${POS[2]:-}

DATE=$(date +%Y-%m-%d)

LAST_NUM=$(ls -d iterations/*_iter-*/ 2>/dev/null | sed -E 's|iterations/[0-9-]+_iter-([0-9]+).*|\1|' | sort -n | tail -1 || true)
[ -z "$LAST_NUM" ] && LAST_NUM=0
NEXT_NUM=$(printf "%02d" $((10#$LAST_NUM + 1)))

SLUG="${TYPE}"
[ "$LOCALE" != "all" ] && SLUG="${SLUG}-${LOCALE}"
[ -n "$FIELD" ] && SLUG="${SLUG}-${FIELD}"
ITER_ID="${DATE}_iter-${NEXT_NUM}-${SLUG}"
ITER_DIR="iterations/${ITER_ID}"

[ -e "$ITER_DIR" ] && { echo "ERROR: $ITER_DIR already exists"; exit 1; }
mkdir -p "$ITER_DIR"/{proposed,research,metrics}

ITER_DIR="$ITER_DIR" ITER_ID="$ITER_ID" TYPE="$TYPE" LOCALE="$LOCALE" FIELD="$FIELD" MODE="$MODE" DATE="$DATE" \
python3 - <<'PY'
import json, os
from datetime import date, timedelta

d0 = date.fromisoformat(os.environ["DATE"])
locale = os.environ["LOCALE"]
meta = {
    "iter_id": os.environ["ITER_ID"],
    "schema_version": 2,
    "type": os.environ["TYPE"],
    "mode": os.environ["MODE"],
    "locale": locale,
    "field": os.environ["FIELD"],
    "locales_all": [] if locale == "all" else [locale],
    "target_countries": [],
    "status": "draft",
    "started_at": d0.isoformat(),
    "planned_close_at": (d0 + timedelta(days=42)).isoformat(),
    "actual_closed_at": None,
    "live_at": None,
    "hypothesis": {"if_we_change": "TODO", "then_we_expect": "TODO", "because": "TODO"},
    "success_criterion": {
        "primary_metric": "installs_1star_rr" if os.environ["MODE"] == "standard" else "positions",
        "baseline": None,
    },
    "targets": {"positions": []},
    "quarantine": {"before_days": 14, "after_days": 30},
    "cadence": {
        "anchor": "started_at",
        "note": "provisional dates; D0 = live_at (carrier version READY_FOR_SALE) — scan recomputes from live_at",
        "checkpoints": [
            {"day": 7, "date": (d0 + timedelta(days=7)).isoformat(), "purpose": "re-index status only (no verdict, no rollback)"},
            {"day": 14, "date": (d0 + timedelta(days=14)).isoformat(), "purpose": "first read"},
            {"day": 28, "date": (d0 + timedelta(days=28)).isoformat(), "purpose": "final: pull_analytics.py final --write-meta"},
        ],
        "rollback_triggers": [],
        "escalation_triggers": [],
    },
    "deployed": False,
    "carrier_version": None,
    "results": {"baseline": None, "checkpoints": [], "final": None},
    "verdict": None,
    "promoted_to_current": False,
    "notes": "",
}
path = os.path.join(os.environ["ITER_DIR"], "meta.json")
with open(path, "w") as f:
    json.dump(meta, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY

if [ "$TYPE" = "text" ] && [ "$LOCALE" != "all" ]; then
  mkdir -p "$ITER_DIR/proposed/metadata/${LOCALE}"
fi

echo "Created: $ITER_DIR (mode: $MODE)"
if [ "$MODE" = "small" ]; then
  echo "  small mode: fill targets.positions[] (>= 3 terms per target store, each with baseline_rank/target_rank/volume_source)"
  echo "  — meta_schema.py fails until it is filled."
fi
echo ""
echo "Next (the chain is run by /start-aso-pipeline):"
echo "  1. Stages 1-5 write research/ and proposed/metadata/<locale>/"
echo "  2. Validate:  python3 scripts/meta_schema.py $ITER_DIR --cross"
echo "  3. Deploy:    aso-deployer (direct PATCH on the ASC API, never fastlane)"
echo "  4. Live day:  python3 scripts/pull_analytics.py d0 --iter $ITER_DIR --write-meta"
echo "  5. Close:     python3 scripts/pull_analytics.py final --iter $ITER_DIR --write-meta && ./scripts/promote_winner.sh $ITER_DIR"

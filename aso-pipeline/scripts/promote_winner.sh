#!/usr/bin/env bash
# promote_winner.sh — close an iteration with the NUMBER and record it in registry/.
#
# Usage:
#   ./scripts/promote_winner.sh <iter-dir>                 # verdict derived from results.final
#   ./scripts/promote_winner.sh <iter-dir> won|lost|inconclusive|reverted
#
# Step 10 of the chain (aso-layer audit 01/10/2026):
#   pull_analytics.py final --iter <dir> --write-meta   → meta.results.final
#   promote_winner.sh <dir>                             → status closed + registry/winners.json
#
# Refuses (exit 2) without results.final: `status: closed` only with the
# script's number, never a verdict written by hand (aso_efficacy rule 5).
# registry/winners.json is a LIST (init.sh creates `[]`); the legacy
# {"history": [...]} shape is migrated in place. The old version treated
# that list as a dict (setdefault on a list) and crashed (F06), which is why
# no app ever had a winner recorded.
# Rollback is never done here: reverting text is a new iteration applied by
# aso-deployer (direct PATCH on the ASC API) — never fastlane.

set -euo pipefail

ITER_DIR="${1:?Usage: $0 <iter-dir> [won|lost|inconclusive|reverted]}"
VERDICT="${2:-}"
case "$VERDICT" in
  ""|won|lost|inconclusive|reverted) ;;
  *) echo "ERROR: verdict must be one of: won, lost, inconclusive, reverted (or omitted)"; exit 1;;
esac

PIPE_DIR="$(cd "$(dirname "$0")/.." && pwd)"
[[ "$ITER_DIR" = /* ]] || ITER_DIR="$PIPE_DIR/$ITER_DIR"
[ -f "$ITER_DIR/meta.json" ] || { echo "ERROR: $ITER_DIR/meta.json not found"; exit 1; }
mkdir -p "$PIPE_DIR/registry"

ITER_DIR="$ITER_DIR" REGISTRY="$PIPE_DIR/registry/winners.json" VERDICT="$VERDICT" CLOSE_TS="$(date +%Y-%m-%d)" \
python3 - <<'PY'
import json, os, sys

iter_dir, registry = os.environ["ITER_DIR"], os.environ["REGISTRY"]
close_ts, verdict = os.environ["CLOSE_TS"], os.environ["VERDICT"]
meta_path = os.path.join(iter_dir, "meta.json")
with open(meta_path) as f:
    m = json.load(f)

final = (m.get("results") or {}).get("final") if isinstance(m.get("results"), dict) else None
if not final:
    print("REFUSED: results.final is empty — run `pull_analytics.py final --iter <dir> --write-meta` first.\n"
          "        An iteration closes with the script's number, never with a hand-written verdict.",
          file=sys.stderr)
    sys.exit(2)

script_verdict = str(final.get("veredito") or final.get("verdict") or "")
MAP = {"ganhou": "won", "ganhou-posição": "won", "ganhou-posicao": "won",
       "piorou": "lost", "perdeu-posição": "lost", "perdeu-posicao": "lost"}
derived = MAP.get(script_verdict.strip().lower(), "inconclusive")
verdict = verdict or derived
if verdict != derived:
    print(f"note: verdict '{verdict}' differs from the script's '{script_verdict}' (→ {derived}); both recorded")

m["status"] = "closed"
m["actual_closed_at"] = close_ts
m["verdict"] = verdict
m["promoted_to_current"] = verdict == "won"
with open(meta_path, "w") as f:
    json.dump(m, f, indent=2, ensure_ascii=False)
    f.write("\n")

try:
    with open(registry) as f:
        w = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    w = []
if isinstance(w, dict):                       # legacy {"history": [...]}
    w = list(w.get("history") or [])
if not isinstance(w, list):
    w = []
entry = {
    "iter_id": m.get("iter_id") or os.path.basename(iter_dir.rstrip("/")),
    "closed_at": close_ts,
    "type": m.get("type"),
    "mode": m.get("mode"),
    "locales": m.get("locales_all") or ([m.get("locale")] if m.get("locale") else []),
    "fields_changed": m.get("fields_changed"),
    "live_at": m.get("live_at"),
    "verdict": verdict,
    "script_verdict": script_verdict or None,
    "final": {k: final.get(k) for k in ("RR", "IC_low", "IC_high", "n_alvo", "controle_mediana",
                                        "alvo_paises", "janela", "metodo", "motivo") if k in final},
    "hypothesis": m.get("hypothesis"),
    "promoted_to_current": verdict == "won",
}
w = [e for e in w if not (isinstance(e, dict) and e.get("iter_id") == entry["iter_id"])] + [entry]
with open(registry, "w") as f:
    json.dump(w, f, indent=2, ensure_ascii=False)
    f.write("\n")
print(f"closed {entry['iter_id']}: verdict={verdict} (script: {script_verdict or '—'}) · registry/winners.json = {len(w)} entr(y/ies)")
PY

echo ""
echo "Next:"
echo "  - registry/keywords_tested.json: mark the tokens of this iteration with the verdict"
echo "  - lost/reverted: the rollback is a NEW iteration applied by aso-deployer (PATCH), never fastlane"

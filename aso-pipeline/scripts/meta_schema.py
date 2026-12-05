#!/usr/bin/env python3
"""meta_schema.py — the iteration meta.json v2 contract, enforced.

Why it exists (aso-layer audit 01/10/2026):
  F07  meta.json had no mandatory schema: each iteration invented its own shape.
  F32  iter-03 wrote `"checkpoints": ["D7","D14","D28"]` + `checkpoint_dates`
       instead of `cadence.checkpoints[]`, so orchestrator/scan.py never saw
       its 3 overdue checkpoints (01/09 → 22/09). Silent detector.
  F24  artifacts of different stages disagreed (locales, baseline conflict
       "unresolved" in the meta while research/ had resolved it).
  F25  the reporter wrote `probability_pct: 45/25` with no method.
  F33  checkpoint dates as literals ("live_at+7 (estimativa 2026-10-13)") never
       come due; small-mode iterations had no position targets to measure.

Schema v2 (the contract the rest of the chain reads — DESIGN §3 "meta.json v2"):
  mode                     "standard" | "small"
  cadence.checkpoints[]    [{day:int, date:"YYYY-MM-DD"}, ...]  (D7 re-index, D14 1st read, D28 final)
  quarantine               {before_days: >=14, after_days: >=30}
  targets.positions[]      [{term, store, baseline_rank, target_rank, volume_source}]
                           mandatory in small mode, >= 3 per store
  status                   draft | proposed | staged | live | closed | superseded | abandoned | blocked
                           live   -> live_at (D0 = carrier version READY_FOR_SALE)
                           closed -> results.final (written by pull_analytics.py final)
  dates                    every *_at / checkpoint date is ISO
  probability*             only with a sibling `method` (never an invented %)

--cross (iteration dir only) also checks the stage artifacts against the meta:
  research/locales.json    exists, carries `generator` (written by top_locales.py, never by hand)
                           and every locale it picked is in meta.locales_all
  proposed/metadata/<dir>  every dir is a locale declared in locales_all
  baseline conflict        no "*conflict*" field left "unresolved"
  current/asc_app.json     (if present) locales_all exist in the live store listing (WARN)

Usage:
  meta_schema.py <iter_dir | meta.json> [--cross] [--json]
Exit: 0 = no FAIL · 1 = at least one FAIL · 2 = usage error.
Output (--json) mirrors preflight: {ok, results:[{status, check, message}]}.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

SCHEMA_VERSION = 2
MODES = {"standard", "small"}
STATUSES = {"draft", "proposed", "staged", "live", "closed", "superseded", "abandoned", "blocked"}
VOLUME_SOURCES = {"apple-official", "apple-below-cutoff", "apple-ads-search-terms", "not-verified"}
MIN_QUARANTINE = {"before_days": 14, "after_days": 30}
MIN_POSITIONS_PER_STORE = 3
DATE_KEYS = ("started_at", "planned_close_at", "actual_closed_at", "live_at", "created_at",
             "staged_at", "deployed_at")
LOCALE_RX = re.compile(r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2})?$")

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


class Report:
    def __init__(self):
        self.results = []

    def add(self, status, check, message):
        self.results.append({"status": status, "check": check, "message": message})

    @property
    def ok(self):
        return not any(r["status"] == FAIL for r in self.results)

    def as_dict(self):
        return {"ok": self.ok, "results": self.results}


# ─── helpers ────────────────────────────────────────────────────────────────
def is_iso(value) -> bool:
    """YYYY-MM-DD or a full ISO datetime. Literals like 'live_at+7 (…)' fail."""
    if not isinstance(value, str):
        return False
    s = value.strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        if len(s) == 10:
            date.fromisoformat(s)
        else:
            datetime.fromisoformat(s.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def walk(node, path="$"):
    """Yield (path, dict) for every dict in the tree."""
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


# ─── schema (meta only) ─────────────────────────────────────────────────────
def check_meta(meta: dict, rep: Report, iter_dir: Path | None = None):
    # status
    status = meta.get("status")
    if status not in STATUSES:
        rep.add(FAIL, "meta.status",
                f"status {status!r} fora do vocabulário v2 {sorted(STATUSES)} "
                "(running/deployed são legados: live só com live_at)")
    else:
        rep.add(PASS, "meta.status", f"status {status}")

    # mode
    mode = meta.get("mode")
    if mode not in MODES:
        rep.add(FAIL, "meta.mode", f"mode {mode!r} — obrigatório: standard | small "
                                   "(pull_analytics.py mode decide; small mede posição)")
    else:
        rep.add(PASS, "meta.mode", f"mode {mode}")

    # cadence
    cad = meta.get("cadence")
    cps = cad.get("checkpoints") if isinstance(cad, dict) else None
    if not isinstance(cps, list) or not cps:
        legacy = []
        if isinstance(meta.get("checkpoints"), (list, dict)):
            legacy.append("`checkpoints` fora de cadence")
        if meta.get("checkpoint_dates"):
            legacy.append("`checkpoint_dates`")
        rep.add(FAIL, "meta.cadence",
                "sem cadence.checkpoints[{day,date}]"
                + (f" — formato legado ({', '.join(legacy)}) que o scan não lê (F32)" if legacy else ""))
    else:
        bad = []
        days = set()
        live_at = meta.get("live_at")
        for i, cp in enumerate(cps):
            if not isinstance(cp, dict):
                bad.append(f"[{i}] não é objeto ({cp!r})")
                continue
            if not isinstance(cp.get("day"), int):
                bad.append(f"[{i}] day {cp.get('day')!r} não é inteiro")
            else:
                days.add(cp["day"])
            # Antes do live_at não existe D0, e o checkpoint não tem data: `null`
            # é a resposta honesta. Exigir ISO aqui empurrava quem escreve o meta
            # a inventar uma data (ou um "live_at+7"), que é o que fez checkpoint
            # vencer sozinho num dia sem significado (João, 02/10).
            if cp.get("date") is None and not live_at:
                continue
            if not is_iso(cp.get("date")):
                bad.append(f"D{cp.get('day')} date {cp.get('date')!r} não é ISO (data que não parseia nunca vence)")
        if bad:
            rep.add(FAIL, "meta.cadence", "; ".join(bad[:6]))
        else:
            rep.add(PASS, "meta.cadence", f"{len(cps)} checkpoint(s): " + ", ".join(f"D{d}" for d in sorted(days)))
            missing = [d for d in (14, 28) if d not in days]
            if missing:
                rep.add(WARN, "meta.cadence_days",
                        "sem " + ", ".join(f"D{d}" for d in missing) + " — D14 é a 1ª leitura e D28 o final (R4)")

    # quarantine
    q = meta.get("quarantine")
    if not isinstance(q, dict):
        rep.add(FAIL, "meta.quarantine", "sem quarantine{before_days:14, after_days:30} (F04)")
    else:
        short = [f"{k}={q.get(k)!r} < {v}" for k, v in MIN_QUARANTINE.items()
                 if not isinstance(q.get(k), int) or q.get(k) < v]
        rep.add(FAIL if short else PASS, "meta.quarantine",
                "; ".join(short) if short else f"{q['before_days']}d antes / {q['after_days']}d depois")

    # targets.positions
    positions = (meta.get("targets") or {}).get("positions") if isinstance(meta.get("targets"), dict) else None
    if mode == "small" and not positions:
        rep.add(FAIL, "meta.positions",
                "modo small sem targets.positions[] — a métrica primária é posição e não teria alvo (F33)")
    elif positions is not None:
        if not isinstance(positions, list):
            rep.add(FAIL, "meta.positions", "targets.positions não é lista")
        else:
            bad, per_store = [], {}
            for i, p in enumerate(positions):
                if not isinstance(p, dict):
                    bad.append(f"[{i}] não é objeto")
                    continue
                miss = [k for k in ("term", "store", "baseline_rank", "target_rank", "volume_source") if k not in p]
                if miss:
                    bad.append(f"[{i}] {p.get('term')!r} sem {', '.join(miss)}")
                    continue
                if p["volume_source"] not in VOLUME_SOURCES:
                    bad.append(f"{p['term']!r} volume_source {p['volume_source']!r} fora de {sorted(VOLUME_SOURCES)}")
                if not isinstance(p["target_rank"], int):
                    bad.append(f"{p['term']!r} target_rank não é inteiro")
                if p["baseline_rank"] is not None and not isinstance(p["baseline_rank"], int):
                    bad.append(f"{p['term']!r} baseline_rank {p['baseline_rank']!r} (inteiro; ausente = 251)")
                per_store[str(p["store"]).lower()] = per_store.get(str(p["store"]).lower(), 0) + 1
            if mode == "small":
                thin = [f"{s}={n}" for s, n in sorted(per_store.items()) if n < MIN_POSITIONS_PER_STORE]
                if thin:
                    bad.append(f"< {MIN_POSITIONS_PER_STORE} termos-alvo por store: {', '.join(thin)}")
            rep.add(FAIL if bad else PASS, "meta.positions",
                    "; ".join(bad[:6]) if bad else f"{len(positions)} alvo(s) de posição em {len(per_store)} store(s)")

    # dates
    bad_dates = [f"{k}={meta[k]!r}" for k in DATE_KEYS if meta.get(k) is not None and not is_iso(meta[k])]
    for i, cp in enumerate(((meta.get("results") or {}).get("checkpoints") or [])
                           if isinstance(meta.get("results"), dict) else []):
        if isinstance(cp, dict) and cp.get("date") is not None and not is_iso(cp["date"]):
            bad_dates.append(f"results.checkpoints[{i}].date={cp['date']!r}")
    rep.add(FAIL if bad_dates else PASS, "meta.dates",
            ("datas não-ISO: " + "; ".join(bad_dates[:6])) if bad_dates else "datas ISO")

    # probability only with method (F25)
    invented = []
    for path, d in walk(meta):
        for k in d:
            if "probab" in k.lower() and d[k] is not None and not d.get("method"):
                invented.append(f"{path}.{k}")
    rep.add(FAIL if invented else PASS, "meta.probability",
            ("probabilidade sem `method`: " + ", ".join(invented[:5])) if invented else "nenhuma % sem método")

    # status coherence (derivable)
    results = meta.get("results") if isinstance(meta.get("results"), dict) else {}
    incoherent = []
    if status == "live" and not meta.get("live_at"):
        incoherent.append("status live sem live_at (D0 = READY_FOR_SALE)")
    if status == "closed" and not results.get("final"):
        incoherent.append("status closed sem results.final (fecha com `pull_analytics.py final --write-meta`)")
    if meta.get("deployed") is True and not meta.get("live_at") \
            and (meta.get("carrier_version") or {}).get("state") != "READY_FOR_SALE":
        incoherent.append("deployed:true sem live_at nem carrier READY_FOR_SALE (F29/F34)")
    if status == "live" and iter_dir is not None and not (iter_dir / "metrics" / "d00_baseline.json").exists():
        incoherent.append("status live sem metrics/d00_baseline.json")
    rep.add(FAIL if incoherent else PASS, "meta.status_coherence",
            "; ".join(incoherent) if incoherent else "status coerente com live_at/results")


# ─── cross-artifact (iteration dir) ─────────────────────────────────────────
def picked_locales(loc: dict) -> list[str]:
    """Locales the top_locales.py output picked: base + non-empty top2 slots."""
    out = []
    for key in ("base", "top2"):
        for row in loc.get(key) or []:
            if isinstance(row, dict) and row.get("locale"):
                out.append(row["locale"])
            elif isinstance(row, str):
                out.append(row)
    return out


def check_cross(meta: dict, iter_dir: Path, rep: Report):
    locales_all = meta.get("locales_all")
    if not isinstance(locales_all, list) or not locales_all:
        rep.add(FAIL, "cross.locales_all", "meta sem locales_all (lista dos locales que a iteração cobre)")
        locales_all = []
    declared = set(locales_all)

    lj = iter_dir / "research" / "locales.json"
    if not lj.exists():
        rep.add(FAIL, "cross.locales_json", "research/locales.json ausente (o extractor grava com top_locales.py --json)")
    else:
        try:
            loc = json.loads(lj.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            rep.add(FAIL, "cross.locales_json", f"research/locales.json ilegível: {exc}")
            loc = None
        if isinstance(loc, dict):
            if not loc.get("generator"):
                rep.add(FAIL, "cross.locales_generator",
                        "research/locales.json sem `generator` — escrito à mão, não pelo top_locales.py (F09)")
            else:
                rep.add(PASS, "cross.locales_generator", f"generator {loc['generator']}")
            picked = picked_locales(loc)
            missing = [l for l in picked if l not in declared]
            if declared and missing:
                rep.add(FAIL, "cross.locales", f"locales.json escolheu {missing} e o meta.locales_all não cobre")
            elif declared:
                rep.add(PASS, "cross.locales", f"locales_all cobre os {len(picked)} do locales.json")

    pm = iter_dir / "proposed" / "metadata"
    if pm.is_dir():
        dirs = sorted(d.name for d in pm.iterdir() if d.is_dir() and not d.name.startswith("."))
        not_locale = [d for d in dirs if not LOCALE_RX.match(d)]
        undeclared = [d for d in dirs if LOCALE_RX.match(d) and declared and d not in declared]
        bad = []
        if not_locale:
            bad.append(f"dir que não é locale na árvore do deploy: {not_locale} (variante vai em proposed/variants/)")
        if undeclared:
            bad.append(f"locale em proposed/ fora do locales_all: {undeclared}")
        rep.add(FAIL if bad else PASS, "cross.proposed_dirs",
                "; ".join(bad) if bad else f"{len(dirs)} locale(s) em proposed/metadata, todos declarados")

    conflicts = []
    for path, d in walk(meta):
        for k, v in d.items():
            if "conflict" not in k.lower():
                continue
            txt = json.dumps(v, ensure_ascii=False).lower()
            if "unresolved" in txt or "não resolvid" in txt or "nao resolvid" in txt:
                conflicts.append(f"{path}.{k}")
    bj = iter_dir / "research" / "baselines.json"
    if bj.exists():
        try:
            b = json.loads(bj.read_text(encoding="utf-8"))
            if isinstance(b, dict):
                cmp_ = b.get("compare") if isinstance(b.get("compare"), dict) else b
                if cmp_.get("diverges") and not (cmp_.get("resolution") or cmp_.get("registered")):
                    conflicts.append("research/baselines.json: divergência > 10% sem número de registro")
        except (json.JSONDecodeError, OSError):
            rep.add(FAIL, "cross.baseline_conflict", "research/baselines.json ilegível")
    rep.add(FAIL if conflicts else PASS, "cross.baseline_conflict",
            ("conflito de baseline em aberto: " + ", ".join(conflicts[:4])) if conflicts
            else "nenhum conflito de baseline em aberto")

    asc = iter_dir.parent.parent / "current" / "asc_app.json"
    if asc.exists() and declared:
        try:
            live = set(json.loads(asc.read_text(encoding="utf-8")).get("locales") or [])
            extra = sorted(declared - live) if live else []
            if extra:
                rep.add(WARN, "cross.asc_locales",
                        f"locales_all fora da listagem viva (current/asc_app.json): {extra} — criar a localização é decisão do brief")
        except (json.JSONDecodeError, OSError, AttributeError):
            rep.add(WARN, "cross.asc_locales", "current/asc_app.json ilegível")


# ─── entry points ───────────────────────────────────────────────────────────
def validate(target: Path, cross: bool = False) -> Report:
    rep = Report()
    meta_path = target / "meta.json" if target.is_dir() else target
    iter_dir = meta_path.parent
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        rep.add(FAIL, "meta.unreadable", f"{meta_path.name}: {exc}")
        return rep
    if not isinstance(meta, dict):
        rep.add(FAIL, "meta.unreadable", "meta.json não é objeto")
        return rep
    check_meta(meta, rep, iter_dir if target.is_dir() else None)
    if cross:
        check_cross(meta, iter_dir, rep)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target", help="iteration dir or meta.json")
    ap.add_argument("--cross", action="store_true", help="also check research/ and proposed/ against the meta")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    target = Path(args.target).expanduser()
    if not target.exists():
        print(f"não existe: {target}", file=sys.stderr)
        return 2
    rep = validate(target, cross=args.cross)
    if args.json:
        print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2))
    else:
        for r in rep.results:
            if r["status"] != PASS:
                print(f"[{r['status']}] {r['check']}: {r['message']}")
        n_fail = sum(r["status"] == FAIL for r in rep.results)
        print(f"meta_schema v{SCHEMA_VERSION}: {'OK' if rep.ok else f'{n_fail} FAIL'} "
              f"({len(rep.results)} checks{', --cross' if args.cross else ''})")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
check_research_schema.py — the research/ files of an iteration follow the column contract.

Why (FAILURES F16): the miner and the SERP analyst wrote CSVs without `Volume Source`
(`longtails_de.csv` had `long_tail,core_word,source,popularity,...`), the "astro-only" flag
went to free text, and no later stage could filter "bet without real volume" mechanically.
This script is the contract; the agent prompts quote the same headers.

Checked (only files that exist; a missing file is not this script's business):
  longtails_<store>_<YYYY-MM-DD>.csv   header LONGTAILS_HEADER, date in the name,
                                       Volume Source ∈ VOLUME_SOURCES on every row
  serp_winnability_<store>.csv         header SERP_HEADER, Volume Source ∈ VOLUME_SOURCES,
                                       SERP Measured ∈ {yes, no}, Score ∈ the 4 scores,
                                       Fit ∈ SCORED_FITS (FIT/EXPECTED/PARTIAL — MISMATCH is never scored)
  term_fit_<locale>.csv                a `Verdict` column, Verdict ∈ FIT_VERDICTS on every row
  apple_popularity_<locale>_<date>.json  locale, storefront, generator, keywords[].volume_source
                                       ∈ {apple-official, apple-below-cutoff, not-verified}
  serp_top10_<store>.json              {<term>: {measured, our_rank, top10[], pulled_at}}
  keyword_gap_<store>.csv              Term,Competitors In Top10,Our Rank,Gap

Usage:
  ./scripts/check_research_schema.py iterations/<iter_id>          # or the research/ dir itself
  ./scripts/check_research_schema.py <dir> --json

Exit 0 = every checked file follows the contract · 1 = at least one FAIL · 2 = no dir.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

VOLUME_SOURCES = ("apple-official", "apple-below-cutoff", "apple-ads-search-terms", "not-verified")
POPULARITY_SOURCES = ("apple-official", "apple-below-cutoff", "not-verified")
SCORES = ("DOMINATE", "CLIMB", "LOTTERY", "UNWINNABLE")
# aso-fit-checker verdicts (João 21/10/2026: "é esperado que um app desse nicho faça isso? ...
# se a frase despertar click, jóia, depois a gente faz"). EXPECTED = the niche leaders do it and
# we don't yet: allowed in name/subtitle/keywords, feature in research/feature_backlog.md.
# PARTIAL = polysemous term, composition feeder only. MISMATCH never reaches the SERP stage.
FIT_VERDICTS = ("FIT", "EXPECTED", "PARTIAL", "MISMATCH")
SCORED_FITS = ("FIT", "EXPECTED", "PARTIAL")

LONGTAILS_HEADER = ["Core Word", "Long Tail", "Source", "Popularity", "Official Pop", "Difficulty",
                    "Our Ranking", "Apps in Ranking", "Volume Source"]
SERP_HEADER = ["Term", "Fit", "Pop", "Official Pop", "Volume Source", "Diff", "Our Rank", "SERP Measured",
               "Top3 Owner (ratings)", "Own Rating", "Gap", "Score", "Target Position D28",
               "Protecting/Needed Tokens", "CPP Candidate", "Notes"]
GAP_HEADER = ["Term", "Competitors In Top10", "Our Rank", "Gap"]
# store_hints.py (App Store autocomplete per storefront, João 31/10/2026): discovery only, never
# volume. state keeps "the store has no suggestion" (empty) apart from "could not read" (#80b).
STORE_HINTS_HEADER = ["term", "store", "position", "seed", "query", "date", "source", "kind", "contains_seed",
                      "hits", "app_id", "app_title", "state"]


# MARK: - Checks

def _read_csv(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        return [h.strip() for h in (reader.fieldnames or [])], list(reader)


def _header_issues(path: Path, header: list[str], expected: list[str]) -> list[str]:
    missing = [c for c in expected if c not in header]
    if missing:
        return [f"{path.name}: header sem {', '.join(repr(m) for m in missing)} "
                f"(contrato: {','.join(expected)}; achado: {','.join(header)})"]
    return []


def _value_issues(path: Path, rows: list[dict], column: str, allowed: tuple[str, ...]) -> list[str]:
    bad = [(i + 2, (r.get(column) or "").strip()) for i, r in enumerate(rows)
           if (r.get(column) or "").strip() not in allowed]
    if not bad:
        return []
    sample = ", ".join(f"l.{n}={v!r}" for n, v in bad[:3])
    return [f"{path.name}: {len(bad)} linha(s) com {column} fora de {{{', '.join(allowed)}}} ({sample})"]


def check_longtails(path: Path) -> list[str]:
    issues = []
    if not re.fullmatch(r"longtails_[a-z]{2,3}_\d{4}-\d{2}-\d{2}\.csv", path.name):
        issues.append(f"{path.name}: nome fora do contrato longtails_<store>_<YYYY-MM-DD>.csv")
    header, rows = _read_csv(path)
    head = _header_issues(path, header, LONGTAILS_HEADER)
    issues += head
    if not head:
        issues += _value_issues(path, rows, "Volume Source", VOLUME_SOURCES)
    return issues


def check_serp(path: Path) -> list[str]:
    header, rows = _read_csv(path)
    issues = _header_issues(path, header, SERP_HEADER)
    if not issues:
        issues += _value_issues(path, rows, "Volume Source", VOLUME_SOURCES)
        issues += _value_issues(path, rows, "SERP Measured", ("yes", "no"))
        issues += _value_issues(path, rows, "Score", SCORES)
        issues += _value_issues(path, rows, "Fit", SCORED_FITS)
    return issues


def check_store_hints(path: Path) -> list[str]:
    header, rows = _read_csv(path)
    issues = _header_issues(path, header, STORE_HINTS_HEADER)
    if not issues:
        issues += _value_issues(path, rows, "state", ("ok", "empty", "not-verified"))
        ok = [r for r in rows if (r.get("state") or "").strip() == "ok"]
        issues += _value_issues(path, ok, "kind", ("app_name", "query"))
    return issues


def check_term_fit(path: Path) -> list[str]:
    header, rows = _read_csv(path)
    if "Verdict" not in header:
        return [f"{path.name}: sem coluna 'Verdict' (contrato: Term,Verdict,Reason,Inventory Feature,Live)"]
    return _value_issues(path, rows, "Verdict", FIT_VERDICTS)


def check_gap(path: Path) -> list[str]:
    header, _ = _read_csv(path)
    return _header_issues(path, header, GAP_HEADER)


def check_popularity(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path.name}: JSON ilegível ({exc})"]
    issues = [f"{path.name}: falta o campo {k!r}" for k in ("locale", "storefront", "generator") if not data.get(k)]
    kws = data.get("keywords")
    if not isinstance(kws, list):
        return issues + [f"{path.name}: falta keywords[]"]
    bad = [k.get("keyword") for k in kws if k.get("volume_source") not in POPULARITY_SOURCES]
    if bad:
        issues.append(f"{path.name}: {len(bad)} keyword(s) sem volume_source válido "
                      f"({{{', '.join(POPULARITY_SOURCES)}}}): {bad[:3]}")
    return issues


def check_serp_top10(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path.name}: JSON ilegível ({exc})"]
    if not isinstance(data, dict):
        return [f"{path.name}: esperado {{<term>: {{measured, our_rank, top10, pulled_at}}}}"]
    bad = [t for t, v in data.items() if not isinstance(v, dict) or "measured" not in v or "top10" not in v]
    return [f"{path.name}: {len(bad)} termo(s) sem measured/top10: {bad[:3]}"] if bad else []


RULES = [
    ("longtails_*.csv", check_longtails),
    ("serp_winnability_*.csv", check_serp),
    ("term_fit_*.csv", check_term_fit),
    ("keyword_gap_*.csv", check_gap),
    ("apple_popularity_*.json", check_popularity),
    ("serp_top10_*.json", check_serp_top10),
    ("store_hints_*.csv", check_store_hints),
]


def check_dir(research: Path) -> dict:
    results = []
    for pattern, fn in RULES:
        for path in sorted(research.glob(pattern)):
            issues = fn(path)
            results.append({"file": path.name, "status": "FAIL" if issues else "PASS", "issues": issues})
    return {"dir": str(research), "ok": all(r["status"] == "PASS" for r in results), "results": results}


# MARK: - CLI

def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    base = Path(args[0])
    research = base / "research" if (base / "research").is_dir() else base
    if not research.is_dir():
        print(f"não existe: {research}", file=sys.stderr)
        return 2
    report = check_dir(research)
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for r in report["results"]:
            print(f"[{r['status']}] {r['file']}")
            for issue in r["issues"]:
                print(f"       {issue}")
        n_fail = sum(1 for r in report["results"] if r["status"] == "FAIL")
        print(f"{len(report['results'])} arquivo(s) checados · {n_fail} FAIL")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

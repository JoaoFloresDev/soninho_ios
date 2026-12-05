#!/usr/bin/env python3
"""Oracle for meta_schema.py — each case is a failure that happened (FAILURES.md).

Positives (must FAIL): the real iter-03 shape (F32), a hand-written locales.json
(F09), `probability_pct` without method (F25), a literal checkpoint date (F33),
small mode without position targets (F33), a non-locale dir in proposed/ (F21),
a baseline conflict left "unresolved" (F13/F24).
Negatives (must stay silent): the canonical reference, a small iteration with
3 targets per store, a probability that declares its method, a cross-checked
iteration whose locales.json came from top_locales.py.

    python3 test_meta_schema.py
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import meta_schema as MS  # noqa: E402

REFERENCE = HERE.parent / "iterations" / "_reference" / "meta.json"
FIX = HERE / "fixtures" / "meta"
FAILURES = []


def expect(label, cond, detail=""):
    print(f"[{'ok  ' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(label)


def fails(rep):
    return {r["check"] for r in rep.results if r["status"] == "FAIL"}


def run_meta(meta):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "meta.json"
        p.write_text(json.dumps(meta), encoding="utf-8")
        return MS.validate(p)


def test_reference_passes():
    rep = MS.validate(REFERENCE)
    expect("reference (_reference/meta.json) → PASS", rep.ok, str(fails(rep)))
    rep = MS.validate(REFERENCE.parent)
    expect("reference as iteration dir (has d00_baseline) → PASS", rep.ok, str(fails(rep)))


def test_iter03_legacy_fails_cadence():
    rep = MS.validate(FIX / "iter03_legacy")
    f = fails(rep)
    expect("iter-03 shape (checkpoints strings + checkpoint_dates) → FAIL meta.cadence", "meta.cadence" in f, str(f))
    msg = next(r["message"] for r in rep.results if r["check"] == "meta.cadence")
    expect("  the message names the legacy format", "checkpoint_dates" in msg, msg)
    expect("iter-03 shape → FAIL meta.mode (no mode)", "meta.mode" in f, str(f))
    expect("iter-03 shape → FAIL status 'running' (v1 vocabulary)", "meta.status" in f, str(f))


def test_locales_generator():
    rep = MS.validate(FIX / "cross_bad", cross=True)
    f = fails(rep)
    expect("locales.json without generator → FAIL cross.locales_generator", "cross.locales_generator" in f, str(f))
    expect("non-locale dir in proposed/metadata → FAIL cross.proposed_dirs", "cross.proposed_dirs" in f, str(f))
    expect("baseline conflict 'unresolved' → FAIL cross.baseline_conflict", "cross.baseline_conflict" in f, str(f))
    rep = MS.validate(FIX / "cross_good", cross=True)
    expect("NEG: top_locales.py output (generator) + covered locales → PASS", rep.ok, str(fails(rep)))
    # without --cross the same bad dir passes: the cross checks are opt-in
    rep = MS.validate(FIX / "cross_bad")
    expect("NEG: cross checks only run with --cross", rep.ok, str(fails(rep)))


def test_locales_dropped():
    with tempfile.TemporaryDirectory() as d:
        it = Path(d) / "iter"
        (it / "research").mkdir(parents=True)
        m = json.loads((FIX / "cross_good" / "meta.json").read_text())
        m["locales_all"] = ["en-US", "es-ES", "pt-BR"]          # dropped the top-2 'hi'
        (it / "meta.json").write_text(json.dumps(m))
        (it / "research" / "locales.json").write_text((FIX / "cross_good" / "research" / "locales.json").read_text())
        f = fails(MS.validate(it, cross=True))
        expect("top-2 locale missing from locales_all → FAIL cross.locales", "cross.locales" in f, str(f))


def test_probability_needs_method():
    ref = json.loads(REFERENCE.read_text())
    m = copy.deepcopy(ref)
    m["success_criterion"]["targets"]["conservador"]["probability_pct"] = 45   # the real F25 shape
    expect("probability_pct without method → FAIL meta.probability", "meta.probability" in fails(run_meta(m)))
    m["success_criterion"]["targets"]["conservador"]["method"] = "bootstrap of 5 closed iterations, n=5"
    expect("NEG: probability_pct WITH method → PASS", run_meta(m).ok, str(fails(run_meta(m))))


def test_non_iso_dates():
    ref = json.loads(REFERENCE.read_text())
    m = copy.deepcopy(ref)
    m["cadence"]["checkpoints"][0]["date"] = "live_at+7 (estimativa 2026-10-13)"   # real F33 literal
    expect("checkpoint date literal → FAIL meta.cadence", "meta.cadence" in fails(run_meta(m)))
    m = copy.deepcopy(ref)
    m["planned_close_at"] = "fim de outubro"
    expect("planned_close_at not ISO → FAIL meta.dates", "meta.dates" in fails(run_meta(m)))
    m = copy.deepcopy(ref)
    m["live_at"] = "2026-08-31T12:00:00Z"
    expect("NEG: full ISO datetime is accepted", run_meta(m).ok, str(fails(run_meta(m))))


def test_small_mode_positions():
    ref = json.loads(REFERENCE.read_text())
    m = copy.deepcopy(ref)
    m["mode"] = "small"
    m["targets"]["positions"] = []
    expect("small without targets.positions → FAIL meta.positions", "meta.positions" in fails(run_meta(m)))
    m["targets"].pop("positions")
    expect("small with no `targets.positions` key → FAIL meta.positions", "meta.positions" in fails(run_meta(m)))
    m["targets"]["positions"] = [
        {"term": t, "store": "de", "baseline_rank": r, "target_rank": 10, "volume_source": "apple-official"}
        for t, r in (("haushaltsbuch", 41), ("ausgaben app", 251), ("budget planer", 77))]
    expect("NEG: small with 3 targets in the store → PASS", run_meta(m).ok, str(fails(run_meta(m))))
    m["targets"]["positions"].append({"term": "gastos", "store": "br", "baseline_rank": 12,
                                      "target_rank": 5, "volume_source": "apple-below-cutoff"})
    expect("small with 1 target in a 2nd store → FAIL (< 3 per store)", "meta.positions" in fails(run_meta(m)))
    m["targets"]["positions"] = m["targets"]["positions"][:3]
    m["targets"]["positions"][0]["volume_source"] = "astro-only"
    expect("volume_source outside the I2 vocabulary → FAIL", "meta.positions" in fails(run_meta(m)))


def test_status_coherence():
    ref = json.loads(REFERENCE.read_text())
    m = copy.deepcopy(ref)
    m["results"]["final"] = None
    expect("closed without results.final → FAIL", "meta.status_coherence" in fails(run_meta(m)))
    m = copy.deepcopy(ref)
    m["status"] = "live"
    m.pop("live_at")
    expect("live without live_at → FAIL", "meta.status_coherence" in fails(run_meta(m)))


def test_cli():
    py = sys.executable
    r = subprocess.run([py, str(HERE / "meta_schema.py"), str(FIX / "iter03_legacy"), "--json"],
                       capture_output=True, text=True)
    out = json.loads(r.stdout)
    expect("CLI legacy → exit 1 + {ok:false, results[]}", r.returncode == 1 and out["ok"] is False
           and all({"status", "check", "message"} <= set(x) for x in out["results"]), r.stderr)
    r = subprocess.run([py, str(HERE / "meta_schema.py"), str(FIX / "cross_good"), "--cross"],
                       capture_output=True, text=True)
    expect("CLI cross_good --cross → exit 0", r.returncode == 0, r.stdout + r.stderr)
    r = subprocess.run([py, str(HERE / "meta_schema.py"), "/nonexistent/iter"], capture_output=True, text=True)
    expect("CLI missing target → exit 2", r.returncode == 2)


def main():
    for t in (test_reference_passes, test_iter03_legacy_fails_cadence, test_locales_generator,
              test_locales_dropped, test_probability_needs_method, test_non_iso_dates,
              test_small_mode_positions, test_status_coherence, test_cli):
        t()
    print()
    if FAILURES:
        print(f"{len(FAILURES)} falha(s): {FAILURES}")
        return 1
    print("meta_schema: v2 enforced — legacy shape, invented %, literal dates and small-without-targets all caught")
    return 0


if __name__ == "__main__":
    sys.exit(main())

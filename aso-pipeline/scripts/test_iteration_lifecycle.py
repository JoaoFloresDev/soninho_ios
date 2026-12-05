#!/usr/bin/env python3
"""Oracle for the template lifecycle: init.sh → new_iteration.sh → promote_winner.sh.

Each case is a failure that happened (aso-layer audit 01/10/2026):
  F05  init.sh read the key from ~/private_keys/… and wrote a README pointing to
       two files that do not exist + `./scripts/deploy.sh` (fastlane).
  F01  init.sh defaulted the primary locale to pt-BR; the README carried it into a brief.
  F06  promote_winner.sh did `w.setdefault('history', …)` on the `[]` that init.sh
       creates → AttributeError → no app ever recorded a winner.
       new_iteration.sh seeded a keyword_candidates.md stub with "popularity ≥ 30".
  F07  new_iteration.sh wrote a meta without cadence/live_at; the fix never reached apps.

Runs fully offline (`--skip-sku`), in temporary dirs; touches no app.

    python3 test_iteration_lifecycle.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TPL = HERE.parent
sys.path.insert(0, str(HERE))
import meta_schema as MS  # noqa: E402

FAILURES = []


def expect(label, cond, detail=""):
    print(f"[{'ok  ' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(label)


def sh(*args, cwd=None):
    return subprocess.run(list(args), capture_output=True, text=True, cwd=cwd)


def init(target, *extra):
    return sh("bash", str(TPL / "init.sh"), "--target", str(target), "--app-id", "1234567890",
              "--bundle-id", "com.gambitstudio.fakeapp", "--app-name", "Fake App", "--skip-sku", *extra)


def all_text(root):
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".sh", ".md", ".json"):
            yield p, p.read_text(encoding="utf-8", errors="replace")


def test_init(tmp):
    target = tmp / "app" / "aso-pipeline"
    r = init(target)
    expect("init --skip-sku → exit 0 (offline)", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
    if r.returncode != 0:
        return None
    hits = [str(p.relative_to(target)) for p, t in all_text(target) if "private_keys" in t]
    expect("no `private_keys` anywhere in the created pipeline (F05)", not hits, str(hits))
    expect("no scripts/deploy.sh in the created pipeline (fastlane — F06)", not (target / "scripts" / "deploy.sh").exists())
    readme = (target / "README.md").read_text()
    expect("README never mentions deploy.sh", "deploy.sh" not in readme)
    dead = []
    for m in re.finditer(r"~/Documents/GambitStudio/[\w./-]+", readme + (target / "reports" / "aso_learnings.md").read_text()):
        p = Path(os.path.expanduser(m.group(0).rstrip(".")))
        if not p.exists():
            dead.append(m.group(0))
    expect("every lab path the README/learnings cite exists (no dead link)", not dead, str(dead))
    expect("primary locale is NOT defaulted to pt-BR when it was not read (F01)",
           "`pt-BR`" not in readme and "not read yet" in readme, readme[:300])
    expect("registry files are lists", all(json.loads((target / "registry" / f"{n}.json").read_text()) == []
                                           for n in ("winners", "keywords_tested")))
    leftovers = [str(p.name) for p, t in all_text(target / "scripts") if re.search(r"__APP_(ID|BUNDLE_ID|SKU|NAME)__", t)]
    expect("placeholders substituted in every copied script", not leftovers, str(leftovers))
    expect("test files are not copied into the app", not list((target / "scripts").glob("test_*.py")))
    manifest = target / "scripts" / ".template_manifest.json"
    expect("scripts/.template_manifest.json written (drift detector reads it)",
           manifest.exists() and "meta_schema.py" in json.loads(manifest.read_text()).get("files", {}))
    r2 = init(target)
    expect("init refuses to overwrite an existing target", r2.returncode != 0)
    r3 = init(tmp / "app2" / "aso-pipeline", "--primary-locale", "en-US")
    expect("explicit --primary-locale is honored", r3.returncode == 0 and "`en-US`" in
           (tmp / "app2" / "aso-pipeline" / "README.md").read_text())
    return target


def test_new_iteration(target):
    r = sh("bash", "scripts/new_iteration.sh", "text", "de-DE", "keywords", cwd=target)
    expect("new_iteration.sh → exit 0", r.returncode == 0, r.stderr)
    iters = sorted((target / "iterations").glob("*_iter-01-*"))
    expect("iteration dir created", len(iters) == 1, str(iters))
    if not iters:
        return None
    it = iters[0]
    rep = MS.validate(it)
    expect("meta.json from new_iteration.sh passes meta_schema v2", rep.ok,
           str([r for r in rep.results if r["status"] == "FAIL"]))
    # the app-side copy of the validator agrees (the copy is what the chain runs)
    r = sh(sys.executable, str(target / "scripts" / "meta_schema.py"), str(it))
    expect("the app's own copy of meta_schema.py also passes it", r.returncode == 0, r.stdout)
    expect("no keyword_candidates.md stub with a pop>=30 filter (F06)",
           not (it / "research" / "keyword_candidates.md").exists())
    meta = json.loads((it / "meta.json").read_text())
    expect("meta has mode, cadence ISO, quarantine 14/30, targets.positions",
           meta.get("mode") == "standard" and meta["quarantine"] == {"before_days": 14, "after_days": 30}
           and all(MS.is_iso(c["date"]) for c in meta["cadence"]["checkpoints"])
           and isinstance(meta["targets"]["positions"], list))
    r = sh("bash", "scripts/new_iteration.sh", "text", "de-DE", "keywords", "--mode", "small", cwd=target)
    small = sorted((target / "iterations").glob("*_iter-02-*"))
    expect("--mode small → iter-02 created", r.returncode == 0 and len(small) == 1, r.stdout + r.stderr)
    if small:
        f = {x["check"] for x in MS.validate(small[0]).results if x["status"] == "FAIL"}
        expect("small iteration fails meta.positions until the targets are filled", f == {"meta.positions"}, str(f))
    return it


def test_promote(target, it):
    reg = target / "registry" / "winners.json"
    reg.write_text("[]")
    r = sh("bash", "scripts/promote_winner.sh", str(it), cwd=target)
    expect("promote_winner without results.final → refuses (exit 2)", r.returncode == 2, r.stdout + r.stderr)
    expect("  registry untouched on refusal", json.loads(reg.read_text()) == [])

    meta = json.loads((it / "meta.json").read_text())
    meta["status"], meta["live_at"] = "live", "2026-08-31"
    meta["results"]["final"] = {"RR": 1.21, "IC_low": 0.81, "IC_high": 1.81, "n_alvo": 45,
                                "veredito": "não é do texto", "fonte": "pull_analytics.py"}
    (it / "meta.json").write_text(json.dumps(meta))
    r = sh("bash", "scripts/promote_winner.sh", str(it.relative_to(target)), cwd=target)
    w = json.loads(reg.read_text())
    expect("promote_winner with registry [] → exit 0 (F06 crash fixed)", r.returncode == 0, r.stdout + r.stderr)
    expect("winners.json is a list with 1 entry", isinstance(w, list) and len(w) == 1, str(w)[:200])
    m2 = json.loads((it / "meta.json").read_text())
    expect("meta closed with the script's verdict mapped (não é do texto → inconclusive)",
           m2["status"] == "closed" and m2["verdict"] == "inconclusive" and m2["actual_closed_at"])
    expect("closed meta still passes the schema", MS.validate(it).ok,
           str([x for x in MS.validate(it).results if x["status"] == "FAIL"]))
    r = sh("bash", "scripts/promote_winner.sh", str(it), cwd=target)
    expect("re-running is idempotent (still 1 entry)", r.returncode == 0 and len(json.loads(reg.read_text())) == 1)
    reg.write_text(json.dumps({"history": [{"iter_id": "older", "verdict": "won"}]}))
    r = sh("bash", "scripts/promote_winner.sh", str(it), "won", cwd=target)
    w = json.loads(reg.read_text())
    expect("legacy {history:[...]} registry is migrated to a list", r.returncode == 0 and isinstance(w, list)
           and [e["iter_id"] for e in w] == ["older", m2["iter_id"]], str(w)[:200])
    txt = (TPL / "scripts" / "promote_winner.sh").read_text()
    expect("promote_winner never calls fastlane", "fastlane sync" not in txt and "setdefault('history'" not in txt)


def test_upgrade(tmp):
    target = tmp / "old" / "aso-pipeline"
    (target / "scripts").mkdir(parents=True)
    (target / "README.md").write_text("# ASO Pipeline — Old App\n\nApp ID: `999`\nBundle ID: `com.gambitstudio.old`\n")
    (target / "scripts" / "deploy.sh").write_text("fastlane sync_metadata\n")
    (target / "scripts" / "pull_analytics.py").write_text('APP_SKU = os.environ.get("APP_SKU", "OLDSKU")  # x\n')
    r = sh("bash", str(TPL / "init.sh"), "--upgrade-scripts", "--target", str(target), "--app-id", "999", "--skip-sku")
    expect("--upgrade-scripts → exit 0", r.returncode == 0, r.stdout + r.stderr)
    expect("  deploy.sh removed from the app", not (target / "scripts" / "deploy.sh").exists())
    baks = list((target / "scripts").glob(".bak-*/deploy.sh"))
    expect("  previous copies kept in scripts/.bak-<date>/", len(baks) == 1)
    pa = (target / "scripts" / "pull_analytics.py").read_text()
    expect("  bundle id / SKU recovered from the app's own copies", "com.gambitstudio.old" in pa and '"OLDSKU"' in pa)
    expect("  meta_schema.py now in the app", (target / "scripts" / "meta_schema.py").exists())


def main():
    tmp = Path(tempfile.mkdtemp(prefix="aso-lifecycle-"))
    try:
        target = test_init(tmp)
        if target:
            it = test_new_iteration(target)
            if it:
                test_promote(target, it)
        test_upgrade(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print()
    if FAILURES:
        print(f"{len(FAILURES)} falha(s): {FAILURES}")
        return 1
    print("lifecycle: init → new_iteration → promote_winner closes with the number and records it")
    return 0


if __name__ == "__main__":
    sys.exit(main())

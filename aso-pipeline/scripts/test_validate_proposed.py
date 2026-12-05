#!/usr/bin/env python3
"""Tests for validate_proposed.py — real cases of the app-test iteration (fixtures/validate).

Positives (P7/P4, DESIGN I2.3): `pt-BR__sem-casal` -> BLOCKER not-a-locale; `faste` (da),
`παγια` (el), `dagliga` (sv) -> BLOCKER term-not-in-research (one per locale, 3 total);
`excel` -> BLOCKER trademark WITHOUT brand_exceptions.json and WARN trademark-approved WITH
João's approved exception (both sides); an exception missing a field is ignored; `financial`
twice (P4, live en-US) -> BLOCKER dup; `finance` with category FINANCE -> WARN category-dup.
Negatives that must stay silent: N1 `kostenlos` in de-DE keywords, N2 `pdf`, N7 CJK 2-char
tokens, and a 92-char keywords field (no "fill the budget" nag).
Run: /usr/local/bin/python3 test_validate_proposed.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_proposed as vp  # noqa: E402

FIX = HERE / "fixtures" / "validate"
PIPE = FIX / "pipeline"
P7 = PIPE / "iterations" / "2026-09-30_iter-p7"
P4 = PIPE / "iterations" / "2026-09-30_iter-p4-dup"
NO_EXC = FIX / "does-not-exist.json"
FAILS: list[str] = []
PASSES = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASSES
    if cond:
        PASSES += 1
    else:
        FAILS.append(f"{name}: {detail}")


def run(iter_dir: Path, exceptions: Path = NO_EXC) -> dict:
    return vp.validate(iter_dir, PIPE / "current" / "metadata", PIPE / "current" / "asc_app.json",
                       exceptions, vp.DEFAULT_BRANDS)


def codes(items, code, locale=None):
    return [i for i in items if i["code"] == code and (locale is None or i["locale"] == locale)]


def text(items) -> str:
    return json.dumps(items, ensure_ascii=False)


# ── P7 without exception ──
rep = run(P7)
B, W = rep["blockers"], rep["warnings"]
check("p7.not-a-locale", [i["locale"] for i in codes(B, "not-a-locale")] == ["pt-BR__sem-casal"], text(codes(B, "not-a-locale")))
check("p7.variant-not-validated", "pt-BR__sem-casal" not in rep["locales"])
tnr = codes(B, "term-not-in-research")
check("p7.term-not-in-research.x3", sorted(i["locale"] for i in tnr) == ["da", "el", "sv"], text(tnr))
for loc, tok in (("da", "faste"), ("el", "παγια"), ("sv", "dagliga")):
    check(f"p7.term-not-in-research.{tok}", any(tok in i["message"] for i in codes(B, "term-not-in-research", loc)),
          text(codes(B, "term-not-in-research", loc)))
tm = codes(B, "trademark")
check("p7.trademark", sorted(i["locale"] for i in tm) == ["da", "el", "sv"] and all("'excel'" in i["message"] for i in tm), text(tm))
check("p7.no-approved-without-file", not codes(W, "trademark-approved"))
check("p7.category-dup", any("finance" in i["message"] for i in codes(W, "category-dup", "en-US")), text(W))
check("p7.exit-blockers", not rep["ok"])

# ── P4: live en-US with `financial` twice ──
rep4 = run(P4)
dup = codes(rep4["blockers"], "dup", "en-US")
check("p4.dup", any("financial" in i["message"] for i in dup), text(dup))

# ── the approved exception turns the BLOCKER into a WARN (other side of the test) ──
rep_ok = run(P7, FIX / "brand_exceptions.approved.json")
check("exception.no-trademark-blocker", not codes(rep_ok["blockers"], "trademark"), text(codes(rep_ok["blockers"], "trademark")))
appr = codes(rep_ok["warnings"], "trademark-approved")
check("exception.warn", sorted(i["locale"] for i in appr) == ["da", "el", "sv"] and all("João" in i["message"] for i in appr), text(appr))
check("exception.other-blockers-stay", len(codes(rep_ok["blockers"], "term-not-in-research")) == 3
      and codes(rep_ok["blockers"], "not-a-locale"))
# exception for another locale only does not cover da
with tempfile.TemporaryDirectory() as tmp:
    only_fr = Path(tmp) / "be.json"
    only_fr.write_text(json.dumps([{"term": "excel", "locales": ["fr-FR"], "approved_by": "João",
                                    "date": "2026-10-01", "reason": "x"}]), encoding="utf-8")
    rep_fr = run(P7, only_fr)
    check("exception.locale-scoped", sorted(i["locale"] for i in codes(rep_fr["blockers"], "trademark")) == ["da", "el", "sv"])
# incomplete exception (no approved_by) is ignored
rep_bad = run(P7, FIX / "brand_exceptions.incomplete.json")
check("exception.incomplete-ignored", len(codes(rep_bad["blockers"], "trademark")) == 3, text(codes(rep_bad["blockers"], "trademark")))
check("exception.incomplete-warned", any("approved_by" in i["message"] for i in codes(rep_bad["warnings"], "brand-exception-invalid")))

# ── negatives ──
everything = rep["blockers"] + rep["warnings"]
check("n1.kostenlos-silent", not [i for i in everything if "kostenlos" in i["message"]], text(everything))
check("n1.de-DE-clean", not [i for i in everything if i["locale"] == "de-DE"], text([i for i in everything if i["locale"] == "de-DE"]))
check("n2.pdf-silent", not [i for i in everything if "pdf" in i["message"]])
for loc in ("ja", "ko"):
    check(f"n7.{loc}-clean", not [i for i in everything if i["locale"] == loc], text([i for i in everything if i["locale"] == loc]))
check("n7.zh-only-category", [i["code"] for i in everything if i["locale"] == "zh-Hans"] == ["category-dup"],
      text([i for i in everything if i["locale"] == "zh-Hans"]))
uk_kw = (P7 / "proposed" / "metadata" / "uk" / "keywords.txt").read_text(encoding="utf-8").strip()
check("budget.92-chars-fixture", len(uk_kw) == 92, str(len(uk_kw)))
check("budget.uk-clean", not [i for i in everything if i["locale"] == "uk"])
check("budget.no-nag", not [i for i in everything if "fill" in i["message"].lower() or "budget" in i["code"]])

# ── unit cases of the rules ──
ctx = {"brands": {}, "exceptions": [], "category_words": lambda loc: set(), "corpus": lambda loc: ("", 0)}
iss = vp.check_locale("pt-BR", {"keywords": "orcamento,orçamento,budget app"}, {"keywords": "orcamento,orçamento,budget app"}, ctx)
check("unit.accent-dup", any(i["code"] == "dup" and "orçamento" in i["message"] for i in iss), text(iss))
check("unit.app-token", any(i["code"] == "app-token" for i in iss), text(iss))
iss = vp.check_locale("es-ES", {"keywords": "gestión,ahorro"}, {"keywords": "ahorro"},
                      dict(ctx, corpus=lambda loc: (vp.fold("gestion ahorro"), 1)))
check("unit.accent-new-warn", any(i["code"] == "accent" for i in iss) and not [i for i in iss if i["severity"] == "BLOCKER"], text(iss))
iss = vp.check_locale("de-DE", {"keywords": "kostenlos,übersicht"}, {"keywords": "kostenlos"},
                      dict(ctx, corpus=lambda loc: (vp.fold("kostenlos übersicht"), 1)))
check("unit.accent-scope-de-silent", not any(i["code"] == "accent" for i in iss), text(iss))
iss = vp.check_locale("es-ES", {"keywords": "año,ahorro"}, {"keywords": "ahorro"},
                      dict(ctx, corpus=lambda loc: (vp.fold("año ahorro"), 1)))
check("unit.accent-enye-kept", not any(i["code"] == "accent" for i in iss), text(iss))
iss = vp.check_locale("pt-BR", {"keywords": "a,b,c,d,e1"}, {"keywords": ""},
                      dict(ctx, corpus=lambda loc: ("a b c d e1", 1),
                           rebuild_overrides={"pt-BR": {"approved_by": "João", "date": "2026-10-01", "reason": "x"}}))
check("unit.rebuild-override-lifts-ceiling",
      not any(i["code"] == "too-many-new" for i in iss) and any(i["code"] == "rebuild-approved" for i in iss), text(iss))
iss = vp.check_locale("pt-BR", {"keywords": "a,b,c,d,zz9"}, {"keywords": ""},
                      dict(ctx, corpus=lambda loc: ("a b c d", 1),
                           rebuild_overrides={"pt-BR": {"approved_by": "João", "date": "2026-10-01", "reason": "x"}}))
check("unit.rebuild-override-keeps-research-rule", any(i["code"] == "term-not-in-research" for i in iss), text(iss))
import tempfile as _tf
_d = Path(_tf.mkdtemp()); (_d / "meta.json").write_text(json.dumps({"rebuild_overrides": {"ja": {"approved_by": "", "date": "2026-10-01", "reason": "x"}}}))
_o, _p = vp.load_rebuild_overrides(_d)
check("unit.rebuild-override-needs-approver", _o == {} and _p, f"{_o} {_p}")
iss = vp.check_locale("pt-BR", {"keywords": "a,b,c,d,e1"}, {"keywords": ""}, dict(ctx, corpus=lambda loc: ("a b c d e1", 1)))
check("unit.too-many-new", any(i["code"] == "too-many-new" for i in iss), text(iss))
iss = vp.check_locale("hi", {"keywords": "मासिक"}, {"keywords": "मासिक", "name": "मेरा खर्च: डेली बजट ट्रैकर",
                                                       "subtitle": "पैसे का हिसाब रखें आसानी से"}, ctx)
check("unit.devanagari-no-false-dup", not iss, text(iss))
check("unit.cjk-in-corpus", vp.in_corpus("固定費", vp.fold("固定費 節約")) and not vp.in_corpus("固定支出", "固定費"))
check("unit.latin-word-boundary", not vp.in_corpus("faste", vp.fold("fastest")) and vp.in_corpus("faste", "faste udgifter"))

# ── CLI ──
proc = subprocess.run([sys.executable, str(HERE / "validate_proposed.py"), str(P7),
                       "--brand-exceptions", str(NO_EXC)], capture_output=True, text=True)
check("cli.exit1", proc.returncode == 1, f"rc={proc.returncode}")
check("cli.no-fill-budget", "fill the budget" not in proc.stdout)
with tempfile.TemporaryDirectory() as tmp:
    clean = Path(tmp) / "pipe"
    shutil.copytree(PIPE, clean)
    it = clean / "iterations" / "2026-09-30_iter-p7" / "proposed" / "metadata"
    for d in it.iterdir():
        if d.name not in ("uk", "ja", "ko", "de-DE"):
            shutil.rmtree(d)
    proc = subprocess.run([sys.executable, str(HERE / "validate_proposed.py"), str(it.parent.parent)],
                          capture_output=True, text=True)
    check("cli.clean-exit0", proc.returncode == 0, f"rc={proc.returncode} {proc.stdout[-400:]}")

if FAILS:
    print("\n".join(f"FAIL {f}" for f in FAILS))
    print(f"validate_proposed: {len(FAILS)} falha(s), {PASSES} ok")
    sys.exit(1)
print(f"validate_proposed: {PASSES} checks ok — P7 (not-a-locale, term-not-in-research x3, trademark, "
      f"trademark-approved, category-dup), P4 dup, N1/N2/N7 e 92 chars silenciosos")

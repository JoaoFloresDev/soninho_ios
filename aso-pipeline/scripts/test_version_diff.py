#!/usr/bin/env python3
"""Tests for version_diff.py — the real F27 case (promo not inherited in 16 locales)
plus the negatives that must stay quiet.

    python3 test_version_diff.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import version_diff as vd  # noqa: E402

FX = HERE / "fixtures" / "version_diff"
REAL_LOST = ["cs", "da", "el", "fi", "he", "hi", "hu", "ms", "nl-NL", "no", "pl", "ru", "sv", "th", "uk", "vi"]

FAILS: list = []


def check(name, cond, detail=""):
    print(f"[{'ok' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def run_cli(*args):
    p = subprocess.run([sys.executable, str(HERE / "version_diff.py"), *args], capture_output=True, text=True)
    return p.returncode, p.stdout


def test_real_promo_regression():
    prev, _ = vd.load(str(FX / "prev.json"))
    nxt, _ = vd.load(str(FX / "next.json"))
    out = vd.diff(prev, nxt)
    check("real: promotionalText perdido nos 16 locales do F27",
          out["regressions"].get("promotionalText") == REAL_LOST, out["regressions"].get("promotionalText"))
    check("real: só o promo regrediu (description/keywords herdaram)",
          set(out["regressions"]) == {"promotionalText"}, list(out["regressions"]))
    check("real: restore traz o texto da versão anterior pra copiar antes do 1º PATCH",
          set(out["restore"]) == set(REAL_LOST) and all(out["restore"][loc]["promotionalText"] for loc in REAL_LOST))
    check("real: whatsNew vazio nos 29 aparece como whats_new_empty, não como regressão",
          len(out["whats_new_empty"]) == 29 and "whatsNew" not in out["regressions"])
    check("real: nenhum locale sumiu", out["missing_locales"] == [])


def test_cli_exit_and_json():
    code, stdout = run_cli("--prev", str(FX / "prev.json"), "--next", str(FX / "next.json"), "--json")
    data = json.loads(stdout)
    check("cli: exit 1 com regressão", code == 1, code)
    check("cli: --json .regressions.promotionalText = 16", len(data["regressions"]["promotionalText"]) == 16)


def test_negative_identical():
    prev, _ = vd.load(str(FX / "prev.json"))
    out = vd.diff(prev, prev)
    check("negativo: versão igual à anterior → 0 regressão", not out["regressions"] and not out["changed"])


def test_negative_rewrite_is_change_not_regression():
    prev = {"en-US": {"description": "old text", "promotionalText": "old promo"}}
    nxt = {"en-US": {"description": "new text", "promotionalText": "old promo"}}
    out = vd.diff(prev, nxt, touched={"description"})
    check("negativo: description reescrita e tocada → changed, não regressão nem untouched",
          out["changed"] == {"description": ["en-US"]} and not out["regressions"] and not out["untouched_changed"])


def test_untouched_field_changed():
    prev = {"de-DE": {"keywords": "a,b", "promotionalText": "promo", "subtitle": "x"}}
    nxt = {"de-DE": {"keywords": "c,d", "promotionalText": "", "subtitle": "y"}}
    out = vd.diff(prev, nxt, touched={"keywords", "subtitle"})
    check("verifier: promo perdido num deploy que só tocou keywords/subtitle = untouched_changed",
          out["untouched_changed"] == {"promotionalText": ["de-DE"]}, out["untouched_changed"])


def test_missing_locale():
    out = vd.diff({"en-US": {"description": "x"}, "fr-FR": {"description": "y"}}, {"en-US": {"description": "x"}})
    check("locale que sumiu na versão nova é reportado", out["missing_locales"] == ["fr-FR"])


def test_snapshot_and_dir_inputs():
    snap = {"version_locs": {"en-US": {"promotionalText": None, "description": "d"}},
            "info_locs": {"en-US": {"name": "N", "subtitle": "S"}}}
    rows = vd.normalize(snap)
    check("snapshot do deployer: info_locs entram como name/subtitle", rows["en-US"].get("name") == "N")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for loc, promo in (("en-US", "p"), ("pt-BR__variant", "v")):
            (root / loc).mkdir()
            (root / loc / "promotional_text.txt").write_text(promo + "\n")
        rows, _ = vd.load(str(root))
        check("diretório: variante (pt-BR__x) não conta como locale", set(rows) == {"en-US"}, list(rows))


def test_unreadable_is_exit_2():
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        fh.write("{not json")
    code, stdout = run_cli("--prev", fh.name, "--next", str(FX / "next.json"), "--json")
    check("ilegível → exit 2 (nunca 0, #80b)", code == 2 and "unreadable" in stdout, (code, stdout[:80]))
    code, _ = run_cli("--prev", "/nonexistent/x.json", "--next", str(FX / "next.json"))
    check("arquivo ausente → exit 2", code == 2, code)


def test_online_filters_platform():
    calls = []
    versions = {"data": [
        {"id": "mac", "attributes": {"platform": "MAC_OS", "appStoreState": "READY_FOR_SALE", "versionString": "9"}},
        {"id": "ios", "attributes": {"platform": "IOS", "appStoreState": "READY_FOR_SALE", "versionString": "1.1"}},
    ]}
    locs = {"data": [{"attributes": {"locale": "en-US", "promotionalText": "p"}}]}

    def get(path):
        calls.append(path)
        return versions if "appStoreVersions?" in path else locs

    rows, label = vd.load_online("123", "live", "IOS", get=get)
    check("online: filter[platform]=IOS na URL", "filter[platform]=IOS" in calls[0], calls[0])
    check("online: escolhe a IOS mesmo com MAC_OS primeiro (#85b)", "/appStoreVersions/ios/" in calls[1], calls[1])


def test_fixtures_have_no_app_name():
    import re

    bad = [p.name for p in FX.rglob("*") if p.is_file()
           and re.search(r"meus.?gastos|controle-de-gastos|6502218501|my expenses", p.read_text(), re.I)]
    check("fixtures sem nome do app (lab auto-contido)", not bad, bad)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print(f"\nversion_diff: {len(FAILS)} falha(s)" if FAILS else "\nversion_diff: ok")
    sys.exit(1 if FAILS else 0)

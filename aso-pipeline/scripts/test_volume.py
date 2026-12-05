#!/usr/bin/env python3
"""Tests for volume.py — fake Platform API client, no network.

Cases (done_when I2.1): term in Apple's list -> apple-official; query ok and term absent ->
apple-below-cutoff; HTTP 4xx/5xx -> not-verified, NEVER apple-below-cutoff (#80b);
`orcamento` (store field, no accent) and `orçamento` (what users type) are BOTH queried;
a suggest value never changes `volume_source` (the suggestions endpoint ignores the country).
Plus: --iter gathers pool + candidates + long tails, the contract fields are present
(locale, storefront, generator, keywords[].volume_source) and the CLI exit code is 3
when nothing could be verified.
Run: /usr/local/bin/python3 test_volume.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import volume  # noqa: E402

kp = volume._load_kp()
FIX = HERE / "fixtures" / "volume" / "pipeline"
ITER = FIX / "iterations" / "2026-10-01_iter-xx-fixture"
FAILS: list[str] = []
PASSES = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASSES
    if cond:
        PASSES += 1
    else:
        FAILS.append(f"{name}: {detail}")


class FakeClient:
    """insights: listed terms -> rows (or an HTTP status for every call); suggest: fixed list."""

    def __init__(self, listed: dict[str, int] | None = None, insights_status: int = 200,
                 suggest: dict[str, int] | None = None, suggest_status: int = 200):
        self.listed = listed or {}
        self.insights_status = insights_status
        self.suggest = suggest or {}
        self.suggest_status = suggest_status
        self.queried: list[str] = []

    def request(self, method, path, body=None, params=None):
        if path == kp.INSIGHTS_PATH:
            terms = next(f["value"] for f in body["filters"] if f["field"] == "searchTerm")
            self.queried.extend(terms)
            if self.insights_status != 200:
                return self.insights_status, None, '{"error":"boom"}'
            rows = [{"searchTerm": t, "month": "2026-08", "genre": "FINANCE", "searchPopularity1to100": p,
                     "searchPopularityInGenre": p, "rankInGenre": 100, "searchPopularity1to5": 3}
                    for t, p in self.listed.items() if t in terms]
            return 200, {"result": {"rows": rows}}, "{}"
        if self.suggest_status != 200:
            return self.suggest_status, None, "{}"
        return 200, {"result": [{"text": t, "popularity": p} for t, p in self.suggest.items()]}, "{}"


def by_kw(result: dict) -> dict:
    return {k["keyword"]: k for k in result["keywords"]}


# ok / below cutoff
res = volume.collect("de-DE", "DE", volume.expand_spellings(["haushaltsbuch", "ausgaben"], []),
                     app_id="1", client=FakeClient(listed={"haushaltsbuch": 56}, suggest={"ausgaben": 8}), kp=kp)
kws = by_kw(res)
# fold só desacentua letra LATINA (#108): kana/devanágari/cirílico/ñ ficam
for raw, want in (("orçamento", "orcamento"), ("Übersicht", "ubersicht"), ("año", "año"),
                  ("かけいぼ", "かけいぼ"), ("シンプル家計簿", "シンプル家計簿"), ("मासिक बजट", "मासिक बजट"), ("й", "й")):
    check(f"fold.{raw}", volume.fold(raw) == want, f"{volume.fold(raw)!r} != {want!r}")
check("ok", kws["haushaltsbuch"]["volume_source"] == "apple-official", kws["haushaltsbuch"]["volume_source"])
check("abaixo_do_corte", kws["ausgaben"]["volume_source"] == "apple-below-cutoff", kws["ausgaben"]["volume_source"])
check("suggest_does_not_set_volume", kws["ausgaben"]["suggest"]["state"] == "ok"
      and kws["ausgaben"]["volume_source"] == "apple-below-cutoff", "suggest 8 must not make it official")
check("contract.fields", all(res.get(k) for k in ("locale", "storefront", "generator"))
      and res["generator"] == "volume.py" and res["storefront"] == "DE", str({k: res.get(k) for k in ("locale", "storefront", "generator")}))

# HTTP errors -> not-verified, never below cutoff
for status in (400, 403, 429, 500, 503, 0):
    res = volume.collect("de-DE", "DE", volume.expand_spellings(["haushaltsbuch"], []), app_id="1",
                         client=FakeClient(insights_status=status, suggest={"haushaltsbuch": 42}), kp=kp)
    vs = res["keywords"][0]["volume_source"]
    check(f"http{status}.not_verified", vs == "not-verified", vs)
    check(f"http{status}.summary", res["terms"]["haushaltsbuch"]["volume_source"] == "not-verified")

# suggest down does not touch the official state
res = volume.collect("de-DE", "DE", volume.expand_spellings(["haushaltsbuch"], []), app_id="1",
                     client=FakeClient(listed={"haushaltsbuch": 56}, suggest_status=500), kp=kp)
check("suggest_down.official_kept", res["keywords"][0]["volume_source"] == "apple-official")

# accents: both spellings queried, from the term itself and from the live metadata corpus
fake = FakeClient(listed={"orçamento": 5})
terms, corpus = volume.iter_terms(ITER, "pt-BR", "br")
check("iter.pool", "controle de gastos" in terms, str(terms))
check("iter.longtails", "planilha de gastos" in terms, str(terms))
check("iter.live_keywords", "orcamento" in terms, str(terms))
res = volume.collect("pt-BR", "BR", volume.expand_spellings(terms, corpus), app_id="1", client=fake, kp=kp)
check("accent.both_queried", "orcamento" in fake.queried and "orçamento" in fake.queried, str(fake.queried))
kws = by_kw(res)
check("accent.rows", kws["orçamento"]["spelling_of"] == "orcamento" and kws["orcamento"]["volume_source"] == "apple-below-cutoff")
check("accent.summary_best", res["terms"]["orcamento"]["volume_source"] == "apple-official"
      and res["terms"]["orcamento"]["best_spelling"] == "orçamento", json.dumps(res["terms"]["orcamento"], ensure_ascii=False))
fake = FakeClient()
volume.collect("pt-BR", "BR", volume.expand_spellings(["Orçamento"], []), app_id="1", client=fake, kp=kp)
check("accent.fold_added", set(fake.queried) == {"orçamento", "orcamento"}, str(fake.queried))

# CLI: nothing verifiable -> exit 3, file still written (no network: a GAMBIT_LAB whose client fails)
with tempfile.TemporaryDirectory() as tmp:
    lab = Path(tmp) / "lab"
    (lab / "scripts" / "apple-ads").mkdir(parents=True)
    src = Path(kp.__file__).read_text(encoding="utf-8")
    (lab / "scripts" / "apple-ads" / "keyword_popularity.py").write_text(src, encoding="utf-8")
    (lab / "scripts" / "apple-ads" / "searchads_client.py").write_text(
        "class SearchAdsClient:\n    def request(self, *a, **k):\n        return 503, None, 'down'\n", encoding="utf-8")
    env = dict(os.environ, GAMBIT_LAB=str(lab))
    out = Path(tmp) / "out"
    proc = subprocess.run([sys.executable, str(HERE / "volume.py"), "--locale", "de-DE", "--terms", "haushaltsbuch",
                           "--out", str(out), "--app-id", "1"], env=env, capture_output=True, text=True)
    check("cli.exit3", proc.returncode == 3, f"rc={proc.returncode} {proc.stderr[-300:]}")
    files = list(out.glob("apple_popularity_de-DE_*.json"))
    check("cli.file", len(files) == 1 and json.loads(files[0].read_text())["keywords"][0]["volume_source"] == "not-verified")

if FAILS:
    print("\n".join(f"FAIL {f}" for f in FAILS))
    print(f"volume: {len(FAILS)} falha(s), {PASSES} ok")
    sys.exit(1)
print(f"volume: {PASSES} checks ok (ok · abaixo_do_corte · HTTP 4xx/5xx · orcamento/orçamento · suggest)")

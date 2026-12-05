#!/usr/bin/env python3
"""Eval of pull_analytics.py — the oracle that closes an ASO iteration.

aso_efficacy 27/09/2026: every hand-written verdict ("+75% POSITIVE") in the
meta.json files fell apart on a 30-day window with the target country isolated.
This test feeds the script a synthetic Sales cache where the truth is KNOWN and
checks that the verdict is the right one — and that the negatives (control moved
too, gain outside the target, n too small) are NOT called "ganhou".

    /usr/local/bin/python3 test_pull_analytics.py
"""

import gzip
import json
import shutil
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# hermetic: the real algorithm_changes.json must not leak into synthetic windows
import os  # noqa: E402
os.environ["ASO_ALGO_CHANGES"] = str(Path(tempfile.gettempdir()) / "pa-test-no-algo-changes.json")
import pull_analytics as pa  # noqa: E402

FAILURES = []
HEADER = ["Provider", "Provider Country", "SKU", "Developer", "Title", "Version", "Product Type Identifier",
          "Units", "Developer Proceeds", "Begin Date", "End Date", "Customer Currency", "Country Code",
          "Currency of Proceeds", "Apple Identifier", "Customer Price", "Promo Code", "Parent Identifier",
          "Subscription", "Period", "Category", "CMB", "Device", "Supported Platforms", "Proceeds Reason",
          "Preserved Pricing", "Client", "Order Type"]

LIVE = date(2026, 8, 1)
APP, CTRL = "1000000001", ["2000000001", "2000000002", "2000000003"]


def expect(label, cond, detail=""):
    print(f"[{'ok  ' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(label)


def row(app_id, ptype, units, cc, parent=""):
    r = {k: "" for k in HEADER}
    r.update({"SKU": f"sku{app_id}", "Product Type Identifier": ptype, "Units": str(units),
              "Country Code": cc, "Apple Identifier": app_id, "Parent Identifier": parent})
    return r


def write_cache(cache: Path, per_day):
    """per_day(d) -> list of rows. Writes one gz TSV per day, 60 days around LIVE."""
    cache.mkdir(parents=True, exist_ok=True)
    for off in range(-30, 30):
        d = LIVE + timedelta(days=off)
        rows = per_day(d)
        lines = ["\t".join(HEADER)] + ["\t".join(r[k] for k in HEADER) for r in rows]
        (cache / f"{d.isoformat()}.tsv.gz").write_bytes(gzip.compress("\n".join(lines).encode()))


def scenario(target_before, target_after, others_before=3, others_after=3, ctrl_before=5, ctrl_after=5):
    """Constant daily installs per phase; controls flat unless told otherwise.
    Also plants updates (7T) and redownloads (3) that must NEVER count."""
    def per_day(d):
        after = d >= LIVE
        rows = [row(APP, "1", target_after if after else target_before, "BR"),
                row(APP, "1F", others_after if after else others_before, "US"),
                row(APP, "7T", 40, "BR"),               # updates — never installs
                row(APP, "3", 7, "BR"),                 # redownload — never installs
                row("sub", "IA1", 2, "BR", parent=f"sku{APP}")]  # IAP row, parent set
        for c in CTRL:
            rows.append(row(c, "1", ctrl_after if after else ctrl_before, "BR"))
        return rows
    return per_day


def evaluate(cache, **kw):
    per, days = pa.load_sales_cache(cache)
    return pa.evaluate(per, APP, LIVE, ["BR"], CTRL, until=date.fromisoformat(days[-1]), **kw)


def test_loader_counts_installs_only():
    tmp = Path(tempfile.mkdtemp(prefix="pa-"))
    try:
        write_cache(tmp, scenario(5, 5))
        per, days = pa.load_sales_cache(tmp)
        expect("cache: 60 dias carregados", len(days) == 60, f"{len(days)}")
        d0 = per[APP][LIVE.isoformat()]
        expect("installs = só 1* (5 BR + 3 US), updates/redl/IAP fora (#53)",
               d0["installs"] == 8 and d0["updates"] == 40 and d0["redl"] == 7, json.dumps(d0))
        expect("by_country separa BR/US", d0["by_country"] == {"BR": 5, "US": 3}, json.dumps(d0["by_country"]))
        expect("série do alvo exclui os outros países",
               sum(pa.daily_series(per, APP, LIVE, LIVE + timedelta(days=9), countries=["BR"])) == 50)
        expect("série 'outros' exclui o alvo",
               sum(pa.daily_series(per, APP, LIVE, LIVE + timedelta(days=9), exclude={"BR"})) == 30)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_rr_ci():
    rr, lo, hi = pa.rr_ci_poisson(150, 30, 270, 30)
    expect("RR = depois/antes", abs(rr - 1.8) < 1e-9, f"{rr}")
    expect("IC 95% log-normal (150→270) exclui 1", lo > 1.0 and lo < rr < hi, f"[{lo:.3f}, {hi:.3f}]")
    expect("IC com contagem zero = None", pa.rr_ci_poisson(0, 30, 10, 30) == (None, None, None))
    rr_b, lo_b, hi_b = pa.rr_ci_bootstrap([5] * 30, [9] * 30)
    expect("bootstrap por dia: RR igual e IC degenerado em série constante",
           abs(rr_b - 1.8) < 1e-9 and abs(lo_b - 1.8) < 1e-9 and abs(hi_b - 1.8) < 1e-9, f"{rr_b} [{lo_b}, {hi_b}]")
    expect("bootstrap determinístico (seed)", pa.rr_ci_bootstrap([3, 9, 4] * 10, [7, 2, 11] * 10) ==
           pa.rr_ci_bootstrap([3, 9, 4] * 10, [7, 2, 11] * 10))


def test_windows():
    b0, b1, a0, a1 = pa.windows_for(LIVE)
    expect("antes = 30 dias terminando na véspera do D0", b1 == LIVE - timedelta(days=1) and (b1 - b0).days == 29)
    expect("depois começa NO D0 (dia live, não dia do PATCH)", a0 == LIVE and (a1 - a0).days == 29)
    _, _, _, a1t = pa.windows_for(LIVE, until=LIVE + timedelta(days=13))
    expect("janela pós truncada no último dia do cache", a1t == LIVE + timedelta(days=13))


def test_case_gain():
    """Case 1: target BR 5/d -> 9/d, others flat, controls flat -> ganhou."""
    tmp = Path(tempfile.mkdtemp(prefix="pa-gain-"))
    try:
        write_cache(tmp, scenario(5, 9))
        r = evaluate(tmp)
        expect("ganho: veredito 'ganhou'", r["veredito"] == "ganhou", f"{r['veredito']} — {r['motivo']}")
        expect("ganho: alvo_antes/alvo_depois = 150/270", (r["alvo_antes"], r["alvo_depois"]) == (150, 270),
               f"{r['alvo_antes']}/{r['alvo_depois']}")
        expect("ganho: IC exclui 1 e RR 1,8", r["IC_low"] > 1 and abs(r["RR"] - 1.8) < 0.01, f"{r['RR']} [{r['IC_low']}, {r['IC_high']}]")
        expect("ganho: controle mediana 1,0 com 3 apps", r["controle_mediana"] == 1.0 and r["n_controles"] == 3,
               f"{r['controle_mediana']} n={r['n_controles']}")
        expect("ganho: schema completo de results.final", all(k in r for k in pa.FINAL_KEYS) and r["fonte"] == "pull_analytics.py",
               str(sorted(r)))
        expect("ganho: n_alvo = min das janelas", r["n_alvo"] == 150)
        # negativo: o mesmo salto com o CONTROLE subindo junto NÃO é ganho do texto
        shutil.rmtree(tmp); write_cache(tmp, scenario(5, 9, ctrl_before=5, ctrl_after=10))
        r2 = evaluate(tmp)
        expect("ganho: controle que sobe mais derruba pra 'não mudou'", r2["veredito"] == "não mudou",
               f"{r2['veredito']} — {r2['motivo']}")
        # negativo: só 2 controles disponíveis -> não pode fechar 'ganhou'
        per, days = pa.load_sales_cache(tmp)
        write_cache(tmp, scenario(5, 9)); per, days = pa.load_sales_cache(tmp)
        r3 = pa.evaluate(per, APP, LIVE, ["BR"], CTRL[:2], until=date.fromisoformat(days[-1]))
        expect("ganho: < 3 controles = 'provável — controle insuficiente'", r3["veredito"].startswith("provável"),
               f"{r3['veredito']}")
        # bootstrap dá o mesmo veredito
        r4 = evaluate(tmp, ci="bootstrap")
        expect("ganho: --ci bootstrap também fecha 'ganhou'", r4["veredito"] == "ganhou", f"{r4['veredito']} — {r4['motivo']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_case_no_gain():
    """Case 2: target flat; and the trap: gain only OUTSIDE the target."""
    tmp = Path(tempfile.mkdtemp(prefix="pa-flat-"))
    try:
        write_cache(tmp, scenario(5, 5))
        r = evaluate(tmp)
        expect("sem ganho: veredito 'não mudou'", r["veredito"] == "não mudou", f"{r['veredito']} — {r['motivo']}")
        expect("sem ganho: IC inclui 1", r["IC_low"] < 1 < r["IC_high"], f"[{r['IC_low']}, {r['IC_high']}]")
        shutil.rmtree(tmp); write_cache(tmp, scenario(5, 5, others_before=3, others_after=9))
        r2 = evaluate(tmp)
        expect("ganho só fora do alvo = 'não é do texto' (Neon maio, app-teste iter-03)",
               r2["veredito"] == "não é do texto", f"{r2['veredito']} — {r2['motivo']}")
        expect("… e o RR_outros mostra o salto", r2["RR_outros"] and r2["RR_outros"] > 2.5, f"{r2['RR_outros']}")
        shutil.rmtree(tmp); write_cache(tmp, scenario(9, 5))
        r3 = evaluate(tmp)
        expect("queda com IC abaixo de 1 = 'piorou' (iPhotos -33%)", r3["veredito"] == "piorou", f"{r3['veredito']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_case_n_too_small():
    """Case 3: 15 vs 21 installs in the target — the CI runs from 'halved' to 'doubled'."""
    tmp = Path(tempfile.mkdtemp(prefix="pa-small-"))
    try:
        def per_day(d):
            after = d >= LIVE
            n = 1 if (d.toordinal() % 2 == 0) else 0
            rows = [row(APP, "1", n + (1 if after and d.toordinal() % 5 == 0 else 0), "US")]
            for c in CTRL:
                rows.append(row(c, "1", 5, "US"))
            return rows
        write_cache(tmp, per_day)
        per, days = pa.load_sales_cache(tmp)
        r = pa.evaluate(per, APP, LIVE, ["US"], CTRL, until=date.fromisoformat(days[-1]))
        expect("n pequeno: veredito 'não dá pra saber'", r["veredito"] == "não dá pra saber",
               f"{r['veredito']} — {r['motivo']} ({r['alvo_antes']}→{r['alvo_depois']})")
        expect("n pequeno: n_alvo < 30", r["n_alvo"] < 30, f"{r['n_alvo']}")
        # negativo: exatamente no piso passa a ser lido
        r2 = pa.evaluate(per, APP, LIVE, ["US"], CTRL, until=date.fromisoformat(days[-1]), min_n=10)
        expect("n pequeno: com piso menor o mesmo dado vira leitura normal", r2["veredito"] != "não dá pra saber",
               f"{r2['veredito']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_floor_and_target_countries():
    tmp = Path(tempfile.mkdtemp(prefix="pa-floor-"))
    try:
        write_cache(tmp, scenario(5, 2))          # BR 5/d before live, 2/d after
        per, days = pa.load_sales_cache(tmp)
        until = date.fromisoformat(days[-1])
        f = pa.traffic_floor(per, APP, "br", until)
        expect("piso: BR 60 em 30d < 100 → não abre iteração de keywords", not f["ok"] and f["installs_30d"] == 60
               and "ratings/prints/produto" in f["lever"], json.dumps(f))
        f2 = pa.traffic_floor(per, APP, "BR", LIVE - timedelta(days=1))
        expect("piso: BR 150 em 30d ≥ 100 → keywords", f2["ok"] and f2["lever"] == "keywords", json.dumps(f2))
        expect("país-alvo derivado dos locales (pt-BR + es-MX)",
               pa.target_countries_of({"locales_all": ["pt-BR", "es-MX"]})[:3] == ["BR", "MX", "AR"])
        expect("target_countries explícito ganha", pa.target_countries_of({"target_countries": ["us"], "locale": "pt-BR"}) == ["US"])
        expect("meta legado com `locales` (lista) → países", pa.target_countries_of({"locales": ["pt-BR", "de-DE"]}) == ["BR", "DE"])
        expect("`locale` anotado → país", pa.target_countries_of({"locale": "de-DE (primary target)"}) == ["DE"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_quarantine():
    today = date(2026, 9, 28)
    v_live = {"attributes": {"versionString": "1.0", "appStoreState": "READY_FOR_SALE"}}
    v_rev = {"attributes": {"versionString": "1.1", "appStoreState": "WAITING_FOR_REVIEW"}}
    e_run = {"attributes": {"name": "Ordem", "state": "APPROVED", "startDate": "2026-09-20", "endDate": None, "started": None}}
    e_done = {"attributes": {"name": "Old", "state": "COMPLETED", "startDate": "2026-05-01", "endDate": "2026-06-01"}}
    ok = pa.quarantine_check([v_live], [e_done], [date(2026, 8, 1)], today)
    expect("quarentena livre: versão live, PPO encerrado, evento há 58d", ok["ok"], json.dumps(ok))
    expect("quarentena: versão em review bloqueia", not pa.quarantine_check([v_live, v_rev], [], [], today)["ok"])
    expect("quarentena: PPO APPROVED com startDate e sem endDate bloqueia (started=null, #39b)",
           not pa.quarantine_check([v_live], [e_run], [], today)["ok"])
    expect("quarentena: release há 10d bloqueia", not pa.quarantine_check([v_live], [], [date(2026, 9, 18)], today)["ok"])
    expect("quarentena: evento a 15d NÃO bloqueia", pa.quarantine_check([v_live], [], [date(2026, 9, 13)], today)["ok"])


def test_gate():
    tmp = Path(tempfile.mkdtemp(prefix="pa-gate-"))
    try:
        it = tmp / "iter"; (it / "metrics").mkdir(parents=True)
        base = {"status": "draft"}
        expect("gate: draft passa", pa.gate(base, it) == [])
        live_no_file = {"status": "live", "live_at": "2026-09-01", "deployed": True}
        p = pa.gate(live_no_file, it)
        expect("gate: live sem d00_baseline.json REPROVA (regra 1)", any("d00_baseline" in x for x in p), str(p))
        (it / "metrics" / "d00_baseline.json").write_text("{}")
        expect("gate: live com baseline e live_at passa", pa.gate(live_no_file, it) == [], str(pa.gate(live_no_file, it)))
        staged = {"status": "deployed", "deployed": True, "carrier_version": {"state": "WAITING_FOR_REVIEW"}}
        expect("gate: deployed com versão em review REPROVA (Sueca iter-02, regra 5)",
               any("READY_FOR_SALE" in x for x in pa.gate(staged, it)))
        closed_hand = {"status": "closed", "live_at": "2026-09-01", "results": {"final": {"note": "+75% POSITIVE"}}}
        p = pa.gate(closed_hand, it)
        expect("gate: closed com veredito à mão REPROVA (regra 5)", any("results.final" in x for x in p), str(p))
        per_ok = {k: 1 for k in pa.FINAL_KEYS}; per_ok["fonte"] = "pull_analytics.py"
        closed_ok = {"status": "closed", "live_at": "2026-09-01", "results": {"final": per_ok}}
        expect("gate: closed com results.final do script passa", pa.gate(closed_ok, it) == [], str(pa.gate(closed_ok, it)))
        per_hand = dict(per_ok); per_hand["fonte"] = "mão"
        expect("gate: results.final com fonte que não é o script REPROVA",
               any("pull_analytics.py" in x for x in pa.gate({"status": "closed", "live_at": "2026-09-01", "results": {"final": per_hand}}, it)))
        # 21/10/2026: quarentena informativa ("mudança recente não importa, mas tem que ver se
        # não perde nada") — não existe override a exigir; um campo legado não reprova o gate.
        expect("gate: quarantine_override legado sem by/reason NÃO reprova (quarentena informativa)",
               pa.gate({"status": "draft", "quarantine_override": True}, it) == [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_cli_offline_final_writes_meta():
    """End to end offline: `final --write-meta` writes results.final + metrics/final.json."""
    import subprocess
    tmp = Path(tempfile.mkdtemp(prefix="pa-cli-"))
    try:
        cache = tmp / "cache"; write_cache(cache, scenario(5, 9))
        it = tmp / "iter"; it.mkdir()
        (it / "meta.json").write_text(json.dumps({"status": "live", "live_at": LIVE.isoformat(), "locales_all": ["pt-BR"]}))
        r = subprocess.run([sys.executable, str(HERE / "pull_analytics.py"), "--offline", "--cache", str(cache),
                            "--app-id", APP, "d0", "--iter", str(it), "--write-meta"], capture_output=True, text=True, timeout=60)
        expect("cli d0 offline: escreve d00_baseline.json", r.returncode == 0 and (it / "metrics" / "d00_baseline.json").exists(), r.stderr[-300:])
        b = json.loads((it / "metrics" / "d00_baseline.json").read_text())
        expect("cli d0: 30d 1* por país (BR 150, US 90)", b["installs_by_country"] == {"BR": 150, "US": 90}, json.dumps(b["installs_by_country"]))
        r = subprocess.run([sys.executable, str(HERE / "pull_analytics.py"), "--offline", "--cache", str(cache),
                            "--app-id", APP, "final", "--iter", str(it), "--controls", ",".join(CTRL), "--write-meta"],
                           capture_output=True, text=True, timeout=60)
        expect("cli final: sai 0", r.returncode == 0, r.stderr[-400:])
        meta = json.loads((it / "meta.json").read_text())
        fin = (meta.get("results") or {}).get("final") or {}
        expect("cli final: results.final gravado pelo script", fin.get("fonte") == "pull_analytics.py" and fin.get("veredito") == "ganhou",
               json.dumps(fin)[:300])
        expect("cli final: metrics/final.json existe", (it / "metrics" / "final.json").exists())
        meta["status"] = "closed"
        expect("cli final: gate aceita closed com esse results.final", pa.gate(meta, it) == [], str(pa.gate(meta, it)))
        r = subprocess.run([sys.executable, str(HERE / "pull_analytics.py"), "--offline", "--cache", str(cache),
                            "--app-id", APP, "checkpoint", "--iter", str(it), "--day", "7", "--controls", ",".join(CTRL)],
                           capture_output=True, text=True, timeout=60)
        expect("cli checkpoint D7: janela pós truncada em 7 dias", '"dias_depois": 7' in r.stdout, r.stdout[-300:] + r.stderr[-200:])
        r = subprocess.run([sys.executable, str(HERE / "pull_analytics.py"), "--offline", "--cache", str(cache),
                            "--app-id", APP, "floor", "--country", "BR", "--until", (LIVE - timedelta(days=1)).isoformat()],
                           capture_output=True, text=True, timeout=60)
        expect("cli floor: 150 BR ≥ 100 sai 0", r.returncode == 0, r.stdout[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ─── I3: modo app-pequeno + medição por posição ─────────────────────────────
def _run(*argv):
    import subprocess
    return subprocess.run([sys.executable, str(HERE / "pull_analytics.py"), *argv],
                          capture_output=True, text=True, timeout=120)


def test_mode():
    """F02: abaixo do piso a iteração não para — muda de métrica e diz que é direcional."""
    tmp = Path(tempfile.mkdtemp(prefix="pa-mode-"))
    try:
        cache = tmp / "cache"; write_cache(cache, scenario(5, 5))   # BR 5/d, US 3/d, DE 0
        until = (LIVE + timedelta(days=29)).isoformat()
        std = pa.decide_mode(150)
        expect("mode: 150 ≥ 100 = standard (RR com IC)", std["mode"] == "standard" and std["primary_metric"].startswith("rr"))
        sm = pa.decide_mode(25)
        expect("mode: 25 < 100 = small, métrica = posição, leitura direcional",
               sm["mode"] == "small" and sm["primary_metric"] == "positions" and "DIRECIONAL" in sm["reading"])
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "mode", "--country", "DE", "--until", until, "--json")
        out = json.loads(r.stdout) if r.returncode == 0 else {}
        expect("mode cli: DE com 0 inst = small e exit 0 (não para)", r.returncode == 0 and out.get("mode") == "small",
               r.stdout[-300:] + r.stderr[-300:])
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "mode", "--countries", "BR,US", "--until", until, "--json")
        out = json.loads(r.stdout) if r.returncode == 0 else {}
        expect("mode cli: países-alvo somados (BR 150 + US 90 = 240) = standard",
               out.get("installs_30d") == 240 and out.get("mode") == "standard", r.stdout[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_ratings():
    """F03 + R13 + C14: contagem e nota por store, nos 3 estados (dado puro, sem gate)."""
    look = lambda tid, n=None, avg=None: {"resultCount": 1, "results": [  # noqa: E731
        {"trackId": int(tid), **({"userRatingCount": n} if n is not None else {}),
         **({"averageUserRating": avg} if avg is not None else {})}]}
    e = pa.parse_lookup(look(APP, 2, 5.0), APP)
    expect("ratings: 2 ratings (o DE real) = ok/2", e == {"state": "ok", "count": 2, "avg": 5.0}, str(e))
    e = pa.parse_lookup(look(APP), APP)
    expect("ratings: app sem nenhuma avaliação = ok/0, avg None", e == {"state": "ok", "count": 0, "avg": None}, str(e))
    e = pa.parse_lookup(look(APP, 2, 5.0), APP)
    expect("ratings: 2 ratings (o DE real) = ok/2", e == {"state": "ok", "count": 2, "avg": 5.0}, str(e))
    e = pa.parse_lookup(look(APP), APP)
    expect("ratings: app sem nenhuma avaliação = ok/0, avg None", e == {"state": "ok", "count": 0, "avg": None}, str(e))
    expect("ratings: storefront sem o app = not_found", pa.parse_lookup({"resultCount": 0, "results": []}, APP)["state"] == "not_found")
    expect("ratings: payload de OUTRO app = not_found", pa.parse_lookup(look("999", 500, 4.9), APP)["state"] == "not_found")
    e = pa.parse_lookup(None, APP)
    expect("ratings: I/O falhou = unreadable",
           e["state"] == "unreadable")
    orig = pa.fetch_lookup
    tmp = Path(tempfile.mkdtemp(prefix="pa-rat-"))
    try:
        pa.fetch_lookup = lambda a, c, timeout=20: {"br": look(APP, 120, 4.7), "de": look(APP, 2, 5.0)}.get(c)
        out = tmp / "ratings_by_store.json"
        rc = pa.main(["--app-id", APP, "ratings", "--countries", "br,de", "--out", str(out)])
        data = json.loads(out.read_text())
        expect("ratings --out: contrato {<cc>: {state, count, avg}}",
               set(data) == {"br", "de"} and all({"state", "count", "avg"} <= set(v) for v in data.values()), json.dumps(data)[:300])
    finally:
        pa.fetch_lookup = orig
        shutil.rmtree(tmp, ignore_errors=True)


def _astro(store, ranks, app_id=APP):
    return {"app": "<APP>", "appId": app_id, "keywords": [
        {"keyword": t, "currentRanking": r, "popularity": 5, "store": store} for t, r in ranks.items()]}


D0_DE = {"haushaltsbuch app": 40, "budget planer": 60, "fixkosten": 251,          # alvos
         "ausgaben tracker": 12, "geld sparen": 30, "finanzen ubersicht": 80,      # intocados
         "konto manager": 25, "monatliche bilanz": 1}                               # tocados (konto, bilanz saíram)
TARGETS_DE = [{"term": "haushaltsbuch app", "store": "de", "baseline_rank": 40, "target_rank": 10, "volume_source": "apple-official"},
              {"term": "budget planer", "store": "de", "baseline_rank": 60, "target_rank": 10, "volume_source": "apple-below-cutoff"},
              {"term": "fixkosten", "store": "de", "baseline_rank": 251, "target_rank": 20, "volume_source": "apple-below-cutoff"}]


def test_positions():
    """F33 + régua do modo small: Δ alvo × Δ intocados, ≥ 10 posições E ≥ 1 alvo no target_rank."""
    touched = pa.changed_tokens({"de-DE": "Ausgaben Konto Bilanz, budget"}, {"de-DE": "Ausgaben Haushaltsbuch, budget, fixkosten"})
    expect("positions: tokens tocados = adicionados ∪ removidos", touched == {"konto", "bilanz", "haushaltsbuch", "fixkosten"},
           str(sorted(touched)))
    pops = {"de": {"haushaltsbuch app": 50.0}}
    gain_now = {**D0_DE, "haushaltsbuch app": 1, "budget planer": 20, "fixkosten": 30,
                "ausgaben tracker": 11, "geld sparen": 31, "finanzen ubersicht": 80, "konto manager": 251, "monatliche bilanz": 90}
    r = pa.evaluate_positions(TARGETS_DE, {"de": D0_DE}, {"de": gain_now}, touched, 14, pops)
    ctrl_terms = sorted(c["term"] for c in r["controls"])
    expect("positions: controle = só termos sem token tocado (konto/bilanz fora)",
           ctrl_terms == ["ausgaben tracker", "finanzen ubersicht", "geld sparen"], str(ctrl_terms))
    expect("positions: ganho (Δ alvo mediana 40 × intocados 0) e alvo no #1 = 'ganhou-posição'",
           r["veredito"] == "ganhou-posição" and r["diff"] == 40 and r["hits"] >= 1, f"{r['veredito']} {r['diff']} {r['motivo']}")
    expect("positions: ausente no D0 conta 251 (fixkosten 251 → 30 = Δ 221)",
           next(t for t in r["targets"] if t["term"] == "fixkosten")["delta"] == 221)
    expect("positions: visibilidade só com apple-official (50 × CTR#1 0,28 = 14; antes #40 = 0)",
           r["visibility"]["after"] == 14.0 and r["visibility"]["before"] == 0 and r["visibility"]["terms_counted"] == 1,
           json.dumps(r["visibility"]))
    expect("positions: leitura declarada direcional", "direcional" in r["leitura"])
    # negativo: alvos sobem 15 mas os intocados sobem 15 também → mercado, não texto
    up_all = {t: max(1, v - 15) if v < 251 else 236 for t, v in D0_DE.items()}
    r2 = pa.evaluate_positions(TARGETS_DE, {"de": D0_DE}, {"de": up_all}, touched, 14, pops)
    expect("positions: tudo subiu junto = 'não mudou'", r2["veredito"] == "não mudou", f"{r2['veredito']} {r2['motivo']}")
    # negativo: sobe ≥ 10 a mais que o controle mas nenhum alvo chega no target_rank
    near = {**D0_DE, "haushaltsbuch app": 25, "budget planer": 45, "fixkosten": 236}
    r3 = pa.evaluate_positions(TARGETS_DE, {"de": D0_DE}, {"de": near}, touched, 14, pops)
    expect("positions: +15 sem nenhum alvo no target_rank = 'não mudou'", r3["veredito"] == "não mudou", r3["motivo"])
    down = {**D0_DE, "haushaltsbuch app": 70, "budget planer": 90, "fixkosten": 251}
    r4 = pa.evaluate_positions(TARGETS_DE, {"de": D0_DE}, {"de": down}, touched, 28, pops)
    expect("positions: alvos caem 30 com controle parado = 'perdeu-posição'", r4["veredito"] == "perdeu-posição", r4["motivo"])
    few = {t: v for t, v in D0_DE.items() if t not in ("geld sparen", "finanzen ubersicht")}
    r5 = pa.evaluate_positions(TARGETS_DE, {"de": few}, {"de": gain_now}, touched, 14, pops)
    expect("positions: < 3 intocados = 'controle insuficiente', nunca 'ganhou'", r5["veredito"] == "controle insuficiente", r5["veredito"])
    r6 = pa.evaluate_positions(TARGETS_DE[:2], {"de": D0_DE}, {"de": gain_now}, touched, 14, pops)
    expect("positions: < 3 alvos no store vira aviso", any("< 3" in w for w in r6["warnings"]), str(r6["warnings"]))
    # CLI ponta a ponta: arquivos de posição (contrato) → metrics/<data>_d14_positions.json
    tmp = Path(tempfile.mkdtemp(prefix="pa-pos-"))
    try:
        it = tmp / "iter"; (it / "research").mkdir(parents=True); (it / "metrics").mkdir()
        (it / "meta.json").write_text(json.dumps({"status": "live", "mode": "small", "live_at": LIVE.isoformat(),
                                                  "target_countries": ["DE"], "targets": {"positions": TARGETS_DE}}))
        (it / "research" / "astro_de.json").write_text(json.dumps(_astro("de", D0_DE)))
        (it / "metrics" / "d00_baseline.json").write_text(json.dumps({"astro_snapshot": ["astro_de.json"]}))
        (it / "research" / "asc_pre_deploy_snapshot_1.0.json").write_text(json.dumps(
            {"info_locs": {"de-DE": {"name": "Ausgaben Konto", "subtitle": "Bilanz"}},
             "version_locs": {"de-DE": {"keywords": "budget"}}}))
        loc = it / "proposed" / "metadata" / "de-DE"; loc.mkdir(parents=True)
        (loc / "name.txt").write_text("Ausgaben Haushaltsbuch"); (loc / "subtitle.txt").write_text("budget")
        (loc / "keywords.txt").write_text("fixkosten")
        (it / "proposed" / "metadata" / "de-DE__variante").mkdir()
        (it / "research" / "apple_popularity_de-DE_2026-08-01.json").write_text(json.dumps(
            {"storefront": "DE", "keywords": [{"keyword": "haushaltsbuch app", "volume_source": "apple-official",
                                               "insights": {"pop_1to100": 50}}]}))
        snap = tmp / "astro_de.json"; snap.write_text(json.dumps(_astro("de", gain_now)))
        r = _run("--offline", "--app-id", APP, "positions", "--iter", str(it), "--day", "14", "--snapshot", str(snap),
                 "--write", "--write-meta")
        files = sorted((it / "metrics").glob("*_d14_positions.json"))
        res = json.loads(files[0].read_text()) if files else {}
        expect("positions cli: grava metrics/<data>_d14_positions.json com 'ganhou-posição'",
               r.returncode == 0 and res.get("veredito") == "ganhou-posição" and res.get("fase") == "first_read",
               r.stdout[-300:] + r.stderr[-300:])
        expect("positions cli: tokens tocados derivados do snapshot ASC × proposed (variante fora)",
               set(res.get("touched_tokens", [])) == {"konto", "bilanz", "haushaltsbuch", "fixkosten"}, str(res.get("touched_tokens")))
        expect("positions cli: visibilidade lê apple_popularity_* (14,0)", (res.get("visibility") or {}).get("after") == 14.0)
        meta = json.loads((it / "meta.json").read_text())
        expect("positions cli --write-meta: checkpoint com o arquivo e o veredito",
               (meta["results"]["checkpoints"][-1] or {}).get("veredito") == "ganhou-posição")
        other = tmp / "astro_other.json"; other.write_text(json.dumps(_astro("de", gain_now, app_id="555")))
        r = _run("--offline", "--app-id", APP, "positions", "--iter", str(it), "--day", "14", "--snapshot", str(other))
        expect("positions cli: payload de OUTRO app → exit 4 (Astro devolveu o set de outro app, 2×)", r.returncode == 4,
               f"rc={r.returncode} {r.stderr[-200:]}")
        # final em modo small: sem posição D28 não fecha; com ela, o veredito é o de posição
        cache = tmp / "cache"; write_cache(cache, scenario(5, 5))
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "final", "--iter", str(it),
                 "--controls", ",".join(CTRL), "--write-meta")
        expect("final small sem positions D28 → recusa (não fecha à mão)", r.returncode != 0 and "positions" in (r.stderr + r.stdout),
               r.stderr[-300:])
        r = _run("--offline", "--app-id", APP, "positions", "--iter", str(it), "--day", "28", "--snapshot", str(snap), "--write")
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "final", "--iter", str(it),
                 "--controls", ",".join(CTRL), "--write-meta")
        fin = (json.loads((it / "meta.json").read_text()).get("results") or {}).get("final") or {}
        expect("final small: veredito = posição, instalação vai como secundário com n",
               r.returncode == 0 and fin.get("veredito") == "ganhou-posição" and fin.get("primary_metric") == "positions"
               and fin.get("veredito_instalacao") and "n_alvo" in fin and fin.get("fonte") == "pull_analytics.py",
               json.dumps(fin)[:400] + r.stderr[-300:])
        expect("final small: o gate aceita closed com esse results.final", pa.gate({**json.loads((it / "meta.json").read_text()),
               "status": "closed"}, it) == [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_d7_reindex():
    """R4: D7 é re-index (9 d até o 1º pico, 14-25 d até o cheio) — sem veredito, sem rollback."""
    expect("fase: D7 reindex · D14 first_read · D28 final",
           (pa.checkpoint_phase(7), pa.checkpoint_phase(14), pa.checkpoint_phase(21), pa.checkpoint_phase(28))
           == ("reindex", "first_read", "first_read", "final"))
    cps = pa.cadence_checkpoints(date(2026, 10, 6))
    expect("cadência: datas ISO (nunca 'live_at+7 (estimativa …)')",
           [c["date"] for c in cps] == ["2026-10-13", "2026-10-20", "2026-10-27", "2026-11-03"], str(cps))
    tmp = Path(tempfile.mkdtemp(prefix="pa-d7-"))
    try:
        cache = tmp / "cache"; write_cache(cache, scenario(5, 9))
        it = tmp / "iter"; it.mkdir()
        (it / "meta.json").write_text(json.dumps({"status": "live", "live_at": LIVE.isoformat(), "locales_all": ["pt-BR"]}))
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "checkpoint", "--iter", str(it), "--day", "7",
                 "--controls", ",".join(CTRL), "--write-meta")
        cp = json.loads((it / "meta.json").read_text())["results"]["checkpoints"][-1]["series"]
        expect("D7: veredito 're-index em curso' mesmo com o salto 5→9", cp["veredito"] == "re-index em curso"
               and cp["veredito_preliminar"] == "ganhou" and cp["rollback_permitido"] is False, json.dumps(cp)[:300])
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "checkpoint", "--iter", str(it), "--day", "14",
                 "--controls", ",".join(CTRL))
        expect("D14: 1ª leitura dá veredito normal", '"veredito": "ganhou"' in r.stdout and '"fase": "first_read"' in r.stdout,
               r.stdout[-300:])
        r = _run("--offline", "--cache", str(cache), "--app-id", APP, "d0", "--iter", str(it), "--write-meta")
        meta = json.loads((it / "meta.json").read_text())
        expect("d0 --write-meta: cadence.checkpoints com datas ISO + quarentena 14/30",
               [c["date"] for c in meta["cadence"]["checkpoints"]][0] == (LIVE + timedelta(days=7)).isoformat()
               and meta["quarantine"] == {"before_days": 14, "after_days": 30}, json.dumps(meta.get("cadence"))[:300])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_quarantine_30():
    """F04: quarentena 14 d antes / 30 d depois — PPO no D15-D30 caía dentro da janela 'depois'."""
    today = date(2026, 9, 28)
    v = [{"attributes": {"versionString": "1.0", "appStoreState": "READY_FOR_SALE"}}]
    q = lambda d: pa.quarantine_check(v, [], [d], today)["ok"]  # noqa: E731
    expect("quarentena: evento planejado em +20 d BLOQUEIA (antes passava com ±14)", not q(today + timedelta(days=20)))
    expect("quarentena: evento em +30 d bloqueia", not q(today + timedelta(days=30)))
    expect("quarentena: evento em +31 d não bloqueia", q(today + timedelta(days=31)))
    expect("quarentena: evento há 10 d bloqueia", not q(today - timedelta(days=10)))
    expect("quarentena: evento há 20 d não bloqueia (14 antes)", q(today - timedelta(days=20)))
    res = pa.quarantine_check(v, [], [], today)
    expect("quarentena: resultado declara 14/30", res["quarantine"] == {"before_days": 14, "after_days": 30})
    expect("quarentena: `days=` legado continua simétrico", pa.quarantine_check(v, [], [today + timedelta(days=20)], today, days=14)["ok"])



def test_quarantine_informational():
    """21/10/2026 (João: "mudança recente não importa, mas tem que ver se não perde nada"):
    o aso-deploy-gate roda `quarantine --informational` — evento na janela vira aviso e o
    exit é 0; sem a flag a leitura estrita continua saindo 3 (ninguém bloqueia nela)."""
    import argparse, io, contextlib, shutil, tempfile
    tmp = Path(tempfile.mkdtemp(prefix="quar-info-"))
    saved = (pa.session, pa.resolve_app_id, pa.app_versions, pa.app_experiments)
    try:
        (tmp / "meta.json").write_text(json.dumps({"status": "proposed",
                                                    "quarantine": {"before_days": 14, "after_days": 30}}))
        pa.session = lambda: None
        pa.resolve_app_id = lambda sess=None: "1"
        pa.app_versions = lambda sess, app_id: [{"attributes": {"versionString": "2.0", "appStoreState": "IN_REVIEW"}}]
        pa.app_experiments = lambda sess, app_id: []

        def run(informational):
            ns = argparse.Namespace(iter=str(tmp), app_id="1", live_at=None, informational=informational)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                code = pa.cmd_quarantine(ns)
            return code, buf.getvalue()

        code, out = run(True)
        expect("quarentena --informational: versão em review vira aviso, exit 0", code == 0 and "informativa" in out, out[-200:])
        code, out = run(False)
        expect("quarentena estrita (sem flag): mesma janela sai 3", code == 3, out[-200:])
        meta = json.loads((tmp / "meta.json").read_text())
        expect("quarentena não grava quarantine_override (não existe mais override)", "quarantine_override" not in meta)
    finally:
        pa.session, pa.resolve_app_id, pa.app_versions, pa.app_experiments = saved
        shutil.rmtree(tmp, ignore_errors=True)

def _baseline_cache(cache: Path, until: date, days: int = 45):
    """45 dias com o mix real do bug do #100: 1F=183, F1=73, F7=434, F3=25."""
    cache.mkdir(parents=True, exist_ok=True)
    tot = {"1F": 183, "F1": 73, "F7": 434, "F3": 25}
    for i in range(days):
        d = until - timedelta(days=days - 1 - i)
        rows = []
        for pt, total in tot.items():
            u = total // days + (total % days if i == 0 else 0)
            rows.append(row(APP, pt, u, "DE"))
        lines = ["\t".join(HEADER)] + ["\t".join(r[k] for k in HEADER) for r in rows]
        (cache / f"{d.isoformat()}.tsv.gz").write_bytes(gzip.compress("\n".join(lines).encode()))


def test_baselines_divergence():
    """F13: o número de registro é o da série do `final`; > 10% de divergência = exit 1."""
    c = pa.compare_baselines(256, 187)
    expect("baselines: 256 × 187 (números reais) = divergência 27% → não ok", not c["ok"] and abs(c["divergence"] - 0.2695) < 0.001,
           json.dumps(c))
    expect("baselines: 256 × 250 (2,3%) = ok", pa.compare_baselines(256, 250)["ok"])
    expect("baselines: 2º método ilegível = nao_verificado, nunca ok", pa.compare_baselines(256, None)["state"] == "nao_verificado"
           and not pa.compare_baselines(256, None)["ok"])
    tmp = Path(tempfile.mkdtemp(prefix="pa-base-"))
    try:
        until = date(2026, 9, 29); cache = tmp / "cache"; _baseline_cache(cache, until)
        common = ["--offline", "--cache", str(cache), "--app-id", APP, "baselines", "--days", "45", "--until", until.isoformat()]
        r = _run(*common, "--compare", "--against", "187")
        expect("baselines cli: registro 256 × kill_or_scale antigo 187 → exit 1", r.returncode == 1 and '"installs_1star": 256' in r.stdout,
               f"rc={r.returncode} {r.stdout[-200:]} {r.stderr[-200:]}")
        expect("baselines cli: updates F7 = 434 (nunca em instalação)", '"updates_7star": 434' in r.stdout)
        r = _run(*common, "--compare")
        expect("baselines cli: 2º parser (kill_or_scale no mesmo cache) concorda → exit 0", r.returncode == 0 and '"other": 256' in r.stdout,
               f"rc={r.returncode} {r.stdout[-300:]} {r.stderr[-300:]}")
        r = _run(*common, "--compare", "--against", "250")
        expect("baselines cli: 250 dentro de 10% → exit 0", r.returncode == 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_cvr():
    """C16: CVR por território com n ao lado; n < 30 = 'não dá pra saber'."""
    tmp = Path(tempfile.mkdtemp(prefix="pa-cvr-"))
    try:
        cache = tmp / "cache"; write_cache(cache, scenario(5, 5))     # BR 5/d, US 3/d
        per, _ = pa.load_sales_cache(cache)
        d1, d2 = LIVE, LIVE + timedelta(days=6)
        rows = []
        for i in range(7):
            d = (LIVE + timedelta(days=i)).isoformat()
            rows += [{"Date": d, "Event": "Impression", "Source Type": "App Store search", "Territory": "BR", "Counts": "120", "Unique Counts": "100"},
                     {"Date": d, "Event": "Impression", "Source Type": "App Store browse", "Territory": "BR", "Counts": "60", "Unique Counts": "50"},
                     {"Date": d, "Event": "Page view", "Source Type": "App Store search", "Territory": "BR", "Counts": "12", "Unique Counts": "10"},
                     {"Date": d, "Event": "Impression", "Source Type": "App Store search", "Territory": "US", "Counts": "40", "Unique Counts": "30"}]
        rows.append({"Date": (LIVE + timedelta(days=20)).isoformat(), "Event": "Impression", "Source Type": "App Store search",
                     "Territory": "BR", "Counts": "9999", "Unique Counts": "9999"})        # fora da janela
        r = pa.cvr_by_territory(rows, per, APP, d1, d2)
        br, us = r["by_territory"]["BR"], r["by_territory"]["US"]
        expect("cvr: BR 35 inst / 1050 impr únicas (todas as origens) = 3,33%, n=35 ok",
               br["installs_1star"] == 35 and br["impressions_unique"] == 1050 and abs(br["cvr"] - 0.0333) < 0.0001 and br["leitura"] == "ok",
               json.dumps(br))
        expect("cvr: US n=21 < 30 = 'não dá pra saber' (taxa impressa com n)", us["installs_1star"] == 21 and us["leitura"] == "não dá pra saber",
               json.dumps(us))
        r2 = pa.cvr_by_territory(rows, per, APP, d1, d2, source="App Store search")
        expect("cvr: --source filtra só as impressões (busca BR = 700)", r2["by_territory"]["BR"]["impressions_unique"] == 700)
        tsv = tmp / "r15.tsv"
        cols = ["Date", "Event", "Source Type", "Territory", "Counts", "Unique Counts"]
        tsv.write_text("\n".join(["\t".join(cols)] + ["\t".join(x[c] for c in cols) for x in rows[:-1]]))
        p = _run("--offline", "--cache", str(cache), "--app-id", APP, "cvr", "--r15", str(tsv), "--json")
        out = json.loads(p.stdout) if p.returncode == 0 else {}
        expect("cvr cli offline: lê o TSV do r15 e o cache 1*", out.get("by_territory", {}).get("BR", {}).get("installs_1star") == 35,
               p.stdout[-300:] + p.stderr[-300:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_algorithm_confounders():
    """R5: mudança de algoritmo na janela torna a leitura não isolável; registro ilegível ≠ 'sem evento'."""
    ev = [{"date_start": "2026-07-27", "date_end": "2026-07-28", "countries": ["US", "CA", "BR", "CN", "IN"],
           "score": 22.8, "source_url": "https://example.org/x", "certainty": "alta"}]
    hit = pa.algorithm_confounders(ev, date(2026, 7, 1), date(2026, 8, 30), ["BR"])
    expect("algoritmo: 27-28/07 em BR dentro da janela = não isolável", not hit["isolavel"] and len(hit["events"]) == 1)
    expect("algoritmo: mesma data em DE não pega", pa.algorithm_confounders(ev, date(2026, 7, 1), date(2026, 8, 30), ["DE"])["isolavel"])
    expect("algoritmo: fora da janela não pega", pa.algorithm_confounders(ev, date(2026, 8, 1), date(2026, 8, 30), ["BR"])["isolavel"])
    expect("algoritmo: registro ilegível = nao_verificado", pa.algorithm_confounders(None, date(2026, 7, 1), date(2026, 8, 30), ["BR"])["state"] == "nao_verificado")


def main():
    test_loader_counts_installs_only(); print()
    test_rr_ci(); print()
    test_windows(); print()
    test_case_gain(); print()
    test_case_no_gain(); print()
    test_case_n_too_small(); print()
    test_floor_and_target_countries(); print()
    test_quarantine(); print()
    test_gate(); print()
    test_cli_offline_final_writes_meta(); print()
    test_mode(); print()
    test_ratings(); print()
    test_positions(); print()
    test_d7_reindex(); print()
    test_quarantine_30(); print()
    test_quarantine_informational(); print()
    test_baselines_divergence(); print()
    test_cvr(); print()
    test_algorithm_confounders(); print()
    if FAILURES:
        print(f"{len(FAILURES)} falha(s): {FAILURES}")
        return 1
    print("o número que fecha a iteração vem da série oficial, no país-alvo, descontado o controle — ou não fecha")
    return 0


if __name__ == "__main__":
    sys.exit(main())

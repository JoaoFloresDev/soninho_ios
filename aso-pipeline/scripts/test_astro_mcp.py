#!/usr/bin/env python3
"""Eval of astro_mcp.py — the Astro client hardened with what LEARNINGS #99 measured.

No Astro needed: `_post` is replaced by a scripted fake server, so every misbehaviour
(500, connection refused, empty SERP, lying add counter, another app's payload, duplicated
pool rows) is reproduced deterministically.

    /usr/local/bin/python3 test_astro_mcp.py
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures" / "astro"
sys.path.insert(0, str(HERE))
os.environ["ASTRO_NO_RESTART"] = "1"
import astro_mcp as am  # noqa: E402

FAILURES = []
APP = "1000000001"


def expect(label, cond, detail=""):
    print(f"[{'ok  ' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(label)


def fx(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


# ---------- fake MCP server ----------

class FakeServer:
    """Scripted server. `script[tool]` is a list of responses consumed in order (the last one
    repeats). A response is a payload (wrapped as MCP text content) or an Exception to raise."""

    def __init__(self, script):
        self.script = {k: list(v) for k, v in script.items()}
        self.calls = []        # tool names actually reaching the server
        self.inits = 0

    def __call__(self, payload, expect_session=False):
        m = payload.get("method")
        if m == "initialize":
            self.inits += 1
            return "sid-%d" % self.inits, json.dumps({"jsonrpc": "2.0", "id": payload["id"], "result": {}})
        if m == "notifications/initialized":
            return None, ""
        if m == "tools/list":
            return None, json.dumps({"result": {"tools": []}})
        tool = payload["params"]["name"]
        self.calls.append((tool, payload["params"]["arguments"]))
        seq = self.script.get(tool)
        if not seq:
            raise AssertionError(f"tool not scripted: {tool}")
        resp = seq.pop(0) if len(seq) > 1 else seq[0]
        if isinstance(resp, Exception):
            raise resp
        text = json.dumps(resp, ensure_ascii=False)
        return None, json.dumps({"jsonrpc": "2.0", "id": payload["id"],
                                 "result": {"content": [{"type": "text", "text": text}]}})


def install(server):
    am._post = server
    am._session_id = None
    am._sleep = lambda s: None
    am.RATE_LIMIT = 0  # limiter tested on its own
    am._wait_for_server = lambda: True
    return server


def run_cli(argv):
    """Run main(argv) → (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            am.main(argv)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (1 if e.code else 0)
    return code, out.getvalue(), err.getvalue()


def http500():
    return urllib.error.HTTPError(am.MCP_URL, 500, "Internal Server Error", {}, None)


# ---------- tests ----------

def test_payload_of_other_app_exits_4():
    print("# pull: payload de outro app → exit 4, nada escrito")
    install(FakeServer({"get_app_keywords": [fx("keywords_other_app.json")]}))
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "astro_br.json"
        code, _o, err = run_cli(["pull", APP, "br", "--out", str(out)])
        expect("payload de outro app → exit 4", code == 4, f"code={code} err={err}")
        expect("exit 4 não grava o arquivo", not out.exists())
        expect("mensagem cita o app errado", "2000000002" in err, err)
    ok, why = am.validate_payload(fx("keywords_ok.json"), APP, "br")
    expect("payload certo valida", ok, why)
    ok, _ = am.validate_payload(fx("keywords_ok.json"), APP, "us")
    expect("payload de outro store → recusado", not ok)
    ok, _ = am.validate_payload(fx("keywords_ok.json")["keywords"], APP, "br")
    expect("lista legada sem appId e sem tokens → recusada (não dá pra provar de quem é)", not ok)
    ok, _ = am.validate_payload(fx("keywords_ok.json")["keywords"], APP, "br", ["passos"])
    expect("lista legada com tokens que não aparecem → recusada", not ok)
    ok, _ = am.validate_payload(fx("keywords_ok.json")["keywords"], APP, "br", ["gastos"])
    expect("lista legada com token esperado → aceita", ok)
    install(FakeServer({"get_app_keywords": [fx("keywords_ok.json")]}))
    code, o, _ = run_cli(["pull", APP, "br"])
    expect("pull do app certo → exit 0 e payload intacto no stdout",
           code == 0 and json.loads(o)["appId"] == APP, f"code={code}")


def test_add_counts_by_readback():
    print("# add: o contador do servidor mente; conta pelo read-back")
    before = fx("keywords_ok.json")
    after = json.loads(json.dumps(before))
    after["keywords"] += [{"keyword": "gastos do mes", "store": "br", "currentRanking": 1000},
                          {"keyword": "financas pessoais", "store": "br", "currentRanking": 80}]
    srv = install(FakeServer({"get_app_keywords": [before, after],
                              "add_keywords": [fx("add_response_lie.json")]}))
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "kw.txt"
        f.write_text("gastos do mes\nFinancas Pessoais\ncontrole financeiro\ngastos do mes\n", encoding="utf-8")
        code, o, err = run_cli(["add", APP, "br", "--from-file", str(f)])
    rep = json.loads(o)
    expect("added:0 do servidor com os termos no read-back → added_by_readback = 2",
           rep["added_by_readback"] == ["financas pessoais", "gastos do mes"], rep)
    expect("server_claimed_added registrado (0) mas não usado", rep["server_claimed_added"] == 0)
    expect("exit 0 quando todos os pedidos estão no pool", code == 0, f"code={code} err={err}")
    sent = [a["keywords"] for t, a in srv.calls if t == "add_keywords"]
    expect("termo já rastreado NÃO é reenviado (é assim que o pool duplicou, #99.3)",
           sent == [["gastos do mes", "financas pessoais"]], sent)
    expect("entrada deduplicada e normalizada (caixa)", "Financas Pessoais" not in json.dumps(sent))

    # the opposite lie: server says added=2 but one term never landed
    after2 = json.loads(json.dumps(before))
    after2["keywords"].append({"keyword": "gastos do mes", "store": "br", "currentRanking": 1000})
    install(FakeServer({"get_app_keywords": [before, after2],
                        "add_keywords": [{"added": 2, "results": []}]}))
    code, o, _ = run_cli(["add", APP, "br", "gastos do mes", "financas pessoais"])
    rep = json.loads(o)
    expect("servidor diz added=2, read-back mostra 1 → missing_after_add",
           rep["missing_after_add"] == ["financas pessoais"], rep)
    expect("termo faltando → exit 1", code == 1, f"code={code}")

    install(FakeServer({"get_app_keywords": [http500(), http500()]}))
    code, _o, err = run_cli(["add", APP, "br", "x"])
    expect("pool ilegível antes do add → exit 3 e nada enviado", code == 3, f"code={code} {err}")


def test_competitors_refused():
    print("# competitors: recusado sem tocar o servidor (#99)")
    srv = install(FakeServer({}))
    code, _o, err = run_cli(["competitors", APP, "controle financeiro", "br"])
    expect("competitors → exit 2", code == 2, f"code={code}")
    expect("mensagem cita LEARNINGS #99", "#99" in err, err)
    code, _o, err = run_cli(["call", "extract_competitors_keywords", '{"keyword":"x","store":"br"}'])
    expect("call extract_competitors_keywords → exit 2 também", code == 2, f"code={code}")
    data, e = am.call("extract_competitors_keywords", {"keyword": "x", "store": "br"})
    expect("call() devolve erro 'refused'", data is None and e and e["code"] == "refused")
    expect("nenhuma chamada chegou ao servidor", srv.calls == [], srv.calls)


def test_serp_and_suggestions():
    print("# serp/suggestions existem; SERP vazio na 1ª tentativa é refeito")
    parser = am.build_parser()
    subs = parser._subparsers._group_actions[0].choices  # noqa: SLF001
    expect("subcomando serp existe", "serp" in subs)
    expect("subcomando suggestions existe", "suggestions" in subs)
    expect("subcomando dedup existe", "dedup" in subs)

    srv = install(FakeServer({"search_app_store": [fx("serp_empty.json"), fx("serp_ok.json")]}))
    data, info = am.serp("controle financeiro", "br")
    expect("vazio → retry → ok", info["state"] == "ok" and info["attempts"] == 2, info)
    expect("payload do retry devolvido", len(am.serp_apps(data)) == 3)
    expect("2 chamadas ao servidor", len(srv.calls) == 2)

    install(FakeServer({"search_app_store": [fx("serp_empty.json")]}))
    code, _o, err = run_cli(["serp", "controle financeiro", "br"])
    expect("vazio 2× → exit 3 (não verificado), nunca 'sem concorrência'", code == 3, f"code={code}")
    _d, info = am.serp("controle financeiro", "br")
    expect("vazio 2× → state empty com 2 tentativas", info == {"attempts": 2, "state": "empty", "error": None}, info)

    install(FakeServer({"get_keyword_suggestions": [{"suggestions": [{"keyword": "gastos"}]}]}))
    code, o, _ = run_cli(["suggestions", APP, "br"])
    expect("suggestions → exit 0", code == 0 and "gastos" in o, f"code={code}")


def test_500_restart_and_retry():
    print("# HTTP 500: 1 restart + nova sessão + 1 retry; 2× = não verificado")
    restarts = []
    am._restart_astro = lambda: restarts.append(1)
    srv = install(FakeServer({"get_app_keywords": [http500(), fx("keywords_ok.json")]}))
    data, err = am.call("get_app_keywords", {"appId": APP, "store": "br"})
    expect("500 → restart → retry ok", err is None and data["appId"] == APP, err)
    expect("1 restart", len(restarts) == 1, restarts)
    expect("sessão reiniciada (2 initialize)", srv.inits == 2, srv.inits)

    restarts.clear()
    install(FakeServer({"get_app_keywords": [http500(), http500(), fx("keywords_ok.json")]}))
    data, err = am.call("get_app_keywords", {"appId": APP, "store": "br"})
    expect("500 duas vezes → erro http500 (sem 3ª tentativa)", data is None and err["code"] == "http500", err)
    expect("ainda 1 restart só", len(restarts) == 1, restarts)
    install(FakeServer({"get_app_keywords": [http500()]}))
    code, _o, _e = run_cli(["pull", APP, "br"])
    expect("pull com 500 persistente → exit 3", code == 3, f"code={code}")

    install(FakeServer({"get_app_keywords": [urllib.error.URLError("Connection refused"), fx("keywords_ok.json")]}))
    data, err = am.call("get_app_keywords", {"appId": APP, "store": "br"})
    expect("connection refused (servidor caiu, volta em ~60 s) → espera → retry ok", err is None, err)


def test_rate_limit_shared():
    print("# rate limit compartilhado entre processos (arquivo com lock)")
    with tempfile.TemporaryDirectory() as d:
        am.RATE_FILE = Path(d) / "rate.json"
        am.RATE_LIMIT = 3
        waits = []
        clock = [1000.0]
        real_time = am.time.time
        am.time.time = lambda: clock[0]

        def fake_sleep(s):
            waits.append(s)
            clock[0] += s
        am._sleep = fake_sleep
        try:
            for _ in range(3):
                am._rate_gate()
            stamps = json.loads(am.RATE_FILE.read_text())
            expect("carimbos persistidos no arquivo compartilhado", len(stamps) == 3, stamps)
            am._rate_gate()
        finally:
            am.time.time = real_time
        expect("4ª chamada dentro do minuto espera ~60 s", len(waits) == 1 and 59 < waits[0] <= 60.1, waits)
        am.RATE_LIMIT = 0


def test_dedup_and_helpers():
    print("# duplicatas no pool + helpers puros")
    dups = am.duplicates(fx("keywords_dups.json"))
    expect("duplicata por caixa detectada", dups == {"controle financeiro": 2}, dups)
    install(FakeServer({"get_app_keywords": [fx("keywords_dups.json")]}))
    code, _o, err = run_cli(["pull", APP, "br"])
    expect("pull com duplicata → exit 0 + WARN", code == 0 and "duplicado" in err, f"code={code} {err}")
    code, o, _ = run_cli(["dedup", APP, "br"])
    expect("dedup sem --fix com duplicata → exit 1 e lista", code == 1 and "controle financeiro" in o, f"code={code}")
    fixed = fx("keywords_ok.json")
    srv = install(FakeServer({"get_app_keywords": [fx("keywords_dups.json"), fixed],
                              "remove_keywords": [{"removed": 2}],
                              "add_keywords": [{"added": 0}]}))
    code, o, _ = run_cli(["dedup", APP, "br", "--fix"])
    expect("dedup --fix → remove + re-add + verifica → exit 0", code == 0 and json.loads(o)["fixed"], o)
    expect("--fix chamou remove e add uma vez", [t for t, _ in srv.calls].count("remove_keywords") == 1)

    to_send, already = am.plan_add(["Orçamento", "orcamento", "orçamento ", "Controle  Financeiro"],
                                   am.payload_terms(fx("keywords_ok.json")))
    expect("acento preservado (orçamento ≠ orcamento), caixa/espaço normalizados",
           to_send == ["orçamento", "orcamento"] and already == ["controle financeiro"], (to_send, already))
    expect("SSE `data:` vira JSON", am._sse_to_json('event: message\ndata: {"a":1}\n\n') == '{"a":1}')
    with tempfile.TemporaryDirectory() as d:
        a = Path(d) / "a.json"
        a.write_text(json.dumps(fx("keywords_ok.json")), encoding="utf-8")
        c = Path(d) / "pool.csv"
        c.write_text("Keyword,Ranking,Popularity\ncontrole financeiro,,\norcamento mensal,,\n", encoding="utf-8")
        run_cli(["merge", "--astro", str(a), str(c)])
        rows = c.read_text(encoding="utf-8").splitlines()
        expect("merge aceita o payload em dict (formato atual do Astro)", "controle financeiro,14,48" in rows[1], rows)
        expect("rank 1000 vira OUT", rows[2].startswith("orcamento mensal,OUT"), rows)


def main():
    test_payload_of_other_app_exits_4(); print()
    test_add_counts_by_readback(); print()
    test_competitors_refused(); print()
    test_serp_and_suggestions(); print()
    test_500_restart_and_retry(); print()
    test_rate_limit_shared(); print()
    test_dedup_and_helpers(); print()
    if FAILURES:
        print(f"{len(FAILURES)} falha(s): {FAILURES}")
        return 1
    print("astro_mcp: contador pelo read-back, payload validado, competitors recusado, SERP vazio refeito, 500 com restart")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
astro_mcp.py — Astro Desktop MCP HTTP client for the ASO pipeline (hardened, LEARNINGS #99).

Astro Desktop exposes an MCP server at http://127.0.0.1:8089/mcp. This client wraps the calls
the pipeline uses and treats the server's MEASURED misbehaviour as part of normal use:

  ./scripts/astro_mcp.py list                                      # tracked apps
  ./scripts/astro_mcp.py add-app <APP_ID> iphone                   # bootstrap app
  ./scripts/astro_mcp.py add <APP_ID> us --from-file kw.txt        # push keywords (read-back oracle)
  ./scripts/astro_mcp.py pull <APP_ID> us > astro_us.json          # rankings (payload validated)
  ./scripts/astro_mcp.py dedup <APP_ID> us [--fix]                 # duplicated pool rows
  ./scripts/astro_mcp.py serp "<term>" us [--limit 10]             # SERP top N (retry on empty)
  ./scripts/astro_mcp.py suggestions <APP_ID> us                   # discovery only (no volume)
  ./scripts/astro_mcp.py ratings <APP_ID> [store]
  ./scripts/astro_mcp.py top us [--category X]
  ./scripts/astro_mcp.py merge --astro astro_us.json pool.csv ...  # Astro → 14-col CSVs
  ./scripts/astro_mcp.py call <tool> '<json>'                      # any tool ('tools' lists them)
  ./scripts/astro_mcp.py competitors ...                           # REFUSED, exit 2 (#99)

Exit codes (every subcommand): 0 ok · 1 error · 2 refused by policy · 3 not verified (server
unreachable after retry, SERP still empty, read-back unreadable) · 4 payload of ANOTHER app.

MEASURED behaviour of Astro Desktop (LEARNINGS #99, 13 stores, 01/10/2026) and what this
client does about each one:
  - `extract_competitors_keywords` KILLS the server (7 calls, 7 failures; back in ~60 s). With
    agents in parallel each attempt takes Astro down for everyone. → `competitors` and
    `call extract_competitors_keywords` refuse with exit 2 and never reach the server.
    Substitute: derive competitor loading from the SERPs (`market_intel.py serp`/`gap`).
  - `add_keywords` answers `added: 0 / skipped: N / "Already tracked"` and the terms DO go in.
    The counter is not state. → `add` reads the pool before and after; the count printed is
    the read-back diff, never the server's `added`.
  - Seeding creates DUPLICATED pool rows, and a duplicate breaks other calls on that store
    (`Keyword 'X' matches 2 tracked entries`). → `add` never re-sends a term already in the
    pool (case/space-normalised); `pull` warns with the duplicate count; `dedup --fix` removes
    and re-adds once, then verifies.
  - An EMPTY SERP on the 1st attempt is transient (4 of 50, all fine on the 2nd). → `serp`
    retries once on empty; still empty = exit 3 ("não verificado"), never "no competition".
  - HTTP 500 = the desktop app is wedged (500 under concurrency too). → 1 retry after a
    restart (`killall Astro; open -a Astro`, wait for the port) and a fresh MCP session.
    `ASTRO_NO_RESTART=1` disables the restart (retry only).
  - `get_app_keywords` returned ANOTHER tracked app's set twice (aso/learnings.md, 01/09).
    → `pull` checks appId/store of the payload (and `--expect-tokens`) and exits 4.
  - Rate: 30 tool calls per minute. → shared limiter across processes (file lock), so parallel
    agents queue instead of piling 500s on the server.

Env: ASTRO_MCP_URL (default http://127.0.0.1:8089/mcp) · ASTRO_RATE_LIMIT (30) ·
ASTRO_RATE_FILE (~/.cache/astro_mcp_rate.json) · ASTRO_NO_RESTART · ASTRO_RESTART_CMD.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MCP_URL = os.environ.get("ASTRO_MCP_URL", "http://127.0.0.1:8089/mcp")
RATE_LIMIT = int(os.environ.get("ASTRO_RATE_LIMIT", "30"))
RATE_WINDOW_S = 60.0
RATE_FILE = Path(os.environ.get("ASTRO_RATE_FILE", str(Path.home() / ".cache" / "astro_mcp_rate.json")))
RESTART_CMD = os.environ.get("ASTRO_RESTART_CMD", "killall Astro; sleep 3; open -a Astro")
SERVER_WAIT_S = 75  # the server comes back by itself in ~60 s after a crash (#99)
RANK_OUT = 1000      # Astro writes >= 1000 (or 0) for "not ranked"

REFUSED_TOOLS = {
    "extract_competitors_keywords":
        "REFUSED (LEARNINGS #99): extract_competitors_keywords derruba o Astro (7/7 falhas, "
        "servidor fora por ~60 s pra todos os agentes). Use o carregamento derivado dos SERPs: "
        "market_intel.py serp + gap (cobre name/subtitle, NÃO o keyword field alheio).",
}

EXIT_OK, EXIT_ERR, EXIT_REFUSED, EXIT_UNVERIFIED, EXIT_OTHER_APP = 0, 1, 2, 3, 4

_session_id: str | None = None
_req_id = 0
_sleep = time.sleep  # patched by tests


class AstroError(Exception):
    """Transport-level failure after the retry policy ran out. `kind` ∈ {http500, http, unreachable}."""

    def __init__(self, kind: str, detail: str):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


# ---------- transport ----------

def _next_id() -> int:
    global _req_id
    _req_id += 1
    return _req_id


def _post(payload: dict, expect_session: bool = False) -> tuple[str | None, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if _session_id:
        headers["Mcp-Session-Id"] = _session_id
    req = urllib.request.Request(MCP_URL, data=json.dumps(payload).encode(), headers=headers)
    resp = urllib.request.urlopen(req, timeout=300)
    sid = resp.headers.get("Mcp-Session-Id") if expect_session else None
    body = resp.read().decode()
    return sid, _sse_to_json(body)


def _sse_to_json(body: str) -> str:
    """Streamable-HTTP may answer as SSE (`data: {...}`); return the JSON text either way."""
    s = body.lstrip()
    if s.startswith("{") or s.startswith("[") or not s:
        return body
    datas = [ln[5:].strip() for ln in body.splitlines() if ln.startswith("data:")]
    return datas[-1] if datas else body


def _init() -> None:
    global _session_id
    _session_id = None
    sid, _body = _post(
        {
            "jsonrpc": "2.0",
            "id": _next_id(),
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "aso-pipeline-cli", "version": "2.0"},
            },
        },
        expect_session=True,
    )
    _session_id = sid
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"})


def _rate_gate() -> None:
    """Shared limiter: at most RATE_LIMIT tool calls per 60 s across ALL processes on this Mac."""
    if RATE_LIMIT <= 0:
        return
    try:
        import fcntl
    except ImportError:  # pragma: no cover - non-posix
        return
    RATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    while True:
        with open(RATE_FILE, "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            fh.seek(0)
            try:
                stamps = [float(t) for t in json.loads(fh.read() or "[]")]
            except (ValueError, TypeError):
                stamps = []
            now = time.time()
            stamps = [t for t in stamps if now - t < RATE_WINDOW_S]
            if len(stamps) < RATE_LIMIT:
                stamps.append(now)
                fh.seek(0)
                fh.truncate()
                fh.write(json.dumps(stamps))
                return
            wait = RATE_WINDOW_S - (now - min(stamps)) + 0.05
        print(f"astro: rate limit {RATE_LIMIT}/min — aguardando {wait:.1f}s", file=sys.stderr)
        _sleep(max(wait, 0.05))


def _restart_astro() -> None:
    if os.environ.get("ASTRO_NO_RESTART"):
        return
    print("astro: HTTP 500 — reiniciando o Astro Desktop (LEARNINGS #99)", file=sys.stderr)
    subprocess.run(RESTART_CMD, shell=True, check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _wait_for_server()


def _wait_for_server() -> bool:
    deadline = time.time() + SERVER_WAIT_S
    while time.time() < deadline:
        try:
            _init()
            return True
        except Exception:  # noqa: BLE001 - any failure = not up yet
            _sleep(5)
    return False


def _rpc(payload: dict) -> str:
    """One JSON-RPC call with the #99 retry policy: 1 retry; 500 → restart first;
    connection refused → wait for the server to come back first."""
    global _session_id
    last: AstroError | None = None
    for attempt in range(2):
        try:
            if _session_id is None:
                _init()
            _rate_gate()
            _, body = _post(payload)
            return body
        except urllib.error.HTTPError as e:
            if e.code == 500:
                last = AstroError("http500", f"HTTP 500 em {payload.get('params', {}).get('name', payload.get('method'))}")
                if attempt == 0:
                    _restart_astro()
                    _session_id = None
                    continue
            elif e.code in (400, 404) and attempt == 0:
                # expired/unknown session → new session, same call
                last = AstroError("http", f"HTTP {e.code}")
                _session_id = None
                continue
            else:
                last = AstroError("http", f"HTTP {e.code}")
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            last = AstroError("unreachable", str(getattr(e, "reason", e)))
            if attempt == 0:
                _session_id = None
                print("astro: servidor fora — aguardando ele voltar (até ~75 s)", file=sys.stderr)
                _wait_for_server()
                continue
            break
    raise last or AstroError("unreachable", "sem resposta")


def call(tool: str, args: dict) -> tuple[Any, dict | None]:
    """Call an MCP tool. Returns (parsed_payload, error_or_None).

    Transport failures after the retry policy come back as
    error = {"code": "http500"|"http"|"unreachable"|"refused", "message": ...}.
    Refused tools (#99) never reach the server."""
    if tool in REFUSED_TOOLS:
        return None, {"code": "refused", "message": REFUSED_TOOLS[tool]}
    try:
        body = _rpc({
            "jsonrpc": "2.0",
            "id": _next_id(),
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        })
    except AstroError as e:
        return None, {"code": e.kind, "message": e.detail}
    try:
        d = json.loads(body)
    except json.JSONDecodeError:
        return None, {"code": "bad_json", "message": body[:300]}
    if "error" in d:
        return None, d["error"]
    res = d.get("result", {}) or {}
    for c in res.get("content", []):
        if c.get("type") == "text":
            if res.get("isError"):
                return None, {"code": "tool_error", "message": c["text"][:500]}
            try:
                return json.loads(c["text"]), None
            except json.JSONDecodeError:
                return c["text"], None
    return None, None


def _exit_for(err: dict) -> int:
    code = (err or {}).get("code")
    if code == "refused":
        return EXIT_REFUSED
    if code in ("unreachable", "http500"):
        return EXIT_UNVERIFIED
    return EXIT_ERR


def _die(err: dict, what: str) -> None:
    print(f"err ({what}): {err}", file=sys.stderr)
    sys.exit(_exit_for(err))


# ---------- pure helpers (tested without a server) ----------

def norm_kw(s: str) -> str:
    """Pool identity of a term: NFC, lowercase, collapsed spaces (accent KEPT — `orçamento`
    and `orcamento` are different queries; aso/learnings: case-mismatch zeroes pop)."""
    return " ".join(unicodedata.normalize("NFC", s or "").strip().lower().split())


def payload_keywords(data: Any) -> list[dict]:
    """Rows of a get_app_keywords payload (current dict format or the legacy plain list)."""
    if isinstance(data, dict):
        rows = data.get("keywords")
        return rows if isinstance(rows, list) else []
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    return []


def payload_terms(data: Any) -> list[str]:
    return [norm_kw(r.get("keyword", "")) for r in payload_keywords(data) if r.get("keyword")]


def duplicates(data: Any) -> dict[str, int]:
    seen: dict[str, int] = {}
    for t in payload_terms(data):
        seen[t] = seen.get(t, 0) + 1
    return {t: n for t, n in seen.items() if n > 1}


def validate_payload(data: Any, app_id: str, store: str | None = None,
                     expect_tokens: list[str] | None = None) -> tuple[bool, str]:
    """Is this get_app_keywords payload really (app_id, store)? (aso/learnings 01/09: the MCP
    returned another tracked app's set twice). Returns (ok, reason)."""
    if data is None:
        return False, "payload vazio"
    if isinstance(data, dict):
        pid = data.get("appId") or data.get("app_id")
        if pid is not None and str(pid) != str(app_id):
            return False, f"payload do app {pid} ({data.get('app')!r}), não do {app_id}"
        pstore = data.get("store")
        if store and pstore and str(pstore).lower() != store.lower():
            return False, f"payload do store {pstore}, não do {store}"
        if pid is None and not expect_tokens:
            return False, "payload sem appId e sem --expect-tokens: impossível provar de quem é"
    rows = payload_keywords(data)
    if store:
        wrong = {str(r.get("store")).lower() for r in rows if r.get("store")} - {store.lower()}
        if wrong:
            return False, f"linhas de outro store no payload: {sorted(wrong)}"
    if isinstance(data, list) and not expect_tokens:
        return False, "payload em lista sem appId: passe --expect-tokens (tokens do name/subtitle)"
    if expect_tokens:
        toks = {norm_kw(t) for t in expect_tokens if t.strip()}
        words = set()
        for t in payload_terms(data):
            words |= set(t.split())
        if rows and not (toks & words):
            return False, f"nenhum token esperado {sorted(toks)} aparece no pool — set de outro app?"
    return True, "ok"


def plan_add(requested: list[str], pool_before: list[str]) -> tuple[list[str], list[str]]:
    """(to_send, already_tracked). Input deduped by norm_kw; terms already in the pool are NOT
    re-sent — re-adding is how the pool got duplicated rows (#99 item 3)."""
    have = set(pool_before)
    to_send, already, seen = [], [], set()
    for raw in requested:
        k = norm_kw(raw)
        if not k or k in seen:
            continue
        seen.add(k)
        (already if k in have else to_send).append(k)
    return to_send, already


def readback_report(requested: list[str], before: list[str], after: list[str],
                    server_claimed: int | None) -> dict:
    """The ONLY count that is state: what the pool shows after the add (#99 item 2)."""
    req = []
    for r in requested:
        k = norm_kw(r)
        if k and k not in req:
            req.append(k)
    b, a = set(before), set(after)
    return {
        "requested": len(req),
        "already_tracked": sorted(k for k in req if k in b),
        "added_by_readback": sorted(k for k in req if k in a and k not in b),
        "missing_after_add": sorted(k for k in req if k not in a),
        "duplicates_after": {t: n for t, n in _count(after).items() if n > 1},
        "server_claimed_added": server_claimed,
        "count_source": "read-back (get_app_keywords) — o contador do add_keywords não é estado (#99)",
    }


def _count(terms: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in terms:
        out[t] = out.get(t, 0) + 1
    return out


def serp_apps(data: Any) -> list[dict]:
    if isinstance(data, dict):
        apps = data.get("apps") or data.get("results") or []
        return apps if isinstance(apps, list) else []
    if isinstance(data, list):
        return data
    return []


def serp(keyword: str, store: str, limit: int = 10) -> tuple[dict | None, dict]:
    """SERP with the #99 policy: an empty answer is retried ONCE. Returns (payload, info) with
    info = {state: ok|empty|error, attempts, error}. Empty after the retry = not verified."""
    info: dict[str, Any] = {"attempts": 0, "state": "error", "error": None}
    data = None
    for _ in range(2):
        info["attempts"] += 1
        data, err = call("search_app_store", {"keyword": keyword, "store": store, "limit": limit})
        if err:
            info.update(state="error", error=err)
            return None, info
        if serp_apps(data):
            info["state"] = "ok"
            return data, info
        info["state"] = "empty"
    return data, info


def pull_keywords(app_id: str, store: str) -> tuple[Any, dict | None]:
    return call("get_app_keywords", {"appId": app_id, "store": store})


# ---------- subcommands ----------

def cmd_call(args) -> None:
    """Generic passthrough: call ANY Astro MCP tool with JSON args (refused tools excepted).

    Exists because a Claude Code session whose astro MCP server failed to connect at
    startup has no mcp__astro__* tools at all — but Astro Desktop is still serving on
    127.0.0.1:8089. This keeps the whole ASO chain runnable over Bash in that session.
    """
    if args.tool in REFUSED_TOOLS:
        print(REFUSED_TOOLS[args.tool], file=sys.stderr)
        sys.exit(EXIT_REFUSED)
    if args.tool == "tools":
        try:
            body = _rpc({"jsonrpc": "2.0", "id": _next_id(), "method": "tools/list"})
        except AstroError as e:
            _die({"code": e.kind, "message": e.detail}, "tools/list")
        d = json.loads(body)
        for t in d.get("result", {}).get("tools", []):
            sch = t.get("inputSchema", {})
            print(json.dumps({"name": t["name"], "required": sch.get("required", []),
                              "props": list(sch.get("properties", {}).keys())}))
        return
    try:
        payload = json.loads(args.json_args) if args.json_args else {}
    except json.JSONDecodeError as e:
        sys.exit(f"bad JSON args: {e}")
    data, err = call(args.tool, payload)
    if err:
        _die(err, args.tool)
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_list(_args) -> None:
    data, err = call("list_apps", {})
    if err:
        _die(err, "list_apps")
    if isinstance(data, list):
        for a in data:
            print(
                f"[{a.get('appId', '?'):>12}] "
                f"{(a.get('name') or '?')[:45]:<45} "
                f"kw={a.get('keywordCount', 0):>4} "
                f"stores={a.get('stores', [])}"
            )
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_add_app(args) -> None:
    data, err = call("add_app", {"appStoreId": args.appId, "platform": args.platform})
    if err:
        _die(err, "add_app")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _pull_terms_or_none(app_id: str, store: str) -> list[str] | None:
    data, err = pull_keywords(app_id, store)
    if err:
        return None
    ok, _why = validate_payload(data, app_id, store)
    return payload_terms(data) if ok else None


def cmd_add(args) -> None:
    """Add keywords with the read-back oracle (#99): skip what is already tracked, send the
    rest in batches of 100, then count from get_app_keywords — never from `added`."""
    if args.from_file:
        kws = [l.strip() for l in open(args.from_file, encoding="utf-8") if l.strip()]
    else:
        kws = args.keywords
    if not kws:
        sys.exit("no keywords")
    before = _pull_terms_or_none(args.appId, args.store)
    if before is None:
        print("err: não consegui ler o pool ANTES do add (read-back é o oráculo) — nada enviado",
              file=sys.stderr)
        sys.exit(EXIT_UNVERIFIED)
    to_send, already = plan_add(kws, before)
    claimed = 0
    for i in range(0, len(to_send), 100):
        batch = to_send[i: i + 100]
        print(f"Batch {i // 100 + 1}: {len(batch)} keywords...", file=sys.stderr)
        data, err = call("add_keywords", {"appId": args.appId, "keywords": batch,
                                          "store": args.store, "platform": args.platform})
        if err:
            print(f"err on batch {i // 100 + 1}: {err} — conferindo o pool assim mesmo", file=sys.stderr)
            continue
        if isinstance(data, dict) and isinstance(data.get("added"), int):
            claimed += data["added"]
    after = _pull_terms_or_none(args.appId, args.store)
    if after is None:
        print("err: add enviado mas o read-back falhou — estado NÃO verificado", file=sys.stderr)
        sys.exit(EXIT_UNVERIFIED)
    rep = readback_report(kws, before, after, claimed)
    rep.update(app_id=args.appId, store=args.store, sent=len(to_send))
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    print(f"Total (read-back): added={len(rep['added_by_readback'])} "
          f"already={len(rep['already_tracked'])} missing={len(rep['missing_after_add'])} "
          f"/ {rep['requested']} (servidor disse added={claimed})", file=sys.stderr)
    if rep["duplicates_after"]:
        print(f"WARN: {len(rep['duplicates_after'])} termo(s) duplicado(s) no pool — rode `dedup --fix`",
              file=sys.stderr)
    sys.exit(EXIT_ERR if rep["missing_after_add"] else EXIT_OK)


def cmd_pull(args) -> None:
    """Pull all tracked keywords for app+store → JSON on stdout (or --out). Payload validated:
    another app's set exits 4 and writes nothing."""
    data, err = pull_keywords(args.appId, args.store)
    if err:
        _die(err, "get_app_keywords")
    toks = [t for t in (args.expect_tokens or "").split(",") if t.strip()]
    ok, why = validate_payload(data, args.appId, args.store, toks or None)
    if not ok:
        print(f"REFUSED (exit 4): {why}", file=sys.stderr)
        sys.exit(EXIT_OTHER_APP)
    if not payload_keywords(data):
        print(f"WARN: pool vazio pra {args.appId}/{args.store} — o app não está rastreado neste store "
              f"(add-app + add), não é 'nenhum termo ranqueia'", file=sys.stderr)
    dups = duplicates(data)
    if dups:
        print(f"WARN: {len(dups)} termo(s) duplicado(s) no pool ({', '.join(sorted(dups)[:5])}…) — "
              f"duplicata quebra outras chamadas neste store; rode `dedup --fix`", file=sys.stderr)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out} ({len(payload_keywords(data))} keywords)", file=sys.stderr)
    else:
        print(text)


def cmd_dedup(args) -> None:
    """Report duplicated pool rows; --fix = remove_keywords + re-add once + verify (#99 item 3)."""
    data, err = pull_keywords(args.appId, args.store)
    if err:
        _die(err, "get_app_keywords")
    ok, why = validate_payload(data, args.appId, args.store)
    if not ok:
        print(f"REFUSED (exit 4): {why}", file=sys.stderr)
        sys.exit(EXIT_OTHER_APP)
    dups = duplicates(data)
    out: dict[str, Any] = {"app_id": args.appId, "store": args.store, "duplicates": dups, "fixed": False}
    if dups and args.fix:
        _, err = call("remove_keywords", {"appId": args.appId, "store": args.store, "keywords": sorted(dups)})
        if err:
            _die(err, "remove_keywords")
        _, err = call("add_keywords", {"appId": args.appId, "store": args.store,
                                       "keywords": sorted(dups), "platform": args.platform})
        if err:
            _die(err, "add_keywords")
        data2, err = pull_keywords(args.appId, args.store)
        if err:
            _die(err, "get_app_keywords (verify)")
        left = duplicates(data2)
        missing = sorted(set(dups) - set(payload_terms(data2)))
        out.update(fixed=not left and not missing, duplicates_after=left, missing_after=missing)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if dups and (not args.fix or not out["fixed"]):
        sys.exit(EXIT_ERR)


def cmd_merge(args) -> None:
    """Merge an Astro JSON pull into one or more CSV files in-place."""
    astro = json.load(open(args.astro, encoding="utf-8"))
    rows_astro = payload_keywords(astro)
    if not rows_astro:
        sys.exit(f"no keyword rows in {args.astro}")
    by_kw = {norm_kw(k["keyword"]): k for k in rows_astro if k.get("keyword")}
    for csv_path in args.csvs:
        with open(csv_path, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            print(f"skip empty: {csv_path}", file=sys.stderr)
            continue
        hits = 0
        for r in rows:
            a = by_kw.get(norm_kw(r.get("Keyword", "")))
            if not a:
                continue
            hits += 1
            rank = a.get("currentRanking") or 0
            r["Ranking"] = str(rank) if 0 < rank < RANK_OUT else "OUT"
            r["Change"] = str(a.get("rankingChange", 0))
            r["Popularity"] = str(a.get("popularity", ""))
            r["Difficulty"] = str(a.get("difficulty", ""))
            r["Apps in Ranking"] = str(a.get("appsCount", ""))
            r["Last Update"] = (a.get("lastUpdate") or "")[:10]
        fields = list(rows[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"{csv_path}: {hits}/{len(rows)} merged", file=sys.stderr)


def cmd_search(args) -> None:
    """Search rankings for a single keyword (debug helper)."""
    data, err = call("search_rankings", {"keyword": args.keyword, "store": args.store,
                                         "includeHistory": args.history,
                                         "includeStatistics": args.history})
    if err:
        _die(err, "search_rankings")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_serp(args) -> None:
    """App Store SERP for a keyword (top N with name/subtitle/ratings). Empty is retried once;
    still empty = exit 3 (not verified), never 'no competition'."""
    data, info = serp(args.keyword, args.store, args.limit)
    if info["state"] == "error":
        _die(info["error"], "search_app_store")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if info["state"] != "ok":
        print(f"SERP vazio após {info['attempts']} tentativas — não verificado (#99)", file=sys.stderr)
        sys.exit(EXIT_UNVERIFIED)


def cmd_suggestions(args) -> None:
    """Astro keyword suggestions for a tracked app in a store — DISCOVERY only: the suggest
    ignores the country, so it never defines volume."""
    a: dict[str, Any] = {"appId": args.appId, "store": args.store}
    if args.high_popularity:
        a["highPopularity"] = True
    data, err = call("get_keyword_suggestions", a)
    if err:
        _die(err, "get_keyword_suggestions")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_competitors(_args) -> None:
    print(REFUSED_TOOLS["extract_competitors_keywords"], file=sys.stderr)
    sys.exit(EXIT_REFUSED)


def cmd_ratings(args) -> None:
    a = {"appId": args.appId}
    if args.store:
        a["store"] = args.store
    data, err = call("get_app_ratings", a)
    if err:
        _die(err, "get_app_ratings")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_top(args) -> None:
    """Most searched keywords in a store (optionally by category)."""
    a: dict[str, Any] = {"store": args.store, "limit": args.limit}
    if args.category:
        a["category"] = args.category
    data, err = call("get_most_searched_keywords", a)
    if err:
        _die(err, "get_most_searched_keywords")
    print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list tracked apps").set_defaults(func=cmd_list)

    pa = sub.add_parser("add-app", help="add a new app to tracking")
    pa.add_argument("appId")
    pa.add_argument("platform", nargs="?", default="iphone")
    pa.set_defaults(func=cmd_add_app)

    pad = sub.add_parser("add", help="add keywords (count by read-back, never by the server counter)")
    pad.add_argument("appId")
    pad.add_argument("store")
    pad.add_argument("keywords", nargs="*")
    pad.add_argument("--from-file", help="read keywords from file (one per line)")
    pad.add_argument("--platform", default="iphone")
    pad.set_defaults(func=cmd_add)

    pp = sub.add_parser("pull", help="pull all keywords for app+store as JSON (payload validated)")
    pp.add_argument("appId")
    pp.add_argument("store")
    pp.add_argument("--expect-tokens", help="comma list of name/subtitle tokens that must appear in the pool")
    pp.add_argument("--out", help="write the JSON here instead of stdout")
    pp.set_defaults(func=cmd_pull)

    pdd = sub.add_parser("dedup", help="find duplicated pool rows (--fix removes and re-adds once)")
    pdd.add_argument("appId")
    pdd.add_argument("store")
    pdd.add_argument("--fix", action="store_true")
    pdd.add_argument("--platform", default="iphone")
    pdd.set_defaults(func=cmd_dedup)

    pm = sub.add_parser("merge", help="merge Astro JSON into CSV files")
    pm.add_argument("--astro", required=True, help="path to JSON from `pull` cmd")
    pm.add_argument("csvs", nargs="+", help="CSV files to update in-place")
    pm.set_defaults(func=cmd_merge)

    pc = sub.add_parser("call", help="call ANY Astro MCP tool with JSON args (or 'tools' to list)")
    pc.add_argument("tool", help="tool name, or the literal 'tools' to list them")
    pc.add_argument("json_args", nargs="?", default="{}", help="JSON object of arguments")
    pc.set_defaults(func=cmd_call)

    ps = sub.add_parser("search", help="lookup single keyword (debug)")
    ps.add_argument("keyword")
    ps.add_argument("store")
    ps.add_argument("--history", action="store_true")
    ps.set_defaults(func=cmd_search)

    pse = sub.add_parser("serp", help="App Store search results for a keyword (retry once on empty)")
    pse.add_argument("keyword")
    pse.add_argument("store")
    pse.add_argument("--limit", type=int, default=10)
    pse.set_defaults(func=cmd_serp)

    psg = sub.add_parser("suggestions", help="keyword suggestions for app+store (discovery, not volume)")
    psg.add_argument("appId")
    psg.add_argument("store")
    psg.add_argument("--high-popularity", action="store_true")
    psg.set_defaults(func=cmd_suggestions)

    pco = sub.add_parser("competitors", help="REFUSED (LEARNINGS #99) — use market_intel.py serp/gap")
    pco.add_argument("rest", nargs="*")
    pco.set_defaults(func=cmd_competitors)

    pr = sub.add_parser("ratings", help="app ratings per store")
    pr.add_argument("appId")
    pr.add_argument("store", nargs="?")
    pr.set_defaults(func=cmd_ratings)

    pt = sub.add_parser("top", help="most searched keywords in a store")
    pt.add_argument("store")
    pt.add_argument("--category")
    pt.add_argument("--limit", type=int, default=50)
    pt.set_defaults(func=cmd_top)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

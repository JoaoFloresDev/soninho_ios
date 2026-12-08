#!/usr/bin/env python3
"""
pull_analytics.py — the ONE measuring stick of an ASO iteration of soninho.

Why this script exists in this shape (aso_efficacy audit, 27/09/2026): 15 of 16
text iterations that reached the store had no verifiable gain — not because the
text was bad, but because nothing was measured on the right series, the right
day, the right country, against the right control. Every verdict written by hand
("+75% POSITIVE") fell apart on a 30-day window with the target country isolated.
So the numbers come from HERE, from the Sales cache, or they do not exist.

Rules it enforces (LEARNINGS #53 + aso_efficacy 27/09):
  * installs = Product Type 1* only (1, 1F, 1T, F1). Updates (7*) and
    redownloads (3*) never count.
  * D0 = the day the carrier version became READY_FOR_SALE (`live_at`), never
    the day of the PATCH.
  * windows = 30 calendar days before / 30 after D0 (never hand-picked).
  * the number that decides is the TARGET country (the storefronts whose field
    changed); a gain only outside the target is "não é do texto".
  * control = median rate ratio of >= 3 apps with no release / PPO / text change
    in the same window (from scan.py's store_events, read from disk).
  * CI 95% on the rate ratio (Poisson log-normal; `--ci bootstrap` resamples days).
  * n < 30 installs in either target window = "não dá pra saber".

Subcommands:
  baseline                     legacy pull: 60d Sales + versions + ensure the
                               App Analytics ONGOING request (the r15 history
                               only starts the day this request exists — create
                               it for every app BEFORE any iteration)
  d0 --iter DIR --live-at D    write metrics/d00_baseline.json (30d installs 1*
                               per country, last r15 weeks per territory, Astro
                               snapshot files). Status cannot be `live` without it.
  checkpoint --iter DIR --day N   the three numbers so far (target / others / control)
  final --iter DIR [--write-meta] results.final = {alvo_antes, alvo_depois, RR,
                               IC_low, IC_high, controle_mediana, n_alvo, ...}
  floor --country CC           traffic floor: >= 100 installs 1* / 30d in the
                               target country, else the lever is not keywords
  quarantine --iter DIR        list a PPO APPROVED/running, a version in review, or a
                               store event 14 d before / 30 d after the live day.
                               --informational (what aso-deploy-gate runs since
                               21/10/2026: "mudança recente não importa, mas tem que
                               ver se não perde nada") prints them as warnings for the
                               measurement note and exits 0; without it, exit 3 on
                               any finding (strict reading, no caller blocks on it)
  gate --iter DIR              offline consistency of meta.json status vs files
  mode --country CC            standard (>= 100 installs 1*/30d) | small (< 100: the
                               iteration does not stop, it is measured by POSITION and
                               the meta says the reading is directional)
  ratings --countries br,de    iTunes lookup per store → research/ratings_by_store.json;
                               (dado puro: contagem e nota por loja, nunca um gate)
  positions --iter DIR --day N small-mode reading: Δ rank of targets.positions vs Δ rank
                               of untouched terms (same app/store) + visibility; reads
                               snapshot FILES (astro_mcp.py pull), never the Astro itself
  baselines --compare          number of record (Sales 1*) vs a 2nd counter; > 10% = exit 1
  cvr                          r15 unique impressions ÷ installs 1* per territory, with n
  sales-day YYYY-MM-DD         read-only check: that day's Sales report per vendor (installs 1*
                               of the app + all apps), straight from the ASC; never writes the cache
Checkpoints: D7 = re-index only (no verdict, no rollback) · D14 first reading · D28 final.

Sales cache: vendor-wide daily TSVs (`YYYY-MM-DD.tsv.gz`) in $ASO_SALES_CACHE
(default ~/Documents/GambitStudio/_GambitStudio/cache/sales). Filled on demand
from /v1/salesReports; every app's pipeline shares it (one request per day per
lab, not per app — the key's quota is 3600/h, LEARNINGS #57d).

Env vars (defaults match GambitStudio):
  APP_STORE_CONNECT_KEY_ID / _ISSUER_ID / _KEY_PATH
  ASC_VENDOR_NUMBERS="a,b" (default: the lab list in scripts/asc/asc_vendors.py)
  APP_ID (default: 6758740138)   APP_BUNDLE_ID (default: com.gambitstudio.soninho)
  APP_SKU (default: )  ASO_SALES_CACHE  GAMBIT_LAB
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import os
import random
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ─── Config ─────────────────────────────────────────────────────────────────
KEY_ID = os.environ.get("APP_STORE_CONNECT_KEY_ID", "67JG58Q6XH")
ISSUER_ID = os.environ.get("APP_STORE_CONNECT_ISSUER_ID", "98c49316-b223-4d64-955d-b55ae76ab9d2")
KEY_PATH = os.path.expanduser(
    os.environ.get("APP_STORE_CONNECT_KEY_PATH", "~/Documents/GambitStudio/_GambitStudio/keys/asc_api_key.p8")
)
APP_ID = os.environ.get("APP_ID", "6758740138")
BUNDLE_ID = os.environ.get("APP_BUNDLE_ID", "com.gambitstudio.soninho")
APP_SKU = os.environ.get("APP_SKU", "")  # legacy filter for the baseline report
LAB = Path(os.environ.get("GAMBIT_LAB", "~/Documents/GambitStudio/_GambitStudio")).expanduser()
# Every Sales vendor of the account, from the lab's ONE list (scripts/asc/asc_vendors.py): the PF vendor until
# 02/12/2026, the LTDA vendor after the Organization migration. A Sales day is the SUM of all of them (#154).
sys.path.insert(0, str(LAB / "scripts" / "asc"))
from asc_vendors import is_no_report, vendor_numbers  # noqa: E402
VENDOR_NUMBERS = vendor_numbers()
SALES_CACHE = Path(os.environ.get("ASO_SALES_CACHE", str(LAB / "cache" / "sales"))).expanduser()

API_BASE = "https://api.appstoreconnect.apple.com"
SALES_DAYS = 60            # legacy baseline report
WINDOW_DAYS = 30           # before/after windows (aso_efficacy: 30 calendar days)
MIN_N = 30                 # below this in either target window = "não dá pra saber"
MIN_CONTROLS = 3           # fewer controls = "controle insuficiente"
TRAFFIC_FLOOR = 100        # installs 1* / 30d in the target country: >= standard (RR), < small (positions)
QUARANTINE_DAYS = 14       # legacy symmetric value (kept for callers that pass `days=`)
QUARANTINE_BEFORE = 14     # no other store event in the 14 d BEFORE the text live day ...
QUARANTINE_AFTER = 30      # ... nor in the 30 d AFTER it: the measuring window is 30 d (frameworks-2026 §3)
REINDEX_UNTIL_DAY = 14     # D7 reads before the 1st re-index peak (9 d to peak, 14-25 d to full) — no verdict
FINAL_DAY = 28
RANK_ABSENT = 251          # a term not in the top 250 counts as rank 251
POSITION_DELTA = 10        # small mode: median Δ(target) − median Δ(untouched) >= 10 positions (provisional)
MIN_TARGET_TERMS = 3       # small mode: >= 3 targets per target store
MIN_CONTROL_TERMS = 3      # small mode: >= 3 untouched terms of the same app/store, else "controle insuficiente"
# CTR by search position (playbook §4: #1 0.28 · #2 0.06 · #3 0.03; 4-10 0.01 provisional; > 10 = 0)
CTR_BY_RANK = {1: 0.28, 2: 0.06, 3: 0.03}
CTR_4_TO_10 = 0.01
ALGO_CHANGES = Path(os.environ.get("ASO_ALGO_CHANGES",
                                   str(LAB / "aso" / "reference" / "algorithm_changes.json"))).expanduser()
INSTALL = {"1", "1F", "1T", "F1"}
UPDATE = {"7", "7F", "7T", "F7"}
REDL = {"3", "3F", "3T", "F3"}
RUNNING_STATES = {"WAITING_FOR_REVIEW", "IN_REVIEW", "PENDING_APPLE_RELEASE",
                  "PENDING_DEVELOPER_RELEASE", "READY_FOR_REVIEW"}

OUT_DIR = Path(__file__).resolve().parent.parent / "reports"
TODAY = datetime.now(timezone.utc).date()


# ─── Auth (lazy — offline subcommands never import jwt/requests) ────────────
def jwt_token() -> str:
    import jwt
    with open(KEY_PATH) as f:
        private_key = f.read()
    now = int(time.time())
    return jwt.encode(
        {"iss": ISSUER_ID, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
        private_key,
        algorithm="ES256",
        headers={"kid": KEY_ID, "typ": "JWT"},
    )


def session():
    import requests
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {jwt_token()}"})
    return s


def api_get(sess, path, **params):
    """GET with a fresh token per call (a 20-min token dies inside long pulls, #57)."""
    sess.headers["Authorization"] = f"Bearer {jwt_token()}"
    r = sess.get(f"{API_BASE}{path}", params=params or None)
    if r.status_code != 200:
        print(f"  ! GET {path} → HTTP {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return None
    return r.json()


# ─── App lookup ─────────────────────────────────────────────────────────────
def resolve_app_id(sess=None) -> str:
    if APP_ID and not APP_ID.startswith("__"):
        return APP_ID
    if sess is None:
        raise SystemExit("APP_ID not set (placeholder left) — pass --app-id or export APP_ID")
    data = (api_get(sess, "/v1/apps", **{"filter[bundleId]": BUNDLE_ID, "limit": 1}) or {}).get("data", [])
    if not data:
        raise SystemExit(f"App with bundleId {BUNDLE_ID} not found")
    return data[0]["id"]


def app_versions(sess, app_id: str) -> list[dict]:
    return (api_get(sess, f"/v1/apps/{app_id}/appStoreVersions", limit=10) or {}).get("data", [])


def app_experiments(sess, app_id: str) -> list[dict]:
    out = []
    for v in app_versions(sess, app_id):
        d = api_get(sess, f"/v1/appStoreVersions/{v['id']}/appStoreVersionExperimentsV2", limit=20)
        out.extend((d or {}).get("data", []))
    return out


# ─── Sales cache ────────────────────────────────────────────────────────────
def cache_path(d: date) -> Path:
    return SALES_CACHE / f"{d.isoformat()}.tsv.gz"


class SalesReadError(RuntimeError):
    """A vendor's Sales report could not be read (401/429/5xx/network): the day is NOT read."""


def fetch_sales_day(sess, d: date, vendors=None) -> bytes | None:
    """Gzipped SALES/SUMMARY/DAILY report merged over every vendor; None when no vendor has one.
    Raises SalesReadError when ANY vendor failed — a partial day is never cached as complete (#80b, #154)."""
    return _merge_gz_reports([_fetch_vendor_sales_day(sess, d, v) for v in (vendors or VENDOR_NUMBERS)])


def _merge_gz_reports(parts):
    """Gzipped TSV reports (one per vendor) -> one gzipped TSV in the first header's column order; None if all empty."""
    import gzip as _gz
    header, lines = None, []
    for raw in parts:
        if not raw:
            continue
        try:
            text = _gz.decompress(raw).decode("utf-8")
        except OSError:
            text = raw.decode("utf-8", "ignore")
        rows = [ln for ln in text.split("\n") if ln.strip()]
        if not rows:
            continue
        if header is None:
            header, cols = rows[0], rows[0].split("\t")
            lines += rows[1:]
            continue
        own = rows[0].split("\t")
        for ln in rows[1:]:
            vals = dict(zip(own, ln.split("\t")))
            lines.append("\t".join(vals.get(c, "") for c in cols))
    if header is None:
        return None
    return _gz.compress(("\n".join([header] + lines) + "\n").encode("utf-8"))


def _fetch_vendor_sales_day(sess, d: date, vendor: str) -> bytes | None:
    """Raw gzipped SALES/SUMMARY/DAILY report of ONE vendor; None when that vendor has none (404 / 400
    'Invalid vendor number'); SalesReadError on any other failure."""
    sess.headers["Authorization"] = f"Bearer {jwt_token()}"
    try:
        r = sess.get(
            f"{API_BASE}/v1/salesReports",
            params={
                "filter[frequency]": "DAILY", "filter[reportSubType]": "SUMMARY",
                "filter[reportType]": "SALES", "filter[vendorNumber]": vendor,
                "filter[reportDate]": d.isoformat(),
            },
            headers={"Accept": "application/a-gzip"},
        )
    except Exception as e:  # network: not read, never "no sales"
        raise SalesReadError(f"[{d}] vendor {vendor}: {type(e).__name__}: {e}") from e
    if is_no_report(r.status_code, r.text if r.status_code != 200 else ""):
        return None
    if r.status_code != 200:
        raise SalesReadError(f"[{d}] vendor {vendor}: HTTP {r.status_code}: {r.text[:200]}")
    return r.content


def ensure_sales_cache(sess, start: date, end: date) -> int:
    """Fill SALES_CACHE for start..end. A day older than 3d with no report on any
    vendor is cached as an EMPTY file (Apple has nothing for it); recent 404s and
    days where any vendor failed are retried next time. Returns the number of days fetched."""
    SALES_CACHE.mkdir(parents=True, exist_ok=True)
    n = 0
    d = start
    while d <= end:
        p = cache_path(d)
        if not p.exists():
            n += 1
            try:
                raw = fetch_sales_day(sess, d)
            except SalesReadError as e:  # some vendor not read: nothing cached, retried next run
                print(f"  ! sales {e} — day not cached", file=sys.stderr)
                d += timedelta(days=1)
                continue
            if raw is not None:
                p.write_bytes(raw)
            elif (TODAY - d).days > 3:
                p.write_bytes(b"")
        d += timedelta(days=1)
    return n


def load_sales_cache(cache_dir: Path | None = None, app_ids: set[str] | None = None):
    """per[app_id][date] = {"installs", "updates", "redl", "by_country": {cc: installs}}
    plus the sorted list of cached days. 1* only feeds installs/by_country (#53)."""
    cache_dir = Path(cache_dir or SALES_CACHE)
    per: dict = {}
    days: list[str] = []
    for p in sorted(cache_dir.glob("*.tsv.gz")):
        d = p.name[:10]
        days.append(d)
        raw = p.read_bytes()
        if not raw:
            continue
        try:
            text = gzip.GzipFile(fileobj=io.BytesIO(raw)).read().decode("utf-8")
        except OSError:
            text = raw.decode("utf-8", "ignore")
        for r in csv.DictReader(io.StringIO(text), delimiter="\t"):
            if (r.get("Parent Identifier") or "").strip():
                continue  # IAP row
            app = (r.get("Apple Identifier") or "").strip()
            if not app or (app_ids and app not in app_ids):
                continue
            pt = (r.get("Product Type Identifier") or "").strip()
            try:
                u = int(r.get("Units") or 0)
            except ValueError:
                u = 0
            day = per.setdefault(app, {}).setdefault(
                d, {"installs": 0, "updates": 0, "redl": 0, "by_country": {}})
            if pt in INSTALL:
                day["installs"] += u
                cc = (r.get("Country Code") or "").strip()
                day["by_country"][cc] = day["by_country"].get(cc, 0) + u
            elif pt in UPDATE:
                day["updates"] += u
            elif pt in REDL:
                day["redl"] += u
    return per, sorted(days)


def daily_series(per, app_id: str, d0: date, d1: date, countries=None, exclude=None, key="installs"):
    """Daily installs 1* for d0..d1 inclusive (missing day = 0). `countries`
    restricts to those storefronts; `exclude` removes them (the "others")."""
    out = []
    d = d0
    while d <= d1:
        rec = per.get(app_id, {}).get(d.isoformat())
        if rec is None:
            out.append(0)
        elif countries:
            out.append(sum(rec["by_country"].get(c, 0) for c in countries))
        elif exclude:
            out.append(sum(v for c, v in rec["by_country"].items() if c not in exclude))
        else:
            out.append(rec[key])
        d += timedelta(days=1)
    return out


def installs_by_country(per, app_id: str, d0: date, d1: date) -> dict[str, int]:
    tot: dict = defaultdict(int)
    d = d0
    while d <= d1:
        rec = per.get(app_id, {}).get(d.isoformat())
        if rec:
            for c, v in rec["by_country"].items():
                tot[c] += v
        d += timedelta(days=1)
    return dict(sorted(tot.items(), key=lambda x: -x[1]))


# ─── Statistics ─────────────────────────────────────────────────────────────
def rr_ci_poisson(a: int, da: int, b: int, db: int):
    """Rate ratio (after/before) with 95% CI — log-normal approximation on Poisson
    counts, the same computation as the aso_efficacy audit. None when a count is 0."""
    if a <= 0 or b <= 0 or da <= 0 or db <= 0:
        return None, None, None
    rr = (b / db) / (a / da)
    se = math.sqrt(1 / a + 1 / b)
    return rr, rr * math.exp(-1.96 * se), rr * math.exp(1.96 * se)


def rr_ci_bootstrap(before: list[int], after: list[int], n_iter: int = 2000, seed: int = 0):
    """Rate ratio with a 95% percentile CI by resampling DAYS (keeps the day-to-day
    burstiness that Poisson ignores). Deterministic for a given seed."""
    if not before or not after or sum(before) == 0 or sum(after) == 0:
        return None, None, None
    rng = random.Random(seed)
    rr = (sum(after) / len(after)) / (sum(before) / len(before))
    samples = []
    for _ in range(n_iter):
        b = sum(rng.choice(before) for _ in before)
        a = sum(rng.choice(after) for _ in after)
        if b > 0 and a > 0:
            samples.append((a / len(after)) / (b / len(before)))
    if len(samples) < 100:
        return rr, None, None
    samples.sort()
    return rr, samples[int(0.025 * len(samples))], samples[int(0.975 * len(samples)) - 1]


# ─── Windows + verdict ──────────────────────────────────────────────────────
def windows_for(live_at: date, until: date | None = None, window: int = WINDOW_DAYS):
    """before = the `window` days ending the day BEFORE D0; after = D0 .. D0+window-1,
    truncated at `until` (the last cached day) when the after window is not complete yet."""
    b_end = live_at - timedelta(days=1)
    b_start = b_end - timedelta(days=window - 1)
    a_start = live_at
    a_end = live_at + timedelta(days=window - 1)
    if until and until < a_end:
        a_end = until
    return b_start, b_end, a_start, a_end


def control_ratios(per, control_ids, b_start, b_end, a_start, a_end, min_before: int = 20):
    """(app_id, before, after, RR) for each control app with >= min_before installs."""
    out = []
    db = (b_end - b_start).days + 1
    da = (a_end - a_start).days + 1
    for c in control_ids:
        cb = sum(daily_series(per, c, b_start, b_end))
        ca = sum(daily_series(per, c, a_start, a_end))
        if cb < min_before or ca <= 0:
            continue
        out.append((c, cb, ca, (ca / da) / (cb / db)))
    return out


def judge(alvo_antes, alvo_depois, rr, lo, hi, rr_outros, lo_outros, controle_mediana, n_controls,
          min_n: int = MIN_N, min_controls: int = MIN_CONTROLS) -> tuple[str, str]:
    """The verdict and its one-line reason. Order matters: the n gate comes first
    because every other reading is noise below it (aso_efficacy: 9 of 16 iterations
    had < 50 installs in the target country and no answer either way)."""
    n_alvo = min(alvo_antes or 0, alvo_depois or 0)
    if n_alvo < min_n or rr is None:
        return "não dá pra saber", f"n pequeno no alvo ({alvo_antes} → {alvo_depois}; piso {min_n} por janela)"
    if hi is not None and hi < 1.0:
        return "piorou", f"IC do alvo inteiro abaixo de 1 [{lo:.2f}, {hi:.2f}]"
    target_up = lo is not None and lo > 1.0
    others_up = rr_outros is not None and lo_outros is not None and lo_outros > 1.0
    if target_up:
        if n_controls < min_controls:
            return "provável — controle insuficiente", (
                f"IC exclui 1 [{lo:.2f}, {hi:.2f}] mas só {n_controls} app(s)-controle na janela (mínimo {min_controls})")
        if controle_mediana is not None and rr > controle_mediana:
            return "ganhou", f"RR {rr:.2f} [{lo:.2f}, {hi:.2f}] acima da mediana do controle {controle_mediana:.2f}"
        return "não mudou", (
            f"IC exclui 1 [{lo:.2f}, {hi:.2f}] mas o controle andou igual ou mais (mediana {controle_mediana:.2f}) — movimento do mercado, não do texto")
    if others_up:
        return "não é do texto", f"alvo RR {rr:.2f} [{lo:.2f}, {hi:.2f}] dentro do ruído; ganho só fora do país-alvo (RR {rr_outros:.2f})"
    return "não mudou", f"IC do alvo inclui 1 [{lo:.2f}, {hi:.2f}]"


def evaluate(per, app_id: str, live_at: date, target_countries: list[str], control_ids: list[str],
             until: date | None = None, window: int = WINDOW_DAYS, ci: str = "poisson",
             min_n: int = MIN_N) -> dict:
    """results.final for one iteration — every number from the Sales cache."""
    b_start, b_end, a_start, a_end = windows_for(live_at, until, window)
    db = (b_end - b_start).days + 1
    da = (a_end - a_start).days + 1
    tc = [c.upper() for c in target_countries]
    sb = daily_series(per, app_id, b_start, b_end, countries=tc)
    sa = daily_series(per, app_id, a_start, a_end, countries=tc)
    ob = daily_series(per, app_id, b_start, b_end, exclude=set(tc))
    oa = daily_series(per, app_id, a_start, a_end, exclude=set(tc))
    alvo_antes, alvo_depois = sum(sb), sum(sa)
    outros_antes, outros_depois = sum(ob), sum(oa)
    if ci == "bootstrap":
        rr, lo, hi = rr_ci_bootstrap(sb, sa)
    else:
        rr, lo, hi = rr_ci_poisson(alvo_antes, db, alvo_depois, da)
    rr_o, lo_o, hi_o = rr_ci_poisson(outros_antes, db, outros_depois, da)
    ctrl = control_ratios(per, [c for c in control_ids if c != app_id], b_start, b_end, a_start, a_end)
    med = statistics.median([x[3] for x in ctrl]) if ctrl else None
    verdict, reason = judge(alvo_antes, alvo_depois, rr, lo, hi, rr_o, lo_o, med, len(ctrl), min_n=min_n)
    r = lambda x: None if x is None else round(x, 3)  # noqa: E731
    return {
        "alvo_antes": alvo_antes, "alvo_depois": alvo_depois,
        "RR": r(rr), "IC_low": r(lo), "IC_high": r(hi),
        "controle_mediana": r(med), "n_alvo": min(alvo_antes, alvo_depois),
        "alvo_paises": tc,
        "outros_antes": outros_antes, "outros_depois": outros_depois,
        "RR_outros": r(rr_o), "IC_outros": [r(lo_o), r(hi_o)],
        "controle_apps": [{"app_id": c, "antes": cb, "depois": ca, "RR": round(x, 3)} for c, cb, ca, x in ctrl],
        "n_controles": len(ctrl),
        "janela": {"antes": [b_start.isoformat(), b_end.isoformat()], "depois": [a_start.isoformat(), a_end.isoformat()],
                   "dias_antes": db, "dias_depois": da, "completa": da >= window},
        "metodo": f"Sales Report 1* apenas; RR depois/antes por dia; IC 95% {ci}; controle = mediana de apps sem release/PPO/texto na janela",
        "veredito": verdict, "motivo": reason,
        "fonte": "pull_analytics.py",
        "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def traffic_floor(per, app_id: str, country: str, until: date, floor: int = TRAFFIC_FLOOR,
                  window: int = WINDOW_DAYS) -> dict:
    start = until - timedelta(days=window - 1)
    n = sum(daily_series(per, app_id, start, until, countries=[country.upper()]))
    return {"country": country.upper(), "installs_30d": n, "floor": floor, "ok": n >= floor,
            "window": [start.isoformat(), until.isoformat()],
            "lever": "keywords" if n >= floor else "ratings/prints/produto (abaixo do piso — iteração de texto não é mensurável)"}


def quarantine_check(versions: list[dict], experiments: list[dict], events: list[date],
                     today: date, days: int | None = None,
                     before_days: int = QUARANTINE_BEFORE, after_days: int = QUARANTINE_AFTER) -> dict:
    """Pure part of the quarantine rule (aso_efficacy regra 3). `events` = store
    event dates of THIS app from disk (releases, PPO start/stop, text live, and
    PLANNED ones). `today` = the intended live day of the text. An event blocks when
    it sits in [today − before_days, today + after_days]: 14 d before / 30 d after,
    because the "after" window that measures the text is 30 d — a PPO started on
    D15 used to fall inside it with a 14 d quarantine (frameworks-2026 §3, F04)."""
    if days is not None:
        before_days = after_days = days
    blockers = []
    for v in versions:
        a = v.get("attributes", {})
        if a.get("appStoreState") in RUNNING_STATES:
            blockers.append(f"versão {a.get('versionString')} em {a.get('appStoreState')}")
    for e in experiments:
        a = e.get("attributes", {})
        # LEARNINGS #39b: `started` comes back null for a running test — read startDate/state
        running = a.get("state") == "APPROVED" and a.get("startDate") and not a.get("endDate")
        if a.get("state") == "APPROVED" or running:
            blockers.append(f"experimento '{a.get('name')}' {a.get('state')}"
                            + (" rodando" if running else " (aprovado — pode iniciar a qualquer hora)"))
    near = sorted(e for e in events if -before_days <= (e - today).days <= after_days)
    for e in near:
        blockers.append(f"evento de loja em {e} ({(e - today).days:+d}d) dentro da quarentena "
                        f"({before_days} d antes / {after_days} d depois do live)")
    return {"ok": not blockers, "blockers": blockers,
            "quarantine": {"before_days": before_days, "after_days": after_days},
            "checked_at": today.isoformat()}


# ─── Phases of a checkpoint (re-index first, verdict later) ─────────────────
def checkpoint_phase(day: int | None) -> str:
    """D7 = re-index only (R4: 9 d to the 1st visibility peak, 14-25 d to the full
    potential — AppTweak/Moburst); D14 = first reading; D28 = final."""
    if day is None:
        return "final"
    if day < REINDEX_UNTIL_DAY:
        return "reindex"
    if day < FINAL_DAY:
        return "first_read"
    return "final"


REINDEX_VERDICT = "re-index em curso"
REINDEX_REASON = ("D{day} é leitura de antes do 1º pico de re-indexação (9 d até o pico, 14-25 d até o "
                  "potencial cheio): sem veredito e sem rollback; 1ª leitura no D14, fechamento no D28")


def apply_phase(res: dict, day: int | None) -> dict:
    """Stamp the phase on a checkpoint result. In the re-index phase the numbers are
    kept (as `veredito_preliminar`) but `veredito` says only that re-index is running."""
    phase = checkpoint_phase(day)
    res["fase"] = phase
    if phase == "reindex":
        res["veredito_preliminar"] = res.get("veredito")
        res["veredito"] = REINDEX_VERDICT
        res["motivo"] = REINDEX_REASON.format(day=day)
        res["rollback_permitido"] = False
    return res


def cadence_checkpoints(live_at: date) -> list[dict]:
    """ISO dates of the checkpoints (never "live_at+7 (estimativa …)", F33)."""
    return [{"day": d, "date": (live_at + timedelta(days=d)).isoformat(), "phase": checkpoint_phase(d)}
            for d in (7, 14, 21, 28)]


# ─── Confounders: algorithm changes (R5) ────────────────────────────────────
def load_algorithm_changes(path: Path | None = None) -> list[dict] | None:
    """`aso/reference/algorithm_changes.json` = [{date_start, date_end, countries[], score,
    source_url, certainty}]. None = could not read (never "no event")."""
    p = Path(path or ALGO_CHANGES)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) else None


def algorithm_confounders(changes: list[dict] | None, start: date, end: date, countries: list[str]) -> dict:
    """Algorithm events overlapping [start, end] in any target country. A hit makes the
    reading "não isolável": the change moves everybody's ranking (27-28/07/2026 US/CA/BR/CN/IN)."""
    if changes is None:
        return {"state": "nao_verificado", "events": [],
                "note": f"registro de mudanças de algoritmo ilegível ({ALGO_CHANGES})"}
    cc = {c.upper() for c in countries}
    hits = []
    for ev in changes:
        try:
            s = date.fromisoformat(str(ev.get("date_start"))[:10])
            e = date.fromisoformat(str(ev.get("date_end") or ev.get("date_start"))[:10])
        except ValueError:
            continue
        evc = {str(c).upper() for c in (ev.get("countries") or [])}
        if e < start or s > end:
            continue
        if evc & cc or evc & {"ALL", "*", "WW"} or not cc:
            hits.append({"date_start": s.isoformat(), "date_end": e.isoformat(),
                         "countries": sorted(evc & cc) or sorted(evc), "certainty": ev.get("certainty"),
                         "source_url": ev.get("source_url")})
    return {"state": "ok", "events": hits, "isolavel": not hits}


# ─── Mode: standard (RR) or small (positions) ───────────────────────────────
def decide_mode(installs_30d: int, floor: int = TRAFFIC_FLOOR) -> dict:
    """>= floor installs 1*/30d in the target → standard (RR with CI). Below it the
    iteration does NOT stop any more (F02): it changes metric to position vs
    untouched terms, and says that the reading is directional."""
    if installs_30d >= floor:
        return {"mode": "standard", "primary_metric": "rr_installs_1star_30d",
                "reading": "RR de instalação 1* com IC 95% contra ≥ 3 apps-controle",
                "fields_allowed": ["name", "subtitle", "keywords"]}
    fields = ["name*", "subtitle*", "keywords"]
    return {"mode": "small", "primary_metric": "positions",
            "reading": ("leitura DIRECIONAL — posição nos targets.positions contra termos intocados do mesmo "
                        "app/store; não é instalação (o RR sai impresso com n como secundário)"),
            "fields_allowed": fields,
            "fields_note": "name*/subtitle* só com termo apple-official"}


# ─── Ratings per store (C14, R13, F03) ──────────────────────────────────────
def parse_lookup(payload: dict | None, app_id: str) -> dict:
    """iTunes lookup → {state, count, avg}. 3 states: ok / not_found (app not sold in
    that storefront) / unreadable (I/O) — unreadable never passes a gate (#80b)."""
    if payload is None:
        return {"state": "unreadable", "count": None, "avg": None}
    results = [r for r in payload.get("results") or [] if str(r.get("trackId")) == str(app_id)]
    if not results:
        return {"state": "not_found", "count": None, "avg": None}
    r = results[0]
    count = int(r.get("userRatingCount") or 0)
    avg = r.get("averageUserRating")
    return {"state": "ok", "count": count, "avg": round(float(avg), 2) if avg is not None and count else None}


def fetch_lookup(app_id: str, country: str, timeout: int = 20) -> dict | None:
    import urllib.request
    url = f"https://itunes.apple.com/lookup?id={app_id}&country={country.lower()}"
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if attempt == 1:
                print(f"  ! lookup {country}: {e}", file=sys.stderr)
            time.sleep(1.5)
    return None


# ─── Positions (small mode, F33) ────────────────────────────────────────────
def ctr_for_rank(rank: int | None) -> float:
    if rank is None or rank >= RANK_ABSENT:
        return 0.0
    if rank in CTR_BY_RANK:
        return CTR_BY_RANK[rank]
    return CTR_4_TO_10 if rank <= 10 else 0.0


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def tokens_of(text: str) -> set[str]:
    """Tokens of a field or a term (comma/space/punctuation separated, accent-folded)."""
    import re
    return {t for t in re.split(r"[\s,;:&/|+()\[\]\"'!?.·\-–—]+", _norm(text)) if t}


def load_snapshot(path: Path, app_id: str | None = None) -> tuple[str | None, dict[str, int]]:
    """Astro `get_app_keywords` payload (as written by `astro_mcp.py pull`) or a plain
    {term: rank} map → (store, {term_norm: rank}). A payload whose appId is not this
    app is REFUSED (the MCP returned another tracked app's set twice — exit 4 upstream)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    store = None
    ranks: dict[str, int] = {}
    if isinstance(data, dict) and "keywords" in data:
        pid = data.get("appId") or data.get("app_id")
        if app_id and pid and str(pid) != str(app_id):
            raise ValueError(f"{path}: payload do app {pid}, não do {app_id}")
        for k in data["keywords"]:
            term = k.get("keyword") or k.get("term")
            if not term:
                continue
            store = store or k.get("store")
            r = k.get("currentRanking", k.get("rank", k.get("ranking")))
            ranks[_norm(term)] = int(r) if isinstance(r, (int, float)) and r and r > 0 else RANK_ABSENT
        store = store or data.get("store")
    elif isinstance(data, dict):
        store = data.pop("_store", None)
        for t, r in data.items():
            ranks[_norm(t)] = int(r) if isinstance(r, (int, float)) and r and r > 0 else RANK_ABSENT
    if store is None:
        stem = Path(path).stem  # astro_de.json / 2026-10-20_astro_de.json
        store = stem.rsplit("_", 1)[-1] if "_" in stem else None
    return (store.lower() if store else None), {t: min(r, RANK_ABSENT) for t, r in ranks.items()}


def changed_tokens(before: dict[str, str], after: dict[str, str]) -> set[str]:
    """Tokens added OR removed across all locales (name + subtitle + keywords).
    Union over every locale on purpose: a control term must not share a single token
    with anything the iteration touched, in any locale that could index its store."""
    out: set[str] = set()
    for loc in set(before) | set(after):
        out |= tokens_of(before.get(loc, "")) ^ tokens_of(after.get(loc, ""))
    return out


def read_fields_dir(d: Path) -> dict[str, str]:
    """<dir>/<locale>/{name,subtitle,keywords}.txt → {locale: 'name subtitle keywords'}.
    Dirs that are not locales (pt-BR__variant) are skipped."""
    out = {}
    if not d or not Path(d).is_dir():
        return out
    for loc in sorted(p for p in Path(d).iterdir() if p.is_dir() and "__" not in p.name):
        parts = [(loc / f).read_text(encoding="utf-8") for f in ("name.txt", "subtitle.txt", "keywords.txt")
                 if (loc / f).exists()]
        out[loc.name] = " ".join(parts)
    return out


def read_asc_snapshot(path: Path) -> dict[str, str]:
    """research/asc_pre_deploy_snapshot_*.json ({version_locs, info_locs}) → {locale: fields}."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for loc, v in (d.get("info_locs") or {}).items():
        out[loc] = " ".join(str(v.get(k) or "") for k in ("name", "subtitle"))
    for loc, v in (d.get("version_locs") or {}).items():
        out[loc] = (out.get(loc, "") + " " + str(v.get("keywords") or "")).strip()
    return out


def visibility(rows: list[dict], key: str) -> float:
    """Σ pop_official × CTR(rank) over rows whose volume is apple-official."""
    return round(sum((r.get("pop_official") or 0) * ctr_for_rank(r.get(key)) for r in rows
                     if r.get("volume_source") == "apple-official" and r.get("pop_official")), 3)


def _median(xs):
    return statistics.median(xs) if xs else None


def judge_positions(target_deltas: list[float], control_deltas: list[float], hits: int,
                    threshold: int = POSITION_DELTA, min_controls: int = MIN_CONTROL_TERMS) -> tuple[str, str, float | None]:
    """Small-mode verdict. Δ = baseline_rank − current_rank (positive = climbed)."""
    if not target_deltas:
        return "não dá pra saber", "nenhum alvo com rank no D0 e no checkpoint", None
    if len(control_deltas) < min_controls:
        return "controle insuficiente", (f"só {len(control_deltas)} termo(s) intocado(s) rastreado(s) no mesmo "
                                         f"app/store (mínimo {min_controls})"), None
    diff = _median(target_deltas) - _median(control_deltas)
    if diff >= threshold and hits >= 1:
        return "ganhou-posição", f"mediana Δ alvo − mediana Δ intocados = {diff:+.1f} (≥ {threshold}) e {hits} alvo(s) no target_rank", diff
    if diff <= -threshold:
        return "perdeu-posição", f"mediana Δ alvo − mediana Δ intocados = {diff:+.1f} (≤ −{threshold})", diff
    why = f"diferença {diff:+.1f} entre ±{threshold}" if abs(diff) < threshold else f"diferença {diff:+.1f} mas nenhum alvo no target_rank"
    return "não mudou", why, diff


def evaluate_positions(targets: list[dict], baseline: dict[str, dict[str, int]], current: dict[str, dict[str, int]],
                       touched: set[str], day: int | None, pops: dict[str, dict[str, float]] | None = None,
                       threshold: int = POSITION_DELTA) -> dict:
    """Small-mode reading for one checkpoint.

    targets  = meta.targets.positions [{term, store, baseline_rank, target_rank, volume_source}]
    baseline = {store: {term: rank}} at D0 (every tracked term — the control pool)
    current  = {store: {term: rank}} at the checkpoint
    touched  = tokens the iteration added/removed (a control shares none of them)
    """
    pops = pops or {}
    t_rows, c_rows, warnings = [], [], []
    target_keys = {(str(t.get("store", "")).lower(), _norm(t.get("term", ""))) for t in targets}
    for t in targets:
        st, term = str(t.get("store", "")).lower(), _norm(t.get("term", ""))
        b = t.get("baseline_rank")
        b = RANK_ABSENT if b is None else min(int(b), RANK_ABSENT)
        if st not in current:
            warnings.append(f"sem snapshot atual do store {st} — alvo '{term}' não lido")
            continue
        c = current[st].get(term, RANK_ABSENT)
        tr = t.get("target_rank")
        t_rows.append({"term": t.get("term"), "store": st, "baseline_rank": b, "current_rank": c,
                       "delta": b - c, "target_rank": tr, "hit": tr is not None and c <= int(tr),
                       "volume_source": t.get("volume_source"),
                       "pop_official": (pops.get(st) or {}).get(term) if t.get("volume_source") == "apple-official" else None})
    stores = sorted({r["store"] for r in t_rows})
    for st in stores:
        n_t = sum(1 for r in t_rows if r["store"] == st)
        if n_t < MIN_TARGET_TERMS:
            warnings.append(f"store {st}: {n_t} alvo(s) < {MIN_TARGET_TERMS} (régua do modo small)")
        for term, b in sorted((baseline.get(st) or {}).items()):
            if (st, term) in target_keys or tokens_of(term) & touched:
                continue
            c = (current.get(st) or {}).get(term, RANK_ABSENT)
            if b >= RANK_ABSENT and c >= RANK_ABSENT:
                continue  # never ranked on either side: carries no signal
            c_rows.append({"term": term, "store": st, "baseline_rank": b, "current_rank": c, "delta": b - c})
    by_store = {}
    for st in stores:
        td = [r["delta"] for r in t_rows if r["store"] == st]
        cd = [r["delta"] for r in c_rows if r["store"] == st]
        hits = sum(1 for r in t_rows if r["store"] == st and r["hit"])
        v, why, diff = judge_positions(td, cd, hits, threshold)
        by_store[st] = {"n_targets": len(td), "n_controls": len(cd), "median_delta_targets": _median(td),
                        "median_delta_controls": _median(cd), "diff": diff, "hits": hits,
                        "veredito": v, "motivo": why}
    td = [r["delta"] for r in t_rows]
    cd = [r["delta"] for r in c_rows]
    hits = sum(1 for r in t_rows if r["hit"])
    verdict, reason, diff = judge_positions(td, cd, hits, threshold)
    res = {
        "mode": "small", "day": day,
        "targets": t_rows, "controls": c_rows, "by_store": by_store,
        "median_delta_targets": _median(td), "median_delta_controls": _median(cd), "diff": diff,
        "hits": hits, "threshold": threshold, "rank_absent": RANK_ABSENT,
        "touched_tokens": sorted(touched),
        "visibility": {"before": visibility(t_rows, "baseline_rank"), "after": visibility(t_rows, "current_rank"),
                       "terms_counted": sum(1 for r in t_rows if r["volume_source"] == "apple-official" and r["pop_official"]),
                       "ctr": {"1": 0.28, "2": 0.06, "3": 0.03, "4-10": CTR_4_TO_10, ">10": 0.0},
                       "note": "só termos apple-official (pop 1-100 da Apple × CTR da posição); termo abaixo do corte não entra"},
        "veredito": verdict, "motivo": reason,
        "leitura": "direcional — posição não é instalação; o RR de instalação vai junto como secundário, com n",
        "warnings": warnings,
        "fonte": "pull_analytics.py positions",
        "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return apply_phase(res, day)


def load_popularity(research_dir: Path) -> dict[str, dict[str, float]]:
    """research/apple_popularity_<locale>_<date>.json → {store: {term: pop 1-100}} for
    `apple-official` terms only (latest file per locale wins)."""
    out: dict[str, dict[str, float]] = {}
    for p in sorted(Path(research_dir).glob("apple_popularity_*_*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        st = str(d.get("storefront") or d.get("country") or "").lower()
        for k in d.get("keywords") or []:
            if k.get("volume_source") != "apple-official":
                continue
            pop = (k.get("insights") or {}).get("pop_1to100", k.get("pop_1to100"))
            if pop is not None:
                out.setdefault(st, {})[_norm(k.get("keyword", ""))] = float(pop)
    return out


# ─── Baselines: one number of record (F13) ──────────────────────────────────
BASELINE_TOLERANCE = 0.10


def compare_baselines(record: int, other: int | None, tolerance: float = BASELINE_TOLERANCE) -> dict:
    """The number of record is the one of the series `final` reads (Sales 1*, this
    script). A second method that diverges by more than 10% = FAIL: one of the two
    is counting wrong (kill_or_scale said 187, the series said 256 — LEARNINGS #100)."""
    if other is None:
        return {"state": "nao_verificado", "record": record, "other": None, "divergence": None,
                "ok": False, "note": "2º método ilegível — não vira 'concordam'"}
    div = abs(record - other) / record if record else (0.0 if other == 0 else 1.0)
    return {"state": "ok", "record": record, "other": other, "divergence": round(div, 4),
            "tolerance": tolerance, "ok": div <= tolerance}


# ─── CVR per territory (C16) ────────────────────────────────────────────────
def cvr_by_territory(r15_rows: list[dict], per, app_id: str, start: date, end: date,
                     source: str | None = None, min_n: int = MIN_N) -> dict:
    """Unique impressions (r15, Discovery and Engagement) vs first-time installs 1*
    (Sales Report) per territory in [start, end]. Every rate carries its n; n < 30
    installs = "não dá pra saber". The r15 Detailed report drops any combination
    with < 5 events, so impressions are a floor and the CVR an upper bound.
    `source` filters the IMPRESSIONS only (the Sales Report has no source): with a
    source the rate is "installs of every origin per search impression" — say so."""
    imp: dict = defaultdict(int)
    pv: dict = defaultdict(int)
    for r in r15_rows:
        d = (r.get("Date") or "")[:10]
        if not d or not (start.isoformat() <= d <= end.isoformat()):
            continue
        if source and (r.get("Source Type") or "").strip().lower() != source.lower():
            continue
        t = (r.get("Territory") or "??").strip().upper()
        try:
            n = int(float(r.get("Unique Counts") or r.get("Counts") or 0))
        except ValueError:
            n = 0
        ev = (r.get("Event") or "").strip().lower()
        if ev == "impression":
            imp[t] += n
        elif ev == "page view":
            pv[t] += n
    inst = installs_by_country(per, app_id, start, end)
    out = {}
    for t in sorted(set(imp) | set(inst), key=lambda x: -(inst.get(x, 0))):
        i, n = imp.get(t, 0), inst.get(t, 0)
        out[t] = {"impressions_unique": i, "page_views_unique": pv.get(t, 0), "installs_1star": n,
                  "cvr": round(n / i, 4) if i else None,
                  "leitura": "não dá pra saber" if n < min_n else "ok"}
    return {"window": [start.isoformat(), end.isoformat()], "source": source or "todas as origens",
            "by_territory": out,
            "method": ("impressões únicas do r15 (Discovery and Engagement, piso de privacidade de 5 → impressão é "
                       "piso, CVR é teto) ÷ instalações 1* do Sales Report (todas as origens) — n = instalações"),
            "fonte": "pull_analytics.py cvr"}


# ─── meta.json helpers ──────────────────────────────────────────────────────
FINAL_KEYS = ("alvo_antes", "alvo_depois", "RR", "IC_low", "IC_high", "controle_mediana", "n_alvo")


def read_meta(iter_dir: Path) -> dict:
    return json.loads((iter_dir / "meta.json").read_text(encoding="utf-8"))


def write_meta(iter_dir: Path, meta: dict):
    (iter_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def gate(meta: dict, iter_dir: Path) -> list[str]:
    """Offline consistency of status vs evidence. Empty list = consistent."""
    problems = []
    status = meta.get("status")
    if status == "live" or meta.get("live_at"):
        if not (iter_dir / "metrics" / "d00_baseline.json").exists():
            problems.append("status live / live_at sem metrics/d00_baseline.json (regra 1)")
        if not meta.get("live_at"):
            problems.append("status live sem live_at (D0 = dia READY_FOR_SALE, regra 1)")
    if meta.get("deployed") or status in ("deployed", "live", "closed"):
        state = (meta.get("carrier_version") or {}).get("state")
        if not meta.get("live_at") and state != "READY_FOR_SALE":
            problems.append("deployed sem versão portadora READY_FOR_SALE nem live_at — PATCH aplicado é `staged`, não `deployed` (regra 5)")
    if status == "closed":
        final = (meta.get("results") or {}).get("final") or {}
        missing = [k for k in FINAL_KEYS if k not in final]
        if missing:
            problems.append(f"status closed sem results.final completo — faltam {missing} (regra 5)")
        if final and final.get("fonte") != "pull_analytics.py":
            problems.append("results.final não veio do pull_analytics.py — número à mão não fecha iteração (regra 5)")
    # quarantine_override is no longer checked: since 21/10/2026 the quarantine is
    # informational (João: "mudança recente não importa, mas tem que ver se não perde
    # nada"), so there is nothing to override and nothing to log.
    return problems


def target_countries_of(meta: dict) -> list[str]:
    """Storefronts whose field changed. Explicit `target_countries` wins; else
    derived from the locales (pt-BR→BR, en-US→US, es-MX→MX/AR/UY/CO/CL/PE, ...)."""
    if meta.get("target_countries"):
        return [c.upper() for c in meta["target_countries"]]
    loc_map = {
        "pt-BR": ["BR"], "pt-PT": ["PT"], "en-US": ["US"], "en-GB": ["GB"], "en-AU": ["AU"], "en-CA": ["CA"],
        "es-ES": ["ES"], "es-MX": ["MX", "AR", "UY", "CO", "CL", "PE"], "de-DE": ["DE"], "fr-FR": ["FR"],
        "it": ["IT"], "ja": ["JP"], "ko": ["KR"], "ru": ["RU"], "tr": ["TR"], "nl-NL": ["NL"],
    }
    # meta v2 usa `locales_all`; meta legado usa `locales` (lista) ou `locale` — às vezes com
    # anotação ("de-DE (primary target)"). Sem isso o `final` de iteração antiga sai com
    # "país-alvo desconhecido" (achado pelo smoke da reforma, 01/10/2026).
    raw = meta.get("locales_all") or (meta.get("locales") if isinstance(meta.get("locales"), list) else None) \
        or ([meta.get("locale")] if meta.get("locale") else [])
    locales = [str(l).split()[0] for l in raw if l]
    out: list[str] = []
    for loc in locales:
        for c in loc_map.get(loc, []):
            if c not in out:
                out.append(c)
    return out


def auto_controls(app_id: str, b_start: date, a_end: date) -> tuple[list[str], str]:
    """Apps with no store event in the window, from scan.py (disk only). Strict
    first (no release / PPO / text); when fewer than MIN_CONTROLS qualify, the
    RELAXED group of the audit (PPO ignored) — labelled as such in the result."""
    sys.path.insert(0, str(LAB / "orchestrator"))
    try:
        import scan  # type: ignore
    except Exception as e:  # noqa: BLE001
        print(f"  ! scan.py indisponível ({e}) — passe --controls <ids>", file=sys.stderr)
        return [], "indisponível"
    strict = [c for c in scan.control_candidates(b_start, a_end, exclude=app_id) if c != app_id]
    if len(strict) >= MIN_CONTROLS:
        return strict, "estrito (sem release, PPO nem texto na janela)"
    relaxed = [c for c in scan.control_candidates(b_start, a_end, exclude=app_id, relaxed=True) if c != app_id]
    return relaxed, f"relaxado (sem release nem texto; PPO ignorado) — só {len(strict)} app(s) no estrito"


# ─── App Analytics (r15) ────────────────────────────────────────────────────
def ensure_analytics_request(sess, app_id: str) -> dict | None:
    """The ONGOING request must exist BEFORE the iteration: Apple only backfills
    ~1 week, so an r15 history starts the day the request is created (the lab had
    nothing before 17/08/2026 for that reason). `/refresh-lab-data` (pull_data.py
    `_report_instances`) auto-provisions it too."""
    d = api_get(sess, f"/v1/apps/{app_id}/analyticsReportRequests", limit=50)
    existing = (d or {}).get("data", [])
    ongoing = [x for x in existing if x.get("attributes", {}).get("accessType") == "ONGOING"]
    if ongoing:
        return ongoing[0]
    body = {"data": {"type": "analyticsReportRequests", "attributes": {"accessType": "ONGOING"},
                     "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}}
    sess.headers["Authorization"] = f"Bearer {jwt_token()}"
    r = sess.post(f"{API_BASE}/v1/analyticsReportRequests", json=body)
    if r.status_code == 201:
        print("  + created ONGOING analytics report request (data in 24-48h; history starts TODAY)")
        return r.json().get("data")
    print(f"  ! analytics request create failed: HTTP {r.status_code}: {r.text[:200]}", file=sys.stderr)
    return None


def fetch_r15_weekly(sess, app_id: str, weeks: int = 6) -> list[dict] | None:
    """Last `weeks` WEEKLY instances of r15 (Discovery and Engagement Detailed):
    impressions / page views per territory. None = no ONGOING request."""
    req = ensure_analytics_request(sess, app_id)
    if not req:
        return None
    d = api_get(sess, f"/v1/analyticsReports/r15-{req['id']}/instances", limit=200, **{"filter[granularity]": "WEEKLY"})
    insts = sorted((d or {}).get("data", []), key=lambda x: x["attributes"]["processingDate"])[-weeks:]
    out = []
    for inst in insts:
        segs = (api_get(sess, f"/v1/analyticsReportInstances/{inst['id']}/segments") or {}).get("data", [])
        rows = []
        for s in segs:
            raw = sess.get(s["attributes"]["url"], timeout=120, headers={"Authorization": ""}).content
            try:
                text = gzip.GzipFile(fileobj=io.BytesIO(raw)).read().decode("utf-8")
            except OSError:
                text = raw.decode("utf-8", "ignore")
            rows.extend(csv.DictReader(io.StringIO(text), delimiter="\t"))
        out.append({"processing_date": inst["attributes"]["processingDate"], **summarize_r15(rows)})
    return out


def summarize_r15(rows: list[dict]) -> dict:
    imp: dict = defaultdict(int)
    pv: dict = defaultdict(int)
    dates = set()
    for r in rows:
        ev = (r.get("Event") or "").strip().lower()
        t = (r.get("Territory") or "??").strip()
        try:
            n = int(float(r.get("Counts") or 0))
        except ValueError:
            n = 0
        dates.add(r.get("Date"))
        if ev == "impression":
            imp[t] += n
        elif ev == "page view":
            pv[t] += n
    return {"week_start": min(dates) if dates else None,
            "impressions_by_territory": dict(sorted(imp.items(), key=lambda x: -x[1])),
            "page_views_by_territory": dict(sorted(pv.items(), key=lambda x: -x[1])),
            "impressions": sum(imp.values()), "page_views": sum(pv.values())}


def build_d0_baseline(per, app_id: str, live_at: date, iter_dir: Path, r15: list[dict] | None,
                      analytics_request_id: str | None) -> dict:
    b_start, b_end, _, _ = windows_for(live_at)
    by_c = installs_by_country(per, app_id, b_start, b_end)
    astro = sorted(p.name for p in (iter_dir / "research").glob("astro_*")) if (iter_dir / "research").exists() else []
    return {
        "live_at": live_at.isoformat(), "captured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": {"start": b_start.isoformat(), "end": b_end.isoformat(), "days": WINDOW_DAYS},
        "installs_total": sum(by_c.values()), "installs_per_day": round(sum(by_c.values()) / WINDOW_DAYS, 2),
        "installs_by_country": by_c, "product_types": "1* only (LEARNINGS #53)",
        "r15_weeks": r15, "r15_note": None if r15 else "sem request ONGOING de App Analytics — criado agora; impressões só existem daqui em diante",
        "analytics_request_id": analytics_request_id,
        "astro_snapshot": astro, "astro_note": None if astro else "sem research/astro_*.json — rankings 'antes' não existem",
        "fonte": "pull_analytics.py d0",
    }


# ─── Subcommands ────────────────────────────────────────────────────────────
def _iter_dir(args) -> Path:
    p = Path(args.iter).expanduser().resolve()
    if not (p / "meta.json").exists():
        raise SystemExit(f"{p} não tem meta.json")
    return p


def _live_at(args, meta) -> date:
    s = getattr(args, "live_at", None) or meta.get("live_at")
    if not s:
        raise SystemExit("live_at ausente — D0 é o dia READY_FOR_SALE da versão portadora (regra 1); passe --live-at")
    return date.fromisoformat(str(s)[:10])


def _load(args, app_id: str, start: date, end: date):
    if not args.offline:
        sess = session()
        n = ensure_sales_cache(sess, start, min(end, TODAY - timedelta(days=1)))
        print(f"  sales cache: {n} request(s) novos")
    per, days = load_sales_cache(args.cache)
    if app_id not in per:
        print(f"  ! nenhuma linha 1* do app {app_id} no cache {args.cache} ({len(days)} dias)", file=sys.stderr)
    return per, days


def cmd_d0(args):
    iter_dir = _iter_dir(args)
    meta = read_meta(iter_dir)
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    live_at = _live_at(args, meta)
    b_start, b_end, _, _ = windows_for(live_at)
    per, _ = _load(args, app_id, b_start, b_end)
    r15, req_id = None, None
    if not args.offline:
        sess = session()
        req = ensure_analytics_request(sess, app_id)
        req_id = req["id"] if req else None
        r15 = fetch_r15_weekly(sess, app_id) if req else None
    base = build_d0_baseline(per, app_id, live_at, iter_dir, r15, req_id)
    out = iter_dir / "metrics" / "d00_baseline.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  → {out}\n  {base['installs_total']} instalações 1* em 30d ({base['installs_per_day']}/d); "
          f"top: {dict(list(base['installs_by_country'].items())[:5])}")
    if args.write_meta:
        meta["live_at"] = live_at.isoformat()
        meta.setdefault("metrics", {})["d00_baseline"] = "metrics/d00_baseline.json"
        cad = meta.get("cadence") if isinstance(meta.get("cadence"), dict) else {}
        old_cps = {c.get("day"): c for c in cad.get("checkpoints", []) if isinstance(c, dict)}
        cad["checkpoints"] = [{**old_cps.get(c["day"], {}), **c} for c in cadence_checkpoints(live_at)]
        meta["cadence"] = cad
        meta.setdefault("quarantine", {"before_days": QUARANTINE_BEFORE, "after_days": QUARANTINE_AFTER})
        write_meta(iter_dir, meta)
        print("  meta.json: live_at + metrics.d00_baseline + cadence.checkpoints (datas ISO) gravados")
    return 0


def _evaluate_cmd(args, write_key: str | None):
    iter_dir = _iter_dir(args)
    meta = read_meta(iter_dir)
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    live_at = _live_at(args, meta)
    tc = [c.strip() for c in args.countries.split(",")] if args.countries else target_countries_of(meta)
    if not tc:
        raise SystemExit("país-alvo desconhecido — passe --countries BR,US ou meta.json.target_countries")
    until = date.fromisoformat(args.until) if args.until else TODAY - timedelta(days=1)
    if getattr(args, "day", None):
        until = min(until, live_at + timedelta(days=args.day - 1))
    b_start, _, _, a_end = windows_for(live_at, until)
    per, days = _load(args, app_id, b_start, a_end)
    if days:
        until = min(until, date.fromisoformat(days[-1]))
    if args.controls == "auto":
        controls, ctrl_kind = auto_controls(app_id, b_start, a_end)
    else:
        controls = [c.strip() for c in (args.controls or "").split(",") if c.strip()]
        ctrl_kind = "explícito (--controls)"
    res = evaluate(per, app_id, live_at, tc, controls, until=until, ci=args.ci)
    res["controle_tipo"] = ctrl_kind
    res["mode"] = meta.get("mode") or "standard"
    b0, _, _, a1 = windows_for(live_at, until)
    conf = algorithm_confounders(load_algorithm_changes(), b0, a1, tc)
    res["confounders"] = {"algorithm_changes": conf}
    if conf.get("events"):
        res["isolavel"] = False
        res["motivo"] += (" · NÃO ISOLÁVEL: mudança de algoritmo na janela ("
                          + ", ".join(f"{e['date_start']} {'/'.join(e['countries'])}" for e in conf["events"]) + ")")
    if getattr(args, "day", None):
        res["checkpoint_day"] = args.day
        apply_phase(res, args.day)
    if res["mode"] == "small" and write_key == "final":
        pos = latest_positions(iter_dir, FINAL_DAY)
        if pos is None:
            raise SystemExit("modo small: o final é por posição — rode `positions --iter <dir> --day 28 "
                             "--snapshot <astro_<store>.json>` antes do `final` (nada de fechar à mão)")
        res["veredito_instalacao"], res["motivo_instalacao"] = res["veredito"], res["motivo"]
        res["veredito"], res["motivo"] = pos["veredito"], pos["motivo"]
        res["primary_metric"] = "positions"
        res["positions"] = {k: pos.get(k) for k in ("day", "median_delta_targets", "median_delta_controls",
                                                    "diff", "hits", "visibility", "by_store")}
        res["leitura"] = pos.get("leitura")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"\nVEREDITO: {res['veredito']} — {res['motivo']}")
    if write_key:
        meta.setdefault("results", {})
        if write_key == "final":
            meta["results"]["final"] = res
        else:
            cps = meta["results"].setdefault("checkpoints", [])
            cps.append({"day": args.day, "date": TODAY.isoformat(), "series": res})
        write_meta(iter_dir, meta)
        out = iter_dir / "metrics" / (f"final.json" if write_key == "final" else f"{TODAY.isoformat()}_d{args.day:02d}.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  → {out} + meta.json.results.{write_key}")
    return 0


def cmd_checkpoint(args):
    return _evaluate_cmd(args, "checkpoints" if args.write_meta else None)


def cmd_final(args):
    return _evaluate_cmd(args, "final" if args.write_meta else None)


def cmd_floor(args):
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    until = date.fromisoformat(args.until) if args.until else TODAY - timedelta(days=1)
    per, days = _load(args, app_id, until - timedelta(days=WINDOW_DAYS - 1), until)
    if days:
        until = min(until, date.fromisoformat(days[-1]))
    res = traffic_floor(per, app_id, args.country, until, floor=args.floor)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"\n{'PISO OK' if res['ok'] else 'ABAIXO DO PISO'}: {res['installs_30d']} instalações 1*/30d em {res['country']} "
          f"(piso {res['floor']}) → alavanca = {res['lever']}")
    return 0 if res["ok"] else 2


def cmd_quarantine(args):
    iter_dir = _iter_dir(args)
    meta = read_meta(iter_dir)
    app_id = args.app_id or resolve_app_id(session())
    sess = session()
    versions = app_versions(sess, app_id)
    experiments = app_experiments(sess, app_id)
    events: list[date] = []
    sys.path.insert(0, str(LAB / "orchestrator"))
    try:
        import scan  # type: ignore
        dirname = scan.STORE_ID_TO_DIRNAME.get(app_id)
        ev = scan.store_events().get(dirname, {}) if dirname else {}
        events = sorted({d for lst in ev.values() for d in lst})
    except Exception as e:  # noqa: BLE001
        print(f"  ! scan.py indisponível ({e}) — quarentena só com o estado da ASC", file=sys.stderr)
    q = meta.get("quarantine") if isinstance(meta.get("quarantine"), dict) else {}
    ref = date.fromisoformat(args.live_at) if getattr(args, "live_at", None) else TODAY
    res = quarantine_check(versions, experiments, events, ref,
                           before_days=int(q.get("before_days", QUARANTINE_BEFORE)),
                           after_days=int(q.get("after_days", QUARANTINE_AFTER)))
    res["informational"] = bool(getattr(args, "informational", False))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res["ok"]:
        print("\nQUARENTENA LIVRE — nenhum evento na janela")
        return 0
    if res["informational"]:
        print("\nQUARENTENA (informativa — não bloqueia o deploy; vai pra nota de medição):\n  "
              + "\n  ".join(res["blockers"]))
        return 0
    print("\nQUARENTENA (leitura estrita) — eventos na janela:\n  " + "\n  ".join(res["blockers"]))
    return 3


def cmd_gate(args):
    iter_dir = _iter_dir(args)
    problems = gate(read_meta(iter_dir), iter_dir)
    if problems:
        print("GATE REPROVADO:\n  " + "\n  ".join(problems))
        return 4
    print("GATE OK — status coerente com as evidências em disco")
    return 0


def _countries(args) -> list[str]:
    raw = getattr(args, "countries", None) or getattr(args, "country", None) or ""
    return [c.strip().upper() for c in raw.split(",") if c.strip()]


def cmd_mode(args):
    """standard (>= floor installs 1*/30d in the target countries) or small (< floor).
    Exit 0 in both: below the floor the iteration changes metric, it does not stop (F02)."""
    tc = _countries(args)
    if not tc:
        raise SystemExit("passe --country DE (ou --countries DE,AT)")
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    until = date.fromisoformat(args.until) if args.until else TODAY - timedelta(days=1)
    per, days = _load(args, app_id, until - timedelta(days=WINDOW_DAYS - 1), until)
    if days:
        until = min(until, date.fromisoformat(days[-1]))
    floors = [traffic_floor(per, app_id, c, until, floor=args.floor) for c in tc]
    total = sum(f["installs_30d"] for f in floors)
    res = {"countries": tc, "installs_30d": total, "by_country": {f["country"]: f["installs_30d"] for f in floors},
           "floor": args.floor, "window": floors[0]["window"], **decide_mode(total, args.floor)}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"{res['mode']}  ({total} instalações 1*/30d em {','.join(tc)}; piso {args.floor})"
)
        print(f"  métrica primária: {res['primary_metric']} — {res['reading']}")
        print(f"  campos: {', '.join(res['fields_allowed'])}" + (f" ({res.get('fields_note')})" if res.get("fields_note") else ""))
    if args.write_meta:
        iter_dir = _iter_dir(args)
        meta = read_meta(iter_dir)
        meta["mode"] = res["mode"]
        meta["mode_basis"] = {k: res[k] for k in ("countries", "installs_30d", "by_country", "floor", "window",
                                                  "primary_metric", "reading", "fields_allowed")}
        meta["mode_basis"]["decided_at"] = TODAY.isoformat()
        write_meta(iter_dir, meta)
        print(f"  meta.json: mode={res['mode']} + mode_basis gravados")
    return 0


def cmd_ratings(args):
    """iTunes lookup per storefront → research/ratings_by_store.json ({<cc>: {state, count, avg}}).
    Plain data (counts and average per store): it never gates anything."""
    app_id = args.app_id or resolve_app_id(None)
    out = {}
    for c in [x.strip().lower() for x in args.countries.split(",") if x.strip()]:
        entry = parse_lookup(fetch_lookup(app_id, c), app_id)
        out[c] = {**entry,
                  "pulled_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for c, e in out.items():
            print(f"  {c}: {e['state']:<10} count={e['count']} avg={e['avg']}")
        if args.out:
            print(f"  → {args.out}")
    return 0


def latest_positions(iter_dir: Path, min_day: int = 0) -> dict | None:
    files = sorted((iter_dir / "metrics").glob("*_d*_positions.json")) if (iter_dir / "metrics").exists() else []
    best = None
    for p in files:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (d.get("day") or 0) >= min_day and (best is None or (d.get("day") or 0) >= (best.get("day") or 0)):
            best = d
    return best


def _snapshot_map(paths: list[str], app_id: str | None) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for p in paths:
        st, ranks = load_snapshot(Path(p), app_id)
        if not st:
            raise SystemExit(f"{p}: store desconhecido (nem no payload nem no nome astro_<store>.json)")
        out.setdefault(st, {}).update(ranks)
    return out


def cmd_positions(args):
    """Small-mode measurement (F33): Δ rank of meta.targets.positions vs Δ rank of the
    untouched terms of the same app/store, + visibility. Positions come from FILES
    (astro_mcp.py pull output, written by whoever ran the Astro) — this script never
    talks to the Astro itself."""
    iter_dir = _iter_dir(args)
    meta = read_meta(iter_dir)
    targets = ((meta.get("targets") or {}).get("positions")) or []
    if not targets:
        raise SystemExit("meta.targets.positions vazio — o modo small precisa de ≥ 3 termos-alvo por store com rank no D0")
    app_id = args.app_id or (None if str(APP_ID).startswith("__") else APP_ID)
    if args.pull_astro:
        snaps = []
        for st in sorted({str(t.get("store", "")).lower() for t in targets}):
            out = iter_dir / "metrics" / f"{TODAY.isoformat()}_astro_{st}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            import subprocess
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("astro_mcp.py")), "pull", str(app_id), st],
                               capture_output=True, text=True, timeout=300)
            if r.returncode != 0:
                print(f"  ! astro_mcp.py pull {st} falhou (exit {r.returncode}) — positions não verificado", file=sys.stderr)
                return 3
            out.write_text(r.stdout, encoding="utf-8")
            snaps.append(str(out))
        args.snapshot = snaps
    if not args.snapshot:
        raise SystemExit("passe --snapshot <astro_<store>.json> (saída do astro_mcp.py pull no dia do checkpoint)")
    try:
        current = _snapshot_map(args.snapshot, app_id)
        base_files = args.baseline_snapshot or []
        if not base_files:
            d0 = iter_dir / "metrics" / "d00_baseline.json"
            listed = (json.loads(d0.read_text(encoding="utf-8")).get("astro_snapshot") if d0.exists() else None) or []
            base_files = [str(iter_dir / "research" / f) for f in listed if (iter_dir / "research" / f).exists()]
        baseline = _snapshot_map(base_files, app_id) if base_files else {}
    except ValueError as e:
        print(f"PAYLOAD RECUSADO: {e}", file=sys.stderr)
        return 4
    if not baseline:
        print("  ! sem snapshot do D0 — controles não existem (termos intocados precisam de rank 'antes')", file=sys.stderr)
    explicit = (meta.get("targets") or {}).get("changed_tokens")
    if explicit:
        touched = {t for x in explicit for t in tokens_of(x)}
    else:
        before = read_asc_snapshot(Path(args.before)) if args.before and Path(args.before).is_file() else \
            read_fields_dir(Path(args.before)) if args.before else {}
        if not before:
            snap = sorted((iter_dir / "research").glob("asc_pre_deploy_snapshot_*.json"))
            before = read_asc_snapshot(snap[-1]) if snap else {}
        after = read_fields_dir(Path(args.after) if args.after else iter_dir / "proposed" / "metadata")
        if not before or not after:
            raise SystemExit("não sei quais tokens mudaram: passe --before (snapshot ASC pré-deploy ou dir <locale>/*.txt) "
                             "e --after, ou meta.targets.changed_tokens")
        touched = changed_tokens(before, after)
    pops = load_popularity(iter_dir / "research")
    res = evaluate_positions(targets, baseline, current, touched, args.day, pops)
    live = meta.get("live_at")
    res["live_at"] = live
    res["date"] = TODAY.isoformat()
    if live:
        live_at = date.fromisoformat(str(live)[:10])
        until = min(TODAY - timedelta(days=1), live_at + timedelta(days=args.day - 1))
        tc = target_countries_of(meta) or [s.upper() for s in res["by_store"]]
        res["confounders"] = {"algorithm_changes": algorithm_confounders(
            load_algorithm_changes(), live_at - timedelta(days=WINDOW_DAYS), until, tc),
            "market_diff": next((str(p.relative_to(iter_dir)) for p in sorted((iter_dir / "research").glob("market/market_diff*.md"))), None)}
        if res["confounders"]["algorithm_changes"].get("events"):
            res["isolavel"] = False
            res["motivo"] += " · NÃO ISOLÁVEL: mudança de algoritmo na janela"
        if args.with_installs:
            per, days = _load(args, args.app_id or resolve_app_id(None), live_at - timedelta(days=WINDOW_DAYS), until)
            if days:
                sec = evaluate(per, args.app_id or APP_ID, live_at, tc, [], until=min(until, date.fromisoformat(days[-1])))
                res["secundario_instalacao"] = {k: sec[k] for k in ("alvo_antes", "alvo_depois", "RR", "IC_low",
                                                                   "IC_high", "n_alvo", "veredito", "motivo")}
    out = iter_dir / "metrics" / f"{TODAY.isoformat()}_d{args.day:02d}_positions.json"
    if args.write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_meta:
        meta.setdefault("results", {}).setdefault("checkpoints", []).append(
            {"day": args.day, "date": TODAY.isoformat(), "positions": str(out.relative_to(iter_dir)),
             "veredito": res["veredito"], "fase": res["fase"]})
        write_meta(iter_dir, meta)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"\nPOSIÇÃO D{args.day} ({res['fase']}): {res['veredito']} — {res['motivo']}"
          f"\n  alvos {len(res['targets'])} · intocados {len(res['controls'])} · visibilidade "
          f"{res['visibility']['before']} → {res['visibility']['after']} ({res['visibility']['terms_counted']} termo(s) oficiais)"
          + (f"\n  avisos: {'; '.join(res['warnings'])}" if res["warnings"] else "")
          + (f"\n  → {out}" if args.write else ""))
    return 0


def cmd_baselines(args):
    """The baseline number of record = the series `final` reads (Sales 1*, this script).
    --compare runs a 2nd, independent counter on the same days (kill_or_scale's parser)
    or takes --against N; > 10% divergence = exit 1 (F13), unreadable = exit 3."""
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    until = date.fromisoformat(args.until) if args.until else TODAY - timedelta(days=1)
    start = until - timedelta(days=args.days - 1)
    per, days = _load(args, app_id, start, until)
    record = sum(daily_series(per, app_id, start, until))
    updates = sum(daily_series(per, app_id, start, until, key="updates"))
    res = {"app_id": app_id, "window": [start.isoformat(), until.isoformat()], "days": args.days,
           "installs_1star": record, "updates_7star": updates,
           "method_of_record": "pull_analytics.py (Sales 1* — a série que o `final` lê)"}
    if args.compare:
        other, how = None, None
        if args.against is not None:
            other, how = int(args.against), "--against (número informado)"
        else:
            try:
                sys.path.insert(0, str(LAB / "scripts" / "asc"))
                import kill_or_scale as kos  # type: ignore
                per_day = kos.count_cached(app_id, start, until, Path(args.cache))
                other, how = sum(v["downloads"] for v in per_day.values()), "kill_or_scale.count_cached (2º parser, mesmo cache)"
            except Exception as e:  # noqa: BLE001
                how = f"kill_or_scale indisponível ({e})"
        cmp_ = compare_baselines(record, other)
        cmp_["other_method"] = how
        res["compare"] = cmp_
    if args.out:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if not args.compare:
        return 0
    c = res["compare"]
    if c["state"] != "ok":
        print("\nBASELINES NÃO VERIFICADOS — 2º método ilegível", file=sys.stderr)
        return 3
    if not c["ok"]:
        print(f"\nBASELINES DIVERGEM {c['divergence']:.0%} (> {BASELINE_TOLERANCE:.0%}): registro {record} × {c['other']} — "
              "um dos dois conta errado; o número de registro é o da série do `final`", file=sys.stderr)
        return 1
    print(f"\nBASELINES OK: {record} × {c['other']} ({c['divergence']:.1%})")
    return 0


def find_ongoing_request(sess, app_id: str) -> dict | None:
    """GET-only: the ONGOING analytics request, or None. Never creates one here."""
    d = api_get(sess, f"/v1/apps/{app_id}/analyticsReportRequests", limit=50)
    return next((x for x in (d or {}).get("data", []) if x.get("attributes", {}).get("accessType") == "ONGOING"), None)


def fetch_r15_rows(sess, req_id: str, weeks: int) -> list[dict]:
    d = api_get(sess, f"/v1/analyticsReports/r15-{req_id}/instances", limit=200, **{"filter[granularity]": "WEEKLY"})
    insts = sorted((d or {}).get("data", []), key=lambda x: x["attributes"]["processingDate"])[-weeks:]
    rows: list[dict] = []
    for inst in insts:
        for s in (api_get(sess, f"/v1/analyticsReportInstances/{inst['id']}/segments") or {}).get("data", []):
            raw = sess.get(s["attributes"]["url"], timeout=120, headers={"Authorization": ""}).content
            try:
                text = gzip.GzipFile(fileobj=io.BytesIO(raw)).read().decode("utf-8")
            except OSError:
                text = raw.decode("utf-8", "ignore")
            rows.extend(csv.DictReader(io.StringIO(text), delimiter="\t"))
    return rows


def cmd_cvr(args):
    """CVR per territory with n (C16): r15 unique impressions ÷ installs 1*.
    Offline with --r15 <tsv> (Discovery and Engagement Detailed); online GET-only."""
    app_id = args.app_id or resolve_app_id(None if args.offline else session())
    if args.r15:
        rows = []
        for f in args.r15.split(","):
            with open(f, encoding="utf-8") as fh:
                rows.extend(csv.DictReader(fh, delimiter="\t"))
    elif args.offline:
        raise SystemExit("--offline sem --r15: não há impressão pra ler")
    else:
        sess = session()
        req = find_ongoing_request(sess, app_id)
        if not req:
            print("CVR NÃO VERIFICADO: sem request ONGOING de App Analytics (o /refresh-lab-data cria; aqui é só GET)",
                  file=sys.stderr)
            return 3
        rows = fetch_r15_rows(sess, req["id"], args.weeks)
    dates = sorted({(r.get("Date") or "")[:10] for r in rows if r.get("Date")})
    if not dates:
        print("CVR NÃO VERIFICADO: r15 sem linhas", file=sys.stderr)
        return 3
    start = date.fromisoformat(args.since) if args.since else date.fromisoformat(dates[0])
    end = date.fromisoformat(args.until) if args.until else date.fromisoformat(dates[-1])
    per, _ = _load(args, app_id, start, end)
    res = cvr_by_territory(rows, per, app_id, start, end, source=args.source)
    tc = _countries(args)
    if tc:
        res["by_territory"] = {t: v for t, v in res["by_territory"].items() if t in tc}
    if args.out:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"CVR {res['window'][0]}..{res['window'][1]} ({res['source']})")
        for t, v in list(res["by_territory"].items())[:15]:
            cv = f"{v['cvr']:.1%}" if v["cvr"] is not None else "—"
            print(f"  {t}: {v['installs_1star']} inst / {v['impressions_unique']} impr = {cv} (n={v['installs_1star']}, {v['leitura']})")
    return 0


# ─── Read-only Sales check per vendor ───────────────────────────────────────
def _installs_of(raw: bytes | None, app_id: str | None) -> tuple[int, int]:
    """(installs 1* of app_id, installs 1* of every app) in one gzipped Sales TSV."""
    if not raw:
        return 0, 0
    try:
        text = gzip.decompress(raw).decode("utf-8")
    except OSError:
        text = raw.decode("utf-8", "ignore")
    mine = total = 0
    for r in csv.DictReader(io.StringIO(text), delimiter="\t"):
        if (r.get("Parent Identifier") or "").strip() or (r.get("Product Type Identifier") or "").strip() not in INSTALL:
            continue
        try:
            u = int(r.get("Units") or 0)
        except ValueError:
            continue
        total += u
        if app_id and (r.get("Apple Identifier") or "").strip() == app_id:
            mine += u
    return mine, total


def cmd_sales_day(args):
    """One day, every vendor, straight from the ASC — nothing is written to the cache (#154)."""
    d = date.fromisoformat(args.date)
    app_id = args.app_id or (APP_ID if not APP_ID.startswith("__") else None)
    sess = session()
    sum_mine = sum_total = 0
    print(f"Sales {d} — app {app_id or '(all)'} — vendors {', '.join(VENDOR_NUMBERS)} (read-only, cache untouched)")
    for v in VENDOR_NUMBERS:
        try:
            raw = _fetch_vendor_sales_day(sess, d, v)
        except SalesReadError as e:
            print(f"  vendor {v}: NOT READ — {e}")
            return 2
        mine, total = _installs_of(raw, app_id)
        sum_mine += mine; sum_total += total
        print(f"  vendor {v}: {'no report' if raw is None else 'ok'} — installs 1* app={mine} all_apps={total}")
    print(f"  SUM: app={sum_mine} all_apps={sum_total}")
    cached = Path(args.cache) / f"{d.isoformat()}.tsv.gz"
    if cached.exists():
        c_mine, c_total = _installs_of(cached.read_bytes(), app_id)
        flag = "matches" if (c_mine, c_total) == (sum_mine, sum_total) else "DIFFERS — delete the file to refetch"
        print(f"  cache {cached.name}: app={c_mine} all_apps={c_total} ({flag})")
    return 0


# ─── Legacy baseline report (kept: extractor + Day 0 human summary) ─────────
def cmd_baseline(args):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sess = session()
    app_id = args.app_id or resolve_app_id(sess)
    print(f"Pulling analytics for {BUNDLE_ID} / {app_id} ...")
    versions = app_versions(sess, app_id)
    end = TODAY - timedelta(days=1)
    start = end - timedelta(days=SALES_DAYS - 1)
    n = ensure_sales_cache(sess, start, end)
    print(f"  sales cache: {n} request(s) novos")
    per, days = load_sales_cache(args.cache, {app_id})
    by_date = {d: (per.get(app_id, {}).get(d) or {}).get("installs", 0) for d in days if start.isoformat() <= d <= end.isoformat()}
    by_country = installs_by_country(per, app_id, start, end)
    total = sum(by_date.values())
    req = ensure_analytics_request(sess, app_id)
    status = f"ONGOING request id={req['id']}" if req else "FAILED to create — check API key permissions"
    lines = [
        "# Baseline Analytics — soninho", "",
        f"**Pulled at**: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}", f"**App ID**: `{app_id}`", f"**Bundle ID**: `{BUNDLE_ID}`", "",
        "## Window", "", f"- **Range**: {start} → {end} ({SALES_DAYS} days, calendar)",
        f"- **Installs 1\\* (window)**: {total}", f"- **Installs/day**: {total / SALES_DAYS:.2f}", "",
        "## Installs 1* by country (top 15)", "", "| Country | Installs | % |", "|---|---|---|",
    ]
    for c, v in list(by_country.items())[:15]:
        lines.append(f"| {c} | {v} | {v * 100 / max(total, 1):.1f}% |")
    lines += ["", "## App Store versions (latest 5)", "", "| Version | State | Platform | Created |", "|---|---|---|---|"]
    for v in versions[:5]:
        a = v.get("attributes", {})
        lines.append(f"| {a.get('versionString')} | {a.get('appStoreState')} | {a.get('platform')} | {(a.get('createdDate') or '')[:10]} |")
    lines += ["", "## App Analytics", "", f"Status: **{status}** — the r15 history starts the day this request exists.", ""]
    md = OUT_DIR / f"baseline_{TODAY.isoformat()}.md"
    md.write_text("\n".join(lines), encoding="utf-8")
    csv_path = OUT_DIR / f"baseline_{TODAY.isoformat()}_sales.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "installs_1star"])
        for d, v in by_date.items():
            w.writerow([d, v])
    print(f"  → {md}\n  → {csv_path}\n  installs/day: {total / SALES_DAYS:.2f}  top: {dict(list(by_country.items())[:3])}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=str(SALES_CACHE), help="sales cache dir (vendor-wide daily TSVs)")
    ap.add_argument("--app-id", default=None)
    ap.add_argument("--offline", action="store_true", help="never call the ASC — cache only")
    sub = ap.add_subparsers(dest="cmd")
    # the global flags also work AFTER the subcommand (`ratings --app-id N`); SUPPRESS keeps
    # a flag given before the subcommand from being reset by the subparser default
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--app-id", default=argparse.SUPPRESS)
    common.add_argument("--offline", action="store_true", default=argparse.SUPPRESS)
    common.add_argument("--cache", default=argparse.SUPPRESS)
    _add = sub.add_parser
    sub.add_parser = lambda name, **kw: _add(name, parents=[common], **kw)  # type: ignore[method-assign]
    sub.add_parser("baseline", help="legacy 60d report + ensure App Analytics ONGOING request")
    p = sub.add_parser("d0", help="write metrics/d00_baseline.json at the live day")
    p.add_argument("--iter", required=True); p.add_argument("--live-at"); p.add_argument("--write-meta", action="store_true")
    for name in ("checkpoint", "final"):
        p = sub.add_parser(name)
        p.add_argument("--iter", required=True); p.add_argument("--live-at"); p.add_argument("--countries")
        p.add_argument("--controls", default="auto", help="'auto' (scan.py) or comma-separated app ids")
        p.add_argument("--until"); p.add_argument("--ci", choices=("poisson", "bootstrap"), default="poisson")
        p.add_argument("--write-meta", action="store_true")
        if name == "checkpoint":
            p.add_argument("--day", type=int, required=True)
    p = sub.add_parser("floor"); p.add_argument("--country", required=True); p.add_argument("--until")
    p.add_argument("--floor", type=int, default=TRAFFIC_FLOOR)
    p = sub.add_parser("quarantine"); p.add_argument("--iter", required=True)
    p.add_argument("--informational", action="store_true",
                   help="findings are warnings for the measurement note: always exit 0 (aso-deploy-gate)")
    p.add_argument("--live-at", help="reference day (default today): 14 d before / 30 d after it")
    p = sub.add_parser("gate"); p.add_argument("--iter", required=True)
    p = sub.add_parser("mode", help="standard (>= floor installs 1*/30d) or small (< floor, position metric)")
    p.add_argument("--country", help="target country (or --countries DE,AT — summed)")
    p.add_argument("--countries"); p.add_argument("--until"); p.add_argument("--floor", type=int, default=TRAFFIC_FLOOR)
    p.add_argument("--iter"); p.add_argument("--write-meta", action="store_true"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("ratings", help="iTunes lookup per store → ratings_by_store.json (plain data)")
    p.add_argument("--countries", required=True, help="comma-separated storefronts (br,de)")
    p.add_argument("--out", help="write research/ratings_by_store.json"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("positions", help="small mode: Δ rank of targets vs untouched terms + visibility")
    p.add_argument("--iter", required=True); p.add_argument("--day", type=int, required=True)
    p.add_argument("--snapshot", nargs="*", default=[], help="astro_mcp.py pull output per store (current)")
    p.add_argument("--baseline-snapshot", nargs="*", default=[], help="D0 snapshots (default: d00_baseline.astro_snapshot)")
    p.add_argument("--before", help="pre-deploy fields: asc snapshot JSON or dir <locale>/{name,subtitle,keywords}.txt")
    p.add_argument("--after", help="deployed fields dir (default: <iter>/proposed/metadata)")
    p.add_argument("--pull-astro", action="store_true", help="run ./astro_mcp.py pull per target store first (CLI)")
    p.add_argument("--with-installs", action="store_true", help="also print the RR of installs (secondary, with n)")
    p.add_argument("--write", action="store_true", help="write metrics/<date>_d<NN>_positions.json")
    p.add_argument("--write-meta", action="store_true"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("baselines", help="number of record (Sales 1*) and --compare against a 2nd method (F13)")
    p.add_argument("--days", type=int, default=45); p.add_argument("--until")
    p.add_argument("--compare", action="store_true"); p.add_argument("--against", type=int)
    p.add_argument("--out")
    p = sub.add_parser("cvr", help="CVR per territory with n: r15 unique impressions ÷ installs 1*")
    p.add_argument("--r15", help="Discovery and Engagement Detailed TSV(s), comma-separated (offline)")
    p.add_argument("--weeks", type=int, default=4); p.add_argument("--since"); p.add_argument("--until")
    p.add_argument("--source", help="filter impressions by Source Type (e.g. 'App Store search')")
    p.add_argument("--countries"); p.add_argument("--out"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("sales-day", help="read-only: one day's Sales per vendor, cache untouched")
    p.add_argument("date", help="YYYY-MM-DD")
    args = ap.parse_args(argv)
    args.cache = Path(args.cache).expanduser()
    return {"baseline": cmd_baseline, "d0": cmd_d0, "checkpoint": cmd_checkpoint, "final": cmd_final,
            "floor": cmd_floor, "quarantine": cmd_quarantine, "gate": cmd_gate, "mode": cmd_mode,
            "ratings": cmd_ratings, "positions": cmd_positions, "baselines": cmd_baselines,
            "cvr": cmd_cvr, "sales-day": cmd_sales_day}.get(args.cmd or "baseline")(args)


if __name__ == "__main__":
    sys.exit(main())

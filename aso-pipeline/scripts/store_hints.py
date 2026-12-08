#!/usr/bin/env python3
"""
store_hints.py — the App Store's own autocomplete (MZSearchHints), PER STOREFRONT.

Why (João 31/10/2026, looking at the "Sugestões da busca da App Store" table of the Dados tab:
"isso aqui dá pra entrar na pipeline aso?"): the other discovery sources of the chain — Astro
suggestions and Apple's keyword suggestions — IGNORE the country (BR = MX = DE, measured
01/10/2026). The search box of the App Store app is per storefront: what it completes is what
people of THAT country type in THAT store. This is the source that was missing.

It is DISCOVERY, never volume. Every term picked from here still needs volume.py (official
1-100 per storefront) before it can be chosen for a field.

Endpoint (not official, public, no key):
  GET https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints
      ?clientApplication=Software&term=<q>
  header X-Apple-Store-Front: <storefront id>,29   ·   User-Agent of the App Store app
  -> plist {title: "Suggestions", hints: [{term, url}, ...]} in autocomplete order.

Expansion per seed (what a person types on the way to the query):
  1. the seed itself                       "photo vault"
  2. the first 3 letters of each word      "pho", "photo vau"
  3. seed + " a" .. " z"                   "photo vault a" ... (latin-script seeds only)

Three states per query (LEARNINGS #80b / #111 — an error is never "no suggestion"):
  ok            HTTP 200, plist parsed, >= 1 hint
  empty         HTTP 200, plist parsed, zero hints = the store really has no suggestion
  not-verified  HTTP error / network / unparseable body / 429 after retries. Never cached,
                never written as `empty`.

kind of each suggestion:
  app_name  the hint is an APP's title — a competitor people search for BY NAME
            ("calculadora secreta - incalc", "photo vault - shyvault").
            Detected by (a) title punctuation (" - ", ": ", " | ", " – ", "・"), (b) mixed scripts in
            a word (spam titles: "aрр" with a Cyrillic р), (c) the hint IS the full title of an app
            the iTunes Search API returns for the seed in that country (also gives the app id,
            ready for `market_intel.py snapshot --ids`). Never by a title's head: "secret photo
            vault" is a query even though Keepsafe is "Secret Photo Vault: Keepsafe".
  query     everything else: a query people type.

Output:
  <out>/store_hints_<YYYY-MM-DD>.csv
     term,store,position,seed,query,date,source,kind,contains_seed,hits,app_id,app_title,state
     - one row per unique (store, seed, term), first query that surfaced it, its position there
       (1 = top of the list), `hits` = how many expansion queries returned it
     - source = "autocomplete da loja <país>"
     - contains_seed = yes when every word of the seed is in the term (accent-folded) — the
       long-tail miner keeps those
     - queries that came back `empty` / `not-verified` get one row each with term empty and the
       state, so "nothing" and "could not read" stay distinguishable in the file
  <out>/store_hints_<YYYY-MM-DD>.json   summary: per store × seed the query states, the counts,
     and `app_names` + `competitor_ids` (the kind=app_name rows resolved to an id, minus --app-id)

Cache: <cache-dir>/<YYYY-MM-DD>/<store>/<sha1>.json per query (ok/empty only), so a re-run on
the same day makes zero calls. Default cache-dir: $GAMBIT_LAB/cache/store_hints.

Usage:
  ./scripts/store_hints.py --terms "photo vault,secret calculator" --stores us,gb --out research/ --app-id 1479873340
  ./scripts/store_hints.py --from-file seeds_br.txt --stores br --out research/ --no-letters
  ./scripts/store_hints.py --terms "cofre de fotos" --stores br,pt --out /tmp/x --json

Exit: 0 written, at least one query verified (ok/empty) · 3 nothing could be verified (files still
written, every query not-verified) · 1 usage error.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import plistlib
import re
import string
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

# MARK: - Constants

LAB = Path(os.environ.get("GAMBIT_LAB", "~/Documents/GambitStudio/_GambitStudio")).expanduser()
HINTS_URL = "https://search.itunes.apple.com/WebObjects/MZSearchHints.woa/wa/hints?clientApplication=Software&term="
SEARCH_URL = "https://itunes.apple.com/search?entity=software&limit=50&country={cc}&term={q}"
UA = "AppStore/3.0 iOS/17.5.1 model/iPhone15,2 hwp/t8120 build/21F90 (6; dt:270)"
GENERATOR = "store_hints.py"
CSV_HEADER = ["term", "store", "position", "seed", "query", "date", "source", "kind", "contains_seed",
              "hits", "app_id", "app_title", "state"]
STATES = ("ok", "empty", "not-verified")

# Storefront ids (the number before the comma of X-Apple-Store-Front; ",29" = iPhone software).
# An unknown store answers 200 with the US list, so the map is closed: unknown = usage error.
STOREFRONT = {
    "us": 143441, "br": 143503, "mx": 143468, "es": 143454, "de": 143443, "fr": 143442, "it": 143450,
    "jp": 143462, "kr": 143466, "cn": 143465, "tw": 143470, "hk": 143463, "gb": 143444, "ca": 143455,
    "au": 143460, "nz": 143461, "ie": 143449, "pt": 143453, "ar": 143505, "co": 143501, "cl": 143483,
    "pe": 143507, "nl": 143452, "be": 143446, "ch": 143459, "at": 143445, "se": 143456, "no": 143457,
    "dk": 143458, "fi": 143447, "pl": 143478, "cz": 143489, "hu": 143482, "ro": 143487, "gr": 143448,
    "tr": 143480, "ru": 143469, "ua": 143492, "in": 143467, "id": 143476, "th": 143475, "vn": 143471,
    "ph": 143474, "my": 143473, "sg": 143464, "sa": 143479, "ae": 143481, "il": 143491, "eg": 143516,
    "za": 143472,
}
COUNTRY_NAME = {
    "us": "EUA", "br": "Brasil", "mx": "México", "es": "Espanha", "de": "Alemanha", "fr": "França",
    "it": "Itália", "jp": "Japão", "kr": "Coreia", "cn": "China", "tw": "Taiwan", "hk": "Hong Kong",
    "gb": "Reino Unido", "ca": "Canadá", "au": "Austrália", "pt": "Portugal", "ar": "Argentina",
    "co": "Colômbia", "cl": "Chile", "nl": "Holanda", "tr": "Turquia", "in": "Índia", "ru": "Rússia",
}
TITLE_SEPARATORS = (" - ", " – ", " — ", ": ", " | ", "：", " · ", "・")


# MARK: - Text helpers

def fold(text: str) -> str:
    """lowercase, accents off, spaces collapsed — for comparisons only, never for output."""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def is_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all("LATIN" in unicodedata.name(c, "") for c in letters)


def _script(c: str) -> str:
    name = unicodedata.name(c, "")
    return name.split(" ")[0] if name else ""


def mixed_script_word(text: str) -> bool:
    """A word mixing Latin with Cyrillic/Greek letters = a spam app title ("aрр")."""
    for word in text.split():
        scripts = {_script(c) for c in word if c.isalpha()}
        if "LATIN" in scripts and scripts & {"CYRILLIC", "GREEK"}:
            return True
    return False


def contains_seed(term: str, seed: str) -> bool:
    words = set(fold(term).split())
    return all(w in words for w in fold(seed).split())


# MARK: - Expansion

def expand(seed: str, letters: bool = True, prefixes: bool = True) -> list[str]:
    """seed, then the first 3 letters of each word (typed progressively), then seed + ' a'..' z'."""
    seed = re.sub(r"\s+", " ", seed).strip()
    out = [seed]
    if prefixes:
        words = seed.split(" ")
        for i, w in enumerate(words):
            if len(w) > 3:
                out.append(" ".join(words[:i] + [w[:3]]))
    if letters and is_latin(seed):
        out += [f"{seed} {c}" for c in string.ascii_lowercase]
    seen, uniq = set(), []
    for q in out:
        if q not in seen:
            seen.add(q)
            uniq.append(q)
    return uniq


# MARK: - Parse

def parse_hints(body: bytes) -> list[str] | None:
    """plist body -> hint terms in order; None = unparseable (not-verified, never 'empty')."""
    try:
        data = plistlib.loads(body)
    except Exception:  # noqa: BLE001  any parse failure is "could not read"
        return None
    if not isinstance(data, dict) or not isinstance(data.get("hints"), list):
        return None
    terms = []
    for h in data["hints"]:
        t = (h or {}).get("term") if isinstance(h, dict) else None
        if isinstance(t, str) and t.strip():
            terms.append(t.strip())
    return terms


def classify(term: str, query: str, seed: str, apps: dict[str, tuple[str, str]] | None) -> tuple[str, str, str]:
    """-> (kind, app_id, app_title). apps = {folded full title: (id, title)} from the iTunes Search.

    A plain hint is an app name only when it IS an app's full title — matching a title's head
    turned "secret photo vault" (a query) into Keepsafe ("Secret Photo Vault: Keepsafe"), measured
    31/10. A hint with title punctuation / mixed scripts is an app name; its id comes from a title
    that equals it, or that it truncates (the autocomplete cuts long titles), never from the head.
    """
    f = fold(term)
    titled = any(sep in term for sep in TITLE_SEPARATORS) or mixed_script_word(term)
    if apps and f not in (fold(seed), fold(query)):
        hit = apps.get(f)
        if hit is None and titled:
            hit = next((v for k, v in apps.items() if len(f) >= 12 and k.startswith(f)), None)
        if hit:
            return "app_name", hit[0], hit[1]
    if titled:
        return "app_name", "", ""
    return "query", "", ""


# MARK: - Network (injectable for tests)

def http_get(url: str, headers: dict[str, str], timeout: int = 20) -> tuple[int | None, bytes]:
    """-> (status, body). status None = network error."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:600]
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}".encode()[:300]


class Fetcher:
    """One query -> {state, hints, status, error}. Cache by day; errors never cached."""

    def __init__(self, cache_dir: Path | None, day: str, sleep: float = 0.35, get=None, retries: int = 2):
        self.cache_dir, self.day, self.sleep, self.retries = cache_dir, day, sleep, retries
        self.get = get or (lambda url, headers: http_get(url, headers))  # late-bound: tests patch http_get
        self.calls = 0

    def _cache_path(self, kind: str, store: str, query: str) -> Path | None:
        if not self.cache_dir:
            return None
        key = hashlib.sha1(f"{kind}|{store}|{query}".encode()).hexdigest()
        return self.cache_dir / self.day / store / f"{kind}_{key}.json"

    def _cached(self, path: Path | None):
        if path and path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
        return None

    def _store(self, path: Path | None, value: dict) -> None:
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def _call(self, url: str, headers: dict[str, str]) -> tuple[int | None, bytes]:
        st, body = None, b""
        for attempt in range(self.retries + 1):
            if self.calls and self.sleep:
                time.sleep(self.sleep)
            self.calls += 1
            st, body = self.get(url, headers)
            if st == 429 or st is None or (isinstance(st, int) and st >= 500):
                time.sleep(min(2 ** attempt * 2, 10) if self.sleep else 0)
                continue
            break
        return st, body

    def hints(self, store: str, query: str) -> dict:
        path = self._cache_path("hints", store, query)
        cached = self._cached(path)
        if cached and cached.get("state") in ("ok", "empty"):
            return {**cached, "cached": True}
        st, body = self._call(HINTS_URL + urllib.parse.quote(query), {"X-Apple-Store-Front": f"{STOREFRONT[store]},29"})
        if st != 200:
            return {"state": "not-verified", "hints": [], "status": st,
                    "error": body.decode("utf-8", "ignore")[:160] if isinstance(body, bytes) else str(body)}
        terms = parse_hints(body)
        if terms is None:
            return {"state": "not-verified", "hints": [], "status": st, "error": "corpo ilegível (plist)"}
        res = {"state": "ok" if terms else "empty", "hints": terms, "status": st}
        self._store(path, res)
        return res

    def apps(self, store: str, seed: str) -> dict:
        """iTunes Search for the seed in that country -> {state, apps: [[id, title], ...]}."""
        path = self._cache_path("apps", store, seed)
        cached = self._cached(path)
        if cached and cached.get("state") == "ok":
            return cached
        st, body = self._call(SEARCH_URL.format(cc=store, q=urllib.parse.quote(seed)), {})
        if st != 200:
            return {"state": "not-verified", "apps": [], "status": st}
        try:
            results = json.loads(body).get("results") or []
        except ValueError:
            return {"state": "not-verified", "apps": [], "status": st}
        res = {"state": "ok", "apps": [[str(r.get("trackId", "")), r.get("trackName", "")] for r in results
                                       if r.get("trackName")]}
        self._store(path, res)
        return res


def app_index(apps: list[list[str]]) -> dict[str, tuple[str, str]]:
    idx: dict[str, tuple[str, str]] = {}
    for app_id, title in apps:
        k = fold(title)
        if k and k not in idx:
            idx[k] = (app_id, title)
    return idx


# MARK: - Run

def run(seeds: list[str], stores: list[str], fetcher: Fetcher, day: str, letters: bool = True,
        prefixes: bool = True, resolve: bool = True, own_ids: set[str] | None = None) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    summary: dict = {"generator": GENERATOR, "date": day, "endpoint": "MZSearchHints (X-Apple-Store-Front)",
                     "stores": {}, "app_names": [], "competitor_ids": {}}
    for store in stores:
        source = f"autocomplete da loja {COUNTRY_NAME.get(store, store.upper())}"
        sstore = summary["stores"].setdefault(store, {})
        for seed in seeds:
            apps_res = fetcher.apps(store, seed) if resolve else {"state": "skipped", "apps": []}
            idx = app_index(apps_res.get("apps") or [])
            seen: dict[str, dict] = {}
            states = {s: 0 for s in STATES}
            failed = []
            for query in expand(seed, letters, prefixes):
                res = fetcher.hints(store, query)
                states[res["state"]] += 1
                if res["state"] != "ok":
                    rows.append({"term": "", "store": store, "position": "", "seed": seed, "query": query,
                                 "date": day, "source": source, "kind": "", "contains_seed": "", "hits": "",
                                 "app_id": "", "app_title": "", "state": res["state"]})
                    if res["state"] == "not-verified":
                        failed.append(f"'{query}' HTTP {res.get('status')}")
                    continue
                for pos, term in enumerate(res["hints"], 1):
                    key = fold(term)
                    if key in seen:
                        seen[key]["hits"] += 1
                        continue
                    kind, app_id, app_title = classify(term, query, seed, idx)
                    seen[key] = {"term": term, "store": store, "position": pos, "seed": seed, "query": query,
                                 "date": day, "source": source, "kind": kind,
                                 "contains_seed": "yes" if contains_seed(term, seed) else "no", "hits": 1,
                                 "app_id": app_id, "app_title": app_title, "state": "ok"}
            rows += list(seen.values())
            apps_found = [r for r in seen.values() if r["kind"] == "app_name"]
            sstore[seed] = {"queries": sum(states.values()), "states": states, "unique_terms": len(seen),
                            "app_names": len(apps_found), "app_resolve": apps_res.get("state"),
                            "not_verified": failed[:10]}
            for r in apps_found:
                summary["app_names"].append({k: r[k] for k in ("store", "seed", "term", "position", "app_id", "app_title")})
                if r["app_id"] and r["app_id"] not in (own_ids or set()):
                    ids = summary["competitor_ids"].setdefault(store, [])
                    if r["app_id"] not in ids:
                        ids.append(r["app_id"])
    summary["calls"] = fetcher.calls
    verified = sum(s["states"]["ok"] + s["states"]["empty"] for st in summary["stores"].values() for s in st.values())
    summary["verified_queries"] = verified
    return rows, summary


def write(rows: list[dict], summary: dict, out: Path, day: str) -> tuple[Path, Path]:
    out.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = out / f"store_hints_{day}.csv", out / f"store_hints_{day}.json"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_HEADER)
        w.writeheader()
        w.writerows(rows)
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return csv_path, json_path


# MARK: - CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="App Store autocomplete (MZSearchHints) per storefront")
    ap.add_argument("--terms", help="comma-separated seeds")
    ap.add_argument("--from-file", help="one seed per line")
    ap.add_argument("--stores", required=True, help="comma-separated: br,us,mx,es,de,fr,it,jp,kr,cn,…")
    ap.add_argument("--out", required=True, help="output dir (research/)")
    ap.add_argument("--no-letters", action="store_true", help="skip seed + ' a'..' z'")
    ap.add_argument("--no-prefixes", action="store_true", help="skip the 3-letter prefixes")
    ap.add_argument("--no-resolve", action="store_true", help="skip the iTunes Search app-title match")
    ap.add_argument("--sleep", type=float, default=0.35, help="pause between calls (s)")
    ap.add_argument("--cache-dir", default=str(LAB / "cache" / "store_hints"))
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--app-id", default="", help="our App Store id(s), comma-separated: kept out of competitor_ids")
    ap.add_argument("--json", action="store_true", help="print the summary JSON")
    a = ap.parse_args(argv)

    seeds = [t.strip() for t in (a.terms or "").split(",") if t.strip()]
    if a.from_file:
        seeds += [ln.strip() for ln in Path(a.from_file).read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.startswith("#")]
    stores = [s.strip().lower() for s in a.stores.split(",") if s.strip()]
    unknown = [s for s in stores if s not in STOREFRONT]
    if not seeds or not stores or unknown:
        print(f"uso: --terms/--from-file e --stores obrigatórios; loja desconhecida: {unknown}" if unknown
              else "uso: --terms/--from-file e --stores obrigatórios", file=sys.stderr)
        return 1
    day = date.today().isoformat()
    fetcher = Fetcher(None if a.no_cache else Path(a.cache_dir), day, a.sleep)
    own = {i.strip() for i in a.app_id.split(",") if i.strip()}
    rows, summary = run(seeds, stores, fetcher, day, not a.no_letters, not a.no_prefixes, not a.no_resolve, own)
    csv_path, json_path = write(rows, summary, Path(a.out), day)
    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
    else:
        for store, per in summary["stores"].items():
            for seed, s in per.items():
                st = s["states"]
                print(f"{store} '{seed}': {s['unique_terms']} termos ({s['app_names']} nomes de app) · "
                      f"consultas ok {st['ok']} / vazias {st['empty']} / NÃO VERIFICADAS {st['not-verified']}")
        print(f"{csv_path}\n{json_path}  ({summary['calls']} chamadas)")
    if summary["verified_queries"] == 0:
        print("NÃO VERIFICADO: nenhuma consulta respondeu — não é 'sem sugestão'", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
volume.py — official search volume per working locale (Apple Ads Platform API), stage 1.

Runs the lab's `scripts/apple-ads/keyword_popularity.py` (insights/apps/search-term-popularity,
official 1-100 per storefront, no campaign, no spend) over the iteration's pool + candidates +
long tails for ONE locale, and writes the contract file the rest of the chain reads:

    research/apple_popularity_<locale>_<YYYY-MM-DD>.json
      = keyword_popularity.py --json output + `locale`, `storefront`, `generator`,
        and `keywords[].volume_source` ∈ {apple-official, apple-below-cutoff, not-verified}

What each state means (aso/reference/volume-sources-2026.md):
  apple-official      the term is in Apple's published list for that storefront — real number.
  apple-below-cutoff  the query WORKED and Apple did not list the term: < ~500 searches or below
                      the top 500 of its genre (pop ~47-55 in Finance). It is a CEILING, not zero
                      and not "easy term". The report writes "volume < corte oficial".
  not-verified        HTTP/network error. Never becomes one of the other two (LEARNINGS #80b).

The keyword SUGGESTIONS endpoint ignores the country (BR = MX = DE, measured 01/10/2026): its
value is kept per term under `suggest` as DISCOVERY only and never sets `volume_source`.

Accents: the endpoint treats `orçamento` and `orcamento` as different queries (measured), while
the store field is written without accents (#63b). Every term is queried in both spellings
when they differ: the folded form, plus every accented spelling found in the locale's live
metadata / research files for the same folded word. Each spelling gets its own row
(`spelling_of` = folded form); `terms` summarises per folded word (best state wins).

Usage:
  ./scripts/volume.py --locale de-DE --terms haushaltsbuch,ausgaben --out /tmp/x
  ./scripts/volume.py --locale pt-BR --iter iterations/<iter_id>          # pool+candidates+long tails
  ./scripts/volume.py --locale da --iter iterations/<iter_id> --country DK --granularity weekly

Exit: 0 written with at least one verified answer · 3 nothing could be verified (file still
written, every term `not-verified`) · 1 usage error.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

LAB = Path(os.environ.get("GAMBIT_LAB", "~/Documents/GambitStudio/_GambitStudio")).expanduser()
APPLE_ADS_DIR = LAB / "scripts" / "apple-ads"
CHUNK = 100
GENERATOR = "volume.py"

STATE_TO_SOURCE = {"ok": "apple-official", "abaixo_do_corte": "apple-below-cutoff",
                   "nao_verificado": "not-verified"}
SOURCE_RANK = {"apple-official": 3, "apple-below-cutoff": 2, "not-verified": 1}

# Locale -> storefront that indexes it as primary (playbook §10; same table as top_locales.py,
# inverted). The research files use the lowercase storefront code (astro_<store>.json).
LOCALE_COUNTRY = {
    "en-US": "US", "en-GB": "GB", "en-AU": "AU", "en-CA": "CA", "fr-CA": "CA",
    "es-ES": "ES", "es-MX": "MX", "pt-BR": "BR", "pt-PT": "PT", "ca": "ES",
    "de-DE": "DE", "fr-FR": "FR", "it": "IT", "nl-NL": "NL",
    "sv": "SE", "no": "NO", "da": "DK", "fi": "FI", "pl": "PL", "cs": "CZ", "sk": "SK",
    "hu": "HU", "ro": "RO", "el": "GR", "hr": "HR", "ru": "RU", "uk": "UA", "tr": "TR",
    "he": "IL", "ja": "JP", "ko": "KR", "zh-Hans": "CN", "zh-Hant": "TW", "th": "TH",
    "vi": "VN", "id": "ID", "ms": "MY", "ar-SA": "SA", "hi": "IN",
}


# MARK: - Terms

_KEEP = set("ñ")


def fold(term: str) -> str:
    """Lowercase + strip diacritics from LATIN letters only (the store-field spelling, #63b).

    Kana voicing marks (ぼ, プ), Devanagari/Thai vowel signs and Cyrillic й are letters
    (LEARNINGS #108): stripping them produced spellings that do not exist (`かけいほ`,
    `シンフル家計簿`) and a "below cutoff" for a word nobody types. ñ is a letter too.
    """
    out = []
    for ch in unicodedata.normalize("NFC", term.strip().lower()):
        if ch in _KEEP or "LATIN" not in unicodedata.name(ch, ""):
            out.append(ch)
            continue
        out.append("".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c)))
    return "".join(out)


def _csv_terms(path: Path) -> list[str]:
    out: list[str] = []
    try:
        with path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                for key in ("Keyword", "Long Tail", "long_tail", "Term", "term"):
                    value = (row.get(key) or "").strip()
                    if value:
                        out.append(value)
                        break
    except (OSError, csv.Error, UnicodeDecodeError):
        pass
    return out


def _field_tokens(text: str) -> list[str]:
    return [t.strip() for t in re.split(r"[,\n]", text) if t.strip()]


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", text.lower(), re.UNICODE)


def iter_terms(iter_dir: Path, locale: str, store: str) -> tuple[list[str], list[str]]:
    """(terms, spelling corpus). Terms = live keywords of the locale + pool + candidates +
    long tails of the store. Corpus = every word seen in live metadata and research, used
    only to recover accented spellings of folded terms."""
    pipeline = iter_dir.resolve().parent.parent
    research = iter_dir / "research"
    terms: list[str] = []
    corpus: list[str] = []
    live = pipeline / "current" / "metadata" / locale
    for name in ("keywords.txt", "name.txt", "subtitle.txt", "description.txt", "promotional_text.txt"):
        f = live / name
        if f.exists():
            text = f.read_text(encoding="utf-8")
            corpus.extend(_words(text))
            if name == "keywords.txt":
                terms.extend(_field_tokens(text))
    for pattern in (f"current_pool_{store}*.csv", f"candidates_{store}*.csv", f"longtails_{store}*.csv"):
        for path in sorted(research.glob(pattern)):
            found = _csv_terms(path)
            terms.extend(found)
            for t in found:
                corpus.extend(_words(t))
    return terms, corpus


def expand_spellings(terms: list[str], corpus: list[str]) -> list[tuple[str, str]]:
    """[(spelling, folded)] — the folded form plus each accented spelling known for it."""
    accented: dict[str, set[str]] = {}
    for word in corpus:
        f = fold(word)
        if f != word:
            accented.setdefault(f, set()).add(word)
    out: dict[str, str] = {}
    for raw in terms:
        term = raw.strip().lower()
        if not term:
            continue
        folded = fold(term)
        out.setdefault(term, folded)
        out.setdefault(folded, folded)
        # multi-word: rebuild with the accented spelling of each word that has one
        words = folded.split()
        options = [sorted(accented.get(w, set())) for w in words]
        if any(options):
            rebuilt = " ".join((opt[0] if opt else w) for w, opt in zip(words, options))
            out.setdefault(rebuilt, folded)
    return list(out.items())


# MARK: - Query

def _load_kp():
    sys.path.insert(0, str(APPLE_ADS_DIR))
    import keyword_popularity  # type: ignore
    return keyword_popularity


def collect(locale: str, country: str, spellings: list[tuple[str, str]], granularity: str = "monthly",
            app_id: str | None = None, client=None, kp=None) -> dict:
    kp = kp or _load_kp()
    if client is None:
        from searchads_client import SearchAdsClient  # type: ignore
        client = SearchAdsClient()
    if app_id is None:
        app_id = kp.default_app_id()
    queries = [s for s, _ in spellings]
    folded_of = dict(spellings)
    keywords: list[dict] = []
    sources: list[dict] = []
    for i in range(0, len(queries), CHUNK):
        chunk = queries[i:i + CHUNK]
        report = kp.build_report(country, chunk, granularity, app_id, client=client)
        sources.append(report["sources"])
        for entry in report["keywords"]:
            entry["volume_source"] = STATE_TO_SOURCE[entry["insights"]["state"]]
            entry["spelling_of"] = folded_of.get(entry["keyword"], fold(entry["keyword"]))
            if "suggest" in entry:
                entry["suggest"]["role"] = "discovery only — the endpoint ignores the country"
            keywords.append(entry)
    terms: dict[str, dict] = {}
    for entry in keywords:
        key = entry["spelling_of"]
        cur = terms.get(key)
        pop = entry["insights"].get("pop_1to100")
        if cur is None or SOURCE_RANK[entry["volume_source"]] > SOURCE_RANK[cur["volume_source"]] or (
                entry["volume_source"] == cur["volume_source"] == "apple-official"
                and (pop or 0) > (cur.get("pop_1to100") or 0)):
            terms[key] = {"volume_source": entry["volume_source"], "best_spelling": entry["keyword"],
                          "pop_1to100": pop, "spellings": []}
        terms[key]["spellings"] = sorted(set(terms[key]["spellings"]) | {entry["keyword"]})
    counts = {s: sum(1 for t in terms.values() if t["volume_source"] == s) for s in SOURCE_RANK}
    return {
        "generator": GENERATOR, "locale": locale, "storefront": country, "country": country,
        "granularity": granularity, "app_id_scope": app_id, "generated_at": date.today().isoformat(),
        "keywords": keywords, "terms": terms, "counts": counts, "sources": sources,
        "meaning": {
            "apple-official": "Apple lists the term for this storefront (searchPopularity1to100)",
            "apple-below-cutoff": "query ok, term not listed: < ~500 searches or outside top 500 of its genre — ceiling, not zero",
            "not-verified": "HTTP/network error — unknown, never 'below cutoff'",
            "suggest": "relative popularity of the suggestions endpoint; ignores the country; discovery only, never volume",
        },
    }


# MARK: - CLI

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--locale", required=True, help="working locale (de-DE, pt-BR, da ...)")
    ap.add_argument("--country", help="storefront ISO-2 (default: the one that indexes the locale)")
    ap.add_argument("--terms", help="comma-separated terms")
    ap.add_argument("--from-file", help="one term per line")
    ap.add_argument("--iter", help="iteration dir: pool + candidates + long tails of the locale's store")
    ap.add_argument("--out", help="output dir (default: <iter>/research)")
    ap.add_argument("--granularity", choices=["monthly", "weekly"], default="monthly")
    ap.add_argument("--app-id", help="adamId of any app of the account (suggestions scope)")
    args = ap.parse_args()

    country = (args.country or LOCALE_COUNTRY.get(args.locale, "")).upper()
    if not country:
        ap.error(f"no storefront known for locale {args.locale}; pass --country")
    store = country.lower()
    terms: list[str] = []
    corpus: list[str] = []
    if args.terms:
        terms.extend(t for t in args.terms.split(",") if t.strip())
    if args.from_file:
        terms.extend(l for l in Path(args.from_file).read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.lstrip().startswith("#"))
    if args.iter:
        t, c = iter_terms(Path(args.iter), args.locale, store)
        terms.extend(t)
        corpus.extend(c)
    corpus.extend(w for t in terms for w in _words(t))
    if not terms:
        ap.error("no terms: pass --terms, --from-file or --iter")
    out_dir = Path(args.out) if args.out else (Path(args.iter) / "research" if args.iter else None)
    if out_dir is None:
        ap.error("--out is required without --iter")

    result = collect(args.locale, country, expand_spellings(terms, corpus), args.granularity, args.app_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"apple_popularity_{args.locale}_{result['generated_at']}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    c = result["counts"]
    print(f"{path}  storefront {country}: {len(result['terms'])} termos · "
          f"{c['apple-official']} apple-official · {c['apple-below-cutoff']} apple-below-cutoff · "
          f"{c['not-verified']} not-verified")
    verified = c["apple-official"] + c["apple-below-cutoff"]
    return 0 if verified else 3


if __name__ == "__main__":
    sys.exit(main())

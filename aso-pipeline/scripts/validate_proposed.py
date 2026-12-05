#!/usr/bin/env python3
"""
validate_proposed.py — pre-deploy gate for an iteration's proposed/metadata/.

Rewritten 01/10/2026 (FAILURES F21-F23, R3, P7). The old version produced 99 warnings on a
real iteration (budget nag, `pdf` "truncated", CJK "truncated", stopword `e` in a subtitle)
and 0 blockers, while letting through a non-locale dir, 3 terms that exist in no research
file, a third-party trademark in 15 locales and > 3 new bets. A warning that always fires is
ignored (LEARNINGS #63), so every check below is either a BLOCKER with a real cost or a WARN
that only fires on a real case.

BLOCKER (exit 1):
  not-a-locale          proposed/metadata/<dir> is not an App Store locale code. Variants live
                        in proposed/variants/<name>/<locale>/ — outside the deploy tree (F21).
  length                name/subtitle > 30, keywords > 100, promo > 170, description/notes > 4000
  format                keywords with spaces after commas, leading/trailing space or uppercase
  stopword              stopword token in keywords (Apple ignores it)
  app-token             the word "app"/"apps" inside a keywords token (rule 5 of the composer)
  dup                   token repeated inside keywords (accent-folded: `orcamento` = `orçamento`),
                        or a keywords token already present in that locale's name/subtitle
  term-not-in-research  NEW keywords token (not in the live keywords/name/subtitle of that
                        locale) that appears in NONE of the research files of its store (F22)
  too-many-new          more than 3 new keywords tokens in one locale (composer rule 3, F22) — unless
                        meta.json > rebuild_overrides.<locale> (approved_by, date, reason) lifts it:
                        a half-empty field rebuilt on João's request. Every new token still needs a
                        measured source (term-not-in-research is NOT lifted).
  trademark             third-party brand from scripts/verify/checks/known_brands.json in
                        name/subtitle/keywords — unless approved per app in
                        aso-pipeline/brand_exceptions.json (see below), then WARN.
WARN (exit 0):
  trademark-approved    brand present, João approved it for that term + locale
  brand-exception-invalid  an exception entry without the 5 fields — ignored
  category-dup          keywords token is a word of the app's primary/secondary category name
                        (the category is indexed; R3 / research-2026-10 finding 2)
  accent                NEW token with diacritics in pt/es/fr only, ñ kept (composer rule 5, #63b/#108)
  subtitle-dup          subtitle word already in the name (stopwords and 1-2 char words ignored)
  short-token           Latin-script keywords token of 1-2 chars (CJK/Thai never: N7)
  unknown-locale        well-formed code missing from the known list (verify before deploy)

brand_exceptions.json (per app, aso-pipeline/brand_exceptions.json):
  [{"term": "excel", "locales": ["cs", "da", ...] | "*", "approved_by": "João",
    "date": "2026-10-01", "reason": "..."}]
  An entry missing any of the 5 fields is ignored (the brand stays a BLOCKER).

Not checked here (they have owners): description/promo claims → checks/listing.py (I1);
research CSV columns → check_research_schema.py.

Usage:
  ./scripts/validate_proposed.py iterations/<iter_id> [--json]
      [--current <current/metadata dir>] [--app-json <current/asc_app.json>]
      [--brand-exceptions <file>] [--brands <known_brands.json>]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

LAB = Path(os.environ.get("GAMBIT_LAB", "~/Documents/GambitStudio/_GambitStudio")).expanduser()
DEFAULT_BRANDS = LAB / "scripts" / "verify" / "checks" / "known_brands.json"
MAX_NEW_BETS = 3

LIMITS = {"name": 30, "subtitle": 30, "keywords": 100, "promotional_text": 170,
          "description": 4000, "release_notes": 4000}
FIELD_FILES = ["name", "subtitle", "keywords", "description", "promotional_text", "release_notes"]

STOPWORDS = {
    # pt / es
    "a", "o", "as", "os", "um", "uma", "de", "da", "do", "das", "dos", "e", "ou", "em", "no", "na",
    "nos", "nas", "por", "para", "com", "sem", "que", "se", "ao", "aos", "el", "la", "los", "las",
    "y", "del", "con", "en",
    # en
    "the", "an", "and", "or", "in", "on", "at", "of", "to", "for", "by", "with", "from", "as", "is", "it",
    # de / fr / it / nl
    "der", "die", "das", "und", "mit", "für", "le", "les", "et", "des", "du", "il", "lo", "gli", "di",
    "het", "een", "en",
}
APP_WORDS = {"app", "apps"}

# App Store locale codes the ASC API accepts (LEARNINGS #57b) + the 2025 additions.
KNOWN_LOCALES = {
    "ar-SA", "ca", "cs", "da", "de-DE", "el", "en-AU", "en-CA", "en-GB", "en-US", "es-ES", "es-MX",
    "fi", "fr-CA", "fr-FR", "he", "hi", "hr", "hu", "id", "it", "ja", "ko", "ms", "nl-NL", "no",
    "pl", "pt-BR", "pt-PT", "ro", "ru", "sk", "sv", "th", "tr", "uk", "vi", "zh-Hans", "zh-Hant",
    "bn-BD", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "or-IN", "pa-IN", "sl-SI", "ta-IN", "te-IN", "ur-PK",
}
LOCALE_SHAPE = re.compile(r"^[a-z]{2,3}(-[A-Z]{2}|-[A-Z][a-z]{3})?$")

# Locale -> storefront code used in research file names (astro_<store>.json, *_<store>.csv).
LOCALE_STORE = {
    "en-US": "us", "en-GB": "gb", "en-AU": "au", "en-CA": "ca", "fr-CA": "ca", "es-ES": "es",
    "es-MX": "mx", "pt-BR": "br", "pt-PT": "pt", "ca": "es", "de-DE": "de", "fr-FR": "fr",
    "it": "it", "nl-NL": "nl", "sv": "se", "no": "no", "da": "dk", "fi": "fi", "pl": "pl",
    "cs": "cz", "sk": "sk", "hu": "hu", "ro": "ro", "el": "gr", "hr": "hr", "ru": "ru", "uk": "ua",
    "tr": "tr", "he": "il", "ja": "jp", "ko": "kr", "zh-Hans": "cn", "zh-Hant": "tw", "th": "th",
    "vi": "vn", "id": "id", "ms": "my", "ar-SA": "sa", "hi": "in",
}

# Category display names per locale (words the category already indexes). Missing locale ->
# the English name. Keys are the ASC category ids (appInfo primaryCategory/secondaryCategory).
CATEGORY_NAMES = {
    "FINANCE": {"en": "Finance", "pt": "Finanças", "es": "Finanzas", "de": "Finanzen", "fr": "Finance",
                "it": "Finanza", "nl": "Financiën", "sv": "Ekonomi", "da": "Økonomi", "no": "Økonomi",
                "fi": "Talous", "pl": "Finanse", "cs": "Finance", "tr": "Finans", "ru": "Финансы",
                "uk": "Фінанси", "ja": "ファイナンス", "ko": "금융", "zh": "财务"},
    "PRODUCTIVITY": {"en": "Productivity", "pt": "Produtividade", "es": "Productividad",
                     "de": "Produktivität", "fr": "Productivité", "it": "Produttività", "nl": "Productiviteit"},
    "HEALTH_AND_FITNESS": {"en": "Health & Fitness", "pt": "Saúde e fitness", "es": "Salud y forma física",
                           "de": "Gesundheit und Fitness", "fr": "Forme et santé", "it": "Salute e benessere",
                           "nl": "Gezondheid en fitness"},
    "LIFESTYLE": {"en": "Lifestyle", "pt": "Estilo de vida", "es": "Estilo de vida", "de": "Lifestyle",
                  "fr": "Style de vie", "it": "Stile di vita", "nl": "Lifestyle"},
    "UTILITIES": {"en": "Utilities", "pt": "Utilidades", "es": "Utilidades", "de": "Dienstprogramme",
                  "fr": "Utilitaires", "it": "Utility", "nl": "Hulpprogramma's"},
    "EDUCATION": {"en": "Education", "pt": "Educação", "es": "Educación", "de": "Bildung",
                  "fr": "Éducation", "it": "Istruzione", "nl": "Onderwijs"},
    "ENTERTAINMENT": {"en": "Entertainment", "pt": "Entretenimento", "es": "Entretenimiento",
                      "de": "Unterhaltung", "fr": "Divertissement", "it": "Intrattenimento", "nl": "Amusement"},
    "PHOTO_AND_VIDEO": {"en": "Photo & Video", "pt": "Foto e vídeo", "es": "Foto y vídeo", "de": "Foto und Video",
                        "fr": "Photo et vidéo", "it": "Foto e video", "nl": "Foto en video"},
    "MEDICAL": {"en": "Medical", "pt": "Medicina", "es": "Medicina", "de": "Medizin", "fr": "Médecine",
                "it": "Medicina", "nl": "Medisch"},
    "REFERENCE": {"en": "Reference", "pt": "Referência", "es": "Consulta", "de": "Nachschlagewerke",
                  "fr": "Référence", "it": "Consultazione", "nl": "Naslag"},
    "BOOKS": {"en": "Books", "pt": "Livros", "es": "Libros", "de": "Bücher", "fr": "Livres", "it": "Libri", "nl": "Boeken"},
    "GAMES": {"en": "Games", "pt": "Jogos", "es": "Juegos", "de": "Spiele", "fr": "Jeux", "it": "Giochi", "nl": "Games"},
    "BUSINESS": {"en": "Business", "pt": "Negócios", "es": "Empresa", "de": "Business", "fr": "Économie et entreprise",
                 "it": "Economia", "nl": "Zakelijk"},
    "TRAVEL": {"en": "Travel", "pt": "Viagem", "es": "Viajes", "de": "Reisen", "fr": "Voyages", "it": "Viaggi", "nl": "Reizen"},
    "SPORTS": {"en": "Sports", "pt": "Esportes", "es": "Deportes", "de": "Sport", "fr": "Sports", "it": "Sport", "nl": "Sport"},
    "MUSIC": {"en": "Music", "pt": "Música", "es": "Música", "de": "Musik", "fr": "Musique", "it": "Musica", "nl": "Muziek"},
    "FOOD_AND_DRINK": {"en": "Food & Drink", "pt": "Comida e bebida", "es": "Comida y bebida", "de": "Essen und Trinken",
                       "fr": "Cuisine et boissons", "it": "Cibi e bevande", "nl": "Eten en drinken"},
    "SOCIAL_NETWORKING": {"en": "Social Networking", "pt": "Redes sociais", "es": "Redes sociales",
                          "de": "Soziale Netze", "fr": "Réseaux sociaux", "it": "Social network", "nl": "Sociale netwerken"},
    "NAVIGATION": {"en": "Navigation", "pt": "Navegação", "es": "Navegación", "de": "Navigation",
                   "fr": "Navigation", "it": "Navigazione", "nl": "Navigatie"},
    "SHOPPING": {"en": "Shopping", "pt": "Compras", "es": "Compras", "de": "Shopping", "fr": "Shopping",
                 "it": "Shopping", "nl": "Winkelen"},
    "WEATHER": {"en": "Weather", "pt": "Tempo", "es": "Tiempo", "de": "Wetter", "fr": "Météo", "it": "Meteo", "nl": "Weer"},
    "NEWS": {"en": "News", "pt": "Notícias", "es": "Noticias", "de": "Nachrichten", "fr": "Actualités", "it": "Notizie", "nl": "Nieuws"},
    "GRAPHICS_AND_DESIGN": {"en": "Graphics & Design", "pt": "Design gráfico", "es": "Diseño gráfico",
                            "de": "Grafik und Design", "fr": "Graphisme et design", "it": "Grafica e design",
                            "nl": "Grafisch en ontwerp"},
    "DEVELOPER_TOOLS": {"en": "Developer Tools", "pt": "Ferramentas de desenvolvedor",
                        "es": "Herramientas para desarrolladores", "de": "Entwickler-Tools",
                        "fr": "Outils de développement", "it": "Strumenti per sviluppatori", "nl": "Ontwikkelaarstools"},
}

LATIN_RX = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ]")  # Basic + Latin-1/Ext-A/B + Ext Additional (vi)
NO_SPACE_SCRIPTS = ("CJK", "HIRAGANA", "KATAKANA", "HANGUL", "THAI")


# MARK: - Text helpers

def fold(text: str) -> str:
    nfd = unicodedata.normalize("NFD", (text or "").lower())
    return unicodedata.normalize("NFC", "".join(c for c in nfd if not unicodedata.combining(c)))


WORD_SPLIT = re.compile(r"[\s,.;:!?&/|·・｜、，。\-–—()\[\]{}\"'«»“”‘’+*#%@=<>~]+")


def words(text: str) -> list[str]:
    """Split on whitespace/punctuation only — never on combining marks (Devanagari, Thai)."""
    return [w for w in WORD_SPLIT.split((text or "").lower()) if w and not w.isdigit()]


def is_latin(token: str) -> bool:
    letters = [c for c in token if c.isalpha()]
    return bool(letters) and all(LATIN_RX.match(c) for c in letters)


def is_no_space_script(token: str) -> bool:
    for c in token:
        if c.isalpha():
            name = unicodedata.name(c, "")
            if any(s in name for s in NO_SPACE_SCRIPTS):
                return True
    return False


# Regra 5 / LEARNINGS #108 (medido 01/10/2026): "keyword sem acento" só vale onde o usuário
# digita sem acento e a loja dobra as duas grafias — pt, es, fr. Em de/sv/fi/tr/pl/cs/hu
# a letra com diacrítico é do alfabeto (tirar custa posição) e em da/no tirar ø/æ quebra
# o alcance. ñ é letra do espanhol ("año" ≠ "ano"), nunca é tirado.
ACCENT_RULE_LANGS = {"pt", "es", "fr"}
ACCENT_KEEP = set("ñÑ")


def has_accent(token: str) -> bool:
    return any(unicodedata.combining(c)
               for ch in token if ch not in ACCENT_KEEP
               for c in unicodedata.normalize("NFD", ch))


def accent_rule_applies(locale: str) -> bool:
    return locale.split("-")[0].lower() in ACCENT_RULE_LANGS


def kw_tokens(value: str) -> list[str]:
    return [t.strip() for t in value.split(",") if t.strip()]


def lang_of(locale: str) -> str:
    return locale.split("-")[0]


# MARK: - Inputs

def read_fields(locale_dir: Path) -> dict:
    out = {}
    for name in FIELD_FILES:
        f = locale_dir / f"{name}.txt"
        if f.exists():
            out[name] = f.read_text(encoding="utf-8").strip()
    return out


def load_brands(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("brands", {})
    except (OSError, ValueError):
        return {}


REQUIRED_EXCEPTION_FIELDS = ("term", "locales", "approved_by", "date", "reason")


def load_exceptions(path: Path) -> tuple[list[dict], list[str]]:
    """(valid entries, problems). An entry missing any of the 5 fields is ignored."""
    if not path.exists():
        return [], []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], [f"{path.name} ilegível ({exc}) — nenhuma exceção aplicada"]
    entries = raw.get("exceptions", []) if isinstance(raw, dict) else raw
    valid, problems = [], []
    for i, e in enumerate(entries if isinstance(entries, list) else []):
        missing = [k for k in REQUIRED_EXCEPTION_FIELDS if not (isinstance(e, dict) and e.get(k))]
        if missing:
            problems.append(f"{path.name}[{i}] ({(e or {}).get('term', '?') if isinstance(e, dict) else '?'}) "
                            f"sem {', '.join(missing)} — ignorada")
        else:
            valid.append(e)
    return valid, problems


def exception_for(exceptions: list[dict], term: str, locale: str) -> dict | None:
    for e in exceptions:
        if fold(e["term"]) != fold(term):
            continue
        locs = e["locales"]
        if locs == "*" or (isinstance(locs, list) and locale in locs):
            return e
    return None


def load_categories(app_json: Path) -> list[str]:
    try:
        data = json.loads(app_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for key in ("primaryCategory", "secondaryCategory"):
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("id") or value.get("name")
        if value:
            out.append(str(value).upper())
    return out


def category_words(categories: list[str], locale: str) -> set[str]:
    out: set[str] = set()
    for cat in categories:
        names = CATEGORY_NAMES.get(cat)
        name = (names.get(lang_of(locale)) or names.get("en")) if names else cat.replace("_", " ")
        out |= {fold(w) for w in words(name) if fold(w) not in STOPWORDS and len(w) > 1}
    return out


MEASURED_VOLUME = {"apple-official", "apple-below-cutoff", "apple-ads-search-terms"}


def research_corpus(research: Path, locale: str) -> tuple[str, int]:
    """Folded text of the MEASURED research sources of the locale's store. (text, file count).

    Counts as evidence: the Astro pull (astro_<store>*.json), candidates/current pool CSVs,
    apple_popularity_<locale>_*.json rows Apple answered (official or below cutoff),
    serp_top10/keyword_gap of the store, and long-tail rows whose `Volume Source` is measured.
    Does NOT count: term_fit/serp_winnability (they copy the upstream list), and long tails
    without a measured Volume Source — a "natural query" the miner composed and never measured
    is not research (F22: `faste`, `παγια`, `dagliga` came only from such rows).
    """
    import csv as _csv
    store = LOCALE_STORE.get(locale, lang_of(locale))
    chunks: list[str] = []
    files: set[Path] = set()

    def take(pattern: str) -> list[Path]:
        return [p for p in sorted(research.glob(pattern)) if p.is_file() and p not in files]

    for pattern in (f"astro_{store}.json", f"astro_{store}_*.json", f"candidates_{store}*.csv",
                    f"current_pool_{store}*.csv", f"serp_top10_{store}*.json", f"keyword_gap_{store}*.csv"):
        for path in take(pattern):
            try:
                chunks.append(path.read_text(encoding="utf-8"))
                files.add(path)
            except (OSError, UnicodeDecodeError):
                continue
    for path in take(f"apple_popularity_{locale}_*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        files.add(path)
        chunks.extend(k.get("keyword", "") for k in data.get("keywords", [])
                      if k.get("volume_source") in ("apple-official", "apple-below-cutoff"))
    for path in take(f"longtails_{store}*.csv"):
        try:
            with path.open(encoding="utf-8", newline="") as fh:
                reader = _csv.DictReader(fh)
                if "Volume Source" not in (reader.fieldnames or []):
                    continue
                files.add(path)
                for row in reader:
                    if (row.get("Volume Source") or "").strip() in MEASURED_VOLUME:
                        chunks.append(row.get("Long Tail") or "")
        except (OSError, UnicodeDecodeError, _csv.Error):
            continue
    return fold("\n".join(chunks)), len(files)


def in_corpus(token: str, corpus: str) -> bool:
    t = fold(token)
    if not t:
        return True
    if is_no_space_script(t):
        return t in corpus
    return re.search(r"(?<![^\W_])" + re.escape(t) + r"(?![^\W_])", corpus) is not None


# MARK: - Checks

def check_locale(locale: str, fields: dict, live: dict, ctx: dict) -> list[dict]:
    issues: list[dict] = []

    def add(severity, code, message):
        issues.append({"locale": locale, "severity": severity, "code": code, "message": message})

    for field, value in fields.items():
        limit = LIMITS.get(field)
        if limit and len(value) > limit:
            add("BLOCKER", "length", f"{field}: {len(value)} > {limit} chars")

    name = fields.get("name", live.get("name", ""))
    subtitle = fields.get("subtitle", live.get("subtitle", ""))
    ctx_words = {fold(w) for w in words(f"{name} {subtitle}")}

    # Trademark: name/subtitle/keywords (n-grams up to 3 words).
    brand_hits = []
    for field in ("name", "subtitle", "keywords"):
        text = fields.get(field)
        if not text:
            continue
        chunks = kw_tokens(text) if field == "keywords" else [text]
        for chunk in chunks:
            ws = [fold(w) for w in words(chunk)]
            grams = {" ".join(ws[i:i + n]) for n in (1, 2, 3) for i in range(len(ws) - n + 1)}
            for brand in sorted(grams & set(ctx["brands"])):
                brand_hits.append((field, brand))
    for field, brand in sorted(set(brand_hits)):
        info = ctx["brands"][brand]
        exc = exception_for(ctx["exceptions"], brand, locale)
        owner = f"{info.get('app')}/{info.get('developer')}"
        if exc:
            add("WARN", "trademark-approved", f"{field}: '{brand}' ({owner}) — aprovado por "
                f"{exc['approved_by']} em {exc['date']}: {exc['reason']}")
        else:
            add("BLOCKER", "trademark", f"{field}: '{brand}' é marca de terceiro ({owner}; 5.2.1/5.2.5). "
                "Tirar, ou registrar a decisão do João em aso-pipeline/brand_exceptions.json")

    sub = fields.get("subtitle")
    if sub and name:
        name_words = {fold(w) for w in words(name) if len(w) > 2 and fold(w) not in STOPWORDS}
        dups = sorted({w for w in words(sub) if fold(w) in name_words})
        if dups:
            add("WARN", "subtitle-dup", f"subtitle repete palavra do name: {dups}")

    kw = fields.get("keywords")
    if kw is None:
        return issues
    if not kw:
        add("BLOCKER", "format", "keywords vazio")
        return issues
    if kw != kw.strip() or re.search(r",\s", kw) or re.search(r"\s,", kw):
        add("BLOCKER", "format", "keywords com espaço junto da vírgula ou nas pontas ('a,b', não 'a, b')")
    tokens = kw_tokens(kw)
    upper = [t for t in tokens if t != t.lower()]
    if upper:
        add("BLOCKER", "format", f"keywords com maiúscula: {upper}")
    stop = [t for t in tokens if t.lower() in STOPWORDS]
    if stop:
        add("BLOCKER", "stopword", f"stopword no keywords (a Apple ignora): {stop}")
    app_tok = [t for t in tokens if APP_WORDS & {fold(w) for w in words(t)}]
    if app_tok:
        add("BLOCKER", "app-token", f"token com 'app' (regra 5 do composer): {app_tok}")

    seen: dict[str, str] = {}
    dups = []
    for t in tokens:
        f = fold(t)
        if f in seen:
            dups.append(f"{seen[f]}={t}" if seen[f] != t else t)
        seen.setdefault(f, t)
    if dups:
        add("BLOCKER", "dup", f"token repetido no keywords (acento conta como o mesmo): {dups}")
    ctx_dups = [t for t in tokens if (tw := [fold(w) for w in words(t)]) and all(w in ctx_words for w in tw)]
    if ctx_dups:
        add("BLOCKER", "dup", f"token já está no name/subtitle deste locale (desperdício): {ctx_dups}")

    cat = ctx["category_words"](locale)
    cat_dups = [t for t in tokens if fold(t) in cat]
    if cat_dups:
        add("WARN", "category-dup", f"token é palavra da categoria do app (já indexada): {cat_dups}")

    short = [t for t in tokens if is_latin(t) and len(t) <= 2 and not t.isdigit()]
    if short:
        add("WARN", "short-token", f"token de 1-2 letras (truncado?): {short}")

    # New = carries at least one word that is not live in this locale (keywords, name or
    # subtitle). Regrouping live words ("tiết,kiệm" -> "tiết kiệm") is not a new bet.
    live_tokens = {fold(t) for t in kw_tokens(live.get("keywords", ""))}
    live_words = {fold(w) for w in words(f"{live.get('name', '')} {live.get('subtitle', '')} "
                                          f"{live.get('keywords', '')}")}
    new = [t for t in tokens if fold(t) not in live_tokens
           and not all(fold(w) in live_words for w in words(t))]
    override = (ctx.get("rebuild_overrides") or {}).get(locale)
    if len(new) > MAX_NEW_BETS and override:
        add("WARN", "rebuild-approved", f"{len(new)} tokens novos > {MAX_NEW_BETS}, liberado por reconstrução "
            f"aprovada ({override['approved_by']}, {override['date']}): {override['reason']}")
    elif len(new) > MAX_NEW_BETS:
        add("BLOCKER", "too-many-new", f"{len(new)} tokens novos > {MAX_NEW_BETS} (regra 3 do composer): {new}")
    corpus, n_files = ctx["corpus"](locale)
    missing = [t for t in new if not in_corpus(t, corpus)]
    if missing:
        where = (f"{n_files} arquivo(s) de pesquisa do store {LOCALE_STORE.get(locale, '?')}" if n_files
                 else f"nenhum arquivo de pesquisa do store {LOCALE_STORE.get(locale, '?')}")
        add("BLOCKER", "term-not-in-research", f"token novo sem fonte medida em {where} "
            f"(astro, candidates, pool, apple_popularity, serp_top10, long tail com Volume Source medido): {missing}")
    accented = [t for t in new if accent_rule_applies(locale) and is_latin(t) and has_accent(t)]
    if accented:
        add("WARN", "accent", f"token novo com acento (regra 5: escrever sem acento): {accented}")
    return issues


# MARK: - Main

REBUILD_FIELDS = ("approved_by", "date", "reason")


def load_rebuild_overrides(iter_dir: Path) -> tuple[dict, list[str]]:
    """{locale: override} from meta.json > rebuild_overrides. Lifts ONLY the new-bets ceiling."""
    meta_path = iter_dir / "meta.json"
    if not meta_path.exists():
        return {}, []
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8")).get("rebuild_overrides") or {}
    except (OSError, ValueError) as exc:
        return {}, [f"meta.json ilegível ({exc}) — nenhum override aplicado"]
    valid, problems = {}, []
    for loc, o in (raw.items() if isinstance(raw, dict) else []):
        missing = [k for k in REBUILD_FIELDS if not (isinstance(o, dict) and o.get(k))]
        if missing:
            problems.append(f"rebuild_overrides.{loc} sem {', '.join(missing)} — ignorado (teto de 3 vale)")
        else:
            valid[loc] = o
    return valid, problems


def validate(iter_dir: Path, current: Path, app_json: Path, exceptions_path: Path, brands_path: Path) -> dict:
    proposed = iter_dir / "proposed" / "metadata"
    research = iter_dir / "research"
    exceptions, exc_problems = load_exceptions(exceptions_path)
    categories = load_categories(app_json)
    corpus_cache: dict[str, tuple[str, int]] = {}

    overrides, ovr_problems = load_rebuild_overrides(iter_dir)
    ctx = {
        "brands": {fold(k): v for k, v in load_brands(brands_path).items()},
        "exceptions": exceptions,
        "rebuild_overrides": overrides,
        "category_words": lambda loc: category_words(categories, loc),
        "corpus": lambda loc: corpus_cache.setdefault(loc, research_corpus(research, loc)),
    }
    issues: list[dict] = [{"locale": "*", "severity": "WARN", "code": "brand-exception-invalid", "message": p}
                          for p in exc_problems]
    issues += [{"locale": "*", "severity": "WARN", "code": "rebuild-override-invalid", "message": p}
               for p in ovr_problems]
    locales = []
    for locale_dir in sorted(p for p in proposed.iterdir() if p.is_dir()):
        loc = locale_dir.name
        if loc not in KNOWN_LOCALES:
            if LOCALE_SHAPE.match(loc):
                issues.append({"locale": loc, "severity": "WARN", "code": "unknown-locale",
                               "message": f"'{loc}' tem forma de locale mas não está na lista conhecida — conferir na ASC"})
            else:
                issues.append({"locale": loc, "severity": "BLOCKER", "code": "not-a-locale",
                               "message": f"'{loc}' não é locale da App Store; variante vai em proposed/variants/{loc}/"})
                continue
        locales.append(loc)
        live = read_fields(current / loc) if current else {}
        issues.extend(check_locale(loc, read_fields(locale_dir), live, ctx))
    blockers = [i for i in issues if i["severity"] == "BLOCKER"]
    return {"iter": str(iter_dir), "locales": locales, "categories": categories, "ok": not blockers,
            "blockers": blockers, "warnings": [i for i in issues if i["severity"] == "WARN"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Pre-deploy gate for proposed/metadata/.")
    ap.add_argument("iter_dir")
    ap.add_argument("--current", help="live metadata dir (default: <pipeline>/current/metadata)")
    ap.add_argument("--app-json", help="default: <pipeline>/current/asc_app.json")
    ap.add_argument("--brand-exceptions", help="default: <pipeline>/brand_exceptions.json")
    ap.add_argument("--brands", default=str(DEFAULT_BRANDS))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    iter_dir = Path(args.iter_dir).resolve()
    if not (iter_dir / "proposed" / "metadata").is_dir():
        print(f"{iter_dir}/proposed/metadata não existe", file=sys.stderr)
        return 1
    pipeline = iter_dir.parent.parent
    report = validate(
        iter_dir,
        Path(args.current) if args.current else pipeline / "current" / "metadata",
        Path(args.app_json) if args.app_json else pipeline / "current" / "asc_app.json",
        Path(args.brand_exceptions) if args.brand_exceptions else pipeline / "brand_exceptions.json",
        Path(args.brands),
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for i in report["blockers"] + report["warnings"]:
            print(f"[{i['severity']} {i['code']}] {i['locale']}: {i['message']}")
        print(f"\n{len(report['locales'])} locales · {len(report['blockers'])} BLOCKER · "
              f"{len(report['warnings'])} WARN" + ("" if report["categories"] else
                                                   " · sem current/asc_app.json: category-dup não checado"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

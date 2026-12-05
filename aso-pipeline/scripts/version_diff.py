#!/usr/bin/env python3
"""
version_diff.py — what existed in the previous App Store version and is gone (or
changed) in the new one, per locale and field.

Why: POST /v1/appStoreVersions does NOT inherit promotionalText. On 01/10/2026 a
new version lost the promo in 16 locales and the verifier said "0 divergences",
because it only compared what was PATCHed (F27/F30). Run this BEFORE the first
PATCH (copy the inheritance) and again in the verifier (a field nobody touched
that changed = FAIL).

Offline:
    python3 version_diff.py --prev prev.json --next next.json [--touched name,subtitle,keywords] [--json]
Online (GET only):
    python3 version_diff.py --app-id N --prev live --next editable [--platform IOS] [--json]

Inputs accepted offline: an ASC `appStoreVersionLocalizations` document
({"data":[{"attributes":{locale,...}}]}), a {locale:{field:value}} map, the
deployer's pre-deploy snapshot ({"version_locs":…,"info_locs":…}), or a
directory of <locale>/<field>.txt (current/metadata, proposed/).

Output (--json):
    regressions      {field: [locales]}  had text in prev, empty/null in next
    missing_locales  [locales]           locale present in prev, absent in next
    whats_new_empty  [locales]           whatsNew empty in next (per-version field, not a regression)
    changed          {field: [locales]}  value differs (both non-empty)
    untouched_changed {field: [locales]} changed or regressed in a field NOT in --touched
    restore          {locale: {field: prev value}}  what to copy before the first PATCH

Exit: 0 = no regression · 1 = regression / untouched change · 2 = could not read (never 0).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KEY_ID = os.getenv("APP_STORE_CONNECT_KEY_ID", "67JG58Q6XH")
ISSUER_ID = os.getenv("APP_STORE_CONNECT_ISSUER_ID", "98c49316-b223-4d64-955d-b55ae76ab9d2")
KEY_PATH = os.path.expanduser(os.getenv("APP_STORE_CONNECT_KEY_PATH",
                                        "~/Documents/GambitStudio/_GambitStudio/keys/asc_api_key.p8"))

# Fields that a new version is expected to carry over. whatsNew is per version.
CARRIED = ("name", "subtitle", "keywords", "description", "promotionalText", "marketingUrl", "supportUrl")
PER_VERSION = ("whatsNew",)
FILE_FIELDS = {
    "name.txt": "name", "subtitle.txt": "subtitle", "keywords.txt": "keywords",
    "description.txt": "description", "promotional_text.txt": "promotionalText",
    "whats_new.txt": "whatsNew", "release_notes.txt": "whatsNew",
    "marketing_url.txt": "marketingUrl", "support_url.txt": "supportUrl",
}
ASC_LOCALES = {
    "ar-SA", "ca", "zh-Hans", "zh-Hant", "hr", "cs", "da", "nl-NL", "en-AU", "en-CA",
    "en-GB", "en-US", "fi", "fr-FR", "fr-CA", "de-DE", "el", "he", "hi", "hu", "id",
    "it", "ja", "ko", "ms", "no", "pl", "pt-BR", "pt-PT", "ro", "ru", "sk", "es-MX",
    "es-ES", "sv", "th", "tr", "uk", "vi",
}
EDITABLE_STATES = ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED",
                   "WAITING_FOR_REVIEW", "IN_REVIEW", "INVALID_BINARY")


class ReadError(RuntimeError):
    pass


# ---------------------------------------------------------------- loading

def _from_dir(root: Path) -> dict:
    roots = [root / s for s in ("metadata", "listing") if (root / s).is_dir()] or [root]
    out: dict = {}
    for base in roots:
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            if d.name not in ASC_LOCALES:   # variants (pt-BR__x) are not a version's locale
                continue
            row = out.setdefault(d.name, {})
            for f in d.iterdir():
                fld = FILE_FIELDS.get(f.name)
                if fld:
                    row[fld] = f.read_text(encoding="utf-8").rstrip("\n")
    return out


def normalize(payload) -> dict:
    """Any accepted shape -> {locale: {field: value or ""}}."""
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        return {r["attributes"]["locale"]: dict(r["attributes"]) for r in payload["data"]}
    if isinstance(payload, dict) and "version_locs" in payload:
        rows = {k: dict(v) for k, v in payload["version_locs"].items()}
        for loc, info in (payload.get("info_locs") or {}).items():
            rows.setdefault(loc, {}).update({k: info.get(k) for k in ("name", "subtitle") if k in info})
        return rows
    if isinstance(payload, dict) and payload and all(isinstance(v, dict) for v in payload.values()):
        return {k: dict(v) for k, v in payload.items()}
    raise ReadError("formato desconhecido (esperado documento da ASC, mapa por locale ou snapshot)")


def load(path: str) -> tuple[dict, str]:
    p = Path(path).expanduser()
    if p.is_dir():
        rows = _from_dir(p)
        if not rows:
            raise ReadError(f"nenhum locale em {p}")
        return rows, str(p)
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReadError(f"{p}: {exc}") from exc
    label = str(p)
    if isinstance(payload, dict) and isinstance(payload.get("meta"), dict):
        label = f"{payload['meta'].get('versionString', '?')} ({p.name})"
    return normalize(payload), label


# ---------------------------------------------------------------- online (GET only)

def _token() -> str:
    import jwt

    now = int(time.time())
    return jwt.encode({"iss": ISSUER_ID, "iat": now, "exp": now + 1200, "aud": "appstoreconnect-v1"},
                      open(KEY_PATH).read(), algorithm="ES256", headers={"kid": KEY_ID, "typ": "JWT"})


def api_get(path: str) -> dict:
    last = None
    for attempt in range(4):
        req = urllib.request.Request(f"https://api.appstoreconnect.apple.com{path}",
                                     headers={"Authorization": f"Bearer {_token()}"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            if exc.code not in (401, 429, 500, 502, 503, 504):
                break
        except urllib.error.URLError as exc:
            last = str(exc)
        time.sleep(2 ** attempt)
    raise ReadError(f"{path.split('?')[0]} -> {last}")


def load_online(app_id: str, which: str, platform: str, get=api_get) -> tuple[dict, str]:
    versions = get(f"/v1/apps/{app_id}/appStoreVersions?filter[platform]={platform}&limit=50").get("data", [])
    versions = [v for v in versions if v["attributes"].get("platform") == platform]
    if which == "live":
        v = next((x for x in versions if x["attributes"].get("appStoreState") == "READY_FOR_SALE"), None)
    elif which == "editable":
        v = next((x for x in versions if x["attributes"].get("appStoreState") in EDITABLE_STATES), None)
    else:
        v = next((x for x in versions if x["id"] == which), None)
    if v is None:
        raise ReadError(f"versão {platform} '{which}' não encontrada")
    doc = get(f"/v1/appStoreVersions/{v['id']}/appStoreVersionLocalizations?limit=200")
    a = v["attributes"]
    return normalize(doc), f"{platform} {a.get('versionString')} ({a.get('appStoreState')})"


# ---------------------------------------------------------------- diff

def _val(rows: dict, loc: str, fld: str) -> str:
    return ((rows.get(loc) or {}).get(fld) or "").strip()


def diff(prev: dict, nxt: dict, touched: set | None = None) -> dict:
    regressions: dict = {}
    changed: dict = {}
    restore: dict = {}
    missing = sorted(set(prev) - set(nxt))
    for loc in sorted(set(prev) & set(nxt)):
        for fld in CARRIED:
            if fld not in (prev.get(loc) or {}):
                continue
            before, after = _val(prev, loc, fld), _val(nxt, loc, fld)
            if before and not after:
                regressions.setdefault(fld, []).append(loc)
                restore.setdefault(loc, {})[fld] = prev[loc][fld]
            elif before and after and before != after:
                changed.setdefault(fld, []).append(loc)
    whats_new_empty = sorted(loc for loc in nxt if "whatsNew" in nxt[loc] and not _val(nxt, loc, "whatsNew"))
    out = {
        "regressions": regressions,
        "missing_locales": missing,
        "whats_new_empty": whats_new_empty,
        "changed": changed,
        "restore": restore,
    }
    if touched is not None:
        untouched: dict = {}
        for group in (regressions, changed):
            for fld, locs in group.items():
                if fld not in touched:
                    untouched.setdefault(fld, []).extend(locs)
        out["untouched_changed"] = {k: sorted(set(v)) for k, v in untouched.items()}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Diff de metadata entre duas versões da App Store (por locale e campo)")
    ap.add_argument("--prev", required=True, help="arquivo/diretório, ou online: live|<version id>")
    ap.add_argument("--next", required=True, help="arquivo/diretório, ou online: editable|<version id>")
    ap.add_argument("--app-id", help="modo online (GET)")
    ap.add_argument("--platform", default="IOS", help="IOS|MAC_OS — nunca sem filtro (LEARNINGS #85b)")
    ap.add_argument("--touched", help="campos que o deploy mexeu (ex.: name,subtitle,keywords)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    touched = {t.strip() for t in args.touched.split(",")} if args.touched else None
    try:
        if args.app_id:
            prev, prev_label = load_online(args.app_id, args.prev, args.platform)
            nxt, next_label = load_online(args.app_id, args.next, args.platform)
        else:
            prev, prev_label = load(args.prev)
            nxt, next_label = load(args.next)
    except ReadError as exc:
        msg = {"ok": False, "unreadable": str(exc)}
        print(json.dumps(msg, ensure_ascii=False) if args.json else f"❌ não consegui ler: {exc}")
        return 2
    out = {"prev": prev_label, "next": next_label, **diff(prev, nxt, touched)}
    bad = bool(out["regressions"] or out["missing_locales"] or out.get("untouched_changed"))
    out["ok"] = not bad
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"prev: {prev_label}\nnext: {next_label}\n")
        for fld, locs in sorted(out["regressions"].items()):
            print(f"❌ {fld} sumiu em {len(locs)} locale(s): {', '.join(locs)}")
        if out["missing_locales"]:
            print(f"❌ locale sumiu: {', '.join(out['missing_locales'])}")
        for fld, locs in sorted((out.get("untouched_changed") or {}).items()):
            print(f"❌ {fld} mudou sem estar em --touched: {', '.join(locs)}")
        if out["whats_new_empty"]:
            print(f"⚠️  whatsNew vazio em {len(out['whats_new_empty'])} locale(s) (bloqueia submissão de update)")
        for fld, locs in sorted(out["changed"].items()):
            print(f"·  {fld} mudou em {len(locs)} locale(s)")
        print("\n✅ nenhuma regressão" if not bad else "\n→ copiar `restore` (--json) ANTES do 1º PATCH")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

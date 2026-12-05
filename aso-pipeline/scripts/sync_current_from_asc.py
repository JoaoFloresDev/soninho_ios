#!/usr/bin/env python3
"""
sync_current_from_asc.py — pulls the LIVE (READY_FOR_SALE) state of ONE platform
from App Store Connect into aso-pipeline/current/:

    current/metadata/<locale>/{name,subtitle,keywords,description,promotional_text,release_notes}.txt
    current/asc_app.json   {app_id, platform, primaryLocale, primaryCategory, secondaryCategory,
                            locales[], live_version{id,versionString,state},
                            editable_version|null, pulled_at}

`current/asc_app.json` is the live truth the coordinator reads in Passo 0 (primary
locale, locales, categories) — never the README (F01).

PLATFORM (LEARNINGS #85b, F08): a universal app returns iOS AND macOS rows from
`GET /v1/apps/{id}/appStoreVersions`, macOS first. Picking "the first READY_FOR_SALE"
mirrored the macOS listing into current/ and a phantom token (`managemen`) crossed
six stages of an iteration. The request always carries `filter[platform]`, and the
rows are filtered again client-side. PLATFORM=MAC_OS (or --platform) syncs the Mac listing.

Usage:
    python3 scripts/sync_current_from_asc.py [--app-id N] [--platform IOS] [--pipeline <aso-pipeline dir>]

GET only. A failed read exits 2 and writes NOTHING (#80b — half a mirror is worse than none).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

KEY_ID = os.getenv("APP_STORE_CONNECT_KEY_ID", "67JG58Q6XH")
ISSUER_ID = os.getenv("APP_STORE_CONNECT_ISSUER_ID", "98c49316-b223-4d64-955d-b55ae76ab9d2")
KEY_PATH = os.path.expanduser(os.getenv("APP_STORE_CONNECT_KEY_PATH",
                                        "~/Documents/GambitStudio/_GambitStudio/keys/asc_api_key.p8"))
APP_ID = os.getenv("APP_ID", "6758740138")
PLATFORM = os.getenv("PLATFORM", "IOS")   # IOS | MAC_OS — never unfiltered (#85b)

PIPELINE = Path(__file__).resolve().parent.parent

FIELD_FILE_MAP = {
    "name": "name.txt",
    "subtitle": "subtitle.txt",
    "keywords": "keywords.txt",
    "description": "description.txt",
    "promotional_text": "promotional_text.txt",
    "release_notes": "release_notes.txt",
}
EDITABLE_STATES = ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED",
                   "WAITING_FOR_REVIEW", "IN_REVIEW", "INVALID_BINARY", "PENDING_DEVELOPER_RELEASE")


class ReadError(RuntimeError):
    """A GET failed: the caller writes nothing and exits 2."""


def make_token() -> str:
    import jwt

    pk = open(KEY_PATH).read()
    n = int(time.time())
    return jwt.encode({"iss": ISSUER_ID, "iat": n, "exp": n + 1200, "aud": "appstoreconnect-v1"},
                      pk, algorithm="ES256", headers={"kid": KEY_ID, "typ": "JWT"})


def api(path: str) -> dict:
    """GET with a fresh token per attempt; retries the transient statuses (#57, #80b)."""
    last = None
    for attempt in range(4):
        req = urllib.request.Request(f"https://api.appstoreconnect.apple.com{path}",
                                     headers={"Authorization": f"Bearer {make_token()}",
                                              "Accept": "application/json"})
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


def versions_path(app_id: str, platform: str) -> str:
    return f"/v1/apps/{app_id}/appStoreVersions?filter[platform]={platform}&limit=50"


def pick_versions(rows: list, platform: str) -> tuple[dict | None, dict | None]:
    """(live, editable) of THIS platform — client-side filter too, in case the API
    ever ignores the query filter."""
    mine = [v for v in rows if v.get("attributes", {}).get("platform") == platform]
    live = next((v for v in mine if v["attributes"].get("appStoreState") == "READY_FOR_SALE"), None)
    editable = next((v for v in mine if v["attributes"].get("appStoreState") in EDITABLE_STATES), None)
    return live, editable


def _vbrief(v: dict | None) -> dict | None:
    if not v:
        return None
    a = v["attributes"]
    return {"id": v["id"], "versionString": a.get("versionString"), "state": a.get("appStoreState")}


def _category(info: dict, key: str) -> str | None:
    data = ((info.get("relationships") or {}).get(key) or {}).get("data")
    return data.get("id") if isinstance(data, dict) else None


def fetch_state(get, app_id: str, platform: str = "IOS") -> dict:
    """Everything sync needs, read before anything is written."""
    app = get(f"/v1/apps/{app_id}").get("data", {}).get("attributes", {})
    live, editable = pick_versions(get(versions_path(app_id, platform)).get("data", []), platform)
    if not live:
        raise ReadError(f"nenhuma versão {platform} READY_FOR_SALE")
    infos = get(f"/v1/apps/{app_id}/appInfos?include=primaryCategory,secondaryCategory").get("data", [])
    live_ai = next((i for i in infos if i["attributes"].get("appStoreState") == "READY_FOR_SALE"), None) \
        or (infos[0] if infos else None)
    if not live_ai:
        raise ReadError("nenhum appInfo")
    ai_locs = get(f"/v1/appInfos/{live_ai['id']}/appInfoLocalizations?limit=200").get("data", [])
    ver_locs = get(f"/v1/appStoreVersions/{live['id']}/appStoreVersionLocalizations?limit=200").get("data", [])
    ai_by = {r["attributes"]["locale"]: r["attributes"] for r in ai_locs}
    ver_by = {r["attributes"]["locale"]: r["attributes"] for r in ver_locs}
    metadata = {}
    for loc in sorted(set(ai_by) | set(ver_by)):
        ai, ver = ai_by.get(loc, {}), ver_by.get(loc, {})
        metadata[loc] = {
            "name": ai.get("name") or "",
            "subtitle": ai.get("subtitle") or "",
            "keywords": ver.get("keywords") or "",
            "description": ver.get("description") or "",
            "promotional_text": ver.get("promotionalText") or "",
            "release_notes": ver.get("whatsNew") or "",
        }
    asc_app = {
        "app_id": str(app_id),
        "platform": platform,
        "primaryLocale": app.get("primaryLocale"),
        "primaryCategory": _category(live_ai, "primaryCategory"),
        "secondaryCategory": _category(live_ai, "secondaryCategory"),
        "locales": sorted(ver_by),
        "live_version": _vbrief(live),
        "editable_version": _vbrief(editable),
        "pulled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return {"asc_app": asc_app, "metadata": metadata}


def write_current(state: dict, pipeline: Path) -> None:
    meta_root = pipeline / "current" / "metadata"
    for loc, fields in sorted(state["metadata"].items()):
        d = meta_root / loc
        d.mkdir(parents=True, exist_ok=True)
        for fld, fname in FIELD_FILE_MAP.items():
            value = fields.get(fld) or ""
            (d / fname).write_text(value + ("\n" if value and not value.endswith("\n") else ""), encoding="utf-8")
    (pipeline / "current" / "asc_app.json").write_text(
        json.dumps(state["asc_app"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Espelha a listagem LIVE de uma plataforma em current/")
    ap.add_argument("--app-id", default=APP_ID)
    ap.add_argument("--platform", default=PLATFORM, choices=("IOS", "MAC_OS"))
    ap.add_argument("--pipeline", default=str(PIPELINE), help="diretório aso-pipeline (default: o deste script)")
    args = ap.parse_args(argv)
    if not args.app_id or args.app_id.startswith("__"):
        print("❌ APP_ID não configurado (passe --app-id ou rode o init.sh)", file=sys.stderr)
        return 2
    try:
        state = fetch_state(api, args.app_id, args.platform)
    except (ReadError, KeyError, OSError) as exc:
        print(f"❌ não consegui ler a ASC: {exc} — nada foi escrito", file=sys.stderr)
        return 2
    write_current(state, Path(args.pipeline))
    a = state["asc_app"]
    print(f"🎯 {a['platform']} live {a['live_version']['versionString']} · primário {a['primaryLocale']} · "
          f"{a['primaryCategory']}/{a['secondaryCategory']} · {len(state['metadata'])} locales")
    if a["editable_version"]:
        print(f"   editável: {a['editable_version']['versionString']} ({a['editable_version']['state']})")
    print("✅ current/metadata/ + current/asc_app.json espelham a ASC")
    return 0


if __name__ == "__main__":
    sys.exit(main())

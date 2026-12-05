#!/usr/bin/env python3
"""Tests for sync_current_from_asc.py / verify_current.py (F01, F08, F10).

The versions payload is the REAL order the ASC returned for a universal app on
01/10/2026 (ids kept, app id replaced): an editable iOS row, then EIGHT macOS
READY_FOR_SALE rows, then the live iOS. "First READY_FOR_SALE" = the Mac listing.

    python3 test_sync_current.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sync_current_from_asc as sync  # noqa: E402
import verify_current as verify  # noqa: E402

APP = "1234567890"


def _v(i, platform, version, state):
    return {"id": i, "attributes": {"platform": platform, "versionString": version, "appStoreState": state}}


VERSIONS = {"data": [
    _v("61e6fb32-27fc-41d2-aa6f-4cdb75e19a99", "IOS", "45.4.0", "PREPARE_FOR_SUBMISSION"),
    _v("f43c176d-3cbb-49e8-a318-3c3ca8e94f59", "MAC_OS", "45.4.0", "READY_FOR_SALE"),
    _v("d42087b5-7047-4401-8b4e-98e66fda38ab", "MAC_OS", "45.0", "READY_FOR_SALE"),
    _v("35b25733-4362-43f8-964b-facd58558f60", "MAC_OS", "3.3.0", "READY_FOR_SALE"),
    _v("24b86e50-77e3-48cb-a581-033f9dba4eb1", "MAC_OS", "3.2.0", "READY_FOR_SALE"),
    _v("af30f4b0-f211-43ab-8736-fd1983a154c0", "MAC_OS", "3.1", "READY_FOR_SALE"),
    _v("bb6dffee-4284-4864-b4ff-9b831d68c1ba", "MAC_OS", "3.0", "READY_FOR_SALE"),
    _v("0b6b3bed-6e30-4494-b670-4c19f951d439", "MAC_OS", "2.0", "READY_FOR_SALE"),
    _v("c6092767-4705-4b9d-9e48-bacdf6dd1bda", "MAC_OS", "1.0", "READY_FOR_SALE"),
    _v("137699c4-7e96-4abc-9b9a-77723dd65cf0", "IOS", "45.3.1", "READY_FOR_SALE"),
    _v("4ca2f89a-7539-4cfc-9daf-e75dd0178a30", "IOS", "45.2.0", "READY_FOR_SALE"),
]}
APP_INFOS = {"data": [
    {"id": "1c8c1360-a462-4f4e-a450-ae5eac0cbe52", "attributes": {"appStoreState": "READY_FOR_SALE"},
     "relationships": {"primaryCategory": {"data": {"type": "appCategories", "id": "FINANCE"}},
                       "secondaryCategory": {"data": {"type": "appCategories", "id": "UTILITIES"}}}},
    {"id": "cbd87354-2689-488b-8ebf-90570f942631", "attributes": {"appStoreState": "PREPARE_FOR_SUBMISSION"},
     "relationships": {"primaryCategory": {"data": {"type": "appCategories", "id": "FINANCE"}},
                       "secondaryCategory": {"data": {"type": "appCategories", "id": "UTILITIES"}}}},
]}
IOS_LIVE_LOCS = {"data": [
    {"attributes": {"locale": "en-US", "keywords": "finance,budget", "description": "iOS text",
                    "promotionalText": "promo", "whatsNew": "fixes"}},
    {"attributes": {"locale": "de-DE", "keywords": "haushaltsbuch", "description": "iOS Text",
                    "promotionalText": None, "whatsNew": "Fehler"}},
]}
MAC_LOCS = {"data": [{"attributes": {"locale": "en-US", "keywords": "managemen,mac only", "description": "Mac text"}}]}
AI_LOCS = {"data": [
    {"attributes": {"locale": "en-US", "name": "<APP>: Finances", "subtitle": "Easy"}},
    {"attributes": {"locale": "de-DE", "name": "<APP> - Haushaltsbuch", "subtitle": "Budget"}},
]}

FAILS: list = []


def check(name, cond, detail=""):
    print(f"[{'ok' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def fake_api(calls, fail=None):
    def get(path):
        calls.append(path)
        if fail and fail in path:
            raise sync.ReadError(f"{path} -> HTTP 500")
        if path == f"/v1/apps/{APP}":
            return {"data": {"attributes": {"primaryLocale": "en-US"}}}
        if "/appStoreVersions?" in path:
            return VERSIONS  # simulates an API that ignores the query filter: MAC_OS rows come back
        if "/appInfos?" in path:
            return APP_INFOS
        if "/appInfoLocalizations" in path:
            return AI_LOCS
        if "/appStoreVersions/137699c4" in path:
            return IOS_LIVE_LOCS
        if "/appStoreVersions/f43c176d" in path:
            return MAC_LOCS
        raise AssertionError(path)
    return get


def test_ios_chosen_with_macos_first():
    calls = []
    state = sync.fetch_state(fake_api(calls), APP, "IOS")
    a = state["asc_app"]
    check("pede com filter[platform]=IOS", any("filter[platform]=IOS" in c for c in calls), calls[:2])
    check("live = IOS 45.3.1, não o MAC_OS 45.4.0 que vem primeiro", a["live_version"]["versionString"] == "45.3.1"
          and a["live_version"]["id"].startswith("137699c4"), a["live_version"])
    check("nunca leu as localizations do Mac", not any("f43c176d" in c for c in calls))
    check("editable = IOS 45.4.0", (a["editable_version"] or {}).get("versionString") == "45.4.0")
    check("keyword fantasma do Mac (`managemen`) não entra", "managemen" not in state["metadata"]["en-US"]["keywords"])


def test_asc_app_contract():
    state = sync.fetch_state(fake_api([]), APP, "IOS")
    a = state["asc_app"]
    keys = {"app_id", "platform", "primaryLocale", "primaryCategory", "secondaryCategory", "locales",
            "live_version", "editable_version", "pulled_at"}
    check("asc_app.json tem o contrato do DESIGN", keys <= set(a), sorted(keys - set(a)))
    check("platform/primaryLocale/categorias/locales corretos",
          a["platform"] == "IOS" and a["primaryLocale"] == "en-US" and a["primaryCategory"] == "FINANCE"
          and a["secondaryCategory"] == "UTILITIES" and a["locales"] == ["de-DE", "en-US"], a)


def test_write_current():
    with tempfile.TemporaryDirectory() as tmp:
        state = sync.fetch_state(fake_api([]), APP, "IOS")
        sync.write_current(state, Path(tmp))
        written = json.loads((Path(tmp) / "current/asc_app.json").read_text())
        check("current/asc_app.json gravado", written["platform"] == "IOS")
        check("current/metadata/<locale>/*.txt gravado",
              (Path(tmp) / "current/metadata/en-US/name.txt").read_text().strip() == "<APP>: Finances")
        check("verify: current recém-gravado bate com a live (exit 0)", verify.compare(state, Path(tmp)) == 0)
        (Path(tmp) / "current/metadata/en-US/keywords.txt").write_text("managemen\n")
        check("verify: keyword divergente → exit 1", verify.compare(state, Path(tmp)) == 1)


def test_macos_on_request():
    state = sync.fetch_state(fake_api([]), APP, "MAC_OS")
    check("--platform MAC_OS sincroniza a listagem do Mac de propósito",
          state["asc_app"]["platform"] == "MAC_OS" and state["metadata"]["en-US"]["keywords"].startswith("managemen"))


def test_read_failure_writes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        try:
            sync.fetch_state(fake_api([], fail="appInfoLocalizations"), APP, "IOS")
            raised = False
        except sync.ReadError:
            raised = True
        check("falha de leitura levanta (vira exit 2), nada gravado (#80b)",
              raised and not (Path(tmp) / "current").exists())


def test_cli_surface():
    out = subprocess.run([sys.executable, str(HERE / "verify_current.py"), "--help"], capture_output=True, text=True)
    check("verify_current.py --help documenta --pull (F10)", "--pull" in out.stdout)
    code = subprocess.run([sys.executable, str(HERE / "sync_current_from_asc.py"), "--app-id", "6758740138"],
                          capture_output=True, text=True).returncode
    check("APP_ID não configurado → exit 2", code == 2, code)
    check("verify usa o versions_path filtrado do sync",
          "filter[platform]=IOS" in sync.versions_path(APP, "IOS"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print(f"\nsync_current: {len(FAILS)} falha(s)" if FAILS else "\nsync_current: ok")
    sys.exit(1 if FAILS else 0)

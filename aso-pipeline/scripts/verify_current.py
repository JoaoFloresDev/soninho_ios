#!/usr/bin/env python3
"""
verify_current.py — checks that aso-pipeline/current/ matches the LIVE state on
App Store Connect for ONE platform (default IOS), or refreshes it with --pull.

    python3 scripts/verify_current.py            # diff current/ vs live (exit 1 on divergence)
    python3 scripts/verify_current.py --pull     # rewrite current/metadata + current/asc_app.json from live
    python3 scripts/verify_current.py --platform MAC_OS

Exit: 0 = in sync (or pulled) · 1 = divergence · 2 = could not read the ASC (never 0, #80b).

The live state comes from sync_current_from_asc.py (same folder), which filters by
platform: the extractor used to call a `--pull` that did not exist (F10) and fall
back to an unfiltered sync that mirrored the macOS listing (F08, LEARNINGS #85b).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sync_current_from_asc as sync  # noqa: E402

FIELDS = ["name", "subtitle", "keywords", "description", "promotional_text", "release_notes"]


def read_local(meta_root: Path, locale: str) -> dict:
    d = meta_root / locale
    return {f: (d / f"{f}.txt").read_text(encoding="utf-8").strip() if (d / f"{f}.txt").exists() else ""
            for f in FIELDS}


def short(s: str, n: int = 50) -> str:
    return (s[:n] + "…") if len(s) > n else s


def compare(state: dict, pipeline: Path) -> int:
    meta_root = pipeline / "current" / "metadata"
    live = state["metadata"]
    local_locales = sorted(d.name for d in meta_root.iterdir() if d.is_dir()) if meta_root.is_dir() else []
    a = state["asc_app"]
    print(f"🔎 current/ vs ASC live — {a['platform']} {a['live_version']['versionString']}\n")
    diffs = 0

    app_json = pipeline / "current" / "asc_app.json"
    if not app_json.exists():
        print("❌ current/asc_app.json ausente → rode com --pull")
        diffs += 1
    else:
        try:
            mine = json.loads(app_json.read_text(encoding="utf-8"))
        except ValueError:
            mine = {}
        for key in ("platform", "primaryLocale", "primaryCategory", "secondaryCategory", "locales"):
            if mine.get(key) != a.get(key):
                print(f"❌ asc_app.json {key}: local={mine.get(key)!r} live={a.get(key)!r}")
                diffs += 1

    for loc in local_locales:
        if loc not in live:
            print(f"⚠️  {loc}: pasta local sem dados na versão live {a['platform']}")
            diffs += 1
            continue
        local, live_loc = read_local(meta_root, loc), live[loc]
        bad = [f for f in FIELDS if local[f].strip() != (live_loc.get(f) or "").strip()]
        if not bad:
            print(f"✅ {loc}: in sync")
            continue
        diffs += len(bad)
        print(f"❌ {loc}: {len(bad)} divergence(s)")
        for f in bad:
            print(f"     {f}:\n       local:  {short(local[f])!r}\n       live:   {short(live_loc.get(f) or '')!r}")
    for loc in sorted(set(live) - set(local_locales)):
        print(f"⚠️  {loc}: live na ASC mas sem pasta em current/metadata/ → --pull")
        diffs += 1

    print()
    if diffs == 0:
        print("✅ current/ bate com a ASC live. 0 divergências.")
        return 0
    print(f"❌ {diffs} divergência(s). `--pull` reescreve current/ a partir da live.")
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(usage="%(prog)s [opções]",
                                 description="Confere current/ contra a listagem LIVE da ASC (uma plataforma)")
    ap.add_argument("--pull", action="store_true",
                    help="reescreve current/metadata/ e current/asc_app.json a partir da versão live")
    ap.add_argument("--app-id", default=sync.APP_ID)
    ap.add_argument("--platform", default=sync.PLATFORM, choices=("IOS", "MAC_OS"))
    ap.add_argument("--pipeline", default=str(sync.PIPELINE))
    ap.add_argument("--strict", action="store_true", help="(compat) divergência já sai com exit 1")
    args = ap.parse_args(argv)
    if not args.app_id or args.app_id.startswith("__"):
        print("❌ APP_ID não configurado (passe --app-id ou rode o init.sh)", file=sys.stderr)
        return 2
    # never unfiltered (#85b, F08): refuse to run if the versions request lost filter[platform]
    if "filter[platform]=" not in sync.versions_path(args.app_id, args.platform):
        print("❌ sync_current_from_asc.versions_path perdeu o filter[platform]", file=sys.stderr)
        return 2
    try:
        state = sync.fetch_state(sync.api, args.app_id, args.platform)
    except (sync.ReadError, KeyError, OSError) as exc:
        print(f"❌ não consegui ler a ASC: {exc}", file=sys.stderr)
        return 2
    pipeline = Path(args.pipeline)
    if args.pull:
        sync.write_current(state, pipeline)
        print(f"✅ --pull: current/ reescrito a partir da {args.platform} live "
              f"{state['asc_app']['live_version']['versionString']} ({len(state['metadata'])} locales)")
        return 0
    return compare(state, pipeline)


if __name__ == "__main__":
    sys.exit(main())

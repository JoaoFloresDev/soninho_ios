# Listing changes - Sunrise Alarm Clock (soninho, 6758740138) - iter-03, 2026-12-02

Writer: aso-listing-writer (stage 5b). Scope set by the coordinator: **6 locales** (en-US, pt-BR, es-ES, es-MX, de-DE, fr-FR), all fully rewritten. Base = live 1.4.0 (`aso-pipeline/current/metadata`, synced 02/12). Target = **1.5.0 (provisional)** built from `fix/wake-experience` (3305099).
Every sentence that is true only with 3305099 is listed in `proposed/listing/<locale>/fix_dependent_sentences.txt`, together with a fallback promo and whatsNew for a text-only rebuild of 1.4.0-b14. That fallback passes `listing_check.py` against the 1.4.0-b14 source with exit 0.

## Per locale x field

| Locale | description | promotional_text | whats_new |
|---|---|---|---|
| en-US | REWRITTEN (C3, C5, C6, C4; en-US audience + result + fit in paragraphs 1-2) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 (rule 3, F28) |
| pt-BR | REWRITTEN (C2 native, C3, C5, C6, C4) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 |
| es-ES | REWRITTEN (C2 native, C3, C5, C6, C4) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 |
| es-MX | REWRITTEN (C2: es-MX was a byte copy of es-ES, now in Mexican Spanish: buró, recámara, celular, promedios) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 |
| de-DE | REWRITTEN (C2 native, C3, C5, C6, C4) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 |
| fr-FR | REWRITTEN (C2 native, C3, C5, C6, C4) | REWRITTEN: was empty (C9) | REWRITTEN for 1.5.0 |

## What changed in every description (same claim in all 6 locales)

| Live claim | Now | Criterion · why |
|---|---|---|
| "SUNRISE ON YOUR SCREEN - Light and volume rise together like a sunrise" (AMANHECER NA SUA TELA / AMANECER EN TU PANTALLA / SONNENAUFGANG AUF DEINEM DISPLAY / UN LEVER DE SOLEIL SUR VOTRE ÉCRAN) | REMOVED. Replaced by the bedside sunrise light **with its condition**: leave Sunrise open on the nightstand, iPhone charging. The screen stays almost black, then glows red to warm white over the last 10/20/30 min. If the app is closed or the iPhone locked, the alarm still rings without the light. **[FIX-LIGHT]** | C5 · 2.3.1. In 1.4.0-b14 the gradient starts only after the ring, with the app already in the foreground. There is no light before the alarm and no brightness/keep-awake code (inventory §1, N1). This is the CA 1★ review. |
| "Volume ramps up gradually" (unconditional) | "Your tone starts softly before the alarm and reaches full volume at alarm time, while Sunrise is open or running in the background" **[FIX-RAMP]** + iOS 26 rings as a system alarm **with the system alarm sound** | C5. In b14 the ramp runs only on the app's own ring path. The iOS 26 AlarmKit ring has no custom tone and no ramp (N3). |
| "From gentle chimes to sounds that wake the deepest sleeper" | "10 built-in tones, gentlest first" **[FIX-TONES]** + max volume / plays in Silent mode when ringing from the app (true in both builds) | Review "tones annoying". The re-synthesized tones exist only on 3305099. |
| "Solve a quick math mission **or take a few steps to turn the alarm off**" | Missions: math is free; shake/typing/memory are Premium; snooze also goes through the mission. Steps = **optional** check after dismiss (15 steps / 2 min) | C5: steps are a post-dismiss anti-relapse check (F5, `antiRelapseEnabled` default off), not a dismiss mission. |
| "Set a window (up to 30 min) and the alarm rings at your lightest sleep moment" | "15 to 60-minute window… can ring a little early when you stir, never after the time you set" + condition: Sunrise running overnight, iPhone on the mattress | Accuracy (code: 15/30/45/60) and C5 condition (F10). |
| "SLEEP CYCLE TRACKING - see your sleep phases, efficiency, score" | "Sleep insights, estimated": estimated score, duration, bedtime/wake time, history by week/month/year (true in both builds) + still/restless/awake, "no deep or REM stages", nightstand nights marked limited **[FIX-SLEEP]** + "a guide, not a medical measurement" | C5 (N11: deep/REM are heuristic labels). Review "sleep tracking inaccurate". No "sleep cycle" / "sleep tracker" accuracy wording (B4/B4b EXPECTED). |
| (no price wording) | "Free to download… Sunrise Premium, an optional subscription, unlocks the shake, typing and memory missions" | C4 / rule 2: "free" qualified in the same paragraph. No trial (intro offers deleted 02/12), no prices. |
| First sentence "The smart alarm that makes sure you actually get out of bed - built for heavy sleepers…" | Result + pain, no app-as-subject: e.g. "Get out of bed the first time, even if you sleep through alarms and hit snooze on autopilot." (92 chars) | C3. Kept independent of the fix so the fallback still opens with a valid sentence. |
| Footer Privacy + Terms, closing line ("Stop snoozing. Get up for real.") | KEPT | - |

## Promotional text (all 6: empty live -> new, fix-dependent)
Light first, with its condition ("leave Sunrise open on your nightstand, plugged in"), ≤ 169 chars. Fallback promo (math mission, true in b14) is in each sidecar.

## whatsNew 1.5.0 (all 6)
Three lines from 3305099: bedside sunrise light (with condition) · soft tone ramp + 10 new tones · still/restless/awake estimate. No exclamation mark, em-dash, no cliché. A fallback for a text-only rebuild is in each sidecar and claims no feature.

## Live problems checked for these 6 locales
- `listing.language` (live FAIL) is **cs**, outside this scope. The 6 locales pass. The es-MX = es-ES byte copy is resolved.
- `listing.claim_no_api` (live FAIL) is **zh-Hant** (cloud sync), outside this scope. The 6 locales promise no cloud/sync/widget/Watch/Health.
- `listing.no_ads`: no ads wording anywhere.

## Not in this pass (33 other locales of asc_app.json)
ar-SA, ca, cs, da, el, en-AU, en-CA, en-GB, fi, fr-CA, he, hi, hr, hu, id, it, ja, ko, ms, nl-NL, no, pl, pt-PT, ro, ru, sk, sv, th, tr, uk, vi, zh-Hans, zh-Hant still carry the unconditional sunrise/phases claims and an empty promo. cs has the language FAIL and zh-Hant the cloud-sync claim. A NEW version needs a whatsNew in **every** localization or it will not submit (F28), so 1.5.0 needs a fix-only pass on these 33 before submission.

## Pass 2 (33 locales), 2026-12-03

João approved the honest listing on 03/12 ("segue"). The carrier is **1.5.0 built from `fix/wake-experience` (3305099)**, so every FIX-* sentence is true and the full text is used, with no fallback. The 6 locales from pass 1 were not touched.

Locales written: ar-SA, ca, cs, da, el, en-AU, en-CA, en-GB, fi, fr-CA, he, hi, hr, hu, id, it, ja, ko, ms, nl-NL, no, pl, pt-PT, ro, ru, sk, sv, th, tr, uk, vi, zh-Hans, zh-Hant.

| Field | Status in all 33 | Criterion · why |
|---|---|---|
| description | REWRITTEN natively, same claims and structure as en-US | C5: removed "sunrise on your screen, light and volume rise together" (unconditional), "steps to turn the alarm off", "window up to 30 min / lightest sleep moment", "sleep cycle tracking / phases / efficiency". C3: new first sentence (result + pain, 37-118 chars). C4: "free to download" is qualified in the same paragraph (Premium, optional subscription, unlocks only shake/typing/memory). C6: missions, smart alarm and sleep report are named in every locale. |
| promotional_text | REWRITTEN: empty live, now the light-first promo with its condition (open on the nightstand, charging), 54-166 chars | C9 |
| whats_new | REWRITTEN for 1.5.0: bedside light (with condition), soft ramp + 10 gentler tones, still/restless/awake estimate. 3 lines, em-dash, no "!" | rule 3 · F28 |

Per-locale notes:
- **cs**: the live text was Czech. One paragraph ("HLASITÉ ZVUKY…") scored as Croatian on the stopword heuristic ("i", "od"), which gave the live FAIL `listing.language` (4/5). The new text is native Czech (formal "vy", in-app terms Mise / Chytrý budík / Světlo svítání) and passes 9/9.
- **zh-Hant**: the live line "光線和音量像日出一樣同步升起" was removed. It was the unconditional sunrise claim, and its "同步" ("at the same time") matched `cloud_sync`, which gave the live FAIL `listing.claim_no_api`. The new text has no sync/cloud wording. The light is described only with its condition.
- **en-GB / en-AU**: British spelling and vocabulary ("maths", "bedside table"). en-AU = en-GB except "Keen on a calmer start". **en-CA** = en-US text (North American "math", "nightstand"), allowed because both are English.
- **fr-CA**: adapted from fr-FR for Quebec: "réveille-matin", "répéter" for snooze, "branché", "dormir dur", Quebec punctuation.
- **pt-PT**: European Portuguese: ecrã, telemóvel, a carregar, «adiar», subscrição, registo, deteta.
- **da / ca**: the bedtime-reminder bullet says "notifikation" / "Notificació". The plain words "påmindelse" / "recordatori" are not in the `notifications` lexicon, and `listing.claim_parity` needs that claim to match en-US. It is true: the reminder is a notification with a "start sleep" action (inventory F14).
- **Words avoided per lexicon**: vi "xuất" (export), ms "siri", zh/ja "同步/同期" (sync), every local "dark mode" phrase. The dark-design bullet is worded as design, not as a mode.
- In-app vocabulary (`Localizable.xcstrings`) was reused for mission, smart-alarm, light and still/restless/awake names, so the store text matches the UI.

Check loop: `listing_check.py proposed/listing --source <carrier>` gave **exit 0** in round 1, with 0 FAIL and 0 WARN on all 39 locales. The full contract run (`--prev aso-pipeline/current/metadata --features key_features.json --primary-locale en-US --version-string 1.5.0`) also gave exit 0, as did the merged `proposed/` tree (metadata + listing) and `--only submittable`. `research/listing_audit_proposed.json` was regenerated for 39 locales. SKIPs are only the online checks: `age_social` and `reply_rate` need `--app-id`.

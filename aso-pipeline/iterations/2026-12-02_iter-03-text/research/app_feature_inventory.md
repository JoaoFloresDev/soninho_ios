# App feature inventory - Sunrise Alarm Clock: Wake Up (soninho, 6758740138) - 2026-12-02

**Audited code = the store build**, not HEAD: live version 1.4.0 (READY_FOR_SALE, `asc_state.json`) = build 14 = tag `release/1.4.0-b14` = commit `427cf30`. The working tree is on `fix/wake-experience` (`3305099`, "real sunrise light, reliable alarm, gentle tones, honest sleep insights") - that commit is **not** in the store; it is listed below only as "fixes pending" (FIX-*).
Source extracted with `git archive release/1.4.0-b14` (74 Swift files, single target `soninho`; no widget/watch/extension targets).

Reachability oracle (`_GambitStudio/scripts/aso/reachability.py`, entry `SoninhoApp` soninhoApp.swift:12):
- `--symbol <screen/type> --json` for every row below (chains quoted as `A -> B -> C (file:line of last hop)`).
- `--locate 'SNClassifySoundRequest|startAccelerometerUpdates|CMPedometer|setVolume\(|AlarmManager\.shared\.schedule|SystemVolume\.setMax'` and `'scheduleBedtimeReminder|UNUserNotificationCenter'` - all reachable.
- `--unreachable` - dead-code list in the NOT-list (N18).
- `--entry SoninhoAppShortcuts` - App Shortcuts are an OS-registered entry (AppShortcutsProvider); the default run reports them unreachable.

Other primary sources: live listing `current/metadata/<locale>/{name,subtitle,keywords,description}.txt` (synced 02/12), live screenshot copy `ppo-pipeline/experiments/2026-09-27_prints-1.4.0/copy/headlines_proposed.json` + running PPO-02 (`2026-10-18_ppo-02_panorama-chatgpt`, 75% traffic), `Localizable.xcstrings` / `InfoPlist.xcstrings` of the tag.

---

## 1. How the light / sunrise wake-up really works in the store build (answer for João)

**There is no light before the alarm and no light with the app closed.**
- No code in the build touches the screen: `grep brightness|isIdleTimerDisabled|UIScreen|torch` = 0 hits. The phone auto-locks normally; nothing keeps the display on or raises brightness.
- The "sunrise" is a SwiftUI gradient, `SunriseBackground` (Presentation/SmartAlarm/Components/SunriseBackground.swift:12; the warm wash and the sun glow are `.opacity(progress)` at :34 and :53).
- It lives only inside `AlarmRingingView`, which is an overlay of the app window shown when `notificationService.isAlarmRinging` is true (soninhoApp.swift:69-75). `isAlarmRinging` is set when the app's own ring starts (NotificationService.swift:392; BackgroundAlarmPlayer.swift:420).
- The ramp starts when that view appears - i.e. **after the alarm is already ringing** - and runs for the alarm's gradual duration, 1/2/3/5 min (AlarmRingingView.swift:181-185 setup -> :253-261 `startSunrise`, `withAnimation(.easeInOut(duration: gradualWakeDuration*60)) { sunriseProgress = 1 }`; durations WakeUpSettingsSection.swift:29).
- So the light is seen **only with the app open in the foreground and the screen on at ring time**. With the app closed / phone locked:
  - iOS 26+: AlarmKit rings the **system alert with the system default sound** - the configuration passes no sound (SystemAlarmScheduler.swift:139-153). The sunrise screen appears only after the sleeper taps Stop, because `StopAlarmIntent.openAppWhenRun = true` (StopAlarmIntent.swift:21) re-opens the app and `soninhoApp.swift:85-98` restarts the in-app ring -> the gradient then starts from black.
  - iOS 17-18, or AlarmKit refused: a burst of time-sensitive notifications with the chosen tone (NotificationService.swift:229-241, 30 s apart, `AlarmBurst` :210-218) - lock-screen banner, no gradient. If the app is still alive in the background (silent keep-alive, BackgroundAlarmPlayer) it plays the tone from a black, locked screen; the gradient is drawn only when the user opens the app.
- The in-app strings promise more than this: `wake_gradual_description` = "Fade volume and light in, sunrise style"; live description "SUNRISE ON YOUR SCREEN - Light and volume rise together like a sunrise"; PPO-02 print 4 "Sound and light increase gradually".

**Gradual volume** (same toggle): the tone starts at 45% of the target and fades to the target over 1-5 min, with vibration pulses tightening from 5 s to 1.2 s (NotificationService.swift:369-375 / :474-497; BackgroundAlarmPlayer.swift:181-186 / :441). It runs **only on the app's own ring path** (app alive in foreground or background keep-alive, or after Stop reopens the app). The iOS 26 AlarmKit ring - the default path on current iPhones - has no ramp and no custom tone. This is exactly the CA 1-star review ("no different than the standard iPhone alarm").

Verdict policy that follows (João 02/12): every light/sunrise/dawn/lamp term = **PARTIAL** with this condition in the reason and `depends_on_fix = yes:FIX-LIGHT`; every gentle/gradual/progressive term = **PARTIAL** with `yes:FIX-RAMP`. None is FIT.

## 2. How sleep tracking works (store build)

- Manual start in the Sleep tab (SleepTrackerView.swift:126 -> SleepTrackerViewModel.swift:70 `startTracking`), or auto-start at bedtime / alarm-only session when the app is alive (SleepAutoStart, SmartAlarmAutoArm).
- Signals: **accelerometer at 50 Hz with the phone on the mattress** (MotionSleepMonitor.swift:66, :344-345) + **microphone** running Apple's SoundAnalysis classifier (SleepSoundMonitor.swift:144 `SNClassifySoundRequest`) - "snoring"/"breathing" = asleep, speech/door/walking = awake; live loudness level. The mic session also keeps the process alive overnight. Missing minutes are refilled from CoreMotion's sensor recorder when the app was killed (SleepSessionStore).
- Staging (SleepStagingEngine.swift:17-28): wake vs sleep from a Cole-Kripke-style movement kernel; **deep = long unbroken stillness, REM = a 90-minute-cycle tiebreaker** (:401-423). These labels are heuristic but shown as measured phases; the score is built from phase bands (SleepQualityScorer.swift:15-25). A phone on the nightstand reads as stillness.
- No Apple Watch, no HealthKit (the "Sync with Apple Health" strings `paywall_feature_4_*` exist in the catalog but no code uses them), no heart rate.
- Permission texts claim accuracy: NSMicrophoneUsageDescription "...to improve sleep phase detection accuracy", NSMotionUsageDescription "...to detect your sleep phases" (InfoPlist.xcstrings).
- So: tracking = real but an **estimate**; "sleep phases/REM/deep" and "accurate" are not deliverable claims. term_fit: sleep tracker/monitor/analysis = EXPECTED (`yes:FIX-SLEEP`), stage terms = EXPECTED/B4b (FIX-SLEEP removes stages) or MISMATCH where leaders do not show them (MX).

## 3. Alarm sounds actually available

No audio files are bundled in the store build (no `Resources/Sounds`; the .caf files exist only on the fix branch). `AlarmSoundGenerator` synthesizes **10 tones** at first launch into Library/Sounds, 29 s each (AlarmSoundGenerator.swift:18, :24-46): **Sunrise, Birds, Ocean Waves, Gentle, Piano, Forest, Chimes, Harp, Rain, Marimba** (`AlarmSound`, AlarmModel.swift:12-58). Every tone is peak-normalized and tanh-saturated (drive 2.6) to raise its average level (AlarmSoundGenerator.swift:504-517) - about -8 dBFS A per the fix commit, i.e. loud and harsh (the review: "the tones available are annoying").
Loudness handling: `SystemVolume.setMax()` pushes the media volume to max at every in-app ring (SystemVolume.swift:28-34; called NotificationService.swift:347, BackgroundAlarmPlayer.swift:159); `.playback` session plays through the silent switch; AlarmKit (iOS 26) rings through Focus/silent with the system sound. Per-alarm volume slider 0.3-1.0 (AlarmEditSheet.swift:234). => 'loud/forte/alto/fuerte/laut/fort' terms are FIT (re-check after FIX-TONES: -17 dBFS A, max volume kept). No siren tone, no own music.

---

## 4. Features (reachable in the store build)

| ID | Feature (what the user gets) | Reachability chain (last hop file:line) | Free / Premium | Condition / honesty note |
|---|---|---|---|---|
| F1 | Alarm clock basics: multiple alarms, time, weekday repeats, label, volume 0.3-1.0, vibration, one-time alarms auto-disable | SoninhoApp -> MainTabView -> SmartAlarmView -> AlarmEditSheet (Presentation/SmartAlarm/Views/AlarmEditSheet.swift:13) | free | - |
| F2 | Ring reliability: AlarmKit system alarm on iOS 26 (through Focus/silent), time-sensitive notification burst fallback (+60 s safety net), background keep-alive player | SoninhoApp -> BackgroundAlarmPlayer -> SystemAlarmScheduler (Data/Services/SystemAlarmScheduler.swift:24; schedule :158); NotificationService (:110-208) | free | AlarmKit uses the **system default sound** (no custom tone, no ramp) |
| F3 | Wake-up missions to dismiss AND to snooze: math (free), shake, typing, memory (Premium); easy/medium/hard | SoninhoApp -> AlarmRingingView -> MathMissionView (Components/MathMissionView.swift:13) / ShakeMissionView (:13) / TypingMissionView (:14) / MemoryMissionView (:13); picker -> WakeUpSettingsSection (:13) | math free; 3 Premium (WakeMissionModel.swift:46-51) | snooze is gated by the mission too (AlarmRingingView.swift:197-211) |
| F4 | Snooze control: length + limit (0 = no snooze, up to unlimited) | SoninhoApp -> MainTabView -> SmartAlarmView -> AlarmEditSheet -> SnoozeSettingsSection (Components/SnoozeSettingsSection.swift:12) | free | - |
| F5 | Anti-relapse check: after dismissing, walk 15 steps within 120 s or it re-rings | SoninhoApp -> AlarmRingingView -> WakeConfirmationView -> StepWakeMonitor (Data/Services/WakeMotionService.swift:64; CMPedometer :70-80) | free | post-dismiss check, not a dismiss mission |
| F6 | Loud ring handling (max media volume, silent switch, AlarmKit through Focus) | SoninhoApp -> SystemVolume (Core/Utils/SystemVolume.swift:16) | free | see section 3 |
| F7 | 10 built-in synthesized tones | SoninhoApp -> AlarmSoundGenerator (Core/Utils/AlarmSoundGenerator.swift:15); chosen in AlarmEditSheet soundSection (:175) | free | not used by the iOS 26 AlarmKit first ring |
| F8 | Gradual wake: volume 45%->target + crescent vibration, 1/2/3/5 min | NotificationService.startAlarmAudio (:341-393) / BackgroundAlarmPlayer.triggerAlarm (:152-198); toggle WakeUpSettingsSection (:108-127) | free | **CONDITIONAL** - app's own ring path only (section 1) |
| F9 | Sunrise ringing screen (gradient night->sunrise) | SoninhoApp -> AlarmRingingView -> SunriseBackground (Presentation/SmartAlarm/Components/SunriseBackground.swift:12) | free | **CONDITIONAL** - after the ring starts, app in foreground, screen on; no brightness/keep-awake (section 1) |
| F10 | Smart alarm: 15/30/45/60-min window, rings at the lightest moment (movement + sound); auto-arms an alarm-only session 90 min before the window; iOS 26 early ring via AlarmKit `fireNow` | toggle AlarmEditSheet.swift:103; SoninhoApp -> SleepAutoStart -> SmartAlarmAutoArm (Data/Services/SmartAlarmAutoArm.swift:19); SoninhoApp -> SleepAutoStart -> MotionSleepMonitor -> SmartWakeDecider (Data/Services/SmartWakeDecider.swift:21); SystemAlarmScheduler.fireNow (:91) | free (paywall lists it as a benefit - not gated) | app must stay alive overnight (not force-quit), phone on the bed; an estimate |
| F11 | Night tracking (ESTIMATE) - motion + mic, live movement/sound indicators, calibration | SoninhoApp -> MainTabView -> SleepTrackerView (Presentation/SleepTracker/Views/SleepTrackerView.swift:11); engine SoninhoApp -> SleepAutoStart -> MotionSleepMonitor (:59) -> SleepSoundMonitor (:23) / SleepStagingEngine (:33) | free | see section 2 |
| F12 | Night report: score ring, phases (heuristic), efficiency, insights | SoninhoApp -> MainTabView -> StatisticsView -> SleepDetailView -> SleepAnalysisCard (Presentation/Common/Components/SleepAnalysisView.swift:13); SleepScoreRing (:11); SoninhoApp -> SleepNightRecorder -> SleepQualityScorer (Data/Services/SleepQualityScorer.swift:15) | free (paywall lists it - not gated) | phases/score not claimable as measured |
| F13 | Statistics: History / week / month / year; avg quality, duration, consistency, sleep goal, duration chart, phases, avg bedtime/wake; delete a night | SoninhoApp -> MainTabView -> StatisticsView (Presentation/Statistics/Views/StatisticsView.swift:12) | free | local data only |
| F14 | Bedtime reminder (notification with "start sleep" action) + auto-start tracking at bedtime when the app is alive | SoninhoApp -> MainTabView -> SettingsView -> SettingsViewModel (scheduleBedtimeReminder, Presentation/Settings/ViewModels/SettingsViewModel.swift:63); SoninhoApp -> SleepAutoStart (Core/Intents/SleepAutoStart.swift:15) | free | auto-start only while the app is alive |
| F15 | Sleep tips: daily tip + catalogue by category | SoninhoApp -> MainTabView -> SettingsView -> SleepTipsView (Presentation/Tips/Views/SleepTipsView.swift:11) -> SleepTipsService (Data/Services/SleepTipsService.swift:41) | free | read-only text |
| F16 | Siri / Shortcuts "start sleep night" | system entry SoninhoAppShortcuts (AppShortcutsProvider) -> StartSleepNightIntent (Core/Intents/StartSleepNightIntent.swift:14) [`--entry SoninhoAppShortcuts`] | free | default oracle run lists it unreachable (no in-app caller) |
| F17 | Wake greeting / snooze message screens | SoninhoApp -> AlarmRingingView -> WakeGreetingView (Presentation/Common/Components/WakeGreetingView.swift:13) | free | - |
| F18 | Sunrise Premium (PaywallKit + StoreKit 2): weekly + yearly; paywall after onboarding, on a locked mission, in Settings, premium badge | SoninhoApp -> OnboardingView -> PaywallView (Presentation/Paywall/Views/PaywallView.swift:16) -> PaywallContent (:12) | - | gates only shake/typing/memory; **no free trial live** (intro offers deleted in ASC 02/12; trial UI renders only if StoreKit returns an intro offer, PaywallContent.swift:46-57) |
| F19 | Onboarding: 3 benefit pages + paywall | SoninhoApp -> OnboardingView (Presentation/Onboarding/Views/OnboardingView.swift:12) | free | - |
| F20 | Free tier, offline, no account | everything except F3's 3 Premium missions; local storage; Firebase Analytics only | free | "free" must be qualified in text (C4) |
| F21 | Dark-only UI; 34 app languages | `.preferredColorScheme(.dark)` soninhoApp.swift:78; Info.plist CFBundleLocalizations | free | - |
| F22 | Vibration toggle + crescent vibration | AlarmEditSheet.swift:249; NotificationService.startVibrationLoop (:474) | free | - |

Screenshots 1-3 (live control set "challenge-first", 1.4.0): 1 = ringing screen with the math mission ("WAKE UP. / STAY UP.") -> F3; 2 = alarm list with "30 min window" + "smart wake-up on" ("RISE / REFRESHED") -> F10; 3 = sleep report, score 86, phases ("SLEEP / BETTER") -> F11/F12. Print 4 = Sunrise sound + gradual wake (F8/F9), print 5 = mission picker. PPO-02 (running, 75% traffic): T1/T2 = smart wake, sleep analysis, missions in 1-3; T3 = shake mission, alarm list, daily sleep. => `key_features.json` in_prints_1_3 = wake_missions, smart_alarm, sleep_report.

## 5. NOT in the app (NOT-list)

| ID | Not delivered | Note |
|---|---|---|
| N1 | Light before the alarm, screen-brightness ramp, keep-screen-on / nightstand mode | 0 hits for brightness/isIdleTimerDisabled; FIX-LIGHT adds it (app open only) |
| N2 | Lamp, smart bulb, Philips Hue, LED clock hardware | light = phone screen only |
| N3 | Custom tone or volume ramp on the iOS 26 AlarmKit ring | AlarmKit config has no sound (SystemAlarmScheduler.swift:139-153); FIX-RAMP ramps before it, AlarmKit still system sound |
| N4 | Widget | no extension target |
| N5 | Apple Watch app | no watchOS target |
| N6 | Apple Health / HealthKit | no import/entitlement; `paywall_feature_4_*` "Sync with Apple Health" = dead strings |
| N7 | Own music, Spotify/Deezer/YouTube, radio, custom/recorded ringtones, siren tones, big sound library | only the 10 synthesized tones |
| N8 | Photo, QR/barcode/NFC, squat/push-up, talking/voice missions; steps as a dismiss mission | steps only as post-dismiss check (F5) |
| N9 | Sleep sounds, white noise, sleep music, meditation, sleep stories, sleep timer | tips mention white noise; the app plays none |
| N10 | Snore report / recording | snoring is classified internally (veto) and never shown |
| N11 | Validated sleep stages (deep/REM) | heuristic labels; FIX-SLEEP removes them |
| N12 | Nap timer, timer/stopwatch, world clock, weather, sunrise/sunset times, alarm at the real solar sunrise | - |
| N13 | Bedside/digital clock display, night light, flashlight | FIX-LIGHT bedside mode shows a dim clock |
| N14 | Morning-routine/habit tracker, motivation/affirmations, AI | - |
| N15 | Kids clock, shift/date/holiday schedules (only weekday repeats), GPS/location alarms, medication/water reminders, security/anti-theft alarms | - |
| N16 | Cloud sync / account | the live **zh-Hant description promises cloud sync** (`listing_audit_live.json` claim_no_api FAIL) |
| N17 | Free trial | intro offers deleted in ASC 02/12 |
| N18 | Dead code (`reachability.py --unreachable`): `AppButtonStyle`, `IconButton`, `SmallButton` (AppButton.swift), `InlineLoading`, `ShimmerCard` (LoadingView.swift), `MathChallenge` (WakeMissionModel.swift:129), `ReviewTrigger` (ReviewService.swift:22), `SleepTrend` (SleepRecord.swift:396), `CMSensorDataList` (SleepSessionStore.swift:12) | `Collection` (extension) and `Name` (Notification.Name extension) are oracle false positives; `StartSleepNightIntent`/`SoninhoAppShortcuts` are an OS entry (F16). No marketed feature depends on the dead types (trends are drawn by StatisticsView charts, not `SleepTrend`) |

## 6. Live listing vs store build (for composer / listing writer)

- en-US description "Volume ramps up gradually" and "SUNRISE ON YOUR SCREEN - Light and volume rise together like a sunrise": conditional (section 1); on iOS 26 the first ring is the system sound at full volume. Same claim in every locale ("AMANHECER NA SUA TELA", "SONNENAUFGANG AUF DEINEM DISPLAY", ...). 2.3.1 risk + the 1-star review.
- "SLEEP CYCLE TRACKING - see your sleep phases, efficiency, score": phases heuristic (section 2).
- "take a few steps to turn the alarm off": steps are a post-dismiss check (F5).
- "Set a window (up to 30 min)": code offers 15-60 min.
- Subtitles promise light: en "Gentle Light, Heavy Sleepers", pt "Despertador com Luz e Missões", es "Despertador con Luz y Misión", de "Sanftes Licht, Tiefschläfer", fr "Lumière douce, sommeil lourd" -> PARTIAL-conditional (not MISMATCH: a conditional sunrise screen exists and FIX-LIGHT is built), so no `live_mismatch.md`; João decides whether to soften before FIX-LIGHT ships.
- zh-Hant description: cloud sync promised (N16).
- PPO-02 print 4 text "Sound and light increase gradually": true only under the section-1 condition.

## 7. Fixes pending (branch fix/wake-experience, commit 3305099 - NOT in the store build)

| Fix | Changes | Term effect |
|---|---|---|
| FIX-LIGHT | Bedside mode: app left open on the nightstand keeps the screen awake and dim (clock), ramps colour + brightness over the last 10/20/30 min before the alarm (ScreenLight brightness / isIdleTimerDisabled only while foreground) | light terms -> FIT-with-condition "with Sunrise open on the nightstand" |
| FIX-RAMP | WakeRampPlayer: tone from -36 dB to the alarm volume, ending at the alarm time (bedside or background keep-alive); AlarmKit still rings the system default sound | gentle/gradual terms -> FIT-with-condition (app alive) |
| FIX-TONES | 10 tones re-synthesized offline, bundled CAF, -17 dBFS A, seamless loops, gentlest first | soft-tone terms -> FIT; re-check loud |
| FIX-SLEEP | still/restless/awake estimate, no deep/REM as measurements, honest score/copy/permission strings | sleep tracker/monitor/analysis -> FIT |

Every term that rides on a fix carries `depends_on_fix` in `term_fit_<locale>.csv`.

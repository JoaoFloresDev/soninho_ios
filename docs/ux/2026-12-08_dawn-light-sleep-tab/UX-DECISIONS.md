# UX decisions: dawn light moves to the Sleep tab (Sunrise 1.5.x)

Ask (João, 08/12/2026): "a questão de luz do amanhecer deve ser algo que acontece na aba dormir, pq aí vc começa uma noite
de sono e já deixa isso setado" + "não na aba alarme". Lean mode: steps 1-5 as one table, no references.

Core decision: the dawn light is part of **starting the night**, not of setting an alarm. One row sits directly above
"Começar" on the Sleep tab; "Começar" starts tracking and, with the light on, opens the bedside light in the same tap.
No sheet, no confirmation, no extra step between the tap and the night.

## 1-5. States table

| # | State | Who / where / input | Job | PRIMARY (why) | SECONDARY | Hidden behind | Visible in viewing mode |
|---|---|---|---|---|---|---|---|
| A | Sleep tab idle, alarm tonight (≤ 18 h), light ON (e.g. 20 min) | Sleeper in bed, phone in hand, 30 cm, touch, sleepy | Start the night with the light as last time | **Começar** (the job is to go to sleep; the light is already set from last time, so one tap does it all) | Duration menu in the light row ("20 min ⌄") | 10/20/30/Desligada live inside the menu | n/a |
| B | Sleep tab idle, alarm tonight, light OFF (minutes = 0) | Same | Start the night; maybe turn the light on for tonight | **Começar** (tracking only) | Duration menu showing "Desligada ⌄" | Same menu | n/a |
| C | Sleep tab idle, no enabled alarm within 18 h | Same | Start the night; learns the light needs an alarm | **Começar** (tracking still works without an alarm; never block the night) | **Criar alarme** in the light row → Alarm tab, add sheet open | nothing | n/a |
| D | Tap "Começar", light ON | Same, about to put the phone on the nightstand | Night starts and the light takes over | — (result) tracking starts AND `BedsideSunriseViewModel.start(source: "sleep_tab")`; bedside screen fades in over the app at once | — | — | Bedside screen only: faint clock, "O amanhecer começa às 06:20", "Alarme às 06:40", info card, "Desligar a luz" (all at 0.55 opacity, existing) |
| E | Tap "Começar", light OFF or no alarm | Same | Night starts | — (result) tracking screen, exactly as today | — | — | Tracking screen as today |
| F | Night, bedside light open (waiting / rising) | Sleeper 50 cm-1 m, phone on charger, no input | Sleep; wake to light | nothing to tap (viewing mode) | "Desligar a luz" (existing, bottom, outlined) | — | Bedside screen only, nothing of the tab UI |
| G | Night, bedside closed ("Desligar a luz", app relaunched, or night started by auto-start / Shortcut / Stats CTA) while tracking and tonight's alarm has light ON | Sleeper half-awake, touch | Get the light back without losing the night | **Acordar** stays the primary of the tracking screen (unchanged) | **Ativar luz do amanhecer** pill under the timer → reopens the bedside light (`source: "sleep_tracking"`) | "Cancelar sessão" stays a text link at the bottom (unchanged) | Tracking screen (dark, as today) |
| H | Night, tracking, light OFF on tonight's alarm, or no alarm | Same | Sleep | **Acordar** (unchanged) | none (no light picker mid-night) | — | Tracking screen as today |
| I | Alarm ringing (with or without light) | Sleeper waking, touch | Stop or snooze | Existing ring overlay, on top of the bedside screen (unchanged) | Snooze (existing) | — | Ring overlay; light at full behind it |
| J | Alarm dismissed in app | Sleeper awake | See the night | Existing: `didCompleteAlarm` closes the light and ends tracking → wake greeting on the Sleep tab | — | — | — |
| K | Alarm tab after the change | Anyone setting alarms, touch | Set / edit alarms | Unchanged ("+" / alarm list) | — | Per-alarm "Luz do amanhecer" picker stays in the editor as the default for that alarm | n/a |

### Behaviour details the table depends on

- **Which alarm.** `BedsideSunrisePlan.nextEnabledAlarm(from:)` (nearest enabled, ≤ 18 h). The row always names its time,
  so with two alarms the sleeper sees which one the light follows.
- **Default = last choice.** The menu shows that alarm's `sunriseLightMinutes`. Picking a value writes it to that alarm
  immediately (persisted, same as the editor). Repeating alarm: the choice stays for the next nights, so "já deixa setado".
- **Writes do not reschedule** anything the light does not touch; only `sunriseLightMinutes` changes.
- **Light start only from a tap.** Only the Sleep tab "Começar" (state D) and the tracking pill (state G) open the light.
  Bedtime auto-start, the Shortcut intent, the notification action and the Stats CTA start tracking only, because a
  full-screen light the person did not ask for, possibly with the app in background, is wrong. They land on the tracking
  screen, where the pill (G) is available.
- **Tracking fails to start** (no accelerometer, `cancelTracking`): the light still opens if it is on. The person asked
  for both; the light does not depend on motion.
- **"Desligar a luz"** closes only the light. Tracking continues; the person lands on the tracking screen (G) with the pill.
- **"Criar alarme" (C)** switches to the Alarm tab and opens the add sheet (new notification, e.g.
  `didRequestAddAlarm`). After **saving** from this path, return to the Sleep tab (`didRequestSwitchToSleepTab`), where
  the row now shows the new alarm (new alarms default to 20 min, so light ON). Cancelling the sheet stays on the Alarm tab.
- **Free.** No premium gate on the row, the menu, the pill or the light.
- Analytics: menu change → `featureUsed("sunrise_light_on" | "sunrise_light_off", source: "sleep_tab")`; start →
  `start(source: "sleep_tab")`; pill → `start(source: "sleep_tracking")`; "Criar alarme" → `featureUsed("alarm_add", source: "sleep_tab")`.

## 4. Disclosure contents

Light row menu (SwiftUI `Menu` with a `Picker`, checkmark on the current value), in order:
1. 10 min
2. 20 min
3. 30 min
4. Desligada (divider above it; turning off is the rare, "subtractive" choice)

Nothing else moves into a menu: the Sleep tab keeps exactly one big button.

## 5. Placement

Sleep tab idle, bottom (the row is part of the fixed bottom block, outside the ScrollView, so it is always next to the button):

```
 ... scroll content (hero, how it works, cards) ...
┌───────────────────────────────────────────────┐
│ ☀  Luz do amanhecer               [ 20 min ⌄ ]│   state A
│    Começa às 06:20 · alarme às 06:40          │
└───────────────────────────────────────────────┘
┌───────────────────────────────────────────────┐
│            ☾  Começar                         │   primary, unchanged
└───────────────────────────────────────────────┘
 [ tab bar ]

 state B:  ☀ Luz do amanhecer   [ Desligada ⌄ ]      sub: Alarme às 06:40
 state C:  ☀ Luz do amanhecer   [ Criar alarme ]     sub: Nenhum alarme nas próximas horas
```

- Row: one glass surface, 2 lines, height ≈ 60 pt; spacing to the button = the existing 8 pt top padding rhythm.
  The right control is a capsule (≥ 44 pt tall hit area), text in accent, chevron only on the menu (A/B).
- Row has no tap target of its own other than the right control (no accidental navigation).
- Tracking screen (G): the pill sits directly under the elapsed timer, above the phase line, centered, capsule,
  `sunrise.fill` + label, secondary style (not the gradient). Never in the bottom action stack.
- Bedside screen (D/F): unchanged; drawn at the app root over the tabs, under the ring overlay.

## Alarm tab changes

- **Remove `SunriseLightCard`** from `SmartAlarmView` (and delete the file).
- **Remove the post-save `BedsideSetupSheet`** and `bedsideSetupPlan` (delete the sheet file). Why: it was a modal step
  after saving an alarm whose only action was starting the light from the Alarm tab, which João ruled out. What it taught
  (plug in, keep the app open, alarm still rings without the light, sound ramp) is already on the bedside screen's info
  card, where the person reads it at the right moment.
- **Keep** the editor picker (Desligada/10/20/30) as the per-alarm default; update its hint text (copy below) to point to the Sleep tab.
- Remove the now-unused keys: `sunrise_light_card_schedule`, `sunrise_light_no_alarm`, `bedside_setup_*`.

## Copy (new strings; pt-BR / en; builder adds es-ES and the other locales)

| Key | pt-BR | en |
|---|---|---|
| `sleep_light_schedule %@ %@` | Começa às %1$@ · alarme às %2$@ | Starts at %1$@ · alarm at %2$@ |
| `sleep_light_no_alarm` | Nenhum alarme nas próximas horas | No alarm in the next few hours |
| `sleep_light_create_alarm` | Criar alarme | Set alarm |
| `sleep_light_menu_a11y %@` (VoiceOver label of the menu, value = "20 min" or "Desligada") | Luz do amanhecer: %@ | Sunrise light: %@ |

Reused, unchanged: `sunrise_light_title` (Luz do amanhecer / Sunrise light), `sunrise_light_off` (Desligada / Off),
`wake_gradual_minutes %lld` (%lld min), `bedside_alarm_at %@` (Alarme às %@ / Alarm at %@ — subline of state B),
`sunrise_light_start` (Ativar luz do amanhecer / Start sunrise light — the tracking pill), `tracker_start` (Começar).

Changed value, same key: `sunrise_light_edit_hint`
- pt-BR: "A luz acende quando você começa a noite na aba Dormir, com o iPhone carregando na mesa de cabeceira. Se o app estiver fechado, o alarme toca do mesmo jeito, só sem a luz."
- en: "The light comes on when you start your night in the Sleep tab, with your iPhone charging on the nightstand. If the app is closed, the alarm still rings, just without the light."

## Won't do

- **A sheet/confirmation after "Começar"** ("Ligar a luz?"): the explicit rule is no modal step between tap and tracking; the row already shows the choice.
- **Changing the button label to "Começar com a luz"**: the row right above says it; one stable primary label reads faster at night.
- **A toggle + separate duration control**: two controls for one decision; the menu holds Off and durations in one place.
- **Segmented control (Off/10/20/30) on the Sleep tab**: four buttons in a row next to the primary; that is the row-of-buttons failure.
- **Light picker on the tracking screen**: mid-night you need the way back (pill), not reconfiguration; keeps the night screen calm.
- **Auto-start / Shortcut / notification opening the light**: full-screen light nobody tapped for, possibly in background.
- **Silently picking another alarm or a default time when there is no alarm**: the light needs an alarm time; state C says so and offers to create one.
- **Keeping the BedsideSetupSheet on the Sleep tab** (before the first light): it is the modal step we just ruled out; its content lives on the bedside screen.
- **A dawn-light control in Settings**: per-alarm default + Sleep tab cover it.

## Job line per state (for ux-critic)

- A: sleeper in bed, phone in hand, touch, wants to start the night with the light set as last time, in one tap.
- B: same, light off on tonight's alarm; wants to start the night, maybe turn the light on first in one menu.
- C: same, no alarm tonight; wants to start the night and learns the light needs an alarm, with a way to create one.
- D: same, just tapped Começar with light on; wants the phone to become the dim nightstand light right away.
- E: same, light off/no alarm; wants the tracking screen, as today.
- F: sleeper 50 cm-1 m from the charging phone, no input; wants nothing on screen but a faint clock until the sunrise.
- G: half-awake sleeper who closed the light (or whose night started by itself); wants the light back without losing the night.
- H: sleeper tracking without a light; wants the night screen as today.
- I: sleeper woken by the ring; wants to stop or snooze, with the light at full behind.
- J: awake sleeper after dismissing; wants to see the night summary.
- K: anyone on the Alarm tab; wants to manage alarms, with no light card and no setup sheet after saving.

## Acceptance checks (ux-critic, one per state; prints on the sim)

- A: Sleep tab idle with an alarm at +8 h, light 20 → row shows "Luz do amanhecer", "Começa às HH:MM · alarme às HH:MM" (ramp = alarm − 20 min) and "20 min ⌄"; row sits directly above "Começar", both visible without scrolling on the smallest supported iPhone; no other new control on screen.
- A-menu: opening the menu lists 10 / 20 / 30 / divider / Desligada with a checkmark on 20; choosing 30 updates the row at once and the alarm editor shows 30 for that alarm.
- B: alarm with light 0 → "Desligada ⌄" and "Alarme às HH:MM"; picking 20 switches the row to state A copy.
- C: no enabled alarm within 18 h → "Nenhum alarme nas próximas horas" + "Criar alarme"; tap → Alarm tab with the add sheet open; save → back on the Sleep tab showing state A for the new alarm; "Começar" still starts tracking in state C.
- D: tap "Começar" in A → bedside screen on top within ~0.6 s, no sheet or dialog in between; sleep tracking is running underneath (visible after "Desligar a luz").
- E: tap "Começar" in B or C → tracking screen, no bedside screen, no prompt.
- F: bedside screen shows only clock/status/alarm/info card/"Desligar a luz"; no tab bar, no status bar, no tracking UI.
- G: after "Desligar a luz" mid-night → tracking screen with "Ativar luz do amanhecer" pill under the timer; tap → bedside screen back with the same alarm; pill also appears when tracking was started by auto-start or after relaunch; pill absent while the light is on screen.
- H: tracking with light off/no alarm → no pill, tracking screen identical to 1.5.0.
- I: at alarm time the ring overlay is above the bedside screen (existing behaviour unchanged).
- J: dismissing the alarm closes the light and ends tracking → wake greeting on the Sleep tab.
- K: Alarm tab has no "Luz do amanhecer" card and no "Ativar luz do amanhecer" button; saving an alarm with light on for tonight shows no sheet; editor picker present with the new hint text.
- All: no premium lock anywhere on the light; pt-BR and en strings fit at default and largest Dynamic Type without truncating the time values.

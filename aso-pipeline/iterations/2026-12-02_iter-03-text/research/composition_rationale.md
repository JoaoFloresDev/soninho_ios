# Composition rationale — iter-03 (en-US, pt-BR, es-ES, es-MX, de-DE, fr-FR) — 2026-12-02

Stage 5a (aso-field-composer). Inputs: `term_fit_<locale>.csv` ×6, `serp_winnability_<store>.csv` ×6, `apple_popularity_<locale>_2026-12-02.json`, `longtails_<store>_2026-12-02.csv`, `current_pool_<locale>.csv`, `feature_backlog.md`, `app_feature_inventory.md`, live fields in `current/metadata/<locale>/`.

Data caveats inherited from the analyst (not re-litigated): every rank is the Astro snapshot of 25/11 (Astro MCP was off on 02/12); `SERP Measured = no` on every row; the iTunes-API order (`serp=itunes-api`) is a proxy that the coordinator accepted only for `apple-official` terms.

## 0. Result

- **fields_changed (main proposal)**: `keywords` in **de-DE only** (+`uhr`, 96 → 100 chars). en-US, pt-BR, es-ES, es-MX and fr-FR are byte-identical to live in name, subtitle and keywords; the files exist in `proposed/metadata/` only because the contract asks for the full set.
- **Tokens removed**: 0 in every locale. **New bets**: 1 (de-DE `uhr`), 0 elsewhere.
- **Protection map**: 402 ranked compositions in the 6 stores, 0 uncovered (`research/protection_map_coverage_iter-03.csv`, one row per composition).
- **Validator**: `6 locales · 0 BLOCKER · 0 WARN`.
- **Variants** (outside the deploy tree, for the coordinator / João to pick):
  1. `proposed/variants/br-despertador-name/pt-BR/` — name + subtitle swap that puts `despertador` in the name. The only move in this research with a projected top 10 on official volume.
  2. `proposed/variants/us-fix-sleep-tracker/en-US/` — `tracker` back in the en-US keywords. Only if FIX-SLEEP ships in the same carrier version.

### Why the main proposal is this small

An additive bet needs free characters. The live keyword fields are full and almost every token holds a ranked composition:

| Locale | kw chars live | Free | kw tokens | With ≥ 1 ranked composition | With none |
|---|---|---|---|---|---|
| en-US | 99 | 1 | 16 | 14 | 2 (`puzzle`, `morning`) |
| pt-BR | 99 | 1 | 14 | 14 | 0 |
| es-ES | 98 | 2 | 13 | 13 | 0 |
| es-MX | 98 | 2 | 13 | 13 | 0 |
| de-DE | 96 | 4 | 10 | 10 | 0 |
| fr-FR | 99 | 1 | 14 | 14 | 0 |

Only de-DE has room for a token (3 letters + comma). In the other five a new token would have to evict a ranked one (rule 1; coordinator: "nothing ranked leaves") or, in en-US, one of the two unranked tokens. The second is what iter-01 did: `routine` and `tracker` had no ranked composition either, and search impressions in the targets fell 35% afterwards. en-US also has no bet with honest, winnable, official volume that would justify it (see en-US). Name and subtitle have 1-4 free chars each, so nothing can be added there without moving a word out.

### Rule 17 statement for the reporter

- en-US, pt-BR, es-ES, es-MX, fr-FR: no field changes, so no impressions hypothesis.
- de-DE: one bet with official volume (`uhr wecker` 55). The analyst's D28 target is top 50-100, which is below the positions that earn impressions. Treat it as **"iteração de posição — impressão esperada ≈ 0"** unless the term lands inside the top 30.
- The BR variant is the only path to an impressions gain on official volume in this research (despertador 62 #27 → #5-8, alarme despertador 52 #19 → #4-6 per the analyst), and it costs a name change.

---

## en-US (store us)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock: Wake Up | (unchanged) | 28 |
| subtitle | Gentle Light, Heavy Sleepers | (unchanged) | 28 |
| keywords | `gently,sunlight,fast,mission,math,puzzle,snooze,loud,sounds,dawn,sun,lamp,morning,sleep,cycle,smart` | (unchanged) | 99 → 99 |

### SAIU
None.

`puzzle` and `morning` are the only two tokens with no ranked composition, and rule 2 lets such tokens go only to free chars for a bet. There is no eligible bet (below), so they stay: removing a live token for nothing is a bet against impressions the Astro pool cannot see (rule 16). `puzzle` also holds ranked compositions in FR (#57, #79) and DE (#76, #85) through its en-GB copy, which says the cluster ranks wherever the SERP is softer than the US one.

### ENTROU
None. What the en-US research offers:

| Candidate | Volume | Fit / score | Why it is not in the field |
|---|---|---|---|
| `tracker` → `sleep tracker` | apple-official 62 | EXPECTED → backlog B4 (= FIX-SLEEP), `depends_on_fix=yes:FIX-SLEEP`; UNWINNABLE (top 3 32.9k-350.6k ratings) | Sleep-tracking bet: by the coordinator's honesty rule it cannot be in the main proposal before the fix ships. It also needs a live token out. Written as the variant `us-fix-sleep-tracker`. |
| `free` + `iphone` → `alarm clock free for iphone` | apple-official 59 | FIT; UNWINNABLE | Price token and Apple trademark, both vetoed (playbook §4; 2.3.7). |
| `led lamp` 54, `cycle tracker` 53 | apple-official | MISMATCH | Never enters a field. |
| `makes`+`get` (alarm that makes you get up, Astro 44, #101), `loudest` (27, #102), `best` (25, #106), `very` (23), `super` (21, #107), `wakeup` (20, #137), `early` (19, #104) and 30 more DOMINATE/CLIMB rows that need a token | all `apple-below-cutoff` | FIT, PARTIAL or EXPECTED; CLIMB | Tails without official volume are feeders, not bets (coordinator). Evicting a live token for one of them repeats iter-02 (pop-5 bets only, −26%) on top of iter-01 (removal, −35%). |

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `gently` | wake up gently #21 | — | FIX-RAMP (1/1 ranked) | default |
| `sunlight` | sunlight alarm #26 | sunlight 54 (LOTTERY) | FIX-LIGHT (1/1 ranked) | CPP-1 luz/amanhecer |
| `fast` | wake up fast #28 | fast 53 (LOTTERY) | — | default |
| `mission` | wake up mission #133 | — | — | default |
| `math` | alarm clock with math #111; math alarm clock #183; alarm math #246 | math 62 (UNWINNABLE) | — | default |
| `puzzle` | **none ranked** | puzzle 63 (UNWINNABLE) | — | default |
| `snooze` | alarm clock no snooze #167; anti snooze alarm #191 | — | — | default |
| `loud` | super loud alarm clock #107; alarm clock loud #139 | loud alarm clock 53 (UNWINNABLE) | — | default |
| `sounds` | sunrise alarm clock sounds #53 | sleep sounds 54 (UNWINNABLE) | FIX-LIGHT (1/1 ranked) | default |
| `dawn` | dawn alarm #73; dawn alarm clock #115 | — | FIX-LIGHT (2/2 ranked) | CPP-1 luz/amanhecer |
| `sun` | sun alarm #130 | — | FIX-LIGHT (1/1 ranked) | CPP-1 luz/amanhecer |
| `lamp` | sunrise lamp #28 | — | FIX-LIGHT (1/1 ranked) | CPP-1 luz/amanhecer |
| `morning` | **none ranked** | — | — | default |
| `sleep` | sunrise sleep #6; sleep cycle alarm #80; sleep alarm #87 | sleep tracker 62 (UNWINNABLE); sleep 60 (UNWINNABLE); sleep cycle 56 (UNWINNABLE); sleep sounds 54 (UNWINNABLE) | FIX-LIGHT (1/3 ranked) | default |
| `cycle` | sleep cycle alarm #80 | sleep cycle 56 (UNWINNABLE) | — | default |
| `smart` | smart wake #196; smart alarm clock #236 | smart 58 (UNWINNABLE) | — | default |

`puzzle` and `morning`: no ranked composition in the US (puzzle alarm clock, alarm puzzle, math puzzle, puzzle alarm and morning alarm are all OUT on 25/11). Kept, see SAIU.

### Front-loading order
Unchanged. No new push entered, and the rank of a protecting token does not depend on its position, so reordering live tokens would only add noise to the diff.

### Per-locale dup check (rule 4)
Name: sunrise, alarm, clock, wake, up. Subtitle: gentle, light, heavy, sleepers. No keyword repeats them. `gently` ≠ `gentle`, `sun` ≠ `sunrise`, `sunlight` ≠ `light`, `sleep` ≠ `sleepers`: different words, each holding its own ranked composition. No category word (Health & Fitness, Lifestyle) in the field.

### Protection map status: ALL COVERED
69 ranked compositions (3 in the top 10, 18 in the top 30), 173 same-locale token references, 0 missing.

### Semantic coherence (rule 8)
"Sunrise Alarm Clock: Wake Up — gentle light, heavy sleepers": an alarm that wakes heavy sleepers fast and gently (loud, snooze, mission, math, puzzle) with a sunrise screen (sunlight, dawn, sun, lamp) and a smart sleep-cycle window (sleep, cycle, smart, sounds, morning). Every token completes "an app that ___".

### CPP (rule 11)
`sunlight`, `lamp`, `dawn`, `sun` → `cpp: CPP-1 luz/amanhecer` (analyst gate: FIX-LIGHT in the store + end of PPO-02 on 18/01 + ≥ 1k search impressions/month in the store). Every other token → default page.

---

## pt-BR (store br)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock Alarme | (unchanged) | 26 |
| subtitle | Despertador com Luz e Missões | (unchanged) | 29 |
| keywords | `anti,acordar,cedo,sono,pesado,soneca,matematica,relogio,forte,alto,manha,dorminhoco,ciclo,amanhecer` | (unchanged) | 99 → 99 |

### SAIU
None. All 14 tokens hold at least one ranked composition (rule 1).

### ENTROU
None: 1 free char.

The three BR terms with official volume are already held by live tokens, so the keywords field has no lever on them:

| Term | Official | Rank | Held by | Jump the analyst sees |
|---|---|---|---|---|
| despertador | 62 | #27 | `despertador`[sub] | #5-8 if despertador → name |
| alarme despertador | 52 | #19 (Astro 25/11; iTunes #71) | `alarme`[name] + `despertador`[sub] | #4-6 if despertador → name |
| relogio despertador | 50 | #29 | `relogio`[kw] + `despertador`[sub] | #14-20 if relogio → subtitle |

That jump is a name change, so it is the variant `br-despertador-name` (section "Variants"), not the main proposal.

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `anti` | anti soneca #4 | — | — | default |
| `acordar` | acordar com luz #5; alarme para acordar cedo #42; despertador para acordar cedo #49; acordar de manha #99 | — | FIX-LIGHT (1/4 ranked) | default |
| `cedo` | alarme para acordar cedo #42; despertador para acordar cedo #49; acorde cedo #54 | — | — | default |
| `sono` | despertador ciclo do sono #34; alarme ciclo do sono #38; alarme sono pesado #51; alarme para sono pesado #59; despertador sono pesado #59 … (+2) | sono 51 (UNWINNABLE) | — | default |
| `pesado` | alarme sono pesado #51; alarme para sono pesado #59; despertador sono pesado #59; despertador para sono pesado #72; sono pesado #146 | — | — | default |
| `soneca` | anti soneca #4; alarme soneca #141 | — | — | default |
| `matematica` | despertador com matematica #27; alarme com matematica #28; alarme matematica #131 | matematica 52 (UNWINNABLE) | — | default |
| `relogio` | relogio despertador forte #24; relogio despertador #29; relogio despertador alto #44; relogio alarme #117 | relogio despertador 50 (DOMINATE, #29 Astro 25/11); relogio 73 (UNWINNABLE) | — | default |
| `forte` | relogio despertador forte #24; alarme forte #177 | — | — | default |
| `alto` | relogio despertador alto #44; alarme alto #210; despertador alto #237 | — | — | default |
| `manha` | despertador de manha #87; acordar de manha #99 | — | — | default |
| `dorminhoco` | despertador dorminhoco #18 | — | — | default |
| `ciclo` | despertador ciclo #28; despertador ciclo do sono #34; alarme ciclo do sono #38 | ciclo 48 (UNWINNABLE) | — | default |
| `amanhecer` | alarme amanhecer #6; despertador amanhecer #8; luz do amanhecer #11 | — | FIX-LIGHT (3/3 ranked) | CPP-1 luz/amanhecer |

### Front-loading order
Unchanged (no new push).

### Per-locale dup check (rule 4)
Name: sunrise, alarm, clock, alarme. Subtitle: despertador, luz, missões. No keyword repeats them. No category word (Saúde e fitness, Estilo de vida).

### Protection map status: ALL COVERED
55 ranked compositions (8 in the top 10, 20 in the top 30), 114 same-locale token references, 0 missing.

### Semantic coherence (rule 8)
"Sunrise Alarm Clock Alarme — despertador com luz e missões": an alarm clock (relogio, alarme, despertador) for heavy sleepers (sono, pesado, dorminhoco) that gets you up early (acordar, cedo, manha) loud and without snoozing (forte, alto, anti, soneca) with math missions (matematica) and a dawn screen (amanhecer, ciclo).

### CPP (rule 11)
`amanhecer` → `cpp: CPP-1 luz/amanhecer` (same gate). Every other token → default page.

---

## es-ES (store es)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock: Alarma | (unchanged) | 27 |
| subtitle | Despertador con Luz y Misión | (unchanged) | 28 |
| keywords | `reto,despertar,temprano,sueno,pesado,matematicas,reloj,fuerte,manana,dormilon,ciclo,amanecer,suave` | (unchanged) | 98 → 98 |

### SAIU
None. All 13 tokens hold ranked compositions (15 of them in the top 10).

### ENTROU
None: 2 free chars, and no ES term with official volume is both honest and missing a token: `despertador gratis` 47 needs a price token (vetoed), `reloj inteligente` 50 and `alarma de lluvia` 59 are MISMATCH, and reloj 70 / alarma 61 / matematicas 50 / despertador 48 are already covered by live tokens (all UNWINNABLE or LOTTERY as solo queries). `reloj despertador` (Astro 32, #102) and `reloj alarma` (Astro 41, #137) are below the official cutoff in ES, so rule 10 gives `reloj` no ticket to the subtitle here.

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `reto` | alarma con reto #6; despertador con reto #9 | — | — | default |
| `despertar` | despertar con luz #4; alarma para despertar temprano #5; despertar temprano #9; despertar suave #16 | — | FIX-LIGHT, FIX-RAMP (2/4 ranked) | default |
| `temprano` | alarma temprano #4; alarma para despertar temprano #5; despertador temprano #7; despertar temprano #9 | — | — | default |
| `sueno` | alarma sueno pesado #7; alarma para sueño pesado #9; despertador sueño pesado #14; sueno pesado #14; despertador para sueño pesado #17 … (+2) | — | — | default |
| `pesado` | alarma sueno pesado #7; alarma para sueño pesado #9; despertador sueño pesado #14; sueno pesado #14; despertador para sueño pesado #17 | — | — | default |
| `matematicas` | alarma con matemáticas #6; despertador con matematicas #19; despertador matematicas #68 | matematicas 50 (UNWINNABLE) | — | default |
| `reloj` | reloj despertador con luz #8; reloj despertador fuerte #37; alarma fuerte y reloj #58; reloj despertador #102; reloj despertador gratis #123 … (+1) | reloj 70 (LOTTERY) | FIX-LIGHT (1/6 ranked) | default |
| `fuerte` | reloj despertador fuerte #37; alarma fuerte y reloj #58; despertador fuerte #100 | — | — | default |
| `manana` | alarma de la mañana #31; alarma mañana #34 | — | — | default |
| `dormilon` | despertador dormilon #34 | — | — | default |
| `ciclo` | despertador ciclo de sueño #22; alarma ciclo de sueño #26 | — | — | default |
| `amanecer` | despertador amanecer #13; alarma amanecer #14; luz de amanecer #26; amanecer #132 | — | FIX-LIGHT (4/4 ranked) | CPP-1 luz/amanhecer |
| `suave` | despertar suave #16; alarma suave #40; despertador suave #90 | — | FIX-RAMP (3/3 ranked) | default |

Known debt, dated 2026-12-02 (rule 5 scope, not rewritten piecemeal): the live field writes `sueno` and `manana` without ñ. Both spellings rank at the same position today (`alarma sueno pesado` #7 = `alarma sueño pesado` #7, `sueno pesado` #14 = `sueño pesado` #14), and both tokens hold ranked compositions, so they are not touched in this iteration. The same debt applies to es-MX.

### Front-loading order
Unchanged (no new push).

### Per-locale dup check (rule 4)
Name: sunrise, alarm, clock, alarma. Subtitle: despertador, luz, misión. No keyword repeats them (`despertar` ≠ `despertador`). No category word (Salud y forma física, Estilo de vida).

### Protection map status: ALL COVERED
59 ranked compositions (15 in the top 10, 29 in the top 30), 123 same-locale token references, 0 missing.

### Semantic coherence (rule 8)
"Sunrise Alarm Clock: Alarma — despertador con luz y misión": an alarm clock (reloj, alarma, despertador) that wakes heavy sleepers early (despertar, temprano, manana, sueno, pesado, dormilon) loud or soft (fuerte, suave) with a challenge (reto, matematicas) and a dawn screen (amanecer, ciclo).

### CPP (rule 11)
`amanecer` → `cpp: CPP-1 luz/amanhecer` (same gate). Every other token → default page.

---

## es-MX (store mx; also read by the AR and US storefronts)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock: Alarma | (unchanged) | 27 |
| subtitle | Despertador con Luz y Misión | (unchanged) | 28 |
| keywords | `reto,despertar,temprano,sueno,pesado,matematicas,reloj,fuerte,manana,dormilon,ciclo,amanecer,suave` | (unchanged) | 98 → 98 |

es-MX stays byte-identical to es-ES. This is not a copied field (rule 13): MX's own protection map (40 ranked compositions) pins the same 13 tokens, and MX's own research offers nothing that fits in 2 chars.

### SAIU
None. All 13 tokens rank in MX (weakest: `manana`, #158 and #165; still an asset under rule 1).

### ENTROU
None. MX terms with official volume:

| Term | Official | Fit / score | Status |
|---|---|---|---|
| reloj alarma | 54 | FIT, CLIMB, OUT | `reloj`[kw] + `alarma`[name] are both live: nothing to add. Analyst: top 50 with kw only, top 30 if reloj → subtitle. |
| alarmas para despertar | 50 | FIT, UNWINNABLE | `despertar`[kw] live; the name has the singular `alarma`. The plural `alarmas` costs 8 chars with its comma and there are 2. |
| reloj 70, alarma 63, matematicas 57, despertador 45 | — | PARTIAL/FIT, LOTTERY or UNWINNABLE solo | Covered by live tokens, feeders only. |
| alarma gratis 43, despertador gratis 42 | — | FIT | Price token vetoed. |
| reloj inteligente 51, reloj digital 43 | — | MISMATCH | Never enters. |

MX has 1.2 search impressions/day and 0 installs in 30 days (analyst note), so even a correct bet would not show up in the primary metric.

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `reto` | despertador con reto #13; alarma con reto #17 | — | — | default |
| `despertar` | despertar con luz #4; despertar suave #23; alarma para despertar temprano #29; despertar temprano #33 | alarmas para despertar 50 (UNWINNABLE) | FIX-LIGHT, FIX-RAMP (2/4 ranked) | default |
| `temprano` | alarma para despertar temprano #29; alarma temprano #31; despertador temprano #33; despertar temprano #33 | — | — | default |
| `sueno` | despertador para sueño pesado #37; despertador sueño pesado #37; alarma sueno pesado #38; despertador ciclo de sueño #38; alarma para sueño pesado #39 … (+2) | — | — | default |
| `pesado` | despertador para sueño pesado #37; despertador sueño pesado #37; alarma sueno pesado #38; alarma para sueño pesado #39; sueno pesado #44 | — | — | default |
| `matematicas` | despertador con matematicas #40; alarma con matemáticas #43 | matematicas 57 (UNWINNABLE) | — | default |
| `reloj` | reloj despertador con luz #12; reloj despertador fuerte #64; alarma fuerte y reloj #197; reloj despertador gratis #200 | reloj alarma 54 (CLIMB); reloj 70 (LOTTERY) | FIX-LIGHT (1/4 ranked) | default |
| `fuerte` | reloj despertador fuerte #64; alarma fuerte y reloj #197 | — | — | default |
| `manana` | alarma mañana #158; alarma de la mañana #165 | — | — | default |
| `dormilon` | despertador dormilon #74 | — | — | default |
| `ciclo` | despertador ciclo de sueño #38; alarma ciclo de sueño #40 | — | — | default |
| `amanecer` | despertador amanecer #26; luz de amanecer #30; alarma amanecer #33; amanecer #176 | — | FIX-LIGHT (4/4 ranked) | CPP-1 luz/amanhecer |
| `suave` | despertar suave #23 | — | FIX-RAMP (1/1 ranked) | default |

### Front-loading order
Unchanged (no new push).

### Per-locale dup check (rule 4)
Checked against es-MX's own name and subtitle (identical to es-ES today): no repeats, no category word.

### Protection map status: ALL COVERED
40 ranked compositions (2 in the top 10, 12 in the top 30), 90 same-locale token references, 0 missing.

### Semantic coherence (rule 8)
Same sentence as es-ES; every token completes "an app that ___".

### CPP (rule 11)
`amanecer` → `cpp: CPP-1 luz/amanhecer` (same gate). Every other token → default page.

---

## de-DE (store de; primary index of DE/AT/CH)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock: Wecker | (unchanged) | 27 |
| subtitle | Sanftes Licht, Tiefschläfer | (unchanged) | 27 |
| keywords | `aufwachen,aufstehen,schlummern,mathe,mission,laut,morgen,langschläfer,schlafzyklus,sonnenaufgang` | `uhr,aufwachen,aufstehen,schlummern,mathe,mission,laut,morgen,langschläfer,schlafzyklus,sonnenaufgang` | 96 → 100 |

### SAIU
None.

### ENTROU (1 bet, in the 4 free chars)
| Token | Composition with volume | volume_source | Fit | Score | Thesis | Target D28 | depends_on_fix | cpp |
|---|---|---|---|---|---|---|---|---|
| `uhr` | `uhr wecker` | **apple-official 55** (Astro 56) | FIT (alarm clock basics, F1) | CLIMB | `wecker` is already in the name; `uhr` is the only missing word. We are OUT (Astro 25/11) and absent from the iTunes list (154 results). The proxy top 10 has 6 apps of the niche and is not closed by ratings: Clock/Apple 2.1k, Wecker & Timer 1.6k, an app with 13 ratings at #3 and one with 4 ratings at #9, next to Wecker für mich 11.6k and Alarmy 15.3k. Also completes `wecker uhr` (pop 5, LOTTERY, feeder). | OUT → top 50-100 (analyst) | no | default |

It is the only token with official volume that fits: 3 letters + comma = the 4 free chars. Not a light, gentle or sleep-tracking term.

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `aufwachen` | licht aufwachen #14; sanft aufwachen #15; morgens aufwachen #90; wecker aufwachen #135; besser aufwachen #170 … (+1) | — | FIX-LIGHT, FIX-RAMP (2/6 ranked) | default |
| `aufstehen` | morgens aufstehen #75; aufstehen #121 | — | — | default |
| `schlummern` | schlummern #82 | — | — | default |
| `mathe` | mathe alarm #78; wecker mathe #79; mein mathe wecker #81; wecker mit mathe #89 | mathe 54 (UNWINNABLE) | — | default |
| `mission` | wecker mission #78; mission alarm #88; mission wecker #90 | — | — | default |
| `laut` | wecker extrem laut #108; wecker laut #129 | laut 59 (LOTTERY) | — | default |
| `morgen` | morgen wecker #95 | — | — | default |
| `langschläfer` | wecker für langschläfer #8; langschlafer #10; wecker langschläfer #12 | — | — | default |
| `schlafzyklus` | schlafzyklus wecker #25; wecker schlafzyklus #27 | — | — | default |
| `sonnenaufgang` | sonnenaufgang-wecker #11; wecker mit sonnenaufgang #12; lichtwecker sonnenaufgang #20; sonnenaufgang licht #30; wecker sonnenaufgang #95 … (+2) | — | FIX-LIGHT (7/7 ranked) | CPP-1 luz/amanhecer |

`langschläfer` keeps its umlaut (rule 5 scope: native spelling in de).

### Front-loading order
| # | Token | Class |
|---|---|---|
| 1 | uhr | CLIMB new bet (official volume) |
| 2-11 | aufwachen, aufstehen, schlummern, mathe, mission, laut, morgen, langschläfer, schlafzyklus, sonnenaufgang | protect, live order kept (position does not affect their rank) |

### Per-locale dup check (rule 4)
Name: sunrise, alarm, clock, wecker. Subtitle: sanftes, licht, tiefschläfer. `uhr` is in neither; no keyword repeats them. No category word (Gesundheit und Fitness, Lifestyle).

### Protection map status: ALL COVERED
86 ranked compositions (7 in the top 10, 27 in the top 30), 117 same-locale token references, 0 missing. Nothing was removed, so nothing can be orphaned.

### Semantic coherence (rule 8)
"Sunrise Alarm Clock: Wecker — sanftes Licht, Tiefschläfer": an alarm clock (Wecker, Uhr) that gets late and deep sleepers up in the morning (aufwachen, aufstehen, morgen, langschläfer) loud and without dozing off again (laut, schlummern) with math missions (mathe, mission) and a sunrise screen inside a sleep-cycle window (sonnenaufgang, schlafzyklus). `uhr` completes "an app that is a Wecker-Uhr".

### CPP (rule 11)
`sonnenaufgang` → `cpp: CPP-1 luz/amanhecer` (same gate). `uhr` and every other token → default page.

---

## fr-FR (store fr; also read by CH, BE and the US storefront)

| Field | Live | Proposed | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock : Réveil | (unchanged) | 28 |
| subtitle | Lumière douce, sommeil lourd | (unchanged) | 28 |
| keywords | `defis,leger,se lever,tot,reveiller,alarme,aube,matin,gros dormeur,fort,maths,cycle,sonnerie,mission` | (unchanged) | 99 → 99 |

### SAIU
None. All 14 tokens rank; fr-FR is the store with the most ranked compositions (93, 22 of them in the top 10).

### ENTROU
None: 1 free char. FR terms with official volume:

| Term | Official | Fit / score | Status |
|---|---|---|---|
| alarme réveil | 50 | FIT, CLIMB, #99 | `alarme`[kw] + `réveil`[name] both live. Analyst: #50-69 if alarme → subtitle. Not written as a variant, see "Considered, not written". |
| horloge | 69 | PARTIAL (bare "clock"), LOTTERY | Feeder only, never a solo bet; 8 chars with its comma, 1 free. |
| calcul mental | 54 | PARTIAL (math games lead), LOTTERY | Two words, no room, wrong intent as a solo query. |
| réveil 61, alarme 60, sommeil 59, sonnerie 53, maths 51, alarm 49 | — | UNWINNABLE or LOTTERY solo | Covered by live tokens, feeders only. |
| réveil gratuit | 55 | FIT, #156 | Price token vetoed. |
| sleep cycle | 58 | PARTIAL, UNWINNABLE | Lives in en-GB (FR's second index). |
| alarmy | 64 | MISMATCH | Competitor brand, blocker. |

### MANTÉM
| Token | Ranked compositions it protects (Astro 25/11, best first) | Official volume it carries | depends_on_fix | cpp |
|---|---|---|---|---|
| `defis` | réveil défis #27 | — | — | default |
| `leger` | réveil phase sommeil léger #1; réveil sommeil léger #1; reveil leger #2; sommeil léger #4 | — | FIX-RAMP (2/5 ranked) | default |
| `se lever` | se lever tôt #11; lever tôt #17; se lever le matin #18; se lever #32 | — | — | default |
| `tot` | se réveiller tôt #9; se lever tôt #11; lever tôt #17; réveil tôt #19 | — | — | default |
| `reveiller` | se réveiller tôt #9; se réveiller le matin #18; se réveiller #26; reveiller #58 | — | — | default |
| `alarme` | alarme sommeil lourd #5; alarme douce #7; réveil alarme maths #46; réveil alarme forte #55; alarme gros dormeur #62 … (+7) | alarme reveil 50 (CLIMB, #99 Astro 25/11); alarme 60 (UNWINNABLE) | FIX-RAMP (1/13 ranked) | default |
| `aube` | réveil aube #23; aube #71 | — | FIX-LIGHT (2/2 ranked) | CPP-1 luz/amanhecer |
| `matin` | se lever le matin #18; se réveiller le matin #18; réveille-matin #97; réveil matin gratuit #110; reveille matin #111 … (+3) | — | — | default |
| `gros dormeur` | réveil gros dormeur #57; réveil pour gros dormeur #57; alarme gros dormeur #62; gros dormeur #63 | — | — | default |
| `fort` | réveil fort #51 | — | — | default |
| `maths` | réveil maths #41; réveil alarme maths #46; alarme maths #64 | maths 51 (LOTTERY) | — | default |
| `cycle` | réveil cycle sommeil #40; réveil cycle #41; réveil cycle de sommeil #41; cycle du sommeil #143; cycle sommeil #160 | sleep cycle 58 (UNWINNABLE) | — | default |
| `sonnerie` | sonnerie douce #14; sonnerie de réveil #47; sonnerie réveil #52 | sonnerie 53 (UNWINNABLE) | FIX-TONES (1/3 ranked) | default |
| `mission` | réveil mission #112; alarme mission #139; mission alarm #154 | — | — | default |

`se lever` stays as one phrase: `se lever tôt` #11 and `se lever le matin` #18 rank on it, and the 3 chars that `se ` would free buy nothing (no 3-letter token with volume in the FR research).

### Front-loading order
Unchanged (no new push).

### Per-locale dup check (rule 4)
Name: sunrise, alarm, clock, réveil. Subtitle: lumière, douce, sommeil, lourd. No keyword repeats them (`alarme` ≠ `alarm`, `reveiller` ≠ `réveil`). No category word (Forme et santé, Style de vie).

### Protection map status: ALL COVERED
93 ranked compositions (22 in the top 10, 33 in the top 30), 176 same-locale token references, 0 missing.

### Semantic coherence (rule 8)
"Sunrise Alarm Clock : Réveil — lumière douce, sommeil lourd": an alarm (réveil, alarme, sonnerie) that gets heavy sleepers up early in the morning (se lever, tot, reveiller, matin, gros dormeur, fort) with challenges (defis, maths, mission) and a light-sleep, dawn-style wake (leger, aube, cycle).

### CPP (rule 11)
`aube` → `cpp: CPP-1 luz/amanhecer` (same gate). Every other token → default page.

---

## Variants (`proposed/variants/<variant-name>/<locale>/`)

Both were run through `validate_proposed.py` in a scratch mirror of the iteration: 0 BLOCKER, 0 WARN each.

### Variant 1 — `br-despertador-name` (pt-BR name + subtitle; keywords unchanged)

| Field | Live | Variant | Chars |
|---|---|---|---|
| name | Sunrise Alarm Clock Alarme | Sunrise: Alarme Despertador | 26 → 27 |
| subtitle | Despertador com Luz e Missões | Alarm Clock com Luz e Missões | 29 → 29 |
| keywords | `anti,acordar,cedo,sono,pesado,soneca,matematica,relogio,forte,alto,manha,dorminhoco,ciclo,amanhecer` | (unchanged) | 99 |

**What it is.** A swap with no word dropped: `despertador` goes subtitle → name, `alarm` and `clock` go name → subtitle. Every live word stays in name + subtitle, so the rule-7 blocker ("drops a word ranked ≤ #30") does not apply. Script check: 0 compositions uncovered, 36 token references change field in 31 ranked compositions.

**Why (rule 10).** The three BR terms with official volume all turn on `despertador`, and all three already rank on live tokens:

| Term | volume_source | Rank today | Analyst target with despertador → name |
|---|---|---|---|
| despertador | apple-official 62 | #27 | #5-8 |
| alarme despertador | apple-official 52 | #19 | #4-6 (the name would carry the exact phrase) |
| relogio despertador | apple-official 50 | #29 | better than #29; `relogio` stays in keywords |

`serp=itunes-api` on the three rows (proxy the coordinator accepted for apple-official terms). Clock/Apple, Alarmy 21.2k and Despertador para mim 29k hold the top 5, so the realistic prize is positions 4-8.

**What it costs (every ranked composition it touches).**
- Demoted, name → subtitle (`alarm`, `clock`): sunrise alarm clock #2 (Astro 26, below cutoff), sunrise alarm #18, math alarm clock #106, smart alarm clock #115, wake up alarm #143, alarm clock for heavy sleepers #177, alarm clock #229. Mitigation that I cannot measure: en-GB, the second index of the BR storefront, carries "Sunrise Alarm Clock" in its name.
- Phrase split (`despertador` leaves the field where `luz` and `missões` stay): despertador com luz #5, despertador com missões #33, despertador missoes #54, despertador de luz #189, despertador luz #193. Still covered across name + subtitle; the same-field phrase is lost.
- Promoted, subtitle → name (`despertador`): despertador sunrise #4, despertador amanhecer #8, despertador dorminhoco #18, alarme despertador #19, relogio despertador forte #24, despertador #27, despertador com matematica #27, despertador ciclo #28, relogio despertador #29, despertador ciclo do sono #34, relogio despertador alto #44, despertador para acordar cedo #49, despertador sono pesado #59, despertador para sono pesado #72, despertador de manha #87, despertador matematico #231, despertador alto #237.
- Display: the BR store name stops showing "Alarm Clock" and the subtitle becomes bilingual.
- Lab evidence against: 0 of 5 name/subtitle rewrites raised search impressions (−3% to −38%, rule 7). Those dropped words and this one drops none, but no lab measurement says a field swap is safe.

**Rules.** Rule 7 did not fire (no exact-dup waste in the live subtitle), so this cannot be the main proposal; it is a variant by the coordinator's instruction. Rule 10 is met only through the coordinator's proxy decision (`SERP Measured = no`). The "com Luz" promise is neither added nor removed.

### Variant 2 — `us-fix-sleep-tracker` (en-US keywords; name and subtitle unchanged)

**Use only if FIX-SLEEP ships in the same carrier version.** Otherwise the en-US main proposal (unchanged) stands.

| Field | Live | Variant | Chars |
|---|---|---|---|
| keywords | `gently,sunlight,fast,mission,math,puzzle,snooze,loud,sounds,dawn,sun,lamp,morning,sleep,cycle,smart` | `gently,sunlight,fast,mission,math,puzzle,snooze,loud,sounds,dawn,sun,lamp,tracker,sleep,cycle,smart` | 99 → 99 |

| | Token | Reason |
|---|---|---|
| SAIU | `morning` | **Custo aceito 1 of 2 (rule 16).** No ranked composition in any store: `morning alarm` is OUT in the US (Astro 25), `morning routine` lost its other half (`routine`) in iter-01, and unlike `puzzle` it holds no rank elsewhere through en-GB. "No tracked composition" is not "no impressions": this is a bet against what the pool cannot see. |
| ENTROU | `tracker` | `sleep tracker`, apple-official 62. `expected → backlog: B4 Honest sleep tracking (= FIX-SLEEP)`, `depends_on_fix=yes:FIX-SLEEP`. Also completes `alarm clock & sleep tracker`, `sleep tracker free`, and `sleep cycle tracker` (B4b, which stays EXPECTED after the fix). |

Trade-offs to weigh:
- **Rule 3.** The target is scored UNWINNABLE (top 3 with 32.9k-350.6k ratings), so this is not a winnability bet. It is the return of a token that iter-01 removed from en-US together with `routine`; search impressions in US/BR/ES/MX fell 35% afterwards, confounded by the prints and the paywall of 1.4.0.
- We were OUT on `sleep tracker` even while `tracker` was live (iter-01's own hypothesis text), so there is no position target. The only read is US search impressions.
- It is not the main bet (coordinator), and it is the only new sleep-tracking term in the whole proposal.

### Considered, not written

| Idea | Official term behind it | Why there is no variant |
|---|---|---|
| fr-FR `alarme` → subtitle | alarme réveil 50, #99 → #50-69 (analyst) | The subtitle has 2 free chars, so a word must leave it, and all four rank in the top 10: lumière (#2, #5, #6), douce (#2, #6, #7), sommeil (#1, #4, #5), lourd (#4, #5, #9). That is a rule-7 blocker for a prize outside the visible positions. The natural wording ("Alarme douce") would also add a gentle-alarm promise that rides on FIX-RAMP. |
| es-MX `reloj` → subtitle ("Reloj Despertador Luz y Misión", 30 chars, no word dropped, frees 6 kw chars) | reloj alarma 54, OUT → top 30 (analyst) | Top 30 earns no impressions and MX has 1.2 search impressions/day. A subtitle rewrite with nothing to win. Worth revisiting with a measured SERP or once MX has traffic. |
| de-DE `aufgaben` in keywords | wecker mit aufgaben 49, FIT, CLIMB, #196 → #137-176 | Needs 9 chars; 0 are free after `uhr`. The cheapest eviction is `schlummern` (holds only the solo query `schlummern` #82, PARTIAL, pop 5): 96 − 11 + 9 + 4 = 98 chars. Not written: it breaks rule 1 for a D28 target that earns no impressions. One line to produce if the coordinator wants the trade. |
| en-US `puzzle`/`morning` → below-cutoff tails | none (all apple-below-cutoff) | See en-US ENTROU. |
| en-GB as overflow | — | en-GB is the second index of BR/ES/MX/DE/FR (the analyst's maps show `[kw(en-GB)]` tokens holding ranks in FR, DE and BR) and has 6 free chars, but this iteration has no gb research (the validator would block any new token) and no official-volume token of ≤ 5 letters is waiting. Out of scope. |

---

## Headline terms the coordinator asked about

| Term | Store | State | What this proposal does |
|---|---|---|---|
| alarme despertador | BR | apple-official 52, #19 (Astro 25/11; iTunes #71, the proxy disagrees and the App Store order wins) | Held by `alarme`[name] + `despertador`[sub], both untouched. The jump to #4-6 needs `despertador` in the name: variant 1. |
| despertador amanecer | ES | #13 in both sources; PARTIAL, `depends_on_fix=yes:FIX-LIGHT`; Astro 32, below the official cutoff | Held by `despertador`[sub] + `amanecer`[kw], both untouched. No promotion (rule 10: below cutoff) and no new light token. Position without measurable impressions. |
| sunrise alarm | all | #18-21 (US 21, BR 18, ES 20, MX 18, DE 20, FR 35); below cutoff everywhere | Both words are in the name in every locale: no field lever. Kept. |
| sunrise | BR | #150, in the name and still far: polysemy (sunrise-time, beach, gym apps) | Feeder only, as the analyst says: it carries `sunrise alarm clock` #2 and `despertador sunrise` #4. No char spent on it; it stays because it is the brand. |

## Tokens with official volume still missing after this iteration

| Locale | Token | Term (official) | Why it is still out |
|---|---|---|---|
| de-DE | `aufgaben` | wecker mit aufgaben 49 (FIT, CLIMB #196) | No room: 0 free chars after `uhr`, all 10 live tokens rank. Next in line for de-DE. |
| de-DE | `schlaf`, `schlaftracker` | schlaf 51 (PARTIAL), schlaftracker 56 (EXPECTED, FIX-SLEEP) | UNWINNABLE; sleep-tracking term before the fix; no room. |
| de-DE | `kostenlos`, `iphone` | wecker kostenlos 58, wecker iphone kostenlos 55 | Price token / Apple trademark vetoed. |
| en-US | `tracker` | sleep tracker 62 (EXPECTED, FIX-SLEEP, UNWINNABLE) | Variant 2 only. |
| en-US | `free`, `iphone` | alarm clock free for iphone 59 | Vetoed. |
| pt-BR | `missao` | missao 48 (PARTIAL: bare mission word, LOTTERY) | Feeder only; 7 chars with its comma, 1 free. The subtitle has the plural `Missões`. |
| pt-BR | `iphone` | despertador iphone 47 | Vetoed until 2.3.7 is cleared. |
| es-ES | `gratis` | despertador gratis 47 | Price token vetoed. Nothing honest is missing in ES. |
| es-MX | `alarmas` | alarmas para despertar 50 (FIT, UNWINNABLE) | No room (2 free); the name has the singular. |
| es-MX | `gratis` | alarma gratis 43, despertador gratis 42 | Vetoed. |
| fr-FR | `horloge` | horloge 69 (PARTIAL, LOTTERY) | Feeder only; no room (1 free). |
| fr-FR | `calcul`, `mental` | calcul mental 54 (PARTIAL, LOTTERY) | Math-game intent; no room. |
| fr-FR | `gratuit` | réveil gratuit 55 | Vetoed. |
| de-DE, fr-FR | `alarmy` | alarmy 64 | Third-party brand: blocker (rule 14). |

Covered already, nothing to add: MX `reloj alarma` 54 (`reloj`[kw] + `alarma`[name]); BR `despertador` 62, `alarme despertador` 52, `relogio despertador` 50; FR `alarme réveil` 50; DE `wecker` 65, `laut` 59, `mathe` 54.

## Honesty flags for the reporter

1. **The subtitle promises light in all six locales and I did not touch it**: "Gentle Light" (en-US), "com Luz" (pt-BR), "con Luz" (es-ES, es-MX), "Sanftes Licht" (de-DE), "Lumière douce" (fr-FR). The store build (1.4.0) shows the sunrise gradient only with the app open in the foreground after the alarm is already ringing; the fit-checker classes these as PARTIAL-conditional. Softening the subtitle would drop words ranked in the top 30 in every store: light (wake up light #9 US), gentle (gentle sunrise alarm #22 US), luz (acordar/alarme/despertador com luz #5 BR; despertar con luz #4 ES and MX), licht (licht wecker #7 DE), lumière and douce (réveil lumière douce #2 FR). That is a rule-7 blocker unless João asks for that exact change. The honest route is that FIX-LIGHT and FIX-RAMP ship in the carrier version; if the carrier ships without them, the promise stays conditional and João decides.
2. **No new light, gentle or sleep-tracking token entered any main field.** `uhr` is none of those. The only such term in the whole proposal is `tracker`, isolated in variant 2 and tied to FIX-SLEEP.
3. **Live tokens that ride on a fix and stay** (ranked; coordinator: keep): en-US `sunlight`, `dawn`, `sun`, `lamp` (FIX-LIGHT) and `gently` (FIX-RAMP); pt-BR `amanhecer` (FIX-LIGHT); es-ES and es-MX `amanecer` (FIX-LIGHT) and `suave` (FIX-RAMP); de-DE `sonnenaufgang` (FIX-LIGHT); fr-FR `aube` (FIX-LIGHT), `leger` (réveil léger, FIX-RAMP) and `sonnerie` (sonnerie douce, FIX-TONES). The per-token column is in each MANTÉM table.
4. **Carrier.** Not decided here. Every field needs a new version (no editable version today). PPO-02 is running with 75% of the traffic until 18/01 and João closes PPO tests himself, so whether a release interferes with it has to be checked before the carrier date is set.

## Rules traded off

| Rule | What happened |
|---|---|
| 1 (protection map stays) | Kept in full: 0 tokens removed in the main proposal, 402 of 402 ranked compositions covered. |
| 2 vs 16 (en-US `puzzle`, `morning`) | Rule 2 would let them go, but only to fund a bet, and no eligible bet exists. They stay. |
| 3 (≤ 3 new bets) | 1 in de-DE, 0 elsewhere. Variant 2 adds 1 in en-US against an UNWINNABLE score, declared above. |
| 5 (budget 95-100, no filler) | de-DE 100; the others 98-99, untouched. No filler entered. |
| 6 (front-loading) | Applied in de-DE (`uhr` first). Not applied to the unchanged fields: no push to front-load. |
| 7 / 10 (name and subtitle) | Stable in the main proposal. The one name change that official volume supports is variant 1, with its cost listed. |
| 13 (own field per locale) | es-MX is identical to es-ES because its own protection map pins the same tokens, not because it was copied. |
| 17 (impressions need volume) | One bet with official volume (`uhr wecker` 55), projected outside the visible positions. Statement in section 0. |
| 18 (EXPECTED) | No EXPECTED term in the main proposal. Variant 2: `tracker` → `expected → backlog: B4 Honest sleep tracking (= FIX-SLEEP)`; the row exists in `feature_backlog.md`. |
| 19 (no ads) | No ad word in any field or variant. |

## Validator

```
$ bash scripts/validate_proposed.sh iterations/2026-12-02_iter-03-text

6 locales · 0 BLOCKER · 0 WARN
```

No WARN to justify. Variants `br-despertador-name` and `us-fix-sleep-tracker`, checked the same way in a scratch mirror: `1 locales · 0 BLOCKER · 0 WARN` each.

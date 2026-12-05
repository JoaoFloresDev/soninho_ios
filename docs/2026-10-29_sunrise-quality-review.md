# Sunrise — review de qualidade do sono e do despertar inteligente (29/10/2026)

Pedido do João (29/10): "faz um review do sunrise com o fable no modo mais forte, para realmente chegar em um produto de qualidade, já que ele está tendo esses problemas de não gerar um bom relatório de sono nem despertar na hora melhor". Sintoma nº 1, literal: "ele tá sempre tocando na hora padrão, sem o smart dos 15 ou 30 min".

Escopo: diagnóstico com causa raiz (A), o produto certo (B), plano priorizado (C). Nada de código do app foi alterado nem commitado; as mudanças de 29/10 (luz + estatísticas honestas) continuam sem commit na árvore. Simulações rodaram num harness fora do repo, com cópias INTACTAS dos arquivos do motor.

Fontes: HEAD `6b9a874` + diff de hoje; `docs/2026-10-29_sunrise-expectation-fix.md`; `REVIEW-BACKLOG.md`; memória do lab (reescrita 01-02/09); GA4 stream 15535183444 (property 549968658, compartilhada); `dashboard.json`; e-mail da assinante (sem dados pessoais aqui); pesquisa web com fonte (§6); implementações abertas com licença (§7).

---

## 0. Resumo executivo

- **O despertar inteligente quase nunca antecipa por desenho, não por azar.** No decisor atual, 10 min parado vira "profundo" (score 0) e a mudança de postura vale no máximo 0,36 — abaixo da barra final 0,40. Resultado medido com o motor real: na noite típica (virada a cada ~25 min) dispara em **8%** das noites; quando dispara, na mediana a **3-6 min** do horário fixo. `SleepStagingEngine.swift:329-336` + `:241-271`, `SmartWakeDecider.swift:24-36`.
- **O relatório inventa estrutura e colapsa com ruído.** "Profundo" = 10 min imóvel, "REM" = relógio de 90 min (`SleepStagingEngine.swift:398-424`). Com 1% dos segundos a 2× o ruído (vibração, parceiro na cama) a escala da noite cai pro piso 0,01 e a noite sai **87% leve**; com 3% sai **77% leve + 23% acordado** (`SleepStagingEngine.swift:128-139,76,88,347`). Nenhum sensor de colchão mede REM/profundo (κ 0,08 só com movimento — Walch 2019).
- **A nota premia quem se mexe mais.** Bandas 15-25% de profundo/REM aplicadas a rótulos de imobilidade: sono agitado 92, sono calmo 63, mesa de cabeceira 61 (`SleepQualityScorer.swift:20-22,55-74`).
- **O produto manda o celular pro lugar errado.** O smart wake exige colchão; a instrução só existe na aba Sono; o editor do alarme não diz nada; e a luz nova (hoje) pede **mesa de cabeceira**, que zera o smart wake naquela noite (`sunrise_light_edit_hint`, `bedside_stats_note`; simulação S3-A: 0 eventos).
- **A cadeia inteira nunca foi provada numa noite real** (keep-alive 8 h, acelerômetro com tela bloqueada, AlarmKit `fireNow` no lock screen). O GA4 não separa `smart_wake_autoarm` de `smart_wake_early` (dimensões registradas hoje, valem daqui pra frente).
- Primeiro passo: trocar o decisor por uma regra **arousal-first** (movimento manda, estágio não veta), consertar a escala da noite, dizer ao usuário o que o app precisa antes de dormir, e explicar de manhã por que tocou (ou não tocou) antes. Depois, 3 noites de protocolo no device.

---

## 1. Cadeia do dado (sensor → feature → epoch → estágio → decisão / relatório)

| Elo | Onde | O que faz | Números-chave |
|---|---|---|---|
| Sensor | `MotionSleepMonitor.swift:333-356` | `CMMotionManager` 50 Hz na `motionQueue` | `sampleRate 50` (:66) |
| Feature/segundo | `MovementFeatureExtractor.swift:185-213` | variância média dos 3 eixos por 1 s; índice = √(var − 4·piso) | `deadbandMargin 4` (:64), `activeMargin 8` (:66) |
| Piso de ruído | `MovementFeatureExtractor.swift:252-264` | segue o segundo MAIS QUIETO de cada minuto, EMA 0,1 | `initialNoiseVariance 8e-6` (:70), mínimo `1e-7` (:68) |
| Feature/minuto | `MovementFeatureExtractor.swift:215-247` | `activityIndex` = soma dos índices; `activeSeconds`; `maxBurst`; `postureChanged` (ângulo z > 0,75° em blocos de 5 s, :268-285) | |
| Epoch | `SleepStagingEngine.swift:181-199` | minuto com ≥ 600 amostras vira epoch; senão gap | `minimumSamplesPerMinute 600` |
| Escala da noite | `SleepStagingEngine.swift:128-139` | `turnScale` = mediana dos minutos com atividade > 0 e ≤ 10 s ativos | piso `0.01` (:88), fallback `0.05` (:87) |
| Evento | `SleepStagingEngine.swift:50-53` | postura mudou OU atividade > 0,15 × `turnScale` | `eventFraction 0.15` (:76) |
| Sono/vigília | `SleepStagingEngine.swift:357-377` | kernel Cole-Kripke [106,54,58,76,230,74,67] sobre atividade/escala (cap 4); ≥ 1,0 = acordado; ≥ 20 s ativos = acordado; ronco ≥ 20 s veta | `wakeScore 1.0` (:68) |
| Profundidade | `SleepStagingEngine.swift:379-413` | run de imobilidade ≥ 10 min = profundo (3 primeiros = leve); < 10 = leve | `deepRunMinutes 10` (:92) |
| REM | `SleepStagingEngine.swift:417-424` | após 90 min da sessão, posição > 0,55 do ciclo de 90 min → REM em vez de profundo | relógio fixo em `sessionStart` |
| Prontidão | `SleepStagingEngine.swift:241-271` | 0,55 × estágio (acordado 1 / leve 0,7 / REM 0,45 / profundo 0, 3 epochs SETTLED = 2-4 min atrás) + 0,45 × arousal (postura 0,8 / evento 0,5 × recência, movimento ao vivo) | `phaseReadiness` :329-336 |
| Decisão | `SmartWakeDecider.swift:74-104` | dentro da janela; calibrado (≥ 5 epochs) e ≥ 15 min de sono; nada antes de 15% salvo score ≥ 0,92; barra 0,92 → 0,40 linear; 2 min consecutivos | `Tuning` :24-36 |
| Disparo | `MotionSleepMonitor.swift:543-578` | ledger + supressão + `SystemAlarmScheduler.fireNow` (AlarmKit `.fixed(agora+3 s)`, `:91-106`); fallback in-app | `fireNow` exige `owns` (:94) |
| Relatório | `SleepNightRecorder.swift:47-62` → `SleepQualityScorer.swift:28-95` → `SleepAnalysisView.swift` | spans por fase, nota por bandas, cards "Deep/REM % of total" | |

Quem liga a sessão à noite: `.background` → `BackgroundAlarmPlayer.startBackgroundKeepAlive` (`soninhoApp.swift:152-156`, `BackgroundAlarmPlayer.swift:93-139`) → tick de 15 s `checkAlarmTimes` (`:322-393`) → `SmartAlarmAutoArm.checkAndArmIfDue` (`SmartAlarmAutoArm.swift:72-79`) → `startAlarmOnlyMonitoring` a `ocorrência − (janela + 90 min)` (`:26,62-66`; `MotionSleepMonitor.swift:172-201`).

---

## 2. Método e evidência

- **Harness** (`/private/tmp/claude-501/-Users-joaoflores-Documents-GambitStudio/907c59fe-84c8-498e-80d7-0341fac62c0c/scratchpad/harness/`): `swiftc -O` com cópias intactas de `MovementFeatureExtractor`, `SleepStagingEngine`, `SmartWakeDecider`, `SleepQualityScorer` + `SyntheticNight` da suíte; `main.swift` gera noites de 50 Hz com RNG semeado (ruído gaussiano 2,5 mg, viradas de 2-4 s a 0,03-0,06 g, inclinação 0,8-2,3°), toca a janela minuto a minuto e compara a regra ATUAL com uma regra PROPOSTA (§8, P1). Resultado bruto em `s1_montecarlo.txt`; comandos: `./sim s2 s3 s4 s5`, `./sim s1`.
- **Suíte do app**: 120 testes (97 + 23 de hoje) passaram no simulador pela sessão de hoje (`docs/2026-10-29_sunrise-expectation-fix.md §4`). A re-execução desta revisão foi interrompida a pedido do coordenador (Mac com load 130-170, disco 4,5 GB) e fica pra quando o simulador for liberado; os cenários novos abaixo rodaram no harness, com o mesmo motor.
- **GA4** (`ga4_pull.py --stream 15535183444`): 30 d — 224 usuários ativos, 185 novos, `core_action` 849/133 usuários, `feature_used` 618/109, `permission_result` 852/128, `paywall_shown` 223/172, `purchase_success` 11, `review_prompt_requested` 17. 60 d — `core_action` 2053/303, `feature_used` 1268/247, `permission_result` 1343/307, `first_open` 464, `purchase_success` 18, `app_exception` 6/4. **Nenhuma dimensão custom registrada**: `name`/`source`/`kind`/`granted` não existiam → impossível separar `smart_wake_autoarm` / `smart_wake_early` / `sleep_monitor_gap`. Registrei as 4 hoje (ids `16232691475`, `16232671069`, `16232826064`, `16232118334`, escopo evento) — não é retroativo; a leitura por elo passa a existir a partir de agora.
- **Loja**: 188 instalações/30 d, 2 avaliações (BR, 5,0), 0 reviews escritas, US$ 21/30 d, veredito WATCH. Único relato de campo além do João: o e-mail da assinante (luz + "estatísticas não parecem precisas").
- **Campo**: nunca houve noite real completa validada (memória 02/09: um teste falhou porque o tracking não rodou; os seguintes provaram partes isoladas em mesa vibrando).

---

## 3. Problema 2 — o despertar nunca antecipa (sintoma nº 1)

### 3.1 Elo a elo: o que precisa ser verdade pra tocar antes

| # | Elo | Condição | Onde quebra | Tipo | Evidência |
|---|---|---|---|---|---|
| E1 | App vivo a noite toda | áudio silencioso (tom de 50 Hz, amplitude 24/32767) + `.playback` solo | force-quit (iOS não relança — DTS); interrupção de outro app/ligação sem `.ended` (só `.ended` é tratado, `BackgroundAlarmPlayer.swift:48-61`); jetsam; reboot | limite iOS + código | sem split no GA4; D1 |
| E2 | Auto-arm a janela+90 min | tick 15 s vivo e `isCurrentlyTracking == false` (`SmartAlarmAutoArm.swift:75`) | depende de E1 | ok por desenho | `SmartAlarmAutoArmTests` (9) |
| E3 | Sensores em background | acelerômetro continua com tela bloqueada; mic só se JÁ concedido (`MotionSleepMonitor.swift:194`, `SleepSoundMonitor.swift:81-83`) | a sessão alarm-only **nunca pede mic**; quem nunca abriu a aba Sono fica só com o áudio silencioso (que é o que o iOS mais suspende e o que o App Review 2.5.4 mais rejeita) | código/produto | watchdog loga `sleep_monitor_gap` (`:414-419`); D2 |
| E4 | Celular no colchão | viradas chegam ao sensor | instrução só na aba Sono (`tracker_step1_desc`, `tracker_tip_message_mattress`); editor do alarme diz só "Wake up during light sleep" (`alarm_smart_description`); a luz de hoje manda pra **mesa** (`sunrise_light_edit_hint`, `bedside_stats_note`) | produto | S3-A: 0 eventos, 68% profundo, nunca dispara |
| E5 | Decisor dispara | score ≥ barra por 2 min, após 15% da janela | **matemática do score** (3.2) | bug de desenho | S1/S2 |
| E6 | Atuador toca no lock screen | `owns` + `AlarmManager.schedule(.fixed(agora+3 s))` (`SystemAlarmScheduler.swift:91-106`) | sem prova em device; relatos de atraso 20 s a 4+ min e "só toca ao acordar o iPhone" no AlarmKit iOS 26.0-27.0 RC (FB22887867, §6-C) | não provado | D3 |
| E7 | Sem 2º toque | ledger + `suppressFixedOccurrence` | ok | — | `AlarmOccurrenceLedgerTests` |

### 3.2 A matemática do decisor (por que E5 falha sozinho)

- Score = 0,55 × estágio + 0,45 × arousal. Máximos por estado (`SleepStagingEngine.swift:261-270,329-336`):
  - profundo (≥ 10 min parado) + mudança de postura agora: 0 + 0,36 = **0,36 < 0,40** (barra do ÚLTIMO minuto). Nunca dispara.
  - REM (profundo tardio no ciclo) + postura: 0,25 + 0,36 = 0,61 → só após 60% da janela; o 2º minuto cai pra 0,49 → precisa de 83%.
  - leve + postura: 0,385 + 0,36 = 0,745 → 1º minuto após 34%; o 2º (recência 2/3) 0,625 → após 57%.
  - leve + evento sem postura: 0,61 → após 60%; 2º minuto 0,535 → após 74%.
  - leve parado: 0,385 < 0,40 (a própria suíte documenta: `SleepStagingEngineTests.quietLightSleepStaysBelowEndBar`).
- O estágio entra com 2-4 min de atraso (`settledIndex = count − 1 − lookahead`, `:244`); depois de 10 min parado o `restage()` (`:341-393`) reclassifica os minutos anteriores como profundo retroativamente, então a virada que acontece após uma run longa sempre encontra "profundo" nos 3 epochs settled.
- Consequência: **só dispara quando há 2 eventos em < 10 min, o segundo nos últimos ~40% da janela**. Nos últimos 2 min nada dispara (lag). Fisiologia: viradas espontâneas a cada 15-40 min (mudança de posição 10-30×/noite) — na maioria das noites a condição não acontece.

### 3.3 Reprodução (harness, motor real, janela de 30 min sobre noite calma de 6,5 h)

| Cenário na janela | ATUAL | pico do score | PROPOSTA (§8 P1) |
|---|---|---|---|
| parado a janela inteira (dorme profundo) | não toca | 0,25 | não toca |
| 1 virada com postura no min 20 após 20 parado | **não toca** | 0,38 | toca @21 |
| 1 virada com postura no min 27 | toca @29 | 0,61 | toca @28 |
| 2 viradas com postura (20 e 24) | toca @26 | 0,74 | toca @21 |
| 2 viradas com postura (12 e 16) | **não toca** | 0,68 | toca @13 |
| viradas sem postura a cada 5 min | toca @27 | 0,61 | toca @10 |
| agitado 3 min no INÍCIO da janela (1-3) | não toca | 0,70 | não toca |
| agitado 3 min no meio (10-12) e depois parado — acordou | **não toca** | 0,73 | toca @11 |
| virada no 20 + agitado 21-22 (emergindo) | toca @25 | 0,62 | toca @21 |
| acorda no min 22 e fica parado | não toca | 0,39 | toca @23 |

Monte Carlo (12 sementes por linha, noite de 4,5 h + janela, mesmo ritmo de viradas dentro da janela, sem despertar explícito; n pequeno = ±14 pp):

| janela | viradas a cada | ATUAL dispara | mediana do minuto | PROPOSTA dispara | mediana |
|---|---|---|---|---|---|
| 30 | ~25 min | **8%** | 25 | 33% | 17 |
| 30 | ~15 min | 58% | 24 | 75% | 19 |
| 30 | ~10 min | 17% | 24 | 58% | 18 |
| 30 | ~7 min | 67% | 24 | 83% | 14 |
| 30 | ~10 min, sem postura | 17% | 27 | 83% | 17 |
| 15 | ~25 min | 17% | 12 | 17% | 10 |
| 15 | ~15 min | 17% | 14 | 67% | 13 |
| 15 | ~10 min | 8% | 11 | 25% | 10 |
| 15 | ~7 min | 50% | 14 | 67% | 11 |

- Leitura: o atual, quando toca, toca a 3-6 min do horário — pro usuário é "tocou na hora". Com 15 min de janela e 2 min de lag, a janela útil são ~9 min.
- "Toca cedo demais": com o decisor atual só acontece com score ≥ 0,92 no início (estágio acordado settled + movimento ao vivo/postura: a pessoa acordou e está se mexendo há ≥ 3 min) — comportamento correto. O relato antigo de "cedo demais" era o pré-01/09 (notificação no início da janela, `NotificationService.swift:130-136`). Sobra a percepção: janela de 30 min padrão (`AlarmModel.swift:172`, `SmartAlarmViewModel.swift:226`) é "cedo" pra quem queria 15 — comunicar o que a janela significa (é orçamento, não meta).

### 3.4 O que é bug, o que é limite, o que é produto

- Bug de desenho: E5 (score máximo abaixo da barra em profundo; lag de 2 min; 2 eventos em < 10 min).
- Limite físico: quem acorda e fica imóvel não é detectável por movimento (de Zambotti 2019: actigrafia "é incapaz de identificar vigília imóvel"); quem dorme parado a janela inteira recebe a hora fixa — e isso é correto, desde que o app diga de manhã.
- Limite iOS: luz com app fechado; app relançar após force-quit; AlarmKit com atraso (não provado).
- Produto: mesa × colchão; mic nunca pedido no fluxo do alarme; nenhuma explicação matinal; nada diz ao usuário que o app precisa ficar aberto em background.

---

## 4. Problema 1 — o relatório de sono não fica bom

### 4.1 O que o celular mede de fato (ciência, §6-A)

- Sono/vigília por movimento: sens ~0,9-0,97, especificidade **0,3-0,5** (Marino 2013; Bhat 2015 celular no colchão: 89,9% / 50%). Superestima sono (+11 a +22 min TST, Conley 2019).
- Estágios por movimento: 3 classes só com acelerômetro κ **0,08** (Walch 2019); Apple Watch κ 0,63 com 1.171 noites de treino e respiração por BCG; app no colchão: acurácia de estágio 45,9% (Bhat 2015); Fino 2020: "nenhum app detecta REM"; Emfit (colchão) κ 0,13. **Nenhum estudo valida leve/profundo/REM por acelerômetro de colchão.**
- Microfone: ronco/tosse sim (acc 93-96%); sono/vigília só por som validado: não encontrado.

### 4.2 Causas raiz no código

| # | Causa | Onde | Tipo | Prova |
|---|---|---|---|---|
| R1 | Fases são rótulos de imobilidade apresentados como medição: profundo = run ≥ 10 min; REM = posição no ciclo de 90 min contado de `sessionStart` | `SleepStagingEngine.swift:398-424` | produto + limite físico | S5: mesmo ritmo, sementes diferentes → profundo 21-50%, REM 18-31%, leve 22-52% |
| R2 | **"Noite inteira leve"**: `turnScale` = mediana dos minutos NÃO-ZERO; qualquer fuga de ruído acima de 4× o segundo mais quieto gera minutos com atividade minúscula → mediana cai pro piso 0,01 → evento a partir de 0,0015 g·s → nenhuma run chega a 10 min; e `activityIndex/scale` (cap 4) faz o kernel chamar de acordado | `SleepStagingEngine.swift:128-139` (piso `:88`), `:50-53,76`, `:347` | **bug** | S3-D: 1% dos segundos a 2σ → 87% leve, 114 "eventos" (33 viradas reais); 3% a 2,5σ → 77% leve + 23% acordado; S3-E parceiro (0,008 g a cada 4 min) → 93% leve |
| R3 | "Tudo profundo": mesa de cabeceira → 1 run de 6 h | `SleepStagingEngine.swift:398-413` | limite físico | S3-A: 68% profundo + 31% REM, 0 eventos, nota 61 — hoje marcado "dados limitados" (`SleepDataReliability.swift:83-86`, < 1 evento/h) — correto; falta o smart alarm saber disso (§3) |
| R4 | Nota premia agitação: bandas ideais 15-25% de profundo e REM sobre rótulos de imobilidade | `SleepQualityScorer.swift:20-22,55-74` | produto | S4: agitado (virada a cada 8 min) **92**, calmo (a cada 20) **63**, mesa 61, cochilo 10 |
| R5 | Dicas de fase ("High deep sleep. Your body is recovering well.", "Low deep sleep. Avoid caffeine…") sobre o rótulo | `SleepAnalysisView.swift:286-330`, `insight_high_deep_sleep`/`insight_low_deep_sleep` | produto | hoje só em noite confiável, mas continua afirmando profundo |
| R6 | Cards "Deep Sleep 34% of total" / "REM 20% of total" com chip "Estimated" só em noite limitada | `SleepAnalysisView.swift:208-240` | produto | — |
| R7 | Relógio de REM ancorado em `sessionStart` — numa sessão alarm-only adotada, o início é a hora do auto-arm, não a hora de deitar | `SleepStagingEngine.swift:419`, `MotionSleepMonitor.swift:157-165` | bug menor | — |
| R8 | Noite adotada perde tudo no relaunch: `trimEpochs` corta epochs mas `sessionStart` é `let`; `matchesSession` exige `sessionStart ≈ trackedStart` (± 120 s) → engine novo vazio, sem gap | `MotionSleepMonitor.swift:265-271,296`, `SleepStagingEngine.swift:314-317` | bug (raro) | — |
| R9 | Score calibrado por "ruído" sem teste de cauda: piso = segundo mais quieto × 4; o harness mostra que 1% de segundos a 2σ já derruba a noite | `MovementFeatureExtractor.swift:64,252-264` | bug | S3-D |
| R10 | Mudanças de hoje (reliability, médias só com noites confiáveis, chip "Estimativa") são corretas, mas não tocam R1-R6: a noite "boa" continua mostrando REM/profundo em minutos e nota por banda | `SleepDataReliability.swift`, `SleepRecord.swift:291-353` | — | — |

### 4.3 Telemetria que mente ou falta

- `permission_result` é logado a cada `startAudio(promptIfNeeded: true)` — inclusive no watchdog, uma vez por minuto enquanto o motor de som não sobe (`MotionSleepMonitor.swift:362-369,426-431`): 852 eventos / 128 usuários em 30 d (6,6 por usuário) não são 852 prompts.
- `smart_wake_early` é logado ANTES de saber se o AlarmKit aceitou (`MotionSleepMonitor.swift:552` vs `:555`): mede a decisão, não o toque.
- Não existe evento pro "não toquei antes" com motivo, nem pro "tocou na hora fixa" — a cadeia não tem como ser lida nas noites reais.
- Eventos `rating_gate_*` ainda aparecem (142 em 60 d): usuários na 1.3.0; na 1.4.0 só `review_prompt_requested` (17).
- `currentStreak`/`longestStreak` seguem sendo gravados (`StorageService.swift:221-267`, `SleepNightRecorder.swift:67`) sem UI — regra do lab (27/09) é sem streak: apagar.

---

## 5. Outros achados no caminho (não centrais, com raio)

- Auto-start em background chama `startMonitoring()` → `startAudio(promptIfNeeded: true)`: pede mic sem tela (`SleepAutoStart.swift:80-84`, `MotionSleepMonitor.swift:194`) — usar `promptIfNeeded: false` fora do foreground.
- `CMSensorRecorder` nunca checa `authorizationStatus()`; `recordAccelerometer` em background sem a permissão Motion & Fitness não grava e o backfill devolve vazio em silêncio (`SleepSessionStore.swift:73-79,85-123`; backlog S24). A permissão precisa ser pedida numa tela.
- AlarmKit toca o som padrão do sistema em volume cheio: `AlarmConfiguration` sem `sound:` (`SystemAlarmScheduler.swift:148-155`) — o "volume gradual" do print 4 só existe no toque in-app.
- Interrupção de áudio: só `.ended` é tratado; sem `.shouldResume` ou com outro app segurando a sessão, o keep-alive morre (`BackgroundAlarmPlayer.swift:48-75`).
- `AlarmRingingView` não re-binda com 2º alarme; snooze ilimitado no AlarmKit; orçamento de 64 notificações — já no backlog (A10, A11, A18).
- Sem `BGAppRefreshTask`/`processing` no `Info.plist` (só `audio`): não há plano B se o áudio cair.
- A luz de hoje (`BedsideSunriseView`) e o smart wake se excluem fisicamente e o app deixa os dois ligados na mesma noite por padrão (`sunriseLightMinutes` 20 e `isSmartAlarm` true, `AlarmModel.swift:171-183`).

---

## 6. Ciência e régua de mercado (pesquisa com fonte)

### 6.1 O que dá pra medir
- Actigrafia vs PSG: sens 0,965 / esp 0,329 (Marino 2013, https://pmc.ncbi.nlm.nih.gov/articles/PMC3792393); TST +11,2 min saudáveis (Conley 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6594867); "incapaz de identificar vigília imóvel", esp 27-77% (de Zambotti 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6579636).
- Celular no colchão vs PSG: sens 89,9% / esp 50%, estágio 45,9%, correlação de profundo com PSG n.s. (Bhat 2015, https://pmc.ncbi.nlm.nih.gov/articles/PMC4481053); Sleep Cycle "não suficientemente confiável", nenhum app pega REM (Fino 2020, https://pubmed.ncbi.nlm.nih.gov/31674096/); MotionX superestimou TST em 106 min (Toon 2016, https://pmc.ncbi.nlm.nih.gov/articles/PMC4773624).
- Estágios: só movimento κ 0,08 (Walch 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6930135/); Apple Watch κ 0,63-0,68 com respiração (https://www.apple.com/kr/health/pdf/Estimating_Sleep_Stages_from_Apple_Watch_Oct_2025.pdf); Miller 2022 estágios 50-65% em 6 devices (https://pmc.ncbi.nlm.nih.gov/articles/PMC9412437).
- Cole-Kripke 1992 foi calibrado em contagens de actígrafo de PULSO; transferir pra outro sensor exige recalibrar (te Lindert 2013, https://pmc.ncbi.nlm.nih.gov/articles/PMC3624832).
- Inércia: pior ao acordar de N3 (Tassi & Muzet 2000, https://pubmed.ncbi.nlm.nih.gov/12531174/; Hilditch 2019 "não tão robusto quanto se pensava", https://pmc.ncbi.nlm.nih.gov/articles/PMC6710480). RCT de smart alarm por app: **não encontrado**; alarme multimodal em lab: "pouco impacto" (Campanella 2024, https://pmc.ncbi.nlm.nih.gov/articles/PMC10969141).
- Sleep as Android vs PSG (31 noites): 4% dos toques em N3, 60% em N1/REM/acordado; movimentos/5 min N3 1,05 · N2 1,92 · REM 2,64 · N1 5,77 · acordado 10,8 (https://sleep.urbandroid.org/sleep-lab-comparison/) — a melhor tabela pública pra calibrar "quantos eventos por estágio".

### 6.2 O que os líderes prometem e mostram
- Sleep Cycle: mic (som patenteado) ou acelerômetro, celular na MESA; janela 10-30 min; "cannot wake you during light sleep → end of window" (https://support.sleepcycle.com/hc/en-us/articles/207392315); qualidade % = tempo na cama + tempo "profundo" + movimento + despertares; reclamações: "wakes me exactly 3 minutes before my alarm", "+30 minutes of sleep a night", "0 hours deep sleep".
- Pillow: iPhone no colchão perto do travesseiro OU Watch; mic "auxiliar e pra manter o app rodando"; sem mic "iOS pode desligar o Pillow à noite e o alarme não toca" (https://intercom.help/pillow_app/en/articles/3733509-my-alarm-did-not-go-off); smart wake 15/30 "aim to wake".
- AutoSleep: janela 15 min padrão; "examines how deep your last 5 minutes of sleep was at 1 minute intervals"; 2 níveis Light / Medium (= basta não ser profundo); arousal = tap por minuto (https://autosleepapp.tantsissa.com/watch-use/smart-alarm).
- RISE: "not claiming to read your hypnogram", estágio 50-86% (https://www.risescience.com/blog/smart-alarm).
- Fitbit/Garmin: "avoids deep sleep… if can't find, alerts at the set time"; sempre toca na hora marcada (https://support.google.com/fitbit/answer/14226604).
- Padrão: ninguém escreve "estimado"; Pillow diz "aim to", RISE "~80%", ShutEye "não é PSG". Todos têm fallback explícito e explicam na FAQ.
- iOS: `audio` = "plays audible content"; rejeição 2.5.4 por silêncio pra ficar vivo é real (https://developer.apple.com/forums/thread/826849); Pillow e Sleep Cycle ficam vivos pela GRAVAÇÃO declarada ao usuário. AlarmKit: `.fixed(Date())` aceita segundos à frente, limites não documentados, atrasos relatados (https://developer.apple.com/forums/thread/846063).

---

## 7. Como os bons fazem (implementação real) — fonte, licença, o que adotamos

| Fonte | Licença | Lógica | Adotar no Sunrise |
|---|---|---|---|
| small-hours (Swift, iPhone no colchão) https://github.com/Stackcalw/small-hours | MIT | epoch 30 s; normaliza por noite (p15/p95); CK; `shouldFire`: ≥ 20 epochs; `norm = (média 3 últimos − p20)/span`; toca se norm ≥ 0,85, ou subida > 0,3·span com norm > 0,5 após 25%, ou norm ≥ 0,6 após 75%; deadline sempre; toque em 3 camadas | os 3 degraus (regra P1), "≥ 20 epochs antes de decidir", 3 camadas de toque |
| ItzSuli/Smart-Alarm (Kotlin) https://github.com/ItzSuli/Smart-Alarm | MIT | piso p5 / escala p75−p5 da noite, re-pontua tudo a cada chamada, CK + Webster; "DEEP and REM look identical to an accelerometer"; score acordado 1,0 / leve 0,82 / REM 0,40 / profundo 0,05 + bônus de tendência; limiar 0,80·(1−p²) | escala RELATIVA por percentil (não mediana dos não-zero), bônus "subindo", sem REM sem HR |
| dawn-app (Swift 6) https://github.com/Casm101/dawn-app | Apache-2.0 | baseline mediana + MAD dos 8 últimos epochs; burst ≥ 1,2 g toca após guarda; senão 2 epochs ≥ 0,38 | baseline deslizante robusta; burst forte dispara antes da confirmação |
| skdh (Pfizer) https://github.com/PfizerRD/scikit-digital-health | MIT | HP 0,25 Hz → AI/min → CK sf 0,243, < 0,5 = sono → Webster 4/1, 10/3, 15/4; TSO por HDCZA | fechar UM par count↔pesos↔limiar validado em vez de "Bai + kernel CK" misto |
| GGIR / HDCZA (van Hees 2018) https://github.com/wadpac/GGIR | Apache-2.0 | z-angle em 5 s; mediana de |Δθ| em 5 min; limiar p10×15 (0,13-0,50°); blocos ≥ 30 min; postura = |Δθ| > 5° | ângulo como 2º canal calibrado por percentil (hoje 0,75° fixo) + janela de sono automática |
| Walch 2019 https://github.com/ojwalch/sleep_classifiers | MIT | counts te Lindert (3-11 Hz, pico/s, Σ15 s, (Σ−18)×3,07); só movimento κ 0,08 para 3 classes | receita de counts; **não prometer REM/profundo** |
| Morpheuz https://github.com/JamesFowler42/morpheuz20 | MIT | descarta amostras enquanto o aparelho vibra | já existe (`releasedForAlarm`), manter |
| Nightbeat (ETH) https://github.com/eth-siplab/Nightbeat | sem licença (só referência) | artefato de movimento = energia STFT > mediana(3 min) + 5σ robusto; respiração 0,5-3,5 Hz por BCG | detector adaptativo de "movimento grosso"; respiração por BCG = a única feature de estágio que o colchão tem (medir antes de prometer) |
| YAMNet https://github.com/tensorflow/models/tree/master/research/audioset/yamnet | Apache-2.0 | classes Snoring/Breathing/Cough | só flag de ronco/tosse (SoundAnalysis já faz) |
| Sleep as Android (docs) https://docs.sleep.urbandroid.org/sleep/smart_wake_up.html | app fechado, só referência | sensibilidade exposta; FAQ: toca no início = sensibilidade alta, nunca antecipa = baixa; tracking religa 45 min antes | 2 sintomas da FAQ como diagnóstico; tracking ≥ 45 min antes da janela obrigatório |
| Patente Sleep Cycle US8493220B2 https://patents.google.com/patent/US8493220B2/en | referência | baseline = "peaceful deep sleep prior to the window"; toca em sinal de amplitude E duração altas; fim da janela se nada | baseline do próprio sono antes da janela |
| Patente Philips US9579482B2 https://patents.google.com/patent/US9579482B2/en | referência | limiar = média do próprio sono, **cai conforme o fim da janela se aproxima** | precedente formal da barra que cai (manter) |
| Patente Sleeptracker US7306567B2 https://patents.google.com/patent/US7306567B2/en | referência | detectou movimento → "look for more movement" → só toca com confirmação | precedente dos 2 min de confirmação (manter) |
| AutoSleep https://autosleepapp.tantsissa.com/watch-use/smart-alarm | referência | janela deslizante 5 min / passo 1 min; 2 níveis | níveis "Suave / Não profundo" |
| GPL / sem licença (somn, fridgecow, pyActigraphy, actigraph.sleepr, dreamcycle, SleepAnalyzerAndroid, mySleep) | só referência | acordado = tocar (somn, fridgecow); AlarmKit como backup 120 s depois (mySleep) | reimplementar do zero; nada copiado |

Reddit (o que o usuário espera): quando funciona, "woke refreshed instead of groggy" (r/ouraring, 579 pts); reclamações nº 1 "toca sempre exatamente N min antes" (= fim da janela) e "nunca antecipa"; nº 2 alarme que não toca/atrasa; nº 3 fases que mudam de 60% pra 6% de profundo após update; esperam: gráfico + histórico longo nunca atrás de paywall, explicação do POR QUÊ, editar início/fim da noite.

---

## 8. O produto certo (B)

### 8.1 Relatório honesto e útil
Mostrar (tudo rotulado "estimado pelo movimento" uma vez, no topo):
1. Tempo na cama / tempo adormecido / latência pra dormir / despertares (movimento sustentado ≥ 2-3 min) / eficiência — a única camada com validação (sens ~0,9, esp ~0,5).
2. Gráfico da noite por **movimento**: 3 faixas "parado / mexendo / acordado" (ou "calmo / agitado / acordado") por minuto, com eventos marcados. Nunca "REM/Deep" em minutos.
3. Ronco (minutos, picos) quando o mic estiver ligado.
4. Regularidade: hora de deitar/levantar dos últimos 7 d e desvio.
5. Nota = duração (meta do usuário) + eficiência + despertares + regularidade; sem bandas de fase. Calmo nunca pode perder pra agitado.
6. Noite limitada (mesa, app fechado, < 3 h) = sem nota, com motivo e como medir melhor — já feito hoje; manter.
7. Insight só do que foi medido: "você se mexeu 3× mais que a sua média", "latência 40 min, acima da sua média", "regularidade caiu 1 h" — nunca "sono profundo alto/baixo".
Não fingir: REM, profundo em minutos, "ciclos", "fase mais leve". Se um dia houver Watch/Health, ler estágios de lá.

### 8.2 Despertar inteligente: a regra exata
Pré-condições (senão o smart wake está DESLIGADO pra noite e o app diz isso de manhã):
- sessão de monitoramento viva há ≥ 45 min antes da janela (SaA), calibrada (≥ 5 epochs) e ≥ 15 min de sono;
- ≥ 1 evento de movimento nos 90 min anteriores à janela (senão o celular não está no colchão → mensagem "sem movimento, toquei na hora");
- epochs enquanto o aparelho toca/vibra descartados (já é assim).
Por minuto, com `p` = progresso na janela:
- **A (p < 0,25)**: só se plenamente acordado — estágio acordado (kernel) em 2 epochs settled E movimento no minuto atual.
- **B (0,25 ≤ p < 0,70)**: cluster de arousal — evento no minuto atual E ≥ 2 eventos nos últimos 6 min (mudança de postura conta 2).
- **C (p ≥ 0,70)**: primeiro evento (postura ou movimento) — "qualquer coisa que não seja parado" (AutoSleep Medium).
- Burst forte (≥ 2× a virada típica, ≥ 10 s ativos) dispara em qualquer fase após A.
- Deadline: o alarme fixo (AlarmKit), sempre.
- Sem componente de estágio vetando: "profundo" não existe no decisor; a prontidão é só arousal + tendência.
- Sensibilidade exposta em 2 níveis ("Suave" = só B/C com postura; "Normal" = acima).
Manhã seguinte, 1 linha na tela de alarme/greeting: "Tocou 14 min antes: você se mexeu 3 vezes em 6 min" / "Tocou na hora: você ficou parado a janela toda" / "Smart wake não rodou: o Sunrise estava fechado (ou o iPhone não estava no colchão)".

### 8.3 Antes de dormir: o que o usuário vê pra confiar
Card "Pronto pra noite" na aba Alarmes quando o próximo alarme é smart (e ao salvar o alarme), com estado real de cada item:
- iPhone no colchão, perto do travesseiro (ilustração) — "na mesa não dá pra sentir você".
- Carregando (`UIDevice.batteryState`) — verde/vermelho ao vivo.
- Alarme do sistema autorizado (AlarmKit) + notificações.
- Microfone (opcional, recomendado): "mantém o Sunrise acordado a noite toda e detecta ronco" — pedir AQUI, no fluxo do alarme, nunca de madrugada.
- "Não force o fechamento do Sunrise" + "deixe em background bloqueado" (Pillow e Sleep Cycle dizem exatamente isso).
- Luz do amanhecer e smart wake: escolher um — a luz pede mesa (o card explica e desliga o outro naquela noite).
- Depois do toque: a explicação de 1 linha (8.2) + "Dados limitados" quando for o caso.
Loja/paywall: trocar "phases, score" por "sleep estimate from movement", print 3 sem REM/Deep, e "volume gradual" só onde for verdade (lista já em `docs/2026-10-29_sunrise-expectation-fix.md §6`).

---

## 9. Plano priorizado (C)

### 9.1 Agora, no código (sem device)

| # | Problema | Mudança (arquivos) | Como provar | Impacto esperado |
|---|---|---|---|---|
| P1 | Decisor nunca antecipa (E5) | Nova regra arousal-first (8.2) em `SmartWakeDecider.swift` (fases A/B/C, cluster, burst), `SleepStagingEngine.wakeReadiness` sem veto de estágio, pré-condições em `MotionSleepMonitor.checkSmartAlarm` (`:503-521`) | Portar os 11 cenários de S2 + o Monte Carlo S1 pra `soninhoTests` via `SyntheticNight` (regressão: janela parada = não toca; agitado no início = não toca; 1 postura no 20 = toca); harness → antes/depois | dispara 33-92% nas noites com movimento (vs 8-67%), mediana no meio da janela (vs 3-6 min do fim); zero toque em janela parada |
| P2 | "Noite inteira leve" (R2/R9) | `turnScale` por percentil (p75 dos minutos com `activeSeconds ≥ 2`, piso absoluto k·√piso·s) e evento com piso absoluto em `SleepStagingEngine.swift:128-139,50-53`; cauda do ruído no `MovementFeatureExtractor` (piso = p10 dos segundos da noite × fator, não o mínimo × 4) | S3-D/E no harness: leve < 40% e eventos ≈ viradas reais com 1-3% de segundos ruidosos; teste de regressão com ruído de cauda no `SyntheticNight` (novo `Event.noisy`) | fim do relatório 87-93% leve com parceiro/vibração |
| P3 | Cadeia invisível nos dados (4.3) | `smart_wake_fired` {alarmkit, inapp}, `smart_wake_skipped` {no_session, no_movement, never_qualified, not_slept, uncalibrated, app_closed}, `alarm_rang` {early: bool, minutes_early}; `permission_result` só no prompt real; dims já registradas | `verify-analytics.py --strict`; teste unitário do motivo por cenário; GA4 por `name`/`source` em 7 dias | cada noite real diz em qual elo quebrou |
| P4 | Produto manda pro lugar errado (E4) + mic nunca pedido (E3) | Card "Pronto pra noite" (`SmartAlarmView.swift` + componente novo), pedido de mic no fluxo do alarme (`AlarmEditSheet`/`SmartAlarmViewModel`), `startAudio(promptIfNeeded:)` só em foreground, exclusão luz × smart por noite (`BedsideSunrisePlan`, `SunriseLightCard`), texto do editor (`alarm_smart_description`) | Maestro por `accessibilityIdentifier` + prints por estado (carregando/não, mic sim/não); `preflight.py --only code` | keep-alive por gravação (como Pillow/Sleep Cycle), menos risco 2.5.4, sem noite "mesa" muda |
| P5 | Relatório finge medição (R1, R4-R6) | `SleepQualityScorer` sem bandas de fase; faixas "parado/mexendo/acordado" no `SleepAnalysisView` e `StatisticsView`; insights só de movimento/regularidade; strings 34 idiomas | S4: calmo ≥ agitado; testes do scorer (noite calma > agitada > mesa); prints lidos | relatório coerente com a ciência e com a loja corrigida |
| P6 | Explicação matinal (8.2) | string por motivo em `AlarmRingingView`/`WakeGreetingView`, alimentada pelo motivo de P3 | teste de ViewModel + print | o usuário entende o que aconteceu em vez de concluir "não funciona" |
| P7 | Bugs menores (§5, R7, R8) | adoção: `sessionStart` ajustável ou `matchesSession` por `trackedStart` guardado no estado; auto-start sem prompt; `CMSensorRecorder.authorizationStatus()` antes de gravar/ler + evento de falha; `sound:` do AlarmKit (depois de D3); apagar streak | testes existentes + 1 por bug | menos noites perdidas no relaunch; backfill não mente |
| P8 | Interrupção de áudio mata o keep-alive (E1) | tratar `.began` com retomada agendada, `routeChange`, e um timer de "sanidade" que reativa a sessão; registrar `keepalive_lost` | unitário com notificações simuladas; **validação final só em device (D6)** | menos noites em que o app dorme antes do usuário |

Ordem: P1 → P2 → P3 → P4 → P6 → P5 → P7 → P8. P1-P3 cabem numa versão (1.5.0); P4-P6 na mesma se o João quiser a resposta à assinante completa; P5 exige mudar a loja junto.

### 9.2 Precisa de device (build bloqueado: 403 na assinatura) — protocolo das noites

Pré-requisito: build Debug no iPhone do João com `DebugAutomation` (`-SmartWakeTestAlarmMinutes`, `-SmartWakeTestForceSmartWakeAfter`), `NSLog("[sleep] epoch …")` ligado (`MotionSleepMonitor.swift:451-459`), e de manhã `devicectl device copy from --domain-type appDataContainer` pra pegar `Documents/sleep_session_state.json` + `log collect --last 10h`.

| # | O que provar | Protocolo | Passa se |
|---|---|---|---|
| D1 | App vivo 8 h em background só com áudio silencioso (sem mic) | alarme smart 07:00, janela 30, bloquear às 23:00, não abrir; sem outro áudio | `sleep_session_state.json` com `lastAliveAt` ≥ 06:55 e ≤ 3 gaps; `smart_wake_autoarm` às 05:00 |
| D2 | Acelerômetro entrega 50 Hz com tela bloqueada por horas (iOS 26) | mesma noite de D1, celular no colchão | epochs com `sampleCount ≥ 2900` a noite toda; `sleep_monitor_gap(watchdog)` = 0 |
| D3 | AlarmKit `fireNow` toca no lock screen e em quantos segundos | `-SmartWakeTestAlarmMinutes 20 -SmartWakeTestForceSmartWakeAfter 90`, tela bloqueada, Foco ligado | alerta do sistema em ≤ 15 s; sem 2º toque às 07:00 (ledger); repetir 5× |
| D4 | Mic concedido: keep-alive por gravação + ronco | noite com mic; medir bateria 23:00 → 07:00 | `isAudioKeepAliveActive` true a noite toda; bateria ≤ 15% de consumo |
| D5 | Interrupção: Spotify 30 min depois de bloquear, depois pausar | noite de D1 + podcast | app continua vivo (gap ≤ 2 min) — hoje provavelmente FALHA (E1) |
| D6 | Force-quit → o alarme fixo toca e a manhã explica | swipe-kill às 23:00 | AlarmKit toca 07:00; mensagem "Smart wake não rodou: app fechado" (P6) |
| D7 | Noite real com referência | 3 noites com o decisor novo + Apple Watch/Oura do João (ou de quem tiver) | toque antecipado em ≥ 2 de 3 noites com movimento; nenhuma antes de 25% da janela; sono/vigília ± 20 min do relógio |
| D8 | Luz + alarme | tela de luz aberta 20 min, alarme por cima | brilho sobe no device, alerta sobrepõe, brilho restaurado (hoje §4 do doc da luz) |
| D9 | `CMSensorRecorder` | matar o app 02:00, reabrir 06:00 | `sleep_gap_recovered` e epochs preenchidos; se `authorizationStatus != authorized`, o app deve avisar |

Critério de "produto de qualidade" antes de release: D1-D3 e D7 verdes em 3 noites consecutivas; P1-P4 com testes; loja ajustada.

---

## 10. O que NÃO fazer
- Não reescrever o motor de novo inteiro: extractor, gaps, ledger, AlarmKit e persistência estão certos; o erro está no decisor, na escala e no que o produto promete.
- Não adicionar Watch/HealthKit agora (HealthKit sem UI = rejeição, LEARNINGS #4) — ler estágios de fora é a versão 2.
- Não trocar "deep/REM" por outro rótulo inventado ("ciclos", "qualidade do ciclo"): mostrar movimento e regularidade.
- Sem streak (apagar o contador), sem pré-prompt de avaliação (o gate atual só em noite confiável está correto).
- Não subir versão sem D1-D3 e D7: a 1.3.0 subiu com "AlarmKit early-fire" provado só em mesa vibrando, e esta é a terceira rodada no mesmo sintoma.

## 11. Anexos
- Harness e saídas: `/private/tmp/claude-501/-Users-joaoflores-Documents-GambitStudio/907c59fe-84c8-498e-80d7-0341fac62c0c/scratchpad/harness/` (`main.swift`, `engine/`, `s1_montecarlo.txt`). Reproduzir: `DEVELOPER_DIR="/Applications/Xcode 2.app/Contents/Developer" xcrun swiftc -O -o sim engine/*.swift main.swift && ./sim`.
- GA4 brutos: `…/scratchpad/ga4/events_60d.json`.
- Suíte do app (120 testes): rodar quando o simulador da fila estiver livre — `simpool.py acquire --owner sunrise-review` → `DEVELOPER_DIR="/Applications/Xcode 2.app/Contents/Developer" xcodebuild test -project soninho.xcodeproj -scheme soninho -destination "platform=iOS Simulator,id=<UDID>" -only-testing:soninhoTests` → `release`.
- Pesquisa completa (ciência, concorrentes, implementações, Reddit) está nas seções 6-7; os repositórios lidos ficaram em `…/scratchpad/repos/`.

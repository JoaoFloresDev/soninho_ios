# Sunrise: luz do despertar e estatísticas honestas (29/10/2026)

Origem: e-mail de uma assinante (menos de 1 semana): "não faz despertar gradual com luz" e "as estatísticas não parecem precisas". Pedido do João: melhorar o app pra atender a expectativa. Nada foi commitado, arquivado ou publicado.

## 1. O que a loja promete (versão live 1.4.0, lida em 29/10)

| Onde | Texto | Promessa |
|---|---|---|
| Subtitle en-US | "Gentle Light, Heavy Sleepers" | luz suave |
| Subtitle pt-BR / es-ES | "Despertador com Luz e Missões" / "Despertador con Luz y Misión" | luz |
| Description en-US | "SUNRISE ON YOUR SCREEN — Light and volume rise together like a sunrise, so you wake calm instead of startled." | luz + volume subindo juntos |
| Description en-US | "Volume ramps up gradually" | volume gradual |
| Description en-US | "SLEEP CYCLE TRACKING … see your sleep phases, efficiency, score and weekly trends" | fases medidas |
| Keywords en-US | `gently,sunlight,…,dawn,sun,lamp,…` | luz / lâmpada |
| Print 2 | "RISE IN LIGHT SLEEP" | smart wake |
| Print 3 | "SLEEP BETTER" + relatório com REM/Deep e nota 86 | fases e nota como medição |
| Print 4 | "EASE INTO YOUR MORNING" + "Gradual wake — Volume rises over 2 min" | volume gradual (sem luz) |
| Onboarding | "Wake up refreshed", "See each night's score…" | sem promessa de luz |
| Paywall | "In-depth sleep analysis — Phases, score, efficiency and trends for every night" | fases |

Fonte: iTunes lookup us/br + `GET /v1/appStoreVersions/64ed2a05…/appStoreVersionLocalizations` + `appInfoLocalizations` (só GET). Prints da loja em `docs/2026-10-29_sunrise-expectation-fix_prints/store_prints_live_en-US.jpg`.

## 2. O que o código fazia (HEAD `6b9a874`)

### Luz
- **Não existia luz antes do alarme.** `git grep brightness|isIdleTimerDisabled` em HEAD: zero resultados. Nada ajustava brilho nem mantinha a tela acesa.
- O único "sunrise" era um gradiente desenhado DEPOIS de o alarme tocar: `AlarmRingingView.swift:253-261` anima `SunriseBackground` de 0 a 1 durante `gradualWakeDuration` (1-5 min), no brilho que a tela estiver. Essa view só aparece com o app em primeiro plano (`soninhoApp.swift:70`).
- **iOS 26 / AlarmKit**: o toque é o alerta do sistema (`SystemAlarmScheduler.swift:148-154`); o app só assume quando o usuário toca Parar (`soninhoApp.swift:85-98` → `handleForegroundAlarm`). Ou seja, a "luz" aparecia quando a pessoa já tinha acordado e parado o alarme.
- **App em background / iPhone bloqueado**: tela apagada, nenhuma luz (iOS não deixa app em background acender a tela nem mudar brilho — LEARNINGS #25). O som toca pelo AlarmKit, pela rajada de notificações ou pelo keep-alive (`BackgroundAlarmPlayer.swift:182`, este com volume gradual só no caminho pré-iOS 26).
- **Achado extra (não mexi)**: no AlarmKit o `AlarmConfiguration` não passa `sound:` (`SystemAlarmScheduler.swift:148`), então o default é `.default`: no iOS 26 o toque é o som padrão do sistema em volume cheio, não o som escolhido ("Sunrise") nem o volume gradual que o print 4 mostra. O gradual só acontece quando o app re-toca o som depois do Parar.
- Texto do app reforçava a promessa: `wake_gradual_description` = "Fade volume and light in, sunrise style".

### Estatísticas
- As fases vêm de acelerômetro + microfone (`SleepStagingEngine`, Cole-Kripke em unidades de "virada" da noite). Não há como um celular medir REM/profundo; "deep" = imobilidade ≥ 10 min, REM = imobilidade tardia no ciclo (`SleepStagingEngine.swift:398-417`). A UI mostrava isso como medição, sem nenhum rótulo.
- **Celular na mesa de cabeceira** = noite inteira de imobilidade = horas de "Deep Sleep". O próprio scorer sabia ("a phone on the nightstand … used to score 95", `SleepQualityScorer.swift:12-14`), mas a noite continuava com nota, entrava nas médias e o card dava dica "sono profundo alto" (`SleepAnalysisView.swift:288`). O app ainda pedia "Keep it on the bed **or nightstand**" (`tracker_tip_message`).
- `eventCount` (movimentos da noite) existia no engine (`SleepStagingEngine.swift:172`) e não era salvo no registro.
- Médias de duração e nota usavam TODAS as noites (`SleepRecord.swift:297-307`): cochilo de 40 min, noite com 70% de buraco (app morto) e noite sem medição entravam igual.
- Percentual de fase dividia pelo tempo total com buracos (`SleepRecord.swift:232-245`) enquanto o scorer dividia pelo observado: dois números diferentes pra mesma fase.
- Histórico mostrava nota pra toda noite (`StatisticsView.swift:484`), inclusive as não medidas.
- O pedido de review disparava em qualquer noite com fases (`SleepNightRecorder.swift:72`), inclusive a de mesa de cabeceira.

## 3. O que mudou

### Luz do amanhecer de verdade (modo mesa de cabeceira)
- **Curva** `Data/Models/SunriseLightCurve.swift` (pura): preto → vermelho escuro → vermelho-laranja → laranja → âmbar → branco quente; brilho de 0,02 (espera) a 1,0 com curva quadrática (metade da rampa < 30% do brilho, pra não clarear o quarto cedo demais). Termina na hora do alarme.
- **Duração por alarme**: campo novo `AlarmModel.sunriseLightMinutes` (Desligada / 10 / 20 / 30 min, padrão 20; alarmes antigos decodificam com 20). Card "Luz do amanhecer" no editor (`WakeUpSettingsSection.swift`) com a linha: "Para a luz funcionar, deixe o Sunrise aberto na mesa de cabeceira com o iPhone carregando. Se o app estiver fechado, o alarme toca do mesmo jeito, só sem a luz."
- **Plano** `Data/Models/BedsideSunrisePlan.swift`: alarme ativo mais próximo com luz ligada em até 18 h; o horário fixo do alarme é o fim da rampa (smart alarm que toca antes leva a luz ao máximo na hora).
- **Tela** `Presentation/Bedside/Views/BedsideSunriseView.swift` + `ViewModels/BedsideSunriseViewModel.swift`: relógio escuro e fraco a noite toda (deriva de 10 pt por minuto contra burn-in de OLED), depois a tela inteira vira o amanhecer. Mantém a tela acesa (`isIdleTimerDisabled`), mostra se está carregando, e diz sem esconder: "Deixe o Sunrise aberto. Se você sair do app ou bloquear o iPhone, a luz para, mas o alarme toca do mesmo jeito." Também avisa que na mesa de cabeceira as fases da noite saem como dados limitados. Botão "Desligar a luz" (48 pt, `bedside.exit`). Ao voltar pro app, a curva retoma pelo relógio; ao completar o alarme a sessão fecha e o brilho volta ao do usuário.
- **Entrada** na aba Alarmes: `Presentation/Bedside/Views/SunriseLightCard.swift` ("A luz começa às 06:10 para o seu alarme das 06:30" + "Ativar luz do amanhecer", `alarm.sunriseLight.start`). Sem alarme com luz ligada, o card diz onde ligar.
- A tela fica na raiz (`soninhoApp.swift`), abaixo do overlay de alarme, então a tela de alarme sempre fica por cima. `AlarmRingingView` começa em sunrise 100% quando a luz já chegou ao máximo (antes voltava ao preto).
- `wake_gradual_description` → `wake_gradual_description_sound`: "O som começa baixo e vai subindo quando o alarme toca no app" (ícone de alto-falante).
- Analytics: `feature_used` `sunrise_light` (source `alarm_tab`), `sunrise_light_on`/`sunrise_light_off` (source `alarm_edit`), `screen_view` `bedside_light`. `verify-analytics.py --strict` verde.

### Estatísticas honestas
- `Data/Models/SleepDataReliability.swift`: cada noite é `reliable` ou `limited(reason)`: não medida, versão antiga, < 3 h, < 60% observada, ou < 1 movimento/hora (celular fora do colchão). Registros sem contagem de eventos usam a forma das fases (< 5% de leve+acordado = imobilidade contínua).
- `SleepRecord.movementEvents` novo (salvo pelo `SleepNightRecorder` via `MotionSleepMonitor.movementEventCount`).
- `SleepStatistics`: duração, nota, fases, tendência, meta e "dias na meta" só com noites confiáveis; horários de dormir/acordar seguem com toda noite ≥ 3 h (o relógio é real mesmo sem sensor). Percentual de fase passa a ser sobre o tempo observado (mesma base do scorer).
- UI: chip "Estimativa" em Fases/Estágios + "As fases são estimadas pelo movimento e pelo som, não medidas como num laboratório do sono."; noite limitada ganha banner com o motivo, anel sem nota ("—"), métricas "Estimativa" e nenhuma dica de fase; no histórico, "Dados limitados" no lugar da nota; barra cinza no gráfico; card no fim com quantas noites ficaram fora e como medir melhor ("iPhone no colchão, perto do travesseiro, carregando, e sem forçar o fechamento do Sunrise"). Período sem noite confiável: "Ainda não há noite neste período com dados suficientes."
- Dica do rastreador corrigida (`tracker_tip_message_mattress`): colchão, não mesa de cabeceira.
- Pedido de review só em noite confiável (continua o prompt nativo, sem pré-prompt).

### Arquivos
Novos: `Core/Utils/ScreenLight.swift`, `Data/Models/{SunriseLightCurve,BedsideSunrisePlan,SleepDataReliability}.swift`, `Presentation/Bedside/{Views/BedsideSunriseView,Views/SunriseLightCard,ViewModels/BedsideSunriseViewModel}.swift`, `Presentation/Statistics/Components/SleepDataHonestyViews.swift`, `Presentation/Statistics/Views/SleepDetailView.swift` (saiu do StatisticsView pra ficar < 600), `soninhoTests/{SunriseLightCurveTests,SleepDataReliabilityTests}.swift`. O projeto usa pastas sincronizadas (objectVersion 77): sem xcodegen, nenhum toque no pbxproj.
Strings: 29 keys novas × 34 idiomas (todos que o app tem), traduções minhas, placeholders conferidos por script; `xcstrings_merge.py --used`: 0 faltando.
Debug (só `#if DEBUG`): `-BedsideTestAlarmMinutes N -BedsideTestRampMinutes M` e `-StatsTestSeedNights 1`.

## 4. Testes, build, prints
- `xcodebuild test` (Xcode 2.app, sim do pool, serial): **120 testes, 0 falhas** (97 antigos + 23 novos: curva por tempo, brilho monotônico e convexo, cor sem voltar, vermelho no início, clamp, plano por alarme, decode de alarme antigo, 8 de confiabilidade, 3 do corte das médias).
- `preflight.py --only code`: LIBERADO (2 warns antigos: `NotificationService` 637 e `SleepTrackerView` 617 linhas — backlog T12; mudei 1 linha no tracker).
- Prints (lidos um a um) em `docs/2026-10-29_sunrise-expectation-fix_prints/`: `01-04` rampa (espera, 20%, 60%, 95%; `00` folha), `05` card na aba Alarmes, `06` card no editor, `07` histórico com "Dados limitados", `08` noite de mesa de cabeceira, `09` semana com nota de rodapé, `10` tela em alemão, `11` aba Alarmes em pt-BR. O fluxo real (botão → tela → "Desligar a luz" → volta) passou por Maestro por `accessibilityIdentifier`. O simulador não muda brilho de verdade: a subida do brilho só se vê no device.
- Device: não instalado (assinatura travada pela migração PF→PJ).

## 5. O que ficou de fora
- Luz com o app fechado ou o iPhone bloqueado: impossível no iOS. A tela diz isso.
- Smart wake + luz na mesma noite: a luz pede o iPhone na mesa de cabeceira, a detecção de sono leve pede o colchão. A noite na mesa sai marcada como "dados limitados"; o alarme toca no horário fixo (ou antes, se houver noite rastreada no colchão).
- Som do AlarmKit (iOS 26) é o padrão do sistema, sem volume gradual (`SystemAlarmScheduler.swift:148`). Passar `sound: .named(...)` exige teste em device antes; não mexi num caminho que decide se o alarme toca.
- Testar no device: brilho real subindo, tela acesa a noite toda carregando, toque do AlarmKit por cima da tela de luz, brilho restaurado ao sair.

## 6. Texto da loja que promete mais do que o iOS deixa (decisão do João)
- Description en-US "SUNRISE ON YOUR SCREEN — Light and volume rise together like a sunrise…": hoje a luz sobe antes do alarme só com o app aberto; no iOS 26 o volume do toque do sistema não sobe. Sugestão: "SUNRISE LIGHT ON YOUR NIGHTSTAND — Leave Sunrise open while charging and the screen glows from red to warm white before your alarm."
- "Volume ramps up gradually" (description) e o print 4 "Volume rises over 2 min": verdade só no toque dentro do app, não no alerta do AlarmKit.
- "see your sleep phases, efficiency, score" (description), print 3 (REM/Deep/86) e paywall "In-depth sleep analysis — Phases…": acrescentar "estimated from movement" ou equivalente.
- Subtitle "Gentle Light" / "com Luz": agora tem base (modo mesa de cabeceira), mas condicionada ao app aberto.
- Keywords `sunlight,lamp,dawn`: mesma ressalva.

## 7. Rascunho de resposta pra assinante (o João envia)

> Hi, thank you for writing, and I'm sorry Sunrise didn't work the way you expected.
>
> You're right on both points. The sunrise light only showed after the alarm had already rung, and the sleep stages were presented as if they were measured, even on nights when the phone could hardly feel any movement.
>
> Subscriptions are handled by Apple, so I can't cancel or refund from my side. To cancel: Settings > [your name] > Subscriptions > Sunrise > Cancel Subscription. To ask for a refund: reportaproblem.apple.com, sign in with your Apple ID and choose "Request a refund".
>
> Your feedback is already shaping the next version: a real sunrise light that slowly brightens the screen from red to warm white in the minutes before your alarm (with Sunrise left open on the nightstand while charging), and sleep statistics that are clearly labeled as estimates, with low-data nights marked and left out of your averages.
>
> Thanks again for taking the time to tell me. If you give it another try later, I'd love to hear how it goes.
>
> João, Sunrise

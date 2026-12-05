# Mercado TikTok — Sunrise Alarm Clock: Wake Up (nicho: acordar / soneca / sono) — 14/10/2026

Método: `video/_research/MARKET-METHOD.md`. Público: Brasil, pt-BR. Coleta feita em 14/10/2026 (noite, horário de Brasília).
Dados brutos e scripts: `research/2026-10-14_tiktok-market-sunrise_raw/` (`suggest.json`, `suggest_extra.json`, `supply.json`, `shorts.json`, `yt_extra.json`, `trends.json`, `tags_extra.json`, `rows.json` + `suggest.py`, `supply.py`, `shorts.py`, `trends.py`).

## 0. O que o app entrega (lido do código, `Apps/intermediate/soninho_ios/`, sem alterar nada)

| Recurso | Onde está | Livre / premium |
|---|---|---|
| Alarme inteligente com janela (padrão 30 min): toca quando você se mexe/está mais leve, nunca no início da janela; se nada qualificar, o alarme fixo do AlarmKit toca na hora | `SmartWakeDecider.swift`, `MotionSleepMonitor.swift`, `AlarmModel.smartAlarmWindow` | livre |
| Leitura da noite por movimento (actigrafia Cole-Kripke) + microfone (classificador de som da Apple: ronco = dormindo, fala = acordado) | `SleepStagingEngine.swift`, `SleepSoundMonitor.swift` | livre |
| Missões para desligar: matemática (livre); chacoalhar, digitar, memória (premium), 3 dificuldades | `WakeMissionModel.swift`, `WakeUpSettingsSection.swift` (abre o paywall) | misto |
| Anti-soneca: limite de sonecas, duração (padrão 9 min), confirmação "ainda acordado?" depois de desligar (anti-relapse) | `AlarmModel` (`snoozeLimit`, `antiRelapseEnabled`), `WakeConfirmationView.swift` | — |
| Despertar gradual (volume sobe em ~2 min) com tela de nascer do sol animada | `SunriseBackground.swift`, `gradualWakeEnabled` | — |
| 10 sons (nascer do sol, pássaros, oceano, piano, chuva…) | `AlarmSound` | — |
| Estatísticas de sono, nota da noite, 15 dicas de sono, lembrete de hora de dormir | `StatisticsView`, `SleepTipsService`, `NotificationService+Bedtime` | — |
| Paywall | soft no fim do onboarding + nas missões premium + Settings | — |

**Limite de claim (importa para o roteiro):** o próprio código diz que movimento separa *sono de vigília* e que, dentro do sono, o celular só mede *quietude*; o REM é rotulado com o ciclo de 90 min como desempate fraco (`SleepStagingEngine.swift`, linhas 21-26; LEARNINGS #67). Pode dizer "toca quando você se mexe, sinal de sono mais leve". **Não pode** dizer "detecta seu sono REM" nem "lê suas fases do sono". **Também não existe calculadora do sono** no app: ele mede a noite, não calcula horário.

## 1. Como cada número foi medido

| Fonte | Comando / endpoint | Funcionou? |
|---|---|---|
| TikTok search suggest | `GET tiktok.com/api/search/general/sug/?keyword=<t>&from_page=search&aid=1988&region=BR`, **com o cookie** da home (`GET tiktok.com/`). Sem cookie volta `sug_list: []` | sim, com cookie. Volta sempre ~10 itens e completa com termo parecido; só conto o que **começa com o termo** |
| TikTok hashtag | `GET tiktok.com/api/challenge/detail/?challengeName=<tag>&aid=1988` → `statsV2.videoCount/viewCount` | sim (contagem de vídeos e views totais de toda a vida da tag, no mundo) |
| TikTok discover | `GET tiktok.com/discover/<slug>` sem seguir redirect: 200 com `webapp.kap-detail` = o TikTok tem página de palavra-chave; 301 para a home = não tem | sim, mas a página não traz vídeo nem contagem. Só o fato de existir e a data de criação (`createTime`) |
| TikTok busca de vídeos / lista da tag | `api/search/general/full`, `api/challenge/item_list` | **bloqueado** (200 com corpo vazio, exige assinatura) |
| Google Suggest | `suggestqueries.google.com/complete/search?client=firefox&hl=pt-BR&gl=br&q=<t>`, com e sem " tiktok", + alfabeto a-z em 14 sementes | sim |
| YouTube Suggest | mesmo endpoint com `&ds=yt` | sim |
| Google Trends | `trends.google.com/trends/api/explore` + `widgetdata/multiline`, BR, 12 meses, 3 lotes de 5 com a âncora "como acordar cedo" em todos (índice: âncora = 100) | sim |
| YouTube busca (longos) | `youtube.com/results?search_query=<t>` → `ytInitialData.videoRenderer` (título, views, idade, canal) | sim |
| YouTube Shorts | `…&sp=EgIQCQ%253D%253D` → `shortsLockupViewModel.accessibilityText` (título + views; **sem data**) | sim, mas falha às vezes (refeito até 3×); "rotina matinal" voltou vazio nas 3 |

Leitura do Shorts como **proxy do TikTok**: o TikTok não deixa ver os vídeos de uma busca; Shorts BR mostra o que o mesmo público consome em formato vertical.

## 2. Tabela de termos

Legenda das colunas de demanda: `G` / `TT` / `YT` = sugestões que começam com o termo (máx. 10) no Google / TikTok / YouTube; `αG` / `αTT` = variações únicas na expansão a-z; `Tr` = Google Trends BR, 12 meses, âncora "como acordar cedo" = 100. Saturação: `Sh` = Shorts top 10 (mediana / máximo de views); `YT` = vídeos longos top 10 (mediana de views; quantos têm ≥ 1 ano).
Encaixe: 0 = não leva ao app · 1 = leva com esforço · 2 = a dor é o que o app resolve.

| # | Termo | Demanda (fonte) | Força | Saturação (números) | Encaixe | Nota |
|---|---|---|---|---|---|---|
| 1 | como acordar cedo | G 10 · TT 10 · YT 10 · αG 69 · αTT 180 · Tr 100 (dobrou no ano: média das 8 1ªs semanas 19 → últimas 8 semanas 38) · discover existe (29/04/2026) · #acordarcedo 31 mil vídeos / 204 mi views | **alta** — o termo mais largo do nicho e crescendo | **dominado**: Sh med 137 mil, 6/10 > 100 mil; YT med 219 mil (Drauzio Varella, Eslen Delanogare, Cariani, Luana Carolina 1,1 mi) | 1 | 5 |
| 2 | como acordar cedo dormindo tarde | TT 7 variações ("msm dormindo tarde") · G 2 · discover existe (06/02/2026) | média | **médio**: Sh med 7 mil (1/9 > 100 mil); YT med 215 mil, 8/10 ≥ 1 ano | 2 | 6 |
| 3 | como acordar sem sono | G 5 · TT 9 · αTT 93 (escola, trabalhar, dormindo tarde) · discover existe (20/10/2025) | **alta** | **dominado**: Sh med 254 mil ("Como não ACORDAR CANSADO?" 2,8 mi); YT med 776 mil (Eslen, Olá Ciência) | 2 | 5 |
| 4 | como parar de apertar soneca / botão soneca | TT: "como parar de apertar soneca", "como nao apertar o botao soneca", "como levantar d acama sem apertar o soneca", "botão soneca despertador / melhor momento / do iphone" (5) · G 0 para a frase; "botão soneca" G 3 · "soneca" sozinho é inútil: 209 variações no Google e 242 no TikTok, quase todas do influencer Soneca ou de soneca de bebê | média (TikTok) / baixa (Google) | **brecha**: Sh med 796, máx 14 mil ("como parar…"); med 1,1 mil, máx 39 mil ("botão soneca"); YT 10/10 ≥ 1 ano, med 2 mil · #botaosoneca 4 vídeos / 1,6 mil views | 2 | **8** |
| 5 | soneca faz mal / modo soneca faz mal | G 7 ("despertador soneca faz mal", "botao soneca faz mal", "faz bem ou mal") · TT 2 · Tr 2 | baixa-média | **brecha**: o que existe é velho e com pouca audiência ("Modo SONECA do DESPERTADOR: FAZ MAL?" 39 mil, há 3 anos; "Não use a função SONECA" 186 views); Sh med 3 mil | 2 | **8** |
| 6 | despertador com desafio / com conta (de matemática) | TT 10 ("com desafio grátis", "de tirar foto", "matemáticos", "para acordar") · TT 8 ("com conta de matemática grátis", "pra desligar") · "despertador matemática" TT 6 · G 1-3 · Tr 0 | média no TikTok, ~zero no Google | **brecha**: nenhum Short em "despertador com desafio"; nos longos, 1 promo de app (1,3 mi, há 8 meses, cara de anúncio) e o resto velho; "com conta" mistura humor viral ("Despertadores Proibidos" 3,4 mi) | 2 | **8** |
| 7 | (app) despertador que te obriga a levantar | TT 8 ("grátis", "app", "a fazer tarefas", "a dançar") · discover `app-despertador-que-te-obriga-a-levantar` existe (04/01/2026) · G 1 | média — intenção explícita de baixar app | **brecha-médio**: Sh med 20 mil (Captain Wake 2,6 mil, "MELHOR APP DE DESPERTADOR" 15 mil); YT med 3,8 mil, 8/10 ≥ 1 ano | 2 | **8** |
| 8 | despertador para quem tem sono pesado | G 4 · YT 3 · TT 3 ("…app", "de pedra") · discover existe (19/01/2026) | média | **médio, com concorrente**: 9 dos 10 Shorts são do app **Wayk** repetindo "o melhor alarme para pessoas com o sono pesado" (944 a 35 mil; um com 978 mil em "sono pesado"); YT med 9 mil, 9/9 ≥ 1 ano | 2 | 7 |
| 9 | sono pesado | G 10 · αG 60 · TT 9 · αTT 117 ("como mudar para leve", "como acordar uma pessoa com sono pesado") · Tr 200 (termo largo, mistura música para dormir) · #sonopesado 1,6 mil vídeos / 16,5 mi | **alta** | **médio**: Sh med 67 mil (humor); longos dominados por "música para sono profundo" (2-10 mi) — outra intenção | 2 | 7 |
| 10 | inércia do sono | TT 10 ("é preguiça", "explicado", "oq é", "de tarde", "tdah", "autista") · G 5 ("prolongada", "sintomas", "tratamento", "tdah") · Tr 0,3 · #inerciadosono 7 vídeos / 13,7 mil | média no TikTok, baixa no Google | **brecha**: Sh med 872 ("A Inércia do Sono: Por Que Você Acorda de Mau Humor?" 415 views; "O botão soneca do seu cérebro" 334); YT med 5 mil | 2 | **8** |
| 11 | ciclo do sono / ciclo do sono 90 minutos | "ciclo do sono" G 10 ("calcular", "horários", "dura quanto tempo"), TT ("aplicativo", "app", "como usar", "explicação"), Tr 277, discover existe (29/04/2026), #ciclodosono 719 vídeos / 24 mi · "90 minutos" G 3, TT 2 | **alta** (o termo-mãe) / média (90 min) | **médio**: "90 minutos" Sh med 481, máx 248 mil; YT med 31 mil (Olá Ciência, Dr. Hiroki Shinkai), 7/10 ≥ 1 ano | 2 (ângulo "o ciclo não é exato") | 7 |
| 12 | calculadora do sono (realmente funciona?) | G 10 ("ciclo", "online", "por idade", "app") · αG 16 · TT 10 ("realmente funciona", "o que é", "chat gpt", "app") · Tr 47 · discover existe (2022) · #calculadoradosono 24 vídeos / 781 mil | **alta** | **médio**: Sh med 11 mil, máx 42 mil, todos de baixa produção ("#fyp"); YT med 370 mil mas 4/4 ≥ 1 ano | 1 (o app não é calculadora; o ângulo é "calculadora chuta, o app mede") | 7 |
| 13 | sono leve × sono profundo / qual sono descansa mais | G "sono leve e sono profundo diferença", "qual sono é melhor rem ou profundo", "qual sono descansa mais", "qual sono é o reparador" · TT 2 · Tr "sono profundo" 763 (puxado por música de dormir) | média | **brecha** na forma de pergunta: Sh med 2,7 mil, máx 27 mil; YT med 19 mil, 9/10 ≥ 1 ano | 2 | 7 |
| 14 | acordar no sono REM / no meio do ciclo | G 6 ("é bom acordar no sono rem", "o que acontece se acordar no sono rem"); G 3 ("como nao acordar no meio do ciclo do sono") · TT 2 | baixa-média | **brecha**: Sh med ~700 nas duas buscas | 2 (sem prometer "detecta REM") | 7 |
| 15 | acordar cansado / por que acordo cansado / mesmo dormindo bem | G 10 · αG 53 · TT 8 · αTT 77 · Tr 85, subindo (28 → 43) · discover `acordar-cansado` existe (23/05/2026) · #acordarcansado 125 vídeos / 781 mil | **alta** | **dominado**: Sh "por que você se sente cansado depois de 8h de sono?" 6,9 mi, "Como não ACORDAR CANSADO?" 2,8 mi; YT med 367 mil, máx 3 mi | 1 (muitas causas: vitamina, apneia, dor, ansiedade) | 5 |
| 16 | não consigo acordar com despertador | G 8 ("o que fazer", "porque", "nem com despertador") · YT 2 · TT fraco ("…por causa da depressão") | média | **médio**: Sh med 43 mil (Evandro Guedes 62 mil, Ana Beatriz); YT med 88 mil, 9/10 ≥ 1 ano | 2 | 7 |
| 17 | por que acordo antes do despertador / é normal | G 2 ("é normal acordar antes do despertador", "por que acordamos antes do despertador") · TT 1 + "acordo antes do despertador" | baixa-média | **brecha de qualidade**: 6 Shorts quase iguais de canal de curiosidade com ~1,3 mil views; máx 25 mil | 1 | 6 |
| 18 | por que a soneca do iPhone é 9 minutos | G: aparece em "por que soneca" ("por que a soneca do iphone é 9min") · TT 0 | baixa | **médio**: Sh med 5 mil, máx 34 mil; longo de 2 mi é canal gringo (Apple Explained) | 1 (gancho de curiosidade, ponte para soneca) | 6 |
| 19 | despertador inteligente | G 10 · αG 84 · TT 9 · αTT 92 · Tr 10 · discover `despertador-inteligente-app` (2022) · #despertadorinteligente 228 vídeos / 898 mil | alta, mas intenção de **hardware** (Garmin, Xiaomi, Alexa, Echo Spot) | **médio**: Sh med 41 mil (review/afiliado de aparelho, Loftie 248 mil) | 1 (2 para "despertador inteligente app/iphone") | 6 |
| 20 | acordar com luz natural / do sol | G 4 ("faz bem", "luz do dia") · TT 9 ("natural", "do sol", "na cara") | média | **brecha**: Sh med 443, máx 4 mil (Eslen 4 mil); YT med 143 mil, 5/6 ≥ 1 ano | 1 (o app tem nascer do sol **na tela** + volume gradual, não luz de verdade) | 6 |
| 21 | dormir 6 horas por dia é suficiente | G 10 (família "dormir 6 horas") · TT 10 | média | **dominado-médio**: Sh med 9,6 mil mas 4/10 > 100 mil; YT máx 3 mi (CNN, Drauzio, Muzy) | 1 | 5 |
| 22 | horário para dormir e acordar | G 10 ("calculadora", "por idade", "8 horas") · TT 10 | **alta** | **dominado**: Sh med 178 mil, vários milhões ("COMO ACORDAR CEDO PRA AULA?" 4,4 mi) | 1 | 5 |
| 23 | acordar 5 da manhã | TT 10 · αTT 128 (escola, treinar, meme, trabalhar) · G 4 ("significado espiritual" lidera) · Tr 124 (mistura o espiritual) · #5amclub 146 mil vídeos / 988 mi | **alta** | **dominado**: Sh "Acordar 05:00 da manhã pra correr não é comigo" 7,2 mi (humor); YT med 140 mil de coach | 1 | 4 |
| 24 | rotina matinal | G 10 · αG 61 · TT 9 · αTT 222 · Tr 5 (baixa no Google, enorme no TikTok) · discover existe (28/04/2026) · #rotinamatinal 40 mil vídeos / 335 mi | **alta** no TikTok | **dominado** por vlog de lifestyle com pessoa na câmera ("ROTINA MATINAL 6:00", "das meninas" 354 mil) | 0 | 3 |

## 3. Top 5 oportunidades (alta busca + brecha + encaixe)

**1. Soneca faz mal? (cluster 4 + 5) — nota 8**
O TikTok sugere "como parar de apertar soneca" e "como não apertar o botão soneca", e o Google sugere "soneca faz mal". O que existe responde com pouca audiência (mediana de 796 a 3 mil) e um alarmismo ("destrói seu cérebro") que a pesquisa **não sustenta**: no estudo de Sundelin et al. (Journal of Sleep Research, 2023), 30 min de soneca não pioraram a cognição de quem tem o hábito e evitaram acordar do sono profundo ([Wiley](https://newsroom.wiley.com/press-releases/press-release-details/2023/Is-it-ok-to-press-the-snooze-button/default.aspx), [PsyPost](https://www.psypost.org/2023/12/brief-snooze-periods-might-help-alleviate-drowsiness-without-other-adverse-consequences-214909)). Esse contraponto honesto é a brecha, e o mecanismo é o mesmo do alarme inteligente.
- Gancho falado: "Todo mundo diz que apertar soneca faz mal. Um estudo de 2023 diz que o problema é outro: de qual sono você acorda."
- Texto na tela: **"Soneca faz mal? Depende"**
- Fecho no app: janela de 30 min que toca quando você se mexe + limite de sonecas.

**2. O despertador que só desliga se você resolver (termos 6 + 7) — nota 8**
O TikTok sugere "despertador com desafio grátis", "despertador com conta de matemática grátis", "despertador que te obriga a levantar app". É intenção de baixar app, e o YouTube não tem Short em "despertador com desafio". Demo pura, sem pessoa.
- Gancho falado: "Esse despertador não para de tocar até você acertar a conta."
- Texto na tela: **"Só desliga se acertar"**
- Mostra: missão de matemática (livre) tocando → erro → acerto → "ainda acordado?" (anti-relapse). Chacoalhar e memória aparecem como "nível difícil" (premium, leva ao paywall).

**3. Não é preguiça, é inércia do sono (termo 10) — nota 8**
O TikTok sugere "inércia do sono é preguiça", "oq é", "explicado"; a hashtag tem 7 vídeos e os Shorts têm mediana de 872 views. Ciência explicada de forma simples, com encaixe direto: inércia é pior quando você é acordado do sono profundo.
- Gancho falado: "Se você acorda e fica 20 minutos zumbi, isso tem nome — e não é preguiça."
- Texto na tela: **"Não é preguiça. É inércia"**
- Fecho no app: acordar num momento de sono mais leve (movimento), sem prometer "detecta fase".

**4. A calculadora do sono chuta (termos 11 + 12 + 14) — nota 7**
"Calculadora do sono" tem demanda alta (G 10, TT 10, Trends 47) e o TikTok sugere "calculadora do sono realmente funciona". Os Shorts são fracos (mediana de 11 mil, todos "#fyp"). Ângulo: o ciclo de 90 min é média, não relógio; a calculadora acerta o horário de ninguém em particular, o app mede a sua noite.
- Gancho falado: "A calculadora do sono assume que seu ciclo tem 90 minutos certinhos. O seu provavelmente não tem."
- Texto na tela: **"90 minutos é só média"**
- Mostra: calculadora (genérica, desenhada, sem marca) × gráfico da noite no app.
- Atenção: o número "ciclos variam de ~70 a ~120 min" precisa de fonte no roteiro (não verificado nesta sessão).

**5. Despertador pra quem tem sono pesado (termos 8 + 9 + 16) — nota 7**
A demanda é real e explícita ("…para quem tem sono pesado app", página discover desde jan/2026), e "sono pesado" está em Trends 200. Mas o **Wayk** já ocupa a busca com o mesmo vídeo repetido (1-35 mil, um com 978 mil). A brecha é de qualidade e de formato, não de vazio: lista útil em vez de anúncio repetido.
- Gancho falado: "Tem sono pesado? Volume alto não resolve. Três coisas que resolvem."
- Texto na tela: **"Sono pesado? Testa isso"**
- Mostra: 1) missão física (chacoalhar), 2) confirmação "ainda acordado?", 3) limite de soneca.

Logo atrás: "é bom acordar no sono REM?" (14) e "por que acordo antes do despertador" (17), boas para a série de ciência explicada, com encaixe mais fraco.

## 4. Veredito do nicho — nota **6/10**

- **Por que sim:** as buscas de intenção específica (soneca, despertador com desafio/conta, "que te obriga a levantar", inércia do sono, "calculadora realmente funciona") têm várias variações no suggest do TikTok, e o vertical que responde é fraco: mediana de Shorts entre 500 e 20 mil e vídeos longos com mais de 1 ano. Duas dessas buscas levam direto à feature que dá pra mostrar em 3 s (missão) e ao paywall (missões premium), sem precisar de pessoa na câmera.
- **Por que não:** onde o volume é grande (acordar cedo, acordar cansado, horário para dormir, rotina matinal, acordar 5 da manhã), o vertical é de médicos e neurocientistas com marca (Drauzio, Eslen, Ana Beatriz, Muzy) e de vlog de lifestyle, com centenas de mil a milhões de views. As brechas têm demanda baixa no Google (Trends 0 a 2 contra a âncora 100), e o volume absoluto delas no TikTok não é mensurável. Já existe app concorrente (Wayk, Captain Wake, "Desafios despertador") postando no nicho.
- **O que precisa para funcionar:** uma série, não um vídeo — duas linhas alternadas (demo da missão / ciência do despertar com fonte na tela), legenda com a frase exata do suggest do TikTok, e disciplina de claim: nada de "detecta REM", nada de diagnóstico (TDAH, depressão, apneia aparecem nas sugestões e devem ficar de fora), "soneca destrói o cérebro" nunca.

## 5. O que NÃO foi medido e por quê

- **Volume absoluto de busca no TikTok**: o suggest dá presença e número de variações, não volume. `hot_level` volta 0 em todas as sugestões.
- **Vídeos do TikTok por busca (views, idade, autor)**: `api/search/general/full` e `api/challenge/item_list` voltam vazios sem assinatura; as páginas `/tag` e `/discover` não trazem vídeo no HTML. A saturação do TikTok foi estimada por Shorts BR (proxy) + contagem das hashtags.
- **Contagem das hashtags por país e por período**: `statsV2` é global e de toda a vida da tag (#morningroutine, #sleeptok etc. são majoritariamente em inglês).
- **Idade dos Shorts**: o `shortsLockupViewModel` não traz data; a idade só foi medida nos vídeos longos.
- **Tamanho dos canais (inscritos)**: não vem no resultado de busca; "grande/pequeno" foi julgado por views e nome conhecido.
- **Shorts de "rotina matinal"**: 3 tentativas vazias; ficou só com os longos e a hashtag.
- **Páginas discover**: a existência é um sinal fraco e inconsistente (`como-acordar-cedo` existe, `acordar-5-da-manha` e `inercia-do-sono` não, embora tenham demanda); não pesou na nota sozinha.
- **TikTok Creative Center** (top ads/hashtags): não tentado nesta coleta; em 14/10 ele respondeu `40101 no permission` para robô (`2026-10-14_trends.md`).
- **Instagram**: fora do método.
- **Fonte das durações citadas nos ganchos** (inércia de até ~30 min, ciclo de 70-120 min): não verificada nesta sessão. O estudo da soneca (Sundelin 2023) foi conferido.

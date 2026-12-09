import XCTest

// MARK: - State Tree Config (GENERATED — do not edit)
// Source: qa/state_tree.json · generator: _GambitStudio/scripts/verify/state_tree.py gen · 2026-12-08
extension StateTreeConfig {
    static let current = StateTreeConfig(
        bundleId: "com.gambitstudio.soninho",
        launchArguments: ["-AppleLanguages", "(en)", "-AppleLocale", "en_US", "-hasCompletedOnboarding", "YES"],
        launchEnvironment: [:],
        onboarding: .init(
            present: false,
            nextIds: ["onboarding.getStarted"],
            optionPrefix: "",
            optionIds: [],
            maxAnswers: 1,
            maxSteps: 4),
        paywall: .init(
            present: true,
            rootIds: ["paywall.purchase", "paywall.retry"],
            planPrefix: "paywall.plan.",
            planExclude: [],
            minPlans: 2,
            ctaIds: ["paywall.purchase"],
            closeIds: ["paywall.close"],
            restoreIds: ["paywall.restore"],
            legalIds: ["paywall.privacy", "paywall.terms"],
            legalLabels: [],
            exitOfferDismissIds: [],
            openFromApp: [.tab(3), .tapId("settings.premium", scroll: true)],
            afterOnboarding: false),
        mainRootIds: [],
        tabIds: [],
        crawlSecondsPerTab: 60.0,
        crawlDepth: 2,
        denyIds: [],
        denyLabelPattern: "(delete|remove|reset|erase|clear all|log ?out|sign ?out|apagar|excluir|remover|limpar|redefinir|share|compartilhar|rate|avaliar|write a review|mail|contact|contato|feedback|purchase|subscribe|buy|assinar|comprar|restore|restaurar)",
        extraCloseIds: ["bedside.exit", "bedside.setup.later"],
        deepLinks: []
    )
}

// MARK: - Generated branches
extension StateTreeTests {
    /// Flow: the hotfix's screen: open the Sleep tab from the Alarm tab, come back, open it again (SleepTrackerView idle state; Start is covered by the crawl and cancels in the simulator, no accelerometer)
    @objc func test_201_Flow_sleep_tab_open() {
        launchApp()
        reachMain()
        run([
            .tab(1),
            .pause(3.0),
            .tab(0),
            .pause(1.0),
            .tab(1),
            .pause(2.0),
            .tab(3)
        ], flow: "sleep_tab_open")
    }

    /// Flow: test_04 froze twice right after this sequence (new-alarm sheet opened and cancelled twice, then the Sleep tab): sheet → Cancel → sheet → Cancel → Sleep tab → Alarm tab
    @objc func test_202_Flow_alarm_sheet_cancel_then_sleep_tab() {
        launchApp()
        reachMain()
        run([
            .tab(0),
            .tapId("alarm.add", scroll: false),
            .pause(2.0),
            .dismiss,
            .pause(1.0),
            .tapId("alarm.add", scroll: false),
            .pause(2.0),
            .dismiss,
            .pause(1.0),
            .tab(1),
            .pause(3.0),
            .tab(0),
            .assertId("alarm.add")
        ], flow: "alarm_sheet_cancel_then_sleep_tab")
    }

    /// Flow: core action: new alarm with gradual sound → Save asks notifications + AlarmKit in context (harness denies both) → nightstand setup sheet (Later) → alarm persists across a relaunch and the Alarm tab says it can be silenced (alarm.reliability, AlarmReliabilityBanner.swift:72; SmartAlarmViewModel.saveAlarm:252-310)
    @objc func test_203_Flow_alarm_create_save_relaunch() {
        launchApp()
        reachMain()
        run([
            .tab(0),
            .tapId("alarm.add", scroll: false),
            .pause(1.5),
            .tapId("alarm.gradual", scroll: true),
            .tapId("alarm.save", scroll: false),
            .pause(2.5),
            .tab(0),
            .pause(2.0),
            .tab(0),
            .pause(1.5),
            .tapIdIfExists("bedside.setup.later"),
            .pause(1.0),
            .relaunch,
            .pause(2.0),
            .tab(0),
            .waitId("alarm.reliability", 12.0),
            .assertId("alarm.add")
        ], flow: "alarm_create_save_relaunch")
    }

    /// Flow: free user picks a locked Premium wake mission in the new-alarm sheet → offer paywall (source gate_mission_<id>, WakeUpSettingsSection.swift:56-63) → every plan → close; a new alarm starts WITH shake selected (SmartAlarmViewModel.swift:241-243, 'a mission already saved keeps working'), so the walk is: typing (locked) → paywall; math (free) selects; shake, now locked because mission != shake → paywall; Cancel leaves the sheet. Paywall waits are long on purpose: under load the cover from inside the sheet took > 12 s (08/12/2026)
    @objc func test_204_Flow_gated_mission_paywall() {
        launchApp()
        reachMain()
        run([
            .tab(0),
            .tapId("alarm.add", scroll: false),
            .pause(1.5),
            .tapId("alarm.mission.typing", scroll: true),
            .waitId("paywall.purchase", 30.0),
            .pause(2.5),
            .paywall,
            .pause(1.0),
            .tapId("alarm.mission.math", scroll: true),
            .pause(1.0),
            .tapId("alarm.mission.shake", scroll: true),
            .waitId("paywall.purchase", 30.0),
            .pause(2.5),
            .paywall,
            .pause(1.0),
            .dismiss,
            .pause(1.0),
            .assertId("alarm.add")
        ], flow: "gated_mission_paywall")
    }

    /// Flow: Settings: premium row opens the offer paywall (source settings) → restore with nothing to restore ('No purchases to restore' alert) → close; reminder + auto-start toggles (notification prompt denied) survive a relaunch
    @objc func test_205_Flow_settings_paywall_restore_relaunch() {
        launchApp()
        reachMain()
        run([
            .tab(3),
            .tapId("settings.premium", scroll: true),
            .waitId("paywall.purchase", 10.0),
            .pause(2.5),
            .tapId("paywall.restore", scroll: false),
            .pause(5.0),
            .dismiss,
            .pause(1.0),
            .tapIdIfExists("paywall.close"),
            .pause(1.0),
            .tapId("settings.reminder.toggle", scroll: true),
            .pause(2.0),
            .tab(3),
            .tapId("settings.autostart.toggle", scroll: true),
            .pause(1.5),
            .relaunch,
            .pause(2.0),
            .tab(3),
            .assertId("settings.autostart.toggle")
        ], flow: "settings_paywall_restore_relaunch")
    }

    /// State: REAL first run: relaunch with -hasCompletedOnboarding NO → 3 onboarding pages by swipe (one swipe back) → Get Started → onboarding paywall (source onboarding) → every plan → X → Alarm tab
    @objc func test_301_State_first_run_onboarding() {
        launchApp()
        reachMain()
        relaunch(extraArguments: ["-hasCompletedOnboarding", "NO"], environment: [:])
        XCTAssertTrue(anyExists(ids: [], timeout: 10) || true, "state first_run_onboarding: expected screen missing")
        run([
            .pause(2.0),
            .swipeLeft,
            .swipeRight,
            .swipeLeft,
            .swipeLeft,
            .pause(1.0),
            .tapId("onboarding.getStarted", scroll: false),
            .pause(1.0),
            .paywall,
            .waitId("alarm.add", 10.0)
        ], flow: "first_run_onboarding")
        crawl(screen: "state first_run_onboarding", seconds: 20.0, tabIndex: nil)
    }

    /// State: populated Stats: DEBUG -StatsTestSeedNights seeds a reliable night, a nightstand night, a nap and an 8 h night (DebugAutomation.swift:178) → limited-data honesty views → night detail push
    @objc func test_302_State_stats_seeded_nights() {
        launchApp()
        reachMain()
        relaunch(extraArguments: ["-StatsTestSeedNights", "1"], environment: [:])
        XCTAssertTrue(anyExists(ids: [], timeout: 10) || true, "state stats_seeded_nights: expected screen missing")
        run([
            .tab(2),
            .pause(2.0),
            .tapId("stats.history.night", scroll: true),
            .pause(1.5),
            .back,
            .pause(1.0),
            .tab(2)
        ], flow: "stats_seeded_nights")
        crawl(screen: "state stats_seeded_nights", seconds: 45.0, tabIndex: nil)
    }

    /// State: populated Alarm tab: DEBUG -SmartWakeTestAlarmMinutes 30 seeds an enabled smart alarm (DebugAutomation.swift:96); -QAReliability notificationsOff pins the silenced-alarm notice (SmartAlarmViewModel.swift:328) so alarm.reliability proves the alarm is there → sunrise light card + alarm card; crawl edits it
    @objc func test_303_State_smart_alarm_seeded() {
        launchApp()
        reachMain()
        relaunch(extraArguments: ["-SmartWakeTestAlarmMinutes", "30", "-QAReliability", "notificationsOff"], environment: [:])
        XCTAssertTrue(anyExists(ids: [], timeout: 10) || true, "state smart_alarm_seeded: expected screen missing")
        run([
            .pause(2.0),
            .tab(0),
            .waitId("alarm.reliability", 12.0)
        ], flow: "smart_alarm_seeded")
        crawl(screen: "state smart_alarm_seeded", seconds: 45.0, tabIndex: nil)
    }

    /// State: bedside sunrise light open (DEBUG -BedsideTestAlarmMinutes 10 → BedsideSunriseViewModel.debugStart) → full-screen overlay → Exit returns to the app
    @objc func test_304_State_bedside_light_seeded() {
        launchApp()
        reachMain()
        relaunch(extraArguments: ["-BedsideTestAlarmMinutes", "10"], environment: [:])
        XCTAssertTrue(anyExists(ids: ["bedside.exit", "bedside.clock", "bedside.screen"], timeout: 10) || false, "state bedside_light_seeded: expected screen missing")
        run([
            .pause(1.5),
            .tapId("bedside.exit", scroll: false),
            .pause(1.5),
            .waitId("alarm.add", 8.0)
        ], flow: "bedside_light_seeded")
        crawl(screen: "state bedside_light_seeded", seconds: 15.0, tabIndex: nil)
    }

    /// State: premium look (DEBUG -QAPremiumUI, PremiumBadge.swift:39) → toolbar badge alarm.premium → PaywallView mode .owned (paywall.rate + manage + legal, no plans) → X
    @objc func test_305_State_premium_look_owned_paywall() {
        launchApp()
        reachMain()
        relaunch(extraArguments: ["-QAPremiumUI"], environment: [:])
        XCTAssertTrue(anyExists(ids: ["alarm.premium"], timeout: 10) || false, "state premium_look_owned_paywall: expected screen missing")
        run([
            .tab(0),
            .tapId("alarm.premium", scroll: false),
            .waitId("paywall.rate", 8.0),
            .assertId("paywall.manage"),
            .tapId("paywall.close", scroll: false),
            .pause(1.0),
            .assertId("alarm.add")
        ], flow: "premium_look_owned_paywall")
        crawl(screen: "state premium_look_owned_paywall", seconds: 15.0, tabIndex: nil)
    }

}

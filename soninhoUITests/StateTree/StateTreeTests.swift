// GENERATED from _GambitStudio/templates/uitests — edit the template, then `state_tree.py gen`.
import XCTest

// MARK: - State Tree Tests
/// The lab's per-app state-tree walk (LEARNINGS #147). Every test starts from a FRESH INSTALL —
/// `state_tree.py run` uninstalls the app before each method — so first-run branches are real.
/// After every tap `assertAlive` fails the test if the app is not `.runningForeground`.
/// App-specific branches (answers, flows, states) are generated into `StateTreeConfig.swift`.
final class StateTreeTests: StateTreeCase {
    // MARK: - First run
    /// Onboarding (answer 0, swipe back once) → paywall → every plan card twice → close → main.
    func test_01_FirstRun_Onboarding_Paywall_Plans_Close() {
        launchApp()
        walkOnboarding(answer: 0, exploreBack: true)
        if cfg.paywall.present && cfg.paywall.afterOnboarding {
            walkPaywallPlans(cycles: 2, context: "onboarding paywall")
            closePaywall(context: "onboarding paywall")
        }
        XCTAssertTrue(waitForMain(), "main screen not reached")
    }

    // MARK: - Paywall
    /// Each plan → CTA → StoreKit sheet cancelled; then restore (with nothing to restore).
    func test_02_Paywall_CTA_Cancel_Restore() throws {
        launchApp()
        try XCTSkipUnless(cfg.paywall.present, "app has no paywall")
        try openPaywallForTest()
        for plan in planIds() {
            tap(id: plan, "select \(plan)", timeout: 4, waitHittable: 2)
            guard let cta = firstExisting(ids: cfg.paywall.ctaIds, timeout: 4) else {
                return XCTFail("no CTA (\(cfg.paywall.ctaIds)) on the paywall")
            }
            tap(cta, "CTA with \(plan)", timeout: 2, waitHittable: 3)
            cancelStoreKitSheet()
            assertAlive("StoreKit sheet cancelled (\(plan))")
            XCTAssertTrue(firstExisting(ids: cfg.paywall.rootIds, timeout: 8) != nil, "paywall gone after cancelling \(plan)")
        }
        if let restore = firstExisting(ids: cfg.paywall.restoreIds, timeout: 3) {
            tap(restore, "restore", timeout: 2, waitHittable: 3)
            pause(4)
            handleSystemAlerts()
            assertAlive("restore finished")
        }
        if isPaywallVisible { closePaywall(context: "after CTA/restore") }
    }

    /// Terms / privacy links leave to Safari and come back.
    func test_03_Paywall_LegalLinks() throws {
        launchApp()
        try XCTSkipUnless(cfg.paywall.present, "app has no paywall")
        try openPaywallForTest()
        var opened = 0
        let links = cfg.paywall.legalIds.map { element(id: $0) }
            + cfg.paywall.legalLabels.map { app.descendants(matching: .any).matching(NSPredicate(format: "label ==[c] %@", $0)).firstMatch }
        for link in links where link.waitForExistence(timeout: 2) {
            tap(link, "legal link \(link.identifier.isEmpty ? link.label : link.identifier)", timeout: 1, waitHittable: 3)
            pause(2)
            app.activate()
            XCTAssertTrue(app.wait(for: .runningForeground, timeout: 8), "app did not come back after a legal link")
            assertAlive("back from legal link")
            opened += 1
        }
        print("STATE_TREE_LEGAL_LINKS \(opened)")
        if isPaywallVisible { closePaywall(context: "after legal links") }
    }

    // MARK: - Main app
    /// Every tab, every control (depth from the config), liveness after each tap.
    func test_04_Tabs_Crawl() {
        launchApp()
        reachMain()
        let count = max(1, tabCount)
        for index in 0..<count {
            if tabCount > 0 { selectTab(index) }
            pause(1)
            crawl(screen: "tab \(index)", seconds: cfg.crawlSecondsPerTab, tabIndex: tabCount > 0 ? index : nil)
        }
    }

    /// Returning user: relaunch skips onboarding; paywall opened from inside the app works too.
    func test_05_Returning_User_Paywall_From_App() {
        launchApp()
        reachMain()
        app.terminate()
        app.launch()
        assertAlive("relaunch as returning user")
        XCTAssertTrue(waitForMain(timeout: 10), "returning user did not land on the main screen")
        XCTAssertFalse(anyExists(ids: cfg.onboarding.nextIds.filter { $0.hasPrefix("onboarding.") }),
                       "onboarding shown again to a returning user")
        guard cfg.paywall.present, !cfg.paywall.openFromApp.isEmpty else { return }
        run(cfg.paywall.openFromApp, flow: "open paywall from app")
        walkPaywallPlans(cycles: 1, context: "in-app paywall")
        closePaywall(context: "in-app paywall")
        assertAlive("in-app paywall closed")
    }

    /// Deep links warm and cold.
    func test_06_DeepLinks() throws {
        launchApp()
        try XCTSkipIf(cfg.deepLinks.isEmpty, "app registers no deep link")
        reachMain()
        for url in cfg.deepLinks {
            openDeepLink(url, step: "warm")
        }
        for url in cfg.deepLinks {
            app.terminate()
            openDeepLink(url, step: "cold")
            if isPaywallVisible { closePaywall(context: "cold deep link") }
        }
    }

    // MARK: - Helpers
    /// Paywall through the onboarding (first run) or, when the app has none there, from inside it.
    func openPaywallForTest() throws {
        walkOnboarding(answer: 0)
        if cfg.paywall.afterOnboarding, firstExisting(ids: cfg.paywall.rootIds, timeout: 10) != nil { return }
        guard !cfg.paywall.openFromApp.isEmpty else {
            throw XCTSkip("paywall not after onboarding and no open_from_app steps")
        }
        if isPaywallVisible { return }
        _ = waitForMain()
        run(cfg.paywall.openFromApp, flow: "open paywall from app")
        XCTAssertTrue(firstExisting(ids: cfg.paywall.rootIds, timeout: 10) != nil, "paywall did not open from the app")
    }

    /// Relaunch with extra launch arguments (empty / error / seeded states).
    func relaunch(extraArguments: [String], environment: [String: String] = [:]) {
        app.terminate()
        app.launchArguments = cfg.launchArguments + extraArguments
        app.launchEnvironment = cfg.launchEnvironment.merging(environment) { $1 }
        app.launch()
        assertAlive("relaunch with \(extraArguments)")
    }
}

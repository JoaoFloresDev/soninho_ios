// GENERATED from _GambitStudio/templates/uitests — edit the template, then `state_tree.py gen`.
import XCTest

// MARK: - State Tree Config Model
/// Filled by the generated `StateTreeConfig.swift` (`static let current`), from `<app>/qa/state_tree.json`.
struct StateTreeConfig: Sendable {
    struct Onboarding: Sendable {
        var present: Bool
        var nextIds: [String]
        var optionPrefix: String
        var optionIds: [String]
        var maxAnswers: Int
        var maxSteps: Int
    }

    struct Paywall: Sendable {
        var present: Bool
        var rootIds: [String]
        var planPrefix: String
        var planExclude: [String]
        var minPlans: Int
        var ctaIds: [String]
        var closeIds: [String]
        var restoreIds: [String]
        var legalIds: [String]
        var legalLabels: [String]
        var exitOfferDismissIds: [String]
        var openFromApp: [StateTreeCase.Step]
        var afterOnboarding: Bool
    }

    var bundleId: String
    var launchArguments: [String]
    var launchEnvironment: [String: String]
    var onboarding: Onboarding
    var paywall: Paywall
    var mainRootIds: [String]
    var tabIds: [String]
    var crawlSecondsPerTab: TimeInterval
    var crawlDepth: Int
    var denyIds: [String]
    var denyLabelPattern: String
    var extraCloseIds: [String]
    var deepLinks: [String]
}

// MARK: - Walkers
@MainActor
extension StateTreeCase {
    // MARK: Screens
    var isPaywallVisible: Bool { cfg.paywall.present && anyExists(ids: cfg.paywall.rootIds) }

    var isMainVisible: Bool {
        if !cfg.mainRootIds.isEmpty { return anyExists(ids: cfg.mainRootIds) }
        if !cfg.tabIds.isEmpty { return anyExists(ids: cfg.tabIds) }
        return app.tabBars.firstMatch.exists
    }

    func waitForMain(timeout: TimeInterval = 10) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if isMainVisible { return true }
            pause(0.4)
        }
        return isMainVisible
    }

    // MARK: Onboarding
    /// Walks the onboarding picking answer `answer` (modulo the option count) at every question.
    /// Returns true once the paywall or the main screen is on screen.
    @discardableResult
    func walkOnboarding(answer: Int = 0, exploreBack: Bool = false) -> Bool {
        guard cfg.onboarding.present else { return true }
        var wentBack = false
        for stepIndex in 0..<cfg.onboarding.maxSteps {
            // Onboarding controls on screen win: a TabView behind a full-screen onboarding still exists.
            let onboardingUp = firstExisting(ids: cfg.onboarding.nextIds, timeout: stepIndex == 0 ? 8 : 3) != nil
                || !onboardingOptions().isEmpty
            if !onboardingUp && (isPaywallVisible || isMainVisible) { return true }
            if !onboardingUp { break }
            let options = onboardingOptions()
            if !options.isEmpty {
                let pick = options[answer % options.count]
                tap(id: pick, "onboarding step \(stepIndex + 1) answer \(answer % options.count) (\(pick))")
            }
            guard let next = firstExisting(ids: cfg.onboarding.nextIds, timeout: 5) else { break }
            tap(next, "onboarding step \(stepIndex + 1) \(liveSnapshot(next)?.identifier ?? "next")", waitHittable: 3)
            if exploreBack && !wentBack && !isPaywallVisible && !isMainVisible {
                wentBack = true
                app.swipeRight()
                pause(0.6)
                assertAlive("onboarding swipe back from step \(stepIndex + 2)")
            }
        }
        let reached = isPaywallVisible || isMainVisible
        || firstExisting(ids: cfg.paywall.rootIds + cfg.mainRootIds, timeout: 6) != nil
        XCTAssertTrue(reached, "onboarding never reached the paywall or the main screen")
        return reached
    }

    func onboardingOptions() -> [String] {
        if !cfg.onboarding.optionIds.isEmpty {
            return cfg.onboarding.optionIds.filter { element(id: $0).exists }
        }
        return ids(withPrefix: cfg.onboarding.optionPrefix, excluding: [])
    }

    // MARK: Paywall
    func planIds() -> [String] {
        ids(withPrefix: cfg.paywall.planPrefix, excluding: cfg.paywall.planExclude)
    }

    /// Selects every plan card, `cycles` times, asserting the app survives each switch.
    func walkPaywallPlans(cycles: Int = 2, context: String) {
        XCTAssertTrue(firstExisting(ids: cfg.paywall.rootIds, timeout: 12) != nil, "\(context): paywall not on screen")
        pause(2.5) // entrance animation of the plan cards
        let plans = planIds()
        print("STATE_TREE_PLANS \(context): \(plans)")
        XCTAssertGreaterThanOrEqual(plans.count, cfg.paywall.minPlans,
                                    "\(context): \(plans.count) plan card(s) — products not loaded? (StoreKit config)")
        for cycle in 1...max(1, cycles) {
            for plan in plans.reversed() + plans {
                tap(id: plan, "\(context) select \(plan) (cycle \(cycle))", timeout: 4, waitHittable: 2)
            }
        }
    }

    /// Closes the paywall through its X (fades in after a cooldown) and the exit offer, if any.
    func closePaywall(context: String) {
        guard let close = firstExisting(ids: cfg.paywall.closeIds, timeout: 8) else {
            return XCTFail("\(context): no close button on the paywall")
        }
        XCTAssertTrue(tap(close, "\(context) close X", timeout: 2, waitHittable: 12), "\(context): close X not tappable")
        if let exit = firstExisting(ids: cfg.paywall.exitOfferDismissIds, timeout: 2.5) {
            tap(exit, "\(context) exit offer dismiss", timeout: 1, waitHittable: 3)
        }
        if isPaywallVisible, let again = firstExisting(ids: cfg.paywall.closeIds, timeout: 1) {
            tap(again, "\(context) close X (2nd)", timeout: 1, waitHittable: 6)
        }
    }

    /// Fresh install → onboarding → paywall closed → main screen.
    func reachMain(answer: Int = 0) {
        walkOnboarding(answer: answer)
        if cfg.paywall.present && cfg.paywall.afterOnboarding && firstExisting(ids: cfg.paywall.rootIds, timeout: 8) != nil {
            closePaywall(context: "reach main")
        }
        XCTAssertTrue(waitForMain(timeout: 10), "main screen never appeared after onboarding + paywall")
    }

    // MARK: Crawl
    struct Candidate: Hashable {
        let key: String
        let id: String
        let label: String
        let type: XCUIElement.ElementType
    }

    func ids(withPrefix prefix: String, excluding: [String]) -> [String] {
        guard !prefix.isEmpty else { return [] }
        var seen: [String] = []
        for c in candidates(includeAll: true) where c.id.hasPrefix(prefix) && !excluding.contains(c.id) && !seen.contains(c.id) {
            seen.append(c.id)
        }
        return seen
    }

    /// Every tappable control on screen, from ONE accessibility snapshot (fast on iOS 26).
    func candidates(includeAll: Bool = false) -> [Candidate] {
        guard let root = try? app.snapshot() else { return [] }
        let window = app.windows.firstMatch.frame
        let tappable: Set<XCUIElement.ElementType> = [.button, .cell, .switch, .link, .toggle, .slider, .stepper,
                                                     .segmentedControl, .menuButton, .image]
        var out: [Candidate] = []
        func walk(_ s: XCUIElementSnapshot, skip: Bool) {
            let skipHere = skip || [.tabBar, .keyboard, .statusBar].contains(s.elementType)
            if !skipHere, tappable.contains(s.elementType), s.isEnabled, !s.frame.isEmpty,
               window.isEmpty || window.intersects(s.frame) {
                let id = s.identifier
                let label = s.label
                // Images only when the app gave them an id (tap targets drawn as images).
                if !(id.isEmpty && label.isEmpty) && (s.elementType != .image || !id.isEmpty) {
                    let key = id.isEmpty ? "\(s.elementType.rawValue):\(label)" : id
                    out.append(Candidate(key: key, id: id, label: label, type: s.elementType))
                }
            }
            for child in s.children { walk(child, skip: skipHere) }
        }
        walk(root, skip: false)
        if includeAll { return out }
        var unique: [Candidate] = []
        for c in out where !unique.contains(where: { $0.key == c.key }) && !isDenied(c) { unique.append(c) }
        return unique
    }

    func isDenied(_ c: Candidate) -> Bool {
        if cfg.denyIds.contains(c.id) { return true }
        if c.id.hasPrefix("paywall.") { return true } // the paywall tests own those
        let text = "\(c.id) \(c.label)"
        return text.range(of: cfg.denyLabelPattern, options: [.regularExpression, .caseInsensitive]) != nil
    }

    func resolve(_ c: Candidate) -> XCUIElement {
        if !c.id.isEmpty {
            return app.descendants(matching: c.type).matching(identifier: c.id).firstMatch
        }
        return app.descendants(matching: c.type).matching(NSPredicate(format: "label == %@", c.label)).firstMatch
    }

    /// Taps every control of the current screen (depth `crawlDepth`), asserting liveness after each
    /// tap and coming back to the screen between taps. Paywalls met on the way get their plans tapped.
    func crawl(screen: String, seconds: TimeInterval, tabIndex: Int?, depth: Int? = nil) {
        let deadline = Date().addingTimeInterval(seconds)
        let rootKeys = Set(candidates().map(\.key))
        var visited = Set<String>()
        print("STATE_TREE_SCREEN \(screen): \(rootKeys.count) controls")
        while Date() < deadline {
            guard let next = candidates().first(where: { !visited.contains($0.key) }) else { break }
            visited.insert(next.key)
            let el = resolve(next)
            guard tap(el, "\(screen) › \(next.key)", timeout: 2) else { continue }
            if isPaywallVisible {
                walkPaywallPlans(cycles: 1, context: "\(screen) › \(next.key) › paywall")
                closePaywall(context: "\(screen) › \(next.key) › paywall")
            } else if (depth ?? cfg.crawlDepth) > 1 && !onScreen(rootKeys) {
                let slice = min(25, max(0, deadline.timeIntervalSinceNow / 2))
                if slice > 3 {
                    crawl(screen: "\(screen) › \(next.key)", seconds: slice, tabIndex: nil, depth: (depth ?? cfg.crawlDepth) - 1)
                }
            }
            recover(to: rootKeys, tabIndex: tabIndex)
            visited.formUnion(candidates().map(\.key).filter { !rootKeys.contains($0) })
        }
    }

    func onScreen(_ rootKeys: Set<String>) -> Bool {
        guard !rootKeys.isEmpty else { return true }
        let now = Set(candidates().map(\.key))
        return Double(now.intersection(rootKeys).count) >= Double(rootKeys.count) * 0.6
    }

    func recover(to rootKeys: Set<String>, tabIndex: Int?) {
        for _ in 0..<3 where !onScreen(rootKeys) {
            dismissTopLayer()
        }
        if !onScreen(rootKeys) {
            print("STATE_TREE_RECOVER relaunch")
            app.terminate()
            app.launch()
            assertAlive("relaunch to recover")
            if isPaywallVisible { closePaywall(context: "relaunch") }
            if let tabIndex { selectTab(tabIndex) }
        }
    }
}

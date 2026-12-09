// GENERATED from _GambitStudio/templates/uitests — edit the template, then `state_tree.py gen`.
import XCTest

// MARK: - State Tree Kit
/// Lab XCUITest harness that walks every interactive branch of an app (onboarding → paywall →
/// main tabs → app flows) and asserts after EVERY tap that the app is still alive
/// (`XCUIApplication.state == .runningForeground`). Template: `_GambitStudio/templates/uitests/`,
/// copied into `<App>UITests/StateTree/` by `scripts/verify/state_tree.py gen` — do not edit the
/// copy, edit the template and regenerate. Config: `<app>/qa/state_tree.json` → `StateTreeConfig.swift`.
///
/// Why (LEARNINGS #147, Jaci build 4, 04/12/2026): the paywall crashed when a plan card was tapped,
/// and the build passed compile + layout screenshots + archive + upload because nothing TAPPED it.
@MainActor
class StateTreeCase: XCTestCase {
    // MARK: - Properties
    var app: XCUIApplication!
    let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    var cfg: StateTreeConfig { StateTreeConfig.current }
    private(set) var taps = 0

    // MARK: - Lifecycle
    override nonisolated func setUpWithError() throws {
        continueAfterFailure = false
    }

    /// First line of every test (the class is @MainActor; XCTest's setUp is not).
    func launchApp() {
        app = XCUIApplication()
        app.launchArguments = cfg.launchArguments
        app.launchEnvironment = cfg.launchEnvironment
        app.launch()
        assertAlive("launch")
    }

    // MARK: - Liveness
    /// The crash oracle. A crashed app reports `.notRunning`; an external link (Safari) or a system
    /// sheet may push it to the background, which is fine once it comes back to the foreground.
    func assertAlive(_ step: String, file: StaticString = #filePath, line: UInt = #line) {
        if app.state == .runningForeground { return }
        // Give a transition a moment before judging.
        let deadline = Date().addingTimeInterval(2)
        while app.state != .runningForeground && Date() < deadline {
            if app.state == .notRunning || app.state == .unknown { break }
            RunLoop.current.run(until: Date().addingTimeInterval(0.2))
        }
        if app.state == .runningBackground || app.state == .runningBackgroundSuspended {
            app.activate()
            _ = app.wait(for: .runningForeground, timeout: 5)
        }
        let state = app.state
        if state != .runningForeground {
            print("STATE_TREE_DIED after: \(step) state=\(state.rawValue)")
        }
        XCTAssertEqual(state, .runningForeground,
                       "APP NOT RUNNING after «\(step)» (state \(state.rawValue)) — crash/termination",
                       file: file, line: line)
    }

    func pause(_ seconds: TimeInterval) {
        RunLoop.current.run(until: Date().addingTimeInterval(seconds))
    }

    // MARK: - Queries
    func element(id: String) -> XCUIElement {
        app.descendants(matching: .any).matching(identifier: id).firstMatch
    }

    func firstExisting(ids: [String], timeout: TimeInterval = 0) -> XCUIElement? {
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            for id in ids {
                let el = element(id: id)
                if el.exists { return el }
            }
            if timeout > 0 { pause(0.3) }
        } while Date() < deadline
        return nil
    }

    func anyExists(ids: [String], timeout: TimeInterval = 0) -> Bool {
        firstExisting(ids: ids, timeout: timeout) != nil
    }

    // MARK: - Vanish-safe reads
    /// `isHittable`, `frame`, `identifier` and `tap()` re-resolve the query and record a HARD failure
    /// when the element is gone. UI that moves on by itself (a 3-s arm countdown and its Cancel, a
    /// page mid-transition, a toast) vanishes between `exists` and the read: WTMP test_04/204/205
    /// failed on 04/12/2026 on a Cancel the countdown had removed, with the app alive and right.
    /// `snapshot()` throws instead, so these treat "gone" as "not there" and the walk goes on.
    func liveSnapshot(_ el: XCUIElement) -> XCUIElementSnapshot? {
        try? el.snapshot()
    }

    func isHittableNow(_ el: XCUIElement) -> Bool {
        liveSnapshot(el) != nil && el.isHittable
    }

    // MARK: - Tapping
    /// Taps and asserts the app survived. Returns false when the element never showed up.
    @discardableResult
    func tap(_ el: XCUIElement, _ step: String, timeout: TimeInterval = 5, scroll: Bool = false,
             waitHittable: TimeInterval = 0, appAlerts: Bool = true,
             file: StaticString = #filePath, line: UInt = #line) -> Bool {
        if !el.waitForExistence(timeout: timeout) {
            // Lazy Form/List rows below the fold do not exist until scrolled to: scripted steps
            // (flows answer their own alerts) and scroll steps look further down before giving up.
            guard scroll || !appAlerts else { return false }
            for _ in 0..<6 where !el.exists {
                app.swipeUp(velocity: .slow)
                pause(0.4)
            }
            guard el.exists else { return false }
        }
        if waitHittable > 0 {
            let deadline = Date().addingTimeInterval(waitHittable)
            while !isHittableNow(el) && Date() < deadline { pause(0.3) }
        }
        // Off-screen (below the fold of a sheet or list): scroll to it even when the step did not ask.
        let window = app.windows.firstMatch.frame
        guard let found = liveSnapshot(el) else { return false }
        if !isHittableNow(el) && (scroll || !window.intersects(found.frame)) {
            for _ in 0..<6 where !isHittableNow(el) {
                app.swipeUp(velocity: .slow)
                pause(0.4)
            }
        }
        // The point comes from ONE fresh snapshot and the tap goes to the app at that point:
        // `el.tap()` resolves the element again after waiting for idle and fails hard if it is gone.
        guard let frame = liveSnapshot(el)?.frame else { return false }
        let visible = window.isEmpty ? frame : frame.intersection(window)
        guard !visible.isEmpty else { return false }
        app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: visible.midX, dy: visible.midY)).tap()
        taps += 1
        print("STATE_TREE_TAP \(taps) \(step)")
        pause(0.8)
        // Scripted flows answer their own in-app alerts (e.g. "Leave game?"); system alerts always.
        handleSystemAlerts(includeApp: appAlerts)
        assertAlive(step, file: file, line: line)
        return true
    }

    @discardableResult
    func tap(id: String, _ step: String? = nil, timeout: TimeInterval = 5, scroll: Bool = false,
             waitHittable: TimeInterval = 0, appAlerts: Bool = true,
             file: StaticString = #filePath, line: UInt = #line) -> Bool {
        tap(element(id: id), step ?? id, timeout: timeout, scroll: scroll, waitHittable: waitHittable,
            appAlerts: appAlerts, file: file, line: line)
    }

    @discardableResult
    func tap(label: String, _ step: String? = nil, timeout: TimeInterval = 5, appAlerts: Bool = true) -> Bool {
        let el = app.descendants(matching: .any).matching(NSPredicate(format: "label ==[c] %@", label)).firstMatch
        return tap(el, step ?? "label:\(label)", timeout: timeout, appAlerts: appAlerts)
    }

    // MARK: - System UI
    /// Springboard alerts (permissions, "Open in app?") and in-app alerts. `allow` picks the
    /// positive answer; the default walks the "deny / cancel" branch.
    func handleSystemAlerts(allow: Bool = false, includeApp: Bool = true) {
        for _ in 0..<3 {
            let sbAlert = springboard.alerts.firstMatch
            let appAlert = app.alerts.firstMatch
            let alert = sbAlert.exists ? sbAlert : (includeApp && appAlert.exists ? appAlert : nil)
            guard let alert else { return }
            // The simulator's springboard may run in pt-BR / es: deny must never fall through to "Permitir".
            let labels = allow
                ? ["Allow", "Allow While Using App", "Allow Full Access", "Open", "OK", "Continue",
                   "Permitir", "Permitir Durante o Uso do App", "Permitir Acesso Total", "Abrir", "Continuar"]
                : ["Don’t Allow", "Don't Allow", "Not Now", "Cancel", "OK", "Close",
                   "Não Permitir", "Agora Não", "Cancelar", "Fechar", "No permitir", "Ahora no"]
            var tapped = false
            for label in labels where alert.buttons[label].exists {
                alert.buttons[label].tap()
                tapped = true
                break
            }
            if !tapped {
                let count = alert.buttons.count
                guard count > 0 else { return }
                // iOS permission alerts put the denying button first and the allowing one last.
                alert.buttons.element(boundBy: allow ? count - 1 : 0).tap()
            }
            print("STATE_TREE_ALERT handled (allow=\(allow))")
            pause(0.6)
        }
    }

    /// The StoreKit confirmation sheet of the test environment: cancel it wherever it is drawn.
    /// Never taps the paywall's own close X (its label is "Close" too): on a pt-BR simulator the sheet
    /// is drawn as an alert that `handleSystemAlerts` already cancelled, and the X was then taken for
    /// the sheet's button (Jaci, PaywallKit d6f6b51 gate, 04/12/2026).
    func cancelStoreKitSheet() {
        let cancelLabels = ["Cancel", "Cancelar", "Close", "Fechar"]
        let paywallOwn = Set(cfg.paywall.closeIds + cfg.paywall.exitOfferDismissIds + cfg.extraCloseIds)
        let deadline = Date().addingTimeInterval(8)
        while Date() < deadline {
            for root in [springboard, app!] {
                for label in cancelLabels {
                    let b = root.buttons[label].firstMatch
                    if let s = liveSnapshot(b), !paywallOwn.contains(s.identifier), isHittableNow(b) {
                        b.tap()
                        print("STATE_TREE_STOREKIT_SHEET cancelled")
                        pause(1.0)
                        return
                    }
                }
            }
            pause(0.5)
        }
        // No sheet seen: already cancelled as an alert (pt-BR), or no products / already premium.
        // Pull down only when the paywall is not on top, or the swipe would close the paywall itself.
        guard !isPaywallVisible else {
            print("STATE_TREE_STOREKIT_SHEET none (paywall on top)")
            return
        }
        app.swipeDown(velocity: .fast)
        pause(0.8)
    }

    // MARK: - Steps (app flows from state_tree.json)
    enum Step: Sendable {
        case tapId(String, scroll: Bool = false)
        case tapIdIfExists(String)
        case tapLabel(String)
        case tab(Int)
        case swipeUp, swipeDown, swipeLeft, swipeRight
        case waitId(String, TimeInterval)
        case assertId(String)
        case typeText(id: String, text: String)
        case openURL(String)
        case relaunch
        case back
        case dismiss
        case crawl(seconds: TimeInterval)
        case paywall
        case pause(TimeInterval)
    }

    func run(_ steps: [Step], flow: String, file: StaticString = #filePath, line: UInt = #line) {
        for (i, step) in steps.enumerated() {
            let label = "\(flow)#\(i + 1)"
            switch step {
            case let .tapId(id, scroll):
                XCTAssertTrue(tap(id: id, "\(label) tap \(id)", timeout: 8, scroll: scroll, waitHittable: 3, appAlerts: false),
                              "\(label): \(id) not found", file: file, line: line)
            case let .tapIdIfExists(id):
                tap(id: id, "\(label) tap? \(id)", timeout: 2, appAlerts: false)
            case let .tapLabel(text):
                XCTAssertTrue(tap(label: text, "\(label) tap '\(text)'", timeout: 8, appAlerts: false),
                              "\(label): '\(text)' not found", file: file, line: line)
            case let .tab(index):
                selectTab(index)
            case .swipeUp: app.swipeUp(velocity: .slow); pause(0.5); assertAlive("\(label) swipeUp")
            case .swipeDown: app.swipeDown(velocity: .slow); pause(0.5); assertAlive("\(label) swipeDown")
            case .swipeLeft: app.swipeLeft(); pause(0.5); assertAlive("\(label) swipeLeft")
            case .swipeRight: app.swipeRight(); pause(0.5); assertAlive("\(label) swipeRight")
            case let .waitId(id, timeout):
                XCTAssertTrue(element(id: id).waitForExistence(timeout: timeout), "\(label): \(id) never appeared",
                              file: file, line: line)
            case let .assertId(id):
                XCTAssertTrue(element(id: id).waitForExistence(timeout: 5), "\(label): \(id) missing",
                              file: file, line: line)
            case let .typeText(id, text):
                let field = element(id: id)
                XCTAssertTrue(tap(field, "\(label) focus \(id)", timeout: 8), "\(label): \(id) not found",
                              file: file, line: line)
                field.typeText(text)
                assertAlive("\(label) type into \(id)")
            case let .openURL(url):
                openDeepLink(url, step: label)
            case .relaunch:
                app.terminate()
                app.launch()
                assertAlive("\(label) relaunch")
            case .back:
                goBack()
            case .dismiss:
                dismissTopLayer()
            case let .crawl(seconds):
                crawl(screen: label, seconds: seconds, tabIndex: nil)
            case .paywall:
                walkPaywallPlans(cycles: 1, context: "\(label) paywall")
                closePaywall(context: "\(label) paywall")
            case let .pause(seconds):
                pause(seconds)
            }
        }
    }

    // MARK: - Navigation
    func selectTab(_ index: Int) {
        if !cfg.tabIds.isEmpty {
            guard index < cfg.tabIds.count else { return }
            tap(id: cfg.tabIds[index], "tab \(index) \(cfg.tabIds[index])", timeout: 5)
            return
        }
        let buttons = app.tabBars.firstMatch.buttons
        guard buttons.count > index else { return }
        tap(buttons.element(boundBy: index), "tab \(index)", timeout: 3)
    }

    var tabCount: Int {
        cfg.tabIds.isEmpty ? app.tabBars.firstMatch.buttons.count : cfg.tabIds.count
    }

    func goBack() {
        let navBack = app.navigationBars.buttons.element(boundBy: 0)
        if isHittableNow(navBack) {
            tap(navBack, "nav back", timeout: 1)
        } else {
            app.swipeRight()
            pause(0.5)
            assertAlive("edge back")
        }
    }

    /// Closes whatever sits on top (alert, paywall, sheet, cover, pushed screen). Bounded.
    func dismissTopLayer() {
        handleSystemAlerts()
        if app.state != .runningForeground { app.activate(); pause(1) }
        let closeIds = cfg.paywall.closeIds + cfg.paywall.exitOfferDismissIds + cfg.extraCloseIds
        if let close = firstExisting(ids: closeIds) {
            tap(close, "dismiss \(liveSnapshot(close)?.identifier ?? "close")", timeout: 1, waitHittable: 8)
            if let exit = firstExisting(ids: cfg.paywall.exitOfferDismissIds, timeout: 1.5) {
                tap(exit, "dismiss exit offer", timeout: 1)
            }
            return
        }
        let generic = app.buttons.matching(NSPredicate(
            format: "identifier ENDSWITH '.close' OR identifier ENDSWITH '.cancel' OR identifier ENDSWITH '.done' "
                + "OR identifier ENDSWITH '.dismiss' OR label IN {'Close','Cancel','Done','Fechar','Cancelar','OK','Concluído'}"))
            .firstMatch
        if let s = liveSnapshot(generic), isHittableNow(generic) {
            tap(generic, "dismiss \(s.identifier.isEmpty ? s.label : s.identifier)", timeout: 1)
            return
        }
        let navBack = app.navigationBars.buttons.element(boundBy: 0)
        if isHittableNow(navBack) {
            tap(navBack, "dismiss via nav back", timeout: 1)
            return
        }
        app.swipeDown(velocity: .fast)
        pause(0.6)
        assertAlive("dismiss via swipe down")
    }

    func openDeepLink(_ url: String, step: String) {
        guard let u = URL(string: url) else { return XCTFail("bad deep link \(url)") }
        XCUIDevice.shared.system.open(u)
        pause(1.5)
        handleSystemAlerts(allow: true)
        _ = app.wait(for: .runningForeground, timeout: 8)
        taps += 1
        print("STATE_TREE_TAP \(taps) \(step) open \(url)")
        assertAlive("\(step) deep link \(url)")
    }
}

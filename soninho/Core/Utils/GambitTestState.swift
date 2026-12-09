//
//  GambitTestState.swift
//  soninho
//  MIRROR of GambitCoreKit/Sources/GambitCoreKit/Testing/GambitTestState.swift
//  (branch feature/test-state-launch-args). Sunrise does not link GambitCoreKit yet:
//  delete this file and `import GambitCoreKit` once it does. Keep it byte-identical below.
//
//  Launch-argument contract for scripted simulator captures
//  (`_GambitStudio/tools/sim-capture/capture_states.py`): the app opens
//  straight in a named state, with animations off, so a set of states is
//  captured with `simctl launch` + `simctl io screenshot` and ZERO taps.
//
//      xcrun simctl launch --terminate-running-process <udid> <bundle> \
//          -gambitState paywall        # the app maps the name to a screen/state
//          -gambitFast NO              # optional: keep animations (default YES with a state)
//          -gambitSpeed 100            # optional: window layer speed in fast mode (default 100)
//
//  The values live in the volatile argument domain (`UserDefaults.standard`),
//  the same mechanism as `-hasCompletedOnboarding YES`: nothing is persisted
//  and a normal launch carries none of it.
//
//  Gate: nothing happens until the app calls `bootstrap()`, and the app calls
//  it ONLY inside its own `#if DEBUG` — a Release/App Store build never reads
//  the arguments, whatever it was launched with.
//
//      init() {
//          #if DEBUG
//          GambitTestState.bootstrap()
//          #endif
//          ...
//      }
//      WindowGroup { RootView().gambitTestMode() }
//
//  Visual fidelity: fast mode only changes TIMING (UIKit animations off, window
//  layer speed up, SwiftUI transactions without animation). It never touches
//  materials, Reduce Transparency or contrast — Liquid Glass renders as in a
//  normal launch.
//

#if canImport(UIKit)
import SwiftUI
import UIKit

// MARK: - Configuration
/// Parsed launch arguments. Pure value, unit-tested without a simulator.
public struct GambitTestConfiguration: Equatable, Sendable {
    /// The requested state name (`-gambitState`), trimmed; nil when absent or empty.
    public let state: String?
    /// Animations off. Defaults to true when a state is requested.
    public let fast: Bool
    /// `CALayer.speed` of every window in fast mode.
    public let layerSpeed: Float

    public static let stateKey = "gambitState"
    public static let fastKey = "gambitFast"
    public static let speedKey = "gambitSpeed"
    public static let defaultLayerSpeed: Float = 100

    public static let inactive = GambitTestConfiguration(state: nil, fast: false, layerSpeed: 1)

    public init(state: String?, fast: Bool, layerSpeed: Float) {
        self.state = state
        self.fast = fast
        self.layerSpeed = layerSpeed
    }

    /// Builds the configuration from a key → raw string lookup (the argument domain in
    /// production, a dictionary in tests). `-gambitFast YES` alone (no state) also works,
    /// for tap-driven tests that only want speed.
    public static func parse(_ lookup: (String) -> String?) -> GambitTestConfiguration {
        let rawState = lookup(stateKey)?.trimmingCharacters(in: .whitespacesAndNewlines)
        let state = (rawState?.isEmpty ?? true) ? nil : rawState
        let fastRaw = lookup(fastKey)
        let fast = fastRaw.map(Self.isTrue) ?? (state != nil)
        var speed = defaultLayerSpeed
        if let raw = lookup(speedKey), let value = Float(raw), value >= 1 {
            speed = min(value, 1000)
        }
        return GambitTestConfiguration(state: state, fast: fast, layerSpeed: fast ? speed : 1)
    }

    private static func isTrue(_ raw: String) -> Bool {
        ["1", "yes", "true", "y"].contains(raw.lowercased())
    }
}

// MARK: - Test State
@MainActor
public enum GambitTestState {
    // MARK: - State
    /// Stays `.inactive` until `bootstrap()` runs (DEBUG builds of the app only).
    public private(set) static var configuration: GambitTestConfiguration = .inactive
    private static var windowObserver: NSObjectProtocol?
    private static var didSignalReady = false

    /// Line written to stderr once the root view is on screen. capture_states.py launches with
    /// `simctl launch --stderr=<file>` and shoots right after it — on the Intel Mac the first frame
    /// lands 1.5-4 s after `simctl launch` returns, so a fixed wait caught the launch screen.
    public static let readyMarker = "[GambitTestState] ready"

    /// The requested state name, or nil.
    public static var current: String? { configuration.state }
    /// True when animations are off (fast mode).
    public static var isFast: Bool { configuration.fast }

    // MARK: - Bootstrap
    /// Reads the launch arguments and applies fast mode. Call once, early (App.init),
    /// inside the app's own `#if DEBUG`.
    public static func bootstrap(defaults: UserDefaults = .standard) {
        configuration = GambitTestConfiguration.parse { defaults.string(forKey: $0) }
        guard configuration.state != nil || configuration.fast else { return }
        print("[GambitTestState] state=\(configuration.state ?? "-") fast=\(configuration.fast) speed=\(configuration.layerSpeed)")
        guard configuration.fast else { return }
        UIView.setAnimationsEnabled(false)
        applySpeedToVisibleWindows()
        // Windows do not exist yet in App.init: catch every window as it appears.
        windowObserver = NotificationCenter.default.addObserver(
            forName: UIWindow.didBecomeVisibleNotification, object: nil, queue: .main
        ) { note in
            let window = note.object as? UIWindow
            MainActor.assumeIsolated {
                window?.layer.speed = configuration.layerSpeed
            }
        }
    }

    // MARK: - Queries
    /// True when the requested state is exactly `name`.
    public static func `is`(_ name: String) -> Bool {
        current == name
    }

    /// The suffix after `prefix.` when the state belongs to that family:
    /// `-gambitState onboarding.2` → `parameter(of: "onboarding") == "2"`.
    public static func parameter(of prefix: String) -> String? {
        guard let state = current, state.hasPrefix(prefix + ".") else { return nil }
        let value = String(state.dropFirst(prefix.count + 1))
        return value.isEmpty ? nil : value
    }

    /// Zero-based index for 1-based numbered states: `onboarding.2` → 1.
    public static func index(of prefix: String) -> Int? {
        guard let raw = parameter(of: prefix), let number = Int(raw), number >= 1 else { return nil }
        return number - 1
    }

    /// Called by `gambitTestMode()` on the root's first appearance (next runloop turn, so the
    /// frame is committed). Writes `readyMarker` to stderr (unbuffered) once per launch.
    public static func signalReady() {
        guard configuration.state != nil, !didSignalReady else { return }
        didSignalReady = true
        FileHandle.standardError.write(Data("\(readyMarker) state=\(configuration.state ?? "-")\n".utf8))
    }

    // MARK: - Helpers
    /// Unit tests only: sets the configuration without touching UIKit.
    static func setConfigurationForTesting(_ newValue: GambitTestConfiguration) {
        configuration = newValue
    }

    private static func applySpeedToVisibleWindows() {
        for scene in UIApplication.shared.connectedScenes {
            guard let windowScene = scene as? UIWindowScene else { continue }
            for window in windowScene.windows {
                window.layer.speed = configuration.layerSpeed
            }
        }
    }
}

// MARK: - SwiftUI
private struct GambitTestModeModifier: ViewModifier {
    let fast: Bool
    let signalsReady: Bool

    func body(content: Content) -> some View {
        Group {
            if fast {
                content.transaction { transaction in
                    transaction.disablesAnimations = true
                    transaction.animation = nil
                }
            } else {
                content
            }
        }
        .onAppear {
            guard signalsReady else { return }
            DispatchQueue.main.async { GambitTestState.signalReady() }
        }
    }
}

public extension View {
    /// Root modifier: in fast mode every SwiftUI transaction below runs without animation.
    /// A no-op unless `GambitTestState.bootstrap()` ran with a state or `-gambitFast YES`.
    @MainActor
    func gambitTestMode() -> some View {
        modifier(GambitTestModeModifier(fast: GambitTestState.isFast,
                                        signalsReady: GambitTestState.current != nil))
    }
}
#endif

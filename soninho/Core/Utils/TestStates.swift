//
//  TestStates.swift
//  soninho
//
//  Sunrise's map of the `-gambitState <name>` launch argument (GambitTestState)
//  to a screen, so `tools/sim-capture/capture_states.py` captures every state
//  with zero taps. Inactive (all nil/false) unless the DEBUG build bootstrapped
//  GambitTestState — a Release build never reaches any of this.
//
//  States (catalog also in qa/capture_states.json):
//    onboarding.1 | onboarding.2 | onboarding.3   onboarding page N
//    paywall                                      paywall, offer mode (the one after onboarding)
//    paywall.owned                                paywall, subscriber mode (from Settings)
//    tab.alarm | tab.sleep | tab.settings         main tab, onboarding skipped
//    tab.stats                                    Stats tab with seeded nights (DEBUG-SEED)
//    premium                                      Alarm tab with the premium marker
//

import Foundation

// MARK: - Test States
@MainActor
enum TestStates {

    // MARK: - Onboarding
    /// Forces the onboarding-complete flag for this launch only (never persisted).
    static var onboardingCompleteOverride: Bool? {
        guard GambitTestState.current != nil else { return nil }
        return GambitTestState.parameter(of: "onboarding") == nil
    }

    /// Zero-based onboarding page for `onboarding.N`.
    static var onboardingPageIndex: Int? {
        GambitTestState.index(of: "onboarding")
    }

    // MARK: - Paywall
    /// Paywall shown as the root, in the requested mode.
    static var rootPaywallMode: PaywallView.Mode? {
        switch GambitTestState.current {
        case "paywall": return .offer
        case "paywall.owned": return .owned
        default: return nil
        }
    }

    // MARK: - Tabs
    static var initialTab: TabItem? {
        if GambitTestState.is("premium") { return .alarm }
        switch GambitTestState.parameter(of: "tab") {
        case "alarm": return .alarm
        case "sleep": return .tracker
        case "stats": return .statistics
        case "settings": return .settings
        default: return nil
        }
    }

    // MARK: - Data
    static var forcesPremiumUI: Bool {
        GambitTestState.is("premium") || GambitTestState.is("paywall.owned")
    }

    static var seedsNights: Bool {
        GambitTestState.is("tab.stats")
    }
}

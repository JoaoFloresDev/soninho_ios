//
//  PaywallContent.swift
//  soninho
//
//  Benefit rows of the Sunrise Premium paywall.
//

import SwiftUI

// MARK: - Paywall Content
enum PaywallContent {
    // MARK: - Types
    struct Benefit: Identifiable {
        let id: String
        let title: String
        let detail: String
    }

    // MARK: - Computed Properties
    /// Only what Sunrise Premium really unlocks: the shake, typing and memory
    /// missions (`WakeMission.isPremium`). Sleep insights and the smart wake window
    /// are free for everyone, so they are not sold here.
    static var benefits: [Benefit] {
        [
            Benefit(id: "shake",
                    title: WakeMission.shake.displayName,
                    detail: String(localized: "wake_shake_subtitle")),
            Benefit(id: "typing",
                    title: WakeMission.typing.displayName,
                    detail: String(localized: "wake_typing_title")),
            Benefit(id: "memory",
                    title: WakeMission.memory.displayName,
                    detail: String(localized: "paywall.benefit.memory.detail"))
        ]
    }
}

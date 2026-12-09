//
//  PaywallMode+CurrentUser.swift
//  soninho
//
//  Which face of the paywall a person sees when it opens: the offer, or the
//  "você é Premium" state for someone who already subscribes. The paywall is
//  always shown after the onboarding; only its state follows the entitlement.
//

import Foundation
import PaywallKit

// MARK: - Paywall Mode for the Current User
extension PaywallView.Mode {
    @MainActor
    static var forCurrentUser: PaywallView.Mode {
        StoreKitManager.shared.isPremium ? .owned : .offer
    }
}

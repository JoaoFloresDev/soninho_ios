//
//  SleepTrackingMoreMenu.swift
//  soninho
//
//  The "⋯" of the tracking screen. Discarding the night is rare and
//  destructive: one tap away, never a third action next to "Acordar" and
//  the sunrise light pill.
//

import SwiftUI

// MARK: - Sleep Tracking More Menu
struct SleepTrackingMoreMenu: View {
    // MARK: - Properties
    let onCancelSession: () -> Void

    // MARK: - View Body
    var body: some View {
        Menu {
            Button(role: .destructive, action: onCancelSession) {
                Label(String(localized: "tracker_cancel_session"), systemImage: "xmark.circle")
            }
        } label: {
            Image(systemName: "ellipsis")
                .font(.system(size: 17, weight: .semibold))
                .foregroundStyle(AppColors.textSecondary)
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .accessibilityIdentifier("sleep.tracking.more")
        .accessibilityLabel(String(localized: "tracker_more_options"))
    }
}

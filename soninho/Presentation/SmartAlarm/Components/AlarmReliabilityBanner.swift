//
//  AlarmReliabilityBanner.swift
//  soninho
//
//  Says, on the Alarms tab, when the alarm could be silenced — Alarms or
//  notifications refused, or an iOS version without AlarmKit — and how to
//  fix it. An alarm that fails quietly is the worst thing this app can do.
//

import SwiftUI
import UIKit

// MARK: - Alarm Reliability Banner
struct AlarmReliabilityBanner: View {
    // MARK: - Properties
    let reliability: AlarmReliability

    // MARK: - Computed Properties
    private var title: String {
        switch reliability {
        case .alarmKitDenied: return String(localized: "reliability_alarmkit_denied_title")
        case .notificationsOff: return String(localized: "reliability_notifications_off_title")
        case .keepInBackground: return String(localized: "reliability_keep_background_title")
        case .systemAlarm: return ""
        }
    }

    private var message: String {
        switch reliability {
        case .alarmKitDenied: return String(localized: "reliability_alarmkit_denied_body")
        case .notificationsOff: return String(localized: "reliability_notifications_off_body")
        case .keepInBackground: return String(localized: "reliability_keep_background_body")
        case .systemAlarm: return ""
        }
    }

    /// Permission problems are warnings; the iOS-version note is information.
    private var tint: Color {
        reliability.opensSettings ? AppColors.warning : AppColors.primary
    }

    // MARK: - View Body
    var body: some View {
        if reliability.needsAttention {
            VStack(alignment: .leading, spacing: AppSpacing.sm) {
                HStack(alignment: .top, spacing: AppSpacing.sm) {
                    Image(systemName: reliability.opensSettings ? "bell.slash.fill" : "iphone.gen3")
                        .font(.system(size: 18, weight: .semibold))
                        .foregroundStyle(tint)
                        .frame(width: 24)

                    VStack(alignment: .leading, spacing: AppSpacing.xxs) {
                        Text(title)
                            .font(AppFonts.headline())
                            .foregroundStyle(AppColors.textPrimary)
                            .fixedSize(horizontal: false, vertical: true)
                        Text(message)
                            .font(AppFonts.caption())
                            .foregroundStyle(AppColors.textSecondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }

                if reliability.opensSettings {
                    settingsButton
                }
            }
            .padding(AppSpacing.cardPadding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .glassSurface(cornerRadius: AppSpacing.cardCornerRadius, tint: tint.opacity(0.18))
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("alarm.reliability")
        }
    }

    // MARK: - Subviews
    private var settingsButton: some View {
        Button {
            guard let url = URL(string: UIApplication.openSettingsURLString) else { return }
            Analytics.featureUsed("reliability_open_settings", source: "alarm_tab")
            UIApplication.shared.open(url)
        } label: {
            Text(String(localized: "reliability_open_settings"))
                .font(AppFonts.headline())
                .foregroundStyle(tint)
                .frame(maxWidth: .infinity, minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .background(
            RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous)
                .stroke(tint.opacity(0.5), lineWidth: 1)
        )
        .accessibilityIdentifier("alarm.reliability.settings")
    }
}

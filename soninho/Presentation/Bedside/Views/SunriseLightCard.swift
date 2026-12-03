//
//  SunriseLightCard.swift
//  soninho
//
//  Alarms-tab entry to the bedside sunrise light: when tonight's alarm has the
//  light on, says when it starts and opens the bedside screen; when it is off,
//  says where to turn it on.
//

import SwiftUI

// MARK: - Sunrise Light Card
struct SunriseLightCard: View {
    // MARK: - Properties
    let alarms: [AlarmModel]
    let onStart: () -> Void

    // MARK: - Computed Properties
    private var plan: BedsideSunrisePlan? {
        BedsideSunrisePlan.next(from: alarms)
    }

    private var hasUpcomingAlarm: Bool {
        BedsideSunrisePlan.nextEnabledAlarm(from: alarms) != nil
    }

    // MARK: - View Body
    var body: some View {
        if hasUpcomingAlarm {
            VStack(alignment: .leading, spacing: AppSpacing.sm) {
                header

                if let plan {
                    Text(String(localized: "sunrise_light_card_schedule \(plan.rampStart.timeString) \(plan.alarmDate.timeString)"))
                        .font(AppFonts.subheadline())
                        .foregroundStyle(AppColors.textPrimary)
                        .fixedSize(horizontal: false, vertical: true)

                    Text(String(localized: "sunrise_light_edit_hint"))
                        .font(AppFonts.caption())
                        .foregroundStyle(AppColors.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)

                    startButton
                } else {
                    Text(String(localized: "sunrise_light_no_alarm"))
                        .font(AppFonts.caption())
                        .foregroundStyle(AppColors.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .padding(AppSpacing.cardPadding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .glassSurface(cornerRadius: AppSpacing.cardCornerRadius)
        }
    }

    // MARK: - Subviews
    private var header: some View {
        HStack(spacing: AppSpacing.xs) {
            Image(systemName: "sunrise.fill")
                .font(.system(size: 18))
                .foregroundStyle(AppColors.accent)
            Text(String(localized: "sunrise_light_title"))
                .font(AppFonts.headline())
                .foregroundStyle(AppColors.textPrimary)
                .accessibilityAddTraits(.isHeader)
        }
    }

    private var startButton: some View {
        Button(action: onStart) {
            HStack(spacing: AppSpacing.xs) {
                Image(systemName: "lightbulb.max.fill")
                    .font(.system(size: 15, weight: .semibold))
                Text(String(localized: "sunrise_light_start"))
                    .font(AppFonts.headline())
                    .multilineTextAlignment(.center)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, minHeight: 48)
            .background(AppColors.primaryButtonGradient)
            .clipShape(RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(ScaleButtonStyle())
        .accessibilityIdentifier("alarm.sunriseLight.start")
        .accessibilityLabel(String(localized: "sunrise_light_start"))
    }
}

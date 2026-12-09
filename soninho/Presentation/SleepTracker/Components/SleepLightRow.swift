//
//  SleepLightRow.swift
//  soninho
//
//  The sunrise light, set where the night starts: one row right above
//  "Começar" with tonight's light minutes in a menu (or a way to create an
//  alarm when there is none), and the pill on the tracking screen that brings
//  the light back after it was closed mid-night.
//

import SwiftUI

// MARK: - Sleep Light Row
struct SleepLightRow: View {
    // MARK: - Properties
    @ObservedObject var viewModel: SleepLightViewModel

    // MARK: - View Body
    var body: some View {
        HStack(spacing: AppSpacing.sm) {
            Image(systemName: "sunrise.fill")
                .font(.system(size: 18))
                .foregroundStyle(AppColors.accent)
                .frame(width: 24)
                .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 2) {
                Text(String(localized: "sunrise_light_title"))
                    .font(AppFonts.subheadline())
                    .fontWeight(.semibold)
                    .foregroundStyle(AppColors.textPrimary)

                Text(subtitle)
                    .font(AppFonts.caption())
                    .foregroundStyle(AppColors.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }

            Spacer(minLength: AppSpacing.xs)

            trailingControl
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassSurface(cornerRadius: 14)
        .onAppear { viewModel.refresh() }
    }

    // MARK: - Computed Properties
    private var subtitle: String {
        switch viewModel.state {
        case .on(_, let rampStart, let alarmDate):
            let schedule = String(localized: "sleep_light_schedule \(rampStart.timeString) \(alarmDate.timeString)")
            return Self.keepHalvesTogether(schedule)
        case .off(let alarmDate):
            return String(localized: "bedside_alarm_at \(alarmDate.timeString)")
        case .noAlarm:
            return String(localized: "sleep_light_no_alarm")
        }
    }

    /// "Começa às 07:41 · alarme às 08:01" may only wrap at the "·": a time
    /// alone on the second line ("08:01") read as a separate value.
    private static func keepHalvesTogether(_ text: String) -> String {
        text.components(separatedBy: " · ")
            .map { $0.replacingOccurrences(of: " ", with: "\u{00A0}") }
            .joined(separator: " · ")
    }

    private var valueText: String {
        let minutes = viewModel.selectedMinutes
        return minutes > 0
            ? String(localized: "wake_gradual_minutes \(minutes)")
            : String(localized: "sunrise_light_off")
    }

    // MARK: - Subviews
    @ViewBuilder
    private var trailingControl: some View {
        if viewModel.state == .noAlarm {
            Button {
                viewModel.requestCreateAlarm()
            } label: {
                capsuleLabel(String(localized: "sleep_light_create_alarm"), showsChevron: false)
            }
            .buttonStyle(ScaleButtonStyle())
            .accessibilityIdentifier("sleep.light.createAlarm")
        } else {
            Menu {
                ForEach(SleepLightViewModel.durationOptions, id: \.self) { minutes in
                    menuItem(String(localized: "wake_gradual_minutes \(minutes)"), minutes: minutes)
                }
                Divider()
                menuItem(String(localized: "sunrise_light_off"), minutes: 0)
            } label: {
                capsuleLabel(valueText, showsChevron: true)
            }
            .accessibilityIdentifier("sleep.light.menu")
            .accessibilityLabel(String(localized: "sleep_light_menu_a11y \(valueText)"))
        }
    }

    private func menuItem(_ title: String, minutes: Int) -> some View {
        Button {
            viewModel.setMinutes(minutes)
        } label: {
            if viewModel.selectedMinutes == minutes {
                Label(title, systemImage: "checkmark")
            } else {
                Text(title)
            }
        }
    }

    private func capsuleLabel(_ title: String, showsChevron: Bool) -> some View {
        HStack(spacing: 4) {
            Text(title)
                .font(AppFonts.subheadline())
                .fontWeight(.semibold)
                .lineLimit(1)
                .fixedSize()
            if showsChevron {
                Image(systemName: "chevron.down")
                    .font(.system(size: 11, weight: .bold))
            }
        }
        .foregroundStyle(AppColors.accent)
        .padding(.horizontal, 14)
        .frame(minHeight: 44)
        .glassCapsule(tint: AppColors.accent.opacity(0.18))
        .contentShape(Capsule())
    }
}

// MARK: - Sleep Light Resume Pill
/// On the tracking screen: tonight's alarm has the light on but the light is
/// not on screen (closed mid-night, app relaunched, night started by itself).
struct SleepLightResumePill: View {
    // MARK: - Properties
    @ObservedObject private var bedside = BedsideSunriseViewModel.shared

    // MARK: - View Body
    var body: some View {
        if !bedside.isActive, bedside.upcomingPlan() != nil {
            Button {
                _ = bedside.start(source: "sleep_tracking")
            } label: {
                HStack(spacing: 6) {
                    Image(systemName: "sunrise.fill")
                        .font(.system(size: 14, weight: .semibold))
                    Text(String(localized: "sunrise_light_start"))
                        .font(AppFonts.subheadline())
                        .fontWeight(.semibold)
                }
                .foregroundStyle(AppColors.accent)
                .padding(.horizontal, 18)
                .frame(minHeight: 44)
                .glassCapsule(tint: AppColors.accent.opacity(0.18))
                .contentShape(Capsule())
            }
            .buttonStyle(ScaleButtonStyle())
            .accessibilityIdentifier("sleep.light.resume")
        }
    }
}

//
//  SleepDataHonestyViews.swift
//  soninho
//
//  Small pieces that say how the sleep numbers are made: stages are estimated
//  from movement (a phone cannot measure REM or deep sleep the way a sleep lab
//  does), nights with too little signal are marked and kept out of averages,
//  and how to get better readings.
//

import SwiftUI

// MARK: - Estimated Chip
/// Next to every stage header: the stages are an estimate.
struct EstimatedChip: View {
    // MARK: - View Body
    var body: some View {
        Text(String(localized: "metric_estimated"))
            .font(AppFonts.caption2())
            .foregroundStyle(AppColors.textSecondary)
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(Capsule().fill(AppColors.surfaceSecondary))
            .accessibilityLabel(String(localized: "analysis_movement_note"))
    }
}

// MARK: - Limited Data Chip
/// Replaces the score of a night that does not carry enough signal.
struct LimitedDataChip: View {
    // MARK: - View Body
    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: "exclamationmark.circle")
                .font(.system(size: 10, weight: .semibold))
            Text(String(localized: "stats_limited_badge"))
                .font(AppFonts.caption2())
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(AppColors.warning)
        .padding(.horizontal, 8)
        .padding(.vertical, 3)
        .background(Capsule().fill(AppColors.warning.opacity(0.15)))
        .accessibilityIdentifier("stats.limitedData")
    }
}

// MARK: - Unscored Ring
/// Stands in for the score ring on a night with limited data: a score built
/// from stages the phone could not see would be a number nobody measured.
struct UnscoredRing: View {
    // MARK: - Properties
    let size: CGFloat
    let lineWidth: CGFloat

    // MARK: - View Body
    var body: some View {
        ZStack {
            Circle()
                .stroke(AppColors.surfaceTertiary, lineWidth: lineWidth)
            Text(verbatim: "—")
                .font(AppFonts.title())
                .foregroundStyle(AppColors.textTertiary)
        }
        .frame(width: size, height: size)
        .accessibilityLabel(String(localized: "stats_limited_badge"))
    }
}

// MARK: - Limited Night Banner
/// Top of a night's analysis when that night has limited data: why, and that
/// it is not in the averages.
struct LimitedNightBanner: View {
    // MARK: - Properties
    let reason: SleepDataReliability.Reason

    // MARK: - View Body
    var body: some View {
        HStack(alignment: .top, spacing: AppSpacing.sm) {
            Image(systemName: "exclamationmark.circle.fill")
                .font(.system(size: 18))
                .foregroundStyle(AppColors.warning)

            VStack(alignment: .leading, spacing: 4) {
                Text(String(localized: "stats_limited_title"))
                    .font(AppFonts.subheadline())
                    .fontWeight(.semibold)
                    .foregroundStyle(AppColors.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                Text(reason.localizedExplanation)
                    .font(AppFonts.caption())
                    .foregroundStyle(AppColors.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
                if reason == .noMovement || reason == .mostlyMissed {
                    Text(String(localized: "stats_measure_tip"))
                        .font(AppFonts.caption())
                        .foregroundStyle(AppColors.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(12)
        .background(AppColors.warning.opacity(0.12))
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("stats.limitedBanner")
    }
}

// MARK: - Stats Data Note Card
/// Bottom of the statistics: stages are estimates, how many nights were left
/// out, and how to measure better.
struct StatsDataNoteCard: View {
    // MARK: - Properties
    let excludedCount: Int
    var showsNoReliableNights = false

    // MARK: - View Body
    var body: some View {
        VStack(alignment: .leading, spacing: AppSpacing.sm) {
            if showsNoReliableNights {
                Text(String(localized: "stats_no_reliable"))
                    .font(AppFonts.headline())
                    .foregroundStyle(AppColors.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
            }

            noteRow(icon: "waveform.path", text: String(localized: "analysis_movement_note"))

            if excludedCount > 0 {
                noteRow(
                    icon: "exclamationmark.circle",
                    text: String(localized: "stats_excluded_count \(excludedCount)")
                )
            }

            noteRow(icon: "bed.double", text: String(localized: "stats_measure_tip"))
        }
        .padding(AppSpacing.cardPadding)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassSurface(cornerRadius: AppSpacing.cardCornerRadius)
        .accessibilityIdentifier("stats.dataNote")
    }

    // MARK: - Subviews
    private func noteRow(icon: String, text: String) -> some View {
        HStack(alignment: .top, spacing: AppSpacing.sm) {
            Image(systemName: icon)
                .font(.system(size: 14))
                .foregroundStyle(AppColors.accent)
                .frame(width: 20)
            Text(text)
                .font(AppFonts.caption())
                .foregroundStyle(AppColors.textSecondary)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .accessibilityElement(children: .combine)
    }
}

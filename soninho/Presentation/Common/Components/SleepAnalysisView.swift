//
//  SleepAnalysisView.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import SwiftUI
import Charts

// MARK: - Sleep Analysis Card
/// One night's report: duration, efficiency, how still you were and how often
/// you woke — what a phone on the mattress can feel. No sleep stages.
struct SleepAnalysisCard: View {
    // MARK: - Properties
    let record: SleepRecord

    // MARK: - Computed Properties
    /// Straight from the record — this card and the Time Asleep card used to
    /// derive their own numbers (with a latency fudge and a 97% cap) and
    /// disagree side by side on the same screen.
    private var sleepEfficiency: Double {
        record.efficiency * 100
    }

    /// Fraction of the night the app was NOT observing. Above a tenth, phase
    /// advice would be judging a night the app mostly missed.
    private var gapFraction: Double {
        guard record.totalDuration > 0 else { return 0 }
        return record.gapDuration / record.totalDuration
    }

    /// Whether this night carries enough signal to judge (see
    /// `SleepDataReliability`). Stage-based advice is withheld otherwise.
    private var isReliable: Bool {
        record.reliability.isReliable
    }

    private var isOptimalDuration: Bool {
        record.totalHours >= 7 && record.totalHours <= 9
    }

    /// Share of the time asleep spent still — the calm part of the score.
    private var stillShareOfSleep: Double {
        guard record.timeAsleep > 0 else { return 0 }
        return record.duration(of: .still) / record.timeAsleep
    }

    private var isCalm: Bool {
        stillShareOfSleep >= SleepQualityScorer.fullCalmShare
    }

    // MARK: - View Body
    var body: some View {
        VStack(spacing: 24) {
            // Limited data: say why before showing any number
            if let reason = record.reliability.reason {
                LimitedNightBanner(reason: reason)
            }

            // Header with Score
            headerSection

            // Sleep Timeline
            sleepTimelineSection

            // Key Metrics Grid
            keyMetricsGrid

            // Sleep Phases Breakdown
            phasesBreakdown

            // Insights
            insightsSection
        }
        .padding(20)
        .glassSurface(cornerRadius: 20)
    }

    // MARK: - Header Section
    private var headerSection: some View {
        HStack(alignment: .top, spacing: 16) {
            // Score Ring
            if isReliable {
                SleepScoreRing(score: record.qualityScore, size: 100, lineWidth: 10)
            } else {
                UnscoredRing(size: 100, lineWidth: 10)
            }

            // Summary
            VStack(alignment: .leading, spacing: 8) {
                Text(record.startTime.mediumDateString)
                    .font(AppFonts.subheadline())
                    .foregroundStyle(AppColors.textSecondary)

                Text(record.durationString)
                    .font(AppFonts.title())
                    .foregroundStyle(AppColors.textPrimary)

                HStack(spacing: 4) {
                    Image(systemName: "bed.double.fill")
                        .font(.system(size: 12))
                    Text(record.startTime.timeString)

                    Image(systemName: "arrow.right")
                        .font(.system(size: 10))

                    Image(systemName: "sun.max.fill")
                        .font(.system(size: 12))
                    Text(record.endTime.timeString)
                }
                .font(AppFonts.caption())
                .foregroundStyle(AppColors.textTertiary)
            }

            Spacer()
        }
    }

    // MARK: - Sleep Timeline Section
    private var sleepTimelineSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: AppSpacing.xs) {
                Text(String(localized: "analysis_night_movement"))
                    .font(AppFonts.headline())
                    .foregroundStyle(AppColors.textPrimary)
                EstimatedChip()
            }

            Text(String(localized: "analysis_movement_note"))
                .font(AppFonts.caption())
                .foregroundStyle(AppColors.textSecondary)
                .fixedSize(horizontal: false, vertical: true)

            hypnogramChart
            hypnogramLegend
        }
    }

    // MARK: - Hypnogram Chart
    /// One coloured block per span on the record's own time window: still,
    /// restless (you moved) or awake. Gaps (app not observing) are muted, not
    /// disguised as sleep. No "deep" or "REM": the phone cannot see them.
    private var hypnogramChart: some View {
        Chart {
            ForEach(record.phases) { span in
                RectangleMark(
                    xStart: .value("Start", max(span.startTime, record.startTime)),
                    xEnd: .value("End", min(span.endTime, record.endTime)),
                    y: .value("Band", span.phase.band.chartValue)
                )
                .foregroundStyle(
                    span.isMissingData
                        ? AppColors.textTertiary.opacity(0.25)
                        : span.phase.band.color
                )
                .cornerRadius(2)
            }
        }
        .chartXScale(domain: record.startTime...record.endTime)
        .chartXAxis {
            AxisMarks(values: .stride(by: .hour, count: 2)) { _ in
                AxisValueLabel(format: .dateTime.hour(.defaultDigits(amPM: .abbreviated)))
                    .foregroundStyle(AppColors.textTertiary)
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5, dash: [4]))
                    .foregroundStyle(AppColors.surfaceSecondary)
            }
        }
        .chartYAxis {
            AxisMarks(values: SleepBand.allCases.map(\.chartValue)) { value in
                AxisValueLabel {
                    Text(bandLabel(value.as(Int.self) ?? 1))
                        .font(.system(size: 10))
                        .foregroundStyle(AppColors.textSecondary)
                }
            }
        }
        .chartYScale(domain: 0...4)
        .frame(height: 140)
    }

    // MARK: - Hypnogram Legend
    private var hypnogramLegend: some View {
        HStack(spacing: 12) {
            ForEach(SleepBand.allCases) { band in
                HStack(spacing: 4) {
                    Circle()
                        .fill(band.color)
                        .frame(width: 8, height: 8)
                    Text(band.localizedName)
                        .font(.system(size: 11))
                        .foregroundStyle(AppColors.textSecondary)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .center)
    }

    // MARK: - Key Metrics Grid
    private var keyMetricsGrid: some View {
        LazyVGrid(columns: [
            GridItem(.flexible()),
            GridItem(.flexible())
        ], spacing: 12) {
            MetricCard(
                icon: "percent",
                title: String(localized: "metric_efficiency"),
                value: String(format: "%.0f%%", sleepEfficiency),
                subtitle: !isReliable
                    ? String(localized: "metric_estimated")
                    : (sleepEfficiency >= 85 ? String(localized: "metric_optimal") : String(localized: "metric_can_improve")),
                color: !isReliable ? AppColors.textSecondary : (sleepEfficiency >= 85 ? AppColors.success : AppColors.warning)
            )

            MetricCard(
                icon: "clock.fill",
                title: String(localized: "metric_time_asleep"),
                value: record.timeAsleep.hoursMinutesString,
                subtitle: !isReliable
                    ? String(localized: "metric_estimated")
                    : (isOptimalDuration ? String(localized: "metric_ideal_range") : String(localized: "metric_adjust_schedule")),
                color: !isReliable ? AppColors.textSecondary : (isOptimalDuration ? AppColors.success : AppColors.warning)
            )

            MetricCard(
                icon: SleepBand.still.icon,
                title: String(localized: "metric_still_sleep"),
                value: record.duration(of: .still).hoursMinutesString,
                subtitle: String(format: "%.0f%% %@", record.observedShare(ofBand: .still) * 100, String(localized: "metric_of_total")),
                color: !isReliable ? AppColors.textSecondary : (isCalm ? AppColors.deepSleep : AppColors.warning)
            )

            MetricCard(
                icon: SleepBand.awake.icon,
                title: String(localized: "metric_awakenings"),
                value: "\(record.awakenings)",
                subtitle: !isReliable
                    ? String(localized: "metric_estimated")
                    : (record.awakenings <= 1 ? String(localized: "metric_optimal") : String(localized: "metric_can_improve")),
                color: !isReliable ? AppColors.textSecondary : (record.awakenings <= 1 ? AppColors.success : AppColors.warning)
            )
        }
    }

    // MARK: - Bands Breakdown
    private var phasesBreakdown: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(String(localized: "analysis_time_in_bands"))
                .font(AppFonts.headline())
                .foregroundStyle(AppColors.textPrimary)

            // Stacked Bar
            GeometryReader { geometry in
                HStack(spacing: 2) {
                    ForEach(SleepBand.allCases) { band in
                        bandBar(band, geometry.size.width)
                    }
                }
            }
            .frame(height: 24)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(AppColors.surfaceSecondary)
            .clipShape(RoundedRectangle(cornerRadius: 12))

            // Shares over the OBSERVED minutes, the same base as the scorer.
            VStack(spacing: 8) {
                BandDetailRow(band: .still, duration: record.duration(of: .still),
                              total: record.observedDuration, isOptimal: isReliable && isCalm)
                BandDetailRow(band: .restless, duration: record.duration(of: .restless),
                              total: record.observedDuration, isOptimal: isReliable && isCalm)
                BandDetailRow(
                    band: .awake,
                    duration: record.duration(of: .awake),
                    total: record.observedDuration,
                    isOptimal: isReliable
                        && record.observedShare(ofBand: .awake) < SleepQualityScorer.awakeOptimalFraction
                )
            }
        }
    }

    // MARK: - Insights Section
    private var insightsSection: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(String(localized: "analysis_insights"))
                .font(AppFonts.headline())
                .foregroundStyle(AppColors.textPrimary)

            VStack(spacing: 8) {
                if isReliable, record.qualityScore >= 85 {
                    InsightRow(
                        icon: "star.fill",
                        text: String(localized: "insight_calm_night"),
                        color: AppColors.success
                    )
                }

                if !isOptimalDuration {
                    InsightRow(
                        icon: "clock.badge.exclamationmark",
                        text: record.totalHours < 7
                            ? String(localized: "insight_sleep_more")
                            : String(localized: "insight_sleep_less"),
                        color: AppColors.warning
                    )
                }

                // Only what was felt: a restless night. No "deep sleep"
                // advice — the phone cannot see deep sleep. Withheld when the
                // app missed a chunk of the night.
                if isReliable, stillShareOfSleep < 0.3, gapFraction < 0.1 {
                    InsightRow(
                        icon: SleepBand.restless.icon,
                        text: String(localized: "insight_restless_night"),
                        color: AppColors.lightSleep
                    )
                }

                if isReliable, sleepEfficiency < 85, gapFraction < 0.1 {
                    InsightRow(
                        icon: "bed.double",
                        text: String(localized: "insight_improve_efficiency"),
                        color: AppColors.warning
                    )
                }
            }
        }
    }

    // MARK: - Helper Views
    private func bandBar(_ band: SleepBand, _ totalWidth: CGFloat) -> some View {
        let duration = record.duration(of: band)
        let percentage = record.totalDuration > 0 ? duration / record.totalDuration : 0
        // No minimum width: a band that did not happen gets no bar.
        return Rectangle()
            .fill(band.color)
            .frame(width: percentage > 0 ? max(totalWidth * percentage, 1) : 0)
    }

    // MARK: - Helper Methods
    private func bandLabel(_ value: Int) -> String {
        SleepBand.allCases.first { $0.chartValue == value }?.localizedName ?? ""
    }
}

// MARK: - Metric Card
struct MetricCard: View {
    let icon: String
    let title: String
    let value: String
    let subtitle: String
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Image(systemName: icon)
                    .font(.system(size: 12))
                    .foregroundStyle(color)

                Text(title)
                    .font(AppFonts.caption())
                    .foregroundStyle(AppColors.textSecondary)
            }

            Text(value)
                .font(AppFonts.title2())
                .fontWeight(.bold)
                .foregroundStyle(AppColors.textPrimary)

            Text(subtitle)
                .font(AppFonts.caption2())
                .foregroundStyle(color)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(AppColors.surfaceSecondary)
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}

// MARK: - Band Detail Row
struct BandDetailRow: View {
    let band: SleepBand
    let duration: TimeInterval
    let total: TimeInterval
    let isOptimal: Bool

    private var percentage: Double {
        total > 0 ? (duration / total) * 100 : 0
    }

    var body: some View {
        HStack(spacing: 12) {
            // Phase indicator
            Circle()
                .fill(band.color)
                .frame(width: 10, height: 10)

            Text(band.localizedName)
                .font(AppFonts.subheadline())
                .foregroundStyle(AppColors.textPrimary)
                .frame(width: 80, alignment: .leading)

            // Progress bar
            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 4)
                        .fill(AppColors.surfaceSecondary)

                    RoundedRectangle(cornerRadius: 4)
                        .fill(band.color)
                        .frame(width: geometry.size.width * (percentage / 100))
                }
            }
            .frame(height: 8)

            // Values
            VStack(alignment: .trailing, spacing: 2) {
                Text(duration.hoursMinutesString)
                    .font(AppFonts.subheadline())
                    .fontWeight(.medium)
                    .foregroundStyle(AppColors.textPrimary)

                Text(String(format: "%.0f%%", percentage))
                    .font(AppFonts.caption2())
                    .foregroundStyle(isOptimal ? AppColors.success : AppColors.textTertiary)
            }
            .frame(width: 60, alignment: .trailing)
        }
    }
}

// MARK: - Insight Row
struct InsightRow: View {
    let icon: String
    let text: String
    let color: Color

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: icon)
                .font(.system(size: 16))
                .foregroundStyle(color)
                .frame(width: 32, height: 32)
                .background(color.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 8))

            Text(text)
                .font(AppFonts.subheadline())
                .foregroundStyle(AppColors.textPrimary)

            Spacer()
        }
        .padding(12)
        .background(AppColors.surfaceSecondary)
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}


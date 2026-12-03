//
//  BedsideSetupSheet.swift
//  soninho
//
//  The step right after saving an alarm with the sunrise light on: what the
//  light needs (Sunrise open on the nightstand, plugged in), what happens in
//  the last minutes, and — honestly — what happens if the app is closed.
//  "Start now" opens the bedside light through its real entry point.
//

import SwiftUI

// MARK: - Bedside Setup Sheet
struct BedsideSetupSheet: View {
    // MARK: - Properties
    let plan: BedsideSunrisePlan
    let soundRampMinutes: Int?
    let reliability: AlarmReliability
    let onStart: () -> Void
    @Environment(\.dismiss) private var dismiss

    // MARK: - View Body
    var body: some View {
        ZStack {
            AppColors.background.ignoresSafeArea()

            ScrollView {
                VStack(alignment: .leading, spacing: AppSpacing.lg) {
                    header
                    steps
                    fallback
                }
                .padding(.horizontal, AppSpacing.screenHorizontal)
                .padding(.top, AppSpacing.xl)
                .padding(.bottom, AppSpacing.md)
            }
            .safeAreaInset(edge: .bottom) { buttons }
        }
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .accessibilityIdentifier("bedside.setup")
    }

    // MARK: - Subviews
    private var header: some View {
        VStack(alignment: .leading, spacing: AppSpacing.xs) {
            Image(systemName: "sunrise.fill")
                .font(.system(size: 34))
                .foregroundStyle(AppColors.primary)
            Text(String(localized: "bedside_setup_title"))
                .font(AppFonts.display(28, weight: .bold))
                .foregroundStyle(AppColors.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            Text(String(localized: "bedside_setup_subtitle \(plan.alarmDate.timeString)"))
                .font(AppFonts.body())
                .foregroundStyle(AppColors.textSecondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var steps: some View {
        VStack(alignment: .leading, spacing: AppSpacing.md) {
            step(1, icon: "powerplug.fill", text: String(localized: "bedside_setup_step_plug"))
            step(2, icon: "iphone", text: String(localized: "bedside_setup_step_nightstand"))
            step(3, icon: "sun.horizon.fill",
                 text: String(localized: "bedside_setup_step_glow \(plan.durationMinutes)"))
            if let soundRampMinutes {
                step(4, icon: "speaker.wave.2.fill",
                     text: String(localized: "bedside_setup_step_sound \(soundRampMinutes)"))
            }
        }
        .padding(AppSpacing.cardPadding)
        .glassSurface(cornerRadius: AppSpacing.cardCornerRadius)
    }

    private var fallback: some View {
        HStack(alignment: .top, spacing: AppSpacing.sm) {
            Image(systemName: reliability.ringsWhenClosed ? "alarm.fill" : "exclamationmark.triangle.fill")
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(reliability.ringsWhenClosed ? AppColors.success : AppColors.warning)
                .frame(width: 24)
            Text(reliability.ringsWhenClosed
                 ? String(localized: "bedside_setup_fallback")
                 : String(localized: "bedside_setup_fallback_legacy"))
                .font(AppFonts.footnote())
                .foregroundStyle(AppColors.textSecondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .combine)
    }

    private var buttons: some View {
        VStack(spacing: AppSpacing.xs) {
            Button {
                dismiss()
                onStart()
            } label: {
                Text(String(localized: "sunrise_light_start"))
                    .font(AppFonts.headline())
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity, minHeight: 52)
                    .background(AppColors.primaryButtonGradient)
                    .clipShape(RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous))
                    .contentShape(Rectangle())
            }
            .buttonStyle(ScaleButtonStyle())
            .accessibilityIdentifier("bedside.setup.start")

            Button {
                dismiss()
            } label: {
                Text(String(localized: "bedside_setup_later"))
                    .font(AppFonts.body())
                    .foregroundStyle(AppColors.textSecondary)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("bedside.setup.later")
        }
        .padding(.horizontal, AppSpacing.screenHorizontal)
        .padding(.top, AppSpacing.xs)
        .padding(.bottom, AppSpacing.xs)
        .background(AppColors.background)
    }

    private func step(_ number: Int, icon: String, text: String) -> some View {
        HStack(alignment: .top, spacing: AppSpacing.sm) {
            Image(systemName: icon)
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(AppColors.primary)
                .frame(width: 28, height: 28)
                .background(Circle().fill(AppColors.primary.opacity(0.15)))
            Text(text)
                .font(AppFonts.body())
                .foregroundStyle(AppColors.textPrimary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text(verbatim: "\(number). \(text)"))
    }
}

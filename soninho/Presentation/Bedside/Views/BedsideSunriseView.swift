//
//  BedsideSunriseView.swift
//  soninho
//
//  The bedside sunrise light screen. Dark and dim through the night (a faint
//  clock), then the whole screen becomes the sunrise: black → deep red →
//  orange → warm white, brightness rising with it, ending at the alarm.
//  Says plainly what it needs (the app open, the iPhone charging) and what
//  happens if it does not get it (the alarm still rings, without the light).
//

import SwiftUI

// MARK: - Bedside Sunrise View
struct BedsideSunriseView: View {
    // MARK: - Properties
    @ObservedObject private var viewModel = BedsideSunriseViewModel.shared
    @Environment(\.scenePhase) private var scenePhase

    // MARK: - Computed Properties
    private var background: Color {
        let rgb = viewModel.light.color
        return Color(red: rgb.red, green: rgb.green, blue: rgb.blue)
    }

    /// Light text on the dark part of the curve, dark text once the screen is
    /// bright enough that white would wash out.
    private var foreground: Color {
        viewModel.light.color.luminance > 0.25
            ? Color(red: 0.23, green: 0.10, blue: 0.04)
            : Color(red: 1.0, green: 0.62, blue: 0.42)
    }

    /// Through the night the content is kept faint so the screen does not
    /// light the room before the sunrise does.
    private var contentOpacity: Double {
        viewModel.isWaiting ? 0.55 : 1
    }

    /// A slow drift of the clock so an OLED screen left on all night does not
    /// keep the same pixels lit.
    private var burnInOffset: CGSize {
        let minute = Double(Calendar.current.component(.minute, from: viewModel.now))
        let angle = minute / 60 * 2 * .pi
        return CGSize(width: sin(angle) * 10, height: cos(angle) * 10)
    }

    private var statusText: String {
        guard let plan = viewModel.plan else { return "" }
        if viewModel.isWaiting {
            return String(localized: "bedside_waiting \(plan.rampStart.timeString)")
        }
        return String(localized: "bedside_rising")
    }

    private var alarmText: String {
        guard let plan = viewModel.plan else { return "" }
        return String(localized: "bedside_alarm_at \(plan.alarmDate.timeString)")
    }

    // MARK: - View Body
    var body: some View {
        ZStack {
            background
                .ignoresSafeArea()
                .animation(.linear(duration: 1), value: viewModel.light.progress)

            VStack(spacing: AppSpacing.lg) {
                Spacer(minLength: AppSpacing.xl)

                clock
                    .offset(burnInOffset)

                Spacer(minLength: AppSpacing.xl)

                // Tips only while waiting: once the sunrise starts the
                // screen is just the light, the clock and the way out.
                if viewModel.isWaiting {
                    infoCard
                }
                exitButton
            }
            .padding(.horizontal, AppSpacing.screenHorizontal)
            .padding(.bottom, AppSpacing.md)
            .opacity(contentOpacity)
        }
        .environment(\.colorScheme, .dark)
        .statusBarHidden(true)
        .persistentSystemOverlays(.hidden)
        .onAppear { Analytics.screen("bedside_light") }
        .onChange(of: scenePhase) { _, phase in
            viewModel.sceneDidChange(isActive: phase == .active)
        }
        // Contain, so the screen id does not overwrite the ids of the
        // controls inside it.
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("bedside.screen")
    }

    // MARK: - Subviews
    private var clock: some View {
        VStack(spacing: AppSpacing.xs) {
            Text(viewModel.now.timeString)
                .font(.system(size: 76, weight: .thin, design: .rounded))
                .monospacedDigit()
                .foregroundStyle(foreground)
                // A clock must stay on one line; it scales down on a narrow
                // phone (12-hour time is the widest) and stays large enough
                // to read from the pillow.
                .lineLimit(1)
                .minimumScaleFactor(0.5)
                .accessibilityIdentifier("bedside.clock")

            Text(statusText)
                .font(AppFonts.headline())
                .foregroundStyle(foreground)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("bedside.status")

            Text(alarmText)
                .font(AppFonts.subheadline())
                .foregroundStyle(foreground.opacity(0.8))
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var infoCard: some View {
        VStack(alignment: .leading, spacing: AppSpacing.sm) {
            infoRow(
                icon: viewModel.isCharging ? "battery.100.bolt" : "powerplug",
                text: viewModel.isCharging
                    ? String(localized: "bedside_charging")
                    : String(localized: "bedside_plug_in")
            )
            infoRow(icon: "iphone", text: String(localized: "bedside_keep_open"))
            infoRow(icon: "bed.double", text: String(localized: "bedside_keep_phone_close"))
        }
        .padding(AppSpacing.md)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: AppSpacing.cardCornerRadius, style: .continuous)
                .fill(foreground.opacity(0.08))
        )
    }

    private func infoRow(icon: String, text: String) -> some View {
        HStack(alignment: .top, spacing: AppSpacing.sm) {
            Image(systemName: icon)
                .font(.system(size: 15, weight: .semibold))
                .frame(width: 22)
            Text(text)
                .font(AppFonts.footnote())
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(foreground.opacity(0.9))
        .accessibilityElement(children: .combine)
    }

    private var exitButton: some View {
        Button {
            viewModel.stop()
        } label: {
            Text(String(localized: "bedside_back"))
                .font(AppFonts.headline())
                .foregroundStyle(foreground)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, minHeight: 48)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .background(
            RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous)
                .stroke(foreground.opacity(0.4), lineWidth: 1)
        )
        .accessibilityIdentifier("bedside.exit")
        .accessibilityLabel(String(localized: "bedside_back"))
    }
}

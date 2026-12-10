//
//  SleepTrackerView.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import SwiftUI

// MARK: - Sleep Tracker View
struct SleepTrackerView: View {
    // MARK: - Properties
    @StateObject private var viewModel = SleepTrackerViewModel()
    @StateObject private var lightViewModel = SleepLightViewModel()
    @StateObject private var wakeGreeting = WakeGreetingManager.shared
    @State private var showingStopConfirmation = false
    @State private var showingCancelConfirmation = false
    @State private var pulseAnimation = false

    // MARK: - View Body
    var body: some View {
        NavigationStack {
            ZStack {
                // Background
                background

                if viewModel.isTracking {
                    // Night scene stays dark regardless of appearance mode
                    trackingContent
                        .environment(\.colorScheme, .dark)
                        .transition(.opacity)
                } else {
                    idleContent
                        .transition(.opacity)
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            #if DEBUG
            .onAppear {
                // The simulator has no accelerometer: show the night screen for QA.
                if UserDefaults.standard.bool(forKey: "QATrackingPreview") { viewModel.isTracking = true }
            }
            #endif
            .confirmationDialog(
                String(localized: "tracker_stop_title"),
                isPresented: $showingStopConfirmation,
                titleVisibility: .visible
            ) {
                Button(String(localized: "tracker_stop_save")) {
                    Task {
                        await viewModel.stopTracking()
                        withAnimation(.spring(response: 0.4, dampingFraction: 0.8)) {
                            viewModel.objectWillChange.send()
                        }
                    }
                }
                Button(String(localized: "tracker_cancel"), role: .cancel) {}
            } message: {
                // Under the recorder's minimum the night is discarded — saying
                // "will be saved and analyzed" there was a promise not kept.
                Text(viewModel.elapsedTime < SleepNightRecorder.minimumDuration
                     ? String(localized: "tracker_stop_too_short")
                     : String(localized: "tracker_stop_message"))
            }
            .confirmationDialog(
                String(localized: "tracker_cancel_title"),
                isPresented: $showingCancelConfirmation,
                titleVisibility: .visible
            ) {
                Button(String(localized: "tracker_discard"), role: .destructive) {
                    withAnimation(.spring(response: 0.4, dampingFraction: 0.8)) {
                        viewModel.cancelTracking()
                    }
                }
                Button(String(localized: "tracker_keep_tracking"), role: .cancel) {}
            } message: {
                Text(String(localized: "tracker_cancel_message"))
            }
            .onReceive(NotificationCenter.default.publisher(for: .didRequestStartSleepTracking)) { _ in
                guard !viewModel.isTracking else { return }
                withAnimation(.spring(response: 0.4, dampingFraction: 0.8)) {
                    viewModel.startTracking()
                }
            }
            // Wake-up greeting — covers only the Sleep screen (tab bar stays).
            .overlay {
                if wakeGreeting.isShowing {
                    WakeGreetingView(onDismiss: {
                        withAnimation(.easeInOut(duration: 0.5)) { wakeGreeting.dismiss() }
                    })
                    .transition(.opacity)
                }
            }
            .animation(.easeInOut(duration: 0.5), value: wakeGreeting.isShowing)
        }
    }

    // MARK: - Background
    @ViewBuilder
    private var background: some View {
        if viewModel.isTracking {
            LinearGradient(
                colors: [Color(hex: "000000"), Color(hex: "140A05"), Color(hex: "331507")],
                startPoint: .top,
                endPoint: .bottom
            )
            .ignoresSafeArea()
        } else {
            GlassBackdrop()
        }
    }

    // MARK: - Idle Content (Not Tracking)
    private var idleContent: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(spacing: 28) {
                    // Header
                    idleHeaderSection

                    // How It Works
                    howItWorksSection

                    // Sleep Cycle Info
                    sleepCycleInfoCard

                    // Battery Info
                    batteryInfoCard
                }
                .padding(.horizontal, AppSpacing.screenHorizontal)
                .padding(.bottom, 24)
            }

            // Sunrise light for tonight, set right where the night starts.
            SleepLightRow(viewModel: lightViewModel)
                .padding(.horizontal, AppSpacing.screenHorizontal)
                .padding(.top, 8)

            // Fixed bottom button — floats above the glass tab bar.
            Button {
                startNight()
            } label: {
                HStack(spacing: 8) {
                    Image(systemName: "moon.zzz.fill")
                        .font(.system(size: 16, weight: .semibold))
                    Text(String(localized: "tracker_start"))
                        .font(AppFonts.headline())
                }
                .frame(maxWidth: .infinity)
                .frame(height: AppSpacing.buttonHeight)
                .foregroundStyle(.white)
                .background(AppColors.primaryButtonGradient)
                .clipShape(RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous))
                .shadow(color: .black.opacity(0.25), radius: 12, y: 4)
            }
            .buttonStyle(ScaleButtonStyle())
            .contentShape(Rectangle())
            .padding(.horizontal, AppSpacing.screenHorizontal)
            .padding(.top, 8)
            .padding(.bottom, 12)
        }
    }

    // MARK: - Actions
    /// Starts the night (tracking only). Permissions are asked first, here,
    /// on the normal-brightness Sleep tab. The dawn light never opens by
    /// itself: the user turns it on from the tracking screen (João 10/12/2026).
    private func startNight() {
        Task { @MainActor in
            await PermissionPrompt.requestSleepPermissions()
            withAnimation(.spring(response: 0.4, dampingFraction: 0.8)) {
                viewModel.startTracking()
            }
        }
    }

    // MARK: - Idle Header Section
    private var idleHeaderSection: some View {
        VStack(spacing: 6) {
            Image("heroNight")
                .resizable()
                .scaledToFit()
                .frame(height: 140)
                .padding(.top, 12)
                .padding(.bottom, 4)

            Text(String(localized: "tracker_ready_to_sleep"))
                .font(AppFonts.title2())
                .fontWeight(.bold)
                .foregroundStyle(AppColors.textPrimary)

            Text(String(localized: "tracker_description"))
                .font(AppFonts.subheadline())
                .foregroundStyle(AppColors.textSecondary)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 16)
        }
    }

    // MARK: - How It Works Section
    private var howItWorksSection: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text(String(localized: "tracker_how_it_works"))
                .font(AppFonts.headline())
                .foregroundStyle(AppColors.textPrimary)

            GlassContainer(spacing: 12) {
                VStack(spacing: 12) {
                    StepCard(
                        number: 1,
                        icon: "moon.fill",
                        title: String(localized: "tracker_step1_title"),
                        description: String(localized: "tracker_step1_desc"),
                        color: AppColors.primary
                    )

                    StepCard(
                        number: 2,
                        icon: "waveform.path.ecg",
                        title: String(localized: "tracker_step2_title"),
                        description: String(localized: "tracker_step2_desc_estimate"),
                        color: AppColors.primary
                    )

                    StepCard(
                        number: 3,
                        icon: "sunrise.fill",
                        title: String(localized: "tracker_step3_title"),
                        description: String(localized: "tracker_step3_desc"),
                        color: AppColors.accent
                    )
                }
            }
        }
    }

    // MARK: - What It Measures Card
    /// Says what the phone can and cannot measure, instead of promising
    /// deep / REM cycles it has no way to see.
    private var sleepCycleInfoCard: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 12) {
                Image(systemName: "waveform.path")
                    .font(.system(size: 20))
                    .foregroundStyle(AppColors.deepSleep)
                    .frame(width: 40, height: 40)
                    .background(AppColors.deepSleep.opacity(0.15))
                    .clipShape(RoundedRectangle(cornerRadius: 10))

                VStack(alignment: .leading, spacing: 2) {
                    Text(String(localized: "tracker_measures_title"))
                        .font(AppFonts.subheadline())
                        .fontWeight(.semibold)
                        .foregroundStyle(AppColors.textPrimary)

                    Text(String(localized: "tracker_measures_desc"))
                        .font(AppFonts.caption())
                        .foregroundStyle(AppColors.textSecondary)
                }
            }

            // Phase pills
            GlassContainer(spacing: 8) {
                HStack(spacing: 8) {
                    ForEach(SleepBand.allCases) { band in
                        BandPill(band: band)
                    }
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassSurface(cornerRadius: 14)
    }

    // MARK: - Battery Info Card
    private var batteryInfoCard: some View {
        HStack(spacing: 12) {
            Image(systemName: "battery.100.bolt")
                .font(.system(size: 20))
                .foregroundStyle(AppColors.warning)
                .frame(width: 40, height: 40)
                .background(AppColors.warning.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 10))

            VStack(alignment: .leading, spacing: 2) {
                Text(String(localized: "tracker_battery_info_title"))
                    .font(AppFonts.subheadline())
                    .fontWeight(.medium)
                    .foregroundStyle(AppColors.textPrimary)

                Text(String(localized: "tracker_battery_info_message"))
                    .font(AppFonts.caption())
                    .foregroundStyle(AppColors.textSecondary)
                    .lineLimit(3)
                    .fixedSize(horizontal: false, vertical: true)
            }

            Spacer(minLength: 0)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassSurface(cornerRadius: 14)
    }

    // MARK: - Tracking Content
    private var trackingContent: some View {
        VStack(spacing: 0) {
            // Scrollable center content
            ScrollView(showsIndicators: false) {
                VStack(spacing: 16) {
                    Spacer(minLength: 8)
                        .frame(height: 8)

                    // Status, with the rare actions behind "⋯"
                    Text(viewModel.trackingStatusMessage)
                        .font(AppFonts.subheadline())
                        .foregroundStyle(AppColors.textSecondary)
                        .frame(maxWidth: .infinity)
                        .overlay(alignment: .trailing) {
                            SleepTrackingMoreMenu { showingCancelConfirmation = true }
                        }

                    // Timer Display
                    trackingTimerDisplay

                    // Way back to the light after it was closed mid-night
                    SleepLightResumePill()

                    // Current Phase
                    currentPhaseDisplay

                    // Movement & Sound Indicators
                    HStack(spacing: 24) {
                        movementIndicator
                        soundIndicator
                    }

                    // Tracking tip
                    trackingTipCard
                        .padding(.top, 8)
                }
                .padding(.horizontal, AppSpacing.screenHorizontal)
                .padding(.bottom, 16)
            }

            // Fixed bottom actions
            VStack(spacing: 12) {
                Button {
                    showingStopConfirmation = true
                } label: {
                    HStack(spacing: 8) {
                        Image(systemName: "sunrise.fill")
                            .font(.system(size: 16, weight: .semibold))
                        Text(String(localized: "tracker_wake_up"))
                            .font(AppFonts.headline())
                    }
                    .frame(maxWidth: .infinity)
                    .frame(height: AppSpacing.buttonHeight)
                    .foregroundStyle(.white)
                    .background(AppColors.primaryButtonGradient)
                    .clipShape(RoundedRectangle(cornerRadius: AppSpacing.buttonCornerRadius, style: .continuous))
                }
                .buttonStyle(ScaleButtonStyle())
                .contentShape(Rectangle())
            }
            .padding(.horizontal, AppSpacing.screenHorizontal)
            .padding(.top, 12)
            .padding(.bottom, 16)
        }
    }

    // MARK: - Tracking Timer Display
    private var trackingTimerDisplay: some View {
        VStack(spacing: 0) {
        ZStack {
            // Pulsing rings
            ForEach(0..<3, id: \.self) { index in
                Circle()
                    .stroke(
                        AppColors.primary.opacity(0.12 - Double(index) * 0.03),
                        lineWidth: 1.5
                    )
                    .frame(
                        width: CGFloat(150 + index * 30),
                        height: CGFloat(150 + index * 30)
                    )
                    .scaleEffect(pulseAnimation ? 1.06 : 1.0)
                    .animation(
                        .easeInOut(duration: 2.5)
                            .repeatForever(autoreverses: true)
                            .delay(Double(index) * 0.4),
                        value: pulseAnimation
                    )
            }

            // Sleeping sloth mascot (same asset as the stats placeholder)
            Image("heroBed")
                .resizable()
                .scaledToFit()
                .frame(width: 165, height: 165)
        }

        Text(viewModel.elapsedTimeString)
            .font(AppFonts.title())
            .foregroundStyle(AppColors.textPrimary)
            .monospacedDigit()
            .padding(.top, 10)
        }
        .onAppear {
            pulseAnimation = true
            Analytics.screen("sleep")
        }
    }

    // MARK: - Current Phase Display
    /// Until the engine has calibrated on this night, the phase is only a
    /// placeholder — showing "Light Sleep" in the first minutes would be
    /// invented. The reading also settles a couple of minutes behind live.
    /// Calibrating is plain text: a capsule there read as a button.
    @ViewBuilder
    private var currentPhaseDisplay: some View {
        if viewModel.isCalibrated {
            phaseLabel
                .padding(.horizontal, 20)
                .padding(.vertical, 10)
                .glassCapsule(tint: viewModel.currentPhase.color.opacity(0.25))
                .animation(.easeInOut(duration: 0.5), value: viewModel.currentPhase)
        } else {
            phaseLabel
        }
    }

    private var phaseLabel: some View {
        HStack(spacing: 8) {
            if viewModel.isCalibrated {
                Circle()
                    .fill(viewModel.currentPhase.band.color)
                    .frame(width: 8, height: 8)

                Image(systemName: viewModel.currentPhase.band.icon)
                    .foregroundStyle(viewModel.currentPhase.band.color)

                Text(viewModel.currentPhase.band.localizedName)
                    .font(AppFonts.subheadline())
                    .foregroundStyle(viewModel.currentPhase.band.color)
            } else {
                Image(systemName: "waveform.path.ecg")
                    .foregroundStyle(AppColors.textSecondary)

                Text(String(
                    format: String(localized: "tracker_calibrating_progress"),
                    viewModel.calibrationMinutesObserved,
                    viewModel.calibrationMinutesNeeded
                ))
                .font(AppFonts.subheadline())
                .foregroundStyle(AppColors.textSecondary)
                .monospacedDigit()
            }
        }
    }

    // MARK: - Tracking Tip Card
    private var trackingTipCard: some View {
        HStack(spacing: 12) {
            Image(systemName: "iphone.gen3")
                .font(.system(size: 20))
                .foregroundStyle(AppColors.primary)
                .frame(width: 36, height: 36)
                .background(AppColors.primary.opacity(0.15))
                .clipShape(RoundedRectangle(cornerRadius: 8))

            VStack(alignment: .leading, spacing: 2) {
                Text(String(localized: "tracker_tip_title"))
                    .font(AppFonts.caption())
                    .fontWeight(.semibold)
                    .foregroundStyle(AppColors.textSecondary)

                Text(String(localized: "tracker_tip_message_mattress"))
                    .font(AppFonts.caption2())
                    .foregroundStyle(AppColors.textTertiary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(12)
        .glassSurface(cornerRadius: 12)
    }

    // MARK: - Movement Indicator
    private var movementIndicator: some View {
        VStack(spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "waveform.path")
                    .font(.system(size: 12))
                    .foregroundStyle(AppColors.textTertiary)

                Text(String(localized: "tracker_movement"))
                    .font(AppFonts.caption2())
                    .foregroundStyle(AppColors.textTertiary)
            }

            // Movement bar
            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 3)
                        .fill(AppColors.surfaceSecondary)

                    RoundedRectangle(cornerRadius: 3)
                        .fill(movementBarColor)
                        .frame(width: max(4, geometry.size.width * normalizedMovement))
                        .animation(.easeInOut(duration: 0.5), value: viewModel.movementIntensity)
                }
            }
            .frame(width: 120, height: 6)
        }
    }

    /// Movement relative to this night's typical TURN (the engine's own
    /// unit). The old bar was normalized against the previous algorithm's
    /// scale and sat dead at zero all night.
    private var movementInTurns: Double {
        guard viewModel.movementScale > 0 else { return 0 }
        return viewModel.movementIntensity / viewModel.movementScale
    }

    private var normalizedMovement: CGFloat {
        // Full bar at twice a typical turn.
        min(1.0, CGFloat(movementInTurns / 2))
    }

    /// Warm family only: quiet = warm grey, then orange, amber, red.
    private var movementBarColor: Color {
        if movementInTurns < 0.15 {
            return AppColors.textTertiary
        } else if movementInTurns < 0.5 {
            return AppColors.primary.opacity(0.6)
        } else if movementInTurns < 1.0 {
            return AppColors.warning
        } else {
            return AppColors.error
        }
    }

    // MARK: - Sound Indicator
    private var soundIndicator: some View {
        VStack(spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "mic.fill")
                    .font(.system(size: 12))
                    .foregroundStyle(AppColors.textTertiary)

                Text(String(localized: "tracker_sound"))
                    .font(AppFonts.caption2())
                    .foregroundStyle(AppColors.textTertiary)
            }

            // Sound bar
            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 3)
                        .fill(AppColors.surfaceSecondary)

                    RoundedRectangle(cornerRadius: 3)
                        .fill(soundBarColor)
                        .frame(width: max(4, geometry.size.width * perceptualSound))
                        .animation(.easeInOut(duration: 0.5), value: viewModel.soundLevel)
                }
            }
            .frame(width: 120, height: 6)
        }
    }

    /// Perceptual curve: a quiet bedroom lives at the very bottom of the dB
    /// range, so the raw level kept the bar at its minimum stub all night
    /// and the upper colours were unreachable below near-clipping loudness.
    private var perceptualSound: CGFloat {
        CGFloat(pow(max(0, viewModel.soundLevel), 0.35))
    }

    private var soundBarColor: Color {
        if viewModel.soundLevel < 0.08 {
            return AppColors.textTertiary
        } else if viewModel.soundLevel < 0.18 {
            return AppColors.primary.opacity(0.6)
        } else if viewModel.soundLevel < 0.35 {
            return AppColors.warning
        } else {
            return AppColors.error
        }
    }
}

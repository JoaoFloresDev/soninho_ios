//
//  AlarmRingingView.swift
//  soninho
//
//  Full-screen alarm experience. Orchestrates the Pacote Despertar phases:
//  gradual sunrise ring → dismiss mission → anti-relapse confirmation.
//

import SwiftUI

// MARK: - Alarm Ringing View
struct AlarmRingingView: View {
    // MARK: - Phase
    private enum Phase {
        case ringing, mission, confirmation, success, snoozed
    }

    /// What the user asked for before the mission gate — so snooze can't bypass
    /// the wake-up mission either.
    private enum PendingAction {
        case dismiss, snooze
    }

    // MARK: - Properties
    @EnvironmentObject private var notificationService: NotificationService
    @State private var phase: Phase = .ringing
    @State private var pendingAction: PendingAction = .dismiss
    @State private var alarm: AlarmModel?
    @State private var sunriseProgress: Double = 0
    @State private var pulseScale: CGFloat = 1.0
    @State private var bellRotation: Double = 0

    // MARK: - View Body
    var body: some View {
        ZStack {
            SunriseBackground(progress: sunriseProgress)

            switch phase {
            case .ringing:
                ringingContent
            case .mission:
                missionContent
            case .confirmation:
                WakeConfirmationView(
                    onConfirmed: { finishWithGreeting() },
                    onRelapse: { relapse() }
                )
            case .success:
                WakeGreetingView(onDismiss: { notificationService.completeAlarm() })
            case .snoozed:
                WakeGreetingView(mode: .snooze, onDismiss: { notificationService.snoozeCurrentAlarm() })
            }
        }
        // Immersive sunrise scene keeps dark styling in any appearance mode
        .environment(\.colorScheme, .dark)
        .transition(.opacity)
        .onAppear { setup() }
    }

    // MARK: - Ringing Phase
    private var ringingContent: some View {
        VStack(spacing: 40) {
            Spacer()

            Text((notificationService.ringingAlarmTime ?? Date()).timeString)
                .font(.system(size: 64, weight: .thin, design: .rounded))
                .foregroundStyle(.white)
                .monospacedDigit()
                .shadow(color: .black.opacity(0.35), radius: 10, y: 2)

            // Pulsing alarm icon
            ZStack {
                ForEach(0..<3, id: \.self) { index in
                    Circle()
                        .stroke(Color.white.opacity(0.15), lineWidth: 2)
                        .frame(width: 200 + CGFloat(index) * 40, height: 200 + CGFloat(index) * 40)
                        .scaleEffect(pulseScale)
                        .opacity(2.0 - pulseScale)
                }

                // The mascot waking up, rather than a bell — a different pose
                // each morning so the screen does not feel like a loop.
                Image(WakeArtwork.current)
                    .resizable()
                    .scaledToFit()
                    .frame(width: 240, height: 240)
                    .scaleEffect(pulseScale)
            }

            Text(String(localized: "alarm_ringing_title"))
                .font(AppFonts.title2())
                .foregroundStyle(.white)
                .shadow(color: .black.opacity(0.3), radius: 6)

            Spacer()

            VStack(spacing: 16) {
                Button {
                    requestDismiss()
                } label: {
                    actionLabel(icon: missionIcon, text: missionDismissText, foreground: .white)
                        .background(AppColors.primaryButtonGradient)
                        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                }
                .accessibilityIdentifier("alarm.dismiss")
                .buttonStyle(ScaleButtonStyle())

                // Snooze respects the per-alarm limit: hidden when disabled or
                // when the allowed snoozes for this ring were used up.
                if canSnooze {
                    Button {
                        requestSnooze()
                    } label: {
                        actionLabel(icon: "clock.arrow.circlepath", text: snoozeButtonText, foreground: .white)
                    }
                    .buttonStyle(.plain)
                    .glassSurface(cornerRadius: 16, interactive: true)
                }
            }
            .padding(.horizontal, 32)
            .padding(.bottom, 60)
        }
    }

    // MARK: - Mission Phase
    @ViewBuilder
    private var missionContent: some View {
        let difficulty = alarm?.missionDifficulty ?? .medium
        VStack {
            switch alarm?.mission ?? .math {
            case .shake:
                ShakeMissionView(difficulty: difficulty, onComplete: missionCompleted)
            case .typing:
                TypingMissionView(difficulty: difficulty, onComplete: missionCompleted)
            case .memory:
                MemoryMissionView(difficulty: difficulty, onComplete: missionCompleted)
            case .math, .none:
                MathMissionView(difficulty: difficulty, onComplete: missionCompleted)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    // MARK: - Computed Properties
    private var canSnooze: Bool {
        guard alarm?.isSnoozeEnabled ?? true else { return false }
        guard let id = notificationService.ringingAlarmId else { return true }
        return notificationService.remainingSnoozes(for: id) > 0
    }

    private var snoozeButtonText: String {
        let minutes = alarm?.snoozeDuration ?? 9
        return String(localized: "alarm_snooze_minutes \(minutes)")
    }

    private var missionIcon: String {
        (alarm?.mission.requiresMission ?? false) ? "checklist" : "xmark"
    }

    private var missionDismissText: String {
        (alarm?.mission.requiresMission ?? false)
            ? String(localized: "wake_start_mission")
            : String(localized: "alarm_dismiss")
    }

    // MARK: - Subviews
    private func actionLabel(icon: String, text: String, foreground: Color) -> some View {
        HStack(spacing: 8) {
            Image(systemName: icon)
                .font(.system(size: 16, weight: .semibold))
            Text(text)
                .font(AppFonts.headline())
        }
        .foregroundStyle(foreground)
        .frame(maxWidth: .infinity)
        .frame(height: 56)
        .contentShape(Rectangle())
    }

    // MARK: - Flow
    private func setup() {
        loadAlarm()
        startAnimations()
        startSunrise()
    }

    private func loadAlarm() {
        guard let id = notificationService.ringingAlarmId, let uuid = UUID(uuidString: id) else { return }
        alarm = StorageService.shared.loadAlarms().first { $0.id == uuid }
    }

    private func requestDismiss() {
        pendingAction = .dismiss
        gateThroughMission { finishOrConfirm() }
    }

    private func requestSnooze() {
        pendingAction = .snooze
        gateThroughMission { snoozeWithMessage() }
    }

    /// If the alarm has a wake-up mission, show it first; otherwise run the
    /// action immediately. Snooze and dismiss both pass through here so snooze
    /// can't skip the mission.
    private func gateThroughMission(_ immediate: () -> Void) {
        if alarm?.mission.requiresMission ?? false {
            withAnimation(.spring(response: 0.4)) { phase = .mission }
        } else {
            immediate()
        }
    }

    private func missionCompleted() {
        switch pendingAction {
        case .snooze:
            snoozeWithMessage()
        case .dismiss:
            // Beating the challenge to turn the alarm off is the wake-up's success.
            // The service waits for this screen and the greeting to leave before asking.
            _ = ReviewService.shared.recordPositiveEvent(trigger: .wakeChallengeCompleted)
            finishOrConfirm()
        }
    }

    private func finishOrConfirm() {
        if alarm?.antiRelapseEnabled ?? false {
            notificationService.muteAlarm()
            withAnimation(.spring(response: 0.4)) { phase = .confirmation }
        } else {
            finishWithGreeting()
        }
    }

    /// Silence the alarm and show the animated good-morning greeting before
    /// fully dismissing — the reward for completing the wake-up.
    private func finishWithGreeting() {
        notificationService.muteAlarm()
        withAnimation(.spring(response: 0.5)) { phase = .success }
    }

    /// Snoozing shows its own short "see you in a few minutes" message — a
    /// different tone from the wake-up greeting — then reschedules the snooze.
    private func snoozeWithMessage() {
        notificationService.muteAlarm()
        withAnimation(.spring(response: 0.5)) { phase = .snoozed }
    }

    private func relapse() {
        notificationService.reRing()
        withAnimation(.spring(response: 0.4)) { phase = .ringing }
    }

    private func startSunrise() {
        // The bedside light already brought the screen to full sunrise —
        // starting the ringing scene from black would undo it.
        if BedsideSunriseViewModel.shared.hasReachedFullLight {
            sunriseProgress = 1
            return
        }
        guard let alarm, alarm.gradualWakeEnabled else {
            sunriseProgress = 0
            return
        }
        withAnimation(.easeInOut(duration: Double(alarm.gradualWakeDuration * 60))) {
            sunriseProgress = 1
        }
    }

    private func startAnimations() {
        withAnimation(.easeInOut(duration: 1.2).repeatForever(autoreverses: true)) {
            pulseScale = 1.15
        }
        withAnimation(.easeInOut(duration: 0.15).repeatForever(autoreverses: true)) {
            bellRotation = 8
        }
    }
}

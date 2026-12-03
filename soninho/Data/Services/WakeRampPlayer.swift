//
//  WakeRampPlayer.swift
//  soninho
//
//  The gentle part of the wake-up: the alarm's tone starting almost silent a
//  few minutes before the alarm and rising to the alarm's volume at the alarm
//  time. It plays while Sunrise is open (the bedside light) or alive in the
//  background (the keep-alive), on any iOS version, through Silent mode and
//  Focus (.playback audio is not muted by either).
//
//  It never replaces the alarm itself. At the alarm time:
//  - iOS 26+, AlarmKit owns the alarm: the ramp stops and the system alarm
//    rings (it breaks through Silent and Focus even if the app is gone);
//  - otherwise the ramp holds the full volume until the app's own ring takes
//    over (in-app or background player), which then skips its own fade-in.
//  If the app is closed the ramp simply does not happen and the alarm rings
//  on time anyway.
//

import AVFoundation
import Foundation

// MARK: - Wake Ramp Player
@MainActor
final class WakeRampPlayer {
    // MARK: - Singleton
    static let shared = WakeRampPlayer()

    // MARK: - Types
    private struct Ramp {
        let alarmId: String
        let alarmDate: Date
        let duration: TimeInterval
        let target: Double
        var peakProgress: Double
    }

    // MARK: - Constants
    private enum Constants {
        static let tick: TimeInterval = 0.5
        /// After the alarm time, a ramp the app still owns gives up after this
        /// long (the in-app ring has taken over by then).
        static let holdAfterAlarm: TimeInterval = 120
        /// A ramp that got at least this far counts as "already gradual".
        static let countsAsRampedAt = 0.5
        /// How long after the alarm time that still counts.
        static let rampedMemory: TimeInterval = 15 * 60
    }

    // MARK: - Private Properties
    private var player: AVAudioPlayer?
    private var timer: DispatchSourceTimer?
    private var ramp: Ramp?
    private var lastRamp: Ramp?
    private let session = AVAudioSession.sharedInstance()

    // MARK: - Computed Properties
    var isRamping: Bool { ramp != nil }

    // MARK: - Init
    private init() {}

    // MARK: - Public Methods

    /// Starts the ramp for the alarm occurrence at `alarmDate` if `now` is
    /// inside its window and nothing else is ringing. Idempotent: calling it
    /// every tick only starts it once.
    func startIfDue(_ alarm: AlarmModel, alarmDate: Date, now: Date = Date(), source: String) {
        guard let duration = WakeRampCurve.duration(for: alarm),
              WakeRampCurve.isInWindow(now: now, alarmDate: alarmDate, duration: duration),
              !NotificationService.shared.isAlarmRinging,
              !AlarmOccurrenceLedger.wasHandled(alarmId: alarm.id.uuidString, occurrence: alarmDate)
        else { return }
        if let ramp, ramp.alarmId == alarm.id.uuidString, ramp.alarmDate == alarmDate { return }
        if let lastRamp, lastRamp.alarmId == alarm.id.uuidString, lastRamp.alarmDate == alarmDate { return }

        stop()
        guard let url = AlarmTones.url(for: alarm.sound),
              let player = try? AVAudioPlayer(contentsOf: url) else {
            print("[WakeRamp] no tone for \(alarm.sound.rawValue)")
            return
        }
        activateSession()
        player.numberOfLoops = -1
        let progress = WakeRampCurve.progress(now: now, alarmDate: alarmDate, duration: duration)
        player.volume = Float(WakeRampCurve.volume(progress: progress, target: alarm.volume))
        player.prepareToPlay()
        player.play()
        self.player = player
        ramp = Ramp(alarmId: alarm.id.uuidString, alarmDate: alarmDate, duration: duration,
                    target: alarm.volume, peakProgress: progress)
        startTimer()
        print("[WakeRamp] start \(alarm.sound.rawValue) source=\(source) progress=\(String(format: "%.2f", progress)) volume=\(player.volume)")
        Analytics.featureUsed("wake_ramp", source: source)
    }

    /// Stops the sound (the alarm itself is untouched).
    func stop() {
        timer?.cancel()
        timer = nil
        player?.stop()
        player = nil
        if let ramp {
            lastRamp = ramp
            print("[WakeRamp] stop at progress=\(String(format: "%.2f", ramp.peakProgress))")
        }
        ramp = nil
    }

    /// Whether this alarm's sound already rose gradually just now — the ring
    /// that follows should then start at full volume instead of fading in a
    /// second time.
    func didRampRecently(alarmId: String, now: Date = Date()) -> Bool {
        guard let candidate = ramp ?? lastRamp, candidate.alarmId == alarmId else { return false }
        return candidate.peakProgress >= Constants.countsAsRampedAt
            && now.timeIntervalSince(candidate.alarmDate) < Constants.rampedMemory
    }

    // MARK: - Private Methods
    private func activateSession() {
        // The sleep monitor's record session (playAndRecord, speaker) already
        // plays out loud; switching its category would kill the microphone.
        guard !MotionSleepMonitor.shared.isAudioKeepAliveActive else { return }
        try? session.setCategory(.playback, mode: .default, options: [])
        try? session.setActive(true)
    }

    private func startTimer() {
        timer?.cancel()
        let source = DispatchSource.makeTimerSource(queue: .main)
        source.schedule(deadline: .now() + Constants.tick, repeating: Constants.tick)
        source.setEventHandler { [weak self] in
            MainActor.assumeIsolated { self?.tick() }
        }
        source.resume()
        timer = source
    }

    private func tick(now: Date = Date()) {
        guard var current = ramp, let player else { return }
        // Rung in-app, or rung early by the smart alarm (AlarmKit) — either
        // way the ramp has nothing left to do.
        if NotificationService.shared.isAlarmRinging
            || AlarmOccurrenceLedger.wasHandled(alarmId: current.alarmId, occurrence: current.alarmDate) {
            stop()
            return
        }
        let progress = WakeRampCurve.progress(now: now, alarmDate: current.alarmDate, duration: current.duration)
        current.peakProgress = max(current.peakProgress, progress)
        ramp = current
        player.volume = Float(WakeRampCurve.volume(progress: progress, target: current.target))
        if !player.isPlaying { player.play() }   // resumes after an interruption

        let pastAlarm = now.timeIntervalSince(current.alarmDate)
        guard pastAlarm >= 0 else { return }
        // AlarmKit rings the alarm itself — hand over at the alarm time.
        if SystemAlarmScheduler.owns(current.alarmId) || pastAlarm > Constants.holdAfterAlarm {
            stop()
        }
    }
}

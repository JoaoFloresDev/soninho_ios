//
//  WakeExperienceTests.swift
//  soninhoTests
//
//  Pins the gentle wake: the sound ramp ends at the alarm time and rises in
//  decibels from almost silent to the alarm volume; the reliability notice
//  appears exactly when a closed app could be silenced; every tone ships in
//  the bundle (a missing file would mean a default or silent alarm).
//

import AVFoundation
import Foundation
import Testing
@testable import soninho

// MARK: - Wake Ramp
struct WakeRampCurveTests {

    private let alarmDate = Date(timeIntervalSince1970: 1_760_000_000)

    private func alarm(gradual: Bool, minutes: Int = 2, volume: Double = 1) -> AlarmModel {
        AlarmModel(time: alarmDate, volume: volume, gradualWakeEnabled: gradual, gradualWakeDuration: minutes)
    }

    @Test func noRampWhenGradualWakeIsOff() {
        #expect(WakeRampCurve.duration(for: alarm(gradual: false)) == nil)
        #expect(WakeRampCurve.duration(for: alarm(gradual: true, minutes: 3)) == 180)
    }

    @Test func windowEndsAtTheAlarmTime() {
        let duration: TimeInterval = 120
        #expect(!WakeRampCurve.isInWindow(now: alarmDate.addingTimeInterval(-121), alarmDate: alarmDate, duration: duration))
        #expect(WakeRampCurve.isInWindow(now: alarmDate.addingTimeInterval(-120), alarmDate: alarmDate, duration: duration))
        #expect(WakeRampCurve.isInWindow(now: alarmDate.addingTimeInterval(-1), alarmDate: alarmDate, duration: duration))
        #expect(!WakeRampCurve.isInWindow(now: alarmDate, alarmDate: alarmDate, duration: duration))
    }

    @Test func volumeStartsNearSilentAndReachesTargetAtAlarm() {
        let start = WakeRampCurve.volume(progress: 0, target: 1)
        #expect(start < 0.02)
        #expect(abs(WakeRampCurve.volume(progress: 1, target: 0.8) - 0.8) < 1e-9)
        // Never below the alarm floor at the end, however low the slider.
        #expect(abs(WakeRampCurve.volume(progress: 1, target: 0.1) - WakeRampCurve.minimumTarget) < 1e-9)
    }

    @Test func volumeRisesMonotonicallyAndLinearlyInDecibels() {
        var previous = -1.0
        for step in 0...20 {
            let value = WakeRampCurve.volume(progress: Double(step) / 20, target: 1)
            #expect(value > previous)
            previous = value
        }
        // Halfway is -18 dB, not -6 dB (a linear amplitude fade).
        let half = 20 * log10(WakeRampCurve.volume(progress: 0.5, target: 1))
        #expect(abs(half - WakeRampCurve.startDecibels / 2) < 1e-6)
    }

    @Test func progressFollowsTheClock() {
        let duration: TimeInterval = 120
        #expect(WakeRampCurve.progress(now: alarmDate.addingTimeInterval(-120), alarmDate: alarmDate, duration: duration) == 0)
        #expect(abs(WakeRampCurve.progress(now: alarmDate.addingTimeInterval(-60), alarmDate: alarmDate, duration: duration) - 0.5) < 1e-9)
        #expect(WakeRampCurve.progress(now: alarmDate.addingTimeInterval(30), alarmDate: alarmDate, duration: duration) == 1)
    }
}

// MARK: - Reliability
struct AlarmReliabilityTests {

    @Test func alarmKitAllowedRingsWhenClosed() {
        let status = AlarmReliability.evaluate(alarmKit: .authorized, notificationsAuthorized: false)
        #expect(status == .systemAlarm)
        #expect(!status.needsAttention)
        #expect(status.ringsWhenClosed)
    }

    @Test func alarmKitDeniedIsFlagged() {
        #expect(AlarmReliability.evaluate(alarmKit: .denied, notificationsAuthorized: true) == .alarmKitDenied)
        #expect(AlarmReliability.evaluate(alarmKit: .denied, notificationsAuthorized: false) == .notificationsOff)
    }

    @Test func olderIOSAsksToKeepTheAppAlive() {
        let status = AlarmReliability.evaluate(alarmKit: .unavailable, notificationsAuthorized: true)
        #expect(status == .keepInBackground)
        #expect(status.needsAttention)
        #expect(!status.opensSettings)
    }

    @Test func nothingAllowedSendsToSettings() {
        let status = AlarmReliability.evaluate(alarmKit: .unavailable, notificationsAuthorized: false)
        #expect(status == .notificationsOff)
        #expect(status.opensSettings)
        #expect(!status.ringsWhenClosed)
    }
}

// MARK: - Bundled Tones
struct AlarmTonesTests {

    @Test func everyToneShipsInTheBundleAndPlays() throws {
        for sound in AlarmSound.allCases {
            let url = try #require(AlarmTones.url(for: sound), "missing \(sound.rawValue)")
            let player = try AVAudioPlayer(contentsOf: url)
            // Notification sounds must stay under 30 s or iOS plays the default.
            #expect(player.duration > 25 && player.duration < 30, "\(sound.rawValue) \(player.duration)")
        }
    }

    @Test func newAlarmsDefaultToTheGentlestTone() {
        #expect(AlarmModel().sound == AlarmSound.gentlest)
        #expect(AlarmSound.allCases.first == AlarmSound.gentlest)
    }
}

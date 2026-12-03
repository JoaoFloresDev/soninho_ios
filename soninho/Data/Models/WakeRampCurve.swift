//
//  WakeRampCurve.swift
//  soninho
//
//  When the gentle pre-alarm sound starts and how loud it is at each moment.
//  Pure so tests can pin it.
//
//  The ramp ENDS at the alarm time (the sound reaches the alarm's volume when
//  the alarm is due) instead of starting there, so a gradual wake never makes
//  the sleeper later than the time they set. Volume rises linearly in
//  decibels — a linear amplitude fade sounds like it jumps in the first
//  seconds and then barely changes.
//

import Foundation

// MARK: - Wake Ramp Curve
enum WakeRampCurve {

    // MARK: - Constants
    /// Where the ramp starts relative to the target volume (-36 dB ≈ 1.6%).
    static let startDecibels: Double = -36
    /// The alarm volume is never below this (same floor as the ringing player).
    static let minimumTarget: Double = 0.3

    // MARK: - Public Methods

    /// Ramp length for an alarm, or nil when its gradual wake is off.
    static func duration(for alarm: AlarmModel) -> TimeInterval? {
        guard alarm.gradualWakeEnabled, alarm.gradualWakeDuration > 0 else { return nil }
        return TimeInterval(alarm.gradualWakeDuration * 60)
    }

    /// Whether `now` falls inside the ramp that ends at `alarmDate`.
    static func isInWindow(now: Date, alarmDate: Date, duration: TimeInterval) -> Bool {
        let remaining = alarmDate.timeIntervalSince(now)
        return remaining > 0 && remaining <= duration
    }

    /// 0 at the ramp start, 1 at the alarm time.
    static func progress(now: Date, alarmDate: Date, duration: TimeInterval) -> Double {
        guard duration > 0 else { return 1 }
        let elapsed = duration - alarmDate.timeIntervalSince(now)
        return min(1, max(0, elapsed / duration))
    }

    /// Player volume (0-1) at a progress, for an alarm volume of `target`.
    static func volume(progress rawProgress: Double, target rawTarget: Double) -> Double {
        let target = min(1, max(minimumTarget, rawTarget))
        let progress = min(1, max(0, rawProgress))
        let decibels = startDecibels * (1 - progress)
        return target * pow(10, decibels / 20)
    }
}

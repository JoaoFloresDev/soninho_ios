//
//  BedsideSunrisePlan.swift
//  soninho
//
//  Which alarm the bedside sunrise light works toward tonight, and when its
//  ramp starts. Pure so tests can pin the choice.
//

import Foundation

// MARK: - Bedside Sunrise Plan
struct BedsideSunrisePlan: Equatable, Identifiable {
    // MARK: - Constants
    /// Alarms further away than this are not "tonight's" alarm.
    static let horizon: TimeInterval = 18 * 3600

    // MARK: - Properties
    let alarmId: UUID
    /// The alarm's fixed time — a smart alarm may ring earlier, and the light
    /// then jumps to full when it does.
    let alarmDate: Date
    let durationMinutes: Int

    // MARK: - Computed Properties
    var id: String { "\(alarmId.uuidString)@\(Int(alarmDate.timeIntervalSince1970))" }

    var rampStart: Date {
        SunriseLightCurve.rampStart(alarmDate: alarmDate, durationMinutes: durationMinutes)
    }

    // MARK: - Public Methods

    /// The nearest enabled alarm with the light on, within the horizon.
    static func next(from alarms: [AlarmModel], now: Date = Date()) -> BedsideSunrisePlan? {
        alarms
            .filter { $0.isEnabled && $0.isSunriseLightEnabled }
            .compactMap { alarm -> BedsideSunrisePlan? in
                guard let date = alarm.nextAlarmDate(after: now) else { return nil }
                let distance = date.timeIntervalSince(now)
                guard distance > 0, distance <= horizon else { return nil }
                return BedsideSunrisePlan(alarmId: alarm.id, alarmDate: date, durationMinutes: alarm.sunriseLightMinutes)
            }
            .min { $0.alarmDate < $1.alarmDate }
    }

    /// The nearest enabled alarm regardless of the light setting — lets the
    /// screen tell "your next alarm has the light off" from "no alarm".
    static func nextEnabledAlarm(from alarms: [AlarmModel], now: Date = Date()) -> AlarmModel? {
        alarms
            .filter(\.isEnabled)
            .compactMap { alarm -> (AlarmModel, Date)? in
                guard let date = alarm.nextAlarmDate(after: now),
                      date.timeIntervalSince(now) <= horizon else { return nil }
                return (alarm, date)
            }
            .min { $0.1 < $1.1 }?
            .0
    }
}

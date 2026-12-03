//
//  AlarmReliability.swift
//  soninho
//
//  Can the alarm be silenced? Answers it from what the system allows, so the
//  app says so instead of failing quietly. Pure so tests can pin every case.
//
//  What rings when Sunrise is NOT running (closed, killed, never opened):
//  - iOS 26+ with Alarms allowed: AlarmKit — loud through Silent and Focus.
//  - otherwise: the notification burst — muted by Silent mode and by a Focus
//    (Time Sensitive helps only if the Focus allows it), and nothing at all
//    if notifications are off.
//  While Sunrise is open or alive in the background, its own audio rings
//  through Silent and Focus on every iOS version.
//

import Foundation

// MARK: - Alarm Reliability
enum AlarmReliability: Equatable {
    /// AlarmKit owns the alarm: rings even with the app closed.
    case systemAlarm
    /// iOS 26+ but the user refused Alarms for Sunrise.
    case alarmKitDenied
    /// Older iOS: a closed Sunrise can only ring as a notification.
    case keepInBackground
    /// No AlarmKit and notifications off: rings only while the app runs.
    case notificationsOff

    // MARK: - Types
    enum AlarmKitState: Equatable {
        case unavailable, notDetermined, authorized, denied
    }

    // MARK: - Public Methods
    static func evaluate(alarmKit: AlarmKitState, notificationsAuthorized: Bool) -> AlarmReliability {
        switch alarmKit {
        case .authorized, .notDetermined:
            // notDetermined is asked when the alarm is scheduled.
            return .systemAlarm
        case .denied:
            return notificationsAuthorized ? .alarmKitDenied : .notificationsOff
        case .unavailable:
            return notificationsAuthorized ? .keepInBackground : .notificationsOff
        }
    }

    // MARK: - Computed Properties
    /// Whether the user should be told (and, for permissions, sent to Settings).
    var needsAttention: Bool { self != .systemAlarm }

    var opensSettings: Bool {
        self == .alarmKitDenied || self == .notificationsOff
    }

    /// The alarm still rings at full volume with the app closed.
    var ringsWhenClosed: Bool { self == .systemAlarm }
}

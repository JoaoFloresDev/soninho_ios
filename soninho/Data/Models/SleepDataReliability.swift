//
//  SleepDataReliability.swift
//  soninho
//
//  Whether a tracked night carries enough real signal to be shown as data and
//  counted in averages. A phone can only see movement (and sound): a night it
//  mostly missed, a night too short to stage, or a night with the phone off the
//  mattress produces numbers that look precise and mean nothing. Those nights
//  stay in the history, marked, and out of every average.
//

import Foundation

// MARK: - Sleep Data Reliability
enum SleepDataReliability: Equatable {
    case reliable
    case limited(Reason)

    // MARK: - Reason
    enum Reason: Equatable {
        /// No observed minute at all.
        case unmeasured
        /// Recorded before stage detection existed (one flat span).
        case legacy
        /// Too short to contain sleep cycles.
        case tooShort
        /// The app was not observing for most of the night.
        case mostlyMissed
        /// Almost no movement: the phone was not coupled to the sleeper.
        case noMovement

        var localizedExplanation: String {
            switch self {
            case .unmeasured: return String(localized: "stats_limited_reason_unmeasured")
            case .legacy: return String(localized: "stats_limited_reason_legacy")
            case .tooShort: return String(localized: "stats_limited_reason_short")
            case .mostlyMissed: return String(localized: "stats_limited_reason_gaps")
            case .noMovement: return String(localized: "stats_limited_reason_still")
            }
        }
    }

    // MARK: - Computed Properties
    var isReliable: Bool {
        self == .reliable
    }

    var reason: Reason? {
        if case .limited(let reason) = self { return reason }
        return nil
    }
}

// MARK: - Sleep Record + Reliability
extension SleepRecord {

    // MARK: - Constants
    enum ReliabilityThreshold {
        /// Shorter than this there are not even two sleep cycles to stage.
        static let minimumDuration: TimeInterval = 3 * 3600
        /// Share of the night the app must have actually observed.
        static let minimumObservedFraction = 0.6
        /// A sleeper on the same mattress as the phone produces several
        /// movement events per hour (turns, twitches). Below one per hour the
        /// phone was on a nightstand or otherwise not feeling the bed.
        static let minimumEventsPerHour = 1.0
        /// Fallback for records without an event count: an engine night with
        /// the phone on the bed always carries light/awake minutes around its
        /// events; under this share it was one unbroken stillness run.
        static let minimumLightOrAwakeFraction = 0.05
    }

    // MARK: - Computed Properties
    var reliability: SleepDataReliability {
        if engineVersion == nil { return .limited(.legacy) }
        guard !phases.isEmpty, observedDuration > 0 else { return .limited(.unmeasured) }
        if totalDuration < ReliabilityThreshold.minimumDuration { return .limited(.tooShort) }

        let observedFraction = totalDuration > 0 ? observedDuration / totalDuration : 0
        if observedFraction < ReliabilityThreshold.minimumObservedFraction { return .limited(.mostlyMissed) }

        let observedHours = observedDuration / 3600
        if let movementEvents {
            if Double(movementEvents) / max(observedHours, 0.01) < ReliabilityThreshold.minimumEventsPerHour {
                return .limited(.noMovement)
            }
        } else {
            let lightOrAwake = (lightSleepDuration + awakeDuration) / observedDuration
            if lightOrAwake < ReliabilityThreshold.minimumLightOrAwakeFraction {
                return .limited(.noMovement)
            }
        }
        return .reliable
    }

    /// Share of a phase over the minutes the app actually observed — a gap is
    /// unknown, not "less deep sleep".
    func observedShare(of phase: SleepPhase) -> Double {
        guard observedDuration > 0 else { return 0 }
        let duration: TimeInterval
        switch phase {
        case .deep: duration = deepSleepDuration
        case .light: duration = lightSleepDuration
        case .rem: duration = remSleepDuration
        case .awake: duration = awakeDuration
        }
        return duration / observedDuration
    }
}

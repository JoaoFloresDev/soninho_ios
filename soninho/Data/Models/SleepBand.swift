//
//  SleepBand.swift
//  soninho
//
//  What the report shows instead of "deep / light / REM". A phone on the
//  mattress feels movement, not brain waves: the engine's "deep" is a
//  10-minute stillness run and its "REM" is a 90-minute clock, so naming
//  them as sleep stages told users something nobody measured. The bands say
//  exactly what was felt: still, restless (you moved), awake.
//

import SwiftUI

// MARK: - Sleep Band
enum SleepBand: String, CaseIterable, Identifiable {
    case still
    case restless
    case awake

    var id: String { rawValue }

    // MARK: - Computed Properties
    var localizedName: String {
        switch self {
        case .still: return String(localized: "band_still")
        case .restless: return String(localized: "band_restless")
        case .awake: return String(localized: "sleep_phase_awake")
        }
    }

    var localizedDescription: String {
        switch self {
        case .still: return String(localized: "band_still_description")
        case .restless: return String(localized: "band_restless_description")
        case .awake: return String(localized: "stats_awake_description")
        }
    }

    var color: Color {
        switch self {
        case .still: return AppColors.deepSleep
        case .restless: return AppColors.lightSleep
        case .awake: return AppColors.awake
        }
    }

    var icon: String {
        switch self {
        case .still: return "moon.zzz.fill"
        case .restless: return "figure.wave"
        case .awake: return "sun.max.fill"
        }
    }

    /// Chart row, bottom to top.
    var chartValue: Int {
        switch self {
        case .still: return 1
        case .restless: return 2
        case .awake: return 3
        }
    }
}

// MARK: - Sleep Phase → Band
extension SleepPhase {
    /// The engine's "deep" and "REM" are both just stillness.
    var isStill: Bool { self == .deep || self == .rem }

    var band: SleepBand {
        switch self {
        case .deep, .rem: return .still
        case .light: return .restless
        case .awake: return .awake
        }
    }
}

// MARK: - Sleep Record Bands
extension SleepRecord {
    func duration(of band: SleepBand) -> TimeInterval {
        phases.filter { !$0.isMissingData && $0.phase.band == band }.reduce(0) { $0 + $1.duration }
    }

    /// Share of the OBSERVED night, like the scorer.
    func observedShare(ofBand band: SleepBand) -> Double {
        guard observedDuration > 0 else { return 0 }
        return duration(of: band) / observedDuration
    }

    /// Separate stretches awake during the night.
    var awakenings: Int {
        SleepQualityScorer.awakeningCount(in: phases)
    }
}

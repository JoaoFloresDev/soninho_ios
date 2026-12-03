//
//  SleepRecord.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import Foundation
import SwiftUI

// MARK: - Sleep Phase
enum SleepPhase: String, Codable, CaseIterable {
    case awake = "awake"
    case light = "light"
    case deep = "deep"
    case rem = "rem"

    // MARK: - Properties
    var displayName: String {
        switch self {
        case .awake: return "Awake"
        case .light: return "Light Sleep"
        case .deep: return "Deep Sleep"
        case .rem: return "REM"
        }
    }

    var localizedName: String {
        switch self {
        case .awake: return String(localized: "sleep_phase_awake")
        case .light: return String(localized: "sleep_phase_light")
        case .deep: return String(localized: "sleep_phase_deep")
        case .rem: return String(localized: "sleep_phase_rem")
        }
    }

    var color: Color {
        switch self {
        case .awake: return AppColors.awake
        case .light: return AppColors.lightSleep
        case .deep: return AppColors.deepSleep
        case .rem: return AppColors.remSleep
        }
    }

    var icon: String {
        switch self {
        case .awake: return "sun.max.fill"
        case .light: return "moon.fill"
        case .deep: return "moon.zzz.fill"
        case .rem: return "sparkles"
        }
    }
}

// MARK: - Sleep Quality
enum SleepQuality: String, Codable, CaseIterable {
    case excellent = "excellent"
    case good = "good"
    case fair = "fair"
    case poor = "poor"

    // MARK: - Init from Score
    init(score: Int) {
        switch score {
        case 85...100:
            self = .excellent
        case 70..<85:
            self = .good
        case 50..<70:
            self = .fair
        default:
            self = .poor
        }
    }

    // MARK: - Properties
    var displayName: String {
        switch self {
        case .excellent: return "Excellent"
        case .good: return "Good"
        case .fair: return "Fair"
        case .poor: return "Poor"
        }
    }

    var localizedName: String {
        switch self {
        case .excellent: return String(localized: "sleep_quality_excellent")
        case .good: return String(localized: "sleep_quality_good")
        case .fair: return String(localized: "sleep_quality_fair")
        case .poor: return String(localized: "sleep_quality_poor")
        }
    }

    var color: Color {
        switch self {
        case .excellent: return AppColors.success
        case .good: return AppColors.primary
        case .fair: return AppColors.warning
        case .poor: return AppColors.error
        }
    }

    var icon: String {
        switch self {
        case .excellent: return "star.fill"
        case .good: return "hand.thumbsup.fill"
        case .fair: return "hand.raised.fill"
        case .poor: return "exclamationmark.triangle.fill"
        }
    }

    var emoji: String {
        switch self {
        case .excellent: return "🌟"
        case .good: return "😊"
        case .fair: return "😐"
        case .poor: return "😔"
        }
    }
}

// MARK: - Sleep Phase Data
struct SleepPhaseData: Codable, Identifiable {
    let id: UUID
    let phase: SleepPhase
    let startTime: Date
    let endTime: Date
    /// True when the app was NOT observing during this span (process dead,
    /// sensor starved). Optional so records saved before the field existed
    /// keep decoding — nil means "observed", like every old span.
    let isGap: Bool?

    // MARK: - Computed Properties
    var duration: TimeInterval {
        endTime.timeIntervalSince(startTime)
    }

    var durationMinutes: Int {
        Int(duration / 60)
    }

    /// Whether this span is a hole in the data rather than staged sleep.
    var isMissingData: Bool {
        isGap == true
    }

    // MARK: - Init
    init(id: UUID = UUID(), phase: SleepPhase, startTime: Date, endTime: Date, isGap: Bool? = nil) {
        self.id = id
        self.phase = phase
        self.startTime = startTime
        self.endTime = endTime
        self.isGap = isGap
    }
}

// MARK: - Sleep Record
struct SleepRecord: Codable, Identifiable {
    /// Version stamped on records produced by the event-based staging engine
    /// (2026-09). Older records (nil) carry a single flat light span and a
    /// score from a different algorithm — statistics must not mix the two.
    static let currentEngineVersion = 2

    let id: UUID
    let startTime: Date
    let endTime: Date
    let phases: [SleepPhaseData]
    /// The score saved with the record. Only shown for records without
    /// staged phases (legacy); everything else is rescored on read so every
    /// night in the history follows the same, current rules.
    let storedScore: Int
    let notes: String?
    let createdAt: Date
    /// nil on records saved before the staging rewrite.
    let engineVersion: Int?
    /// Movement events the engine saw over the night. nil on records saved
    /// before 2026-10 (reliability then falls back to the phase shape).
    let movementEvents: Int?

    // MARK: - Computed Properties
    var totalDuration: TimeInterval {
        endTime.timeIntervalSince(startTime)
    }

    var totalHours: Double {
        totalDuration / 3600
    }

    var durationString: String {
        Date.durationString(from: startTime, to: endTime)
    }

    /// Score 0-100 by the current `SleepQualityScorer`.
    var qualityScore: Int {
        guard engineVersion != nil, !phases.isEmpty else { return storedScore }
        return SleepQualityScorer.score(phases: phases, totalDuration: totalDuration)
    }

    var quality: SleepQuality {
        SleepQuality(score: qualityScore)
    }

    var deepSleepDuration: TimeInterval {
        phases.filter { $0.phase == .deep && !$0.isMissingData }.reduce(0) { $0 + $1.duration }
    }

    var lightSleepDuration: TimeInterval {
        phases.filter { $0.phase == .light && !$0.isMissingData }.reduce(0) { $0 + $1.duration }
    }

    var remSleepDuration: TimeInterval {
        phases.filter { $0.phase == .rem && !$0.isMissingData }.reduce(0) { $0 + $1.duration }
    }

    var awakeDuration: TimeInterval {
        phases.filter { $0.phase == .awake && !$0.isMissingData }.reduce(0) { $0 + $1.duration }
    }

    /// Minutes the app was NOT observing (process dead, sensor starved).
    var gapDuration: TimeInterval {
        phases.filter { $0.isMissingData }.reduce(0) { $0 + $1.duration }
    }

    /// The part of the night the app actually watched.
    var observedDuration: TimeInterval {
        max(0, totalDuration - gapDuration)
    }

    /// Time actually asleep among the OBSERVED minutes — a gap is unknown,
    /// not sleep. The single source both analysis cards read (they used to
    /// derive it independently and disagree on the same screen).
    var timeAsleep: TimeInterval {
        max(0, observedDuration - awakeDuration)
    }

    /// Sleep efficiency over the observed night, 0-1.
    var efficiency: Double {
        guard observedDuration > 0 else { return 0 }
        return timeAsleep / observedDuration
    }

    /// Over the OBSERVED minutes, like the scorer — a gap is unknown, not
    /// less deep sleep.
    var deepSleepPercentage: Double {
        observedShare(of: .deep) * 100
    }

    /// Over the OBSERVED minutes, like the scorer — a gap is unknown, not
    /// less light sleep.
    var lightSleepPercentage: Double {
        observedShare(of: .light) * 100
    }

    /// Over the OBSERVED minutes, like the scorer — a gap is unknown, not
    /// less rem sleep.
    var remSleepPercentage: Double {
        observedShare(of: .rem) * 100
    }

    var bedtimeHour: Int {
        startTime.hour
    }

    var wakeTimeHour: Int {
        endTime.hour
    }

    // MARK: - Init
    init(
        id: UUID = UUID(),
        startTime: Date,
        endTime: Date,
        phases: [SleepPhaseData] = [],
        qualityScore: Int,
        notes: String? = nil,
        createdAt: Date = Date(),
        engineVersion: Int? = SleepRecord.currentEngineVersion,
        movementEvents: Int? = nil
    ) {
        self.id = id
        self.startTime = startTime
        self.endTime = endTime
        self.phases = phases
        self.storedScore = qualityScore
        self.notes = notes
        self.createdAt = createdAt
        self.engineVersion = engineVersion
        self.movementEvents = movementEvents
    }

    // MARK: - Codable
    /// The stored key stays "qualityScore" so saved nights keep decoding.
    private enum CodingKeys: String, CodingKey {
        case id, startTime, endTime, phases
        case storedScore = "qualityScore"
        case notes, createdAt, engineVersion, movementEvents
    }
}

// MARK: - Sleep Statistics
struct SleepStatistics {
    let records: [SleepRecord]

    // MARK: - Computed Properties

    /// Nights with enough real signal to count (see `SleepDataReliability`):
    /// a night the phone mostly missed, a nap, a phone on the nightstand or a
    /// pre-rewrite flat record would each shift the averages with numbers
    /// nobody measured. They stay in the history, marked, and out of here.
    var reliableRecords: [SleepRecord] {
        records.filter { $0.reliability.isReliable }
    }

    /// How many nights in the period were left out of the averages.
    var excludedCount: Int {
        records.count - reliableRecords.count
    }

    /// Kept for the trend and the phase averages (same set as
    /// `reliableRecords`, which already excludes pre-rewrite records).
    var structuredRecords: [SleepRecord] {
        reliableRecords
    }

    /// Records long enough to be nights — a nap must not shift "average
    /// bedtime" by hours. Bed and wake times are real even when the sensor
    /// was not, so this uses every night of 3 h or more.
    private var scheduleRecords: [SleepRecord] {
        records.filter { $0.totalDuration >= 3 * 3600 }
    }

    var averageDuration: TimeInterval {
        let counted = reliableRecords
        guard !counted.isEmpty else { return 0 }
        let total = counted.reduce(0) { $0 + $1.totalDuration }
        return total / Double(counted.count)
    }

    var averageQualityScore: Int {
        let counted = reliableRecords
        guard !counted.isEmpty else { return 0 }
        let total = counted.reduce(0) { $0 + $1.qualityScore }
        return total / counted.count
    }

    var averageDeepSleep: TimeInterval {
        guard !structuredRecords.isEmpty else { return 0 }
        let total = structuredRecords.reduce(0) { $0 + $1.deepSleepDuration }
        return total / Double(structuredRecords.count)
    }

    var averageLightSleep: TimeInterval {
        guard !structuredRecords.isEmpty else { return 0 }
        let total = structuredRecords.reduce(0) { $0 + $1.lightSleepDuration }
        return total / Double(structuredRecords.count)
    }

    var averageRemSleep: TimeInterval {
        guard !structuredRecords.isEmpty else { return 0 }
        let total = structuredRecords.reduce(0) { $0 + $1.remSleepDuration }
        return total / Double(structuredRecords.count)
    }

    /// Average still sleep (the engine's "deep" + "REM", both stillness).
    var averageStillSleep: TimeInterval {
        guard !structuredRecords.isEmpty else { return 0 }
        let total = structuredRecords.reduce(0) { $0 + $1.duration(of: .still) }
        return total / Double(structuredRecords.count)
    }

    var averageAwake: TimeInterval {
        guard !structuredRecords.isEmpty else { return 0 }
        let total = structuredRecords.reduce(0) { $0 + $1.awakeDuration }
        return total / Double(structuredRecords.count)
    }

    var averageBedtime: Date? {
        Self.circularMeanTime(of: scheduleRecords.map(\.startTime))
    }

    var averageWakeTime: Date? {
        Self.circularMeanTime(of: scheduleRecords.map(\.endTime))
    }

    /// nil until enough same-engine nights exist to compare halves — a chip
    /// rendered from too little data presents an unavailable assessment as a
    /// finding.
    var sleepTrend: SleepTrend? {
        let comparable = structuredRecords
        guard comparable.count >= 10 else { return nil }

        let half = comparable.count / 2
        let recentRecords = Array(comparable.prefix(half))
        let olderRecords = Array(comparable.suffix(comparable.count - half))

        guard recentRecords.count >= 3, !olderRecords.isEmpty else { return nil }

        let recentAvg = recentRecords.reduce(0) { $0 + $1.qualityScore } / recentRecords.count
        let olderAvg = olderRecords.reduce(0) { $0 + $1.qualityScore } / olderRecords.count

        let difference = recentAvg - olderAvg

        if difference > 5 {
            return .improving
        } else if difference < -5 {
            return .declining
        } else {
            return .stable
        }
    }

    // MARK: - Private Methods

    /// Mean of times-of-day on the clock face (circular mean): 23:50 and
    /// 00:10 average to 00:00, not to noon. The old linear mean produced
    /// exactly that noon for wake times around midnight.
    private static func circularMeanTime(of dates: [Date]) -> Date? {
        guard !dates.isEmpty else { return nil }

        let calendar = Calendar.current
        var x = 0.0
        var y = 0.0
        for date in dates {
            let minutes = calendar.component(.hour, from: date) * 60 + calendar.component(.minute, from: date)
            let angle = Double(minutes) / (24 * 60) * 2 * .pi
            x += Foundation.cos(angle)
            y += Foundation.sin(angle)
        }
        guard abs(x) > 1e-9 || abs(y) > 1e-9 else { return nil }

        var angle = atan2(y, x)
        if angle < 0 { angle += 2 * .pi }
        let meanMinutes = Int((angle / (2 * .pi) * 24 * 60).rounded()) % (24 * 60)

        return calendar.date(bySettingHour: meanMinutes / 60, minute: meanMinutes % 60, second: 0, of: Date())
    }
}

// MARK: - Sleep Trend
enum SleepTrend {
    case improving
    case stable
    case declining

    var icon: String {
        switch self {
        case .improving: return "arrow.up.right"
        case .stable: return "arrow.right"
        case .declining: return "arrow.down.right"
        }
    }

    var color: Color {
        switch self {
        case .improving: return AppColors.success
        case .stable: return AppColors.primary
        case .declining: return AppColors.error
        }
    }

    var localizedDescription: String {
        switch self {
        case .improving: return String(localized: "sleep_trend_improving")
        case .stable: return String(localized: "sleep_trend_stable")
        case .declining: return String(localized: "sleep_trend_declining")
        }
    }
}
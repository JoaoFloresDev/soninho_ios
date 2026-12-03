//
//  SleepQualityScorer.swift
//  soninho
//

import Foundation

// MARK: - Sleep Quality Scorer
/// Scores a night 0-100 from what a phone on the mattress can actually feel:
/// how long you slept, how much of it you were awake, how often you woke up
/// and how still you lay. Pure so the test harness can pin it.
///
/// It used to reward "15-25% deep" and "15-25% REM". The engine has no deep
/// or REM signal — "deep" is any 10-minute stillness run and "REM" is a
/// 90-minute clock (SleepStagingEngine) — so the bands rewarded a pattern of
/// movement, and a restless night scored above a calm one (harness:
/// tools/sleep-harness/engine). Now stillness only ever helps, and a night
/// that is implausibly still (the phone was not on the bed) is capped.
enum SleepQualityScorer {

    // MARK: - Constants
    enum Weights {
        static let duration = 25.0
        static let efficiency = 20.0
        static let awakenings = 15.0
        static let calm = 40.0
    }

    /// Share of sleep spent still at which the calm part is full.
    static let fullCalmShare = 0.5
    /// Nobody lies perfectly still this long; a run like that means the
    /// phone could not feel the sleeper.
    static let implausibleStillMinutes = 180.0
    static let implausibleStillCap = 60
    /// Awake share of the observed night that counts as "settled".
    static let awakeOptimalFraction = 0.03

    // MARK: - Public Methods

    /// Quality score 0-100. Gap spans (minutes the app was not observing)
    /// count toward nothing.
    static func score(phases: [SleepPhaseData], totalDuration: TimeInterval) -> Int {
        guard totalDuration > 0, !phases.isEmpty else { return 50 }

        let observedSpans = phases.filter { !$0.isMissingData }
        let observed = observedSpans.reduce(0.0) { $0 + $1.duration }
        guard observed > 0 else { return 50 }

        let awake = observedSpans.filter { $0.phase == .awake }.reduce(0.0) { $0 + $1.duration }
        let asleep = max(0, observed - awake)
        let still = observedSpans.filter(\.phase.isStill).reduce(0.0) { $0 + $1.duration }

        var score = durationPoints(hours: totalDuration / 3600)
        score += efficiencyPoints(asleep / observed)
        score += awakeningPoints(awakeningCount(in: phases))
        let calmShare = asleep > 0 ? still / asleep : 0
        score += Weights.calm * min(1, calmShare / fullCalmShare)

        var result = Int(score.rounded())
        if longestStillRunMinutes(in: phases) >= implausibleStillMinutes {
            result = min(result, implausibleStillCap)
        }
        return min(100, max(0, result))
    }

    /// Separate stretches awake (a gap ends a stretch but is not one).
    static func awakeningCount(in phases: [SleepPhaseData]) -> Int {
        var count = 0
        var inAwake = false
        for span in phases.sorted(by: { $0.startTime < $1.startTime }) {
            let awake = !span.isMissingData && span.phase == .awake
            if awake && !inAwake { count += 1 }
            inAwake = awake
        }
        return count
    }

    // MARK: - Private Methods
    private static func durationPoints(hours: Double) -> Double {
        switch hours {
        case 7...9: return Weights.duration
        case 6..<7, 9...10: return Weights.duration * 0.72
        case 5..<6: return Weights.duration * 0.4
        case 3..<5: return Weights.duration * 0.16
        default: return 0
        }
    }

    private static func efficiencyPoints(_ efficiency: Double) -> Double {
        switch efficiency {
        case 0.92...: return Weights.efficiency
        case 0.85..<0.92: return Weights.efficiency * 0.8
        case 0.75..<0.85: return Weights.efficiency * 0.5
        case 0.6..<0.75: return Weights.efficiency * 0.2
        default: return 0
        }
    }

    private static func awakeningPoints(_ count: Int) -> Double {
        switch count {
        case 0...1: return Weights.awakenings
        case 2...3: return Weights.awakenings * 0.67
        case 4...6: return Weights.awakenings * 0.33
        default: return 0
        }
    }

    /// Longest unbroken still stretch (deep + REM labels are both just
    /// "no movement" to the engine).
    private static func longestStillRunMinutes(in phases: [SleepPhaseData]) -> Double {
        var longest = 0.0
        var current = 0.0
        for span in phases.sorted(by: { $0.startTime < $1.startTime }) {
            if !span.isMissingData && span.phase.isStill {
                current += span.duration
                longest = max(longest, current)
            } else {
                current = 0
            }
        }
        return longest / 60
    }
}

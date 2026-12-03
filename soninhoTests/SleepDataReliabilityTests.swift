//
//  SleepDataReliabilityTests.swift
//  soninhoTests
//
//  Pins the statistics cut: a night with too little real signal (not measured,
//  legacy flat record, under 3 h, mostly missed, or phone off the mattress)
//  stays in the history but out of every average — the complaint it answers
//  is "the statistics are not accurate".
//

import Foundation
import Testing
@testable import soninho

// MARK: - Reliability
struct SleepDataReliabilityTests {

    private let start = SyntheticNight.sessionStart

    /// A mattress night: alternating light/deep/REM/awake spans for `hours`.
    private func mattressNight(hours: Double = 8, events: Int? = 40, daysAgo: Int = 0, score: Int = 80) -> SleepRecord {
        let nightStart = start.addingTimeInterval(Double(-daysAgo) * 86400)
        let end = nightStart.addingTimeInterval(hours * 3600)
        let pattern: [(SleepPhase, Double)] = [(.light, 25), (.deep, 30), (.light, 20), (.rem, 20), (.awake, 5)]
        var phases: [SleepPhaseData] = []
        var cursor = nightStart
        var index = 0
        while cursor < end {
            let step = pattern[index % pattern.count]
            let next = min(end, cursor.addingTimeInterval(step.1 * 60))
            phases.append(SleepPhaseData(phase: step.0, startTime: cursor, endTime: next))
            cursor = next
            index += 1
        }
        return SleepRecord(startTime: nightStart, endTime: end, phases: phases, qualityScore: score, movementEvents: events)
    }

    /// The nightstand signature: one unbroken stillness run staged deep/REM.
    private func nightstandNight(events: Int? = 0, daysAgo: Int = 0) -> SleepRecord {
        let nightStart = start.addingTimeInterval(Double(-daysAgo) * 86400)
        let phases = [
            SleepPhaseData(phase: .light, startTime: nightStart, endTime: nightStart.addingTimeInterval(3 * 60)),
            SleepPhaseData(phase: .deep, startTime: nightStart.addingTimeInterval(3 * 60), endTime: nightStart.addingTimeInterval(5 * 3600)),
            SleepPhaseData(phase: .rem, startTime: nightStart.addingTimeInterval(5 * 3600), endTime: nightStart.addingTimeInterval(7 * 3600)),
        ]
        return SleepRecord(startTime: nightStart, endTime: nightStart.addingTimeInterval(7 * 3600),
                           phases: phases, qualityScore: 62, movementEvents: events)
    }

    @Test func mattressNightIsReliable() {
        #expect(mattressNight().reliability == .reliable)
    }

    @Test func unmeasuredNightIsLimited() {
        let record = SleepRecord(startTime: start, endTime: start.addingTimeInterval(8 * 3600), phases: [], qualityScore: 50)
        #expect(record.reliability == .limited(.unmeasured))
    }

    @Test func legacyNightIsLimited() {
        let record = SleepRecord(
            startTime: start, endTime: start.addingTimeInterval(8 * 3600),
            phases: [SleepPhaseData(phase: .light, startTime: start, endTime: start.addingTimeInterval(8 * 3600))],
            qualityScore: 70, engineVersion: nil
        )
        #expect(record.reliability == .limited(.legacy))
    }

    @Test func napIsTooShort() {
        #expect(mattressNight(hours: 2.5).reliability == .limited(.tooShort))
        #expect(mattressNight(hours: 3.0).reliability == .reliable)
    }

    @Test func mostlyMissedNightIsLimited() {
        // 8 h in bed, 5 h of it a gap: only 37% observed.
        let gapStart = start.addingTimeInterval(3 * 3600)
        let phases = mattressNight(hours: 3).phases + [
            SleepPhaseData(phase: .light, startTime: gapStart, endTime: gapStart.addingTimeInterval(5 * 3600), isGap: true)
        ]
        let record = SleepRecord(startTime: start, endTime: start.addingTimeInterval(8 * 3600),
                                 phases: phases, qualityScore: 70, movementEvents: 15)
        #expect(record.reliability == .limited(.mostlyMissed))
    }

    @Test func phoneOnNightstandIsLimitedByEventCount() {
        #expect(nightstandNight(events: 0).reliability == .limited(.noMovement))
        // Six events in 7 h is under one per hour.
        #expect(nightstandNight(events: 6).reliability == .limited(.noMovement))
        #expect(mattressNight(hours: 7, events: 7).reliability == .reliable)
    }

    @Test func phoneOnNightstandIsLimitedByShapeWhenCountIsMissing() {
        // Records saved before the event count existed fall back to the phase
        // shape: almost no light/awake minutes = one unbroken stillness run.
        #expect(nightstandNight(events: nil).reliability == .limited(.noMovement))
        #expect(mattressNight(events: nil).reliability == .reliable)
    }

    @Test func percentagesUseObservedMinutes() {
        let record = mattressNight()
        let total = record.deepSleepPercentage + record.lightSleepPercentage + record.remSleepPercentage
            + record.observedShare(of: .awake) * 100
        #expect(abs(total - 100) < 0.5)
    }
}

// MARK: - Statistics Cut
struct SleepStatisticsReliabilityTests {

    private let start = SyntheticNight.sessionStart

    private func night(daysAgo: Int, hours: Double, events: Int?, score: Int, flat: Bool = false) -> SleepRecord {
        let nightStart = start.addingTimeInterval(Double(-daysAgo) * 86400)
        let end = nightStart.addingTimeInterval(hours * 3600)
        let phases: [SleepPhaseData]
        if flat {
            phases = [SleepPhaseData(phase: .deep, startTime: nightStart, endTime: end)]
        } else {
            let half = nightStart.addingTimeInterval(hours * 1800)
            phases = [
                SleepPhaseData(phase: .light, startTime: nightStart, endTime: half),
                SleepPhaseData(phase: .deep, startTime: half, endTime: end),
            ]
        }
        return SleepRecord(startTime: nightStart, endTime: end, phases: phases, qualityScore: score, movementEvents: events)
    }

    @Test func limitedNightsStayOutOfAverages() {
        let good1 = night(daysAgo: 1, hours: 8, events: 40, score: 80)
        let good2 = night(daysAgo: 2, hours: 7, events: 35, score: 70)
        let nightstand = night(daysAgo: 3, hours: 9, events: 0, score: 95, flat: true)
        let nap = night(daysAgo: 4, hours: 1, events: 5, score: 20)

        let stats = SleepStatistics(records: [good1, good2, nightstand, nap])
        #expect(stats.reliableRecords.count == 2)
        #expect(stats.excludedCount == 2)
        // Scores are recomputed from the phases (the stored value is legacy),
        // so the average is over the two reliable nights' own scores.
        #expect(stats.averageQualityScore == (good1.qualityScore + good2.qualityScore) / 2)
        #expect(stats.averageQualityScore != (good1.qualityScore + good2.qualityScore + nightstand.qualityScore) / 3
                || nightstand.qualityScore == stats.averageQualityScore)
        #expect(abs(stats.averageDuration - 7.5 * 3600) < 1)
        // The nightstand's 9 h of "deep" must not leak into the deep average.
        #expect(abs(stats.averageDeepSleep - 3.75 * 3600) < 1)
    }

    @Test func noReliableNightMeansNoAverages() {
        let stats = SleepStatistics(records: [night(daysAgo: 1, hours: 8, events: 0, score: 90, flat: true)])
        #expect(stats.reliableRecords.isEmpty)
        #expect(stats.averageQualityScore == 0)
        #expect(stats.averageDuration == 0)
        #expect(stats.sleepTrend == nil)
    }

    @Test func bedtimesStillUseEveryFullNight() {
        // The clock times are real even when the sensor was not.
        let nightstand = night(daysAgo: 1, hours: 8, events: 0, score: 90, flat: true)
        let stats = SleepStatistics(records: [nightstand])
        #expect(stats.averageBedtime != nil)
    }
}

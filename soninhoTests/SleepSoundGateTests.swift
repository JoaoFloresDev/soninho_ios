//
//  SleepSoundGateTests.swift
//  soninhoTests
//
//  Pins the microphone gate: quiet events above the bedroom's own floor get
//  classified (the old fixed -42 dBFS gate dropped them all), the steady hum
//  of the room does not keep the classifier busy, and loud sounds always pass.
//

import Foundation
import Testing
@testable import soninho

// MARK: - Sleep Sound Gate
struct SleepSoundGateTests {

    /// Settles the gate on a steady room floor (≈ 90 s of buffers).
    private func settled(at floor: Double) -> SleepSoundGate {
        var gate = SleepSoundGate()
        for _ in 0..<600 { _ = gate.shouldAnalyze(decibels: floor) }
        return gate
    }

    @Test func quietSnoreAboveTheRoomIsClassified() {
        var gate = settled(at: -72)
        // A snore at about -58 dBFS: far under the old -42 gate.
        let passed = gate.shouldAnalyze(decibels: -58)
        #expect(passed)
    }

    @Test func steadyRoomHumIsNotClassified() {
        var gate = settled(at: -55)
        let passed = gate.shouldAnalyze(decibels: -54)
        #expect(!passed)
    }

    @Test func microphoneSelfNoiseNeverPasses() {
        var gate = settled(at: -100)
        let passed = gate.shouldAnalyze(decibels: -80)
        #expect(!passed)
    }

    @Test func loudSoundsAlwaysPass() {
        var gate = settled(at: -30)
        let passed = gate.shouldAnalyze(decibels: -40)
        #expect(passed)
    }

    @Test func oneMinuteOfSnoringDoesNotRaiseTheFloorOverItself() {
        var gate = settled(at: -72)
        var passed = 0
        // 60 s of buffers (~350) alternating snore and pause.
        for index in 0..<350 {
            if gate.shouldAnalyze(decibels: index % 20 < 8 ? -58 : -72), index % 20 < 8 { passed += 1 }
        }
        #expect(passed >= 130)
    }
}

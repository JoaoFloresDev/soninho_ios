//
//  SleepSoundGate.swift
//  soninho
//
//  Decides which microphone buffers are worth classifying (snoring, speech…).
//
//  The old gate was a fixed -42 dBFS, written as if it were -42 dB SPL. On an
//  iPhone microphone (0 dBFS ≈ 120 dB SPL) a snore at a metre (45-60 dB SPL)
//  lands around -75 to -60 dBFS and talking around -65 to -50 dBFS, so the
//  classifier almost never ran: the harness (tools/sleep-harness) shows real
//  speech recognised in 100% of windows at -50 dBFS with no gate and 0% with
//  the old one. This gate follows the room instead: it passes anything a few
//  dB above the bedroom's own steady floor (a fan raises the floor, so its
//  hum does not keep the classifier busy all night) and anything loud.
//  Pure, so tests pin it.
//

import Foundation

// MARK: - Sleep Sound Gate
struct SleepSoundGate {

    // MARK: - Constants
    enum Tuning {
        /// How far above the room's floor a buffer must be to be classified.
        static let marginDecibels: Double = 8
        /// Never classify below this — the microphone's own self-noise.
        static let absoluteMinimumDecibels: Double = -75
        /// Always classify above this (the old fixed gate).
        static let alwaysDecibels: Double = -42
        /// Floor follows quieter buffers quickly and louder ones slowly
        /// (per ~170 ms buffer: ~1.5 min to rise, so a snoring minute does not
        /// lift the floor over itself).
        static let fallRate: Double = 0.2
        static let riseRate: Double = 0.002
        static let initialFloorDecibels: Double = -60
    }

    // MARK: - Properties
    private(set) var floorDecibels = Tuning.initialFloorDecibels

    // MARK: - Public Methods

    /// Feeds one buffer's loudness (dBFS) and returns whether to classify it.
    mutating func shouldAnalyze(decibels rawDecibels: Double) -> Bool {
        let decibels = max(rawDecibels, -120)
        let threshold = max(Tuning.absoluteMinimumDecibels, floorDecibels + Tuning.marginDecibels)
        let pass = decibels >= Tuning.alwaysDecibels || decibels >= threshold

        let rate = decibels < floorDecibels ? Tuning.fallRate : Tuning.riseRate
        floorDecibels += (decibels - floorDecibels) * rate
        return pass
    }

    /// RMS of a buffer in dBFS (floored at -120).
    static func decibels(rms: Double) -> Double {
        20 * log10(max(rms, 1e-6))
    }
}

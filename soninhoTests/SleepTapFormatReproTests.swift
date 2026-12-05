//
//  SleepTapFormatReproTests.swift
//  soninhoTests
//
//  Repro of Crashlytics 688a28c0 (3 users, v1.3.0; same code in 1.5.0):
//  "Failed to create tap due to format mismatch, <AVAudioFormat 1 ch, 48000 Hz,
//  Float32>" in SleepSoundMonitor.startEngine -> installTap. Drives the REAL
//  start() -> startEngine() with the real AVAudioSession and input node; the only
//  injected value is the node's cached output format, set to a sample rate the
//  hardware is not delivering (what a route change leaves behind).
//  Needs the microphone permission on the simulator:
//  xcrun simctl privacy <udid> grant microphone com.gambitstudio.soninho
//

import AVFoundation
import Foundation
import Testing
@testable import soninho

// MARK: - Sleep Tap Format Repro
@MainActor
struct SleepTapFormatReproTests {

    @Test func staleCachedNodeFormatDoesNotCrashStart() async throws {
        // Same session setup startEngine does, so the hardware format is real.
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(
            .playAndRecord,
            mode: .default,
            options: [.defaultToSpeaker, .mixWithOthers, .allowBluetoothHFP]
        )
        try session.setActive(true)
        // Keep the probe engine alive: a temporary AVAudioEngine is released before
        // inputFormat(forBus:) runs and the call segfaults in AVAudioIONodeImpl::AUI().
        let probe = AVAudioEngine()
        let hardware = probe.inputNode.inputFormat(forBus: 0)
        try #require(hardware.sampleRate > 0, "simulator has no audio input")

        // A rate the hardware is NOT delivering (field: 48 kHz cached, HFP at 16 kHz).
        let staleRate: Double = abs(hardware.sampleRate - 48_000) < 1 ? 16_000 : 48_000
        let stale = try #require(AVAudioFormat(standardFormatWithSampleRate: staleRate, channels: 1))
        print("REPRO 688a28c0: hardware \(hardware) cached node format \(stale)")
        SleepSoundMonitor.debugReproCachedNodeFormat = stale
        defer { SleepSoundMonitor.debugReproCachedNodeFormat = nil }

        let monitor = SleepSoundMonitor()
        let granted = await withCheckedContinuation { continuation in
            monitor.start(promptIfNeeded: false) { continuation.resume(returning: $0) }
        }
        try #require(granted, "grant the microphone to com.gambitstudio.soninho on the simulator")

        // Field build: installTap raised the ObjC exception inside startEngine and the
        // process died before reaching this line. Fixed build: the start is skipped.
        print("REPRO 688a28c0: start returned, engine running = \(monitor.isRunning)")
        #expect(monitor.isRunning == false)
        monitor.stop()
    }
}

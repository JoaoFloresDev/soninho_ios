//
//  SleepAudioTapFormatTests.swift
//  soninhoTests
//
//  Pins the microphone tap guard (Crashlytics 688a28c0): the tap is installed
//  only when the hardware, the input node and the session agree on the
//  format; a mismatch (HFP headset at 16 kHz under a 48 kHz cached format)
//  skips the start instead of raising an uncatchable exception.
//

import Foundation
import Testing
@testable import soninho

// MARK: - Sleep Audio Tap Format
struct SleepAudioTapFormatTests {

    private typealias Snapshot = SleepAudioTapFormat.Snapshot

    private let mono48 = Snapshot(sampleRate: 48_000, channelCount: 1)
    private let mono16 = Snapshot(sampleRate: 16_000, channelCount: 1)

    private func decide(
        hardware: Snapshot,
        node: Snapshot? = nil,
        sessionRate: Double = 48_000,
        sessionChannels: Int = 1,
        inputAvailable: Bool = true
    ) -> SleepAudioTapFormat.Decision {
        SleepAudioTapFormat.decide(
            hardware: hardware,
            node: node ?? hardware,
            sessionSampleRate: sessionRate,
            sessionInputChannels: sessionChannels,
            isInputAvailable: inputAvailable
        )
    }

    @Test func agreeingFormatsInstallTheTap() {
        #expect(decide(hardware: mono48) == .install)
    }

    @Test func crashSignatureStaleNodeFormatIsSkipped() {
        // The live crash: tap built from a 48 kHz cached node format while the
        // Bluetooth HFP route delivers 16 kHz.
        let decision = decide(hardware: mono16, node: mono48, sessionRate: 16_000)
        #expect(decision == .skip(.staleNodeFormat))
    }

    @Test func sessionRateDifferentFromHardwareIsSkipped() {
        let decision = decide(hardware: mono48, sessionRate: 16_000)
        #expect(decision == .skip(.sessionSampleRateMismatch))
    }

    @Test func sessionChannelsDifferentFromHardwareIsSkipped() {
        let decision = decide(hardware: mono48, sessionChannels: 2)
        #expect(decision == .skip(.sessionChannelMismatch))
    }

    @Test func zeroFormatIsSkipped() {
        let empty = Snapshot(sampleRate: 0, channelCount: 0)
        #expect(decide(hardware: empty) == .skip(.invalidHardwareFormat))
        #expect(decide(hardware: mono48, node: empty) == .skip(.staleNodeFormat))
    }

    @Test func noInputRouteIsSkipped() {
        #expect(decide(hardware: mono48, inputAvailable: false) == .skip(.noInput))
    }

    @Test func unknownSessionValuesDoNotBlock() {
        #expect(decide(hardware: mono48, sessionRate: 0, sessionChannels: 0) == .install)
    }

    @Test func rateWithinToleranceIsTheSameFormat() {
        let decision = decide(hardware: mono48, sessionRate: 48_000.4)
        #expect(decision == .install)
    }

    @Test func routeChangeIsDetected() {
        #expect(SleepAudioTapFormat.hasChanged(installed: mono48, current: mono16))
        #expect(!SleepAudioTapFormat.hasChanged(installed: mono48, current: mono48))
        let lost = Snapshot(sampleRate: 0, channelCount: 0)
        #expect(SleepAudioTapFormat.hasChanged(installed: mono48, current: lost))
    }
}

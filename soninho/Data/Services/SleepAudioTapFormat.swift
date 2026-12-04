//
//  SleepAudioTapFormat.swift
//  soninho
//
//  Decides whether the overnight microphone tap can be installed right now.
//
//  AVAudioEngine raises an Objective-C exception ("Failed to create tap due to
//  format mismatch") when the tap's format differs from what the input
//  hardware is delivering — Swift cannot catch it, so the app died mid-night
//  (Crashlytics 688a28c0: 1 ch 48 kHz tap while the route had moved). It
//  happens when the session switched route or sample rate under us: a
//  Bluetooth HFP headset (8/16 kHz), AirPods connecting, a call ending. The
//  input node's cached output format can lag behind the hardware, so the
//  tap is installed only when the hardware format, the node format and the
//  session agree; otherwise the start is skipped and retried (configuration
//  change, or the monitor's watchdog a minute later). Pure, so tests pin it.
//

import Foundation

// MARK: - Sleep Audio Tap Format
enum SleepAudioTapFormat {

    // MARK: - Types

    /// The two numbers of an audio format that must agree for a tap.
    struct Snapshot: Equatable {
        let sampleRate: Double
        let channelCount: Int

        var isValid: Bool { sampleRate > 0 && channelCount > 0 }
    }

    enum SkipReason: String, Equatable {
        case noInput = "no_input"
        case invalidHardwareFormat = "invalid_hw_format"
        case staleNodeFormat = "stale_node_format"
        case sessionSampleRateMismatch = "session_rate_mismatch"
        case sessionChannelMismatch = "session_channel_mismatch"
    }

    enum Decision: Equatable {
        case install
        case skip(SkipReason)
    }

    // MARK: - Constants

    /// Sample rates are doubles from different APIs; anything closer than
    /// this is the same rate.
    static let sampleRateTolerance: Double = 1

    // MARK: - Public Methods

    /// Whether a tap in the `hardware` format can be installed on the input
    /// node now.
    /// - Parameters:
    ///   - hardware: the input node's `inputFormat(forBus: 0)` — what the
    ///     microphone delivers; this is the format the tap and the analyzer use.
    ///   - node: the input node's `outputFormat(forBus: 0)` — the engine's
    ///     cached view; a different rate means the graph is stale.
    ///   - sessionSampleRate: `AVAudioSession.sampleRate` (0 = unknown).
    ///   - sessionInputChannels: `AVAudioSession.inputNumberOfChannels` (0 = unknown).
    ///   - isInputAvailable: `AVAudioSession.isInputAvailable`.
    static func decide(
        hardware: Snapshot,
        node: Snapshot,
        sessionSampleRate: Double,
        sessionInputChannels: Int,
        isInputAvailable: Bool
    ) -> Decision {
        guard isInputAvailable else { return .skip(.noInput) }
        guard hardware.isValid else { return .skip(.invalidHardwareFormat) }
        guard node.isValid, sameFormat(hardware, node) else { return .skip(.staleNodeFormat) }
        if sessionSampleRate > 0, !sameRate(hardware.sampleRate, sessionSampleRate) {
            return .skip(.sessionSampleRateMismatch)
        }
        if sessionInputChannels > 0, hardware.channelCount != sessionInputChannels {
            return .skip(.sessionChannelMismatch)
        }
        return .install
    }

    /// Whether the hardware moved away from the format the running tap was
    /// installed with (route change) — the tap must then be rebuilt.
    static func hasChanged(installed: Snapshot, current: Snapshot) -> Bool {
        !sameFormat(installed, current)
    }

    // MARK: - Private Methods

    private static func sameFormat(_ lhs: Snapshot, _ rhs: Snapshot) -> Bool {
        sameRate(lhs.sampleRate, rhs.sampleRate) && lhs.channelCount == rhs.channelCount
    }

    private static func sameRate(_ lhs: Double, _ rhs: Double) -> Bool {
        abs(lhs - rhs) < sampleRateTolerance
    }
}

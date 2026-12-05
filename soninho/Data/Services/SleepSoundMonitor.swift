//
//  SleepSoundMonitor.swift
//  soninho
//

import Foundation
import AVFoundation
import SoundAnalysis

// MARK: - Sleep Sound Monitor
/// Listens to the night through the microphone: a live loudness level for the
/// UI, and Apple's built-in sound classifier for what the loudness IS.
///
/// The classifier matters because sound disambiguates movement: a person who
/// is snoring is asleep, however much they toss — so snoring vetoes a wake
/// call — while sustained speech or noise corroborates one. The model ships
/// inside iOS (SoundAnalysis, ~300 classes, milliseconds per window), so this
/// costs almost nothing on top of the audio engine the app already runs to
/// stay alive overnight.
///
/// The audio engine doubles as the keep-alive: an active input session is what
/// stops iOS suspending the app mid-night.
final class SleepSoundMonitor: NSObject {

    // MARK: - Constants
    private enum Tuning {
        /// Classifier window. Longer = fewer inferences = less battery.
        static let windowSeconds: Double = 2.0
        /// Confidence below this is ignored.
        static let confidence: Double = 0.6
        /// Sounds that mean the sleeper is asleep.
        static let sleepSounds: Set<String> = ["snoring", "breathing"]
        /// Sounds that mean someone is up and about.
        static let disturbanceSounds: Set<String> = [
            "speech", "male_speech", "female_speech", "child_speech",
            "conversation", "person_walking", "door", "door_slam",
        ]
        // Which buffers get classified: SleepSoundGate (follows the room's
        // floor; the old fixed −42 dBFS gate silenced nearly all real snoring).
    }

    // MARK: - Properties
    /// Live loudness 0 (silence) to 1, -60 dB mapped to 0.
    private(set) var soundLevel: Double = 0
    /// Whether the engine is actually running — the keep-alive health signal.
    /// Read from the engine itself: a phone call or another app taking the
    /// microphone stops it without telling us, and a stale flag kept the
    /// watchdog from ever restarting it (keep-alive lost for the night).
    var isRunning: Bool { engineStarted && audioEngine.isRunning }
    private var engineStarted = false
    /// Called on the main queue whenever the level changes meaningfully.
    var onLevel: ((Double) -> Void)?

    private let audioEngine = AVAudioEngine()

    // MARK: - DEBUG REPRO (crash:6758740138:sleep-tap-format) — REMOVE BEFORE MERGING
    /// Stands in for the input node's cached output format after the route or sample
    /// rate moved (HFP headset at 8/16 kHz, AirPods, call end) — the format the field
    /// build hands to installTap. nil = the real `outputFormat(forBus: 0)`.
    static var debugReproCachedNodeFormat: AVAudioFormat?
    private var analyzer: SNAudioStreamAnalyzer?
    private let analysisQueue = DispatchQueue(label: "com.gambitstudio.soninho.soundAnalysis", qos: .utility)

    /// Per-minute accumulators, mutated on the analysis queue.
    private var sleepSoundSeconds: Double = 0
    private var disturbanceSeconds: Double = 0
    private let accumulatorLock = NSLock()
    /// Mutated only on the audio tap's thread.
    private var gate = SleepSoundGate()

    // MARK: - Public Methods

    /// Asks for the microphone and starts listening. Reports whether the mic
    /// was granted — a denial must surface, not vanish: without the input
    /// session the app can be suspended mid-night and tracking dies with it.
    /// With `promptIfNeeded` false the system dialog never appears (a session
    /// the alarm started by itself must not wake the sleeper with a prompt);
    /// audio simply stays off unless permission already exists.
    func start(promptIfNeeded: Bool = true, completion: @escaping (Bool) -> Void) {
        let begin: (Bool) -> Void = { [weak self] granted in
            DispatchQueue.main.async {
                guard granted else {
                    completion(false)
                    return
                }
                self?.startEngine()
                completion(self?.isRunning == true)
            }
        }

        guard promptIfNeeded else {
            begin(Self.permissionAlreadyGranted)
            return
        }

        if #available(iOS 17.0, *) {
            AVAudioApplication.requestRecordPermission(completionHandler: begin)
        } else {
            AVAudioSession.sharedInstance().requestRecordPermission(begin)
        }
    }

    /// Whether the microphone is usable without showing the system prompt.
    private static var permissionAlreadyGranted: Bool {
        if #available(iOS 17.0, *) {
            return AVAudioApplication.shared.recordPermission == .granted
        }
        return AVAudioSession.sharedInstance().recordPermission == .granted
    }

    func stop() {
        guard engineStarted else { return }
        tearDown()
    }

    /// Drains the minute's accumulated classifications.
    func snapshotMinute() -> SoundMinute {
        accumulatorLock.lock()
        defer {
            sleepSoundSeconds = 0
            disturbanceSeconds = 0
            accumulatorLock.unlock()
        }
        return SoundMinute(
            sleepSoundSeconds: Int(sleepSoundSeconds.rounded()),
            disturbanceSeconds: Int(disturbanceSeconds.rounded())
        )
    }

    // MARK: - Private Methods

    private func startEngine() {
        guard !isRunning else { return }
        // Stopped behind our back (interruption): unwind the old tap first —
        // a second tap on the same bus is a crash.
        if engineStarted { tearDown() }

        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(
                .playAndRecord,
                mode: .default,
                options: [.defaultToSpeaker, .mixWithOthers, .allowBluetoothHFP]
            )
            try session.setActive(true)

            let input = audioEngine.inputNode
            // MARK: - DEBUG REPRO (crash:6758740138:sleep-tap-format) — REMOVE BEFORE MERGING
            let format = Self.debugReproCachedNodeFormat ?? input.outputFormat(forBus: 0)
            guard format.sampleRate > 0, format.channelCount > 0 else { return }

            gate = SleepSoundGate()
            let streamAnalyzer = SNAudioStreamAnalyzer(format: format)
            let request = try SNClassifySoundRequest(classifierIdentifier: .version1)
            request.windowDuration = CMTimeMakeWithSeconds(
                Tuning.windowSeconds,
                preferredTimescale: 48_000
            )
            // Default overlap (0.5) emits one result per HALF window, so each
            // credited windowSeconds double-counted — the snore veto tripped
            // at half its threshold.
            request.overlapFactor = 0
            try streamAnalyzer.add(request, withObserver: self)
            analyzer = streamAnalyzer

            input.installTap(onBus: 0, bufferSize: 8192, format: format) { [weak self] buffer, when in
                self?.process(buffer: buffer, at: when)
            }

            audioEngine.prepare()
            try audioEngine.start()
            engineStarted = true
        } catch {
            // A half-started engine must be fully unwound: the watchdog
            // retries once a minute, and installing a second tap on the same
            // bus is a crash.
            engineStarted = true
            tearDown()
        }
    }

    private func tearDown() {
        audioEngine.inputNode.removeTap(onBus: 0)
        audioEngine.stop()
        analyzer?.completeAnalysis()
        analyzer = nil
        engineStarted = false
        soundLevel = 0
    }

    private func process(buffer: AVAudioPCMBuffer, at when: AVAudioTime) {
        let decibels = Self.decibels(of: buffer)
        let level = max(0, (decibels + 60) / 60)

        DispatchQueue.main.async { [weak self] in
            self?.soundLevel = level
            self?.onLevel?(level)
        }

        // The room's steady hum needs no classifier — the gate saves the
        // battery for the hours nothing is happening.
        guard gate.shouldAnalyze(decibels: decibels), let analyzer else { return }
        analysisQueue.async {
            analyzer.analyze(buffer, atAudioFramePosition: when.sampleTime)
        }
    }

    /// RMS loudness of a buffer in dBFS (the UI level maps -60 dB → 0, 0 dB → 1).
    private static func decibels(of buffer: AVAudioPCMBuffer) -> Double {
        guard let data = buffer.floatChannelData?[0], buffer.frameLength > 0 else { return -120 }
        let frames = Int(buffer.frameLength)
        var sum: Float = 0
        for index in 0..<frames {
            let sample = data[index]
            sum += sample * sample
        }
        let rms = (sum / Float(frames)).squareRoot()
        return SleepSoundGate.decibels(rms: Double(rms))
    }
}

// MARK: - SNResultsObserving
extension SleepSoundMonitor: SNResultsObserving {

    func request(_ request: SNRequest, didProduce result: SNResult) {
        guard let classification = result as? SNClassificationResult else { return }

        let confident = classification.classifications.filter {
            $0.confidence >= Tuning.confidence
        }
        guard !confident.isEmpty else { return }

        var sleepy = 0.0
        var disturbed = 0.0
        for item in confident {
            if Tuning.sleepSounds.contains(item.identifier) {
                sleepy = Tuning.windowSeconds
            } else if Tuning.disturbanceSounds.contains(item.identifier) {
                disturbed = Tuning.windowSeconds
            }
        }
        guard sleepy > 0 || disturbed > 0 else { return }

        accumulatorLock.lock()
        sleepSoundSeconds += sleepy
        disturbanceSeconds += disturbed
        accumulatorLock.unlock()
    }

    func request(_ request: SNRequest, didFailWithError error: Error) {}
}

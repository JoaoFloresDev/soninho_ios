// Sleep-sound harness (macOS): renders procedural bedroom sounds and runs
// them through Apple's built-in sound classifier with the SAME settings as
// SleepSoundMonitor (2 s window, overlap 0, confidence 0.6, the app's class
// sets and its loudness gate of 0.30 = -42 dBFS per 8192-frame buffer).
// Nothing here ships in the app.
//
// Run: DEVELOPER_DIR="/Applications/Xcode 2.app/Contents/Developer" \
//      xcrun swiftc -O main.swift -o sound && ./sound

import AVFoundation
import Foundation
import SoundAnalysis

// MARK: - App Settings (mirror of SleepSoundMonitor.Tuning)
let windowSeconds = 2.0
let confidence = 0.6
let sleepSounds: Set<String> = ["snoring", "breathing"]
let disturbanceSounds: Set<String> = ["speech", "male_speech", "female_speech", "child_speech",
                                      "conversation", "person_walking", "door", "door_slam"]
let analysisGate = 0.30
let sampleRate = 48_000.0
let bufferFrames = 8192

// MARK: - Synthesis
struct RNG {
    var s: UInt64
    mutating func next() -> Double {
        s = s &* 6364136223846793005 &+ 1442695040888963407
        return Double((s >> 11) & 0xFFFFFFFFFFFF) / Double(0xFFFFFFFFFFFF)
    }
    mutating func gauss() -> Double {
        let a = max(next(), 1e-12), b = next()
        return (-2 * log(a)).squareRoot() * cos(2 * .pi * b)
    }
}

func onePole(_ x: [Double], cutoff: Double) -> [Double] {
    let a = exp(-2 * .pi * cutoff / sampleRate)
    var y = 0.0
    return x.map { y = (1 - a) * $0 + a * y; return y }
}

func normalize(_ x: [Double], rmsDB: Double) -> [Double] {
    let rms = (x.reduce(0) { $0 + $1 * $1 } / Double(x.count)).squareRoot()
    let g = pow(10, rmsDB / 20) / max(rms, 1e-12)
    return x.map { $0 * g }
}

let seconds = 60.0
let count = Int(seconds * sampleRate)

func silence() -> [Double] {
    var r = RNG(s: 1)
    return (0..<count).map { _ in r.gauss() * 1e-4 }   // -80 dBFS hiss
}

func whiteNoise() -> [Double] {
    var r = RNG(s: 2)
    return (0..<count).map { _ in r.gauss() }
}

func pinkishNoise() -> [Double] {
    onePole(whiteNoise(), cutoff: 400)   // fan / AC-like rumble
}

/// Snoring: ~1.4 s inhale bursts every ~4 s; a pulsed (soft-palate flutter
/// ~30 Hz) low tone 90-110 Hz with harmonics plus breathy noise, low-passed.
func snoring() -> [Double] {
    var r = RNG(s: 3)
    var out = [Double](repeating: 0, count: count)
    var t0 = 0.5
    while t0 < seconds - 2 {
        let dur = 1.2 + r.next() * 0.6
        let f0 = 90 + r.next() * 25
        let start = Int(t0 * sampleRate)
        for i in 0..<Int(dur * sampleRate) where start + i < count {
            let t = Double(i) / sampleRate
            let env = sin(.pi * t / dur)
            let flutter = 0.5 + 0.5 * sin(2 * .pi * 32 * t)
            var v = 0.0
            for h in 1...8 { v += sin(2 * .pi * f0 * Double(h) * t) / Double(h) }
            v = v * flutter + r.gauss() * 0.35
            out[start + i] += v * env
        }
        t0 += 3.5 + r.next()
    }
    return onePole(out, cutoff: 1200)
}

/// Speech-like: syllables (~5/s) of a glottal pulse train 120-200 Hz shaped
/// by two moving formants, in phrases with pauses.
func speechLike() -> [Double] {
    var r = RNG(s: 4)
    var out = [Double](repeating: 0, count: count)
    var t = 0.3
    while t < seconds - 1 {
        let phrase = 1.5 + r.next() * 2
        let start = Int(t * sampleRate)
        var phase = 0.0
        let formants = [(700.0, 1200.0), (300.0, 2300.0), (500.0, 1700.0), (650.0, 1000.0)]
        var y1 = 0.0, y2 = 0.0, z1 = 0.0, z2 = 0.0
        for i in 0..<Int(phrase * sampleRate) where start + i < count {
            let tt = Double(i) / sampleRate
            let syll = Int(tt * 5)
            let (f1, f2) = formants[syll % formants.count]
            let f0 = 140 + 40 * sin(2 * .pi * 0.7 * tt)
            phase += f0 / sampleRate
            let pulse = phase.truncatingRemainder(dividingBy: 1) < 0.08 ? 1.0 : 0.0
            let src = pulse + r.gauss() * 0.02
            // two resonators
            let r1 = 0.97, w1 = 2 * .pi * f1 / sampleRate
            let a = src + 2 * r1 * cos(w1) * y1 - r1 * r1 * y2; y2 = y1; y1 = a
            let r2 = 0.97, w2 = 2 * .pi * f2 / sampleRate
            let b = src + 2 * r2 * cos(w2) * z1 - r2 * r2 * z2; z2 = z1; z1 = b
            let env = 0.5 - 0.5 * cos(2 * .pi * (tt * 5).truncatingRemainder(dividingBy: 1))
            out[start + i] += (a + 0.6 * b) * env
        }
        t += phrase + 0.4 + r.next()
    }
    return out
}

/// Turbulent snore: band-passed airflow noise (no clean tone) flapping at
/// ~35 Hz, inhale bursts of 1.2-1.8 s every ~4 s — closer to a real snore
/// than the harmonic version above.
func snoringNoisy() -> [Double] {
    var r = RNG(s: 5)
    let air = onePole(whiteNoise(), cutoff: 500)
    var out = [Double](repeating: 0, count: count)
    var t0 = 0.5
    while t0 < seconds - 2 {
        let dur = 1.2 + r.next() * 0.6
        let flap = 30 + r.next() * 15
        let start = Int(t0 * sampleRate)
        for i in 0..<Int(dur * sampleRate) where start + i < count {
            let t = Double(i) / sampleRate
            let env = pow(sin(.pi * t / dur), 0.7)
            let flutter = pow(0.5 + 0.5 * sin(2 * .pi * flap * t), 2)
            out[start + i] = air[start + i] * env * (0.25 + flutter)
        }
        t0 += 3.4 + r.next()
    }
    return out
}

/// Real speech: macOS text-to-speech rendered to /tmp/speech_say.wav (48 kHz
/// float), looped to a minute.
func ttsSpeech() -> [Double] {
    guard let file = try? AVAudioFile(forReading: URL(fileURLWithPath: "/tmp/speech_say.wav")),
          let buffer = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: AVAudioFrameCount(file.length)),
          (try? file.read(into: buffer)) != nil else { return [] }
    let n = Int(buffer.frameLength)
    let data = buffer.floatChannelData![0]
    var out = [Double](repeating: 0, count: count)
    for i in 0..<count {
        let k = i % (n + Int(sampleRate))   // 1 s pause between loops
        out[i] = k < n ? Double(data[k]) : 0
    }
    return out
}

// MARK: - Classification
final class Collector: NSObject, SNResultsObserving {
    var windows = 0
    var sleepy = 0
    var disturbed = 0
    var top: [String: Int] = [:]
    func request(_ request: SNRequest, didProduce result: SNResult) {
        guard let c = result as? SNClassificationResult else { return }
        windows += 1
        if let best = c.classifications.first { top[best.identifier, default: 0] += 1 }
        let confident = c.classifications.filter { $0.confidence >= confidence }
        if confident.contains(where: { sleepSounds.contains($0.identifier) }) { sleepy += 1 }
        else if confident.contains(where: { disturbanceSounds.contains($0.identifier) }) { disturbed += 1 }
    }
}

enum GateMode: String { case off, old = "old -42", adaptive = "new adaptive" }

func classify(_ samples: [Double], mode: GateMode) -> (fed: Int, total: Int, windows: Int, sleepy: Int, disturbed: Int, top: String) {
    let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 1)!
    let analyzer = SNAudioStreamAnalyzer(format: format)
    let request = try! SNClassifySoundRequest(classifierIdentifier: .version1)
    request.windowDuration = CMTimeMakeWithSeconds(windowSeconds, preferredTimescale: 48_000)
    request.overlapFactor = 0
    let collector = Collector()
    try! analyzer.add(request, withObserver: collector)
    var position: AVAudioFramePosition = 0
    var fed = 0, total = 0
    var index = 0
    var adaptive = SleepSoundGate()
    while index < samples.count {
        let n = min(bufferFrames, samples.count - index)
        let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(n))!
        buffer.frameLength = AVAudioFrameCount(n)
        var sum: Float = 0
        for k in 0..<n {
            let v = Float(samples[index + k])
            buffer.floatChannelData![0][k] = v
            sum += v * v
        }
        let rms = (sum / Float(n)).squareRoot()
        let level = max(0, (20 * log10(max(Double(rms), 1e-6)) + 60) / 60)
        total += 1
        // The app feeds the analyzer only buffers above the gate, at their
        // own frame position (SleepSoundMonitor.process).
        let decibels = SleepSoundGate.decibels(rms: Double(rms))
        let pass: Bool
        switch mode {
        case .off: pass = true
        case .old: pass = level >= analysisGate
        case .adaptive: pass = adaptive.shouldAnalyze(decibels: decibels)
        }
        if pass {
            analyzer.analyze(buffer, atAudioFramePosition: position)
            fed += 1
        }
        position += AVAudioFramePosition(n)
        index += n
    }
    analyzer.completeAnalysis()
    let top = collector.top.sorted { $0.value > $1.value }.prefix(2).map { "\($0.key)×\($0.value)" }.joined(separator: " ")
    return (fed, total, collector.windows, collector.sleepy, collector.disturbed, top)
}

// MARK: - Main
let scenes: [(String, [Double])] = [
    ("silence", silence()),
    ("white noise", whiteNoise()),
    ("fan rumble (pinkish)", pinkishNoise()),
    ("snoring", snoring()),
    ("speech-like", speechLike()),
    ("snoring (turbulent)", snoringNoisy()),
    ("speech (macOS TTS)", ttsSpeech()),
]
// A real bedroom is never digital silence: the mic hears a steady floor.
let roomFloor = normalize(pinkishNoise(), rmsDB: -72)
print("scene | event RMS dBFS (over a -72 dBFS room) | gate | buffers fed/total | windows | snore/breath | speech/disturb | top classes")
for (name, raw) in scenes {
    let levels: [Double] = name == "silence" ? [-80] : [-30, -45, -55, -62]
    for db in levels {
        let event = name == "silence" ? raw : normalize(raw, rmsDB: db)
        let s = zip(event, roomFloor).map { $0 + $1 }
        for mode in [GateMode.off, .old, .adaptive] {
            let r = classify(s, mode: mode)
            print("\(name) | \(Int(db)) | \(mode.rawValue) | \(r.fed)/\(r.total) | \(r.windows) | \(r.sleepy) | \(r.disturbed) | \(r.top)")
        }
    }
}

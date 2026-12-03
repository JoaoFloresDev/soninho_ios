// Sleep-engine harness (macOS): scripted nights rendered as raw 50 Hz
// accelerometer samples (SyntheticNight, shared with soninhoTests) and run
// through the app's REAL extractor, staging engine, scorer and reliability
// rules — the same chain SleepNightRecorder uses to save a night.
// Nothing here ships in the app.
//
// Run: tools/sleep-harness/engine/run.sh

import Foundation

// MARK: - Scenarios
func turns(every minutes: Int, for hours: Double, amplitude: Double = 0.04) -> [SyntheticNight.Event] {
    var events: [SyntheticNight.Event] = [.still(minutes: 12)]
    var elapsed = 12
    var tilt = 1.5
    while Double(elapsed) < hours * 60 {
        events.append(.turn(seconds: 4, amplitude: amplitude, tiltDegrees: tilt))
        tilt = -tilt
        events.append(.still(minutes: minutes))
        elapsed += minutes
    }
    return events
}

let scenarios: [(String, [SyntheticNight.Event])] = [
    ("0-minute session", []),
    ("10-minute session", turns(every: 3, for: 10.0 / 60)),
    ("40-minute nap", turns(every: 12, for: 40.0 / 60)),
    ("nightstand (no movement), 7.5 h", [.still(minutes: 450)]),
    ("calm sleeper, turn / 25 min, 7.5 h", turns(every: 25, for: 7.5)),
    ("normal sleeper, turn / 15 min, 7.5 h", turns(every: 15, for: 7.5)),
    ("restless, turn / 6 min, 7.5 h", turns(every: 6, for: 7.5)),
    ("normal + 2 awakenings (5 min up)", turns(every: 15, for: 3.5) + [.restless(minutes: 5, amplitude: 0.08)]
        + turns(every: 15, for: 2) + [.restless(minutes: 5, amplitude: 0.08)] + turns(every: 15, for: 1.5)),
    ("app killed 4 h mid-night", turns(every: 15, for: 2.5) + [.gap(minutes: 240)] + turns(every: 15, for: 1)),
]

// MARK: - Run
@main
enum Harness {
static func main() {
func pct(_ value: Double) -> String { String(format: "%3.0f%%", value) }

print("scenario | min observed | events | engine labels awake/light/deep/rem | report bands still/restless/awake | awakenings | efficiency | score | reliability")
for (name, events) in scenarios {
    let night = SyntheticNight.run(events)
    let end = night.now
    let duration = end.timeIntervalSince(SyntheticNight.sessionStart)
    // SleepNightRecorder: under 15 min is discarded, 0 observed → no phases.
    guard duration >= SleepNightRecorderMinimum else {
        print("\(name) | 0 | - | - | - | - | - | - | - | not saved (under 15 min)")
        continue
    }
    let observed = night.engine.observedMinutes
    let phases = observed > 0 ? night.engine.phaseSpans(now: end) : []
    let score = SleepQualityScorer.score(phases: phases, totalDuration: duration)
    let record = SleepRecord(
        startTime: SyntheticNight.sessionStart, endTime: end, phases: phases,
        qualityScore: score, movementEvents: observed > 0 ? night.engine.eventCount : 0
    )
    let reliability: String
    switch record.reliability {
    case .reliable: reliability = "reliable"
    case .limited(let reason): reliability = "limited: \(reason)"
    }
    print("\(name) | \(observed) | \(night.engine.eventCount) | \(pct(record.observedShare(of: SleepPhase.awake) * 100))/"
          + "\(pct(record.lightSleepPercentage))/\(pct(record.deepSleepPercentage))/\(pct(record.remSleepPercentage)) | "
          + "\(pct(record.observedShare(ofBand: .still) * 100))/\(pct(record.observedShare(ofBand: .restless) * 100))/\(pct(record.observedShare(ofBand: .awake) * 100)) | \(record.awakenings) | "
          + "\(pct(record.efficiency * 100)) | \(record.qualityScore) | \(reliability)")
}
}
}

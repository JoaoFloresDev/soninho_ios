//
//  SunriseLightCurve.swift
//  soninho
//
//  The dawn-simulation curve: how the screen's colour and brightness change
//  over the N minutes before an alarm. Pure (no UIKit) so tests can pin the
//  curve minute by minute.
//
//  Dawn simulators rise slowly from darkness through deep red and orange to a
//  warm white, with brightness growing faster at the end (perceived brightness
//  is roughly logarithmic, so a linear ramp feels like nothing happens for most
//  of the time and then jumps).
//

import Foundation

// MARK: - Sunrise Light Curve
enum SunriseLightCurve {

    // MARK: - Types
    /// A colour on the curve, 0-1 per channel.
    struct RGB: Equatable {
        let red: Double
        let green: Double
        let blue: Double

        /// Relative luminance (sRGB, linearised) — used to pick readable text.
        var luminance: Double {
            func linear(_ c: Double) -> Double {
                c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
            }
            return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)
        }
    }

    /// The light at one instant.
    struct State: Equatable {
        /// 0 = before the ramp starts, 1 = alarm time (full light).
        let progress: Double
        let color: RGB
        /// Target screen brightness, 0-1.
        let brightness: Double
    }

    // MARK: - Constants
    /// Screen brightness while waiting for the ramp: low enough not to light
    /// the bedroom, high enough that the dim clock stays readable.
    static let waitingBrightness = 0.02
    /// Brightness at the alarm.
    static let fullBrightness = 1.0
    /// Durations the user can pick, minutes.
    static let durationOptions = [10, 20, 30]
    static let defaultDurationMinutes = 20

    /// Colour stops: night → deep red → red-orange → orange → amber → warm white.
    static let stops: [(position: Double, color: RGB)] = [
        (0.00, RGB(red: 0.00, green: 0.00, blue: 0.00)),
        (0.15, RGB(red: 0.24, green: 0.02, blue: 0.01)),
        (0.40, RGB(red: 0.70, green: 0.13, blue: 0.03)),
        (0.65, RGB(red: 1.00, green: 0.45, blue: 0.10)),
        (0.85, RGB(red: 1.00, green: 0.71, blue: 0.35)),
        (1.00, RGB(red: 1.00, green: 0.95, blue: 0.84)),
    ]

    // MARK: - Public Methods

    /// Progress of a ramp that ends at `alarmDate` and lasts `durationMinutes`.
    /// 0 before the ramp, 1 at and after the alarm.
    static func progress(at date: Date, alarmDate: Date, durationMinutes: Int) -> Double {
        let duration = TimeInterval(max(durationMinutes, 1) * 60)
        let start = alarmDate.addingTimeInterval(-duration)
        let elapsed = date.timeIntervalSince(start)
        return min(1, max(0, elapsed / duration))
    }

    /// When the ramp begins.
    static func rampStart(alarmDate: Date, durationMinutes: Int) -> Date {
        alarmDate.addingTimeInterval(-TimeInterval(max(durationMinutes, 1) * 60))
    }

    /// Full light state for a progress value.
    static func state(progress rawProgress: Double) -> State {
        let progress = min(1, max(0, rawProgress))
        return State(progress: progress, color: color(at: progress), brightness: brightness(at: progress))
    }

    static func state(at date: Date, alarmDate: Date, durationMinutes: Int) -> State {
        state(progress: progress(at: date, alarmDate: alarmDate, durationMinutes: durationMinutes))
    }

    /// Screen brightness: waiting level at 0, full at 1, convex in between
    /// (quadratic) so perceived light grows steadily instead of jumping late.
    static func brightness(at progress: Double) -> Double {
        let p = min(1, max(0, progress))
        guard p > 0 else { return waitingBrightness }
        return waitingBrightness + (fullBrightness - waitingBrightness) * p * p
    }

    /// Colour at `progress`, linearly interpolated between the stops.
    static func color(at progress: Double) -> RGB {
        let p = min(1, max(0, progress))
        guard let first = stops.first, let last = stops.last else {
            return RGB(red: 0, green: 0, blue: 0)
        }
        if p <= first.position { return first.color }
        if p >= last.position { return last.color }

        for index in 1..<stops.count {
            guard let lower = stops[safe: index - 1], let upper = stops[safe: index] else { continue }
            guard p <= upper.position else { continue }
            let span = upper.position - lower.position
            let t = span > 0 ? (p - lower.position) / span : 1
            return RGB(
                red: lower.color.red + (upper.color.red - lower.color.red) * t,
                green: lower.color.green + (upper.color.green - lower.color.green) * t,
                blue: lower.color.blue + (upper.color.blue - lower.color.blue) * t
            )
        }
        return last.color
    }
}

// macOS stand-ins for the app's UI helpers that the model files reference.
import SwiftUI

let SleepNightRecorderMinimum: TimeInterval = 15 * 60

enum AppColors {
    static let awake = Color.orange, lightSleep = Color.blue, deepSleep = Color.indigo, remSleep = Color.purple
    static let success = Color.green, primary = Color.orange, warning = Color.yellow, error = Color.red
}

extension Date {
    static func durationString(from: Date, to: Date) -> String { "\(Int(to.timeIntervalSince(from) / 60)) min" }
    var hour: Int { Calendar.current.component(.hour, from: self) }
}

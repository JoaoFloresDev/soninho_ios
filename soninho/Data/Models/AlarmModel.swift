//
//  AlarmModel.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import Foundation
import SwiftUI

// MARK: - Alarm Sound
/// Wake tones, gentlest first (the picker lists them in this order). The
/// audio is bundled and synthesized from code: tools/tone-synth.
enum AlarmSound: String, Codable, CaseIterable, Identifiable {
    case sunrise = "sunrise"   // warm pad + soft bells — the default
    case birds = "birds"
    case ocean = "ocean"
    case piano = "piano"
    case chimes = "chimes"
    case harp = "harp"
    case gentle = "gentle"     // music box
    case rain = "rain"
    case forest = "forest"
    case marimba = "marimba"

    /// The softest tone, used for new alarms.
    static let gentlest: AlarmSound = .sunrise

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .sunrise: return String(localized: "sound_sunrise")
        case .birds: return String(localized: "sound_birds")
        case .ocean: return String(localized: "sound_ocean")
        case .gentle: return String(localized: "sound_gentle")
        case .piano: return String(localized: "sound_piano")
        case .forest: return String(localized: "sound_forest")
        case .chimes: return String(localized: "sound_chimes")
        case .harp: return String(localized: "sound_harp")
        case .rain: return String(localized: "sound_rain")
        case .marimba: return String(localized: "sound_marimba")
        }
    }

    var fileName: String {
        "\(rawValue)_alarm"
    }

    var icon: String {
        switch self {
        case .sunrise: return "sunrise.fill"
        case .birds: return "bird.fill"
        case .ocean: return "water.waves"
        case .gentle: return "sparkles"
        case .piano: return "pianokeys"
        case .forest: return "leaf.fill"
        case .chimes: return "wind.snow"
        case .harp: return "music.quarternote.3"
        case .rain: return "cloud.rain.fill"
        case .marimba: return "music.note"
        }
    }
}

// MARK: - Alarm Model
struct AlarmModel: Codable, Identifiable {
    let id: UUID
    var time: Date
    var isEnabled: Bool
    var isSmartAlarm: Bool
    var smartAlarmWindow: Int // minutes before alarm to start monitoring
    var sound: AlarmSound
    var volume: Double
    var vibrationEnabled: Bool
    var repeatDays: Set<Weekday>
    var label: String?

    // MARK: - Pacote Despertar
    /// Mission the user must complete to dismiss the alarm.
    var mission: WakeMission
    /// How demanding the mission is.
    var missionDifficulty: MissionDifficulty
    /// Ramp volume/vibration up and play a sunrise screen instead of a hard ring.
    var gradualWakeEnabled: Bool
    /// Minutes over which the gradual wake ramps to full intensity.
    var gradualWakeDuration: Int
    /// After dismissing, require movement to confirm the user actually got up.
    var antiRelapseEnabled: Bool
    /// Minutes of on-screen sunrise light before the alarm (0 = off). Only
    /// shown while the bedside light screen is open — iOS does not let an app
    /// light the screen from the background.
    var sunriseLightMinutes: Int

    var isSunriseLightEnabled: Bool { sunriseLightMinutes > 0 }

    // MARK: - Snooze
    /// Minutes a snooze postpones the alarm.
    var snoozeDuration: Int
    /// How many snoozes are allowed per ring: 0 = snooze disabled,
    /// `AlarmModel.unlimitedSnoozes` = no limit.
    var snoozeLimit: Int

    static let unlimitedSnoozes = 99

    var isSnoozeEnabled: Bool { snoozeLimit > 0 }

    // MARK: - Computed Properties
    var timeString: String {
        time.timeString
    }

    var repeatDaysString: String {
        if repeatDays.isEmpty {
            return String(localized: "alarm_once")
        }
        if repeatDays.count == 7 {
            return String(localized: "alarm_everyday")
        }
        if repeatDays == [.monday, .tuesday, .wednesday, .thursday, .friday] {
            return String(localized: "alarm_weekdays")
        }
        if repeatDays == [.saturday, .sunday] {
            return String(localized: "alarm_weekends")
        }
        return repeatDays.sorted { $0.rawValue < $1.rawValue }
            .map { $0.shortName }
            .joined(separator: ", ")
    }

    var nextAlarmDate: Date? {
        nextAlarmDate(after: Date())
    }

    /// Next occurrence strictly after `now` (injectable for tests).
    func nextAlarmDate(after now: Date) -> Date? {
        let calendar = Calendar.current

        if repeatDays.isEmpty {
            // One-time alarm: the next occurrence of this hour:minute from now
            // (today or tomorrow), regardless of the calendar date stored in
            // `time` (which can be a placeholder like year 0001 from a picker
            // that only edits hour/minute).
            let comps = calendar.dateComponents([.hour, .minute], from: time)
            return calendar.nextDate(after: now, matching: comps, matchingPolicy: .nextTime)
        }

        // Repeating alarm. 0...7 (not 0..<7): a single-weekday alarm checked
        // right after today's time has passed only matches next week — the
        // exclusive range returned nil and the alarm lost every notification.
        var nextDate: Date?
        for dayOffset in 0...7 {
            guard let checkDate = calendar.date(byAdding: .day, value: dayOffset, to: now) else { continue }
            let checkWeekday = calendar.component(.weekday, from: checkDate)

            if let weekday = Weekday(calendarWeekday: checkWeekday), repeatDays.contains(weekday) {
                var components = calendar.dateComponents([.year, .month, .day], from: checkDate)
                components.hour = calendar.component(.hour, from: time)
                components.minute = calendar.component(.minute, from: time)

                if let potentialDate = calendar.date(from: components), potentialDate > now {
                    nextDate = potentialDate
                    break
                }
            }
        }

        return nextDate
    }

    // MARK: - Init
    init(
        id: UUID = UUID(),
        time: Date = Date(),
        isEnabled: Bool = true,
        isSmartAlarm: Bool = true,
        smartAlarmWindow: Int = 30,
        sound: AlarmSound = .gentlest,
        volume: Double = 1.0,
        vibrationEnabled: Bool = true,
        repeatDays: Set<Weekday> = [],
        label: String? = nil,
        mission: WakeMission = .none,
        missionDifficulty: MissionDifficulty = .medium,
        gradualWakeEnabled: Bool = true,
        gradualWakeDuration: Int = 2,
        antiRelapseEnabled: Bool = false,
        sunriseLightMinutes: Int = SunriseLightCurve.defaultDurationMinutes,
        snoozeDuration: Int = 9,
        snoozeLimit: Int = AlarmModel.unlimitedSnoozes
    ) {
        self.id = id
        self.time = time
        self.isEnabled = isEnabled
        self.isSmartAlarm = isSmartAlarm
        self.smartAlarmWindow = smartAlarmWindow
        self.sound = sound
        self.volume = volume
        self.vibrationEnabled = vibrationEnabled
        self.repeatDays = repeatDays
        self.label = label
        self.mission = mission
        self.missionDifficulty = missionDifficulty
        self.gradualWakeEnabled = gradualWakeEnabled
        self.gradualWakeDuration = gradualWakeDuration
        self.antiRelapseEnabled = antiRelapseEnabled
        self.sunriseLightMinutes = sunriseLightMinutes
        self.snoozeDuration = snoozeDuration
        self.snoozeLimit = snoozeLimit
    }

    // MARK: - Codable (backward compatible)
    private enum CodingKeys: String, CodingKey {
        case id, time, isEnabled, isSmartAlarm, smartAlarmWindow, sound, volume
        case vibrationEnabled, repeatDays, label
        case mission, missionDifficulty, gradualWakeEnabled, gradualWakeDuration, antiRelapseEnabled
        case sunriseLightMinutes
        case snoozeDuration, snoozeLimit
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(UUID.self, forKey: .id)
        time = try c.decode(Date.self, forKey: .time)
        isEnabled = try c.decode(Bool.self, forKey: .isEnabled)
        isSmartAlarm = try c.decode(Bool.self, forKey: .isSmartAlarm)
        smartAlarmWindow = try c.decode(Int.self, forKey: .smartAlarmWindow)
        sound = (try? c.decode(AlarmSound.self, forKey: .sound)) ?? .sunrise
        volume = try c.decodeIfPresent(Double.self, forKey: .volume) ?? 0.7
        vibrationEnabled = try c.decodeIfPresent(Bool.self, forKey: .vibrationEnabled) ?? true
        repeatDays = try c.decode(Set<Weekday>.self, forKey: .repeatDays)
        label = try c.decodeIfPresent(String.self, forKey: .label)
        // New Pacote Despertar fields — absent in alarms saved before this update.
        mission = try c.decodeIfPresent(WakeMission.self, forKey: .mission) ?? .none
        missionDifficulty = try c.decodeIfPresent(MissionDifficulty.self, forKey: .missionDifficulty) ?? .medium
        gradualWakeEnabled = try c.decodeIfPresent(Bool.self, forKey: .gradualWakeEnabled) ?? true
        gradualWakeDuration = try c.decodeIfPresent(Int.self, forKey: .gradualWakeDuration) ?? 2
        antiRelapseEnabled = try c.decodeIfPresent(Bool.self, forKey: .antiRelapseEnabled) ?? false
        sunriseLightMinutes = try c.decodeIfPresent(Int.self, forKey: .sunriseLightMinutes)
            ?? SunriseLightCurve.defaultDurationMinutes
        snoozeDuration = try c.decodeIfPresent(Int.self, forKey: .snoozeDuration) ?? 9
        snoozeLimit = try c.decodeIfPresent(Int.self, forKey: .snoozeLimit) ?? AlarmModel.unlimitedSnoozes
    }
}

// MARK: - Weekday
enum Weekday: Int, Codable, CaseIterable, Identifiable {
    case sunday = 1
    case monday = 2
    case tuesday = 3
    case wednesday = 4
    case thursday = 5
    case friday = 6
    case saturday = 7

    var id: Int { rawValue }

    init?(calendarWeekday: Int) {
        self.init(rawValue: calendarWeekday)
    }

    var displayName: String {
        let formatter = DateFormatter()
        formatter.dateFormat = "EEEE"
        let calendar = Calendar.current
        var components = DateComponents()
        components.weekday = rawValue
        if let date = calendar.nextDate(after: Date(), matching: components, matchingPolicy: .nextTime) {
            return formatter.string(from: date)
        }
        return ""
    }

    var shortName: String {
        let formatter = DateFormatter()
        formatter.dateFormat = "EEE"
        let calendar = Calendar.current
        var components = DateComponents()
        components.weekday = rawValue
        if let date = calendar.nextDate(after: Date(), matching: components, matchingPolicy: .nextTime) {
            return formatter.string(from: date)
        }
        return ""
    }

    /// Locale-aware single-letter weekday (S M T W T F S in English, D S T Q Q S S in Portuguese).
    var letter: String {
        Calendar.current.veryShortWeekdaySymbols[safe: rawValue - 1] ?? ""
    }
}
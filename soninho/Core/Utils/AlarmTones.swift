//
//  AlarmTones.swift
//  soninho
//
//  The wake tones ship inside the app bundle (Resources/Sounds/*.caf),
//  synthesized from code by tools/tone-synth/synth_tones.py — no samples, no
//  third-party audio. They used to be generated on the device at first
//  launch, which could leave a missing or half-written file (a silent alarm)
//  and produced harsh, clipped sine tones.
//

import Foundation
import UserNotifications

// MARK: - Alarm Tones
enum AlarmTones {

    // MARK: - Constants
    private static let fileExtension = "caf"
    /// Files written by the old on-device generator (Library/Sounds/*.wav).
    private static let legacyCleanupKey = "alarmTones.legacyCleaned"

    // MARK: - Public Methods

    /// File name iOS looks up in the main bundle for notification sounds.
    static func fileName(for sound: AlarmSound) -> String {
        "\(sound.fileName).\(fileExtension)"
    }

    /// Sound for a notification of the burst. A missing name falls back to the
    /// system default sound, never to silence.
    static func notificationSound(for sound: AlarmSound = .sunrise) -> UNNotificationSound {
        UNNotificationSound(named: UNNotificationSoundName(fileName(for: sound)))
    }

    /// URL for in-app playback (AVAudioPlayer).
    static func url(for sound: AlarmSound = .sunrise) -> URL? {
        Bundle.main.url(forResource: sound.fileName, withExtension: fileExtension)
    }

    /// Deletes the ~25 MB of WAVs the old generator left in Library/Sounds.
    /// Safe to call on every launch; does the work once.
    static func removeLegacyFilesIfNeeded() {
        let defaults = UserDefaults.standard
        guard !defaults.bool(forKey: legacyCleanupKey),
              let library = FileManager.default.urls(for: .libraryDirectory, in: .userDomainMask).first
        else { return }
        let sounds = library.appendingPathComponent("Sounds")
        for sound in AlarmSound.allCases {
            try? FileManager.default.removeItem(at: sounds.appendingPathComponent("\(sound.fileName).wav"))
        }
        defaults.set(true, forKey: legacyCleanupKey)
    }
}

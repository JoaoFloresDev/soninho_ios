//
//  BackgroundAlarmPlayer.swift
//  soninho
//
//  Created by João Flores on 22/02/26.
//

import Foundation
import AVFoundation
import AudioToolbox
import UIKit

// MARK: - Background Alarm Player
/// Keeps the app alive in background by playing near-silent audio,
/// then switches to the real alarm sound when the scheduled time arrives.
/// This is the standard technique used by professional alarm apps (Sleep Cycle, Alarmy, etc.)
/// to bypass iOS notification sound limitations.
@MainActor
final class BackgroundAlarmPlayer: ObservableObject {
    // MARK: - Singleton
    static let shared = BackgroundAlarmPlayer()

    // MARK: - Published Properties
    @Published private(set) var isBackgroundActive = false

    // MARK: - Private Properties
    private var silentPlayer: AVAudioPlayer?
    private var alarmPlayer: AVAudioPlayer?
    private var alarmCheckTimer: DispatchSourceTimer?
    private var vibrationTimer: DispatchSourceTimer?
    private var systemAlarmTimer: DispatchSourceTimer?
    private let audioSession = AVAudioSession.sharedInstance()
    private let timerQueue = DispatchQueue(label: "com.gambitstudio.soninho.alarmtimer", qos: .userInteractive)
    private var backgroundTaskID: UIBackgroundTaskIdentifier = .invalid
    private var silentAudioData: Data?

    // MARK: - Init
    private init() {
        // Pre-generate silent audio data so it's ready instantly
        silentAudioData = generateSilentAudioData()
        // Configure audio session early
        configureAudioSession()
        registerAudioSessionObservers()
    }

    // MARK: - Audio Session Resilience

    private func registerAudioSessionObservers() {
        let nc = NotificationCenter.default
        nc.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { [weak self] note in
            guard let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
                  AVAudioSession.InterruptionType(rawValue: raw) == .ended else { return }
            Task { @MainActor in self?.recoverPlayback() }
        }
        nc.addObserver(forName: AVAudioSession.routeChangeNotification, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.recoverPlayback() }
        }
        nc.addObserver(forName: AVAudioSession.mediaServicesWereResetNotification, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.recoverPlayback() }
        }
    }

    /// Re-activates the session and resumes whatever should be playing. An
    /// interruption (call, Siri, another app) can silently kill the silent
    /// keep-alive — without this the app suspends and the alarm never fires.
    private func recoverPlayback() {
        guard isBackgroundActive else { return }
        if alarmPlayer != nil {
            try? audioSession.setActive(true)
            alarmPlayer?.play()
        } else {
            configureAudioSession()
            startSilentAudio()
        }
    }

    // MARK: - Public Methods

    /// Prepares the audio session. Call on app launch.
    func prepare() {
        configureAudioSession()
    }

    /// The monitor's recording session (playAndRecord + mixWithOthers) is
    /// itself a keep-alive; flipping the category to solo .playback under it
    /// kills the mic tap and the two services then fight every watchdog tick.
    private var monitorOwnsSession: Bool {
        MotionSleepMonitor.shared.isAudioKeepAliveActive
    }

    /// Starts background audio to keep the app alive.
    /// Call this when the app is about to enter background (inactive or background phase).
    func startBackgroundKeepAlive() {
        guard !isBackgroundActive else { return }

        // A smart alarm gets a 24h horizon: the keep-alive is what arms its
        // monitoring, and with 12h anyone whose last app use was before
        // (alarm − 12h) silently lost the smart wake for the night. Plain
        // alarms keep 12h (AlarmKit/notifications ring without the app).
        let alarms = StorageService.shared.loadAlarms()
        let hasUpcomingAlarm = alarms.contains { alarm in
            guard alarm.isEnabled else { return false }
            if let nextDate = alarm.nextAlarmDate {
                let horizon: TimeInterval = alarm.isSmartAlarm ? 24 * 3600 : 12 * 3600
                return nextDate.timeIntervalSinceNow < horizon && nextDate.timeIntervalSinceNow > 0
            }
            return !alarm.repeatDays.isEmpty
        }

        // Also check if sleep tracking is active
        let isTrackingSleep = MotionSleepMonitor.shared.isMonitoring

        // Keep alive into the bedtime window when auto-start is enabled, so the
        // sleep night can begin in background without a morning alarm.
        let autoStartDue: Bool = {
            guard StorageService.shared.autoStartSleepEnabled else { return false }
            let hm = Calendar.current.dateComponents([.hour, .minute], from: StorageService.shared.autoStartSleepTime)
            guard let next = Calendar.current.nextDate(after: Date(), matching: hm, matchingPolicy: .nextTime) else { return false }
            return next.timeIntervalSinceNow < 12 * 3600
        }()

        guard hasUpcomingAlarm || isTrackingSleep || autoStartDue else {
            return
        }

        // Begin background task for extra safety
        beginBackgroundTask()

        // Ensure audio session is active
        configureAudioSession()

        // Start silent audio loop
        startSilentAudio()

        // Start alarm check timer using GCD (reliable in background)
        startAlarmCheckTimer()

        isBackgroundActive = true
    }

    /// Stops background audio. Call when app comes to foreground.
    func stopBackgroundKeepAlive() {
        stopAlarmCheckTimer()
        silentPlayer?.stop()
        silentPlayer = nil
        isBackgroundActive = false
        endBackgroundTask()
    }

    /// Triggers the alarm sound with vibration. When `gradualSeconds > 0`, the
    /// volume fades in and the vibration ramps up over that window.
    func triggerAlarm(soundName: String = "sunrise", volume: Float = 1.0, vibrationEnabled: Bool = true, gradualSeconds: TimeInterval = 0) {
        // Release the sleep-tracking microphone session so it can't block the
        // alarm from owning the .playback session (recorder vs player conflict).
        MotionSleepMonitor.shared.releaseForAlarm()

        // Push the system volume to max — a .playback alarm uses the media
        // volume, so this is what makes it as loud as the native alarm.
        SystemVolume.setMax()

        // Stop silent audio and any pre-alarm ramp first — this player takes over.
        silentPlayer?.stop()
        silentPlayer = nil
        WakeRampPlayer.shared.stop()

        // Reconfigure for loud playback (not mixing)
        do {
            try audioSession.setCategory(.playback, mode: .default, options: [.duckOthers])
            try audioSession.setActive(true)
        } catch {
        }

        // Play the selected alarm sound
        let alarmSound = AlarmSound(rawValue: soundName) ?? .sunrise
        if let alarmURL = AlarmTones.url(for: alarmSound) {
            do {
                alarmPlayer = try AVAudioPlayer(contentsOf: alarmURL)
                alarmPlayer?.numberOfLoops = -1
                alarmPlayer?.prepareToPlay()
                // Honor the per-alarm volume (never fully silent — it's an
                // alarm), same floor as the in-app player.
                let targetVolume = max(0.3, volume)
                if gradualSeconds > 0 {
                    alarmPlayer?.volume = targetVolume * 0.08
                    alarmPlayer?.play()
                    alarmPlayer?.setVolume(targetVolume, fadeDuration: gradualSeconds)
                } else {
                    alarmPlayer?.volume = targetVolume
                    alarmPlayer?.play()
                }
            } catch {
                playSystemAlarm()
            }
        } else {
            playSystemAlarm()
        }


        // Start vibration
        if vibrationEnabled {
            startVibrationLoop(gradualSeconds: gradualSeconds)
        }
    }

    /// Stops the alarm sound and vibration.
    func stopAlarm() {
        alarmPlayer?.stop()
        alarmPlayer = nil
        systemAlarmTimer?.cancel()
        systemAlarmTimer = nil
        stopVibrationTimer()

        // If still in background mode, restart silent audio for next alarm
        if isBackgroundActive {
            configureAudioSession()
            startSilentAudio()
        }
    }

    // MARK: - Audio Session

    private func configureAudioSession() {
        guard !monitorOwnsSession else { return }
        do {
            // .playback (solo, no .mixWithOthers): owns the audio session so iOS
            // keeps the app alive in the background. Mixable/ambient audio is
            // treated as secondary and gets suspended, which froze the alarm
            // check timer and stopped the alarm from ever firing in background.
            // Only set the category here; activation happens when we actually
            // start playing (silent keep-alive or the alarm) so opening the app
            // doesn't needlessly grab the session from the user's music.
            try audioSession.setCategory(.playback, mode: .default, options: [])
        } catch {
        }
    }

    // MARK: - Silent Audio

    private func startSilentAudio() {
        silentPlayer?.stop()

        guard let data = silentAudioData else {
            return
        }

        do {
            try audioSession.setActive(true)
            silentPlayer = try AVAudioPlayer(data: data)
            silentPlayer?.numberOfLoops = -1 // Loop forever
            silentPlayer?.volume = 0.02
            silentPlayer?.prepareToPlay()
            silentPlayer?.play()
        } catch {
        }
    }

    private func generateSilentAudioData() -> Data {
        // 1 second of near-silent audio at low sample rate
        let sampleRate: Double = 8000
        let numSamples = Int(sampleRate)
        let numChannels: UInt16 = 1
        let bitsPerSample: UInt16 = 16
        let sampleRateInt = UInt32(sampleRate)
        let byteRate = sampleRateInt * UInt32(numChannels) * UInt32(bitsPerSample / 8)
        let blockAlign = numChannels * (bitsPerSample / 8)
        let dataSize = UInt32(numSamples * Int(bitsPerSample / 8))
        let fileSize = 36 + dataSize

        var data = Data(capacity: Int(44 + dataSize))

        // WAV header
        data.append(contentsOf: "RIFF".utf8)
        data.append(contentsOf: withUnsafeBytes(of: fileSize.littleEndian) { Array($0) })
        data.append(contentsOf: "WAVE".utf8)
        data.append(contentsOf: "fmt ".utf8)
        data.append(contentsOf: withUnsafeBytes(of: UInt32(16).littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: UInt16(1).littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: numChannels.littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: sampleRateInt.littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: byteRate.littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: blockAlign.littleEndian) { Array($0) })
        data.append(contentsOf: withUnsafeBytes(of: bitsPerSample.littleEndian) { Array($0) })
        data.append(contentsOf: "data".utf8)
        data.append(contentsOf: withUnsafeBytes(of: dataSize.littleEndian) { Array($0) })

        // A tiny-amplitude low tone (NOT a constant/zero). iOS suspends an app
        // that plays true silence ("playing silence"), so the keep-alive needs
        // real, oscillating audio energy — just far too quiet to hear.
        let amplitude = 24.0   // out of 32767 → inaudible, but real signal
        let frequency = 50.0   // low, sub-perceptible tone
        for i in 0..<numSamples {
            let t = Double(i) / sampleRate
            let value = Int16(amplitude * sin(2.0 * Double.pi * frequency * t))
            data.append(contentsOf: withUnsafeBytes(of: value.littleEndian) { Array($0) })
        }

        return data
    }

    // MARK: - GCD Timer (reliable in background)

    private func startAlarmCheckTimer() {
        stopAlarmCheckTimer()

        let timer = DispatchSource.makeTimerSource(queue: timerQueue)
        timer.schedule(deadline: .now() + 10, repeating: .seconds(15)) // Check every 15 seconds
        timer.setEventHandler { [weak self] in
            Task { @MainActor in
                self?.checkAlarmTimes()
            }
        }
        timer.resume()
        alarmCheckTimer = timer
    }

    private func stopAlarmCheckTimer() {
        alarmCheckTimer?.cancel()
        alarmCheckTimer = nil
    }

    // MARK: - Alarm Check

    private func checkAlarmTimes() {
        // Auto-start the sleep night at bedtime while the app is alive in bg.
        SleepAutoStart.checkAndStartIfDue()

        // A smart alarm arms its own monitoring — the user setting an alarm
        // and locking the phone must be enough. Without this, the smart window
        // only existed inside a manually started tracking session, and every
        // night without one rang at the fixed time.
        SmartAlarmAutoArm.checkAndArmIfDue()

        // Keep the silent keep-alive playing (restart if it stopped for any
        // reason) so the app stays alive until the alarm fires. Skip only while
        // the sleep monitor's OWN audio session is actually running — checking
        // `isMonitoring` alone once left the app with no keep-alive at all when
        // the mic was denied or its session dropped, and iOS suspended the
        // night mid-way (the alarm then only rang at the fixed time).
        if isBackgroundActive, alarmPlayer == nil, silentPlayer?.isPlaying != true,
           !MotionSleepMonitor.shared.isAudioKeepAliveActive {
            startSilentAudio()
        }

        let alarms = StorageService.shared.loadAlarms()
        let now = Date()
        let calendar = Calendar.current

        // The gentle start: the tone rises from almost silent to the alarm's
        // volume over the last minutes before an occurrence. The alarm itself
        // still rings below (or through AlarmKit) at the set time.
        if alarmPlayer == nil {
            for alarm in alarms where alarm.isEnabled {
                if let next = AlarmOccurrenceLedger.scheduledDate(for: alarm)?.date {
                    WakeRampPlayer.shared.startIfDue(alarm, alarmDate: next, now: now, source: "background")
                }
            }
        }

        for alarm in alarms where alarm.isEnabled {
            // Fire off the MOST RECENT occurrence of the alarm's hour:minute, not
            // `nextAlarmDate` (which always points to the FUTURE — today before the
            // time, tomorrow right after — so a repeating alarm never lands in the
            // catch-up window). Compute today's occurrence and step back a day if
            // the time hasn't happened yet today.
            let hm = calendar.dateComponents([.hour, .minute], from: alarm.time)
            var comps = calendar.dateComponents([.year, .month, .day], from: now)
            comps.hour = hm.hour
            comps.minute = hm.minute
            comps.second = 0
            guard let todayAtTime = calendar.date(from: comps) else { continue }
            let recent = now >= todayAtTime
                ? todayAtTime
                : (calendar.date(byAdding: .day, value: -1, to: todayAtTime) ?? todayAtTime)

            // Only ring if that occurrence is within the last 90s (catch-up window).
            let sinceFire = now.timeIntervalSince(recent)
            guard sinceFire >= 0, sinceFire <= 90 else { continue }

            // For repeating alarms, the occurrence's weekday must be selected.
            if !alarm.repeatDays.isEmpty {
                let wd = calendar.component(.weekday, from: recent)
                guard let weekday = Weekday(calendarWeekday: wd), alarm.repeatDays.contains(weekday) else { continue }
            }

            // An occurrence the smart alarm already rang early is HANDLED —
            // the ledger survives dismissal and process death, unlike the
            // live monitor state this guard used to rely on.
            if AlarmOccurrenceLedger.wasHandled(alarmId: alarm.id.uuidString, occurrence: recent) { continue }

            // Fire once per occurrence (key includes the occurrence timestamp).
            let fireKey = "\(alarm.id.uuidString)@\(Int(recent.timeIntervalSince1970))"
            guard !hasFiredOccurrence(fireKey) else { continue }

            // A ring already in progress needs no catch-up on top of it.
            if NotificationService.shared.isAlarmRinging { continue }

            // AlarmKit should have rung this one already. Give it a moment to do
            // so before stepping in — long enough not to double up on a working
            // system alarm, short enough that a failed one still wakes someone.
            if SystemAlarmScheduler.owns(alarm.id.uuidString), sinceFire < 60 { continue }

            markOccurrenceFired(fireKey)
            fireAlarm(alarm)
        }
    }

    // MARK: - Fired Occurrences
    /// Persisted, unlike the old in-memory set that was wiped on every
    /// keep-alive cycle — a lock right after a snooze re-fired the same
    /// occurrence within the 90s catch-up window.
    private func hasFiredOccurrence(_ key: String) -> Bool {
        (UserDefaults.standard.stringArray(forKey: "backgroundAlarm.firedKeys") ?? []).contains(key)
    }

    private func markOccurrenceFired(_ key: String) {
        var keys = UserDefaults.standard.stringArray(forKey: "backgroundAlarm.firedKeys") ?? []
        keys.append(key)
        UserDefaults.standard.set(Array(keys.suffix(30)), forKey: "backgroundAlarm.firedKeys")
    }

    private func fireAlarm(_ alarm: AlarmModel) {
        // Already ramped up before the alarm time → ring at full volume now.
        let ramped = WakeRampPlayer.shared.didRampRecently(alarmId: alarm.id.uuidString)
        let gradualSeconds: TimeInterval = alarm.gradualWakeEnabled && !ramped
            ? TimeInterval(alarm.gradualWakeDuration * 60)
            : 0
        triggerAlarm(soundName: alarm.sound.rawValue, volume: Float(alarm.volume), vibrationEnabled: alarm.vibrationEnabled, gradualSeconds: gradualSeconds)

        // The app is alive and ringing via audio — drop the fallback burst so we
        // don't get a doubled notification sound on top.
        NotificationService.shared.cancelBurst(alarmId: alarm.id.uuidString)

        // Update NotificationService to show alarm UI
        NotificationService.shared.ringingAlarmId = alarm.id.uuidString
        NotificationService.shared.ringingAlarmTime = alarm.time
        NotificationService.shared.isAlarmRinging = true
    }

    // MARK: - System Alarm Fallback

    private func playSystemAlarm() {
        AudioServicesPlayAlertSound(SystemSoundID(1304))
        AudioServicesPlaySystemSound(SystemSoundID(kSystemSoundID_Vibrate))

        systemAlarmTimer?.cancel()
        let repeatTimer = DispatchSource.makeTimerSource(queue: timerQueue)
        repeatTimer.schedule(deadline: .now() + 2, repeating: .seconds(2))
        repeatTimer.setEventHandler {
            AudioServicesPlayAlertSound(SystemSoundID(1304))
        }
        repeatTimer.resume()
        systemAlarmTimer = repeatTimer
    }

    // MARK: - Vibration

    private func startVibrationLoop(gradualSeconds: TimeInterval = 0) {
        stopVibrationTimer()

        guard gradualSeconds > 0 else {
            AudioServicesPlaySystemSound(SystemSoundID(kSystemSoundID_Vibrate))
            let timer = DispatchSource.makeTimerSource(queue: timerQueue)
            timer.schedule(deadline: .now() + 1.5, repeating: .seconds(1))
            timer.setEventHandler {
                AudioServicesPlaySystemSound(SystemSoundID(kSystemSoundID_Vibrate))
            }
            timer.resume()
            vibrationTimer = timer
            return
        }

        // Crescent vibration: pulses tighten from ~5s apart to ~1.2s.
        let start = Date()
        var lastFire = Date(timeIntervalSince1970: 0)
        let timer = DispatchSource.makeTimerSource(queue: timerQueue)
        timer.schedule(deadline: .now() + 0.4, repeating: .milliseconds(400))
        timer.setEventHandler {
            let progress = min(Date().timeIntervalSince(start) / gradualSeconds, 1.0)
            let period = 5.0 - 3.8 * progress
            if Date().timeIntervalSince(lastFire) >= period {
                lastFire = Date()
                AudioServicesPlaySystemSound(SystemSoundID(kSystemSoundID_Vibrate))
            }
        }
        timer.resume()
        vibrationTimer = timer
    }

    private func stopVibrationTimer() {
        vibrationTimer?.cancel()
        vibrationTimer = nil
    }

    // MARK: - Background Task

    private func beginBackgroundTask() {
        endBackgroundTask()
        backgroundTaskID = UIApplication.shared.beginBackgroundTask { [weak self] in
            self?.endBackgroundTask()
        }
    }

    private func endBackgroundTask() {
        if backgroundTaskID != .invalid {
            UIApplication.shared.endBackgroundTask(backgroundTaskID)
            backgroundTaskID = .invalid
        }
    }
}

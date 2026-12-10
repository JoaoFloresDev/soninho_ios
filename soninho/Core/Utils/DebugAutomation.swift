//
//  DebugAutomation.swift
//  soninho
//

#if DEBUG
import Foundation

// MARK: - Debug Automation
/// Launch-argument hooks so the smart-alarm machinery can be exercised on a
/// REAL device from the command line — no waiting for a real night. DEBUG
/// builds only; the arguments live in the volatile argument domain and leave
/// no trace on a normal launch.
///
///   devicectl device process launch ... com.gambitstudio.soninho \
///     -SmartWakeTestAlarmMinutes 20        # seed one-off smart alarm in 20 min
///     -SmartWakeTestForceSmartWakeAfter 90 # fire the full early-ring path in 90 s
///     -SmartWakeTestReset 1                # remove every seeded test alarm
///     -BedsideTestAlarmMinutes 10          # open the sunrise light, alarm in 10 min
///     -BedsideTestRampMinutes 20           #   ...with a 20 min ramp (default 20)
///     -StatsTestSeedNights 1               # seed a reliable, a nightstand and a short night
///     -WakeTestAlarmMinutes 3              # REAL one-off alarm (not smart) in 3 min, birds tone
///     -WakeTestLightMinutes 2              #   ...sunrise light minutes (default 2)
///     -WakeTestRampMinutes 1               #   ...gradual sound minutes (default 1)
///     -WakeTestBedside 1                   #   ...and open the bedside light through the real path
///     -QASleepLightSeed 20                 # one enabled test alarm in 8 h with this light (0 = off)
///     -SleepTestFinishSessionMinutes 2    # save a session of N minutes that just ended
///     -QAOpenTab sleep                     # land on the Sleep tab
///     -QATrackingPreview 1                 # tracking screen without motion (simulator has no accelerometer)
@MainActor
enum DebugAutomation {

    // MARK: - Constants
    private static let testLabel = "DEBUG-TEST"

    // MARK: - Public Methods

    static func runIfRequested() {
        let arguments = UserDefaults.standard
        // devicectl --console pipes stdout: line-buffer it so QA logs arrive
        // live instead of in 4 KB chunks (or never, if the app is killed).
        setvbuf(stdout, nil, _IOLBF, 0)
        SystemAlarmScheduler.debugLogAlarmUpdates()

        if arguments.bool(forKey: "SmartWakeTestReset") {
            resetTestAlarms()
            return
        }

        let minutes = arguments.integer(forKey: "SmartWakeTestAlarmMinutes")
        if minutes > 0 {
            seedAlarm(minutesFromNow: minutes)
        }

        let forceAfter = arguments.integer(forKey: "SmartWakeTestForceSmartWakeAfter")
        if forceAfter > 0 {
            DispatchQueue.main.asyncAfter(deadline: .now() + Double(forceAfter)) {
                MotionSleepMonitor.shared.debugForceSmartWake()
            }
        }

        // Tracked-night session driven from the command line, through the
        // REAL ViewModel paths — start writes the tracking defaults and spins
        // the monitor; stop (typically on a relaunch, which also exercises
        // the persistence restore) saves the SleepRecord like a real morning.
        if arguments.bool(forKey: "SleepTestStartTracking") {
            SleepTrackerViewModel().startTracking()
        }
        let bedsideMinutes = arguments.double(forKey: "BedsideTestAlarmMinutes")
        if bedsideMinutes > 0 {
            let ramp = arguments.integer(forKey: "BedsideTestRampMinutes")
            BedsideSunriseViewModel.shared.debugStart(
                alarmDate: Date().addingTimeInterval(bedsideMinutes * 60),
                durationMinutes: ramp > 0 ? ramp : SunriseLightCurve.defaultDurationMinutes
            )
        }

        let wakeMinutes = arguments.integer(forKey: "WakeTestAlarmMinutes")
        if wakeMinutes > 0 {
            seedWakeTest(
                minutesFromNow: wakeMinutes,
                lightMinutes: max(1, arguments.integer(forKey: "WakeTestLightMinutes").nonZero ?? 2),
                rampMinutes: max(1, arguments.integer(forKey: "WakeTestRampMinutes").nonZero ?? 1),
                openBedside: arguments.bool(forKey: "WakeTestBedside")
            )
        }

        if arguments.bool(forKey: "StatsTestSeedNights") {
            seedNights()
        }

        if arguments.object(forKey: "QASleepLightSeed") != nil {
            seedSleepLightAlarm(lightMinutes: max(0, arguments.integer(forKey: "QASleepLightSeed")))
        }

        if arguments.string(forKey: "QAOpenTab") == "sleep" {
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
                NotificationCenter.default.post(name: .didRequestSwitchToSleepTab, object: nil)
            }
        }

        // A session of N minutes that just ended, through the real save path
        // (the simulator has no accelerometer, so a live session cancels).
        let shortSession = arguments.double(forKey: "SleepTestFinishSessionMinutes")
        if shortSession > 0 {
            let defaults = UserDefaults.standard
            defaults.set(true, forKey: StorageKeys.isCurrentlyTracking)
            defaults.set(Date().addingTimeInterval(-shortSession * 60), forKey: StorageKeys.trackingStartTime)
            let record = SleepNightRecorder.finishTrackedNight()
            print("[SleepTest] finished \(shortSession) min session saved=\(record != nil)")
        }

        if arguments.bool(forKey: "SleepTestStopTracking") {
            let viewModel = SleepTrackerViewModel()
            Task {
                // Give the restore path a beat to re-anchor the session.
                try? await Task.sleep(nanoseconds: 3_000_000_000)
                await viewModel.stopTracking(greet: false)
            }
        }
    }

    /// Data the `-gambitState` states need, written synchronously in App.init so
    /// the first frame already shows it (TestStates).
    static func applyTestStateSeeds() {
        if TestStates.seedsNights {
            seedNights()
        }
    }

    // MARK: - Private Methods

    private static func seedAlarm(minutesFromNow: Int) {
        let alarm = AlarmModel(
            time: Date().addingTimeInterval(Double(minutesFromNow) * 60),
            isEnabled: true,
            isSmartAlarm: true,
            smartAlarmWindow: 30,
            repeatDays: [],
            label: testLabel
        )
        StorageService.shared.saveAlarm(alarm)
        Task { await NotificationService.shared.scheduleAlarm(alarm) }
    }

    /// A plain (not smart) one-off alarm with the light and the gradual sound
    /// on, scheduled through the real NotificationService / AlarmKit path, and
    /// optionally the bedside light opened through its real entry point.
    private static func seedWakeTest(minutesFromNow: Int, lightMinutes: Int, rampMinutes: Int, openBedside: Bool) {
        resetTestAlarms()
        let alarm = AlarmModel(
            time: Date().addingTimeInterval(Double(minutesFromNow) * 60),
            isEnabled: true,
            isSmartAlarm: false,
            sound: .birds,
            repeatDays: [],
            label: testLabel,
            gradualWakeEnabled: true,
            gradualWakeDuration: rampMinutes,
            sunriseLightMinutes: lightMinutes
        )
        StorageService.shared.saveAlarm(alarm)
        if openBedside {
            let started = BedsideSunriseViewModel.shared.start(source: "debug")
            print("[WakeTest] bedside started=\(started)")
        }
        Task {
            await NotificationService.shared.scheduleAlarm(alarm)
            print("[WakeTest] alarm \(alarm.time.timeString) owned-by-AlarmKit=\(SystemAlarmScheduler.owns(alarm.id.uuidString)) notifications=\(NotificationService.shared.isAuthorized) light=\(lightMinutes)m ramp=\(rampMinutes)m")
        }
    }

    /// Three nights that exercise the reliability cut: one measured on the
    /// mattress, one with the phone on the nightstand (no movement), one nap.
    private static func seedNights() {
        let seedNote = "DEBUG-SEED"
        var records = StorageService.shared.loadCachedSleepRecords().filter { $0.notes != seedNote }
        let calendar = Calendar.current
        let today = calendar.startOfDay(for: Date())

        func night(daysAgo: Int, bedHour: Double, hours: Double, still: Bool, events: Int) -> SleepRecord {
            let start = today.addingTimeInterval(Double(-daysAgo) * 86400 - (24 - bedHour) * 3600)
            let end = start.addingTimeInterval(hours * 3600)
            var phases: [SleepPhaseData] = []
            var cursor = start
            let pattern: [(SleepPhase, Double)] = still
                ? [(.deep, 80), (.rem, 20)]
                : [(.light, 25), (.deep, 35), (.light, 20), (.rem, 15), (.awake, 3), (.light, 22)]
            var index = 0
            while cursor < end {
                guard let step = pattern[safe: index % pattern.count] else { break }
                let next = min(end, cursor.addingTimeInterval(step.1 * 60))
                phases.append(SleepPhaseData(phase: step.0, startTime: cursor, endTime: next))
                cursor = next
                index += 1
            }
            let score = SleepQualityScorer.score(phases: phases, totalDuration: end.timeIntervalSince(start))
            return SleepRecord(startTime: start, endTime: end, phases: phases, qualityScore: score,
                               notes: seedNote, movementEvents: events)
        }

        records.append(night(daysAgo: 0, bedHour: 23.0, hours: 7.6, still: false, events: 38))
        records.append(night(daysAgo: 1, bedHour: 23.5, hours: 7.0, still: true, events: 0))
        records.append(night(daysAgo: 2, bedHour: 14.0, hours: 1.5, still: false, events: 9))
        records.append(night(daysAgo: 3, bedHour: 22.75, hours: 8.0, still: false, events: 44))
        records.sort { $0.endTime > $1.endTime }
        StorageService.shared.saveSleepRecords(records)
    }

    /// One enabled one-off test alarm 8 h ahead with the given light minutes,
    /// stored only (no ring scheduled) — drives the Sleep tab light row.
    private static func seedSleepLightAlarm(lightMinutes: Int) {
        resetTestAlarms()
        let alarm = AlarmModel(
            time: Date().addingTimeInterval(8 * 3600),
            isEnabled: true,
            isSmartAlarm: false,
            repeatDays: [],
            label: testLabel,
            sunriseLightMinutes: lightMinutes
        )
        StorageService.shared.saveAlarm(alarm)
        NotificationCenter.default.post(name: .didChangeAlarms, object: nil)
    }

    private static func resetTestAlarms() {
        let testAlarms = StorageService.shared.loadAlarms().filter { $0.label == testLabel }
        for alarm in testAlarms {
            AlarmOccurrenceLedger.clear(alarmId: alarm.id.uuidString)
            Task { await NotificationService.shared.cancelAlarm(alarm) }
            StorageService.shared.deleteAlarm(alarm)
        }
        if MotionSleepMonitor.shared.isAlarmOnlySession {
            MotionSleepMonitor.shared.stopMonitoring()
        }
    }
}
// MARK: - Helpers
private extension Int {
    var nonZero: Int? { self == 0 ? nil : self }
}
#endif

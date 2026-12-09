//
//  SleepLightViewModel.swift
//  soninho
//
//  The sunrise light row of the Sleep tab: which alarm the light follows
//  tonight, how many minutes it rises before it, and the change of those
//  minutes straight on that alarm — so the light is set while starting the
//  night, and the choice stays for the next nights.
//

import Combine
import Foundation

// MARK: - Sleep Light View Model
@MainActor
final class SleepLightViewModel: ObservableObject {
    // MARK: - Types
    enum RowState: Equatable {
        /// Tonight's alarm has the light on.
        case on(minutes: Int, rampStart: Date, alarmDate: Date)
        /// Tonight's alarm has the light off.
        case off(alarmDate: Date)
        /// No enabled alarm within the bedside horizon.
        case noAlarm
    }

    // MARK: - Constants
    static let durationOptions = SunriseLightCurve.durationOptions

    // MARK: - Published Properties
    @Published private(set) var state: RowState = .noAlarm

    // MARK: - Private Properties
    private var alarmId: UUID?
    private var cancellables = Set<AnyCancellable>()
    private let storage: StorageService

    // MARK: - Computed Properties
    var isLightOn: Bool {
        if case .on = state { return true }
        return false
    }

    /// Minutes currently selected (0 = off), for the menu checkmark.
    var selectedMinutes: Int {
        if case .on(let minutes, _, _) = state { return minutes }
        return 0
    }

    // MARK: - Init
    init(storage: StorageService = .shared) {
        self.storage = storage
        refresh()
        NotificationCenter.default.publisher(for: .didChangeAlarms)
            .receive(on: RunLoop.main)
            .sink { [weak self] notification in
                guard let self, (notification.object as AnyObject?) !== self else { return }
                self.refresh()
            }
            .store(in: &cancellables)
    }

    // MARK: - Public Methods

    /// Re-reads tonight's alarm from storage.
    func refresh(now: Date = Date()) {
        guard let alarm = BedsideSunrisePlan.nextEnabledAlarm(from: storage.loadAlarms(), now: now),
              let alarmDate = alarm.nextAlarmDate(after: now) else {
            alarmId = nil
            state = .noAlarm
            return
        }
        alarmId = alarm.id
        if alarm.isSunriseLightEnabled {
            let rampStart = SunriseLightCurve.rampStart(alarmDate: alarmDate, durationMinutes: alarm.sunriseLightMinutes)
            state = .on(minutes: alarm.sunriseLightMinutes, rampStart: rampStart, alarmDate: alarmDate)
        } else {
            state = .off(alarmDate: alarmDate)
        }
    }

    /// Writes the light minutes (0 = off) on tonight's alarm.
    func setMinutes(_ minutes: Int) {
        guard let alarmId, minutes != selectedMinutes else { return }
        storage.updateSunriseLightMinutes(minutes, forAlarmId: alarmId)
        refresh()
        HapticManager.lightImpact()
        Analytics.featureUsed(minutes > 0 ? "sunrise_light_on" : "sunrise_light_off", source: "sleep_tab")
        NotificationCenter.default.post(name: .didChangeAlarms, object: self)
    }

    /// No alarm tonight: opens the new-alarm sheet on the Alarm tab.
    func requestCreateAlarm() {
        Analytics.featureUsed("alarm_add", source: "sleep_tab")
        NotificationCenter.default.post(name: .didRequestAddAlarm, object: nil)
    }
}

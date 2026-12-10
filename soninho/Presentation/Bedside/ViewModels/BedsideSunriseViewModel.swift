//
//  BedsideSunriseViewModel.swift
//  soninho
//
//  Drives the bedside sunrise light: while the screen is open (iPhone on the
//  nightstand, charging), it keeps the display awake and dim, then over the
//  alarm's light minutes raises the screen from black through red and orange
//  to a warm white, ending at the alarm time.
//
//  Brightness (João 10/12/2026): while waiting the screen brightness is never
//  touched — the user's own level stays. Only when the sunrise starts does the
//  screen go to full brightness; the user's level comes back when it ends.
//
//  Shared because two places need it: the Sleep tab starts it (with the night,
//  or from the tracking screen) and the app root draws it (below the ringing overlay, so the alarm screen still lands
//  on top). Nothing here can ring the alarm — AlarmKit / notifications do that
//  on their own, app open or not.
//

import Combine
import Foundation

// MARK: - Bedside Sunrise View Model
@MainActor
final class BedsideSunriseViewModel: ObservableObject {
    // MARK: - Singleton
    static let shared = BedsideSunriseViewModel()

    // MARK: - Constants
    private enum Constants {
        static let tickInterval: TimeInterval = 1
        /// The session ends by itself this long after the alarm time if
        /// nobody dismissed the alarm through the app.
        static let lingerAfterAlarm: TimeInterval = 60 * 60
        /// How often the plan is re-read before the ramp starts (an alarm
        /// edited mid-night moves the ramp with it).
        static let replanInterval: TimeInterval = 30
        /// Grace for the notification to ring first before this screen does.
        static let selfRingDelay: TimeInterval = 3
    }

    // MARK: - Published Properties
    @Published private(set) var isActive = false
    @Published private(set) var plan: BedsideSunrisePlan?
    @Published private(set) var light = SunriseLightCurve.state(progress: 0)
    @Published private(set) var now = Date()
    @Published private(set) var isCharging = false
    /// Minutes of soft sound before the alarm (nil = gradual wake off).
    @Published private(set) var soundRampMinutes: Int?

    // MARK: - Private Properties
    private var timer: AnyCancellable?
    private var cancellables = Set<AnyCancellable>()
    private var userBrightness: Double?
    /// True once this screen raised the brightness (the sunrise started).
    private var isBrightnessRaised = false
    private var isForcedFull = false
    private var isSceneActive = true
    private var lastPlanRefresh = Date.distantPast
    /// The alarm the plan points at — its sound and gradual-wake setting
    /// drive the pre-alarm sound ramp.
    private var alarm: AlarmModel?
    /// The occurrence this screen already rang itself (see ringIfNobodyDid).
    private var selfRungOccurrence: Date?
    private let storage: StorageService

    // MARK: - Computed Properties
    var hasReachedFullLight: Bool {
        isActive && light.progress >= 1
    }

    var isWaiting: Bool {
        light.progress <= 0
    }

    // MARK: - Init
    private init(storage: StorageService = .shared) {
        self.storage = storage
        observeAlarm()
    }

    // MARK: - Public Methods

    /// The plan the Sleep tab would start right now (nil = no alarm with the
    /// light on in the next hours).
    func upcomingPlan(now: Date = Date()) -> BedsideSunrisePlan? {
        BedsideSunrisePlan.next(from: storage.loadAlarms(), now: now)
    }

    /// Opens the bedside light for tonight's alarm. Returns false when there is
    /// no alarm with the light on in the next 18 hours.
    @discardableResult
    func start(source: String) -> Bool {
        guard !isActive, let plan = upcomingPlan() else { return false }
        self.plan = plan
        refreshAlarm(for: plan)
        userBrightness = nil
        isBrightnessRaised = false
        isForcedFull = false
        lastPlanRefresh = Date()
        isActive = true
        ScreenLight.keepAwake(true)
        ScreenLight.setBatteryMonitoring(true)
        startTimer()
        tick()
        HapticManager.lightImpact()
        Analytics.featureUsed("sunrise_light", source: source)
        return true
    }

    /// Closes the light and gives the screen back to the user's settings.
    func stop() {
        guard isActive else { return }
        timer?.cancel()
        timer = nil
        isActive = false
        plan = nil
        alarm = nil
        isForcedFull = false
        // Leaving the light means the sleeper is up: the soft sound goes too.
        // The alarm itself still rings at its time.
        WakeRampPlayer.shared.stop()
        ScreenLight.keepAwake(false)
        ScreenLight.setBatteryMonitoring(false)
        restoreUserBrightness()
        light = SunriseLightCurve.state(progress: 0)
    }

    /// iOS restores the user's brightness whenever the app leaves the
    /// foreground; coming back re-applies the curve where the clock says it is.
    func sceneDidChange(isActive active: Bool) {
        isSceneActive = active
        guard isActive else { return }
        if active {
            ScreenLight.keepAwake(true)
            tick()
        }
    }

    // MARK: - Private Methods
    private func startTimer() {
        timer?.cancel()
        timer = Timer.publish(every: Constants.tickInterval, on: .main, in: .common)
            .autoconnect()
            .sink { [weak self] _ in self?.tick() }
    }

    private func tick() {
        guard isActive, var plan else { return }
        let current = Date()
        now = current

        // Before the ramp, follow edits to the alarm (time, light minutes).
        if current < plan.rampStart, current.timeIntervalSince(lastPlanRefresh) >= Constants.replanInterval {
            lastPlanRefresh = current
            if let refreshed = upcomingPlan(now: current) {
                plan = refreshed
                self.plan = refreshed
                refreshAlarm(for: refreshed)
            }
        }

        if current.timeIntervalSince(plan.alarmDate) > Constants.lingerAfterAlarm {
            stop()
            return
        }

        let progress = isForcedFull
            ? 1
            : SunriseLightCurve.progress(at: current, alarmDate: plan.alarmDate, durationMinutes: plan.durationMinutes)
        light = SunriseLightCurve.state(progress: progress)
        isCharging = ScreenLight.isCharging

        applyBrightness()

        if let alarm, !isForcedFull {
            WakeRampPlayer.shared.startIfDue(alarm, alarmDate: plan.alarmDate, now: current, source: "bedside")
        }
        ringIfNobodyDid(plan: plan, now: current)
        logTick(current)
    }

    /// Foreground safety net. In front, nothing else rings the alarm when
    /// AlarmKit does not own it and notifications are off (the keep-alive only
    /// runs in background). A few seconds past the alarm time, if no ring has
    /// started, this screen starts the in-app ring itself.
    private func ringIfNobodyDid(plan: BedsideSunrisePlan, now: Date) {
        guard isSceneActive, let alarm,
              now.timeIntervalSince(plan.alarmDate) >= Constants.selfRingDelay,
              now.timeIntervalSince(plan.alarmDate) < Constants.lingerAfterAlarm,
              selfRungOccurrence != plan.alarmDate,
              !NotificationService.shared.isAlarmRinging,
              !SystemAlarmScheduler.owns(alarm.id.uuidString),
              !AlarmOccurrenceLedger.wasHandled(alarmId: alarm.id.uuidString, occurrence: plan.alarmDate)
        else { return }
        selfRungOccurrence = plan.alarmDate
        print("[Bedside] nothing rang at the alarm time — ringing in-app")
        NotificationService.shared.handleForegroundAlarm(
            alarmId: alarm.id.uuidString,
            soundName: alarm.sound.rawValue,
            volume: Float(alarm.volume),
            vibration: alarm.vibrationEnabled
        )
    }

    /// Waiting: the user's brightness, untouched. Sunrise: full brightness.
    /// Never while a system permission prompt is up, and never from behind.
    private func applyBrightness() {
        guard isSceneActive, !PermissionPrompt.isPending else { return }
        if isWaiting {
            restoreUserBrightness()
            return
        }
        if !isBrightnessRaised {
            userBrightness = ScreenLight.brightness
            isBrightnessRaised = true
        }
        ScreenLight.setBrightness(SunriseLightCurve.fullBrightness)
    }

    /// Gives the screen back the level the user had before the sunrise.
    private func restoreUserBrightness() {
        defer {
            userBrightness = nil
            isBrightnessRaised = false
        }
        guard isBrightnessRaised, let userBrightness, isSceneActive else { return }
        ScreenLight.setBrightness(userBrightness)
    }

    private func refreshAlarm(for plan: BedsideSunrisePlan) {
        alarm = storage.loadAlarms().first { $0.id == plan.alarmId }
        soundRampMinutes = alarm.flatMap { WakeRampCurve.duration(for: $0) }.map { Int($0 / 60) }
    }

    /// Device evidence for QA: one line a minute while waiting, every 10 s
    /// during the ramp (brightness the screen actually reports).
    private func logTick(_ current: Date) {
        let second = Calendar.current.component(.second, from: current)
        guard isWaiting ? second == 0 : second % 10 == 0 else { return }
        print("[Bedside] progress=\(String(format: "%.2f", light.progress)) raised=\(isBrightnessRaised) screen=\(String(format: "%.2f", ScreenLight.brightness)) charging=\(isCharging) ramp=\(WakeRampPlayer.shared.isRamping)")
    }

    /// A smart alarm can ring before the fixed time: the light then goes to
    /// full at once. Completing the alarm in the app closes the light.
    private func observeAlarm() {
        NotificationService.shared.$isAlarmRinging
            .removeDuplicates()
            .sink { [weak self] ringing in
                guard let self, ringing, self.isActive else { return }
                self.isForcedFull = true
                self.tick()
            }
            .store(in: &cancellables)

        NotificationCenter.default.publisher(for: .didCompleteAlarm)
            .receive(on: DispatchQueue.main)
            .sink { [weak self] _ in self?.stop() }
            .store(in: &cancellables)
    }

    // MARK: - Debug
    #if DEBUG
    /// Starts the light against a plan built from the arguments, without
    /// touching the stored alarms — for screenshots and QA of the curve.
    func debugStart(alarmDate: Date, durationMinutes: Int) {
        guard !isActive else { return }
        plan = BedsideSunrisePlan(alarmId: UUID(), alarmDate: alarmDate, durationMinutes: durationMinutes)
        userBrightness = nil
        isBrightnessRaised = false
        lastPlanRefresh = .distantFuture
        isActive = true
        ScreenLight.keepAwake(true)
        startTimer()
        tick()
    }
    #endif
}

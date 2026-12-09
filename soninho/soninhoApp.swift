//
//  soninhoApp.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import SwiftUI
import UserNotifications
import PaywallKit
import FirebaseCrashlytics

@main
struct SoninhoApp: App {
    // MARK: - Properties
    @StateObject private var storageService = StorageService.shared
    @StateObject private var notificationService = NotificationService.shared
    @StateObject private var bedsideLight = BedsideSunriseViewModel.shared
    @State private var isOnboardingComplete: Bool
    @Environment(\.scenePhase) private var scenePhase

    // MARK: - Init
    init() {
        Analytics.configure()
        // MARK: - Analytics hooks
        PaywallAnalytics.onEvent = { name, params in Analytics.log(name, params) }
        // PaywallKit crash reporting (taxonomy §6, LEARNINGS #152): paywall_source / products_state keys,
        // breadcrumbs and a non-fatal per StoreKit error or paywall shown without prices. A cancel never lands here.
        PaywallDiagnostics.onSetKey = { key, value in Crashlytics.crashlytics().setCustomValue(value, forKey: key) }
        PaywallDiagnostics.onLog = { message in Crashlytics.crashlytics().log(message) }
        PaywallDiagnostics.onNonFatal = { error, info in Crashlytics.crashlytics().record(error: error, userInfo: info) }
        ReviewService.shared.onEvent = { name, params in Analytics.log(name, params) }
        SunriseFeaturePoll.start()
        StoreKitManager.shared.configure(
            weekly: AppConstants.weeklyProductId,
            yearly: AppConstants.yearlyProductId
        )

        #if DEBUG
        // -gambitState <name>: open straight in a named state, animations off
        // (tools/sim-capture/capture_states.py). Before anything reads state.
        GambitTestState.bootstrap()
        DebugAutomation.applyTestStateSeeds()
        #endif

        let skipOnboarding = TestStates.onboardingCompleteOverride ?? StorageService.shared.hasCompletedOnboarding
        _isOnboardingComplete = State(initialValue: skipOnboarding)
        configureAppearance()
        configureNotifications()
        // Tones ship in the bundle now; drop the WAVs the old on-device
        // generator wrote (off the main thread, it touches the disk).
        Task.detached(priority: .utility) {
            AlarmTones.removeLegacyFilesIfNeeded()
        }
        // Prepare audio session early so background audio works immediately
        BackgroundAlarmPlayer.shared.prepare()

        #if DEBUG
        Task { @MainActor in
            DebugAutomation.runIfRequested()
        }
        #endif
    }

    // MARK: - View Body
    var body: some Scene {
        WindowGroup {
            ZStack {
                Group {
                    if let paywallMode = TestStates.rootPaywallMode {
                        PaywallView(isPresented: .constant(true), mode: paywallMode)
                    } else if isOnboardingComplete {
                        MainTabView()
                            .environmentObject(storageService)
                            .environmentObject(notificationService)
                            .transition(.push(from: .trailing))
                    } else {
                        OnboardingView(isOnboardingComplete: $isOnboardingComplete)
                            .environmentObject(storageService)
                            .transition(.push(from: .trailing))
                    }
                }
                // Onboarding → paywall → app is one sideways push, same curve as
                // OnboardingView's stages, never a cross-fade.
                .animation(.easeInOut(duration: 0.35), value: isOnboardingComplete)

                // Bedside sunrise light — under the alarm overlay, so the
                // ringing screen always lands on top of it.
                if bedsideLight.isActive {
                    BedsideSunriseView()
                        .transition(.opacity)
                        .zIndex(50)
                }

                // Full-screen alarm overlay
                if notificationService.isAlarmRinging {
                    AlarmRingingView()
                        .environmentObject(notificationService)
                        .transition(.opacity.combined(with: .scale(scale: 1.05)))
                        .zIndex(100)
                }
            }
            .animation(.spring(response: 0.4), value: notificationService.isAlarmRinging)
            .animation(.easeInOut(duration: 0.6), value: bedsideLight.isActive)
            .preferredColorScheme(.dark)
            .gambitTestMode()
            .onChange(of: isOnboardingComplete) { _, newValue in
                storageService.hasCompletedOnboarding = newValue
            }
            .onChange(of: scenePhase) { _, newPhase in
                handleScenePhaseChange(newPhase)
            }
            .onReceive(NotificationCenter.default.publisher(for: .systemAlarmStopped)) { note in
                // AlarmKit's alert only stops its own sound. The wake-up itself
                // resumes here, so the mission still has to be cleared.
                guard let alarmId = note.userInfo?["alarmId"] as? String,
                      let uuid = UUID(uuidString: alarmId),
                      let alarm = StorageService.shared.loadAlarms().first(where: { $0.id == uuid })
                else { return }
                notificationService.handleForegroundAlarm(
                    alarmId: alarmId,
                    soundName: alarm.sound.rawValue,
                    volume: Float(alarm.volume),
                    vibration: alarm.vibrationEnabled
                )
            }
            .onReceive(NotificationCenter.default.publisher(for: .didCompleteAlarm)) { _ in
                // App-scope finisher: saving the night must not depend on the
                // monitor singleton or the Sleep tab having been touched this
                // launch. Idempotent — the first finisher wins, and it records
                // the review aha-moment exactly once (an extra event here used
                // to count night one twice).
                SleepNightRecorder.finishTrackedNight()
            }
            .onAppear {
                handleAppLaunch()
            }
            .onOpenURL { url in
                handleDeepLink(url)
            }
        }
    }

    // MARK: - Deep Links
    /// `soninho://alarm` (or `soninho://` / `soninho://home`) opens the Alarm tab,
    /// `soninho://sleep` the Sleep tab. Before onboarding is done the link is ignored.
    private func handleDeepLink(_ url: URL) {
        guard let link = DeepLink(url: url) else { return }
        Analytics.log("feature_used", ["name": "deeplink", "source": link.rawValue])
        guard isOnboardingComplete else { return }
        switch link {
        case .home, .alarm:
            NotificationCenter.default.post(name: .didRequestSwitchToAlarmTab, object: nil)
        case .sleep:
            NotificationCenter.default.post(name: .didRequestSwitchToSleepTab, object: nil)
        }
    }

    // MARK: - App Lifecycle
    private func handleAppLaunch() {
        // Attach the hidden volume control so the alarm can blast at max volume.
        SystemVolume.prepare()

        // Auto-start the sleep night at bedtime while the app is in foreground.
        SleepAutoStart.startForegroundMonitor()

        // Schedule all enabled alarms on every app launch
        Task {
            await notificationService.scheduleAllEnabledAlarms()
        }
    }

    private func handleScenePhaseChange(_ phase: ScenePhase) {
        switch phase {
        case .active:
            // One calendar day of use for the feature poll's display rule.
            FeaturePollService.shared.recordUse()
            // Stop background keep-alive when app is fully in foreground
            BackgroundAlarmPlayer.shared.stopBackgroundKeepAlive()
            Task {
                await notificationService.checkAuthorizationStatus()
                await notificationService.scheduleAllEnabledAlarms()
            }
        case .inactive:
            // NOT here: .inactive also fires for Control Center, the app
            // switcher and incoming calls — starting the solo playback session
            // there stole the user's music on every swipe. .background is soon
            // enough (the audio background mode covers the transition).
            break
        case .background:
            // Ensure background keep-alive is running
            if !BackgroundAlarmPlayer.shared.isBackgroundActive {
                BackgroundAlarmPlayer.shared.startBackgroundKeepAlive()
            }
        @unknown default:
            break
        }
    }

    // MARK: - Configuration
    private func configureNotifications() {
        // Set notification delegate
        UNUserNotificationCenter.current().delegate = NotificationDelegate.shared
    }

    private func configureAppearance() {
        // Page control
        UIPageControl.appearance().currentPageIndicatorTintColor = UIColor(AppColors.primary)
        UIPageControl.appearance().pageIndicatorTintColor = UIColor(AppColors.surfaceSecondary)

        // iOS 26 draws the navigation and tab bars in Liquid Glass; an opaque
        // custom appearance would replace the glass with a flat bar.
        if #available(iOS 26.0, *) { return }

        let navigationBarAppearance = UINavigationBarAppearance()
        navigationBarAppearance.configureWithOpaqueBackground()
        navigationBarAppearance.backgroundColor = UIColor(AppColors.background)
        navigationBarAppearance.shadowColor = .clear
        navigationBarAppearance.titleTextAttributes = [.foregroundColor: UIColor(AppColors.textPrimary)]
        navigationBarAppearance.largeTitleTextAttributes = [.foregroundColor: UIColor(AppColors.textPrimary)]

        UINavigationBar.appearance().standardAppearance = navigationBarAppearance
        UINavigationBar.appearance().compactAppearance = navigationBarAppearance
        UINavigationBar.appearance().scrollEdgeAppearance = navigationBarAppearance

        let tabBarAppearance = UITabBarAppearance()
        tabBarAppearance.configureWithOpaqueBackground()
        tabBarAppearance.backgroundColor = UIColor(AppColors.surface)

        UITabBar.appearance().standardAppearance = tabBarAppearance
        UITabBar.appearance().scrollEdgeAppearance = tabBarAppearance
    }
}

//
//  ScreenLight.swift
//  soninho
//
//  Screen brightness and auto-lock for the bedside sunrise light.
//
//  iOS rules this works within (and the reason the light needs the app open):
//  - `brightness` set by an app only lasts while the app is in the foreground;
//    the system restores the user's level when the app leaves or the screen
//    locks, and an app in the background cannot turn the screen on.
//  - `isIdleTimerDisabled` keeps the screen from auto-locking only while the
//    app is frontmost.
//

import UIKit

// MARK: - Screen Light
@MainActor
enum ScreenLight {

    // MARK: - Computed Properties
    private static var screen: UIScreen? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let active = scenes.first { $0.activationState == .foregroundActive } ?? scenes.first
        return active?.screen
    }

    static var brightness: Double {
        Double(screen?.brightness ?? 0.5)
    }

    static var isCharging: Bool {
        let device = UIDevice.current
        device.isBatteryMonitoringEnabled = true
        return device.batteryState == .charging || device.batteryState == .full
    }

    // MARK: - Public Methods
    static func setBrightness(_ value: Double) {
        screen?.brightness = CGFloat(min(1, max(0, value)))
    }

    static func keepAwake(_ awake: Bool) {
        UIApplication.shared.isIdleTimerDisabled = awake
    }

    static func setBatteryMonitoring(_ enabled: Bool) {
        UIDevice.current.isBatteryMonitoringEnabled = enabled
    }
}

//
//  PermissionPrompt.swift
//  soninho
//
//  Asks for what a tracked night needs (microphone, Motion & Fitness) in
//  context — on the Sleep tab, at the user's normal brightness, before the
//  night starts — so the system prompt is never shown over a dimmed or dark
//  screen (João 10/12/2026). While a prompt is up, nothing may dim the screen.
//

import AVFoundation
import CoreMotion
import Foundation

// MARK: - Permission Prompt
@MainActor
enum PermissionPrompt {

    // MARK: - Properties
    /// True while a system permission prompt may be on screen.
    private(set) static var isPending = false

    // MARK: - Public Methods

    /// Shows the microphone and Motion & Fitness prompts that were never
    /// answered, one after the other. Returns when both are settled.
    static func requestSleepPermissions() async {
        guard !UserDefaults.standard.bool(forKey: "QASkipPermissionPrompts") else { return }
        isPending = true
        defer { isPending = false }

        if microphoneUndetermined {
            let granted = await requestMicrophone()
            Analytics.permissionResult("microphone", granted: granted)
        }
        if motionUndetermined {
            await requestMotion()
        }
    }

    // MARK: - Private Methods
    private static var microphoneUndetermined: Bool {
        AVAudioApplication.shared.recordPermission == .undetermined
    }

    private static var motionUndetermined: Bool {
        CMMotionActivityManager.isActivityAvailable()
            && CMMotionActivityManager.authorizationStatus() == .notDetermined
    }

    private static func requestMicrophone() async -> Bool {
        await withCheckedContinuation { continuation in
            AVAudioApplication.requestRecordPermission { granted in
                continuation.resume(returning: granted)
            }
        }
    }

    /// A one-minute activity query is the documented way to raise the
    /// Motion & Fitness prompt; its handler runs once the user answered.
    private static func requestMotion() async {
        let manager = CMMotionActivityManager()
        let now = Date()
        await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
            manager.queryActivityStarting(from: now.addingTimeInterval(-60), to: now, to: .main) { _, _ in
                continuation.resume()
            }
        }
        Analytics.permissionResult("motion", granted: CMMotionActivityManager.authorizationStatus() == .authorized)
    }
}

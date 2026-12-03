//
//  NotificationService+Requests.swift
//  soninho
//
//  Building one alarm notification request, and reading back what is
//  pending. Split from NotificationService.swift to keep it under 600 lines.
//

import Foundation
import UserNotifications

// MARK: - Notification Requests
extension NotificationService {
    // MARK: - Schedule Single Notification
    func scheduleNotification(
        alarm: AlarmModel,
        dateComponents: DateComponents,
        repeats: Bool,
        identifier: String,
    ) async {
        let content = UNMutableNotificationContent()

        content.title = String(localized: "alarm_notification_title")
        content.body = alarm.label ?? String(localized: "alarm_notification_body")

        content.categoryIdentifier = Constants.alarmCategoryIdentifier
        content.interruptionLevel = .timeSensitive
        content.sound = AlarmTones.notificationSound(for: alarm.sound)

        content.userInfo = [
            "alarmId": alarm.id.uuidString,
            "isSmartAlarm": alarm.isSmartAlarm,
            "soundName": alarm.sound.rawValue,
            "volume": alarm.volume,
            "vibrationEnabled": alarm.vibrationEnabled
        ]

        let trigger = UNCalendarNotificationTrigger(dateMatching: dateComponents, repeats: repeats)

        let request = UNNotificationRequest(
            identifier: identifier,
            content: content,
            trigger: trigger
        )

        do {
            try await notificationCenter.add(request)
            let nextDate = trigger.nextTriggerDate()
            print("[\(identifier)] Scheduled for: \(nextDate?.description ?? "unknown") repeats=\(repeats)")
        } catch {
            print("Failed to schedule [\(identifier)]: \(error)")
        }
    }

    // MARK: - Pending Alarms
    func getNextScheduledAlarm() async -> Date? {
        await refreshPendingNotifications()

        let alarmNotifications = pendingNotifications.filter {
            $0.content.categoryIdentifier == Constants.alarmCategoryIdentifier
        }

        let dates = alarmNotifications.compactMap { request -> Date? in
            if let trigger = request.trigger as? UNCalendarNotificationTrigger {
                return trigger.nextTriggerDate()
            } else if let trigger = request.trigger as? UNTimeIntervalNotificationTrigger {
                return trigger.nextTriggerDate()
            }
            return nil
        }

        return dates.min()
    }

    // MARK: - Debug
    func printPendingNotifications() async {
        await refreshPendingNotifications()
        print("=== Pending Notifications (\(pendingNotifications.count)) ===")
        for request in pendingNotifications {
            if let trigger = request.trigger as? UNCalendarNotificationTrigger {
                print("ID: \(request.identifier)")
                print("Next trigger: \(trigger.nextTriggerDate()?.description ?? "nil")")
                print("Repeats: \(trigger.repeats)")
                print("Content: \(request.content.title) - \(request.content.body)")
                print("---")
            } else if let trigger = request.trigger as? UNTimeIntervalNotificationTrigger {
                print("ID: \(request.identifier) (interval: \(trigger.timeInterval)s)")
                print("---")
            }
        }
    }
}

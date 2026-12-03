//
//  StatisticsViewModel.swift
//  soninho
//
//  Created by João Flores on 28/01/26.
//

import Foundation
import Combine

// MARK: - Time Period
enum TimePeriod: String, CaseIterable, Identifiable {
    /// Every tracked night, newest first, instead of charts for a time window.
    case history = "history"
    case week = "week"
    case month = "month"
    case year = "year"

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .week: return String(localized: "period_week")
        case .month: return String(localized: "period_month")
        case .year: return String(localized: "period_year")
        case .history: return String(localized: "stats_history")
        }
    }

    var days: Int {
        switch self {
        case .week: return 7
        case .month: return 30
        case .year: return 365
        case .history: return 36_500
        }
    }
}

// MARK: - Statistics ViewModel
@MainActor
final class StatisticsViewModel: ObservableObject {
    // MARK: - Dependencies
    private let storageService: StorageService

    // MARK: - Published Properties
    @Published var selectedPeriod: TimePeriod = .history
    @Published var records: [SleepRecord] = []
    @Published var statistics: SleepStatistics?
    @Published var isLoading = false

    // MARK: - Computed Properties
    var averageDuration: String {
        guard let stats = statistics else { return "--" }
        return stats.averageDuration.hoursMinutesString
    }

    var averageQuality: Int {
        statistics?.averageQualityScore ?? 0
    }

    var averageBedtime: String {
        guard let bedtime = statistics?.averageBedtime else { return "--" }
        return bedtime.timeString
    }

    var averageWakeTime: String {
        guard let wakeTime = statistics?.averageWakeTime else { return "--" }
        return wakeTime.timeString
    }

    /// Average still sleep (what the engine calls deep + REM — both only
    /// mean "no movement").
    var averageStillSleep: String {
        guard let stats = statistics else { return "--" }
        return stats.averageStillSleep.hoursMinutesString
    }

    /// Average restless sleep (the engine's "light": asleep but moving).
    var averageRestlessSleep: String {
        guard let stats = statistics else { return "--" }
        return stats.averageLightSleep.hoursMinutesString
    }

    var averageAwake: String {
        guard let stats = statistics else { return "--" }
        return stats.averageAwake.hoursMinutesString
    }

    /// nil until enough same-engine nights exist — the chip is hidden rather
    /// than presenting a hardcoded "stable" as a finding.
    var sleepTrend: SleepTrend? {
        statistics?.sleepTrend
    }

    /// Nights in the period left out of the averages (limited data).
    var excludedCount: Int {
        statistics?.excludedCount ?? 0
    }

    /// Whether any night in the period has enough data to average.
    var hasReliableNights: Bool {
        !(statistics?.reliableRecords.isEmpty ?? true)
    }

    var consistencyScore: Int {
        // Bed times are real even when the sensor was not; naps are not nights.
        let records = self.records.filter { $0.totalDuration >= SleepRecord.ReliabilityThreshold.minimumDuration }
        guard records.count >= 3 else { return 0 }

        // Calculate based on variance in bedtime — handle overnight times
        // Hours before noon get +24 so 1AM=25, 2AM=26, etc. to average with 22-23 PM
        let bedtimes = records.map { record -> Int in
            let hour = record.startTime.hour
            let adjustedHour = hour < 12 ? hour + 24 : hour
            return adjustedHour * 60 + record.startTime.minute
        }
        let avgBedtime = bedtimes.reduce(0, +) / bedtimes.count

        let variance = bedtimes.reduce(0) { sum, time in
            sum + abs(time - avgBedtime)
        } / bedtimes.count

        // Linear penalty: 0 min of mean bedtime deviation = 100, 60 min = 0.
        let score = max(0, min(100, 100 - (variance * 100 / 60)))
        return score
    }

    var sleepGoalHours: Double {
        storageService.sleepGoalHours
    }

    var sleepGoalProgress: Double {
        guard let stats = statistics else { return 0 }
        let avgHours = stats.averageDuration / 3600
        return min(avgHours / sleepGoalHours, 1.0)
    }

    var daysMetGoal: Int {
        let goalSeconds = sleepGoalHours * 3600
        return (statistics?.reliableRecords ?? []).filter { $0.totalDuration >= goalSeconds }.count
    }

    var totalDaysTracked: Int {
        statistics?.reliableRecords.count ?? 0
    }

    // MARK: - Private Properties
    private var hasLoadedOnce = false
    private var isCurrentlyLoading = false
    private var cancellables = Set<AnyCancellable>()

    // MARK: - Init
    init(storageService: StorageService = .shared) {
        self.storageService = storageService
        observeNotifications()
    }

    // MARK: - Public Methods
    /// Estatísticas analyzes the nights tracked inside Soninho (the Sleep tab).
    /// It reads only the local tracker cache — never HealthKit — so this screen
    /// is purely the app's own sleep analysis.
    func loadData() async {
        guard !isCurrentlyLoading else { return }
        isCurrentlyLoading = true

        if !hasLoadedOnce {
            isLoading = true
        }

        let cutoffDate = Date().addingTimeInterval(-Double(selectedPeriod.days) * 86400)

        records = storageService.loadCachedSleepRecords()
            .filter { $0.startTime > cutoffDate }
            .sorted { $0.endTime > $1.endTime }

        statistics = records.isEmpty ? nil : SleepStatistics(records: records)
        isLoading = false
        hasLoadedOnce = true
        isCurrentlyLoading = false
    }

    func changePeriod(_ period: TimePeriod) {
        selectedPeriod = period
        Task {
            await loadData()
        }
    }

    private func observeNotifications() {
        NotificationCenter.default.publisher(for: StorageService.sleepRecordsDidChangeNotification)
            .receive(on: DispatchQueue.main)
            .sink { [weak self] _ in
                Task { [weak self] in
                    await self?.loadData()
                }
            }
            .store(in: &cancellables)

        NotificationCenter.default.publisher(for: .didSwitchToDataTab)
            .receive(on: DispatchQueue.main)
            .sink { [weak self] _ in
                Task { [weak self] in
                    await self?.loadData()
                }
            }
            .store(in: &cancellables)
    }
}

//
//  FeaturePoll.swift
//  Sunrise
//
//  GENERATED from GambitCoreKit (branch feature/feature-poll) by Scripts/make_feature_poll_port.py —
//  edit the kit and re-run, never this file. One-tap feature poll (card #375, 08/12/2026) for an app
//  that does not use the kit: display rule (FeaturePollRule), config, payload and service.
//

import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

// MARK: - ===== FeaturePoll.swift (GambitCoreKit) =====

public enum FeaturePollRule {
    /// Different calendar days with the app opened.
    public static let minDistinctDays = 5
    /// Days since install (Documents folder creation, else the first recorded use).
    public static let minDaysSinceInstall = 7
    /// How long "Recebido, obrigado!" stays before the card leaves.
    public static let thanksDuration: TimeInterval = 2.5

    /// Shown once only: answered, dismissed or already shown in an earlier session = retired.
    /// Never under onboarding / paywall (`isBlocked`), never in the session the review prompt
    /// was requested, never in the first session after an app update.
    public static func isEligible(
        distinctUseDays: Int,
        daysSinceInstall: Int?,
        isRetired: Bool,
        isBlocked: Bool,
        reviewRequestedThisSession: Bool,
        isFirstSessionAfterUpdate: Bool
    ) -> Bool {
        guard !isRetired, !isBlocked, !reviewRequestedThisSession, !isFirstSessionAfterUpdate else { return false }
        guard let days = daysSinceInstall, days >= minDaysSinceInstall else { return false }
        return distinctUseDays >= minDistinctDays
    }
}

// MARK: - Option

public struct FeaturePollOption: Identifiable, Hashable, Sendable {
    /// Reaches GA4 and the server: `^[a-z0-9_]{1,30}$` ("weekly_menu").
    public let id: String
    public let title: String

    public init(id: String, title: String) {
        self.id = id
        self.title = title
    }

    /// The open answer: always last, opens the suggestion sheet.
    public static let otherID = "other"
}

// MARK: - Strings

public struct FeaturePollStrings: Sendable {
    public var title: String
    public var subtitle: String
    public var other: String
    public var close: String
    public var thanksTitle: String
    public var thanksBody: String

    /// pt / en / es defaults (UX-DECISIONS.md copy); apps with more languages pass their own.
    public init(languageCode: String) {
        let lang = String(languageCode.prefix(2)).lowercased()
        func pick(_ en: String, _ pt: String, _ es: String) -> String {
            switch lang {
            case "pt": return pt
            case "es": return es
            default: return en
            }
        }
        title = pick("What do you want to see first?", "O que você quer ver primeiro?", "¿Qué quieres ver primero?")
        subtitle = pick("One tap answers. The people who use it decide what comes next.",
                        "Um toque responde. Quem usa decide o que vem depois.",
                        "Un toque responde. Quien la usa decide lo que viene después.")
        other = pick("Something else…", "Outra coisa…", "Otra cosa…")
        close = pick("Close", "Fechar", "Cerrar")
        thanksTitle = pick("Got it, thank you!", "Recebido, obrigado!", "¡Recibido, gracias!")
        thanksBody = pick("Your answer counts toward the next version.",
                          "Sua resposta entra na conta da próxima versão.",
                          "Tu respuesta cuenta para la próxima versión.")
    }

    public init(title: String, subtitle: String, other: String, close: String, thanksTitle: String, thanksBody: String) {
        self.title = title
        self.subtitle = subtitle
        self.other = other
        self.close = close
        self.thanksTitle = thanksTitle
        self.thanksBody = thanksBody
    }
}

// MARK: - Style

/// The app's own card surface and text colors; `accent` = the app's primary.
public struct FeaturePollStyle: Sendable {
    public var accent: Color
    public var cardBackground: Color
    public var textPrimary: Color
    public var textSecondary: Color
    public var outline: Color
    public var cornerRadius: CGFloat
    public var shadowOpacity: Double

    public init(accent: Color, cardBackground: Color, textPrimary: Color, textSecondary: Color,
                outline: Color? = nil, cornerRadius: CGFloat = 20, shadowOpacity: Double = 0) {
        self.accent = accent
        self.cardBackground = cardBackground
        self.textPrimary = textPrimary
        self.textSecondary = textSecondary
        self.outline = outline ?? textSecondary.opacity(0.45)
        self.cornerRadius = cornerRadius
        self.shadowOpacity = shadowOpacity
    }
}

// MARK: - Context

/// Who answered, in buckets only (read when the answer is sent).
public struct FeaturePollContext: Sendable {
    public var coreActionCount: Int?
    public var isPro: Bool

    public init(coreActionCount: Int? = nil, isPro: Bool = false) {
        self.coreActionCount = coreActionCount
        self.isPro = isPro
    }
}

// MARK: - Config

public struct FeaturePollConfig: Sendable {
    public static let defaultEndpoint = URL(string: "https://gambitstudiotech.com/api/suggest.php")!

    /// Stable per poll ("premium_v1"); a new id = a new poll that may show again.
    public var pollID: String
    /// Server file name, same slug as the suggestion box ("cronograma_capilar").
    public var appSlug: String
    public var options: [FeaturePollOption]
    public var strings: FeaturePollStrings
    public var style: FeaturePollStyle
    public var languageCode: String
    /// Analytics + server `source` of the card ("home_card").
    public var source: String
    public var endpoint: URL
    public var bundleID: String
    public var appVersion: String
    public var context: @MainActor @Sendable () -> FeaturePollContext

    public init(
        pollID: String = "premium_v1",
        appSlug: String,
        options: [FeaturePollOption],
        strings: FeaturePollStrings,
        style: FeaturePollStyle,
        languageCode: String,
        source: String = "home_card",
        endpoint: URL = FeaturePollConfig.defaultEndpoint,
        bundleID: String = Bundle.main.bundleIdentifier ?? "",
        appVersion: String = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "",
        context: @escaping @MainActor @Sendable () -> FeaturePollContext = { FeaturePollContext() }
    ) {
        self.pollID = pollID
        self.appSlug = appSlug
        self.options = options
        self.strings = strings
        self.style = style
        self.languageCode = languageCode
        self.source = source
        self.endpoint = endpoint
        self.bundleID = bundleID
        self.appVersion = appVersion
        self.context = context
    }
}

// MARK: - Analytics event

public struct FeaturePollEvent: Sendable {
    public enum Kind: String, Sendable {
        /// The card entered the screen (≥ 50% visible) — the once-only session is used up.
        case shown = "feature_poll_shown"
        /// poll_id, option, position (1-based, after the per-user shuffle).
        case answered = "feature_poll_answered"
        case dismissed = "feature_poll_dismissed"
    }

    public let kind: Kind
    public let pollID: String
    public let details: [String: String]

    public var name: String { kind.rawValue }
    /// Ready for `Analytics.logEvent(name, parameters:)`.
    public var parameters: [String: String] { details.merging(["poll_id": pollID]) { current, _ in current } }
}

// MARK: - Payload

/// One line in ~/suggestions/<app>.jsonl with "kind": "poll" (api/suggest.php).
struct FeaturePollPayload: Codable, Equatable, Sendable {
    var kind = "poll"
    let suggestionID: String
    let app: String
    let appVersion: String
    let locale: String
    let pollID: String
    let option: String
    let position: Int
    var text = ""
    let source: String
    let daysSinceInstall: String
    let coreActionCount: String
    let isPro: Bool
    let ios: String

    enum CodingKeys: String, CodingKey {
        case kind, app, locale, option, position, text, source, ios
        case suggestionID = "suggestion_id"
        case appVersion = "app_version"
        case pollID = "poll_id"
        case daysSinceInstall = "days_since_install"
        case coreActionCount = "core_action_count"
        case isPro = "is_pro"
    }

    /// 0-1 · 2-7 · 8-30 · 30+ (same buckets as the suggestion box).
    static func daysBucket(_ days: Int?) -> String {
        guard let days else { return "" }
        switch days {
        case ...1: return "0-1"
        case 2...7: return "2-7"
        case 8...30: return "8-30"
        default: return "30+"
        }
    }

    /// 0 · 1-2 · 3-5 · 6-10 · 11+
    static func countBucket(_ count: Int?) -> String {
        guard let count else { return "" }
        switch count {
        case ...0: return "0"
        case 1...2: return "1-2"
        case 3...5: return "3-5"
        case 6...10: return "6-10"
        default: return "11+"
        }
    }
}

// MARK: - ===== FeaturePollService.swift (GambitCoreKit) =====

public enum FeaturePollPhase: Equatable, Sendable {
    case question
    case thanks
    case closed
}

// MARK: - Service

@MainActor
public final class FeaturePollService: ObservableObject {
    // MARK: - Singleton
    public static let shared = FeaturePollService()

    // MARK: - Hooks
    public var onEvent: ((FeaturePollEvent) -> Void)?

    // MARK: - Storage keys
    nonisolated static let useDaysKey = "gck.poll.useDays"
    nonisolated static let firstUseKey = "gck.poll.firstUse"
    nonisolated static let lastVersionKey = "gck.poll.lastVersion"
    nonisolated static let retiredPrefix = "gck.poll.retired."
    nonisolated static let orderPrefix = "gck.poll.order."
    nonisolated static let pendingKey = "gck.poll.pending"
    /// Enough to decide the rule; the list never grows past this.
    nonisolated static let maxStoredDays = 31
    nonisolated static let maxPending = 20

    /// DEBUG builds only: launch argument `-featurePollPreview` opens the card regardless of the
    /// rule (screenshots / UX review). Release builds never read it.
    nonisolated static var isPreviewLaunch: Bool {
        #if DEBUG
        return ProcessInfo.processInfo.arguments.contains("-featurePollPreview")
        #else
        return false
        #endif
    }

    // MARK: - Dependencies
    let defaults: UserDefaults
    /// Install date; default = creation of the app's Documents folder.
    let installDate: () -> Date?

    // MARK: - Session state
    @Published public private(set) var phase: FeaturePollPhase = .question
    /// True once the card entered the screen in this process: the review prompt waits for the next session.
    @Published public private(set) var isCardVisibleThisSession = false
    @Published public private(set) var reviewRequestedThisSession = false
    @Published public private(set) var isFirstSessionAfterUpdate = false
    private var didStartSession = false
    private var isFlushing = false

    // MARK: - Init
    init(defaults: UserDefaults = .standard, installDate: @escaping () -> Date? = FeaturePollService.documentsCreationDate) {
        self.defaults = defaults
        self.installDate = installDate
    }

    // MARK: - Session
    /// Once per launch: flags the first session after an update, records today's use and
    /// re-sends any vote that did not reach the server.
    public func startSession(appVersion: String = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "",
                             now: Date = Date()) {
        guard !didStartSession else { return }
        didStartSession = true
        let previous = defaults.string(forKey: Self.lastVersionKey)
        isFirstSessionAfterUpdate = previous != nil && previous != appVersion
        defaults.set(appVersion, forKey: Self.lastVersionKey)
        recordUse(now: now)
        flushPending()
    }

    /// One calendar day per call at most (call it when the app becomes active).
    public func recordUse(now: Date = Date()) {
        if defaults.object(forKey: Self.firstUseKey) == nil {
            defaults.set(now.timeIntervalSince1970, forKey: Self.firstUseKey)
        }
        var days = defaults.stringArray(forKey: Self.useDaysKey) ?? []
        let key = Self.dayKey(now)
        guard !days.contains(key), days.count < Self.maxStoredDays else { return }
        days.append(key)
        defaults.set(days, forKey: Self.useDaysKey)
    }

    public func noteReviewRequested() {
        reviewRequestedThisSession = true
    }

    // MARK: - Rule inputs
    public var distinctUseDays: Int { (defaults.stringArray(forKey: Self.useDaysKey) ?? []).count }

    public func daysSinceInstall(now: Date = Date()) -> Int? {
        let firstUse = defaults.object(forKey: Self.firstUseKey) as? Double
        let start = installDate() ?? firstUse.map { Date(timeIntervalSince1970: $0) }
        guard let start else { return nil }
        return max(0, Calendar.current.dateComponents([.day], from: start, to: now).day ?? 0)
    }

    public func isRetired(pollID: String) -> Bool {
        defaults.bool(forKey: Self.retiredPrefix + pollID)
    }

    // MARK: - Display
    /// The Home asks this every render. `isBlocked` = onboarding or paywall on screen.
    public func shouldShow(pollID: String, isBlocked: Bool, now: Date = Date()) -> Bool {
        if phase == .closed { return false }
        // Already on screen this session: it stays until answered or closed.
        if isCardVisibleThisSession { return !isBlocked || phase == .thanks }
        if Self.isPreviewLaunch { return !isBlocked }
        return FeaturePollRule.isEligible(
            distinctUseDays: distinctUseDays,
            daysSinceInstall: daysSinceInstall(now: now),
            isRetired: isRetired(pollID: pollID),
            isBlocked: isBlocked,
            reviewRequestedThisSession: reviewRequestedThisSession,
            isFirstSessionAfterUpdate: isFirstSessionAfterUpdate
        )
    }

    /// The card entered the screen: the once-only showing is used up (never again in a later session).
    public func noteVisible(pollID: String) {
        guard !isCardVisibleThisSession else { return }
        isCardVisibleThisSession = true
        retire(pollID: pollID)
        emit(.shown, pollID: pollID)
    }

    /// The 3 options in this user's order (shuffled once, then fixed), "other" never included.
    public func orderedOptions(_ config: FeaturePollConfig) -> [FeaturePollOption] {
        let options = config.options.filter { $0.id != FeaturePollOption.otherID }
        let ids = options.map(\.id)
        let key = Self.orderPrefix + config.pollID
        if let stored = defaults.stringArray(forKey: key), Set(stored) == Set(ids), stored.count == ids.count {
            return stored.compactMap { id in options.first { $0.id == id } }
        }
        let shuffled = options.shuffled()
        defaults.set(shuffled.map(\.id), forKey: key)
        return shuffled
    }

    // MARK: - Answers
    /// One tap = the answer: thanks state, GA4 event, server line (queued when offline).
    public func answer(_ option: FeaturePollOption, position: Int, config: FeaturePollConfig) {
        guard phase == .question else { return }
        phase = .thanks
        record(optionID: option.id, position: position, config: config)
    }

    /// "Outra coisa…": counted as `other`; the card stays until the sheet sends (then `closeAfterOther`).
    public func chooseOther(position: Int, config: FeaturePollConfig) {
        guard phase == .question else { return }
        record(optionID: FeaturePollOption.otherID, position: position, config: config)
    }

    /// The suggestion sheet sent the text: the card leaves without a second thank-you.
    public func closeAfterOther() {
        phase = .closed
    }

    /// End of the thank-you state.
    public func finishThanks() {
        guard phase == .thanks else { return }
        phase = .closed
    }

    /// The X: never again.
    public func dismiss(pollID: String) {
        guard phase != .closed else { return }
        retire(pollID: pollID)
        phase = .closed
        emit(.dismissed, pollID: pollID)
    }

    // MARK: - Helpers
    private func retire(pollID: String) {
        defaults.set(true, forKey: Self.retiredPrefix + pollID)
    }

    private func record(optionID: String, position: Int, config: FeaturePollConfig) {
        retire(pollID: config.pollID)
        emit(.answered, pollID: config.pollID, details: ["option": optionID, "position": String(position)])
        let context = config.context()
        let payload = FeaturePollPayload(
            suggestionID: UUID().uuidString.lowercased(),
            app: config.appSlug,
            appVersion: config.appVersion,
            locale: config.languageCode,
            pollID: config.pollID,
            option: optionID,
            position: position,
            source: config.source,
            daysSinceInstall: FeaturePollPayload.daysBucket(daysSinceInstall()),
            coreActionCount: FeaturePollPayload.countBucket(context.coreActionCount),
            isPro: context.isPro,
            ios: Self.osVersion
        )
        enqueue(PendingVote(endpoint: config.endpoint, bundleID: config.bundleID, payload: payload))
        flushPending()
    }

    func emit(_ kind: FeaturePollEvent.Kind, pollID: String, details: [String: String] = [:]) {
        onEvent?(FeaturePollEvent(kind: kind, pollID: pollID, details: details))
    }

    nonisolated static func dayKey(_ date: Date) -> String {
        let c = Calendar.current.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", c.year ?? 0, c.month ?? 0, c.day ?? 0)
    }

    nonisolated static func documentsCreationDate() -> Date? {
        guard let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else { return nil }
        return (try? FileManager.default.attributesOfItem(atPath: docs.path))?[.creationDate] as? Date
    }

    private static var osVersion: String {
        let v = ProcessInfo.processInfo.operatingSystemVersion
        return "\(v.majorVersion).\(v.minorVersion)" + (v.patchVersion > 0 ? ".\(v.patchVersion)" : "")
    }

    // MARK: - Offline queue
    struct PendingVote: Codable, Equatable, Sendable {
        let endpoint: URL
        let bundleID: String
        let payload: FeaturePollPayload
    }

    var pending: [PendingVote] {
        guard let data = defaults.data(forKey: Self.pendingKey) else { return [] }
        return (try? JSONDecoder().decode([PendingVote].self, from: data)) ?? []
    }

    private func savePending(_ list: [PendingVote]) {
        if list.isEmpty {
            defaults.removeObject(forKey: Self.pendingKey)
        } else if let data = try? JSONEncoder().encode(Array(list.suffix(Self.maxPending))) {
            defaults.set(data, forKey: Self.pendingKey)
        }
    }

    private func enqueue(_ vote: PendingVote) {
        savePending(pending + [vote])
    }

    /// Sends every queued vote; keeps the ones that failed for network/server reasons.
    public func flushPending() {
        guard !isFlushing, !pending.isEmpty else { return }
        isFlushing = true
        Task { @MainActor in
            while let vote = self.pending.first {
                guard await Self.send(vote) else { break }   // offline or server down: next launch
                self.savePending(self.pending.filter { $0 != vote })
            }
            self.isFlushing = false
        }
    }

    /// true = the server stored it or refused it for good (4xx except 429): either way it leaves the queue.
    nonisolated static func send(_ vote: PendingVote) async -> Bool {
        var request = URLRequest(url: vote.endpoint, timeoutInterval: 20)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue(vote.bundleID, forHTTPHeaderField: "X-Gambit-App")
        guard let body = try? JSONEncoder().encode(vote.payload) else { return true }
        request.httpBody = body
        guard let (_, response) = try? await URLSession.shared.data(for: request) else { return false }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        if status == 200 { return true }
        return (400..<500).contains(status) && status != 429
    }
}

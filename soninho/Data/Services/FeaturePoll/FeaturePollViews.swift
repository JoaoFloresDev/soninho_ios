//
//  FeaturePollViews.swift
//  Sunrise
//
//  GENERATED from GambitCoreKit (branch feature/feature-poll) by Scripts/make_feature_poll_port.py —
//  edit the kit and re-run, never this file. One-tap feature poll (card #375, 08/12/2026) for an app
//  that does not use the kit: the Home card and the lite suggestion sheet behind "Outra coisa…" / "Sugerir uma ideia".
//

import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

// MARK: - ===== FeaturePollCard.swift (GambitCoreKit) =====

public struct FeaturePollCard: View {
    // MARK: - State
    @ObservedObject private var service: FeaturePollService
    @State private var options: [FeaturePollOption] = []

    // MARK: - Properties
    private let config: FeaturePollConfig
    private let onOther: () -> Void
    private var strings: FeaturePollStrings { config.strings }
    private var style: FeaturePollStyle { config.style }

    // MARK: - Init
    /// - Parameter onOther: open the suggestion sheet (source "poll_other"); when it sends,
    ///   call `FeaturePollService.shared.closeAfterOther()`.
    public init(config: FeaturePollConfig, service: FeaturePollService = .shared, onOther: @escaping () -> Void) {
        self.config = config
        self.onOther = onOther
        _service = ObservedObject(wrappedValue: service)
    }

    // MARK: - Body
    public var body: some View {
        Group {
            if service.phase == .thanks {
                thanksView
                    .transition(.opacity)
            } else {
                questionView
            }
        }
        .padding(16)
        .frame(maxWidth: 600, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: style.cornerRadius, style: .continuous)
                .fill(style.cardBackground)
                .shadow(color: .black.opacity(style.shadowOpacity), radius: 10, y: 4)
        )
        .frame(maxWidth: .infinity)
        .background(visibilityProbe)
        .animation(.easeInOut(duration: 0.25), value: service.phase)
        .transition(.opacity.combined(with: .scale(scale: 0.96, anchor: .top)))
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("feature_poll.card")
        .onAppear {
            if options.isEmpty { options = service.orderedOptions(config) }
        }
    }

    // MARK: - Question
    private var questionView: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: "lightbulb.fill")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(style.accent)
                    .frame(width: 36, height: 36)
                    .background(style.accent.opacity(0.12), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 3) {
                    Text(strings.title)
                        .font(.headline)
                        .foregroundStyle(style.textPrimary)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityAddTraits(.isHeader)
                    Text(strings.subtitle)
                        .font(.subheadline)
                        .foregroundStyle(style.textSecondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Button {
                    withAnimation(.easeInOut(duration: 0.3)) { service.dismiss(pollID: config.pollID) }
                } label: {
                    Image(systemName: "xmark")
                        .font(.footnote.weight(.semibold))
                        .foregroundStyle(style.textSecondary)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .padding(.top, -10)
                .padding(.trailing, -10)
                .accessibilityLabel(strings.close)
                .accessibilityIdentifier("feature_poll.close")
            }
            VStack(spacing: 8) {
                ForEach(Array(options.enumerated()), id: \.element.id) { index, option in
                    Button {
                        haptic()
                        service.answer(option, position: index + 1, config: config)
                    } label: {
                        Text(option.title)
                            .font(.body.weight(.semibold))
                            .foregroundStyle(style.accent)
                            .multilineTextAlignment(.leading)
                            .lineLimit(3)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, minHeight: 24, alignment: .leading)
                            .padding(.horizontal, 14)
                            .padding(.vertical, 11)
                            .background(style.accent.opacity(0.10), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                    .buttonStyle(FeaturePollPressStyle())
                    .accessibilityIdentifier("feature_poll.option.\(option.id)")
                }
                Button {
                    service.chooseOther(position: options.count + 1, config: config)
                    onOther()
                } label: {
                    HStack(spacing: 8) {
                        Text(strings.other)
                            .font(.body.weight(.semibold))
                            .foregroundStyle(style.textSecondary)
                            .multilineTextAlignment(.leading)
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.right")
                            .font(.footnote.weight(.semibold))
                            .foregroundStyle(style.textSecondary)
                            .accessibilityHidden(true)
                    }
                    .frame(maxWidth: .infinity, minHeight: 24, alignment: .leading)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 11)
                    .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(style.outline, lineWidth: 1))
                    .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
                .buttonStyle(FeaturePollPressStyle())
                .accessibilityIdentifier("feature_poll.option.other")
            }
        }
    }

    // MARK: - Thanks
    private var thanksView: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: "checkmark.circle.fill")
                .font(.title2)
                .foregroundStyle(style.accent)
                .frame(width: 36, height: 36)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(strings.thanksTitle)
                    .font(.headline)
                    .foregroundStyle(style.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                Text(strings.thanksBody)
                    .font(.subheadline)
                    .foregroundStyle(style.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("feature_poll.thanks")
        .task {
            announce(strings.thanksTitle)
            // With VoiceOver on, the thank-you stays for the session (it never vanishes under the focus).
            guard !Self.isVoiceOverRunning else { return }
            try? await Task.sleep(nanoseconds: UInt64(FeaturePollRule.thanksDuration * 1_000_000_000))
            withAnimation(.easeInOut(duration: 0.3)) { service.finishThanks() }
        }
    }

    // MARK: - Visibility
    /// Reports the card once it is at least half on screen (a non-lazy feed builds it off screen).
    private var visibilityProbe: some View {
        GeometryReader { geo in
            Color.clear.preference(key: FeaturePollFrameKey.self, value: geo.frame(in: .global))
        }
        .onPreferenceChange(FeaturePollFrameKey.self) { frame in
            MainActor.assumeIsolated {
                guard !service.isCardVisibleThisSession, frame.height > 0 else { return }
                let visible = frame.intersection(Self.screenBounds).height
                if visible >= min(frame.height * 0.5, 160) {
                    service.noteVisible(pollID: config.pollID)
                }
            }
        }
    }

    // MARK: - Platform
    private static var screenBounds: CGRect {
        #if canImport(UIKit)
        return UIScreen.main.bounds
        #else
        return CGRect(x: 0, y: 0, width: 10_000, height: 10_000)
        #endif
    }

    private static var isVoiceOverRunning: Bool {
        #if canImport(UIKit)
        return UIAccessibility.isVoiceOverRunning
        #else
        return false
        #endif
    }

    private func haptic() {
        #if canImport(UIKit)
        UINotificationFeedbackGenerator().notificationOccurred(.success)
        #endif
    }

    private func announce(_ text: String) {
        #if canImport(UIKit)
        UIAccessibility.post(notification: .announcement, argument: text)
        #endif
    }
}

// MARK: - Frame preference

private struct FeaturePollFrameKey: PreferenceKey {
    static let defaultValue: CGRect = .zero
    static func reduce(value: inout CGRect, nextValue: () -> CGRect) { value = nextValue() }
}

// MARK: - Press style

/// Press feedback through ButtonStyle only: a drag that starts on an option still scrolls the feed.
struct FeaturePollPressStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
            .opacity(configuration.isPressed ? 0.85 : 1)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
    }
}

// MARK: - Suggestion sheet (lite)
// What "Outra coisa…" and the "Sugerir uma ideia" row open in an app without GambitCoreKit:
// the same endpoint and copy as the kit's FeatureSuggestionSheet, without chips or e-mail.
// The text is never sent to analytics.

public struct FeatureSuggestionLiteStrings: Sendable {
    public var title: String
    public var subtitle: String
    public var placeholder: String
    public var send: String
    public var cancel: String
    public var successTitle: String
    public var successBody: String
    public var close: String
    public var error: String

    public init(title: String, subtitle: String, placeholder: String, send: String, cancel: String,
                successTitle: String, successBody: String, close: String, error: String) {
        self.title = title
        self.subtitle = subtitle
        self.placeholder = placeholder
        self.send = send
        self.cancel = cancel
        self.successTitle = successTitle
        self.successBody = successBody
        self.close = close
        self.error = error
    }
}

struct FeatureSuggestionLitePayload: Encodable {
    let suggestionID: String
    let app: String
    let appVersion: String
    let locale: String
    let text: String
    let source: String
    let daysSinceInstall: String
    let isPro: Bool
    let ios: String

    enum CodingKeys: String, CodingKey {
        case app, locale, text, source, ios
        case suggestionID = "suggestion_id"
        case appVersion = "app_version"
        case daysSinceInstall = "days_since_install"
        case isPro = "is_pro"
    }
}

public struct FeatureSuggestionLiteSheet: View {
    // MARK: - Analytics hook
    /// feature_suggestion_opened / feature_suggestion_sent with `source` — wire once at launch.
    @MainActor public static var onEvent: ((String, [String: String]) -> Void)?

    // MARK: - Environment
    @Environment(\.dismiss) private var dismiss

    // MARK: - State
    @State private var text = ""
    @State private var isSending = false
    @State private var didSend = false
    @State private var failed = false
    @FocusState private var focused: Bool

    // MARK: - Properties
    private let config: FeaturePollConfig
    private let strings: FeatureSuggestionLiteStrings
    private let source: String
    private let background: Color
    private let onFinished: (Bool) -> Void
    private var trimmed: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var canSend: Bool { (5...1000).contains(trimmed.count) && !isSending }

    // MARK: - Init
    /// Uses the poll config only for slug / endpoint / bundle / version / palette.
    public init(config: FeaturePollConfig, strings: FeatureSuggestionLiteStrings, source: String,
                background: Color, onFinished: @escaping (Bool) -> Void = { _ in }) {
        self.config = config
        self.strings = strings
        self.source = source
        self.background = background
        self.onFinished = onFinished
    }

    // MARK: - Body
    public var body: some View {
        NavigationStack {
            ZStack {
                background.ignoresSafeArea()
                if didSend { successView } else { form }
            }
            .toolbar {
                if !didSend {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(strings.cancel) { finish(false) }
                            .foregroundStyle(config.style.accent)
                    }
                }
            }
        }
    }

    // MARK: - Form
    private var form: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(strings.title)
                    .font(.title2.weight(.bold))
                    .foregroundStyle(config.style.textPrimary)
                    .fixedSize(horizontal: false, vertical: true)
                Text(strings.subtitle)
                    .font(.subheadline)
                    .foregroundStyle(config.style.textSecondary)
                    .fixedSize(horizontal: false, vertical: true)
                ZStack(alignment: .topLeading) {
                    if text.isEmpty {
                        Text(strings.placeholder)
                            .font(.body)
                            .foregroundStyle(config.style.textSecondary.opacity(0.8))
                            .padding(.horizontal, 5)
                            .padding(.vertical, 8)
                            .allowsHitTesting(false)
                    }
                    TextEditor(text: $text)
                        .font(.body)
                        .foregroundStyle(config.style.textPrimary)
                        .scrollContentBackground(.hidden)
                        .focused($focused)
                        .frame(minHeight: 140)
                        .accessibilityIdentifier("suggestion_lite.text")
                }
                .padding(10)
                .background(config.style.cardBackground, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous)
                    .stroke(focused ? config.style.accent : config.style.outline, lineWidth: 1))
                if failed {
                    Text(strings.error)
                        .font(.footnote)
                        .foregroundStyle(.red)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Button { Task { await send() } } label: {
                    HStack {
                        if isSending { ProgressView().tint(.white) }
                        Text(strings.send).font(.body.weight(.semibold))
                    }
                    .foregroundStyle(.white)
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .background(config.style.accent.opacity(canSend ? 1 : 0.4),
                                in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                }
                .buttonStyle(FeaturePollPressStyle())
                .disabled(!canSend)
                .accessibilityIdentifier("suggestion_lite.send")
            }
            .padding(20)
        }
        .scrollDismissesKeyboard(.interactively)
        .task {
            Self.onEvent?("feature_suggestion_opened", ["source": source])
            try? await Task.sleep(nanoseconds: 450_000_000)
            focused = true
        }
    }

    // MARK: - Success
    private var successView: some View {
        VStack(spacing: 14) {
            Spacer()
            Image(systemName: "checkmark.circle.fill")
                .font(.system(size: 56))
                .foregroundStyle(config.style.accent)
                .accessibilityHidden(true)
            Text(strings.successTitle)
                .font(.title3.weight(.bold))
                .foregroundStyle(config.style.textPrimary)
                .multilineTextAlignment(.center)
            Text(strings.successBody)
                .font(.subheadline)
                .foregroundStyle(config.style.textSecondary)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
            Spacer()
            Button { finish(true) } label: {
                Text(strings.close)
                    .font(.body.weight(.semibold))
                    .foregroundStyle(.white)
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .background(config.style.accent, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            }
            .buttonStyle(FeaturePollPressStyle())
            .accessibilityIdentifier("suggestion_lite.close")
        }
        .padding(20)
    }

    // MARK: - Actions
    private func finish(_ sent: Bool) {
        onFinished(sent)
        dismiss()
    }

    private static var osVersion: String {
        let v = ProcessInfo.processInfo.operatingSystemVersion
        return "\(v.majorVersion).\(v.minorVersion)" + (v.patchVersion > 0 ? ".\(v.patchVersion)" : "")
    }

    private func send() async {
        guard canSend else { return }
        isSending = true
        failed = false
        let context = config.context()
        let payload = FeatureSuggestionLitePayload(
            suggestionID: UUID().uuidString.lowercased(), app: config.appSlug, appVersion: config.appVersion,
            locale: config.languageCode, text: trimmed, source: source,
            daysSinceInstall: FeaturePollPayload.daysBucket(FeaturePollService.shared.daysSinceInstall()),
            isPro: context.isPro, ios: Self.osVersion
        )
        var request = URLRequest(url: config.endpoint, timeoutInterval: 20)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue(config.bundleID, forHTTPHeaderField: "X-Gambit-App")
        request.httpBody = try? JSONEncoder().encode(payload)
        let status = await {
            guard let (_, response) = try? await URLSession.shared.data(for: request) else { return 0 }
            return (response as? HTTPURLResponse)?.statusCode ?? 0
        }()
        isSending = false
        if status == 200 {
            focused = false
            withAnimation(.easeInOut(duration: 0.25)) { didSend = true }
            Self.onEvent?("feature_suggestion_sent", ["source": source])
        } else {
            failed = true   // the text stays; the button is the retry
        }
    }
}

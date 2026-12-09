import SwiftUI
import PaywallKit

// MARK: - Sunrise Feature Poll
// One-tap poll on the Alarm tab (Home) for returning users (card #375, 08/12/2026): the 3 premium
// candidates of Sunrise + "Outra coisa…". Rule, card and sheet come from FeaturePoll.swift /
// FeaturePollViews.swift (generated from GambitCoreKit); this file only holds Sunrise's config.
// Answers: GA4 feature_poll_* + api/suggest.php (slug "sunrise") → lab hub, Avaliações tab.
enum SunriseFeaturePoll {
    // MARK: - Constants
    static let appSlug = "sunrise"
    static let sourceSettings = "settings"

    // MARK: - Config
    @MainActor
    static var config: FeaturePollConfig {
        FeaturePollConfig(
            pollID: "premium_v1",
            appSlug: appSlug,
            options: [
                FeaturePollOption(id: "sleep_report", title: String(localized: "feature_poll.option.sleep_report")),
                FeaturePollOption(id: "more_sounds", title: String(localized: "feature_poll.option.more_sounds")),
                FeaturePollOption(id: "missions", title: String(localized: "feature_poll.option.missions"))
            ],
            strings: FeaturePollStrings(
                title: String(localized: "feature_poll.title"),
                subtitle: String(localized: "feature_poll.subtitle"),
                other: String(localized: "feature_poll.other"),
                close: String(localized: "feature_poll.close"),
                thanksTitle: String(localized: "feature_poll.thanks_title"),
                thanksBody: String(localized: "feature_poll.thanks_body")
            ),
            style: FeaturePollStyle(
                accent: AppColors.primary,
                cardBackground: AppColors.surface,
                textPrimary: AppColors.textPrimary,
                textSecondary: AppColors.textSecondary,
                outline: AppColors.textTertiary,
                cornerRadius: AppSpacing.cardCornerRadius
            ),
            languageCode: Bundle.main.preferredLocalizations.first ?? "en",
            context: { FeaturePollContext(isPro: StoreKitManager.shared.isPremium) }
        )
    }

    static var suggestionStrings: FeatureSuggestionLiteStrings {
        FeatureSuggestionLiteStrings(
            title: String(localized: "suggest_idea.title"),
            subtitle: String(localized: "suggest_idea.subtitle"),
            placeholder: String(localized: "suggest_idea.placeholder"),
            send: String(localized: "suggest_idea.send"),
            cancel: String(localized: "suggest_idea.cancel"),
            successTitle: String(localized: "feature_poll.thanks_title"),
            successBody: String(localized: "suggest_idea.success_body"),
            close: String(localized: "feature_poll.close"),
            error: String(localized: "suggest_idea.error")
        )
    }

    // MARK: - Wiring
    /// Once at launch: analytics hooks + the session record behind the display rule.
    @MainActor
    static func start() {
        FeaturePollService.shared.onEvent = { event in
            Analytics.log(event.name, event.parameters)
        }
        FeatureSuggestionLiteSheet.onEvent = { name, params in
            Analytics.log(name, params)
        }
        FeaturePollService.shared.startSession()
    }
}

// MARK: - Suggestion Sheet
struct SunriseSuggestionSheet: View {
    let source: String
    var onFinished: (Bool) -> Void = { _ in }

    var body: some View {
        FeatureSuggestionLiteSheet(
            config: SunriseFeaturePoll.config,
            strings: SunriseFeaturePoll.suggestionStrings,
            source: source,
            background: AppColors.background,
            onFinished: onFinished
        )
    }
}

// MARK: - Settings Row
/// "Sugerir uma ideia" in a group of its own, right before Support (Avaliar), never in it.
struct SuggestIdeaSettingsSection<Row: View>: View {
    @State private var showSheet = false
    let row: () -> Row

    var body: some View {
        Section {
            Button {
                HapticManager.selection()
                showSheet = true
            } label: {
                row()
            }
            .accessibilityIdentifier("settings.suggest_idea")
            .glassListRow()
        }
        .sheet(isPresented: $showSheet) {
            SunriseSuggestionSheet(source: SunriseFeaturePoll.sourceSettings)
        }
    }
}

//
//  DeepLink.swift
//  soninho
//
//  The app's URL scheme (`soninho://`), registered in Info.plist
//  (CFBundleURLTypes) and handled by `.onOpenURL` in SoninhoApp. Needed by
//  In-App Events and by any widget/notification link.
//

import Foundation

// MARK: - Deep Link
enum DeepLink: String {
    case home
    case alarm
    case sleep

    // MARK: - Init
    /// `soninho://`, `soninho://home`, `soninho://alarm`, `soninho://sleep`.
    init?(url: URL) {
        guard url.scheme?.lowercased() == "soninho" else { return nil }
        let host = (url.host ?? "").lowercased()
        if host.isEmpty {
            self = .home
        } else if let link = DeepLink(rawValue: host) {
            self = link
        } else {
            return nil
        }
    }
}

// 02/01 · #166 — Danh sách 3 máy gần nhất cho phím tắt bấm giữ biểu tượng app

import UIKit

enum Recents {
    static let shortcutType = "vn.cloudblue.app.open"

    private static let storageKey = "cb.recents"
    private static let langKey = "cb.lang"
    private static let maxItems = 3
    private static let maxTitleLength = 40

    private struct Entry: Codable, Equatable {
        let id: String
        let name: String
        let kind: String
    }

    private static var currentLang: String {
        if let saved = UserDefaults.standard.string(forKey: langKey), !saved.isEmpty {
            return saved
        }
        return (Locale.preferredLanguages.first?.lowercased().hasPrefix("en") == true) ? "en" : "vi"
    }

    static func add(id: String, name: String, kind: String) {
        // Không lưu máy loại "rd" vào danh sách mở nhanh
        guard kind != "rd", CB.validID(id) else { return }

        let safeKind = (kind == "pc") ? "pc" : ""
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        let titleSource = trimmed.isEmpty ? T.s("rem.defaultName", currentLang) : trimmed
        let clippedTitle = String(titleSource.prefix(maxTitleLength))

        var list = loadEntries().filter {
            $0.id.caseInsensitiveCompare(id) != .orderedSame
        }
        list.insert(Entry(id: id, name: clippedTitle, kind: safeKind), at: 0)
        if list.count > maxItems {
            list = Array(list.prefix(maxItems))
        }

        saveEntries(list)
        applyShortcuts(list, lang: currentLang)
    }

    static func clear() {
        UserDefaults.standard.removeObject(forKey: storageKey)
        onMain {
            UIApplication.shared.shortcutItems = []
        }
    }

    static func refresh(lang: String) {
        let normLang = lang.lowercased().hasPrefix("en") ? "en" : "vi"
        UserDefaults.standard.set(normLang, forKey: langKey)
        let list = loadEntries()
        applyShortcuts(list, lang: normLang)
    }

    static func parse(_ item: UIApplicationShortcutItem) -> (id: String, kind: String)? {
        guard item.type == shortcutType,
              let info = item.userInfo,
              let id = info["id"] as? String,
              CB.validID(id) else {
            return nil
        }
        let kind = (info["kind"] as? String) ?? ""
        guard CB.validOpenKind(kind) else {
            return nil
        }
        return (id: id, kind: kind)
    }

    // MARK: - Hỗ trợ nội bộ

    private static func loadEntries() -> [Entry] {
        guard let data = UserDefaults.standard.data(forKey: storageKey),
              let list = try? JSONDecoder().decode([Entry].self, from: data) else {
            return []
        }
        return Array(list.filter { CB.validID($0.id) && $0.kind != "rd" }.prefix(maxItems))
    }

    private static func saveEntries(_ list: [Entry]) {
        if let data = try? JSONEncoder().encode(list) {
            UserDefaults.standard.set(data, forKey: storageKey)
        }
    }

    private static func applyShortcuts(_ list: [Entry], lang: String) {
        let subtitle = T.s("recent.open", lang)
        let items: [UIApplicationShortcutItem] = list.map { entry in
            let title = String(entry.name.prefix(maxTitleLength))
            let iconName = (entry.kind == "pc") ? "desktopcomputer" : "iphone"
            let icon = UIApplicationShortcutIcon(systemImageName: iconName)
            let userInfo: [String: NSSecureCoding] = [
                "id": entry.id as NSString,
                "kind": entry.kind as NSString
            ]
            return UIApplicationShortcutItem(
                type: shortcutType,
                localizedTitle: title,
                localizedSubtitle: subtitle,
                icon: icon,
                userInfo: userInfo
            )
        }

        onMain {
            UIApplication.shared.shortcutItems = items
        }
    }

    private static func onMain(_ work: @escaping () -> Void) {
        if Thread.isMainThread {
            work()
        } else {
            DispatchQueue.main.async(execute: work)
        }
    }
}

// 02/01 · #166 — Lịch nhắc cục bộ trước khi máy thuê hết hạn

import Foundation
import UserNotifications

final class Reminders: NSObject, UNUserNotificationCenterDelegate {
    static let shared = Reminders()

    struct Item: Equatable {
        let id: String
        let date: Date
        let title: String
        let body: String
        let machineID: String
        let kind: String
    }

    private static let enabledKey = "cb.notif"
    private static let machinesKey = "cb.machines"
    private static let langKey = "cb.lang"
    private static let prefix = "exp-"
    private static let maxPending = 60
    private static let minLeadSeconds: TimeInterval = 60
    private static let milestoneHours = [24, 3]

    private var cachedMachines: [Machine]?
    private var cachedLang: String?
    private var pendingOpen: (id: String, kind: String)?
    private var scheduleToken: Int = 0

    /// Gọi lại khi khách bấm lời nhắc hết hạn; nếu gắn sau khi đã nhận thì gọi ngay 1 lần.
    var onOpen: ((String, String) -> Void)? {
        didSet {
            guard let callback = onOpen, let pending = pendingOpen else { return }
            pendingOpen = nil
            Self.onMain {
                callback(pending.id, pending.kind)
            }
        }
    }

    var enabled: Bool {
        UserDefaults.standard.bool(forKey: Self.enabledKey)
    }

    private override init() {
        super.init()
    }

    // MARK: - Giao diện công khai

    func status(_ done: @escaping (String) -> Void) {
        UNUserNotificationCenter.current().getNotificationSettings { [weak self] settings in
            let state: String
            switch settings.authorizationStatus {
            case .denied:
                state = "denied"
            case .authorized, .provisional, .ephemeral:
                state = (self?.enabled == true) ? "on" : "off"
            case .notDetermined:
                state = "off"
            @unknown default:
                state = "off"
            }
            Self.onMain {
                done(state)
            }
        }
    }

    func setEnabled(_ on: Bool, done: @escaping (String) -> Void) {
        Self.onMain { [weak self] in
            guard let self else {
                done("off")
                return
            }
            if !on {
                UserDefaults.standard.set(false, forKey: Self.enabledKey)
                self.removeAllScheduled()
                done("off")
                return
            }

            let center = UNUserNotificationCenter.current()
            center.getNotificationSettings { [weak self] settings in
                Self.onMain {
                    guard let self else {
                        done("off")
                        return
                    }

                    switch settings.authorizationStatus {
                    case .denied:
                        UserDefaults.standard.set(false, forKey: Self.enabledKey)
                        done("denied")

                    case .authorized, .provisional, .ephemeral:
                        UserDefaults.standard.set(true, forKey: Self.enabledKey)
                        let (machines, lang) = self.loadStored()
                        self.rescheduleAuthorized(machines: machines, lang: lang)
                        done("on")

                    case .notDetermined:
                        center.requestAuthorization(options: [.alert, .sound]) { [weak self] granted, _ in
                            Self.onMain {
                                guard let self else {
                                    done("denied")
                                    return
                                }
                                if granted {
                                    UserDefaults.standard.set(true, forKey: Self.enabledKey)
                                    let (machines, lang) = self.loadStored()
                                    self.rescheduleAuthorized(machines: machines, lang: lang)
                                    done("on")
                                } else {
                                    UserDefaults.standard.set(false, forKey: Self.enabledKey)
                                    done("denied")
                                }
                            }
                        }

                    @unknown default:
                        UserDefaults.standard.set(false, forKey: Self.enabledKey)
                        done("off")
                    }
                }
            }
        }
    }

    func update(_ list: [Machine], lang: String) {
        Self.onMain { [weak self] in
            guard let self else { return }
            let normLang = lang.lowercased().hasPrefix("en") ? "en" : "vi"

            // So sánh với danh sách đã lưu để tránh đặt lại lịch không cần thiết
            let prev = self.loadStoredIfExists()
            if let prev, prev.machines == list, prev.lang == normLang {
                return
            }

            self.saveStored(machines: list, lang: normLang)

            guard self.enabled else { return }
            UNUserNotificationCenter.current().getNotificationSettings { [weak self] settings in
                Self.onMain {
                    guard let self, self.enabled else { return }
                    switch settings.authorizationStatus {
                    case .authorized, .provisional, .ephemeral:
                        self.rescheduleAuthorized(machines: list, lang: normLang)
                    default:
                        break
                    }
                }
            }
        }
    }

    func clear() {
        Self.onMain { [weak self] in
            guard let self else { return }
            self.cachedMachines = nil
            UserDefaults.standard.removeObject(forKey: Self.machinesKey)
            self.removeAllScheduled()
        }
    }

    func pendingCount(_ done: @escaping (Int) -> Void) {
        UNUserNotificationCenter.current().getPendingNotificationRequests { requests in
            let count = requests.filter { $0.identifier.hasPrefix(Self.prefix) }.count
            Self.onMain {
                done(count)
            }
        }
    }

    /// Hàm thuần tính danh sách lời nhắc (trước 24 giờ và trước 3 giờ), sắp theo thời gian, tối đa 60 mục.
    static func plan(_ list: [Machine], now: Date, lang: String) -> [Item] {
        let timeFmt = DateFormatter()
        timeFmt.locale = Locale(identifier: "en_US_POSIX")
        timeFmt.timeZone = TimeZone.current
        timeFmt.dateFormat = "HH:mm"

        let dateFmt = DateFormatter()
        dateFmt.locale = Locale(identifier: "en_US_POSIX")
        dateFmt.timeZone = TimeZone.current
        dateFmt.dateFormat = "dd/MM"

        var items: [Item] = []
        var seenIDs: Set<String> = []

        for machine in list {
            guard let until = machine.until, until > now else { continue }

            let trimmedName = machine.name.trimmingCharacters(in: .whitespacesAndNewlines)
            let displayName = trimmedName.isEmpty ? T.s("rem.defaultName", lang) : trimmedName
            let timeStr = timeFmt.string(from: until)
            let dateStr = dateFmt.string(from: until)
            let body = String(format: T.s("rem.body", lang), timeStr, dateStr)

            for hours in milestoneHours {
                let fireDate = until.addingTimeInterval(-Double(hours) * 3600.0)
                guard fireDate.timeIntervalSince(now) >= minLeadSeconds else { continue }

                let itemID = "\(prefix)\(machine.id)-\(hours)"
                guard seenIDs.insert(itemID).inserted else { continue }

                let titleKey = (hours == 24) ? "rem.title.24h" : "rem.title.3h"
                let title = String(format: T.s(titleKey, lang), displayName)

                items.append(
                    Item(
                        id: itemID,
                        date: fireDate,
                        title: title,
                        body: body,
                        machineID: machine.id,
                        kind: machine.kind
                    )
                )
            }
        }

        items.sort { lhs, rhs in
            if lhs.date != rhs.date {
                return lhs.date < rhs.date
            }
            return lhs.id < rhs.id
        }

        if items.count > maxPending {
            return Array(items.prefix(maxPending))
        }
        return items
    }

    // MARK: - UNUserNotificationCenterDelegate

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        completionHandler([.banner, .list, .sound])
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        let info = response.notification.request.content.userInfo
        let machineID = (info["machineID"] as? String)
            ?? (info["id"] as? String)
            ?? ""
        let rawKind = (info["kind"] as? String) ?? ""
        let kind = CB.validOpenKind(rawKind) ? rawKind : ""

        if CB.validID(machineID) {
            Self.onMain { [weak self] in
                guard let self else { return }
                if let callback = self.onOpen {
                    callback(machineID, kind)
                } else {
                    self.pendingOpen = (machineID, kind)
                }
            }
        }
        completionHandler()
    }

    // MARK: - Hỗ trợ lưu và đặt lịch nội bộ

    private func loadStoredIfExists() -> (machines: [Machine], lang: String)? {
        if let cachedMachines, let cachedLang {
            return (cachedMachines, cachedLang)
        }
        guard let data = UserDefaults.standard.data(forKey: Self.machinesKey),
              let decoded = try? JSONDecoder().decode([Machine].self, from: data) else {
            return nil
        }
        let lang = UserDefaults.standard.string(forKey: Self.langKey) ?? Self.defaultLang()
        cachedMachines = decoded
        cachedLang = lang
        return (decoded, lang)
    }

    private func loadStored() -> (machines: [Machine], lang: String) {
        if let existing = loadStoredIfExists() {
            return existing
        }
        let lang = UserDefaults.standard.string(forKey: Self.langKey) ?? Self.defaultLang()
        return ([], lang)
    }

    private func saveStored(machines: [Machine], lang: String) {
        cachedMachines = machines
        cachedLang = lang
        if let data = try? JSONEncoder().encode(machines) {
            UserDefaults.standard.set(data, forKey: Self.machinesKey)
        }
        UserDefaults.standard.set(lang, forKey: Self.langKey)
    }

    private func removeAllScheduled() {
        scheduleToken &+= 1
        let center = UNUserNotificationCenter.current()
        center.getPendingNotificationRequests { requests in
            let ids = requests
                .map(\.identifier)
                .filter { $0.hasPrefix(Self.prefix) }
            if !ids.isEmpty {
                center.removePendingNotificationRequests(withIdentifiers: ids)
            }
        }
    }

    private func rescheduleAuthorized(machines: [Machine], lang: String) {
        scheduleToken &+= 1
        let token = scheduleToken
        let items = Self.plan(machines, now: Date(), lang: lang)
        let center = UNUserNotificationCenter.current()

        center.getPendingNotificationRequests { [weak self] requests in
            Self.onMain {
                guard let self, self.scheduleToken == token else { return }

                let oldIDs = requests
                    .map(\.identifier)
                    .filter { $0.hasPrefix(Self.prefix) }
                if !oldIDs.isEmpty {
                    center.removePendingNotificationRequests(withIdentifiers: oldIDs)
                }

                for item in items {
                    let interval = item.date.timeIntervalSinceNow
                    guard interval >= 1 else { continue }

                    let content = UNMutableNotificationContent()
                    content.title = item.title
                    content.body = item.body
                    content.sound = .default
                    let openKind = CB.validOpenKind(item.kind) ? item.kind : ""
                    content.userInfo = [
                        "machineID": item.machineID,
                        "kind": openKind
                    ]

                    let trigger = UNTimeIntervalNotificationTrigger(timeInterval: interval, repeats: false)
                    let request = UNNotificationRequest(identifier: item.id, content: content, trigger: trigger)
                    center.add(request, withCompletionHandler: nil)
                }
            }
        }
    }

    private static func defaultLang() -> String {
        (Locale.preferredLanguages.first?.lowercased().hasPrefix("en") == true) ? "en" : "vi"
    }

    private static func onMain(_ work: @escaping () -> Void) {
        if Thread.isMainThread {
            work()
        } else {
            DispatchQueue.main.async(execute: work)
        }
    }
}

// 02/01 · #166 — Cầu nối Web ↔ App (phiên bản 1) qua WKScriptMessageHandlerWithReply

import UIKit
import WebKit
import UniformTypeIdentifiers

/// Lớp bọc giữ tham chiếu yếu tới Bridge để tránh vòng giữ với WKUserContentController.
final class WeakScriptMessageHandler: NSObject, WKScriptMessageHandlerWithReply {
    weak var target: WKScriptMessageHandlerWithReply?

    init(_ target: WKScriptMessageHandlerWithReply) {
        self.target = target
    }

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage,
        replyHandler: @escaping (Any?, String?) -> Void
    ) {
        guard let target else {
            replyHandler(nil, "closed")
            return
        }
        target.userContentController(userContentController, didReceive: message, replyHandler: replyHandler)
    }
}

final class Bridge: NSObject, WKScriptMessageHandlerWithReply {
    private static let maxMachines = 200
    private static let maxNameLength = 60
    private static let maxShareBytes = 30 * 1024 * 1024

    private static let isoPlain: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()

    private weak var controller: WebController?

    init(controller: WebController) {
        self.controller = controller
    }

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage,
        replyHandler: @escaping (Any?, String?) -> Void
    ) {
        // Chỉ nhận lệnh từ khung chính trên tên miền được phép
        guard message.frameInfo.isMainFrame,
              isOriginAllowed(message.frameInfo) else {
            replyHandler(nil, "denied")
            return
        }

        guard let body = message.body as? [String: Any],
              let action = body["a"] as? String else {
            replyHandler(nil, "unknown")
            return
        }

        switch action {
        case "hello":
            handleHello(body, replyHandler: replyHandler)
        case "view":
            handleView(body, replyHandler: replyHandler)
        case "hap":
            handleHaptic(body, replyHandler: replyHandler)
        case "clip.get":
            replyHandler(["s": UIPasteboard.general.string ?? ""], nil)
        case "clip.set":
            let text = (body["s"] as? String) ?? ""
            UIPasteboard.general.string = text
            replyHandler(true, nil)
        case "machines":
            handleMachines(body, replyHandler: replyHandler)
        case "notif":
            let on = (body["on"] as? Bool) ?? false
            Reminders.shared.setEnabled(on) { status in
                Self.onMain {
                    replyHandler(["notif": status], nil)
                }
            }
        case "lock":
            let on = (body["on"] as? Bool) ?? false
            AppLock.shared.setEnabled(on) { enabled, err in
                Self.onMain {
                    replyHandler(["lock": enabled, "err": err], nil)
                }
            }
        case "share":
            handleShare(body, replyHandler: replyHandler)
        case "open":
            handleOpen(body, replyHandler: replyHandler)
        default:
            replyHandler(nil, "unknown")
        }
    }

    // MARK: - Xử lý từng lệnh

    private func handleHello(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        let webVersion = (body["web"] as? String) ?? ""
        let hz = currentScreenFPS()
        let model = Self.deviceModel()
        let isPad = UIDevice.current.userInterfaceIdiom == .pad
        let iosVersion = UIDevice.current.systemVersion
        let bio = AppLock.shared.biometry
        let lockEnabled = AppLock.shared.enabled

        Reminders.shared.status { [weak self] notifStatus in
            Self.onMain {
                let response: [String: Any] = [
                    "v": CB.bridgeVersion,
                    "app": CB.appVersion,
                    "build": CB.build,
                    "ios": iosVersion,
                    "model": model,
                    "pad": isPad,
                    "rot": !isPad,
                    "bio": bio,
                    "lock": lockEnabled,
                    "notif": notifStatus,
                    "hz": hz
                ]
                replyHandler(response, nil)
                DispatchQueue.main.async {
                    self?.controller?.didReceiveHello(webVersion: webVersion)
                }
            }
        }
    }

    private func handleView(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        let rawView = (body["v"] as? String) ?? ""
        let id = (body["id"] as? String) ?? ""
        let name = Self.clip((body["name"] as? String) ?? "", limit: Self.maxNameLength)
        let rawKind = (body["kind"] as? String) ?? ""
        let kind = CB.validOpenKind(rawKind) ? rawKind : ""
        let land = (body["land"] as? Bool) ?? false
        let ccw = (body["ccw"] as? Bool) ?? false
        let dark = (body["dark"] as? Bool) ?? false
        let rawLang = (body["lang"] as? String) ?? "vi"
        let lang = (rawLang == "en") ? "en" : "vi"

        let next = PageState(
            view: rawView,
            id: id,
            name: name,
            kind: kind,
            land: land,
            ccw: ccw,
            dark: dark,
            lang: lang
        )
        controller?.apply(next)
        replyHandler(true, nil)
    }

    private func handleHaptic(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        let kind = (body["k"] as? String) ?? ""
        Haptics.play(kind)
        replyHandler(true, nil)
    }

    private func handleMachines(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        let rawList = (body["list"] as? [[String: Any]]) ?? []
        var machines: [Machine] = []
        machines.reserveCapacity(min(rawList.count, Self.maxMachines))

        for item in rawList.prefix(Self.maxMachines) {
            let id = ((item["id"] as? String) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !id.isEmpty else { continue }
            let name = Self.clip((item["name"] as? String) ?? "", limit: Self.maxNameLength)
            let rawKind = (item["kind"] as? String) ?? ""
            let kind: String
            switch rawKind {
            case "pc", "vm", "rd":
                kind = rawKind
            default:
                kind = ""
            }
            let untilRaw = (item["until"] as? String) ?? ""
            let until = untilRaw.isEmpty ? nil : Self.parseISO8601(untilRaw)
            machines.append(Machine(id: id, name: name, kind: kind, until: until))
        }

        let fallbackLang = controller?.state.lang ?? "vi"
        let rawLang = (body["lang"] as? String) ?? fallbackLang
        let lang = (rawLang == "en") ? "en" : "vi"

        Reminders.shared.update(machines, lang: lang)
        replyHandler(true, nil)
    }

    private func handleShare(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        if let rawB64 = body["b64"] as? String, !rawB64.isEmpty {
            let cleanB64: String
            if let comma = rawB64.firstIndex(of: ","),
               rawB64.prefix(upTo: comma).lowercased().contains("base64") {
                cleanB64 = String(rawB64[rawB64.index(after: comma)...])
            } else {
                cleanB64 = rawB64
            }

            // Chặn sớm nếu chuỗi base64 vượt quá giới hạn ~30 MB sau giải mã
            if cleanB64.utf8.count > 42 * 1024 * 1024 {
                replyHandler(nil, "too_large")
                return
            }
            guard let data = Data(base64Encoded: cleanB64, options: .ignoreUnknownCharacters) else {
                replyHandler(nil, "invalid")
                return
            }
            if data.count > Self.maxShareBytes {
                replyHandler(nil, "too_large")
                return
            }

            let mime = (body["mime"] as? String) ?? ""
            let rawName = (body["name"] as? String) ?? ""
            let safeName = Self.safeFilename(rawName, mime: mime)
            let dir = FileManager.default.temporaryDirectory
                .appendingPathComponent("cbshare", isDirectory: true)
                .appendingPathComponent(UUID().uuidString, isDirectory: true)
            let fileURL = dir.appendingPathComponent(safeName)

            do {
                try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
                try data.write(to: fileURL, options: .atomic)
                controller?.presentShare(items: [fileURL], cleanupURL: dir)
                replyHandler(true, nil)
            } catch {
                try? FileManager.default.removeItem(at: dir)
                replyHandler(nil, "io_error")
            }
            return
        }

        var items: [Any] = []
        if let text = body["text"] as? String, !text.isEmpty {
            items.append(text)
        }
        if let urlString = body["url"] as? String,
           !urlString.isEmpty,
           let url = URL(string: urlString),
           let scheme = url.scheme?.lowercased(),
           (scheme == "https" || scheme == "http") {
            items.append(url)
        }
        if !items.isEmpty {
            controller?.presentShare(items: items, cleanupURL: nil)
        }
        replyHandler(true, nil)
    }

    private func handleOpen(_ body: [String: Any], replyHandler: @escaping (Any?, String?) -> Void) {
        guard let raw = body["url"] as? String,
              let url = URL(string: raw),
              let scheme = url.scheme?.lowercased(),
              !scheme.isEmpty,
              Self.isSafeExternalScheme(scheme) else {
            replyHandler(nil, "invalid")
            return
        }
        UIApplication.shared.open(url, options: [:], completionHandler: nil)
        replyHandler(true, nil)
    }

    // MARK: - Hỗ trợ

    private static func onMain(_ work: @escaping () -> Void) {
        if Thread.isMainThread {
            work()
        } else {
            DispatchQueue.main.async(execute: work)
        }
    }

    private func isOriginAllowed(_ frameInfo: WKFrameInfo) -> Bool {
        guard CB.allowed(frameInfo.request.url) else { return false }
        let origin = frameInfo.securityOrigin
        if !origin.host.isEmpty {
            var comps = URLComponents()
            comps.scheme = origin.`protocol`
            comps.host = origin.host
            if origin.port > 0 {
                comps.port = origin.port
            }
            guard CB.allowed(comps.url) else { return false }
        }
        return true
    }

    private func currentScreenFPS() -> Int {
        if let fps = controller?.view.window?.windowScene?.screen.maximumFramesPerSecond, fps > 0 {
            return fps
        }
        if let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first {
            let fps = scene.screen.maximumFramesPerSecond
            if fps > 0 { return fps }
        }
        return 60
    }

    static func deviceModel() -> String {
        #if targetEnvironment(simulator)
        if let sim = ProcessInfo.processInfo.environment["SIMULATOR_MODEL_IDENTIFIER"], !sim.isEmpty {
            return sim
        }
        #endif
        var sysInfo = utsname()
        uname(&sysInfo)
        let capacity = MemoryLayout.size(ofValue: sysInfo.machine)
        return withUnsafePointer(to: &sysInfo.machine) { ptr in
            ptr.withMemoryRebound(to: CChar.self, capacity: capacity) {
                String(cString: $0)
            }
        }
    }

    static func parseISO8601(_ raw: String) -> Date? {
        var s = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !s.isEmpty else { return nil }

        // Hỗ trợ dạng PostgreSQL / Supabase dùng dấu cách giữa ngày và giờ ("YYYY-MM-DD HH:MM:SS...")
        if s.count >= 19 {
            let idx10 = s.index(s.startIndex, offsetBy: 10)
            if s[idx10] == " " || s[idx10] == "t" {
                s.replaceSubrange(idx10...idx10, with: "T")
            }
        }

        // Cắt phần lẻ giây (Supabase trả 6 chữ số, trong khi ISO8601DateFormatter chỉ ổn định với ≤3 chữ số)
        if let tIdx = s.firstIndex(of: "T"),
           let dotIdx = s[tIdx...].firstIndex(of: ".") {
            var end = s.index(after: dotIdx)
            while end < s.endIndex, s[end].isASCII, s[end].isNumber {
                end = s.index(after: end)
            }
            if end > s.index(after: dotIdx) {
                s.removeSubrange(dotIdx..<end)
            }
        }

        // Chuẩn hoá múi giờ rút gọn "+00" / "-05" hoặc "+0700" về "+00:00"
        if let tIdx = s.firstIndex(of: "T"),
           let tzIdx = s[tIdx...].lastIndex(where: { $0 == "+" || $0 == "-" }) {
            let tz = s[s.index(after: tzIdx)...]
            if tz.count == 2, tz.allSatisfy({ $0.isASCII && $0.isNumber }) {
                s.append(":00")
            } else if tz.count == 4, tz.allSatisfy({ $0.isASCII && $0.isNumber }) {
                let mid = s.index(tzIdx, offsetBy: 3)
                s.insert(":", at: mid)
            }
        }

        return isoPlain.date(from: s)
    }

    static func clip(_ s: String, limit: Int) -> String {
        let trimmed = s.trimmingCharacters(in: .whitespacesAndNewlines)
        guard trimmed.count > limit else { return trimmed }
        return String(trimmed.prefix(limit))
    }

    static func isSafeExternalScheme(_ scheme: String) -> Bool {
        switch scheme {
        case "javascript", "file", "data", "blob", "about":
            return false
        default:
            return true
        }
    }

    static func safeFilename(_ raw: String, mime: String = "") -> String {
        let last = raw.split(whereSeparator: { $0 == "/" || $0 == "\\" }).last.map(String.init) ?? ""
        let filtered = last
            .replacingOccurrences(of: "..", with: "_")
            .replacingOccurrences(of: ":", with: "_")
            .filter { ch in
                guard let scalar = ch.unicodeScalars.first else { return false }
                return scalar.value >= 32 && scalar.value != 127
            }
            .trimmingCharacters(in: CharacterSet.whitespacesAndNewlines.union(CharacterSet(charactersIn: ".")))

        if !filtered.isEmpty {
            return String(filtered.prefix(120))
        }
        if !mime.isEmpty,
           let utType = UTType(mimeType: mime),
           let ext = utType.preferredFilenameExtension,
           !ext.isEmpty {
            return "cloudblue.\(ext)"
        }
        return "cloudblue.bin"
    }
}

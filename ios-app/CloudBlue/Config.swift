// 02/01 · #166 — Cấu hình chung và kiểu dữ liệu chia sẻ trong app iOS CloudBlue

import Foundation

enum CB {
    static let home: URL = URL(string: "https://cloudblue.vn/play.html")!
    static let hosts: Set<String> = ["cloudblue.vn", "www.cloudblue.vn"]
    static let bridgeVersion: Int = 1

    static var appVersion: String {
        (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "1.0"
    }

    static var build: String {
        (Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String) ?? "1"
    }

    /// Bản DEBUG cho phép truyền CB_URL để chạy bài thử; bản phát hành luôn mở trang gốc.
    static var startURL: URL {
        #if DEBUG
        if let raw = ProcessInfo.processInfo.environment["CB_URL"]?.trimmingCharacters(in: .whitespacesAndNewlines),
           !raw.isEmpty,
           let url = URL(string: raw),
           let scheme = url.scheme?.lowercased(),
           (scheme == "https" || scheme == "http"),
           let host = url.host,
           !host.isEmpty {
            return url
        }
        #endif
        return home
    }

    /// Chế độ hiện nhãn trạng thái cho bài thử giao diện (chỉ có trong bản DEBUG).
    static var testMode: Bool {
        #if DEBUG
        return ProcessInfo.processInfo.environment["CB_TEST"] == "1"
        #else
        return false
        #endif
    }

    /// Kiểm tra địa chỉ có thuộc tên miền CloudBlue được phép không.
    /// Bản phát hành chỉ chấp nhận HTTPS + tên miền trong `hosts`.
    static func allowed(_ url: URL?) -> Bool {
        guard let url,
              let scheme = url.scheme?.lowercased(),
              let host = url.host?.lowercased(),
              !host.isEmpty else {
            return false
        }
        if scheme == "https", hosts.contains(host) {
            return true
        }
        #if DEBUG
        if let raw = ProcessInfo.processInfo.environment["CB_URL"]?.trimmingCharacters(in: .whitespacesAndNewlines),
           !raw.isEmpty,
           let debugURL = URL(string: raw),
           let debugHost = debugURL.host?.lowercased(),
           !debugHost.isEmpty,
           host == debugHost {
            let debugScheme = debugURL.scheme?.lowercased() ?? "https"
            if scheme == "https" || scheme == debugScheme {
                return true
            }
        }
        #endif
        return false
    }

    /// Tạo địa chỉ mở thẳng 1 máy dựa trên `startURL`, giữ lại các tham số sẵn có.
    static func machineURL(id: String, kind: String) -> URL {
        let base = startURL
        guard var comps = URLComponents(url: base, resolvingAgainstBaseURL: false) else {
            return base
        }
        var items = (comps.queryItems ?? []).filter {
            $0.name != "id" && $0.name != "pc" && $0.name != "rd"
        }
        let paramName: String
        switch kind {
        case "pc":
            paramName = "pc"
        case "rd":
            paramName = "rd"
        default:
            paramName = "id"
        }
        items.append(URLQueryItem(name: paramName, value: id))
        comps.queryItems = items
        return comps.url ?? base
    }

    /// Kiểm tra mã máy khớp đúng `^[0-9a-f-]{36}$` (không phân biệt hoa thường).
    static func validID(_ s: String) -> Bool {
        guard s.utf8.count == 36 else { return false }
        for b in s.utf8 {
            let isDigit = (b >= 48 && b <= 57)   // 0-9
            let isUpper = (b >= 65 && b <= 70)   // A-F
            let isLower = (b >= 97 && b <= 102)  // a-f
            let isDash = (b == 45)               // -
            if !(isDigit || isUpper || isLower || isDash) {
                return false
            }
        }
        return true
    }

    /// Loại máy hợp lệ khi gọi mở máy từ app sang web.
    static func validOpenKind(_ kind: String) -> Bool {
        kind.isEmpty || kind == "pc" || kind == "rd"
    }
}

struct Machine: Codable, Equatable {
    let id: String
    let name: String
    let kind: String
    let until: Date?
}

struct PageState: Equatable {
    var view = ""
    var id = ""
    var name = ""
    var kind = ""
    var land = false
    var ccw = false
    var dark = false
    var lang = "vi"

    var playing: Bool {
        view == "play" || view == "multi"
    }
}

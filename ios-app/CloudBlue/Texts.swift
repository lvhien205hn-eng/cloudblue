// 02/01 · #166 — Bảng chuỗi giao diện tiếng Việt và tiếng Anh cho phần gốc iOS

import Foundation

enum T {
    private static let table: [String: (vi: String, en: String)] = [
        // Màn phủ lúc mất mạng / bận / dừng đột ngột
        "cover.offline.title": (
            vi: "Chưa có mạng",
            en: "No connection"
        ),
        "cover.offline.body": (
            vi: "Kiểm tra Wi‑Fi hoặc 4G / 5G. Có mạng là tự vào lại.",
            en: "Check your Wi‑Fi or cellular connection. You will reconnect automatically."
        ),
        "cover.busy.title": (
            vi: "Trang CloudBlue đang bận",
            en: "CloudBlue is busy"
        ),
        "cover.busy.body": (
            vi: "Thử lại sau ít phút.",
            en: "Please try again in a few minutes."
        ),
        "cover.crashed.title": (
            vi: "App vừa bị iOS dừng lại",
            en: "The app was stopped by iOS"
        ),
        "cover.crashed.body": (
            vi: "Bấm Thử lại để mở tiếp.",
            en: "Tap Try again to continue."
        ),

        // Nút và hộp thoại chung
        "btn.retry": (
            vi: "Thử lại",
            en: "Try again"
        ),
        "btn.close": (
            vi: "Đóng",
            en: "Close"
        ),
        "btn.ok": (
            vi: "Đồng ý",
            en: "OK"
        ),
        "btn.cancel": (
            vi: "Huỷ",
            en: "Cancel"
        ),
        "alert.downloadFailed": (
            vi: "Không tải được tệp",
            en: "Could not download file"
        ),

        // Khoá app bằng Face ID / Touch ID / mật mã
        "lock.title": (
            vi: "CloudBlue đang khoá",
            en: "CloudBlue is locked"
        ),
        "lock.unlock": (
            vi: "Mở khoá",
            en: "Unlock"
        ),
        "lock.reason.unlock": (
            vi: "Mở khoá CloudBlue",
            en: "Unlock CloudBlue"
        ),
        "lock.reason.enable": (
            vi: "Xác nhận để bật khoá app CloudBlue",
            en: "Confirm to turn on CloudBlue app lock"
        ),
        "lock.reason.disable": (
            vi: "Xác nhận để tắt khoá app CloudBlue",
            en: "Confirm to turn off CloudBlue app lock"
        ),
        "lock.err.noPasscode": (
            vi: "Điện thoại chưa đặt mật mã",
            en: "No passcode is set on this device"
        ),
        "lock.err.cancelled": (
            vi: "Bạn đã huỷ xác thực",
            en: "Verification was cancelled"
        ),
        "lock.err.failed": (
            vi: "Chưa xác thực được",
            en: "Verification failed"
        ),

        // Lời nhắc trước khi máy hết hạn
        "rem.defaultName": (
            vi: "Máy của bạn",
            en: "Your machine"
        ),
        "rem.title.24h": (
            vi: "%@ còn 24 giờ",
            en: "%@ has 24 hours left"
        ),
        "rem.title.3h": (
            vi: "%@ còn 3 giờ",
            en: "%@ has 3 hours left"
        ),
        "rem.body": (
            vi: "Hết hạn lúc %@ ngày %@. Nhớ lưu dữ liệu quan trọng trong máy.",
            en: "Expires at %@ on %@. Save anything important on it."
        ),

        // Phím tắt bấm giữ biểu tượng app
        "recent.open": (
            vi: "Mở máy này",
            en: "Open"
        )
    ]

    /// Danh sách toàn bộ khoá chuỗi (dùng cho bài kiểm tự động).
    static var allKeys: [String] {
        Array(table.keys).sorted()
    }

    /// Lấy chuỗi theo khoá và ngôn ngữ ("vi" hoặc "en"); thiếu khoá trả chính khoá.
    static func s(_ key: String, _ lang: String) -> String {
        guard let entry = table[key] else {
            return key
        }
        if lang.lowercased().hasPrefix("en") {
            return entry.en
        }
        return entry.vi
    }
}

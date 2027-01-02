// 02/01 · #166 — Bài kiểm đơn vị cho các khối gốc của app iOS CloudBlue

import XCTest
import UIKit
import WebKit
@testable import CloudBlue

final class CloudBlueTests: XCTestCase {
    private let sampleUUID = "123e4567-e89b-12d3-a456-426614174000"
    private let sampleUUIDUpper = "123E4567-E89B-12D3-A456-426614174000"

    // MARK: - Reminders.plan

    func testRemindersPlan24hAnd3hMilestonesViAndEn() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let until = now.addingTimeInterval(30 * 3600) // còn 30 giờ
        let machine = Machine(id: sampleUUID, name: "Phone 01", kind: "", until: until)

        let timeFmt = DateFormatter()
        timeFmt.locale = Locale(identifier: "en_US_POSIX")
        timeFmt.timeZone = TimeZone.current
        timeFmt.dateFormat = "HH:mm"

        let dateFmt = DateFormatter()
        dateFmt.locale = Locale(identifier: "en_US_POSIX")
        dateFmt.timeZone = TimeZone.current
        dateFmt.dateFormat = "dd/MM"

        let expectedTime = timeFmt.string(from: until)
        let expectedDate = dateFmt.string(from: until)

        let viItems = Reminders.plan([machine], now: now, lang: "vi")
        XCTAssertEqual(viItems.count, 2)
        XCTAssertEqual(viItems[0].id, "exp-\(sampleUUID)-24")
        XCTAssertEqual(viItems[0].date, until.addingTimeInterval(-24 * 3600))
        XCTAssertEqual(viItems[0].title, "Phone 01 còn 24 giờ")
        XCTAssertEqual(
            viItems[0].body,
            "Hết hạn lúc \(expectedTime) ngày \(expectedDate). Nhớ lưu dữ liệu quan trọng trong máy."
        )
        XCTAssertEqual(viItems[1].id, "exp-\(sampleUUID)-3")
        XCTAssertEqual(viItems[1].date, until.addingTimeInterval(-3 * 3600))
        XCTAssertEqual(viItems[1].title, "Phone 01 còn 3 giờ")
        XCTAssertEqual(viItems[1].machineID, sampleUUID)
        XCTAssertEqual(viItems[1].kind, "")

        let enItems = Reminders.plan([machine], now: now, lang: "en")
        XCTAssertEqual(enItems.count, 2)
        XCTAssertEqual(enItems[0].title, "Phone 01 has 24 hours left")
        XCTAssertEqual(enItems[1].title, "Phone 01 has 3 hours left")
        XCTAssertEqual(
            enItems[0].body,
            "Expires at \(expectedTime) on \(expectedDate). Save anything important on it."
        )
    }

    func testRemindersPlanSkipsPassedExpiredAndUnder60Seconds() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let list: [Machine] = [
            // Đã hết hạn
            Machine(id: "00000000-0000-0000-0000-000000000001", name: "M1", kind: "", until: now.addingTimeInterval(-10)),
            // Không có ngày hết hạn
            Machine(id: "00000000-0000-0000-0000-000000000002", name: "M2", kind: "", until: nil),
            // Còn 2 giờ → cả mốc 24h và 3h đều đã qua
            Machine(id: "00000000-0000-0000-0000-000000000003", name: "M3", kind: "", until: now.addingTimeInterval(2 * 3600)),
            // Còn 3 giờ + 30 giây → mốc 3h cách hiện tại dưới 60 giây nên bỏ
            Machine(id: "00000000-0000-0000-0000-000000000004", name: "M4", kind: "", until: now.addingTimeInterval(3 * 3600 + 30)),
            // Còn 3 giờ + 60 giây → đúng ngưỡng 60 giây, giữ mốc 3h
            Machine(id: "00000000-0000-0000-0000-000000000005", name: "M5", kind: "pc", until: now.addingTimeInterval(3 * 3600 + 60)),
            // Còn 10 giờ → chỉ còn mốc 3h
            Machine(id: "00000000-0000-0000-0000-000000000006", name: "M6", kind: "", until: now.addingTimeInterval(10 * 3600))
        ]

        let items = Reminders.plan(list, now: now, lang: "vi")
        XCTAssertEqual(items.map(\.id), [
            "exp-00000000-0000-0000-0000-000000000005-3",
            "exp-00000000-0000-0000-0000-000000000006-3"
        ])
        XCTAssertEqual(items[0].kind, "pc")
    }

    func testRemindersPlanEmptyNameFallback() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        let until = now.addingTimeInterval(30 * 3600)
        let machine = Machine(id: sampleUUID, name: "   ", kind: "", until: until)

        let viItems = Reminders.plan([machine], now: now, lang: "vi")
        XCTAssertEqual(viItems.first?.title, "Máy của bạn còn 24 giờ")

        let enItems = Reminders.plan([machine], now: now, lang: "en")
        XCTAssertEqual(enItems.first?.title, "Your machine has 24 hours left")
    }

    func testRemindersPlanMax60SortedAndNoForbiddenWords() {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        var machines: [Machine] = []
        // Tạo 40 máy theo thứ tự ngược để kiểm tra việc sắp xếp và cắt tối đa 60 lời nhắc sớm nhất
        for idx in (1...40).reversed() {
            let id = String(format: "00000000-0000-0000-0000-%012d", idx)
            let until = now.addingTimeInterval(TimeInterval((25 + idx) * 3600))
            machines.append(Machine(id: id, name: "May \(idx)", kind: "", until: until))
        }

        let viItems = Reminders.plan(machines, now: now, lang: "vi")
        XCTAssertEqual(viItems.count, 60)

        for i in 1..<viItems.count {
            XCTAssertLessThanOrEqual(viItems[i - 1].date, viItems[i].date)
        }
        // Mốc sớm nhất phải thuộc máy 1 (26 giờ - 24 giờ = +2 giờ)
        XCTAssertEqual(viItems.first?.id, "exp-00000000-0000-0000-0000-000000000001-24")

        let forbidden = ["gia hạn", "mua", "nạp", "renew", "purchase", "buy"]
        for lang in ["vi", "en"] {
            let items = Reminders.plan(machines, now: now, lang: lang)
            for item in items {
                let text = (item.title + " " + item.body).lowercased()
                for word in forbidden {
                    XCTAssertFalse(text.contains(word), "Không được chứa từ cấm '\(word)' trong lời nhắc")
                }
            }
        }
    }

    // MARK: - CB.allowed / CB.machineURL / CB.validID

    func testCBAllowed() {
        XCTAssertTrue(CB.allowed(URL(string: "https://cloudblue.vn/play.html")))
        XCTAssertTrue(CB.allowed(URL(string: "https://www.cloudblue.vn/play.html?a=1")))
        XCTAssertTrue(CB.allowed(URL(string: "HTTPS://CLOUDBLUE.VN/play.html")))

        XCTAssertFalse(CB.allowed(URL(string: "http://cloudblue.vn/play.html")))
        XCTAssertFalse(CB.allowed(URL(string: "https://evil.com/play.html")))
        XCTAssertFalse(CB.allowed(URL(string: "https://cloudblue.vn.evil.com/play.html")))
        XCTAssertFalse(CB.allowed(URL(string: "javascript:alert(1)")))
        XCTAssertFalse(CB.allowed(nil))
    }

    func testCBMachineURL() {
        let phoneURL = CB.machineURL(id: sampleUUID, kind: "")
        let phoneQuery = URLComponents(url: phoneURL, resolvingAgainstBaseURL: false)?.queryItems ?? []
        XCTAssertTrue(phoneQuery.contains(URLQueryItem(name: "id", value: sampleUUID)))
        XCTAssertFalse(phoneQuery.contains(where: { $0.name == "pc" || $0.name == "rd" }))

        let pcURL = CB.machineURL(id: sampleUUID, kind: "pc")
        let pcQuery = URLComponents(url: pcURL, resolvingAgainstBaseURL: false)?.queryItems ?? []
        XCTAssertTrue(pcQuery.contains(URLQueryItem(name: "pc", value: sampleUUID)))
        XCTAssertFalse(pcQuery.contains(where: { $0.name == "id" || $0.name == "rd" }))

        let rdURL = CB.machineURL(id: sampleUUID, kind: "rd")
        let rdQuery = URLComponents(url: rdURL, resolvingAgainstBaseURL: false)?.queryItems ?? []
        XCTAssertTrue(rdQuery.contains(URLQueryItem(name: "rd", value: sampleUUID)))
        XCTAssertFalse(rdQuery.contains(where: { $0.name == "id" || $0.name == "pc" }))
    }

    func testCBValidID() {
        XCTAssertTrue(CB.validID(sampleUUID))
        XCTAssertTrue(CB.validID(sampleUUIDUpper))

        XCTAssertFalse(CB.validID(""))
        XCTAssertFalse(CB.validID("123e4567-e89b-12d3-a456-42661417400"))     // 35 ký tự
        XCTAssertFalse(CB.validID("123e4567-e89b-12d3-a456-4266141740000"))   // 37 ký tự
        XCTAssertFalse(CB.validID("123g4567-e89b-12d3-a456-426614174000"))    // ký tự 'g' không hợp lệ
        XCTAssertFalse(CB.validID("123e4567'e89b-12d3-a456-426614174000"))    // dấu nháy đơn
    }

    // MARK: - Recents.parse

    func testRecentsParse() {
        let validPhone = UIApplicationShortcutItem(
            type: Recents.shortcutType,
            localizedTitle: "Phone 1",
            localizedSubtitle: "Mở máy này",
            icon: nil,
            userInfo: [
                "id": sampleUUID as NSString,
                "kind": "" as NSString
            ]
        )
        let parsedPhone = Recents.parse(validPhone)
        XCTAssertEqual(parsedPhone?.id, sampleUUID)
        XCTAssertEqual(parsedPhone?.kind, "")

        let validPC = UIApplicationShortcutItem(
            type: Recents.shortcutType,
            localizedTitle: "PC 1",
            localizedSubtitle: "Open",
            icon: nil,
            userInfo: [
                "id": sampleUUIDUpper as NSString,
                "kind": "pc" as NSString
            ]
        )
        let parsedPC = Recents.parse(validPC)
        XCTAssertEqual(parsedPC?.id, sampleUUIDUpper)
        XCTAssertEqual(parsedPC?.kind, "pc")

        let wrongType = UIApplicationShortcutItem(
            type: "vn.cloudblue.app.other",
            localizedTitle: "Other",
            localizedSubtitle: nil,
            icon: nil,
            userInfo: ["id": sampleUUID as NSString, "kind": "" as NSString]
        )
        XCTAssertNil(Recents.parse(wrongType))

        let badID = UIApplicationShortcutItem(
            type: Recents.shortcutType,
            localizedTitle: "Bad",
            localizedSubtitle: nil,
            icon: nil,
            userInfo: ["id": "not-a-uuid" as NSString, "kind": "" as NSString]
        )
        XCTAssertNil(Recents.parse(badID))

        let badKind = UIApplicationShortcutItem(
            type: Recents.shortcutType,
            localizedTitle: "BadKind",
            localizedSubtitle: nil,
            icon: nil,
            userInfo: ["id": sampleUUID as NSString, "kind": "unknown" as NSString]
        )
        XCTAssertNil(Recents.parse(badKind))

        let missingInfo = UIApplicationShortcutItem(
            type: Recents.shortcutType,
            localizedTitle: "Empty"
        )
        XCTAssertNil(Recents.parse(missingInfo))
    }

    // MARK: - Texts (T.s)

    func testTextsCompleteInVietnameseAndEnglish() {
        XCTAssertFalse(T.allKeys.isEmpty)
        for key in T.allKeys {
            let vi = T.s(key, "vi")
            let en = T.s(key, "en")
            XCTAssertFalse(vi.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty, "Thiếu bản vi cho \(key)")
            XCTAssertFalse(en.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty, "Thiếu bản en cho \(key)")
            XCTAssertNotEqual(vi, key, "Bản vi không được trùng tên khoá \(key)")
            XCTAssertNotEqual(en, key, "Bản en không được trùng tên khoá \(key)")
        }
        XCTAssertEqual(T.s("missing.key.example", "vi"), "missing.key.example")
        XCTAssertEqual(T.s("missing.key.example", "en"), "missing.key.example")
    }

    // MARK: - KeyboardPatch trên WKWebView thật

    func testKeyboardPatchInstallsOnRealWKWebView() {
        XCTAssertTrue(Thread.isMainThread)
        let webView = WKWebView(frame: CGRect(x: 0, y: 0, width: 320, height: 480))
        webView.layoutIfNeeded()

        KeyboardPatch.install(on: webView)
        XCTAssertTrue(KeyboardPatch.focusReady, "Không vá được _elementDidFocus trên WKContentView")
        XCTAssertTrue(KeyboardPatch.accessoryReady, "Không vá được inputAccessoryView trên WKContentView")

        // Gọi lại lần thứ 2 phải an toàn và giữ nguyên trạng thái
        KeyboardPatch.install(on: webView)
        XCTAssertTrue(KeyboardPatch.focusReady)
        XCTAssertTrue(KeyboardPatch.accessoryReady)
    }

    // MARK: - CB.navRule

    func testNavRule() {
        let start = CB.home // https://cloudblue.vn/play.html

        // about:blank → allow
        XCTAssertEqual(CB.navRule(URL(string: "about:blank")!, start: start), .allow)
        XCTAssertEqual(CB.navRule(URL(string: "ABOUT:BLANK")!, start: start), .allow)

        // Tên miền được phép + /play.html hoặc đường dẫn của start → allow
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/play.html")!, start: start), .allow)
        XCTAssertEqual(CB.navRule(URL(string: "https://www.cloudblue.vn/play.html?id=123")!, start: start), .allow)
        let customStart = URL(string: "https://cloudblue.vn/custom-play.html")!
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/custom-play.html?x=1")!, start: customStart), .allow)

        // Cùng tên miền nhưng trang chủ / quản trị → home
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn")!, start: start), .home)
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/")!, start: start), .home)
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/#pcs-mine")!, start: start), .home)
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/index.html")!, start: start), .home)
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/admin")!, start: start), .home)
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/admin/users")!, start: start), .home)

        // Trang phụ cùng tên miền hoặc http(s) ngoài danh sách được phép → sheet
        XCTAssertEqual(CB.navRule(URL(string: "https://cloudblue.vn/privacy.html")!, start: start), .sheet)
        XCTAssertEqual(CB.navRule(URL(string: "https://evil.com/play.html")!, start: start), .sheet)
        XCTAssertEqual(CB.navRule(URL(string: "http://cloudblue.vn/play.html")!, start: start), .sheet)

        // Giao thức ngoài an toàn → external
        XCTAssertEqual(CB.navRule(URL(string: "tel:123")!, start: start), .external)
        XCTAssertEqual(CB.navRule(URL(string: "mailto:a@example.com")!, start: start), .external)
        XCTAssertEqual(CB.navRule(URL(string: "zalo://chat")!, start: start), .external)

        // Giao thức không an toàn → deny
        XCTAssertEqual(CB.navRule(URL(string: "javascript:alert(1)")!, start: start), .deny)
        XCTAssertEqual(CB.navRule(URL(string: "file:///etc/passwd")!, start: start), .deny)
        XCTAssertEqual(CB.navRule(URL(string: "data:text/html,hi")!, start: start), .deny)
        XCTAssertEqual(CB.navRule(URL(string: "blob:https://cloudblue.vn/1234")!, start: start), .deny)
        XCTAssertEqual(CB.navRule(URL(string: "about:srcdoc")!, start: start), .deny)
    }

    // MARK: - PageState.playing

    func testPageStatePlaying() {
        var state = PageState()
        XCTAssertFalse(state.playing)
        XCTAssertFalse(state.ccw)

        state.view = "list"
        XCTAssertFalse(state.playing)

        state.view = "login"
        XCTAssertFalse(state.playing)

        state.view = "play"
        XCTAssertTrue(state.playing)

        state.view = "multi"
        XCTAssertTrue(state.playing)
    }

    // MARK: - Bridge.safeFilename

    func testSafeFilename() {
        // Loại bỏ đường dẫn cha ../ và ..\
        let unixTraversal = Bridge.safeFilename("../../etc/passwd")
        XCTAssertEqual(unixTraversal, "passwd")
        XCTAssertFalse(unixTraversal.contains(".."))
        XCTAssertFalse(unixTraversal.contains("/"))

        let winTraversal = Bridge.safeFilename("..\\..\\secret.txt")
        XCTAssertEqual(winTraversal, "secret.txt")
        XCTAssertFalse(winTraversal.contains(".."))
        XCTAssertFalse(winTraversal.contains("\\"))

        let inlineDots = Bridge.safeFilename("a..b:c.png")
        XCTAssertFalse(inlineDots.contains(".."))
        XCTAssertFalse(inlineDots.contains(":"))

        // Tên rỗng + mime image/png → cloudblue.png; không mime → cloudblue.bin
        XCTAssertEqual(Bridge.safeFilename("", mime: "image/png"), "cloudblue.png")
        XCTAssertEqual(Bridge.safeFilename("   ", mime: "image/png"), "cloudblue.png")
        XCTAssertEqual(Bridge.safeFilename("", mime: ""), "cloudblue.bin")
    }

    // MARK: - Bridge.parseISO8601

    func testParseISO8601() {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = TimeZone(secondsFromGMT: 0)!
        let expected = cal.date(from: DateComponents(
            year: 2027,
            month: 1,
            day: 2,
            hour: 3,
            minute: 4,
            second: 5
        ))!

        XCTAssertEqual(Bridge.parseISO8601("2027-01-02T03:04:05+00:00"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02T03:04:05Z"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02T03:04:05.123Z"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02T03:04:05.123456+00:00"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02 03:04:05+00"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02 03:04:05.123456+00"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02T10:04:05+07:00"), expected)
        XCTAssertEqual(Bridge.parseISO8601("2027-01-02 10:04:05+0700"), expected)

        XCTAssertNil(Bridge.parseISO8601(""))
        XCTAssertNil(Bridge.parseISO8601("   "))
        XCTAssertNil(Bridge.parseISO8601("not-a-date"))
    }
}

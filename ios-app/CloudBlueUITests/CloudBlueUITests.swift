// 02/01 · #166 — Bộ bài thử giao diện XCUITest cho app iOS CloudBlue (chạy kèm cbmock).

import Foundation
import UIKit
import XCTest

final class CloudBlueUITests: XCTestCase {
    private let baseURL = "https://localhost:8443"
    private let ctlURL = "http://127.0.0.1:8442"
    private let testEmail = "thu@vidu.test"
    private let testPassword = "matkhau-thu"

    private var app: XCUIApplication!
    private lazy var httpSession: URLSession = {
        let cfg = URLSessionConfiguration.ephemeral
        cfg.requestCachePolicy = .reloadIgnoringLocalCacheData
        cfg.timeoutIntervalForRequest = 5
        cfg.timeoutIntervalForResource = 5
        return URLSession(configuration: cfg)
    }()

    override func setUpWithError() throws {
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    override func tearDownWithError() throws {
        // Nếu bài thử có lỗi, chụp ảnh và lưu nguyên văn cb.state TRƯỚC khi tắt app
        if let run = testRun, run.totalFailureCount > 0 {
            let slug = currentTestSlug()
            saveShot("hong-\(slug)")
            let raw = readRawState() ?? "{}"
            if let data = raw.data(using: .utf8) {
                let att = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
                att.name = "hong-\(slug).json"
                att.lifetime = .keepAlways
                add(att)
                if let dir = shotsDir() {
                    let out = dir.appendingPathComponent("hong-\(slug).json")
                    try? data.write(to: out, options: .atomic)
                }
            }
        }
        _ = try? mockCtl(query: "down=0&land=0")
        XCUIDevice.shared.orientation = .portrait
        if let currentApp = app, currentApp.state != .notRunning {
            currentApp.terminate()
        }
    }

    // MARK: - Bài 1: Mở app, đăng nhập, kiểm cầu nối & 3 mục

    func test01_mo_app() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp()

        let coverGone = waitCoverGone()
        XCTAssertTrue(coverGone, "Màn phủ không tự ẩn trong 120 giây")

        let readyView = waitUntil(timeout: 40) {
            let v = self.readState()?.webView ?? ""
            return v == "v-login" || v == "v-list"
        }
        XCTAssertTrue(readyView, "Trang web chưa sẵn sàng ở v-login hoặc v-list")

        if readState()?.webView == "v-login" {
            saveShot("01-login")
            try performLogin()
        }

        let inList = waitUntil(timeout: 40) {
            self.readState()?.webView == "v-list"
        }
        XCTAssertTrue(inList, "Không vào được màn danh sách máy sau khi đăng nhập")

        let bridgeReady = waitUntil(timeout: 10) {
            let st = self.readState()
            return !(st?.webNatApp ?? "").isEmpty
        }
        XCTAssertTrue(bridgeReady, "Cầu nối gốc (nat.app) chưa phản hồi")

        let st = try XCTUnwrap(readState(), "Không đọc được nhãn cb.state")
        XCTAssertFalse(st.webNatApp.isEmpty, "nat.app phải có giá trị phiên bản app")
        XCTAssertEqual(st.webShop, false, "Chế độ App Store (CBiOS) phải ẩn mua bán (shop == false)")
        XCTAssertEqual(st.natStatusHidden, false, "Thanh trạng thái phải còn hiện ở màn danh sách")

        assertSettledAfterKeyboard()

        tapTab("home", vi: "Trang chủ", en: "Home")
        pause(0.8)
        saveShot("01-tab-home")

        tapTab("mine", vi: "Máy của tôi", en: "My phones")
        pause(0.8)
        saveShot("01-tab-mine")

        tapTab("account", vi: "Tài khoản", en: "Account")
        pause(0.8)
        saveShot("01-tab-account")

        tapTab("mine", vi: "Máy của tôi", en: "My phones")
        pause(0.4)
    }

    // MARK: - Bài 2: Điều khiển máy, UDP + vd=1, FPS >= 40, cảm ứng, xoay màn

    func test02_dieu_khien() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp()
        try ensureOnList()
        try openFirstMachine()

        let streamUp = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webRTC && st.webVD == 1 && st.webFrames > 0
        }
        let stPlay = readState()
        if !streamUp {
            let logInfo: String
            if let lg = try? fetchMockLog() {
                logInfo = "rtc=\(lg.rtc), ws=\(lg.ws), page=\(lg.page ?? 0)"
            } else {
                logInfo = "không đọc được /__log"
            }
            XCTFail("Chưa lên hình UDP + vd=1 trong 40 giây (state=\(String(describing: stPlay)), log=\(logInfo))")
            return
        }

        let st = try XCTUnwrap(stPlay)
        XCTAssertTrue(st.natPlay, "nat.play phải là true khi đang điều khiển")
        XCTAssertTrue(st.natIdle, "nat.idle (giữ sáng màn) phải là true khi đang điều khiển")
        XCTAssertTrue(st.natStatusHidden, "nat.status (ẩn thanh trạng thái) phải là true khi đang điều khiển")
        XCTAssertEqual(st.natEdges, Int(UIRectEdge.all.rawValue), "nat.edges phải là 15 (UIRectEdge.all)")

        // Kiểm khung hình tăng >= 40 / giây trong 3 giây liền (tối đa 12 giây lấy mẫu)
        var streak = 0
        var prevFrames = st.webFrames
        var deltas: [Int] = []
        let deadline = Date().addingTimeInterval(12)
        while Date() < deadline && streak < 3 {
            pause(1.0)
            let cur = readState()?.webFrames ?? prevFrames
            let diff = cur - prevFrames
            deltas.append(diff)
            prevFrames = cur
            if diff >= 40 {
                streak += 1
            } else {
                streak = 0
            }
        }
        XCTAssertGreaterThanOrEqual(
            streak,
            3,
            "Khung hình không đạt >= 40/giây trong 3 giây liền (deltas=\(deltas))"
        )

        saveShot("02-play-portrait")

        // Thử chạm giữa màn + vuốt dọc dài từ dưới lên trên
        _ = try? mockCtl(query: "clear=1")
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 5), "Không thấy WKWebView")

        let center = web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        center.tap()
        pause(0.35)

        let dragStart = web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.78))
        let dragEnd = web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.22))
        dragStart.press(forDuration: 0.06, thenDragTo: dragEnd, withVelocity: .slow, thenHoldForDuration: 0.0)

        var touches: [MockTouch] = []
        let gotTouches = waitUntil(timeout: 6, interval: 0.3) {
            if let log = try? self.fetchMockLog() {
                touches = log.touch
                let hasDown = touches.contains { $0.a == 0 }
                let moveCount = touches.filter { $0.a == 2 }.count
                let hasUp = touches.contains { $0.a == 1 }
                return hasDown && moveCount >= 8 && hasUp
            }
            return false
        }
        XCTAssertTrue(gotTouches, "Không ghi đủ sự kiện chạm/vuốt trên máy chủ (nhận \(touches.count) gói)")

        for ev in touches {
            XCTAssertGreaterThanOrEqual(ev.x, 0.0, "Toạ độ x âm: \(ev)")
            XCTAssertLessThanOrEqual(ev.x, 1.0, "Toạ độ x > 1: \(ev)")
            XCTAssertGreaterThanOrEqual(ev.y, 0.0, "Toạ độ y âm: \(ev)")
            XCTAssertLessThanOrEqual(ev.y, 1.0, "Toạ độ y > 1: \(ev)")
        }

        let moves = touches.filter { $0.a == 2 }
        XCTAssertGreaterThanOrEqual(moves.count, 8, "Cần >= 8 gói MOVE khi vuốt dài, nhận \(moves.count)")
        if let firstMove = moves.first, let lastMove = moves.last {
            XCTAssertLessThan(
                lastMove.y,
                firstMove.y - 0.15,
                "Hướng vuốt dọc phải đi từ dưới lên trên (startY=\(firstMove.y), endY=\(lastMove.y))"
            )
        }

        // Xoay ngang rồi dọc, kiểm hình vẫn chạy
        XCUIDevice.shared.orientation = .landscapeLeft
        pause(1.2)
        let landFrames0 = readState()?.webFrames ?? 0
        let landRunning = waitUntil(timeout: 8) {
            (self.readState()?.webFrames ?? 0) > landFrames0 + 15
        }
        XCTAssertTrue(landRunning, "Hình không tiếp tục chạy sau khi xoay ngang")
        saveShot("02-play-landscape")

        XCUIDevice.shared.orientation = .portrait
        pause(1.2)
        let portFrames0 = readState()?.webFrames ?? 0
        let portRunning = waitUntil(timeout: 8) {
            (self.readState()?.webFrames ?? 0) > portFrames0 + 15
        }
        XCTAssertTrue(portRunning, "Hình không tiếp tục chạy sau khi xoay lại dọc")
        saveShot("02-play-portrait-after")
    }

    // MARK: - Bài 3: Rớt mạng giữa phiên → tự nối lại UDP không cần chạm

    func test03_rot_mang() throws {
        launchApp()
        try ensureOnList()
        try openFirstMachine()

        let initialRTC = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webRTC && st.webFrames > 0
        }
        XCTAssertTrue(initialRTC, "Chưa mở được UDP trước khi giả lập rớt mạng")

        try mockCtl(query: "down=4")

        // Chờ máy chủ ngắt thật rồi tự hết thời gian 4 giây
        pause(4.5)

        let baselineFrames = readState()?.webFrames ?? 0
        let reconnected = waitUntil(timeout: 25) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webRTC && st.webFrames > baselineFrames + 10
        }
        XCTAssertTrue(reconnected, "Không tự nối lại UDP trong 25 giây sau khi rớt mạng")
        saveShot("03-reconnected")
    }

    // MARK: - Bài 4: Mất mạng lúc mở app → màn phủ + nút Thử lại → hồi phục

    func test04_mat_mang_luc_mo() throws {
        try mockCtl(query: "down=120")

        launchApp()

        let retryBtn = app.buttons["cb.retry"]
        let coverEl = app.otherElements["cb.cover"]
        let showedCover = waitUntil(timeout: 60, interval: 0.4) {
            let coverVisible = coverEl.exists || (self.readState()?.natCover == "offline") || (self.readState()?.natCover == "busy")
            return coverVisible && retryBtn.exists && retryBtn.isHittable
        }
        XCTAssertTrue(showedCover, "Không hiện màn phủ cb.cover + nút cb.retry khi mở app lúc mất mạng")
        saveShot("04-offline-cover")

        try mockCtl(query: "down=0")

        var lastRetry = Date.distantPast
        if retryBtn.exists && retryBtn.isHittable {
            retryBtn.tap()
            lastRetry = Date()
        }

        let recovered = waitUntil(timeout: 60, interval: 0.4) {
            if let st = self.readState(),
               st.natCover == "none" && (st.webView == "v-login" || st.webView == "v-list") {
                return true
            }
            if Date().timeIntervalSince(lastRetry) >= 8,
               retryBtn.exists && retryBtn.isHittable {
                retryBtn.tap()
                lastRetry = Date()
            }
            return false
        }
        XCTAssertTrue(recovered, "Không vào lại được trang sau khi bấm Thử lại")
        saveShot("04-recovered")
    }

    // MARK: - Bài 5: Đưa app xuống nền 3 giây rồi mở lại → hình chạy tiếp

    func test05_nen() throws {
        launchApp()
        try ensureOnList()
        try openFirstMachine()

        let playing = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webRTC && st.webFrames > 0
        }
        XCTAssertTrue(playing, "Chưa phát hình UDP trước khi bấm Home")

        XCUIDevice.shared.press(.home)
        pause(3.0)
        app.activate()

        let before = readState()?.webFrames ?? 0
        let resumed = waitUntil(timeout: 10) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webFrames > before + 10
        }
        XCTAssertTrue(resumed, "Hình không chạy tiếp trong 10 giây sau khi mở lại từ nền")
        saveShot("05-resumed")
    }

    // MARK: - Bài 6: Đo mượt so sánh ?vd=1 và ?vd=0

    private struct MeasureResult {
        let json: [String: Any]
        let ready: Bool
        let frames: Int
        let vdThuc: Int
        let vdMatchCount: Int
        let sampleCount: Int
        let lastState: AppState?
    }

    func test06_do_muot() throws {
        continueAfterFailure = true
        let m1 = measureMode(vd: 1, seconds: 12)
        if app != nil && app.state != .notRunning {
            app.terminate()
        }
        let m0 = measureMode(vd: 0, seconds: 12)

        var report: [String: Any] = [
            "ts": ISO8601DateFormatter().string(from: Date()),
            "ios": UIDevice.current.systemVersion,
            "vd1": m1.json,
            "vd0": m0.json
        ]
        if let wc = m1.lastState?.webWC ?? m0.lastState?.webWC {
            report["wc"] = wc
        }

        // Luôn ghi do-muot.json trước khi đánh hỏng nếu có chế độ chưa đạt
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) {
            let att = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
            att.name = "do-muot.json"
            att.lifetime = .keepAlways
            add(att)

            if let dir = shotsDir() {
                let out = dir.appendingPathComponent("do-muot.json")
                try? data.write(to: out, options: .atomic)
            }
        }

        for (label, m, expectedVD) in [("vd=1", m1, 1), ("vd=0", m0, 0)] {
            if !m.ready || m.frames == 0 {
                XCTFail("Chế độ \(label) chưa chạy hình (ready=\(m.ready), frames=\(m.frames), lastState=\(String(describing: m.lastState)))")
            } else if m.vdMatchCount * 2 <= m.sampleCount {
                XCTFail("Chế độ \(label) chỉ có webVD==\(expectedVD) ở \(m.vdMatchCount)/\(m.sampleCount) mẫu (vd_thuc=\(m.vdThuc), lastState=\(String(describing: m.lastState)))")
            }
        }
    }

    private func measureMode(vd: Int, seconds: Int) -> MeasureResult {
        launchApp(extraQuery: "vd=\(vd)")
        guard prepareForMeasure() else {
            let last = readState()
            let dict: [String: Any] = [
                "vd_param": vd,
                "ready": false,
                "frames": 0,
                "avg_fps": 0.0,
                "size": last?.webSize ?? [0, 0],
                "vd_thuc": last?.webVD ?? -1,
                "rtc_mat": 0,
                "samples": []
            ]
            return MeasureResult(json: dict, ready: false, frames: 0, vdThuc: last?.webVD ?? -1, vdMatchCount: 0, sampleCount: 0, lastState: last)
        }

        // Trên iOS cũ không có WebCodecs: vd=1 vẫn đi UDP, còn vd=0 giải mã phần mềm qua TCP (rtc=false)
        let requireRTC = (vd == 1)
        let ready = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && (!requireRTC || st.webRTC) && st.webFrames > 0
        }
        guard ready, let startState = readState() else {
            let last = readState()
            let dict: [String: Any] = [
                "vd_param": vd,
                "ready": false,
                "frames": 0,
                "avg_fps": 0.0,
                "size": last?.webSize ?? [0, 0],
                "vd_thuc": last?.webVD ?? -1,
                "rtc_mat": 0,
                "samples": []
            ]
            return MeasureResult(json: dict, ready: false, frames: 0, vdThuc: last?.webVD ?? -1, vdMatchCount: 0, sampleCount: 0, lastState: last)
        }

        let startFrames = startState.webFrames
        let startTime = Date()
        var samples: [[String: Any]] = []
        var fpsSum = 0
        var vdSum = 0
        var vdValid = 0
        var vdMatch = 0
        var rtcMat = 0
        var lastSize = startState.webSize
        var lastState: AppState? = startState

        for sec in 1...seconds {
            pause(1.0)
            let cur = readState()
            if let c = cur {
                lastState = c
                if c.webSize.count >= 2 && (c.webSize[0] > 0 || c.webSize[1] > 0) {
                    lastSize = c.webSize
                }
            }
            let curFrames = cur?.webFrames ?? startFrames
            let curFps = cur?.webFPS ?? 0
            let curVD = cur?.webVD ?? -1
            let curRTC = cur?.webRTC ?? false
            fpsSum += curFps
            if curVD >= 0 {
                vdSum += curVD
                vdValid += 1
            }
            if curVD == vd {
                vdMatch += 1
            }
            if !curRTC {
                rtcMat += 1
            }
            samples.append([
                "t": sec,
                "frames": curFrames - startFrames,
                "fps": curFps,
                "vd": curVD,
                "rtc": curRTC
            ])
        }

        let endState = readState()
        if let e = endState {
            lastState = e
        }
        let endFrames = endState?.webFrames ?? startFrames
        let elapsed = max(0.1, Date().timeIntervalSince(startTime))
        let totalFrames = max(0, endFrames - startFrames)
        let avgFps = Double(totalFrames) / elapsed
        let vdThuc = vdValid > 0 ? Int((Double(vdSum) / Double(vdValid)).rounded()) : -1
        saveShot("06-do-muot-vd\(vd)")

        let dict: [String: Any] = [
            "vd_param": vd,
            "ready": true,
            "elapsed_s": (elapsed * 100).rounded() / 100,
            "frames": totalFrames,
            "avg_fps": (avgFps * 10).rounded() / 10,
            "reported_fps_avg": (Double(fpsSum) / Double(seconds) * 10).rounded() / 10,
            "size": lastSize,
            "vd_thuc": vdThuc,
            "rtc_mat": rtcMat,
            "samples": samples
        ]
        return MeasureResult(
            json: dict,
            ready: true,
            frames: totalFrames,
            vdThuc: vdThuc,
            vdMatchCount: vdMatch,
            sampleCount: samples.count,
            lastState: lastState
        )
    }

    // MARK: - Bài 7: Tự xoay màn ngang theo luồng video (chỉ iPhone; iPad kiểm hình vẫn chạy)

    func test07_xoay_ngang() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp()
        try ensureOnList()
        try openFirstMachine()

        let playing = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webRTC && st.webFrames > 0
        }
        XCTAssertTrue(playing, "Chưa phát hình UDP trước khi bật màn ngang")

        let isPad = UIDevice.current.userInterfaceIdiom == .pad
        try mockCtl(query: "land=1")

        if isPad {
            let framesBefore = readState()?.webFrames ?? 0
            let padRunning = waitUntil(timeout: 8) {
                guard let st = self.readState() else { return false }
                return st.webView == "v-play" && st.webFrames > framesBefore + 15
            }
            XCTAssertTrue(padRunning, "iPad: hình không tiếp tục chạy khi chuyển sang clip ngang")
            saveShot("07-ngang")

            try mockCtl(query: "land=0")
            let framesBack = readState()?.webFrames ?? 0
            let padBack = waitUntil(timeout: 8) {
                guard let st = self.readState() else { return false }
                return st.webView == "v-play" && st.webFrames > framesBack + 15
            }
            XCTAssertTrue(padBack, "iPad: hình không tiếp tục chạy khi quay lại clip dọc")
            saveShot("07-doc-lai")
            return
        }

        let rotatedLand = waitUntil(timeout: 8) {
            guard let st = self.readState() else { return false }
            return st.natLand && st.natOri && !st.webRot
        }
        let stLand = readState()
        XCTAssertTrue(
            rotatedLand,
            "iPhone không xoay ngang thật trong 8 giây (state=\(String(describing: stLand)))"
        )

        let landFrames0 = stLand?.webFrames ?? 0
        let framesGrowing = waitUntil(timeout: 8) {
            (self.readState()?.webFrames ?? 0) > landFrames0 + 15
        }
        XCTAssertTrue(framesGrowing, "Khung hình không tiếp tục tăng khi đang ở màn ngang")
        saveShot("07-ngang")

        // Vuốt ngang 1 lần (không gọi clear=1 vì clear=1 đưa land về 0)
        let prevTouchCount = (try? fetchMockLog())?.touch.count ?? 0
        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 5), "Không thấy WKWebView khi đang ngang")
        let swipeStart = web.coordinate(withNormalizedOffset: CGVector(dx: 0.25, dy: 0.5))
        let swipeEnd = web.coordinate(withNormalizedOffset: CGVector(dx: 0.75, dy: 0.5))
        swipeStart.press(forDuration: 0.06, thenDragTo: swipeEnd, withVelocity: .slow, thenHoldForDuration: 0.0)

        var newTouches: [MockTouch] = []
        let gotSwipe = waitUntil(timeout: 6, interval: 0.3) {
            if let log = try? self.fetchMockLog(), log.touch.count > prevTouchCount {
                let slice = Array(log.touch.dropFirst(prevTouchCount))
                newTouches = slice
                return slice.contains { $0.a == 0 } && slice.contains { $0.a == 2 } && slice.contains { $0.a == 1 }
            }
            return false
        }
        XCTAssertTrue(gotSwipe, "Không nhận đủ gói chạm khi vuốt ngang (nhận \(newTouches.count) gói mới)")
        for ev in newTouches {
            XCTAssertGreaterThanOrEqual(ev.x, 0.0, "Toạ độ x ngoài 0..1 khi ngang: \(ev)")
            XCTAssertLessThanOrEqual(ev.x, 1.0, "Toạ độ x ngoài 0..1 khi ngang: \(ev)")
            XCTAssertGreaterThanOrEqual(ev.y, 0.0, "Toạ độ y ngoài 0..1 khi ngang: \(ev)")
            XCTAssertLessThanOrEqual(ev.y, 1.0, "Toạ độ y ngoài 0..1 khi ngang: \(ev)")
        }

        try mockCtl(query: "land=0")
        let rotatedBack = waitUntil(timeout: 8) {
            guard let st = self.readState() else { return false }
            return !st.natLand && !st.natOri
        }
        let stBack = readState()
        XCTAssertTrue(
            rotatedBack,
            "iPhone không quay lại màn dọc trong 8 giây (state=\(String(describing: stBack)))"
        )
        saveShot("07-doc-lai")
    }

    // MARK: - Bài 8: Kiểm âm thanh Opus (WebCodecs hoặc đường soft trên iOS cũ)

    func test08_tieng() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp()
        try ensureOnList()
        try openFirstMachine()

        let playing = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webFrames > 0
        }
        XCTAssertTrue(playing, "Chưa phát hình trước khi kiểm âm thanh")

        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 5), "Không thấy WKWebView")
        let tapPt = web.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5))
        tapPt.tap()

        _ = waitUntil(timeout: 12, interval: 0.4) {
            guard let st = self.readState() else { return false }
            return st.aud.st == "running" && st.aud.n > 50 && st.aud.peak > 0.02
        }

        // Nếu sau 12 giây AudioContext chưa running thì chạm thêm 1 lần nữa và chờ thêm 8 giây
        if readState()?.aud.st != "running" {
            tapPt.tap()
            _ = waitUntil(timeout: 8, interval: 0.4) {
                guard let st = self.readState() else { return false }
                return st.aud.st == "running" && st.aud.n > 50 && st.aud.peak > 0.02
            }
        }

        let st = try XCTUnwrap(readState(), "Không đọc được trạng thái cb.state khi kiểm âm thanh")

        let report: [String: Any] = [
            "ts": ISO8601DateFormatter().string(from: Date()),
            "ios": UIDevice.current.systemVersion,
            "model": UIDevice.current.model,
            "aud": [
                "has": st.aud.has,
                "soft": st.aud.soft,
                "on": st.aud.on,
                "act": st.aud.act,
                "st": st.aud.st,
                "n": st.aud.n,
                "peak": st.aud.peak
            ],
            "cat": st.webCat,
            "nat_audio": st.natAudio
        ]

        // Luôn ghi aud.json trước khi đánh hỏng
        if let data = try? JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]) {
            let att = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
            att.name = "aud.json"
            att.lifetime = .keepAlways
            add(att)

            if let dir = shotsDir() {
                let out = dir.appendingPathComponent("aud.json")
                try? data.write(to: out, options: .atomic)
            }
        }

        XCTAssertTrue(st.aud.has, "aud.has phải luôn là true trên cả ba máy ảo (state=\(st))")
        if st.aud.st != "running" {
            XCTFail("AudioContext không chuyển sang trạng thái running sau 2 lần chạm (st=\(st.aud.st), state=\(st))")
        } else {
            XCTAssertGreaterThan(st.aud.n, 50, "Khi AudioContext running, aud.n phải > 50 (nhận \(st.aud.n))")
            XCTAssertGreaterThan(st.aud.peak, 0.02, "Khi AudioContext running, aud.peak phải > 0.02 (nhận \(st.aud.peak))")
        }
        saveShot("08-tieng")
    }

    // MARK: - Bài 9: Luồng Quên mật khẩu (đăng xuất nếu đang đăng nhập → đặt lại mật khẩu → vào v-list)

    func test09_quen_mat_khau() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp()

        let coverGone = waitCoverGone()
        XCTAssertTrue(coverGone, "Màn phủ không tự ẩn trong 120 giây")

        let ready = waitUntil(timeout: 40) {
            let v = self.readState()?.webView ?? ""
            return v == "v-login" || v == "v-list" || v == "v-play"
        }
        XCTAssertTrue(ready, "Trang web chưa sẵn sàng")

        // Nếu đang đăng nhập thì vào Tài khoản → Đăng xuất để về màn đăng nhập
        if readState()?.webView != "v-login" {
            try logoutToLogin()
        }

        let onLogin = waitUntil(timeout: 40) {
            self.readState()?.webView == "v-login"
        }
        XCTAssertTrue(onLogin, "Không về được màn đăng nhập (v-login)")

        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 8), "Không thấy WKWebView")

        let forgotPred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", "Quên mật khẩu", "Forgot password")
        let forgotBtn = web.buttons.matching(forgotPred).firstMatch
        let forgotLink = web.links.matching(forgotPred).firstMatch
        let forgotText = web.staticTexts.matching(forgotPred).firstMatch
        let foundForgot = waitUntil(timeout: 10) {
            forgotBtn.exists || forgotLink.exists || forgotText.exists
        }
        XCTAssertTrue(foundForgot, "Không thấy nút « Quên mật khẩu? » trên màn đăng nhập")

        let pickForgot: () -> XCUIElement = {
            if forgotBtn.exists { return forgotBtn }
            if forgotLink.exists { return forgotLink }
            return forgotText
        }

        var forgotEl = pickForgot()
        for _ in 0..<2 {
            if forgotEl.exists && forgotEl.isHittable {
                break
            }
            web.swipeUp()
            pause(0.4)
            forgotEl = pickForgot()
        }
        forgotEl.tap()

        // Chờ hiện ô nhập email khôi phục; nếu 5 giây chưa thấy biểu mẫu thì bấm lại 1 lần
        let sendPred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Gửi mã", "Gửi email", "Send code", "Send"
        )
        let sendBtn = web.buttons.matching(sendPred).firstMatch
        var forgotFormShown = waitUntil(timeout: 5) {
            sendBtn.exists && web.textFields.count > 0
        }
        if !forgotFormShown {
            forgotEl = pickForgot()
            if forgotEl.exists && !forgotEl.isHittable {
                web.swipeUp()
                pause(0.4)
            }
            if forgotEl.exists {
                forgotEl.tap()
            }
            forgotFormShown = waitUntil(timeout: 10) {
                sendBtn.exists && web.textFields.count > 0
            }
        }
        XCTAssertTrue(forgotFormShown, "Không hiện biểu mẫu Quên mật khẩu với ô email và nút Gửi mã")
        saveShot("09-quen-mk")

        // Nhập email vào ô email hiển thị (ưu tiên ô đang hiện/cuối cùng trong biểu mẫu quên mật khẩu)
        let emailField = findVisibleTextField(in: web)
        XCTAssertNotNil(emailField, "Không tìm thấy ô nhập email khôi phục")
        if let ef = emailField {
            clearAndType(ef, text: testEmail)
        }
        sendBtn.tap()

        // Chờ sang bước nhập mã 123456 + mật khẩu mới
        let confirmPred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Đặt lại mật khẩu", "Đổi mật khẩu", "Xác nhận", "Reset password", "Change password"
        )
        let confirmBtn = web.buttons.matching(confirmPred).firstMatch
        let step2Shown = waitUntil(timeout: 12) {
            confirmBtn.exists && web.secureTextFields.count > 0
        }
        XCTAssertTrue(step2Shown, "Không chuyển sang bước nhập mã 123456 và mật khẩu mới")

        let codeField = findVisibleTextField(in: web)
        XCTAssertNotNil(codeField, "Không thấy ô nhập mã xác nhận 123456")
        if let cf = codeField {
            clearAndType(cf, text: "123456")
        }

        let newPwField = findVisibleSecureField(in: web)
        XCTAssertNotNil(newPwField, "Không thấy ô nhập mật khẩu mới")
        if let pf = newPwField {
            clearAndType(pf, text: "MatKhauMoi123!")
        }

        confirmBtn.tap()

        let enteredList = waitUntil(timeout: 40, interval: 0.4) {
            self.dismissSavePasswordIfNeeded()
            return self.readState()?.webView == "v-list"
        }
        dismissSavePasswordIfNeeded()
        XCTAssertTrue(enteredList, "Không vào được v-list sau khi hoàn tất Quên mật khẩu")
        assertSettledAfterKeyboard()
        saveShot("09-sau-doi-mk")
    }

    // MARK: - Bài 10: Chụp bộ ảnh giới thiệu app bằng tiếng Việt

    func test10_anh_tieng_viet() throws {
        _ = try? mockCtl(query: "clear=1")
        launchApp(vietnamese: true)
        try ensureOnList()

        // Vào Tài khoản và bảo đảm giao diện đang ở tiếng Việt (đổi trực tiếp, không tải lại trang)
        tapTab("account", vi: "Tài khoản", en: "Account")
        pause(0.8)

        let web = app.webViews.firstMatch
        XCTAssertTrue(web.waitForExistence(timeout: 8), "Không thấy WKWebView")

        let viPred = NSPredicate(format: "label ==[c] %@", "Tiếng Việt")
        let viBtn = web.buttons.matching(viPred).firstMatch
        if viBtn.waitForExistence(timeout: 4) && viBtn.isHittable {
            viBtn.tap()
            pause(1.5)
            let onList = waitUntil(timeout: 20) {
                self.readState()?.webView == "v-list"
            }
            XCTAssertTrue(onList, "Không ở lại v-list sau khi bấm Tiếng Việt")
        }

        tapTab("home", vi: "Trang chủ", en: "Home")
        pause(1.0)
        saveShot("10-vi-trang-chu")

        tapTab("mine", vi: "Máy của tôi", en: "My phones")
        pause(4.0)
        saveShot("10-vi-may-cua-toi")

        tapTab("account", vi: "Tài khoản", en: "Account")
        pause(1.0)
        saveShot("10-vi-tai-khoan")

        try openFirstMachine()
        let playing = waitUntil(timeout: 40) {
            guard let st = self.readState() else { return false }
            return st.webView == "v-play" && st.webFrames > 60
        }
        XCTAssertTrue(playing, "Chưa phát quá 60 khung hình trong 40 giây")
        pause(5.0)
        saveShot("10-vi-dieu-khien")

        // Đóng app, mở lại rồi đăng xuất để chụp màn đăng nhập tiếng Việt
        if app.state != .notRunning {
            app.terminate()
        }
        launchApp(vietnamese: true)
        try ensureOnList()
        try logoutToLogin()

        let onLogin = waitUntil(timeout: 40) {
            self.readState()?.webView == "v-login"
        }
        XCTAssertTrue(onLogin, "Không về được màn đăng nhập (v-login)")
        pause(1.0)
        saveShot("10-vi-dang-nhap")

        let loginWeb = app.webViews.firstMatch
        let loginViPred = NSPredicate(format: "label CONTAINS[c] %@", "Đăng nhập")
        let hasLoginVi = loginWeb.waitForExistence(timeout: 5) && (
            loginWeb.buttons.matching(loginViPred).firstMatch.exists ||
            loginWeb.staticTexts.matching(loginViPred).firstMatch.exists
        )
        if !hasLoginVi {
            XCTFail("Giao diện chưa ra tiếng Việt")
        }
    }

    private func logoutToLogin() throws {
        tapTab("account", vi: "Tài khoản", en: "Account")
        pause(0.8)

        let web = app.webViews.firstMatch
        let logoutPred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", "Đăng xuất", "Sign out")
        let logoutBtn = web.buttons.matching(logoutPred).firstMatch
        if !logoutBtn.waitForExistence(timeout: 6) {
            web.swipeUp()
            pause(0.4)
        }
        XCTAssertTrue(logoutBtn.waitForExistence(timeout: 6), "Không thấy nút Đăng xuất trong mục Tài khoản")
        logoutBtn.tap()

        // Nếu hiện hộp xác nhận Đăng xuất thì bấm đồng ý
        pause(0.5)
        let alert = app.alerts.firstMatch
        if alert.exists {
            let okPred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label ==[c] %@", "Đăng xuất", "Sign out", "OK")
            let okBtn = alert.buttons.matching(okPred).firstMatch
            if okBtn.exists {
                okBtn.tap()
            }
        }
    }

    private func findVisibleTextField(in web: XCUIElement) -> XCUIElement? {
        let all = web.textFields.allElementsBoundByIndex
        for el in all.reversed() {
            if el.exists && el.isHittable {
                return el
            }
        }
        return all.last(where: { $0.exists })
    }

    private func findVisibleSecureField(in web: XCUIElement) -> XCUIElement? {
        let all = web.secureTextFields.allElementsBoundByIndex
        for el in all.reversed() {
            if el.exists && el.isHittable {
                return el
            }
        }
        return all.last(where: { $0.exists })
    }

    private func clearAndType(_ field: XCUIElement, text: String) {
        field.tap()
        if let existing = field.value as? String, !existing.isEmpty,
           existing != (field.placeholderValue ?? "") {
            let del = String(repeating: XCUIKeyboardKey.delete.rawValue, count: min(existing.count + 4, 80))
            field.typeText(del)
        }
        field.typeText(text)
    }

    /// Chờ màn phủ ẩn (chịu được lúc kho chứng chỉ trustd máy ảo treo), tự bấm Thử lại tối đa 1 lần mỗi 8 giây.
    private func waitCoverGone(_ timeout: TimeInterval = 120) -> Bool {
        let retryBtn = app.buttons["cb.retry"]
        var lastRetry = Date.distantPast
        return waitUntil(timeout: timeout, interval: 0.4) {
            if self.readState()?.natCover == "none" {
                return true
            }
            if Date().timeIntervalSince(lastRetry) >= 8,
               retryBtn.exists && retryBtn.isHittable {
                retryBtn.tap()
                lastRetry = Date()
            }
            return false
        }
    }

    /// Chuẩn bị mở máy đầu tiên cho bài đo (không gọi XCTAssert để không đánh hỏng trước khi ghi do-muot.json).
    private func prepareForMeasure() -> Bool {
        guard waitCoverGone() else {
            return false
        }
        guard waitUntil(timeout: 40, condition: {
            let v = self.readState()?.webView ?? ""
            return v == "v-login" || v == "v-list" || v == "v-play"
        }) else {
            return false
        }
        if readState()?.webView == "v-login" {
            guard attemptLogin() else { return false }
        }
        if readState()?.webView == "v-list" {
            return attemptOpenFirstMachine()
        }
        return readState()?.webView == "v-play"
    }

    // MARK: - Hỗ trợ điều khiển app và web

    private func launchApp(extraQuery: String = "", vietnamese: Bool = false) {
        let application = XCUIApplication()
        var url = "\(baseURL)/play.html"
        if !extraQuery.isEmpty {
            url += "?\(extraQuery)"
        }
        application.launchEnvironment["CB_URL"] = url
        application.launchEnvironment["CB_TEST"] = "1"
        if vietnamese {
            application.launchArguments += ["-AppleLanguages", "(vi)", "-AppleLocale", "vi_VN"]
        }
        application.launch()
        self.app = application
    }

    private func ensureOnList() throws {
        let coverGone = waitCoverGone()
        XCTAssertTrue(coverGone, "Màn phủ chưa ẩn trong 120 giây")

        let ready = waitUntil(timeout: 40) {
            let v = self.readState()?.webView ?? ""
            return v == "v-login" || v == "v-list" || v == "v-play"
        }
        XCTAssertTrue(ready, "Trang web chưa tải xong màn hình chính")

        if readState()?.webView == "v-login" {
            try performLogin()
        }

        let onList = waitUntil(timeout: 40) {
            self.readState()?.webView == "v-list"
        }
        XCTAssertTrue(onList, "Không vào được danh sách máy")
    }

    private func performLogin() throws {
        XCTAssertTrue(attemptLogin(), "Đăng nhập không chuyển sang v-list")
    }

    private func attemptLogin() -> Bool {
        let web = app.webViews.firstMatch
        guard web.waitForExistence(timeout: 10) else { return false }

        let emailField = web.textFields.firstMatch
        guard emailField.waitForExistence(timeout: 10) else { return false }
        emailField.tap()
        if let existing = emailField.value as? String, !existing.isEmpty, existing != "Email" {
            let clearSeq = String(repeating: XCUIKeyboardKey.delete.rawValue, count: existing.count)
            emailField.typeText(clearSeq)
        }
        emailField.typeText(testEmail)

        let pwField = web.secureTextFields.firstMatch
        guard pwField.waitForExistence(timeout: 10) else { return false }
        pwField.tap()
        pwField.typeText(testPassword)

        let submitVi = web.buttons["Đăng nhập"]
        let submitEn = web.buttons["Sign in"]
        if submitVi.exists && submitVi.isHittable {
            submitVi.tap()
        } else if submitEn.exists && submitEn.isHittable {
            submitEn.tap()
        } else {
            pwField.typeText("\n")
        }

        // Chờ rời khỏi màn đăng nhập và tự tắt hộp "Lưu mật khẩu" của iOS nếu xuất hiện
        let loggedIn = waitUntil(timeout: 40, interval: 0.4) {
            self.dismissSavePasswordIfNeeded()
            return self.readState()?.webView == "v-list"
        }
        dismissSavePasswordIfNeeded()
        return loggedIn
    }

    private func dismissSavePasswordIfNeeded() {
        let candidates = ["Not Now", "Không phải lúc này", "Never for This Website", "Không bao giờ"]
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        var hosts: [XCUIApplication] = [springboard]
        if let currentApp = app {
            hosts.insert(currentApp, at: 0)
        }
        for host in hosts {
            for title in candidates {
                let btn = host.buttons[title]
                if btn.exists && btn.isHittable {
                    btn.tap()
                    return
                }
            }
        }
    }

    private func tapWebTab(vi: String, en: String) {
        let web = app.webViews.firstMatch
        let pred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", vi, en)
        let btn = web.buttons.matching(pred).firstMatch
        if btn.waitForExistence(timeout: 6) {
            btn.tap()
        }
    }

    // 02/01 · #166 — Bấm tab dưới chân trang và xác nhận web.tab đổi đúng (thử lại tối đa 1 lần)
    private func tapTab(_ tab: String, vi: String, en: String, file: StaticString = #filePath, line: UInt = #line) {
        let web = app.webViews.firstMatch
        let pred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", vi, en)

        for attempt in 1...2 {
            let btn = web.buttons.matching(pred).firstMatch
            if btn.waitForExistence(timeout: attempt == 1 ? 6 : 2) {
                btn.tap()
            }
            if waitUntil(timeout: 4, condition: { self.readState()?.webTab == tab }) {
                return
            }
        }

        let st = readState()
        XCTFail("Bấm « \(vi) » (\(tab)) không ăn: \(layoutDiag(st))", file: file, line: line)
    }

    // 02/01 · #166 — Xác nhận trang và thanh tab dưới không bị lệch sau khi bàn phím đóng
    private func assertSettledAfterKeyboard(file: StaticString = #filePath, line: UInt = #line) {
        let settled = waitUntil(timeout: 6) {
            guard let st = self.readState() else { return false }
            guard !st.natKbd else { return false }
            guard st.natScr.count >= 3, st.webVV.count >= 3 else { return false }
            let offsetY = st.natScr[0]
            let contentH = st.natScr[1]
            let boundsH = st.natScr[2]
            let scrollOk = (offsetY <= 1) || (contentH > boundsH + 1)
            let vvH = st.webVV[1]
            let innerH = st.webVV[2]
            let navOk = st.webNavB > 0 && (abs(st.webNavB - vvH) <= 2 || abs(st.webNavB - innerH) <= 2)
            return scrollOk && navOk
        }
        if !settled {
            let st = readState()
            XCTFail("Trang bị lệch sau khi bàn phím đóng (\(layoutDiag(st)))", file: file, line: line)
        }
    }

    private func layoutDiag(_ st: AppState?) -> String {
        guard let st else { return "state=nil" }
        return "view=\(st.webView) tab=\(st.webTab) sy=\(st.webSY) scr=\(st.natScr) kbd=\(st.natKbd) vv=\(st.webVV) navb=\(st.webNavB)"
    }

    private func openFirstMachine() throws {
        XCTAssertTrue(attemptOpenFirstMachine(), "Không mở được máy đầu tiên sang v-play")
    }

    private func firstHittable(in query: XCUIElementQuery, limit: Int = 6) -> XCUIElement? {
        let els = query.allElementsBoundByIndex
        let count = min(els.count, limit)
        for i in 0..<count {
            let el = els[i]
            if el.exists && el.isHittable {
                return el
            }
        }
        return nil
    }

    private func attemptOpenFirstMachine() -> Bool {
        tapWebTab(vi: "Máy của tôi", en: "My phones")
        let web = app.webViews.firstMatch
        guard web.waitForExistence(timeout: 10) else { return false }

        // Khớp chính xác (==[c]) để tránh bấm nhầm vào thanh trạng thái phía trên có chữ "tap to control" / "running"
        let listBtnPred = NSPredicate(format: "label ==[c] %@ OR label ==[c] %@", "Mở máy", "Open")
        let gridHitPred = NSPredicate(
            format: "label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@",
            "Bấm để điều khiển",
            "Tap to control",
            "● Đang chạy",
            "● Running",
            "Đang chạy",
            "Running"
        )
        let namePred = NSPredicate(format: "label ==[c] %@", "Máy chơi game")

        let opened = waitUntil(timeout: 40, interval: 0.5) {
            if self.readState()?.webView == "v-play" {
                return true
            }
            if let btn = self.firstHittable(in: web.buttons.matching(listBtnPred), limit: 6) {
                btn.tap()
                return self.waitUntil(timeout: 6) { self.readState()?.webView == "v-play" }
            }
            if let hit = self.firstHittable(in: web.staticTexts.matching(gridHitPred), limit: 6) {
                hit.tap()
                return self.waitUntil(timeout: 6) { self.readState()?.webView == "v-play" }
            }
            // Dự phòng cuối: chạm giữa thẻ phía trên tên máy 90 điểm theo toạ độ WKWebView
            let nameEl = self.firstHittable(in: web.staticTexts.matching(namePred), limit: 6)
                ?? web.staticTexts.matching(namePred).firstMatch
            if nameEl.exists {
                let wf = web.frame
                let nf = nameEl.frame
                if !wf.isEmpty && !nf.isEmpty {
                    let dx = nf.midX - wf.minX
                    let dy = max(10, nf.minY - 90 - wf.minY)
                    let target = web.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: dx, dy: dy))
                    target.tap()
                    return self.waitUntil(timeout: 6) { self.readState()?.webView == "v-play" }
                }
            }
            return false
        }
        return opened || (readState()?.webView == "v-play")
    }

    // MARK: - Đọc nhãn cb.state và gọi máy chủ giả lập

    private struct AudState {
        let has: Bool
        let soft: Bool
        let on: Bool
        let act: Bool
        let st: String
        let n: Int
        let peak: Double
    }

    private struct AppState {
        let webView: String
        let webFirst: Bool
        let webRTC: Bool
        let webWC: Bool?
        let webVD: Int
        let webFrames: Int
        let webFPS: Int
        let webNatApp: String
        let webShop: Bool
        let webRot: Bool
        let webCat: String
        let webSize: [Int]
        let webStage: [Int]
        let webTab: String
        let webSY: Int
        let webVV: [Int]
        let webNavB: Int
        let aud: AudState

        let natPlay: Bool
        let natIdle: Bool
        let natStatusHidden: Bool
        let natEdges: Int
        let natCover: String
        let natAudio: String
        let natLand: Bool
        let natOri: Bool
        let natScr: [Int]
        let natKbd: Bool
    }

    private func parseIntPair(_ raw: Any?) -> [Int] {
        guard let arr = raw as? [Any], arr.count >= 2 else { return [0, 0] }
        let a = (arr[0] as? NSNumber)?.intValue ?? 0
        let b = (arr[1] as? NSNumber)?.intValue ?? 0
        return [a, b]
    }

    private func parseIntTriple(_ raw: Any?) -> [Int] {
        guard let arr = raw as? [Any], arr.count >= 3 else { return [0, 0, 0] }
        let a = (arr[0] as? NSNumber)?.intValue ?? 0
        let b = (arr[1] as? NSNumber)?.intValue ?? 0
        let c = (arr[2] as? NSNumber)?.intValue ?? 0
        return [a, b, c]
    }

    private func currentTestSlug() -> String {
        let trimmed = name
            .replacingOccurrences(of: "-[", with: "")
            .replacingOccurrences(of: "]", with: "")
        let parts = trimmed.split(separator: " ")
        let raw = parts.last.map(String.init) ?? trimmed
        let allowed = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "_-"))
        return raw.unicodeScalars.map { allowed.contains($0) ? String($0) : "_" }.joined()
    }

    private func readRawState() -> String? {
        guard let currentApp = app, currentApp.state != .notRunning else { return nil }
        let lbl = currentApp.staticTexts["cb.state"]
        if lbl.exists {
            return lbl.label
        }
        let fallback = currentApp.descendants(matching: .any).matching(identifier: "cb.state").firstMatch
        guard fallback.exists else { return nil }
        return fallback.label
    }

    private func readState() -> AppState? {
        guard let raw = readRawState(),
              let data = raw.data(using: .utf8),
              let root = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else {
            return nil
        }

        let web = root["web"] as? [String: Any] ?? [:]
        let nat = root["nat"] as? [String: Any] ?? [:]
        let webNat = web["nat"] as? [String: Any] ?? [:]
        let audDict = web["aud"] as? [String: Any] ?? [:]

        let aud = AudState(
            has: (audDict["has"] as? Bool) ?? false,
            soft: (audDict["soft"] as? Bool) ?? false,
            on: (audDict["on"] as? Bool) ?? false,
            act: (audDict["act"] as? Bool) ?? false,
            st: (audDict["st"] as? String) ?? "",
            n: (audDict["n"] as? NSNumber)?.intValue ?? 0,
            peak: (audDict["peak"] as? NSNumber)?.doubleValue ?? 0.0
        )

        return AppState(
            webView: (web["view"] as? String) ?? "",
            webFirst: (web["first"] as? Bool) ?? false,
            webRTC: (web["rtc"] as? Bool) ?? false,
            webWC: web["wc"] as? Bool,
            webVD: (web["vd"] as? NSNumber)?.intValue ?? ((web["vd"] as? Bool) == true ? 1 : 0),
            webFrames: (web["frames"] as? NSNumber)?.intValue ?? 0,
            webFPS: (web["fps"] as? NSNumber)?.intValue ?? 0,
            webNatApp: (webNat["app"] as? String) ?? "",
            webShop: (web["shop"] as? Bool) ?? true,
            webRot: (web["rot"] as? Bool) ?? false,
            webCat: (web["cat"] as? String) ?? "",
            webSize: parseIntPair(web["size"]),
            webStage: parseIntPair(web["stage"]),
            webTab: (web["tab"] as? String) ?? "",
            webSY: (web["sy"] as? NSNumber)?.intValue ?? 0,
            webVV: parseIntTriple(web["vv"]),
            webNavB: (web["navb"] as? NSNumber)?.intValue ?? 0,
            aud: aud,
            natPlay: (nat["play"] as? Bool) ?? false,
            natIdle: (nat["idle"] as? Bool) ?? false,
            natStatusHidden: (nat["status"] as? Bool) ?? false,
            natEdges: (nat["edges"] as? NSNumber)?.intValue ?? 0,
            natCover: (nat["cover"] as? String) ?? "",
            natAudio: (nat["audio"] as? String) ?? "",
            natLand: (nat["land"] as? Bool) ?? false,
            natOri: (nat["ori"] as? Bool) ?? false,
            natScr: parseIntTriple(nat["scr"]),
            natKbd: (nat["kbd"] as? Bool) ?? false
        )
    }

    private struct MockTouch: Decodable {
        let a: Int
        let id: Int
        let x: Double
        let y: Double
        let via: String
    }

    private struct MockLog: Decodable {
        let touch: [MockTouch]
        let rtc: Int
        let ws: Int
        let page: Int?
        let login: Int
    }

    @discardableResult
    private func mockCtl(query: String) throws -> Data {
        try httpGet(path: "/__ctl?\(query)")
    }

    private func fetchMockLog() throws -> MockLog {
        let data = try httpGet(path: "/__log")
        return try JSONDecoder().decode(MockLog.self, from: data)
    }

    private func httpGet(path: String) throws -> Data {
        // Lần 3 đi cổng TLS, phòng khi iOS chặn HTTP thường (-1022)
        let bases = [ctlURL, ctlURL, baseURL]

        var lastErr: Error = NSError(
            domain: "CloudBlueUITests",
            code: -3,
            userInfo: [NSLocalizedDescriptionKey: "Gọi \(path) thất bại"]
        )
        for attempt in 1...3 {
            guard let url = URL(string: "\(bases[attempt - 1])\(path)") else {
                throw NSError(domain: "CloudBlueUITests", code: -1, userInfo: [NSLocalizedDescriptionKey: "URL sai: \(path)"])
            }
            var req = URLRequest(url: url)
            req.cachePolicy = .reloadIgnoringLocalCacheData
            req.timeoutInterval = 5

            let sem = DispatchSemaphore(value: 0)
            var outData: Data?
            var outErr: Error?

            let task = httpSession.dataTask(with: req) { data, _, err in
                outData = data
                outErr = err
                sem.signal()
            }
            task.resume()

            if sem.wait(timeout: .now() + 5) == .timedOut {
                task.cancel()
                lastErr = NSError(
                    domain: "CloudBlueUITests",
                    code: -2,
                    userInfo: [NSLocalizedDescriptionKey: "Quá 5 giây khi gọi \(path) (lần \(attempt))"]
                )
            } else if let err = outErr {
                lastErr = err
            } else {
                return outData ?? Data()
            }
            if attempt < 3 {
                pause(0.3)
            }
        }
        throw lastErr
    }

    // MARK: - Ảnh chụp và chờ theo điều kiện

    private func shotsDir() -> URL? {
        guard let raw = ProcessInfo.processInfo.environment["CB_SHOTS"], !raw.isEmpty else {
            return nil
        }
        let dir = URL(fileURLWithPath: raw, isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private func saveShot(_ name: String) {
        let shot = XCUIScreen.main.screenshot()
        let att = XCTAttachment(screenshot: shot)
        att.name = name
        att.lifetime = .keepAlways
        add(att)

        if let dir = shotsDir() {
            let fileURL = dir.appendingPathComponent("\(name).png")
            try? shot.pngRepresentation.write(to: fileURL, options: .atomic)
        }
    }

    private func waitUntil(timeout: TimeInterval, interval: TimeInterval = 0.25, condition: () -> Bool) -> Bool {
        let end = Date().addingTimeInterval(timeout)
        while Date() < end {
            if condition() {
                return true
            }
            RunLoop.current.run(until: Date().addingTimeInterval(interval))
        }
        return condition()
    }

    private func pause(_ seconds: TimeInterval) {
        RunLoop.current.run(until: Date().addingTimeInterval(seconds))
    }
}

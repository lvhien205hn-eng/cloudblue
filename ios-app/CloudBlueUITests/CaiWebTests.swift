// 02/01 · #168 — Bài thử cài CloudBlue ra màn hình chính bằng Safari trên máy ảo iPhone / iPad.

import Foundation
import UIKit
import XCTest

final class CaiWebTests: XCTestCase {
    private let testEmail = "thu@vidu.test"
    private let testPassword = "matkhau-thu"
    private let defaultInstallURL = "https://localhost:8443/ios.html"
    private let maxTreeBytes = 400 * 1024

    private var didStartTest = false
    private var wroteReport = false
    private var langCode = "vi"
    private var deviceName = ""
    private var cachedScreenSize: CGSize = .zero
    private var recordedSteps: [String: [String: Any]] = [:]
    private var outputDir: URL?

    private lazy var safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    private lazy var springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    private lazy var sharingUI = XCUIApplication(bundleIdentifier: "com.apple.SharingUIService")
    private lazy var webapp = XCUIApplication(bundleIdentifier: "com.apple.webapp")

    override func setUpWithError() throws {
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    override func tearDownWithError() throws {
        if didStartTest {
            writeViTriJSON(attach: !wroteReport)
        }
        XCUIDevice.shared.orientation = .portrait
    }

    // MARK: - Bài thử chính: cài CloudBlue từ Safari và kiểm mở toàn màn hình

    func test_cai_tu_safari() throws {
        let env = ProcessInfo.processInfo.environment
        guard env["CB_CAI"] == "1" else {
            throw XCTSkip("Bỏ qua CaiWebTests khi CB_CAI khác 1")
        }

        didStartTest = true
        wroteReport = false
        recordedSteps = [:]

        if let rawShots = env["CB_SHOTS"], !rawShots.isEmpty {
            let base = URL(fileURLWithPath: rawShots, isDirectory: true)
            let viTri = base.appendingPathComponent("vi-tri.json")
            let dir = FileManager.default.fileExists(atPath: viTri.path)
                ? base.appendingPathComponent("lan2", isDirectory: true)
                : base
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            outputDir = dir
        } else {
            outputDir = nil
        }

        let rawLang = (env["CB_NN"] ?? "vi").trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        langCode = (rawLang == "en") ? "en" : "vi"

        let simName = (env["SIMULATOR_DEVICE_NAME"] ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        deviceName = simName.isEmpty ? UIDevice.current.name : simName

        let urlString = (env["CB_URL_CAI"] ?? "").isEmpty ? defaultInstallURL : (env["CB_URL_CAI"] ?? defaultInstallURL)
        guard let installURL = URL(string: urlString) else {
            XCTFail("Bước 0: URL CB_URL_CAI không hợp lệ: \(urlString)")
            return
        }

        // MARK: Bước 0 — Mở Safari, mở trang hướng dẫn, đóng màn chào (chờ tối đa 120s, mở lại mỗi 40s)
        XCUIDevice.shared.orientation = .portrait
        safari.launch()
        pause(1.0)
        dismissSafariWelcomeIfNeeded()
        dismissSystemDialogsIfNeeded()
        _ = currentScreenSize()

        openInstallURL(installURL, urlString: urlString)
        let loadDeadline = Date().addingTimeInterval(120)
        var lastOpenAt = Date()
        var pageLoaded = false
        while Date() < loadDeadline {
            dismissSafariWelcomeIfNeeded()
            dismissSystemDialogsIfNeeded()
            if isInstallPageVisible() {
                pageLoaded = true
                break
            }
            if Date().timeIntervalSince(lastOpenAt) >= 40 {
                openInstallURL(installURL, urlString: urlString)
                lastOpenAt = Date()
                pause(1.0)
                continue
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.5))
        }
        if !pageLoaded {
            saveTree("0")
            saveShot("0-loi")
            XCTFail("Bước 0: Không thấy trang CloudBlue (#cai) trong Safari sau 120 giây (\(urlString))")
            return
        }

        pause(0.8)
        saveTree("0")
        saveShot("0")

        // MARK: Bước 1 (& 2 nếu là nút •••) — Mở bảng Chia sẻ
        guard let shareEntry = waitForShareOrMore(timeout: 20) else {
            saveTree("1")
            saveShot("1-loi")
            XCTFail("Bước 1: Không tìm thấy nút Chia sẻ trực tiếp hoặc nút ••• trong Safari sau 20 giây")
            return
        }

        switch shareEntry {
        case .direct(let btn):
            recordStep("1", shotName: "1", element: btn, extra: ["kieu": "thang"])
            saveTree("1")
            saveShot("1")
            btn.tap()

        case .more(let moreBtn):
            recordStep("1", shotName: "1", element: moreBtn, extra: ["kieu": "bacham"])
            saveTree("1")
            saveShot("1")
            moreBtn.tap()

            guard let menuShare = waitForMenuShare(timeout: 20) else {
                saveTree("2")
                saveShot("2-loi")
                XCTFail("Bước 2: Đã bấm ••• nhưng không tìm thấy mục Chia sẻ / Share trong menu sau 20 giây")
                return
            }
            pause(0.4)
            recordStep("2", shotName: "2", element: menuShare)
            saveTree("2")
            saveShot("2")
            menuShare.tap()
        }

        // MARK: Bước 3 — Tìm và bấm « Thêm vào MH chính » trong bảng chia sẻ
        guard let addHomeEl = findAddToHomeScreenInShareSheet(timeout: 20) else {
            saveTree("3")
            saveShot("3-loi")
            XCTFail("Bước 3: Không tìm thấy mục Thêm vào MH chính / Add to Home Screen trong bảng chia sẻ")
            return
        }

        pause(0.6)
        recordStep("3", shotName: "3", element: addHomeEl)
        saveTree("3")
        saveShot("3")
        addHomeEl.tap()

        // MARK: Bước 4 — Hộp Thêm vào MH chính: kiểm tên, công tắc, bấm Thêm / Add
        guard let addConfirmBtn = waitForAddConfirmButton(timeout: 20) else {
            saveTree("4")
            saveShot("4-loi")
            XCTFail("Bước 4: Không tìm thấy nút Thêm / Add trên hộp Thêm vào MH chính sau 20 giây")
            return
        }

        pause(0.5)
        let titleText = readAddToHomeTitle()
        let switchInfo = readWebAppSwitchInfo()

        recordStep("4", shotName: "4", element: addConfirmBtn, extra: [
            "ten": titleText,
            "congtac": [
                "co": switchInfo.exists,
                "bat": switchInfo.isOn
            ]
        ])
        saveTree("4")
        saveShot("4")

        // Từ đây lỗi nào cũng ghi lại nhưng vẫn đi tiếp, để lấy đủ ảnh các bước sau (bước thiếu hẳn nút thì có « return » riêng).
        continueAfterFailure = true
        if !titleText.isEmpty {
            XCTAssertEqual(titleText, "CloudBlue", "Bước 4: Ô tên phải là CloudBlue (nhận: '\(titleText)')")
        } else {
            print("Bước 4: không đọc được ô tên (bỏ qua)")
        }
        addConfirmBtn.tap()

        // MARK: Bước 5 — Màn hình chính (SpringBoard): tìm và bấm icon CloudBlue
        pause(1.2)
        guard let appIcon = findCloudBlueIconOnSpringBoard(timeout: 20) else {
            saveTree("5")
            saveShot("5-loi")
            XCTFail("Bước 5: Không tìm thấy biểu tượng CloudBlue trên màn hình chính sau tối đa 4 lần vuốt trái")
            return
        }

        pause(0.5)
        recordStep("5", shotName: "5", element: appIcon)
        saveTree("5")
        saveShot("5")
        appIcon.tap()

        // MARK: Bước 6 — App web mở toàn màn hình, hiện màn đăng nhập play.html
        let webLoginReady = waitUntil(timeout: 60, interval: 0.5) {
            self.dismissSystemDialogsIfNeeded()
            return self.isWebAppLoginVisible()
        }

        pause(0.6)
        saveTree("6-mo", extraApp: webapp)
        saveShot("6-mo")

        if !webLoginReady {
            XCTFail("Bước 6: App web không hiện màn đăng nhập play.html trong 60 giây")
            return
        }

        let activeApp = activeWebContainerApp()
        let activeWeb = activeApp.webViews.firstMatch
        let screenSz = currentScreenSize()
        let webHeightRatio = screenSz.height > 0 ? (activeWeb.frame.height / screenSz.height) : 0
        let hasAddressBar = hasSafariAddressField(in: activeApp)
        let isFullscreen = !hasAddressBar && ((webHeightRatio >= 0.90) || (webapp.state == .runningForeground))

        XCTAssertFalse(
            hasAddressBar,
            "Bước 6: Ứng dụng mở từ biểu tượng vẫn còn thanh địa chỉ Safari"
        )
        XCTAssertTrue(
            isFullscreen,
            "Bước 6: App web không mở toàn màn hình (heightRatio=\(round2(webHeightRatio)), hasAddressBar=\(hasAddressBar), webappState=\(webapp.state.rawValue))"
        )
        XCTAssertTrue(
            isPlayLoginScreen(in: activeWeb),
            "Bước 6: Trang mở lên không phải màn đăng nhập của play.html"
        )

        if env["CB_THAT"] == "1" {
            writeViTriJSON(attach: true)
            return
        }

        // MARK: Bước 7 — Đăng nhập thử, mở máy đầu, bấm Home rồi mở lại không phải đăng nhập lại
        continueAfterFailure = true

        let loggedIn = performWebAppLogin(in: activeApp)
        pause(0.8)
        saveTree("7-danh-sach", extraApp: activeApp)
        saveShot("7-danh-sach")
        XCTAssertTrue(loggedIn, "Bước 7: Đăng nhập thử không vào được danh sách máy")

        let openedMachine = openFirstMachine(in: activeApp)
        pause(6.0)
        dismissSystemDialogsIfNeeded()
        saveTree("8-dieu-khien", extraApp: activeApp)
        saveShot("8-dieu-khien")
        XCTAssertTrue(openedMachine, "Bước 7: Không mở được máy đầu tiên từ danh sách")

        XCUIDevice.shared.press(.home)
        pause(2.0)

        if let reopenIcon = findCloudBlueIconOnSpringBoard(timeout: 20) {
            reopenIcon.tap()
        } else {
            XCTFail("Bước 7: Không tìm thấy biểu tượng CloudBlue trên màn hình chính để mở lại")
        }

        let reopened = waitUntil(timeout: 20, interval: 0.5) {
            self.dismissSystemDialogsIfNeeded()
            let cur = self.activeWebContainerApp()
            let w = cur.webViews.firstMatch
            return w.exists && (self.isMachineListVisible(in: w) || self.isPlayLoginScreen(in: w) || w.staticTexts.count > 0)
        }
        pause(2.0)
        dismissSystemDialogsIfNeeded()

        let reopenApp = activeWebContainerApp()
        let reopenWeb = reopenApp.webViews.firstMatch
        saveTree("9-mo-lai", extraApp: reopenApp)
        saveShot("9-mo-lai")

        XCTAssertTrue(reopened, "Bước 7: Không mở lại được app web CloudBlue sau khi bấm Home")
        XCTAssertFalse(
            isPlayLoginScreen(in: reopenWeb),
            "Bước 7: Mở lại biểu tượng CloudBlue bị bắt đăng nhập lại"
        )

        writeViTriJSON(attach: true)
    }

    // MARK: - Bước 0: Trang cài đặt & màn chào Safari

    private func openInstallURL(_ installURL: URL, urlString: String) {
        if #available(iOS 16.4, *) {
            XCUIDevice.shared.system.open(installURL)
        } else {
            openURLInAddressBar(urlString)
        }
    }

    private func isInstallPageVisible() -> Bool {
        let web = safari.webViews.firstMatch
        guard web.exists else { return false }

        let brandPred = NSPredicate(format: "label CONTAINS[c] %@", "CloudBlue")
        let hasBrand = web.staticTexts.matching(brandPred).firstMatch.exists
            || web.links.matching(brandPred).firstMatch.exists
        guard hasBrand else {
            return false
        }

        if web.otherElements["cai"].exists {
            return true
        }
        let stepPred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Bước", "Step", "Chia sẻ", "Share", "Thêm vào", "Add to Home", "4 bước", "4 steps"
        )
        return web.staticTexts.matching(stepPred).firstMatch.exists
    }

    private func openURLInAddressBar(_ urlString: String) {
        let addrIds = ["TabBarItemTitle", "Address", "URL"]
        for aid in addrIds {
            let btn = safari.buttons[aid]
            if btn.exists && btn.isHittable {
                btn.tap()
                break
            }
            let tf = safari.textFields[aid]
            if tf.exists && tf.isHittable {
                tf.tap()
                break
            }
        }
        let tf = safari.textFields.firstMatch
        if tf.waitForExistence(timeout: 5) {
            tf.tap()
            tf.typeText(urlString + "\n")
        }
    }

    /// Chỉ đóng bóng mẹo Safari (TipView) bằng dấu X nằm chắc chắn bên trong TipView.
    private func dismissSafariTipIfNeeded() {
        let tipView = safari.otherElements["TipView"]
        guard tipView.exists else { return }

        let xBtn = tipView.buttons["xmark.circle.fill"]
        if xBtn.exists && xBtn.isHittable {
            xBtn.tap()
            pause(0.4)
            return
        }
        let closePred = NSPredicate(format: "label ==[c] %@ OR label ==[c] %@", "Close", "Đóng")
        let closeBtn = tipView.buttons.matching(closePred).firstMatch
        if closeBtn.exists && closeBtn.isHittable {
            closeBtn.tap()
            pause(0.4)
        }
    }

    /// KHÔNG bao giờ bấm « Đóng / Close » ngoài bóng mẹo TipView để tránh bấm nhầm StopButton hoặc đóng tab.
    private func dismissSafariWelcomeIfNeeded() {
        dismissSafariTipIfNeeded()

        let labels = ["Continue", "Tiếp tục", "Not Now", "Để sau"]
        for app in [safari, springboard] {
            for lbl in labels {
                let btn = app.buttons[lbl]
                if btn.exists && btn.isHittable
                    && btn.identifier != "StopButton"
                    && !isInsideWebView(btn, in: app) {
                    btn.tap()
                    pause(0.4)
                    return
                }
            }
        }
    }

    // MARK: - Bước 1 & 2: Nút Chia sẻ trực tiếp hoặc nút •••

    private enum ShareEntry {
        case direct(XCUIElement)
        case more(XCUIElement)
    }

    private func waitForShareOrMore(timeout: TimeInterval) -> ShareEntry? {
        let end = Date().addingTimeInterval(timeout)
        let moreStart = Date().addingTimeInterval(1.2)

        while Date() < end {
            dismissSafariWelcomeIfNeeded()
            dismissSystemDialogsIfNeeded()

            if let direct = findDirectShareButton() {
                return .direct(direct)
            }
            if Date() >= moreStart, let more = findMoreButton() {
                return .more(more)
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.35))
        }
        if let direct = findDirectShareButton() {
            return .direct(direct)
        }
        if let more = findMoreButton() {
            return .more(more)
        }
        return nil
    }

    private func findDirectShareButton() -> XCUIElement? {
        let shareIds = ["ShareButton"]
        let shareLabels = ["Share", "Chia sẻ"]

        // Ưu tiên thanh công cụ / điều hướng gốc của Safari (iOS 18 / iPad)
        let containers: [XCUIElement] = [
            safari.toolbars["BottomBrowserToolbar"],
            safari.toolbars.firstMatch,
            safari.navigationBars.firstMatch
        ]
        for container in containers where container.exists {
            if let el = findButton(in: container, identifiers: shareIds, exactLabels: shareLabels, requireEnabled: true, webHost: safari) {
                return el
            }
        }
        return findButton(in: safari, identifiers: shareIds, exactLabels: [], requireEnabled: true, webHost: safari)
    }

    private func findMoreButton() -> XCUIElement? {
        // Trên iOS 26.5: nút ••• có identifier 'MoreMenuButton' (tiếng Việt có nhãn 'Thêm', KHÔNG dùng PageFormatMenuButton)
        let moreIds = [
            "MoreMenuButton",
            "MoreButton",
            "TabOverviewMoreButton"
        ]
        let moreLabels = ["More", "Khác"]

        let containers: [XCUIElement] = [
            safari.otherElements["CapsuleViewController"],
            safari.toolbars.firstMatch,
            safari.navigationBars.firstMatch
        ]
        for container in containers where container.exists {
            if let el = findButton(in: container, identifiers: moreIds, exactLabels: moreLabels, requireEnabled: true, webHost: safari) {
                return el
            }
        }
        return findButton(in: safari, identifiers: moreIds, exactLabels: [], requireEnabled: true, webHost: safari)
    }

    private func waitForMenuShare(timeout: TimeInterval) -> XCUIElement? {
        let shareIds = ["ShareButton", "Share"]
        let shareLabels = ["Share", "Chia sẻ"]
        var found: XCUIElement?
        _ = waitUntil(timeout: timeout, interval: 0.35) {
            self.dismissSystemDialogsIfNeeded()
            let moreMenu = self.safari.otherElements["TabBarMoreMenu"]
            if moreMenu.exists,
               let el = self.findButton(in: moreMenu, identifiers: shareIds, exactLabels: shareLabels, requireEnabled: true, webHost: self.safari) {
                found = el
                return true
            }
            for container in [self.safari.collectionViews.firstMatch, self.safari.popovers.firstMatch] where container.exists {
                if let el = self.findButton(in: container, identifiers: shareIds, exactLabels: shareLabels, requireEnabled: true, webHost: self.safari) {
                    found = el
                    return true
                }
            }
            return false
        }
        return found
    }

    private func findButton(
        in root: XCUIElement,
        identifiers: [String],
        exactLabels: [String],
        requireEnabled: Bool,
        webHost: XCUIApplication?
    ) -> XCUIElement? {
        for aid in identifiers where !aid.isEmpty {
            let pred = NSPredicate(format: "identifier == %@", aid)
            let els = root.buttons.matching(pred).allElementsBoundByIndex
            for el in els.prefix(8) {
                guard el.exists && el.isHittable else { continue }
                if requireEnabled && !el.isEnabled { continue }
                if let host = webHost, isInsideWebView(el, in: host) { continue }
                return el
            }
        }
        for lbl in exactLabels where !lbl.isEmpty {
            let pred = NSPredicate(format: "label ==[c] %@", lbl)
            let els = root.buttons.matching(pred).allElementsBoundByIndex
            for el in els.prefix(8) {
                guard el.exists && el.isHittable else { continue }
                if requireEnabled && !el.isEnabled { continue }
                if let host = webHost, isInsideWebView(el, in: host) { continue }
                return el
            }
        }
        return nil
    }

    // MARK: - Bước 3: Bảng chia sẻ -> Thêm vào MH chính (chỉ tìm trong tấm chia sẻ)

    private func shareSheetContainers() -> [XCUIElement] {
        var list: [XCUIElement] = []
        if sharingUI.state != .notRunning {
            let sCol = sharingUI.collectionViews["activityCollectionView"]
            if sCol.exists { list.append(sCol) }
            let sColAny = sharingUI.collectionViews.firstMatch
            if sColAny.exists { list.append(sColAny) }
            let sTbl = sharingUI.tables.firstMatch
            if sTbl.exists { list.append(sTbl) }
        }
        let sfCol = safari.collectionViews["activityCollectionView"]
        if sfCol.exists { list.append(sfCol) }
        let sfAct = safari.otherElements["ActivityListView"]
        if sfAct.exists { list.append(sfAct) }
        let sfContent = safari.otherElements["shareSheet.activity.contentView"]
        if sfContent.exists { list.append(sfContent) }

        let sbCol = springboard.collectionViews["activityCollectionView"]
        if sbCol.exists { list.append(sbCol) }
        let sbAct = springboard.otherElements["ActivityListView"]
        if sbAct.exists { list.append(sbAct) }
        return list
    }

    private func findCellInShareSheet(exactLabels: [String], containsLabels: [String]) -> XCUIElement? {
        let containers = shareSheetContainers()
        guard !containers.isEmpty else { return nil }

        // 1. Ưu tiên cell có identifier == "actionGroupCell" khớp chính xác nhãn
        for container in containers {
            for lbl in exactLabels {
                let pred = NSPredicate(format: "identifier == %@ AND label ==[c] %@", "actionGroupCell", lbl)
                if let hit = firstVisibleHittable(in: container.cells.matching(pred), limit: 12) {
                    return hit
                }
            }
        }
        // 2. Cell bất kỳ trong tấm chia sẻ khớp chính xác nhãn
        for container in containers {
            for lbl in exactLabels {
                let pred = NSPredicate(format: "label ==[c] %@", lbl)
                if let hit = firstVisibleHittable(in: container.cells.matching(pred), limit: 12) {
                    return hit
                }
            }
        }
        // 3. Cell trong tấm chia sẻ chứa nhãn (phòng trường hợp nhãn dài/xuống dòng)
        for container in containers {
            for lbl in containsLabels {
                let pred = NSPredicate(format: "label CONTAINS[c] %@", lbl)
                if let hit = firstVisibleHittable(in: container.cells.matching(pred), limit: 12) {
                    return hit
                }
            }
        }
        // 4. Nút nằm trực tiếp trong tấm chia sẻ (iOS 18 một số hành động hiển thị dạng Button trong ActivityListView)
        for container in containers {
            for lbl in exactLabels {
                let pred = NSPredicate(format: "label ==[c] %@", lbl)
                if let hit = firstVisibleHittable(in: container.buttons.matching(pred), limit: 12) {
                    return hit
                }
            }
        }
        return nil
    }

    private func firstVisibleHittable(in query: XCUIElementQuery, limit: Int) -> XCUIElement? {
        let els = query.allElementsBoundByIndex
        let count = min(els.count, limit)
        for i in 0..<count {
            let el = els[i]
            if el.exists && el.isHittable && isFrameVisibleOnScreen(el.frame) {
                return el
            }
        }
        return nil
    }

    private func findAddToHomeScreenInShareSheet(timeout: TimeInterval) -> XCUIElement? {
        let addHomeLabels = [
            "Add to Home Screen",
            "Thêm vào MH chính",
            "Thêm vào màn hình chính"
        ]
        let viewMoreLabels = ["View More", "Xem thêm"]

        let deadline = Date().addingTimeInterval(timeout)
        var tappedViewMore = false
        var swipes = 0

        // Chờ bảng chia sẻ xuất hiện
        pause(0.8)

        while Date() < deadline {
            dismissSystemDialogsIfNeeded()

            if let el = findCellInShareSheet(exactLabels: addHomeLabels, containsLabels: addHomeLabels) {
                return el
            }

            if !tappedViewMore,
               let vm = findCellInShareSheet(exactLabels: viewMoreLabels, containsLabels: viewMoreLabels) {
                recordStep("3-xemthem", shotName: "3-xemthem", element: vm)
                saveTree("3-xemthem")
                saveShot("3-xemthem")
                vm.tap()
                tappedViewMore = true
                pause(0.9)
                continue
            }

            if !shareSheetContainers().isEmpty && swipes < 10 {
                swipeUpInShareSheet()
                swipes += 1
                pause(0.55)
            } else {
                RunLoop.current.run(until: Date().addingTimeInterval(0.4))
            }
        }

        return findCellInShareSheet(exactLabels: addHomeLabels, containsLabels: addHomeLabels)
    }

    private func swipeUpInShareSheet() {
        for c in shareSheetContainers() where c.exists && c.frame.height > 140 && c.frame.width > 140 {
            let start = c.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.78))
            let end = c.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.28))
            start.press(forDuration: 0.05, thenDragTo: end)
            return
        }
    }

    // MARK: - Bước 4: Hộp xác nhận Thêm vào MH chính

    private func waitForAddConfirmButton(timeout: TimeInterval) -> XCUIElement? {
        let labels = ["Add", "Thêm"]
        let screenSz = currentScreenSize()
        var found: XCUIElement?

        _ = waitUntil(timeout: timeout, interval: 0.35) {
            self.dismissSystemDialogsIfNeeded()
            // Ưu tiên nút ở góc trên phải trong thanh điều hướng của hộp Thêm vào MH chính
            // (tránh nhầm MoreMenuButton ở thanh dưới Safari vì trên iOS 26 tiếng Việt cũng có nhãn 'Thêm')
            for host in self.searchAppsShareSheet() {
                for lbl in labels {
                    let navBtn = host.navigationBars.buttons[lbl]
                    if navBtn.exists && navBtn.isHittable {
                        found = navBtn
                        return true
                    }
                }
                let pred = NSPredicate(format: "label ==[c] %@ OR label ==[c] %@", "Add", "Thêm")
                let btns = host.buttons.matching(pred).allElementsBoundByIndex
                if let topRight = btns.first(where: {
                    $0.exists && $0.isHittable
                        && $0.identifier != "MoreMenuButton"
                        && !self.isInsideWebView($0, in: host)
                        && $0.frame.midX > screenSz.width * 0.45
                        && $0.frame.midY < screenSz.height * 0.45
                }) {
                    found = topRight
                    return true
                }
            }
            return false
        }
        return found
    }

    private func readAddToHomeTitle() -> String {
        // Đọc trên 1 ảnh chụp cây giao diện: hỏi từng ô theo số thứ tự thì ô thứ hai lúc có lúc không (máy Mac của GitHub chậm).
        for _ in 0..<5 {
            for host in searchAppsShareSheet() {
                if let snap = try? host.snapshot(), let ten = firstNameField(in: snap) { return ten }
            }
            pause(0.6)
        }
        return ""
    }

    private func firstNameField(in node: XCUIElementSnapshot) -> String? {
        if node.elementType == .webView { return nil }
        if node.elementType == .textField {
            // ô địa chỉ của Safari (nằm phía sau hộp) cũng là TextField → bỏ qua
            let laDiaChi = node.identifier.hasPrefix("TabBarItem") || node.label == "Address" || node.label == "Địa chỉ"
            if !laDiaChi, let val = node.value as? String {
                let trimmed = val.trimmingCharacters(in: .whitespacesAndNewlines)
                if !trimmed.isEmpty { return trimmed }
            }
        }
        for con in node.children {
            if let ten = firstNameField(in: con) { return ten }
        }
        return nil
    }

    private func readWebAppSwitchInfo() -> (exists: Bool, isOn: Bool) {
        let pred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Open as Web App",
            "Mở dưới dạng ứng dụng web",
            "ứng dụng web",
            "Web App"
        )
        for host in searchAppsShareSheet() {
            let matchingSwitch = host.switches.matching(pred).firstMatch
            if matchingSwitch.exists {
                return (true, isSwitchOn(matchingSwitch))
            }
            if host.staticTexts.matching(pred).firstMatch.exists {
                let firstSw = host.switches.firstMatch
                if firstSw.exists {
                    return (true, isSwitchOn(firstSw))
                }
            }
        }
        return (false, false)
    }

    private func isSwitchOn(_ sw: XCUIElement) -> Bool {
        if let str = sw.value as? String {
            let low = str.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            return low == "1" || low == "on" || low == "true" || low == "bật"
        }
        if let num = sw.value as? NSNumber {
            return num.intValue != 0
        }
        return false
    }

    // MARK: - Bước 5: Tìm biểu tượng CloudBlue trên SpringBoard

    private func findCloudBlueIconOnSpringBoard(timeout: TimeInterval) -> XCUIElement? {
        let deadline = Date().addingTimeInterval(timeout)

        func currentIcon() -> XCUIElement? {
            let exact = springboard.icons["CloudBlue"]
            if exact.exists && exact.isHittable {
                return exact
            }
            let pred = NSPredicate(format: "label ==[c] %@", "CloudBlue")
            let byPred = springboard.icons.matching(pred).firstMatch
            if byPred.exists && byPred.isHittable {
                return byPred
            }
            return nil
        }

        // Chờ tối đa 4 giây trên trang hiện tại trước khi vuốt trái
        let initialEnd = min(deadline, Date().addingTimeInterval(4.0))
        while Date() < initialEnd {
            dismissSystemDialogsIfNeeded()
            if let icon = currentIcon() {
                return icon
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.4))
        }

        for _ in 0..<4 {
            if Date() >= deadline { break }
            springboard.swipeLeft()
            pause(0.8)
            dismissSystemDialogsIfNeeded()
            if let icon = currentIcon() {
                return icon
            }
        }

        while Date() < deadline {
            dismissSystemDialogsIfNeeded()
            if let icon = currentIcon() {
                return icon
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.4))
        }
        return nil
    }

    // MARK: - Bước 6 & 7: Kiểm tra app web, đăng nhập, mở máy đầu

    private func activeWebContainerApp() -> XCUIApplication {
        if webapp.state == .runningForeground || webapp.webViews.firstMatch.exists {
            return webapp
        }
        return safari
    }

    private func isWebAppLoginVisible() -> Bool {
        let app = activeWebContainerApp()
        let web = app.webViews.firstMatch
        guard web.exists else { return false }
        return isPlayLoginScreen(in: web)
    }

    private func isPlayLoginScreen(in web: XCUIElement) -> Bool {
        guard web.exists else { return false }
        if web.textFields.firstMatch.exists && web.secureTextFields.firstMatch.exists {
            return true
        }
        let loginPred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Đăng nhập", "Log in", "Sign in"
        )
        return web.buttons.matching(loginPred).firstMatch.exists
            || web.staticTexts.matching(loginPred).firstMatch.exists
    }

    private func isMachineListVisible(in web: XCUIElement) -> Bool {
        guard web.exists else { return false }
        if web.secureTextFields.firstMatch.exists {
            return false
        }
        let listPred = NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "Máy của tôi", "My phones", "Mở máy", "Open", "Máy chơi game", "Tài khoản"
        )
        return web.buttons.matching(listPred).firstMatch.exists
            || web.staticTexts.matching(listPred).firstMatch.exists
    }

    private func hasSafariAddressField(in app: XCUIApplication) -> Bool {
        let addrPred = NSPredicate(
            format: "identifier == %@ OR label CONTAINS[c] %@ OR label CONTAINS[c] %@",
            "TabBarItemTitle", "Address", "Địa chỉ"
        )
        return app.textFields.matching(addrPred).firstMatch.exists
    }

    private func performWebAppLogin(in app: XCUIApplication) -> Bool {
        let web = app.webViews.firstMatch
        guard web.waitForExistence(timeout: 15) else { return false }

        let emailField = web.textFields.firstMatch
        guard emailField.waitForExistence(timeout: 15) else { return false }
        clearAndType(emailField, text: testEmail)

        let pwField = web.secureTextFields.firstMatch
        guard pwField.waitForExistence(timeout: 10) else { return false }
        pwField.tap()
        pwField.typeText(testPassword)

        let submitPred = NSPredicate(
            format: "label ==[c] %@ OR label ==[c] %@ OR label ==[c] %@",
            "Đăng nhập", "Sign in", "Log in"
        )
        let submitBtn = web.buttons.matching(submitPred).firstMatch
        if submitBtn.exists && submitBtn.isHittable {
            submitBtn.tap()
        } else {
            pwField.typeText("\n")
        }

        let ok = waitUntil(timeout: 40, interval: 0.5) {
            self.dismissSystemDialogsIfNeeded()
            return self.isMachineListVisible(in: web)
        }
        dismissSystemDialogsIfNeeded()
        return ok
    }

    private func openFirstMachine(in app: XCUIApplication) -> Bool {
        let web = app.webViews.firstMatch
        guard web.waitForExistence(timeout: 10) else { return false }

        let minePred = NSPredicate(format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", "Máy của tôi", "My phones")
        let mineBtn = web.buttons.matching(minePred).firstMatch
        if mineBtn.waitForExistence(timeout: 4) && mineBtn.isHittable {
            mineBtn.tap()
            pause(0.6)
        }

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

        return waitUntil(timeout: 20, interval: 0.5) {
            self.dismissSystemDialogsIfNeeded()
            if let btn = self.firstHittable(in: web.buttons.matching(listBtnPred), limit: 6) {
                btn.tap()
                return true
            }
            if let hit = self.firstHittable(in: web.staticTexts.matching(gridHitPred), limit: 6) {
                hit.tap()
                return true
            }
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
                    return true
                }
            }
            return false
        }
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

    // MARK: - Tự đóng hộp thoại hệ thống (thông báo, lưu mật khẩu)

    private func dismissSystemDialogsIfNeeded() {
        let candidates = [
            "Not Now",
            "Để sau",
            "Không phải lúc này",
            "Never for This Website",
            "Không bao giờ",
            "Don’t Allow",
            "Don't Allow",
            "Không cho phép"
        ]
        var hosts: [XCUIApplication] = [springboard, safari]
        if webapp.state != .notRunning {
            hosts.append(webapp)
        }
        for host in hosts {
            let alert = host.alerts.firstMatch
            if alert.exists {
                for title in candidates {
                    let btn = alert.buttons[title]
                    if btn.exists && btn.isHittable {
                        btn.tap()
                        pause(0.3)
                        return
                    }
                }
            }
            for title in candidates {
                let btn = host.buttons[title]
                if btn.exists && btn.isHittable && !isInsideWebView(btn, in: host) {
                    btn.tap()
                    pause(0.3)
                    return
                }
            }
        }
    }

    // MARK: - Dò phần tử nhiều lớp (identifier -> nhãn Việt/Anh; buttons -> cells -> staticTexts -> otherElements)

    private func searchAppsDefault() -> [XCUIApplication] {
        var list = [safari, springboard]
        if sharingUI.state != .notRunning {
            list.append(sharingUI)
        }
        return list
    }

    private func searchAppsShareSheet() -> [XCUIApplication] {
        var list = [safari]
        if sharingUI.state != .notRunning {
            list.append(sharingUI)
        }
        list.append(springboard)
        return list
    }

    private func findAcrossApps(
        apps: [XCUIApplication],
        identifiers: [String],
        exactLabels: [String],
        containsLabels: [String],
        requireHittable: Bool,
        excludeWebViews: Bool
    ) -> XCUIElement? {
        for host in apps {
            if let el = findElement(
                in: host,
                identifiers: identifiers,
                exactLabels: exactLabels,
                containsLabels: containsLabels,
                requireHittable: requireHittable,
                webHost: excludeWebViews ? host : nil
            ) {
                return el
            }
        }
        return nil
    }

    private func findElement(
        in root: XCUIElement,
        identifiers: [String],
        exactLabels: [String],
        containsLabels: [String],
        requireHittable: Bool,
        webHost: XCUIApplication? = nil
    ) -> XCUIElement? {
        let queries: [XCUIElementQuery] = [
            root.buttons,
            root.cells,
            root.staticTexts,
            root.otherElements
        ]

        // 1. Tìm theo identifier trước
        for aid in identifiers where !aid.isEmpty {
            let pred = NSPredicate(format: "identifier == %@", aid)
            for q in queries {
                if let hit = firstMatching(in: q.matching(pred), requireHittable: requireHittable, webHost: webHost) {
                    return hit
                }
            }
        }

        // 2. Tìm theo nhãn khớp chính xác (không phân biệt hoa/thường)
        for lbl in exactLabels where !lbl.isEmpty {
            let pred = NSPredicate(format: "label ==[c] %@", lbl)
            for q in queries {
                if let hit = firstMatching(in: q.matching(pred), requireHittable: requireHittable, webHost: webHost) {
                    return hit
                }
            }
        }

        // 3. Tìm theo nhãn chứa chuỗi
        for lbl in containsLabels where !lbl.isEmpty {
            let pred = NSPredicate(format: "label CONTAINS[c] %@", lbl)
            for q in queries {
                if let hit = firstMatching(in: q.matching(pred), requireHittable: requireHittable, webHost: webHost) {
                    return hit
                }
            }
        }

        return nil
    }

    private func firstMatching(
        in query: XCUIElementQuery,
        requireHittable: Bool,
        webHost: XCUIApplication?
    ) -> XCUIElement? {
        let els = query.allElementsBoundByIndex
        let limit = min(els.count, 8)
        for i in 0..<limit {
            let el = els[i]
            guard el.exists else { continue }
            if requireHittable && !el.isHittable { continue }
            if let host = webHost, isInsideWebView(el, in: host) { continue }
            return el
        }
        return nil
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

    private func isInsideWebView(_ el: XCUIElement, in host: XCUIApplication) -> Bool {
        let web = host.webViews.firstMatch
        guard web.exists else { return false }
        let wf = web.frame
        let ef = el.frame
        guard !wf.isEmpty && !ef.isEmpty else { return false }
        // Nếu phần tử thuộc webView (không nằm trong thanh công cụ/điều hướng trên hoặc dưới)
        if !wf.contains(CGPoint(x: ef.midX, y: ef.midY)) {
            return false
        }
        let tb = host.toolbars.firstMatch
        if tb.exists && tb.frame.contains(CGPoint(x: ef.midX, y: ef.midY)) {
            return false
        }
        let nb = host.navigationBars.firstMatch
        if nb.exists && nb.frame.contains(CGPoint(x: ef.midX, y: ef.midY)) {
            return false
        }
        // Chỉ coi là nằm trong webView nếu phần tử trùng khớp vị trí trong cây webViews
        if !el.label.isEmpty {
            let pred = NSPredicate(format: "label == %@", el.label)
            if el.elementType == .staticText {
                let webText = web.staticTexts.matching(pred).firstMatch
                if webText.exists && abs(webText.frame.midX - ef.midX) < 4 && abs(webText.frame.midY - ef.midY) < 4 {
                    return true
                }
            }
            if el.elementType == .button {
                let webBtn = web.buttons.matching(pred).firstMatch
                if webBtn.exists && abs(webBtn.frame.midX - ef.midX) < 4 && abs(webBtn.frame.midY - ef.midY) < 4 {
                    return true
                }
            }
        }
        return false
    }

    private func isFrameVisibleOnScreen(_ frame: CGRect) -> Bool {
        let sz = currentScreenSize()
        guard !frame.isEmpty, sz.width > 0, sz.height > 0 else { return false }
        return frame.midX > 0 && frame.midX < sz.width && frame.midY > 0 && frame.midY < sz.height
    }

    // MARK: - Ghi ảnh, cây phần tử và vi-tri.json

    private func currentScreenSize() -> CGSize {
        let sbFrame = springboard.frame
        if sbFrame.width > 100 && sbFrame.height > 100 {
            cachedScreenSize = sbFrame.size
            return sbFrame.size
        }
        let sfFrame = safari.frame
        if sfFrame.width > 100 && sfFrame.height > 100 {
            cachedScreenSize = sfFrame.size
            return sfFrame.size
        }
        if cachedScreenSize.width > 100 && cachedScreenSize.height > 100 {
            return cachedScreenSize
        }
        return UIScreen.main.bounds.size
    }

    private func recordStep(_ stepKey: String, shotName: String, element: XCUIElement, extra: [String: Any] = [:]) {
        let f = element.frame
        let sz = currentScreenSize()
        let sw = sz.width > 0 ? sz.width : 1
        let sh = sz.height > 0 ? sz.height : 1
        let labelText = element.label.isEmpty ? element.identifier : element.label
        var entry: [String: Any] = [
            "buoc": stepKey,
            "anh": "\(shotName).png",
            "x": round2((f.origin.x / sw) * 100.0),
            "y": round2((f.origin.y / sh) * 100.0),
            "w": round2((f.size.width / sw) * 100.0),
            "h": round2((f.size.height / sh) * 100.0),
            "khung": [round1(f.origin.x), round1(f.origin.y), round1(f.size.width), round1(f.size.height)],
            "nhan": labelText,
            "loai": elementTypeName(element.elementType)
        ]
        for (k, v) in extra {
            entry[k] = v
        }
        recordedSteps[stepKey] = entry
    }

    private func writeViTriJSON(attach: Bool) {
        let sz = currentScreenSize()
        let root: [String: Any] = [
            "may": deviceName,
            "ios": UIDevice.current.systemVersion,
            "nn": langCode,
            "man": [round1(sz.width), round1(sz.height)],
            "buoc": recordedSteps
        ]

        guard let data = try? JSONSerialization.data(withJSONObject: root, options: [.prettyPrinted, .sortedKeys]) else {
            return
        }

        if let dir = outputDir {
            let out = dir.appendingPathComponent("vi-tri.json")
            if !recordedSteps.isEmpty || !FileManager.default.fileExists(atPath: out.path) {
                try? data.write(to: out, options: .atomic)
            }
        }
        if attach {
            let att = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
            att.name = "vi-tri.json"
            att.lifetime = .keepAlways
            add(att)
            wroteReport = true
        }
    }

    private func saveTree(_ stepName: String, extraApp: XCUIApplication? = nil) {
        var sections: [String] = []
        sections.append("=== SAFARI (state=\(safari.state.rawValue)) ===\n\(safari.debugDescription)")
        sections.append("=== SPRINGBOARD (state=\(springboard.state.rawValue)) ===\n\(springboard.debugDescription)")
        if sharingUI.state != .notRunning {
            sections.append("=== SHARING_UI (state=\(sharingUI.state.rawValue)) ===\n\(sharingUI.debugDescription)")
        }
        if let extra = extraApp, extra !== safari, extra !== springboard, extra !== sharingUI {
            sections.append("=== WEBAPP (state=\(extra.state.rawValue)) ===\n\(extra.debugDescription)")
        }

        let joined = sections.joined(separator: "\n\n")
        var data = Data(joined.utf8)
        if data.count > maxTreeBytes {
            let suffix = Data("\n...[cat 400KB]\n".utf8)
            let keep = max(0, maxTreeBytes - suffix.count)
            var trimmed = Data(data.prefix(keep))
            trimmed.append(suffix)
            data = trimmed
        }

        if let dir = outputDir {
            let out = dir.appendingPathComponent("cay-\(stepName).txt")
            try? data.write(to: out, options: .atomic)
        }
    }

    private func saveShot(_ name: String) {
        let shot = XCUIScreen.main.screenshot()
        let att = XCTAttachment(screenshot: shot)
        att.name = name
        att.lifetime = .keepAlways
        add(att)

        if let dir = outputDir {
            let fileURL = dir.appendingPathComponent("\(name).png")
            try? shot.pngRepresentation.write(to: fileURL, options: .atomic)
        }
    }

    private func elementTypeName(_ type: XCUIElement.ElementType) -> String {
        switch type {
        case .button: return "button"
        case .cell: return "cell"
        case .staticText: return "staticText"
        case .other: return "other"
        case .icon: return "icon"
        case .menuItem: return "menuItem"
        case .link: return "link"
        case .textField: return "textField"
        case .secureTextField: return "secureTextField"
        case .switch: return "switch"
        case .image: return "image"
        default: return "type_\(type.rawValue)"
        }
    }

    private func round1(_ value: CGFloat) -> Double {
        (Double(value) * 10.0).rounded() / 10.0
    }

    private func round2(_ value: CGFloat) -> Double {
        (Double(value) * 100.0).rounded() / 100.0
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

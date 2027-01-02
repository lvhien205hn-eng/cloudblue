// 02/01 · #166 — Màn hình chính chứa WKWebView, màn phủ và điều khiển trạng thái hệ thống

import UIKit
import WebKit
import Network
import AVFoundation

final class WebController: UIViewController {
    private static let lightBackground = UIColor(red: 230 / 255, green: 243 / 255, blue: 255 / 255, alpha: 1)
    private static let darkBackground = UIColor(red: 7 / 255, green: 18 / 255, blue: 38 / 255, alpha: 1)

    private(set) var state = PageState()
    private(set) var forceLandscape = false
    private(set) var webView: WKWebView!
    private let statusBarBackdrop = UIVisualEffectView(effect: UIBlurEffect(style: .systemChromeMaterial))
    let coverView = CoverView(frame: .zero)

    private var bridge: Bridge!
    private var isSceneActive = true
    private var helloReceived = false
    private var coverVisible = false
    private var lastLandscapeCCW = false
    private var pendingOpen: (id: String, kind: String)?
    private var openingTargetID: String?

    private var loadTimeoutTimer: Timer?
    private var finishFallbackTimer: Timer?
    private var openFallbackTimer: Timer?
    private var offlineRetryWorkItem: DispatchWorkItem?
    private var keyboardVisible = false
    private var settleWorkItems: [DispatchWorkItem] = []
    private var viewSettleWorkItem: DispatchWorkItem?
    private var crashTimestamps: [Date] = []
    private var homeTimestamps: [Date] = []

    private let pathMonitor = NWPathMonitor()
    private let pathQueue = DispatchQueue(label: "vn.cloudblue.network")

    // Hàng đợi hộp thoại JS và bảng theo dõi tệp đang tải (dùng chung với WebNav.swift)
    struct PendingDialog {
        let show: (@escaping () -> Void) -> Void
        let cancel: () -> Void
    }
    var pendingDialogs: [PendingDialog] = []
    var isShowingDialog = false
    var activeDownloads: [ObjectIdentifier: (fileURL: URL, dirURL: URL)] = [:]

    #if DEBUG
    private var debugStateLabel: UILabel?
    private var debugStateTimer: Timer?
    #endif

    // MARK: - Vòng đời màn hình

    override func viewDidLoad() {
        super.viewDidLoad()

        let initialDark = traitCollection.userInterfaceStyle == .dark
        let initialLang = (Locale.preferredLanguages.first?.lowercased().hasPrefix("en") == true) ? "en" : "vi"
        state.dark = initialDark
        state.lang = initialLang

        setupWebView()
        setupStatusBarBackdrop()
        setupCoverView()
        setupKeyboardObservers()
        applyBackground(dark: initialDark)

        #if DEBUG
        if CB.testMode {
            setupDebugStateLabel()
        }
        #endif

        showCover(.splash)
        startNetworkMonitor()
        reload()
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
        pathMonitor.cancel()
        loadTimeoutTimer?.invalidate()
        finishFallbackTimer?.invalidate()
        openFallbackTimer?.invalidate()
        offlineRetryWorkItem?.cancel()
        settleWorkItems.forEach { $0.cancel() }
        viewSettleWorkItem?.cancel()
        #if DEBUG
        debugStateTimer?.invalidate()
        #endif
        for dialog in pendingDialogs {
            dialog.cancel()
        }
        pendingDialogs.removeAll()
    }

    // MARK: - Thanh trạng thái, vuốt mép và xoay màn

    override var prefersStatusBarHidden: Bool {
        state.playing
    }

    override var preferredStatusBarStyle: UIStatusBarStyle {
        state.dark ? .lightContent : .darkContent
    }

    override var prefersHomeIndicatorAutoHidden: Bool {
        // Phải trả false để iOS nhường cú vuốt mép đầu tiên cho máy đang điều khiển
        false
    }

    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge {
        state.playing ? .all : []
    }

    override var supportedInterfaceOrientations: UIInterfaceOrientationMask {
        if UIDevice.current.userInterfaceIdiom == .pad {
            return .all
        }
        return forceLandscape ? .landscape : .allButUpsideDown
    }

    // MARK: - Giao diện công khai

    func openMachine(id: String, kind: String) {
        guard CB.validID(id), CB.validOpenKind(kind) else { return }

        if state.playing,
           state.id.caseInsensitiveCompare(id) == .orderedSame,
           state.kind == kind {
            return
        }

        guard helloReceived, webView != nil else {
            pendingOpen = (id, kind)
            return
        }

        pendingOpen = nil
        openingTargetID = id
        openFallbackTimer?.invalidate()

        let js = "window.CBN && CBN.open && CBN.open('\(id)','\(kind)')"
        webView.evaluateJavaScript(js, completionHandler: nil)

        // Nếu sau 6 giây trang chưa chuyển sang màn điều khiển thì mở thẳng bằng URL
        openFallbackTimer = Timer.scheduledTimer(withTimeInterval: 6.0, repeats: false) { [weak self] _ in
            guard let self else { return }
            let reached = self.state.playing && self.state.id.caseInsensitiveCompare(id) == .orderedSame
            if !reached {
                self.load(url: CB.machineURL(id: id, kind: kind))
            }
        }
    }

    func apply(_ s: PageState) {
        let old = state
        state = s

        if old.playing != s.playing {
            setNeedsStatusBarAppearanceUpdate()
            setNeedsUpdateOfScreenEdgesDeferringSystemGestures()
            setNeedsUpdateOfHomeIndicatorAutoHidden()
        }
        updateStatusBarBackdrop()

        updateOrientation(for: s)

        webView?.scrollView.isScrollEnabled = !s.playing
        updateIdleTimer()

        overrideUserInterfaceStyle = s.dark ? .dark : .light
        applyBackground(dark: s.dark)
        if old.dark != s.dark {
            setNeedsStatusBarAppearanceUpdate()
        }

        if s.playing {
            if let target = openingTargetID, s.id.caseInsensitiveCompare(target) == .orderedSame {
                openFallbackTimer?.invalidate()
                openFallbackTimer = nil
                openingTargetID = nil
            } else if openingTargetID != nil && s.view == "play" {
                openFallbackTimer?.invalidate()
                openFallbackTimer = nil
                openingTargetID = nil
            }
        }

        if s.view == "play", CB.validID(s.id), !s.name.isEmpty {
            Recents.add(id: s.id, name: s.name, kind: s.kind)
        } else if s.view == "login" {
            Recents.clear()
            Reminders.shared.clear()
        }

        if old.lang != s.lang {
            Recents.refresh(lang: s.lang)
        }

        // 02/01 · #166 — Đổi màn khi bàn phím không mở thì kéo lại khung cuộn nếu bị lệch
        if s.view != old.view, !keyboardVisible {
            viewSettleWorkItem?.cancel()
            let work = DispatchWorkItem { [weak self] in
                guard let self, !self.keyboardVisible else { return }
                self.settleScroll(force: false)
            }
            viewSettleWorkItem = work
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35, execute: work)
        }
    }

    func reload() {
        let target: URL
        if state.playing, CB.validID(state.id) {
            target = CB.machineURL(id: state.id, kind: state.kind)
        } else {
            target = CB.startURL
        }
        load(url: target)
    }

    /// Quay về trang gốc của app (không mở lại máy cũ); chống vòng lặp quá 3 lần trong 10 giây.
    func goHome() {
        let now = Date()
        homeTimestamps = homeTimestamps.filter { now.timeIntervalSince($0) < 10 }
        homeTimestamps.append(now)

        var cleared = state
        cleared.view = ""
        cleared.id = ""
        cleared.name = ""
        cleared.kind = ""
        cleared.land = false
        cleared.ccw = false
        apply(cleared)
        updateStatusBarBackdrop()

        if homeTimestamps.count > 3 {
            cancelLoadTimers()
            openFallbackTimer?.invalidate()
            openFallbackTimer = nil
            webView?.stopLoading()
            showCover(.busy)
            return
        }

        load(url: CB.startURL)
    }

    private func updateOrientation(for s: PageState) {
        let isPhone = UIDevice.current.userInterfaceIdiom != .pad
        let want = isPhone && s.playing && s.land
        let wantChanged = (want != forceLandscape)
        let ccwChangedWhileLandscape = want && forceLandscape && (s.ccw != lastLandscapeCCW)
        guard wantChanged || ccwChangedWhileLandscape else { return }

        forceLandscape = want
        if want {
            lastLandscapeCCW = s.ccw
        }

        if #available(iOS 16.0, *) {
            setNeedsUpdateOfSupportedInterfaceOrientations()
            let mask: UIInterfaceOrientationMask = want ? (s.ccw ? .landscapeLeft : .landscapeRight) : .portrait
            if let scene = view.window?.windowScene {
                let prefs = UIWindowScene.GeometryPreferences.iOS(interfaceOrientations: mask)
                scene.requestGeometryUpdate(prefs) { _ in }
            }
        } else {
            let target: UIInterfaceOrientation = want ? (s.ccw ? .landscapeLeft : .landscapeRight) : .portrait
            UIDevice.current.setValue(NSNumber(value: target.rawValue), forKey: "orientation")
            UIViewController.attemptRotationToDeviceOrientation()
        }
    }

    func sceneActive(_ active: Bool) {
        isSceneActive = active
        updateIdleTimer()
    }

    // MARK: - Đồng bộ với Bridge và WebNav

    func didReceiveHello(webVersion: String) {
        _ = webVersion
        helloReceived = true
        cancelLoadTimers()
        hideCover(animated: true)

        if let pending = pendingOpen {
            pendingOpen = nil
            openMachine(id: pending.id, kind: pending.kind)
        }
    }

    func handleNavigationFinished() {
        loadTimeoutTimer?.invalidate()
        loadTimeoutTimer = nil

        if !helloReceived, coverVisible, coverView.mode == .splash {
            finishFallbackTimer?.invalidate()
            finishFallbackTimer = Timer.scheduledTimer(withTimeInterval: 1.2, repeats: false) { [weak self] _ in
                guard let self else { return }
                if self.coverVisible && self.coverView.mode == .splash {
                    self.hideCover(animated: true)
                }
            }
        }
    }

    func handleWebProcessTerminated() {
        let now = Date()
        crashTimestamps = crashTimestamps.filter { now.timeIntervalSince($0) < 60 }
        crashTimestamps.append(now)

        if crashTimestamps.count <= 3 {
            showCover(.splash)
            reload()
        } else {
            cancelLoadTimers()
            showCover(.crashed)
        }
    }

    func showCover(_ mode: CoverView.Mode) {
        coverVisible = true
        coverView.show(mode, lang: state.lang, dark: state.dark)
    }

    func hideCover(animated: Bool) {
        coverVisible = false
        coverView.hide(animated: animated)
    }

    func cancelLoadTimers() {
        loadTimeoutTimer?.invalidate()
        loadTimeoutTimer = nil
        finishFallbackTimer?.invalidate()
        finishFallbackTimer = nil
        offlineRetryWorkItem?.cancel()
        offlineRetryWorkItem = nil
    }

    func presentShare(items: [Any], cleanupURL: URL?) {
        guard !items.isEmpty else {
            if let cleanupURL { try? FileManager.default.removeItem(at: cleanupURL) }
            return
        }

        let presentBlock = { [weak self] in
            guard let self, self.view.window != nil else {
                if let cleanupURL { try? FileManager.default.removeItem(at: cleanupURL) }
                return
            }

            let activity = UIActivityViewController(activityItems: items, applicationActivities: nil)
            activity.completionWithItemsHandler = { _, _, _, _ in
                if let cleanupURL {
                    try? FileManager.default.removeItem(at: cleanupURL)
                }
            }

            if let popover = activity.popoverPresentationController {
                popover.sourceView = self.view
                popover.sourceRect = CGRect(
                    x: self.view.bounds.midX,
                    y: self.view.bounds.midY,
                    width: 1,
                    height: 1
                )
                popover.permittedArrowDirections = []
            }

            var presenter: UIViewController = self
            while let next = presenter.presentedViewController, !next.isBeingDismissed {
                presenter = next
            }
            presenter.present(activity, animated: true)
        }

        if Thread.isMainThread {
            presentBlock()
        } else {
            DispatchQueue.main.async(execute: presentBlock)
        }
    }

    func enqueueDialog(_ dialog: PendingDialog) {
        if isShowingDialog {
            pendingDialogs.append(dialog)
        } else {
            isShowingDialog = true
            dialog.show { [weak self] in
                self?.finishCurrentDialog()
            }
        }
    }

    private func finishCurrentDialog() {
        isShowingDialog = false
        guard !pendingDialogs.isEmpty else { return }
        let next = pendingDialogs.removeFirst()
        isShowingDialog = true
        next.show { [weak self] in
            self?.finishCurrentDialog()
        }
    }

    // MARK: - Thiết lập nội bộ

    private func setupWebView() {
        if let old = webView {
            old.scrollView.delegate = nil
            old.navigationDelegate = nil
            old.uiDelegate = nil
            old.configuration.userContentController.removeScriptMessageHandler(forName: "cb", contentWorld: .page)
            old.removeFromSuperview()
        }

        bridge = Bridge(controller: self)

        let cfg = WKWebViewConfiguration()
        cfg.websiteDataStore = .default()
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.allowsAirPlayForMediaPlayback = false
        cfg.allowsPictureInPictureMediaPlayback = false
        cfg.defaultWebpagePreferences.preferredContentMode = .mobile
        cfg.applicationNameForUserAgent = Self.userAgentSuffix()

        let ucc = WKUserContentController()
        ucc.addScriptMessageHandler(WeakScriptMessageHandler(bridge), contentWorld: .page, name: "cb")

        let bootJS = """
        window.__CBIOS = 1;
        (function(){
          var s = document.createElement('style');
          s.textContent = 'html{-webkit-touch-callout:none}';
          var r = document.head || document.documentElement;
          if (r) { r.appendChild(s); }
          else { document.addEventListener('DOMContentLoaded', function(){ (document.head || document.documentElement).appendChild(s); }, { once: true }); }
        })();
        """
        let script = WKUserScript(source: bootJS, injectionTime: .atDocumentStart, forMainFrameOnly: true)
        ucc.addUserScript(script)
        cfg.userContentController = ucc

        let wv = WKWebView(frame: .zero, configuration: cfg)
        wv.translatesAutoresizingMaskIntoConstraints = false
        wv.accessibilityIdentifier = "cb.web"
        wv.allowsBackForwardNavigationGestures = false
        wv.allowsLinkPreview = false
        wv.isOpaque = false
        wv.scrollView.contentInsetAdjustmentBehavior = .never
        wv.scrollView.showsHorizontalScrollIndicator = false
        wv.scrollView.bounces = false
        wv.scrollView.alwaysBounceHorizontal = false
        wv.scrollView.alwaysBounceVertical = false
        wv.scrollView.delegate = self
        wv.navigationDelegate = self
        wv.uiDelegate = self

        #if DEBUG
        if #available(iOS 16.4, *) {
            wv.isInspectable = true
        }
        #endif

        KeyboardPatch.install(on: wv)

        // Giữ webView luôn nằm dưới nền thanh trạng thái, màn phủ và nhãn kiểm thử
        if statusBarBackdrop.superview === view {
            view.insertSubview(wv, belowSubview: statusBarBackdrop)
        } else if coverView.superview === view {
            view.insertSubview(wv, belowSubview: coverView)
        } else {
            view.insertSubview(wv, at: 0)
        }
        NSLayoutConstraint.activate([
            wv.topAnchor.constraint(equalTo: view.topAnchor),
            wv.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            wv.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            wv.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])

        self.webView = wv
    }

    private func setupStatusBarBackdrop() {
        // Nền mờ dưới thanh trạng thái để chữ trang không chui dưới đồng hồ khi mở bàn phím
        statusBarBackdrop.translatesAutoresizingMaskIntoConstraints = false
        statusBarBackdrop.isUserInteractionEnabled = false
        statusBarBackdrop.accessibilityElementsHidden = true
        updateStatusBarBackdrop()

        if let wv = webView, wv.superview === view {
            view.insertSubview(statusBarBackdrop, aboveSubview: wv)
        } else if coverView.superview === view {
            view.insertSubview(statusBarBackdrop, belowSubview: coverView)
        } else {
            view.addSubview(statusBarBackdrop)
        }

        NSLayoutConstraint.activate([
            statusBarBackdrop.topAnchor.constraint(equalTo: view.topAnchor),
            statusBarBackdrop.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            statusBarBackdrop.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            statusBarBackdrop.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor)
        ])
    }

    private func updateStatusBarBackdrop() {
        statusBarBackdrop.isHidden = state.playing
    }

    private func setupCoverView() {
        coverView.translatesAutoresizingMaskIntoConstraints = false
        coverView.accessibilityIdentifier = "cb.cover"
        coverView.onRetry = { [weak self] in
            self?.handleRetry()
        }

        view.addSubview(coverView)
        NSLayoutConstraint.activate([
            coverView.topAnchor.constraint(equalTo: view.topAnchor),
            coverView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            coverView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            coverView.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    private func handleRetry() {
        if coverView.mode == .crashed {
            crashTimestamps.removeAll()
        }
        if coverView.mode == .busy {
            homeTimestamps.removeAll()
        }
        showCover(.splash)
        reload()
    }

    // MARK: - Theo dõi bàn phím và ổn định khung cuộn WKWebView (02/01 · #166)

    private func setupKeyboardObservers() {
        let nc = NotificationCenter.default
        nc.addObserver(
            self,
            selector: #selector(handleKeyboardWillShow(_:)),
            name: UIResponder.keyboardWillShowNotification,
            object: nil
        )
        nc.addObserver(
            self,
            selector: #selector(handleKeyboardDidHide(_:)),
            name: UIResponder.keyboardDidHideNotification,
            object: nil
        )
    }

    @objc private func handleKeyboardWillShow(_ notification: Notification) {
        keyboardVisible = true
        cancelSettleScroll()
        viewSettleWorkItem?.cancel()
        viewSettleWorkItem = nil
    }

    @objc private func handleKeyboardDidHide(_ notification: Notification) {
        keyboardVisible = false
        cancelSettleScroll()
        settleScroll()
        for delay in [0.1, 0.4] {
            let work = DispatchWorkItem { [weak self] in
                guard let self, !self.keyboardVisible else { return }
                self.settleScroll()
            }
            settleWorkItems.append(work)
            DispatchQueue.main.asyncAfter(deadline: .now() + delay, execute: work)
        }
    }

    private func cancelSettleScroll() {
        for item in settleWorkItems {
            item.cancel()
        }
        settleWorkItems.removeAll()
    }

    /// Đưa khung cuộn WKWebView về biên hợp lệ và nhích 1 điểm để WebKit tính lại phần tử position:fixed (02/01 · #166).
    private func settleScroll(force: Bool = true) {
        guard !keyboardVisible, let sv = webView?.scrollView else { return }
        guard sv.bounds.height > 0 else { return }
        guard !sv.isTracking, !sv.isDragging, !sv.isDecelerating else { return }

        let top = -sv.adjustedContentInset.top
        let maxY = max(top, sv.contentSize.height + sv.adjustedContentInset.bottom - sv.bounds.height)
        let curY = sv.contentOffset.y
        let y = min(max(curY, top), maxY)

        guard force || abs(y - curY) > 0.01 else { return }

        let x = sv.contentOffset.x
        let nudgeY: CGFloat = (y == top) ? (y + 1) : (y - 1)
        sv.setContentOffset(CGPoint(x: x, y: nudgeY), animated: false)
        sv.setContentOffset(CGPoint(x: x, y: y), animated: false)
    }

    private func load(url: URL) {
        guard webView != nil else { return }
        helloReceived = false
        cancelLoadTimers()
        openFallbackTimer?.invalidate()
        openFallbackTimer = nil

        loadTimeoutTimer = Timer.scheduledTimer(withTimeInterval: 25.0, repeats: false) { [weak self] _ in
            guard let self else { return }
            if !self.helloReceived {
                self.showCover(.offline)
            }
        }

        let request = URLRequest(url: url, cachePolicy: .useProtocolCachePolicy, timeoutInterval: 30)
        webView.load(request)
    }

    private func applyBackground(dark: Bool) {
        let bg = dark ? Self.darkBackground : Self.lightBackground
        view.backgroundColor = bg
        webView?.backgroundColor = bg
        webView?.scrollView.backgroundColor = bg
        webView?.underPageBackgroundColor = bg
    }

    private func updateIdleTimer() {
        UIApplication.shared.isIdleTimerDisabled = state.playing && isSceneActive
    }

    private func startNetworkMonitor() {
        pathMonitor.pathUpdateHandler = { [weak self] path in
            let online = (path.status == .satisfied)
            DispatchQueue.main.async {
                guard let self else { return }
                if online, self.coverVisible, self.coverView.mode == .offline {
                    self.scheduleOfflineReload()
                } else if !online {
                    self.offlineRetryWorkItem?.cancel()
                    self.offlineRetryWorkItem = nil
                }
            }
        }
        pathMonitor.start(queue: pathQueue)
    }

    private func scheduleOfflineReload() {
        offlineRetryWorkItem?.cancel()
        let work = DispatchWorkItem { [weak self] in
            guard let self else { return }
            guard self.coverVisible, self.coverView.mode == .offline else { return }
            self.showCover(.splash)
            self.reload()
        }
        offlineRetryWorkItem = work
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.6, execute: work)
    }

    private static func userAgentSuffix() -> String {
        let v = ProcessInfo.processInfo.operatingSystemVersion
        return "Version/\(v.majorVersion).\(v.minorVersion) Mobile/15E148 Safari/604.1 CBiOS/\(CB.appVersion)"
    }

    // MARK: - Nhãn trạng thái dành riêng cho bài thử giao diện (DEBUG + CB_TEST=1)

    #if DEBUG
    private func setupDebugStateLabel() {
        let label = UILabel()
        label.translatesAutoresizingMaskIntoConstraints = false
        label.font = .systemFont(ofSize: 4)
        label.textColor = .clear
        label.alpha = 0.02
        label.text = " "
        label.isUserInteractionEnabled = false
        label.isAccessibilityElement = true
        label.accessibilityIdentifier = "cb.state"

        view.addSubview(label)
        NSLayoutConstraint.activate([
            label.topAnchor.constraint(equalTo: view.topAnchor),
            label.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            label.widthAnchor.constraint(equalToConstant: 8),
            label.heightAnchor.constraint(equalToConstant: 8)
        ])

        debugStateLabel = label
        refreshDebugState()
        debugStateTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            self?.refreshDebugState()
        }
    }

    private func refreshDebugState() {
        guard debugStateLabel != nil, let wv = webView else { return }
        let js = "typeof CBTestState==='function' ? CBTestState() : ''"
        wv.evaluateJavaScript(js) { [weak self] result, _ in
            guard let self else { return }
            let webJSON = Self.parseDebugWebValue(result)
            Reminders.shared.pendingCount { [weak self] pending in
                DispatchQueue.main.async {
                    guard let self, let currentLabel = self.debugStateLabel else { return }
                    let coverName: String
                    if !self.coverVisible {
                        coverName = "none"
                    } else {
                        switch self.coverView.mode {
                        case .splash: coverName = "splash"
                        case .offline: coverName = "offline"
                        case .busy: coverName = "busy"
                        case .crashed: coverName = "crashed"
                        }
                    }

                    let isLandscapeOri = (self.view.window?.windowScene
                        ?? UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)?
                        .interfaceOrientation.isLandscape ?? false

                    let sv = self.webView?.scrollView
                    let scr: [Int] = [
                        Int(sv?.contentOffset.y ?? 0),
                        Int(sv?.contentSize.height ?? 0),
                        Int(sv?.bounds.height ?? 0)
                    ]

                    let nat: [String: Any] = [
                        "play": self.state.playing,
                        "idle": UIApplication.shared.isIdleTimerDisabled,
                        "status": self.prefersStatusBarHidden,
                        "edges": Int(self.preferredScreenEdgesDeferringSystemGestures.rawValue),
                        "cover": coverName,
                        "rem": pending,
                        "kf": KeyboardPatch.focusReady,
                        "ka": KeyboardPatch.accessoryReady,
                        "audio": AVAudioSession.sharedInstance().category.rawValue,
                        "land": self.forceLandscape,
                        "ori": isLandscapeOri,
                        "scr": scr,
                        "kbd": self.keyboardVisible
                    ]
                    let payload: [String: Any] = [
                        "web": webJSON,
                        "nat": nat
                    ]
                    if JSONSerialization.isValidJSONObject(payload),
                       let data = try? JSONSerialization.data(withJSONObject: payload, options: []),
                       let text = String(data: data, encoding: .utf8) {
                        currentLabel.accessibilityLabel = text
                    }
                }
            }
        }
    }

    private static func parseDebugWebValue(_ raw: Any?) -> Any {
        if let str = raw as? String {
            let trimmed = str.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty,
               let data = trimmed.data(using: .utf8),
               let obj = try? JSONSerialization.jsonObject(with: data, options: [.fragmentsAllowed]) {
                return obj
            }
            return NSNull()
        }
        if let raw, JSONSerialization.isValidJSONObject(raw) {
            return raw
        }
        return NSNull()
    }
    #endif
}

// MARK: - Chặn phóng to trên UIScrollView của WKWebView

extension WebController: UIScrollViewDelegate {
    func viewForZooming(in scrollView: UIScrollView) -> UIView? {
        nil
    }

    func scrollViewDidZoom(_ scrollView: UIScrollView) {
        if scrollView.zoomScale != 1 {
            scrollView.zoomScale = 1
        }
    }
}

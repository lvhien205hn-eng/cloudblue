// 02/01 · #166 — Điều hướng, hộp thoại JS và tải tệp cho WebController

import UIKit
import WebKit

enum NavRule: Equatable {
    case allow
    case home
    case sheet
    case external
    case deny
}

extension CB {
    /// Luật quyết định điều hướng khung chính (hàm thuần để kiểm đơn vị).
    static func navRule(_ url: URL, start: URL) -> NavRule {
        if url.absoluteString.lowercased() == "about:blank" {
            return .allow
        }

        let scheme = url.scheme?.lowercased() ?? ""

        if CB.allowed(url) {
            let path = url.path.lowercased()
            let startPath = start.path.lowercased()

            // Cho phép /play.html hoặc đúng đường dẫn của start (trừ gốc "/")
            if path == "/play.html" || (!startPath.isEmpty && startPath != "/" && path == startPath) {
                return .allow
            }

            #if DEBUG
            if let host = url.host?.lowercased(),
               !CB.hosts.contains(host),
               host == start.host?.lowercased(),
               path == startPath {
                return .allow
            }
            #endif

            // Trang chủ và trang quản trị không mở bên trong app → quay về trang ứng dụng
            if path.isEmpty || path == "/" || path == "/index.html" || path == "/admin" || path.hasPrefix("/admin/") {
                return .home
            }

            // Các trang phụ cùng tên miền (quyền riêng tư, xoá tài khoản, hướng dẫn…) → mở trình duyệt trong app
            return .sheet
        }

        if scheme == "http" || scheme == "https" {
            return .sheet
        }

        // Giao thức mở ứng dụng ngoài an toàn (tel, mailto, zalo, tg, fb, itms-apps…)
        if !scheme.isEmpty, Bridge.isSafeExternalScheme(scheme) {
            return .external
        }

        return .deny
    }
}

extension WebController: WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {

    // MARK: - WKNavigationDelegate

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        preferences: WKWebpagePreferences,
        decisionHandler: @escaping (WKNavigationActionPolicy, WKWebpagePreferences) -> Void
    ) {
        if navigationAction.shouldPerformDownload {
            decisionHandler(.download, preferences)
            return
        }

        let url = navigationAction.request.url
        let scheme = url?.scheme?.lowercased() ?? ""

        // Khung con (iframe): chỉ cho qua các giao thức an toàn
        if let targetFrame = navigationAction.targetFrame, !targetFrame.isMainFrame {
            let ok = (scheme == "http" || scheme == "https" || scheme == "about" || scheme == "blob" || scheme == "data")
            decisionHandler(ok ? .allow : .cancel, preferences)
            return
        }

        // Mở cửa sổ mới (target="_blank")
        if navigationAction.targetFrame == nil {
            if let url {
                openURL(url)
            }
            decisionHandler(.cancel, preferences)
            return
        }

        // Khung chính
        guard let url else {
            decisionHandler(.cancel, preferences)
            return
        }

        switch CB.navRule(url, start: CB.startURL) {
        case .allow:
            decisionHandler(.allow, preferences)
        case .home:
            decisionHandler(.cancel, preferences)
            DispatchQueue.main.async { [weak self] in
                self?.goHome()
            }
        case .sheet:
            decisionHandler(.cancel, preferences)
            SheetBrowser.open(url, from: self)
        case .external:
            UIApplication.shared.open(url, options: [:], completionHandler: nil)
            decisionHandler(.cancel, preferences)
        case .deny:
            decisionHandler(.cancel, preferences)
        }
    }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationResponse: WKNavigationResponse,
        decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void
    ) {
        if navigationResponse.isForMainFrame,
           let http = navigationResponse.response as? HTTPURLResponse,
           http.statusCode >= 500 {
            cancelLoadTimers()
            showCover(.busy)
            decisionHandler(.cancel)
            return
        }

        if !navigationResponse.canShowMIMEType {
            decisionHandler(.download)
            return
        }

        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        handleNavigationFinished()
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        handleNavigationError(error)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        handleNavigationError(error)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        handleWebProcessTerminated()
    }

    // MARK: - WKUIDelegate

    func webView(
        _ webView: WKWebView,
        runJavaScriptAlertPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping () -> Void
    ) {
        var finished = false
        let finish = {
            guard !finished else { return }
            finished = true
            completionHandler()
        }

        let closeTitle = (state.lang == "en") ? "Close" : "Đóng"
        let dialog = PendingDialog(
            show: { [weak self] done in
                guard let self, let presenter = self.dialogPresenter() else {
                    finish()
                    done()
                    return
                }
                let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: closeTitle, style: .default) { _ in
                    finish()
                    done()
                })
                presenter.present(alert, animated: true)
            },
            cancel: {
                finish()
            }
        )
        enqueueDialog(dialog)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptConfirmPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (Bool) -> Void
    ) {
        var finished = false
        let finish: (Bool) -> Void = { value in
            guard !finished else { return }
            finished = true
            completionHandler(value)
        }

        let okTitle = (state.lang == "en") ? "OK" : "Đồng ý"
        let cancelTitle = (state.lang == "en") ? "Cancel" : "Huỷ"
        let dialog = PendingDialog(
            show: { [weak self] done in
                guard let self, let presenter = self.dialogPresenter() else {
                    finish(false)
                    done()
                    return
                }
                let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
                alert.addAction(UIAlertAction(title: cancelTitle, style: .cancel) { _ in
                    finish(false)
                    done()
                })
                alert.addAction(UIAlertAction(title: okTitle, style: .default) { _ in
                    finish(true)
                    done()
                })
                presenter.present(alert, animated: true)
            },
            cancel: {
                finish(false)
            }
        )
        enqueueDialog(dialog)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptTextInputPanelWithPrompt prompt: String,
        defaultText: String?,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (String?) -> Void
    ) {
        var finished = false
        let finish: (String?) -> Void = { value in
            guard !finished else { return }
            finished = true
            completionHandler(value)
        }

        let okTitle = (state.lang == "en") ? "OK" : "Đồng ý"
        let cancelTitle = (state.lang == "en") ? "Cancel" : "Huỷ"
        let dialog = PendingDialog(
            show: { [weak self] done in
                guard let self, let presenter = self.dialogPresenter() else {
                    finish(nil)
                    done()
                    return
                }
                let alert = UIAlertController(title: nil, message: prompt, preferredStyle: .alert)
                alert.addTextField { field in
                    field.text = defaultText
                }
                alert.addAction(UIAlertAction(title: cancelTitle, style: .cancel) { _ in
                    finish(nil)
                    done()
                })
                alert.addAction(UIAlertAction(title: okTitle, style: .default) { [weak alert] _ in
                    finish(alert?.textFields?.first?.text ?? "")
                    done()
                })
                presenter.present(alert, animated: true)
            },
            cancel: {
                finish(nil)
            }
        )
        enqueueDialog(dialog)
    }

    func webView(
        _ webView: WKWebView,
        createWebViewWith configuration: WKWebViewConfiguration,
        for navigationAction: WKNavigationAction,
        windowFeatures: WKWindowFeatures
    ) -> WKWebView? {
        if let url = navigationAction.request.url {
            openURL(url)
        }
        return nil
    }

    func webView(
        _ webView: WKWebView,
        requestMediaCapturePermissionFor origin: WKSecurityOrigin,
        initiatedByFrame frame: WKFrameInfo,
        type: WKMediaCaptureType,
        decisionHandler: @escaping (WKPermissionDecision) -> Void
    ) {
        decisionHandler(.deny)
    }

    // MARK: - WKDownloadDelegate

    func download(
        _ download: WKDownload,
        decideDestinationUsing response: URLResponse,
        suggestedFilename: String,
        completionHandler: @escaping (URL?) -> Void
    ) {
        let safeName = Bridge.safeFilename(suggestedFilename, mime: response.mimeType ?? "")
        let dir = FileManager.default.temporaryDirectory
            .appendingPathComponent("cbdl", isDirectory: true)
            .appendingPathComponent(UUID().uuidString, isDirectory: true)
        let fileURL = dir.appendingPathComponent(safeName)

        do {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            activeDownloads[ObjectIdentifier(download)] = (fileURL: fileURL, dirURL: dir)
            completionHandler(fileURL)
        } catch {
            try? FileManager.default.removeItem(at: dir)
            completionHandler(nil)
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let entry = activeDownloads.removeValue(forKey: ObjectIdentifier(download)) else {
            return
        }
        presentShare(items: [entry.fileURL], cleanupURL: entry.dirURL)
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        _ = error
        _ = resumeData
        if let entry = activeDownloads.removeValue(forKey: ObjectIdentifier(download)) {
            try? FileManager.default.removeItem(at: entry.dirURL)
        }
        showDownloadFailedToast()
    }

    // MARK: - Hỗ trợ nội bộ

    private func openURL(_ url: URL) {
        let scheme = url.scheme?.lowercased() ?? ""
        if scheme == "http" || scheme == "https" {
            SheetBrowser.open(url, from: self)
        } else if !scheme.isEmpty, Bridge.isSafeExternalScheme(scheme) {
            UIApplication.shared.open(url, options: [:], completionHandler: nil)
        }
    }

    private func handleNavigationError(_ error: Error) {
        let ns = error as NSError
        if ns.domain == NSURLErrorDomain, ns.code == NSURLErrorCancelled {
            return
        }
        if ns.domain == "WebKitErrorDomain", (ns.code == 102 || ns.code == 204) {
            return
        }
        cancelLoadTimers()
        showCover(.offline)
    }

    private func dialogPresenter() -> UIViewController? {
        guard view.window != nil else { return nil }
        var presenter: UIViewController = self
        while let next = presenter.presentedViewController, !next.isBeingDismissed {
            presenter = next
        }
        if presenter is UIAlertController || presenter.isBeingDismissed {
            return nil
        }
        return presenter
    }

    private func showDownloadFailedToast() {
        let message = (state.lang == "en") ? "Could not download file" : "Không tải được tệp"
        let dialog = PendingDialog(
            show: { [weak self] done in
                guard let self, let presenter = self.dialogPresenter() else {
                    done()
                    return
                }
                let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
                presenter.present(alert, animated: true) {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) { [weak alert] in
                        if let alert, alert.presentingViewController != nil {
                            alert.dismiss(animated: true) {
                                done()
                            }
                        } else {
                            done()
                        }
                    }
                }
            },
            cancel: {}
        )
        enqueueDialog(dialog)
    }
}

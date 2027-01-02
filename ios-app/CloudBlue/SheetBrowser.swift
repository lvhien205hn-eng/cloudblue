// 02/01 · #166 — Mở đường dẫn ngoài hoặc trang phụ bằng trình duyệt trong app

import UIKit
import SafariServices

enum SheetBrowser {
    private static let lightBarTint = UIColor(red: 230 / 255, green: 243 / 255, blue: 255 / 255, alpha: 1)
    private static let darkBarTint = UIColor(red: 7 / 255, green: 18 / 255, blue: 38 / 255, alpha: 1)
    private static let lightControlTint = UIColor(red: 11 / 255, green: 108 / 255, blue: 235 / 255, alpha: 1)
    private static let darkControlTint = UIColor(red: 120 / 255, green: 190 / 255, blue: 255 / 255, alpha: 1)

    static func open(_ url: URL, from vc: UIViewController) {
        guard let scheme = url.scheme?.lowercased(),
              scheme == "https" || scheme == "http" else {
            return
        }

        let presentBlock = { [weak vc] in
            guard let vc, vc.view.window != nil else { return }

            let cfg = SFSafariViewController.Configuration()
            cfg.entersReaderIfAvailable = false
            cfg.barCollapsingEnabled = true

            let safari = SFSafariViewController(url: url, configuration: cfg)
            safari.dismissButtonStyle = .close
            safari.modalPresentationStyle = .pageSheet

            let isDark = vc.traitCollection.userInterfaceStyle == .dark
            safari.preferredBarTintColor = isDark ? darkBarTint : lightBarTint
            safari.preferredControlTintColor = isDark ? darkControlTint : lightControlTint

            var presenter: UIViewController = vc
            while let next = presenter.presentedViewController, !next.isBeingDismissed {
                presenter = next
            }
            // Tránh chồng nhiều màn Safari cùng lúc
            if presenter is SFSafariViewController {
                let host = presenter.presentingViewController ?? vc
                presenter.dismiss(animated: false) { [weak host] in
                    host?.present(safari, animated: true)
                }
                return
            }
            presenter.present(safari, animated: true)
        }

        if Thread.isMainThread {
            presentBlock()
        } else {
            DispatchQueue.main.async(execute: presentBlock)
        }
    }
}

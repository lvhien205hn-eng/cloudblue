// 02/01 · #166 — Khoá app bằng Face ID / Touch ID / mật mã thiết bị

import UIKit
import LocalAuthentication

final class AppLock {
    static let shared = AppLock()

    private static let lockKey = "cb.lock"
    private static let langKey = "cb.lang"
    private static let relockInterval: TimeInterval = 60

    private weak var mainWindow: UIWindow?
    private var lockWindow: UIWindow?
    private var lockController: LockScreenController?

    private var isLocked = false
    private var isAuthenticating = false
    private var autoPrompt = false
    private var backgroundTimestamp: Date?

    private init() {}

    var enabled: Bool {
        UserDefaults.standard.bool(forKey: Self.lockKey)
    }

    var biometry: String {
        let context = LAContext()
        var error: NSError?
        guard context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &error) else {
            return ""
        }
        switch context.biometryType {
        case .faceID:
            return "face"
        case .touchID:
            return "touch"
        default:
            if #available(iOS 17.0, *), context.biometryType == .opticID {
                return "optic"
            }
            return ""
        }
    }

    func setEnabled(_ on: Bool, done: @escaping (Bool, String) -> Void) {
        let lang = currentLang()
        let context = LAContext()
        var authError: NSError?

        guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &authError) else {
            let message = Self.errorMessage(for: authError, lang: lang)
            Self.onMain {
                done(self.enabled, message)
            }
            return
        }

        let reasonKey = on ? "lock.reason.enable" : "lock.reason.disable"
        let reason = T.s(reasonKey, lang)

        Self.onMain { [weak self] in
            guard let self else {
                done(false, "")
                return
            }
            self.isAuthenticating = true
            context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { [weak self] success, evalError in
                Self.onMain {
                    guard let self else {
                        done(false, "")
                        return
                    }
                    self.isAuthenticating = false
                    if success {
                        UserDefaults.standard.set(on, forKey: Self.lockKey)
                        if !on {
                            self.isLocked = false
                            self.autoPrompt = false
                            self.backgroundTimestamp = nil
                            self.hideLockWindow()
                        }
                        done(on, "")
                    } else {
                        let msg = Self.errorMessage(for: evalError as NSError?, lang: self.currentLang())
                        done(self.enabled, msg)
                    }
                }
            }
        }
    }

    func attach(to window: UIWindow) {
        mainWindow = window
        guard let scene = window.windowScene else { return }

        let overlay = UIWindow(windowScene: scene)
        overlay.windowLevel = UIWindow.Level(rawValue: UIWindow.Level.alert.rawValue + 1)

        let vc = LockScreenController()
        vc.onUnlockTap = { [weak self] in
            self?.authenticateToUnlock()
        }
        vc.orientationsProvider = { [weak window] in
            window?.rootViewController?.supportedInterfaceOrientations
        }
        overlay.rootViewController = vc
        overlay.isHidden = true

        lockController = vc
        lockWindow = overlay

        if enabled {
            isLocked = true
            autoPrompt = true
            showLockWindow(locked: true)
        }
    }

    func sceneWillResignActive() {
        guard enabled, !isAuthenticating else { return }
        // Phủ màn che ngay để ảnh xem trước lúc chuyển app không lộ màn máy đang điều khiển
        showLockWindow(locked: isLocked)
    }

    func sceneDidBecomeActive() {
        guard enabled else {
            isLocked = false
            autoPrompt = false
            hideLockWindow()
            return
        }
        guard !isAuthenticating else { return }

        if isLocked {
            showLockWindow(locked: true)
            if autoPrompt {
                autoPrompt = false
                authenticateToUnlock()
            }
        } else {
            hideLockWindow()
        }
    }

    func sceneDidEnterBackground() {
        guard enabled else { return }
        if backgroundTimestamp == nil {
            backgroundTimestamp = Date()
        }
        showLockWindow(locked: isLocked)
    }

    func sceneWillEnterForeground() {
        guard enabled else {
            backgroundTimestamp = nil
            isLocked = false
            autoPrompt = false
            hideLockWindow()
            return
        }

        let elapsed = backgroundTimestamp.map { Date().timeIntervalSince($0) } ?? 0
        backgroundTimestamp = nil

        if elapsed > Self.relockInterval || isLocked {
            isLocked = true
            if !isAuthenticating {
                autoPrompt = true
            }
            showLockWindow(locked: true)
        }
    }

    // MARK: - Xác thực và hiển thị màn khoá

    private func authenticateToUnlock() {
        guard isLocked, !isAuthenticating else { return }

        let context = LAContext()
        var authError: NSError?
        guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &authError) else {
            // Nếu máy đã bỏ mật mã hệ thống thì không kẹt vĩnh viễn ở màn khoá
            if let code = authError?.code, code == LAError.Code.passcodeNotSet.rawValue {
                isLocked = false
                autoPrompt = false
                hideLockWindow()
            }
            return
        }

        isAuthenticating = true
        let reason = T.s("lock.reason.unlock", currentLang())
        context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { [weak self] success, _ in
            Self.onMain {
                guard let self else { return }
                self.isAuthenticating = false
                if success {
                    self.isLocked = false
                    self.autoPrompt = false
                    self.hideLockWindow()
                } else if self.isLocked {
                    self.showLockWindow(locked: true)
                }
            }
        }
    }

    private func showLockWindow(locked: Bool) {
        guard let lockWindow, let lockController else { return }
        if locked {
            mainWindow?.endEditing(true)
        }
        let isDark = currentDarkMode()
        lockController.configure(locked: locked, lang: currentLang(), dark: isDark)
        if #available(iOS 16.0, *) {
            lockController.setNeedsUpdateOfSupportedInterfaceOrientations()
        }
        if lockWindow.isHidden {
            lockWindow.isHidden = false
        }
    }

    private func hideLockWindow() {
        guard let lockWindow, !lockWindow.isHidden else { return }
        lockWindow.isHidden = true
        mainWindow?.makeKey()
    }

    private func currentLang() -> String {
        if let saved = UserDefaults.standard.string(forKey: Self.langKey), !saved.isEmpty {
            return saved
        }
        return (Locale.preferredLanguages.first?.lowercased().hasPrefix("en") == true) ? "en" : "vi"
    }

    private func currentDarkMode() -> Bool {
        if let style = mainWindow?.rootViewController?.overrideUserInterfaceStyle, style != .unspecified {
            return style == .dark
        }
        if let style = mainWindow?.traitCollection.userInterfaceStyle {
            return style == .dark
        }
        return false
    }

    private static func errorMessage(for error: NSError?, lang: String) -> String {
        guard let error else {
            return T.s("lock.err.failed", lang)
        }
        switch error.code {
        case LAError.Code.passcodeNotSet.rawValue:
            return T.s("lock.err.noPasscode", lang)
        case LAError.Code.userCancel.rawValue,
             LAError.Code.appCancel.rawValue,
             LAError.Code.systemCancel.rawValue:
            return T.s("lock.err.cancelled", lang)
        default:
            return T.s("lock.err.failed", lang)
        }
    }

    private static func onMain(_ work: @escaping () -> Void) {
        if Thread.isMainThread {
            work()
        } else {
            DispatchQueue.main.async(execute: work)
        }
    }
}

// MARK: - Màn hình khoá nằm trên cửa sổ phụ mức .alert + 1

private final class LockGradientView: UIView {
    override class var layerClass: AnyClass {
        CAGradientLayer.self
    }

    var gradientLayer: CAGradientLayer {
        layer as! CAGradientLayer
    }
}

private final class LockScreenController: UIViewController {
    private static let lightTop = UIColor(red: 230 / 255, green: 243 / 255, blue: 255 / 255, alpha: 1)
    private static let lightBottom = UIColor(red: 214 / 255, green: 235 / 255, blue: 255 / 255, alpha: 1)
    private static let darkTop = UIColor(red: 7 / 255, green: 18 / 255, blue: 38 / 255, alpha: 1)
    private static let darkBottom = UIColor(red: 11 / 255, green: 26 / 255, blue: 54 / 255, alpha: 1)
    private static let accentBlue = UIColor(red: 11 / 255, green: 95 / 255, blue: 255 / 255, alpha: 1)
    private static let lightTitle = UIColor(red: 13 / 255, green: 27 / 255, blue: 51 / 255, alpha: 1)
    private static let darkTitle = UIColor(red: 240 / 255, green: 246 / 255, blue: 255 / 255, alpha: 1)

    var onUnlockTap: (() -> Void)?
    var orientationsProvider: (() -> UIInterfaceOrientationMask?)?

    private let gradientView = LockGradientView()
    private let logoView = UIImageView()
    private let contentStack = UIStackView()
    private let titleLabel = UILabel()
    private let unlockButton = UIButton(type: .system)
    private var darkMode = false

    override var preferredStatusBarStyle: UIStatusBarStyle {
        darkMode ? .lightContent : .darkContent
    }

    override var supportedInterfaceOrientations: UIInterfaceOrientationMask {
        if let mask = orientationsProvider?() {
            return mask
        }
        return UIDevice.current.userInterfaceIdiom == .pad ? .all : .allButUpsideDown
    }

    override func loadView() {
        view = gradientView
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        setupUI()
    }

    func configure(locked: Bool, lang: String, dark: Bool) {
        loadViewIfNeeded()
        darkMode = dark
        setNeedsStatusBarAppearanceUpdate()

        let top = dark ? Self.darkTop : Self.lightTop
        let bottom = dark ? Self.darkBottom : Self.lightBottom
        gradientView.gradientLayer.colors = [top.cgColor, bottom.cgColor]
        gradientView.backgroundColor = top
        overrideUserInterfaceStyle = dark ? .dark : .light

        titleLabel.textColor = dark ? Self.darkTitle : Self.lightTitle
        titleLabel.text = T.s("lock.title", lang)

        var cfg = unlockButton.configuration ?? .filled()
        cfg.title = T.s("lock.unlock", lang)
        unlockButton.configuration = cfg

        contentStack.isHidden = !locked
    }

    private func setupUI() {
        view.accessibilityIdentifier = "cb.lock"
        view.accessibilityViewIsModal = true
        gradientView.gradientLayer.startPoint = CGPoint(x: 0.5, y: 0)
        gradientView.gradientLayer.endPoint = CGPoint(x: 0.5, y: 1)

        logoView.translatesAutoresizingMaskIntoConstraints = false
        logoView.image = UIImage(named: "LaunchLogo")
        logoView.contentMode = .scaleAspectFit
        logoView.isAccessibilityElement = false

        titleLabel.font = UIFontMetrics(forTextStyle: .title3).scaledFont(
            for: .systemFont(ofSize: 20, weight: .semibold)
        )
        titleLabel.adjustsFontForContentSizeCategory = true
        titleLabel.textAlignment = .center
        titleLabel.numberOfLines = 0

        var cfg = UIButton.Configuration.filled()
        cfg.baseBackgroundColor = Self.accentBlue
        cfg.baseForegroundColor = .white
        cfg.cornerStyle = .fixed
        cfg.background.cornerRadius = 14
        cfg.contentInsets = NSDirectionalEdgeInsets(top: 12, leading: 24, bottom: 12, trailing: 24)
        cfg.titleTextAttributesTransformer = UIConfigurationTextAttributesTransformer { incoming in
            var out = incoming
            out.font = UIFontMetrics(forTextStyle: .headline).scaledFont(
                for: .systemFont(ofSize: 16, weight: .semibold)
            )
            return out
        }
        unlockButton.configuration = cfg
        unlockButton.titleLabel?.adjustsFontForContentSizeCategory = true
        unlockButton.accessibilityIdentifier = "cb.unlock"
        unlockButton.addTarget(self, action: #selector(handleUnlock), for: .touchUpInside)

        contentStack.translatesAutoresizingMaskIntoConstraints = false
        contentStack.axis = .vertical
        contentStack.alignment = .fill
        contentStack.spacing = 18
        contentStack.addArrangedSubview(titleLabel)
        contentStack.addArrangedSubview(unlockButton)

        view.addSubview(logoView)
        view.addSubview(contentStack)

        let logoCenterY = logoView.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        logoCenterY.priority = .defaultHigh

        let preferredWidth = contentStack.widthAnchor.constraint(equalToConstant: 420)
        preferredWidth.priority = UILayoutPriority(749)

        NSLayoutConstraint.activate([
            logoView.widthAnchor.constraint(equalToConstant: 120),
            logoView.heightAnchor.constraint(equalToConstant: 120),
            logoView.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            logoCenterY,
            logoView.topAnchor.constraint(greaterThanOrEqualTo: view.safeAreaLayoutGuide.topAnchor, constant: 20),

            contentStack.topAnchor.constraint(equalTo: logoView.bottomAnchor, constant: 24),
            contentStack.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            contentStack.widthAnchor.constraint(lessThanOrEqualToConstant: 420),
            preferredWidth,
            contentStack.leadingAnchor.constraint(greaterThanOrEqualTo: view.safeAreaLayoutGuide.leadingAnchor, constant: 24),
            contentStack.trailingAnchor.constraint(lessThanOrEqualTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -24),
            contentStack.bottomAnchor.constraint(lessThanOrEqualTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -20),

            unlockButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 48)
        ])
    }

    @objc private func handleUnlock() {
        Haptics.play("light")
        onUnlockTap?()
    }
}

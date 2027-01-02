// 02/01 · #166 — Màn phủ khi mở app, mất mạng, máy chủ bận hoặc tiến trình web dừng

import UIKit

final class CoverView: UIView {
    enum Mode: Equatable {
        case splash
        case offline
        case busy
        case crashed
    }

    private static let lightTop = UIColor(red: 230 / 255, green: 243 / 255, blue: 255 / 255, alpha: 1)
    private static let lightBottom = UIColor(red: 214 / 255, green: 235 / 255, blue: 255 / 255, alpha: 1)
    private static let darkTop = UIColor(red: 7 / 255, green: 18 / 255, blue: 38 / 255, alpha: 1)
    private static let darkBottom = UIColor(red: 11 / 255, green: 26 / 255, blue: 54 / 255, alpha: 1)
    private static let accentBlue = UIColor(red: 11 / 255, green: 95 / 255, blue: 255 / 255, alpha: 1)
    private static let lightTitle = UIColor(red: 13 / 255, green: 27 / 255, blue: 51 / 255, alpha: 1)
    private static let lightBody = UIColor(red: 58 / 255, green: 79 / 255, blue: 112 / 255, alpha: 1)
    private static let darkTitle = UIColor(red: 240 / 255, green: 246 / 255, blue: 255 / 255, alpha: 1)
    private static let darkBody = UIColor(red: 176 / 255, green: 196 / 255, blue: 222 / 255, alpha: 1)

    var onRetry: (() -> Void)?
    private(set) var mode: Mode = .splash

    override class var layerClass: AnyClass {
        CAGradientLayer.self
    }

    private var gradientLayer: CAGradientLayer {
        layer as! CAGradientLayer
    }

    private let logoView = UIImageView()
    private let spinner = UIActivityIndicatorView(style: .medium)
    private let infoStack = UIStackView()
    private let titleLabel = UILabel()
    private let bodyLabel = UILabel()
    private let retryButton = UIButton(type: .system)

    private var spinnerWorkItem: DispatchWorkItem?

    override init(frame: CGRect) {
        super.init(frame: frame)
        setupUI()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupUI()
    }

    deinit {
        spinnerWorkItem?.cancel()
    }

    // MARK: - Giao diện công khai

    func show(_ m: Mode, lang: String, dark: Bool) {
        layer.removeAllAnimations()
        spinnerWorkItem?.cancel()
        spinnerWorkItem = nil

        mode = m
        applyPalette(dark: dark)

        switch m {
        case .splash:
            infoStack.isHidden = true
            spinner.stopAnimating()
            spinner.isHidden = true

            let work = DispatchWorkItem { [weak self] in
                guard let self, !self.isHidden, self.mode == .splash else { return }
                self.spinner.isHidden = false
                self.spinner.startAnimating()
            }
            spinnerWorkItem = work
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5, execute: work)

        case .offline:
            spinner.stopAnimating()
            spinner.isHidden = true
            titleLabel.text = T.s("cover.offline.title", lang)
            bodyLabel.text = T.s("cover.offline.body", lang)
            updateRetryTitle(T.s("btn.retry", lang))
            infoStack.isHidden = false

        case .busy:
            spinner.stopAnimating()
            spinner.isHidden = true
            titleLabel.text = T.s("cover.busy.title", lang)
            bodyLabel.text = T.s("cover.busy.body", lang)
            updateRetryTitle(T.s("btn.retry", lang))
            infoStack.isHidden = false

        case .crashed:
            spinner.stopAnimating()
            spinner.isHidden = true
            titleLabel.text = T.s("cover.crashed.title", lang)
            bodyLabel.text = T.s("cover.crashed.body", lang)
            updateRetryTitle(T.s("btn.retry", lang))
            infoStack.isHidden = false
        }

        isHidden = false
        alpha = 1
    }

    func hide(animated: Bool) {
        spinnerWorkItem?.cancel()
        spinnerWorkItem = nil
        spinner.stopAnimating()
        spinner.isHidden = true

        guard !isHidden else { return }

        if animated {
            UIView.animate(
                withDuration: 0.25,
                delay: 0,
                options: [.beginFromCurrentState, .curveEaseOut],
                animations: {
                    self.alpha = 0
                },
                completion: { _ in
                    if self.alpha == 0 {
                        self.isHidden = true
                    }
                }
            )
        } else {
            layer.removeAllAnimations()
            alpha = 0
            isHidden = true
        }
    }

    // MARK: - Dựng giao diện

    private func setupUI() {
        accessibilityIdentifier = "cb.cover"
        gradientLayer.startPoint = CGPoint(x: 0.5, y: 0)
        gradientLayer.endPoint = CGPoint(x: 0.5, y: 1)

        logoView.translatesAutoresizingMaskIntoConstraints = false
        logoView.image = UIImage(named: "LaunchLogo")
        logoView.contentMode = .scaleAspectFit
        logoView.isAccessibilityElement = false

        spinner.translatesAutoresizingMaskIntoConstraints = false
        spinner.hidesWhenStopped = true
        spinner.isHidden = true

        titleLabel.font = UIFontMetrics(forTextStyle: .title3).scaledFont(
            for: .systemFont(ofSize: 20, weight: .semibold)
        )
        titleLabel.adjustsFontForContentSizeCategory = true
        titleLabel.textAlignment = .center
        titleLabel.numberOfLines = 0

        bodyLabel.font = UIFontMetrics(forTextStyle: .body).scaledFont(
            for: .systemFont(ofSize: 15, weight: .regular)
        )
        bodyLabel.adjustsFontForContentSizeCategory = true
        bodyLabel.textAlignment = .center
        bodyLabel.numberOfLines = 0

        var btnCfg = UIButton.Configuration.filled()
        btnCfg.baseBackgroundColor = Self.accentBlue
        btnCfg.baseForegroundColor = .white
        btnCfg.cornerStyle = .fixed
        btnCfg.background.cornerRadius = 14
        btnCfg.contentInsets = NSDirectionalEdgeInsets(top: 12, leading: 24, bottom: 12, trailing: 24)
        btnCfg.titleTextAttributesTransformer = UIConfigurationTextAttributesTransformer { incoming in
            var out = incoming
            out.font = UIFontMetrics(forTextStyle: .headline).scaledFont(
                for: .systemFont(ofSize: 16, weight: .semibold)
            )
            return out
        }
        retryButton.configuration = btnCfg
        retryButton.titleLabel?.adjustsFontForContentSizeCategory = true
        retryButton.accessibilityIdentifier = "cb.retry"
        retryButton.addTarget(self, action: #selector(handleRetryTap), for: .touchUpInside)

        infoStack.translatesAutoresizingMaskIntoConstraints = false
        infoStack.axis = .vertical
        infoStack.alignment = .fill
        infoStack.spacing = 10
        infoStack.isHidden = true
        infoStack.addArrangedSubview(titleLabel)
        infoStack.addArrangedSubview(bodyLabel)
        infoStack.setCustomSpacing(20, after: bodyLabel)
        infoStack.addArrangedSubview(retryButton)

        addSubview(logoView)
        addSubview(spinner)
        addSubview(infoStack)

        // Đặt logo đúng tâm màn hình khớp LaunchScreen; nhường nhẹ nếu màn ngang thấp khi hiện thông báo lỗi
        let logoCenterY = logoView.centerYAnchor.constraint(equalTo: centerYAnchor)
        logoCenterY.priority = .defaultHigh

        let preferredWidth = infoStack.widthAnchor.constraint(equalToConstant: 420)
        preferredWidth.priority = UILayoutPriority(749)

        NSLayoutConstraint.activate([
            logoView.widthAnchor.constraint(equalToConstant: 120),
            logoView.heightAnchor.constraint(equalToConstant: 120),
            logoView.centerXAnchor.constraint(equalTo: centerXAnchor),
            logoCenterY,
            logoView.topAnchor.constraint(greaterThanOrEqualTo: safeAreaLayoutGuide.topAnchor, constant: 20),

            spinner.centerXAnchor.constraint(equalTo: centerXAnchor),
            spinner.topAnchor.constraint(equalTo: logoView.bottomAnchor, constant: 24),

            infoStack.topAnchor.constraint(equalTo: logoView.bottomAnchor, constant: 24),
            infoStack.centerXAnchor.constraint(equalTo: centerXAnchor),
            infoStack.widthAnchor.constraint(lessThanOrEqualToConstant: 420),
            preferredWidth,
            infoStack.leadingAnchor.constraint(greaterThanOrEqualTo: safeAreaLayoutGuide.leadingAnchor, constant: 24),
            infoStack.trailingAnchor.constraint(lessThanOrEqualTo: safeAreaLayoutGuide.trailingAnchor, constant: -24),
            infoStack.bottomAnchor.constraint(lessThanOrEqualTo: safeAreaLayoutGuide.bottomAnchor, constant: -20),

            retryButton.heightAnchor.constraint(greaterThanOrEqualToConstant: 48)
        ])

        applyPalette(dark: false)
    }

    private func applyPalette(dark: Bool) {
        let top = dark ? Self.darkTop : Self.lightTop
        let bottom = dark ? Self.darkBottom : Self.lightBottom
        gradientLayer.colors = [top.cgColor, bottom.cgColor]
        backgroundColor = top
        titleLabel.textColor = dark ? Self.darkTitle : Self.lightTitle
        bodyLabel.textColor = dark ? Self.darkBody : Self.lightBody
        spinner.color = dark ? Self.darkBody : Self.lightBody
    }

    private func updateRetryTitle(_ title: String) {
        var cfg = retryButton.configuration ?? .filled()
        cfg.title = title
        retryButton.configuration = cfg
    }

    @objc private func handleRetryTap() {
        Haptics.play("light")
        onRetry?()
    }
}

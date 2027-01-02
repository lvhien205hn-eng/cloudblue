// 02/01 · #166 — Rung nhẹ phản hồi thao tác với chống rung dồn dập

import UIKit

enum Haptics {
    private static let minInterval: CFTimeInterval = 0.04
    private static var lastPlayedAt: CFTimeInterval = 0

    private static var selectionGenerator: UISelectionFeedbackGenerator?
    private static var lightImpactGenerator: UIImpactFeedbackGenerator?
    private static var mediumImpactGenerator: UIImpactFeedbackGenerator?
    private static var notificationGenerator: UINotificationFeedbackGenerator?

    static func play(_ k: String) {
        if Thread.isMainThread {
            playOnMain(k)
        } else {
            DispatchQueue.main.async {
                playOnMain(k)
            }
        }
    }

    private static func playOnMain(_ k: String) {
        let now = CACurrentMediaTime()
        guard now - lastPlayedAt >= minInterval else { return }

        switch k {
        case "sel":
            let gen = selectionGenerator ?? {
                let g = UISelectionFeedbackGenerator()
                selectionGenerator = g
                return g
            }()
            gen.selectionChanged()
            gen.prepare()
            lastPlayedAt = now

        case "light":
            let gen = lightImpactGenerator ?? {
                let g = UIImpactFeedbackGenerator(style: .light)
                lightImpactGenerator = g
                return g
            }()
            gen.impactOccurred()
            gen.prepare()
            lastPlayedAt = now

        case "medium":
            let gen = mediumImpactGenerator ?? {
                let g = UIImpactFeedbackGenerator(style: .medium)
                mediumImpactGenerator = g
                return g
            }()
            gen.impactOccurred()
            gen.prepare()
            lastPlayedAt = now

        case "ok":
            let gen = ensureNotificationGenerator()
            gen.notificationOccurred(.success)
            gen.prepare()
            lastPlayedAt = now

        case "warn":
            let gen = ensureNotificationGenerator()
            gen.notificationOccurred(.warning)
            gen.prepare()
            lastPlayedAt = now

        case "err":
            let gen = ensureNotificationGenerator()
            gen.notificationOccurred(.error)
            gen.prepare()
            lastPlayedAt = now

        default:
            break
        }
    }

    private static func ensureNotificationGenerator() -> UINotificationFeedbackGenerator {
        if let existing = notificationGenerator {
            return existing
        }
        let gen = UINotificationFeedbackGenerator()
        notificationGenerator = gen
        return gen
    }
}

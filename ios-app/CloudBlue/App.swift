// 02/01 · #166 — Điểm vào ứng dụng và vòng đời cửa sổ CloudBlue iOS

import UIKit
import AVFoundation
import UserNotifications

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        // Phát tiếng kể cả khi gạt nút im lặng và không cắt nhạc đang chạy ở app khác
        try? AVAudioSession.sharedInstance().setCategory(
            .playback,
            mode: .default,
            options: [.mixWithOthers]
        )
        application.applicationSupportsShakeToEdit = false
        UNUserNotificationCenter.current().delegate = Reminders.shared
        return true
    }

    func application(
        _ application: UIApplication,
        configurationForConnecting connectingSceneSession: UISceneSession,
        options: UIScene.ConnectionOptions
    ) -> UISceneConfiguration {
        UISceneConfiguration(name: "Default Configuration", sessionRole: connectingSceneSession.role)
    }
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private var webController: WebController?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let win = UIWindow(windowScene: windowScene)
        let web = WebController()
        win.rootViewController = web
        win.makeKeyAndVisible()

        self.window = win
        self.webController = web

        AppLock.shared.attach(to: win)

        // Khi khách bấm lời nhắc hết hạn lúc app đang chạy hoặc vừa thức dậy
        Reminders.shared.onOpen = { [weak web] id, kind in
            DispatchQueue.main.async {
                web?.openMachine(id: id, kind: kind)
            }
        }

        // Mở nhanh từ phím tắt bấm giữ biểu tượng app
        if let shortcut = connectionOptions.shortcutItem,
           let target = Recents.parse(shortcut) {
            web.openMachine(id: target.id, kind: target.kind)
        }

        // Mở thẳng máy khi khách bấm lời nhắc lúc app đang tắt hoàn toàn
        if let response = connectionOptions.notificationResponse {
            handleNotificationResponse(response, web: web)
        }
    }

    func windowScene(
        _ windowScene: UIWindowScene,
        performActionFor shortcutItem: UIApplicationShortcutItem,
        completionHandler: @escaping (Bool) -> Void
    ) {
        guard let target = Recents.parse(shortcutItem) else {
            completionHandler(false)
            return
        }
        webController?.openMachine(id: target.id, kind: target.kind)
        completionHandler(true)
    }

    func sceneWillResignActive(_ scene: UIScene) {
        AppLock.shared.sceneWillResignActive()
        webController?.sceneActive(false)
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        AppLock.shared.sceneDidBecomeActive()
        webController?.sceneActive(true)
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        AppLock.shared.sceneDidEnterBackground()
        webController?.sceneActive(false)
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        AppLock.shared.sceneWillEnterForeground()
        webController?.sceneActive(true)
    }

    private func handleNotificationResponse(_ response: UNNotificationResponse, web: WebController) {
        let info = response.notification.request.content.userInfo
        let id = (info["machineID"] as? String)
            ?? (info["id"] as? String)
            ?? (info["machineId"] as? String)
            ?? ""
        let kind = (info["kind"] as? String) ?? ""
        if CB.validID(id), CB.validOpenKind(kind) {
            web.openMachine(id: id, kind: kind)
        }
    }
}

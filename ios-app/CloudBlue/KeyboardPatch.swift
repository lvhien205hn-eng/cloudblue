// 02/01 · #166 — Miếng vá WKContentView: bỏ thanh phụ bàn phím và cho phép focus() mở bàn phím

import UIKit
import WebKit
import ObjectiveC.runtime

enum KeyboardPatch {
    private static let noBarSuffix = "_CBNoBar"
    private static var _focusReady = false
    private static var _accessoryReady = false
    private static var focusCandidateClass: AnyClass?

    private static let focusPatchedOnce: Bool = {
        guard let cls: AnyClass = focusCandidateClass ?? NSClassFromString("WKContentView") else {
            return false
        }
        let selector = NSSelectorFromString(
            "_elementDidFocus:userIsInteracting:blurPreviousNode:activityStateChanges:userObject:"
        )
        guard let method = class_getInstanceMethod(cls, selector) else {
            return false
        }

        typealias OriginalFocusFn = @convention(c) (
            AnyObject,
            Selector,
            UnsafeRawPointer?,
            Bool,
            Bool,
            UInt,
            AnyObject?
        ) -> Void

        let originalImp = method_getImplementation(method)
        let originalFn = unsafeBitCast(originalImp, to: OriginalFocusFn.self)

        let replacement: @convention(block) (
            AnyObject,
            UnsafeRawPointer?,
            Bool,
            Bool,
            UInt,
            AnyObject?
        ) -> Void = { target, arg, _, blurPrevious, activityStateChanges, userObject in
            originalFn(target, selector, arg, true, blurPrevious, activityStateChanges, userObject)
        }

        let newImp = imp_implementationWithBlock(replacement)
        _ = method_setImplementation(method, newImp)
        return true
    }()

    static var focusReady: Bool { _focusReady }
    static var accessoryReady: Bool { _accessoryReady }

    static func install(on webView: WKWebView) {
        if Thread.isMainThread {
            installOnMain(on: webView)
        } else {
            DispatchQueue.main.sync {
                installOnMain(on: webView)
            }
        }
    }

    private static func installOnMain(on webView: WKWebView) {
        let contentView = findContentView(in: webView)

        // Vá cho phép focus() từ mã mở bàn phím (chỉ chạy đúng 1 lần trong đời app)
        if let cv = contentView,
           let rawClass = object_getClass(cv),
           !NSStringFromClass(rawClass).hasSuffix(noBarSuffix) {
            focusCandidateClass = rawClass
        }
        _focusReady = focusPatchedOnce

        // Vá ẩn thanh phụ (‹ › Xong) phía trên bàn phím
        guard let contentView else { return }
        if hideAccessoryBar(for: contentView) {
            _accessoryReady = true
        }
    }

    private static func findContentView(in webView: WKWebView) -> UIView? {
        for subview in webView.scrollView.subviews {
            let name = NSStringFromClass(type(of: subview))
            if name.hasPrefix("WKContent") {
                return subview
            }
        }
        return nil
    }

    private static func hideAccessoryBar(for contentView: UIView) -> Bool {
        guard let currentClass: AnyClass = object_getClass(contentView) else {
            return false
        }
        let currentName = NSStringFromClass(currentClass)
        if currentName.hasSuffix(noBarSuffix) {
            return true
        }

        let subClassName = currentName + noBarSuffix
        if let existingClass: AnyClass = objc_lookUpClass(subClassName) {
            _ = object_setClass(contentView, existingClass)
            return true
        }

        guard let newClass: AnyClass = objc_allocateClassPair(currentClass, subClassName, 0) else {
            return false
        }

        let selector = #selector(getter: UIResponder.inputAccessoryView)
        let nilBlock: @convention(block) (AnyObject) -> UIView? = { _ in nil }
        let imp = imp_implementationWithBlock(nilBlock)

        let added: Bool
        if let existingMethod = class_getInstanceMethod(currentClass, selector),
           let encoding = method_getTypeEncoding(existingMethod) {
            added = class_addMethod(newClass, selector, imp, encoding)
        } else {
            added = "@@:".withCString { class_addMethod(newClass, selector, imp, $0) }
        }

        if added {
            objc_registerClassPair(newClass)
            _ = object_setClass(contentView, newClass)
            return true
        } else {
            objc_disposeClassPair(newClass)
            return false
        }
    }
}

import Cocoa
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKUIDelegate, WKScriptMessageHandler {
    private let serverURL: URL
    private var window: NSWindow!
    private var webView: WKWebView!
    private var quitSent = false

    init(serverURL: URL) {
        self.serverURL = serverURL
        super.init()
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "ziweiSaveFile",
              let body = message.body as? [String: Any],
              let filename = body["filename"] as? String,
              let content = body["content"] as? String else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = filename
        panel.canCreateDirectories = true
        if let desktop = FileManager.default.urls(for: .desktopDirectory, in: .userDomainMask).first {
            panel.directoryURL = desktop
        }
        panel.beginSheetModal(for: window) { response in
            guard response == .OK, let targetURL = panel.url else { return }
            try? content.write(to: targetURL, atomically: true, encoding: .utf8)
        }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        setupMainMenu()

        let screenRect = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 920)
        let w = min(max(1200, screenRect.width * 0.9), 1600)
        let h = min(max(780, screenRect.height * 0.9), 1020)
        let frame = NSRect(
            x: screenRect.midX - w / 2,
            y: screenRect.midY - h / 2,
            width: w,
            height: h
        )

        window = NSWindow(
            contentRect: frame,
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "紫微飞星工作台 · 梁派飞星紫微斗数确定性专家系统 v1.0.0"
        window.minSize = NSSize(width: 1024, height: 680)
        window.delegate = self

        let config = WKWebViewConfiguration()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.add(self, name: "ziweiSaveFile")
        webView = WKWebView(frame: window.contentView!.bounds, configuration: config)
        webView.autoresizingMask = [.width, .height]
        webView.uiDelegate = self
        window.contentView?.addSubview(webView)

        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        webView.load(URLRequest(url: serverURL))
    }

    private func setupMainMenu() {
        let mainMenu = NSMenu()

        // 应用菜单
        let appMenuItem = NSMenuItem()
        mainMenu.addItem(appMenuItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "退出 紫微飞星工作台", action: #selector(quitApp), keyEquivalent: "q")
        appMenuItem.submenu = appMenu

        // 编辑菜单（支持输入框复制粘贴全选）
        let editMenuItem = NSMenuItem()
        mainMenu.addItem(editMenuItem)
        let editMenu = NSMenu(title: "编辑")
        editMenu.addItem(withTitle: "撤销", action: Selector(("undo:")), keyEquivalent: "z")
        editMenu.addItem(withTitle: "剪切", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "复制", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "粘贴", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "全选", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editMenuItem.submenu = editMenu

        // 视图菜单
        let viewMenuItem = NSMenuItem()
        mainMenu.addItem(viewMenuItem)
        let viewMenu = NSMenu(title: "视图")
        viewMenu.addItem(withTitle: "刷新工作台", action: #selector(reloadPage), keyEquivalent: "r")
        viewMenu.addItem(withTitle: "关闭窗口", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        viewMenuItem.submenu = viewMenu

        NSApp.mainMenu = mainMenu
    }

    @objc private func reloadPage() {
        webView.reload()
    }

    @objc private func quitApp() {
        sendBackendQuit()
        NSApp.terminate(nil)
    }

    func windowWillClose(_ notification: Notification) {
        sendBackendQuit()
        NSApp.terminate(nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        sendBackendQuit()
    }

    private func sendBackendQuit() {
        if quitSent { return }
        quitSent = true
        guard let quitURL = URL(string: "/workbench/quit", relativeTo: serverURL) else { return }
        var req = URLRequest(url: quitURL)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = Data("{}".utf8)
        req.timeoutInterval = 1.5
        let sem = DispatchSemaphore(value: 0)
        URLSession.shared.dataTask(with: req) { _, _, _ in
            sem.signal()
        }.resume()
        _ = sem.wait(timeout: .now() + 1.5)
    }
}

let args = CommandLine.arguments
guard args.count >= 2,
      let targetURL = URL(string: args[1]),
      let host = targetURL.host,
      (host == "127.0.0.1" || host == "localhost") else {
    fputs("Usage: ZiweiDesktopUI http://127.0.0.1:<port>\n", stderr)
    exit(2)
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate(serverURL: targetURL)
app.delegate = delegate
app.run()

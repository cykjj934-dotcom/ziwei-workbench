"""macOS Apple Silicon 桌面工作台入口：优先拉起内置原生 WebKit 窗口 ZiweiDesktopUI，支持无头测试模式。"""
from contextlib import redirect_stderr, redirect_stdout
import fcntl
import logging
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time
from urllib.request import ProxyHandler, Request, build_opener
import webbrowser

from ziwei_e.api import serve
from ziwei_e.constants import ENGINE_VERSION
from ziwei_e.horizon import DEFAULT_ROOT


def _probe_running_version(url: str) -> str | None:
    try:
        opener = build_opener(ProxyHandler({}))
        with opener.open(f"{url}/health", timeout=1.2) as resp:
            import json
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("version") or "")
    except Exception:
        return None


def _request_quit(url: str) -> None:
    try:
        opener = build_opener(ProxyHandler({}))
        req = Request(f"{url}/workbench/quit", b"{}", {"Content-Type": "application/json"})
        opener.open(req, timeout=1.5).read()
    except Exception:
        pass


def _find_native_ui_binary() -> Path | None:
    exe_dir = Path(sys.executable).resolve().parent
    candidates = [
        exe_dir / "ZiweiDesktopUI",
        Path(__file__).resolve().parent / "ZiweiDesktopUI",
    ]
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def _launch_ui_window(url: str) -> None:
    if os.environ.get("ZIWEI_USE_SYSTEM_BROWSER") == "1":
        webbrowser.open(url)
        return
    ui_bin = _find_native_ui_binary()
    if ui_bin is None:
        webbrowser.open(url)
        return

    def _watch_ui() -> None:
        try:
            proc = subprocess.Popen([str(ui_bin), url])
            proc.wait()
        except Exception:
            logging.exception("原生窗口进程异常，回退至系统浏览器")
            webbrowser.open(url)
            return
        # 原生窗口关闭后确保本地服务优雅退出
        try:
            opener = build_opener(ProxyHandler({}))
            req = Request(f"{url}/workbench/quit", b"{}", {"Content-Type": "application/json"})
            opener.open(req, timeout=1.5).read()
        except Exception:
            pass

    Thread(target=_watch_ui, daemon=True).start()


def main():
    root = Path(os.environ.get("ZIWEI_WORKSPACE", DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    address = root / "address"
    open_ui = os.environ.get("ZIWEI_NO_BROWSER") != "1"
    with (root / "app.lock").open("a") as lock:
        acquired = False
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except BlockingIOError:
            existing_url = ""
            for _ in range(20):
                if address.is_file():
                    u = address.read_text().strip()
                    if u.startswith("http://127.0.0.1:"):
                        existing_url = u
                        break
                time.sleep(0.05)
            # 若旧版后台（如 0.12.0）占用了锁，自动请求其退出并接管为最新 v1.0.0 原生窗口
            if existing_url and _probe_running_version(existing_url) == ENGINE_VERSION:
                if open_ui:
                    _launch_ui_window(existing_url)
                return
            if existing_url:
                _request_quit(existing_url)
            for _ in range(30):
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except BlockingIOError:
                    time.sleep(0.1)
            if not acquired:
                return

        address.unlink(missing_ok=True)

        def ready(url):
            temporary = address.with_suffix(".tmp")
            temporary.write_text(url + "\n")
            temporary.replace(address)
            if open_ui:
                _launch_ui_window(url)

        log_path = root / "workbench.log"
        log_path.touch(mode=0o600, exist_ok=True)
        with log_path.open("a", buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
            logging.basicConfig(stream=log, level=logging.INFO)
            try:
                serve(port=int(os.environ.get("ZIWEI_PORT", "0")), root=root,
                      open_browser=False, on_ready=ready)
            except Exception:
                logging.exception("启动失败")
                raise
            finally:
                address.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

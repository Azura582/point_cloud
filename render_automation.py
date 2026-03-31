from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Optional

SPLAT_URL = "https://antimatter15.com/splat/"

SYSTEM_BROWSER_CANDIDATES = [
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium-browser",
    "/usr/bin/chromium",
]


def _launch_browser(playwright):
    launch_errors: list[str] = []

    # 1) 优先尝试 Playwright 自带浏览器（需要 playwright install）
    try:
        return playwright.chromium.launch(headless=False)
    except Exception as e:
        launch_errors.append(f"bundled chromium failed: {e}")

    # 2) 尝试系统 channel
    for channel in ["chrome", "chromium", "msedge"]:
        try:
            return playwright.chromium.launch(headless=False, channel=channel)
        except Exception as e:
            launch_errors.append(f"channel={channel} failed: {e}")

    # 3) 尝试系统可执行路径
    for path in SYSTEM_BROWSER_CANDIDATES:
        p = Path(path)
        if not p.exists():
            continue
        try:
            return playwright.chromium.launch(headless=False, executable_path=str(p))
        except Exception as e:
            launch_errors.append(f"executable_path={path} failed: {e}")

    raise RuntimeError("; ".join(launch_errors))


def _inject_by_input(page, file_path: Path) -> bool:
    selectors = [
        "input[type='file']",
        "input[type=file]",
        "#file",
        "[accept*='.splat']",
    ]
    for sel in selectors:
        try:
            locator = page.locator(sel)
            count = locator.count()
            if count > 0:
                locator.first.set_input_files(str(file_path))
                print(f"[INFO] 已通过 {sel} 自动注入文件。")
                return True
        except Exception:
            continue
    return False


def _inject_by_filechooser(page, file_path: Path) -> bool:
    try:
        with page.expect_file_chooser(timeout=5000) as fc_info:
            page.mouse.click(320, 220)
        chooser = fc_info.value
        chooser.set_files(str(file_path))
        print("[INFO] 已通过 file chooser 自动注入文件。")
        return True
    except Exception:
        return False


def _inject_by_dragdrop_js(page, file_path: Path) -> bool:
    """通过页面内 JS 构造 DataTransfer + drop 事件，模拟拖拽文件。"""
    if file_path.stat().st_size > 24 * 1024 * 1024:
        return False
    try:
        page.evaluate(
            """
            async ({ fileName, mime, dataHex }) => {
              const hexToBytes = (hex) => {
                const arr = new Uint8Array(hex.length / 2);
                for (let i = 0; i < arr.length; i++) {
                  arr[i] = parseInt(hex.substr(i * 2, 2), 16);
                }
                return arr;
              };

              const bytes = hexToBytes(dataHex);
              const file = new File([bytes], fileName, { type: mime || 'application/octet-stream' });
              const dt = new DataTransfer();
              dt.items.add(file);

              const targets = [
                document.querySelector('canvas'),
                document.querySelector('[id*=drop]'),
                document.body,
              ].filter(Boolean);

              for (const el of targets) {
                ['dragenter', 'dragover', 'drop'].forEach((type) => {
                  const evt = new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt });
                  el.dispatchEvent(evt);
                });
              }
            }
            """,
            {
                "fileName": file_path.name,
                "mime": "application/octet-stream",
                "dataHex": file_path.read_bytes().hex(),
            },
        )
        print("[INFO] 已通过 drag/drop 事件自动注入文件。")
        return True
    except Exception:
        return False


def run_render_upload(file_path: Path) -> int:
    if not file_path.exists():
        print(f"[ERROR] 文件不存在: {file_path}")
        return 1

    try:
        sync_api = importlib.import_module("playwright.sync_api")
        sync_playwright = sync_api.sync_playwright
    except Exception as e:
        print("[ERROR] 未安装 playwright，请先安装依赖并执行浏览器安装。")
        print(f"        详细信息: {e}")
        return 2

    with sync_playwright() as p:
        try:
            browser = _launch_browser(p)
        except Exception as e:
            print("[ERROR] 无法启动浏览器。")
            print(f"        详细信息: {e}")
            print("        如果你没有系统 Chrome/Chromium，请执行: playwright install chromium")
            return 4

        page = browser.new_page()
        page.goto(SPLAT_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(800)

        injected = (
            _inject_by_input(page, file_path)
            or _inject_by_filechooser(page, file_path)
            or _inject_by_dragdrop_js(page, file_path)
        )

        if injected:
            print("[INFO] 自动上传步骤已执行，渲染将由网页自行完成。")
            page.wait_for_timeout(180000)
            browser.close()
            return 0

        print("[ERROR] 自动上传失败，网站结构可能已变化。")
        print(f"        请手动打开 {SPLAT_URL} 并拖入文件: {file_path}")
        browser.close()
        return 3


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto upload file to splat render website")
    parser.add_argument("--file", required=True, help="Path to .ply / .splat file")
    args = parser.parse_args()

    code = run_render_upload(Path(args.file).resolve())
    sys.exit(code)


if __name__ == "__main__":
    main()

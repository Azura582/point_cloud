from __future__ import annotations

import argparse
import sys
import importlib
from pathlib import Path

SPLAT_URL = "https://antimatter15.com/splat/"


def run_auto_upload(file_path: Path) -> int:
    if not file_path.exists():
        print(f"[ERROR] 文件不存在: {file_path}")
        return 1

    try:
        sync_api = importlib.import_module("playwright.sync_api")
        sync_playwright = sync_api.sync_playwright
        PlaywrightTimeoutError = sync_api.TimeoutError
    except Exception as e:
        print("[ERROR] 缺少 playwright 依赖，或浏览器未安装。")
        print(f"        详细信息: {e}")
        print("        请先安装并执行: playwright install chromium")
        return 2

    print("[INFO] 启动 Chromium 自动化...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(SPLAT_URL, wait_until="domcontentloaded")

        try:
            file_input = page.locator("input[type='file']").first
            file_input.set_input_files(str(file_path))
            print("[INFO] 已自动注入文件，剩余渲染由网站处理。")
            print("[INFO] 浏览器将保持打开，请手动查看结果。")
            page.wait_for_timeout(120000)
            browser.close()
            return 0
        except PlaywrightTimeoutError:
            print("[WARN] 网站加载超时，请稍后重试。")
            browser.close()
            return 3
        except Exception as e:
            print("[WARN] 自动上传失败（网站结构可能变化）。")
            print(f"       错误: {e}")
            print(f"       请手动打开: {SPLAT_URL} 并拖拽文件 {file_path}")
            browser.close()
            return 4


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-upload point cloud to antimatter15 splat site")
    parser.add_argument("--file", required=True, help="Path to .ply/.splat file")
    args = parser.parse_args()

    code = run_auto_upload(Path(args.file).resolve())
    sys.exit(code)


if __name__ == "__main__":
    main()

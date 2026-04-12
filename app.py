from __future__ import annotations

import os
import sys
import uuid
import subprocess
import time
import socket
from urllib.parse import quote
from pathlib import Path
from typing import Optional

from flask import Flask, jsonify, render_template, request, send_from_directory, make_response
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

FRONTEND_DIST = BASE_DIR / "static" / "dist"
FRONTEND_MANIFEST = FRONTEND_DIST / ".vite" / "manifest.json"

POINT_VIEWER_PORT = int(os.environ.get("POINT_VIEWER_PORT", "8080"))
WEB_PORT = int(os.environ.get("WEB_PORT", "5000"))
SPLAT_URL = "https://antimatter15.com/splat/"

ALLOWED_EXTS = {".ply", ".splat"}

app = Flask(__name__)

viewer_process: Optional[subprocess.Popen] = None
last_uploaded_file: Optional[Path] = None
viewer_last_error: Optional[str] = None


def _is_allowed(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTS


def _terminate_viewer() -> None:
    global viewer_process
    if viewer_process and viewer_process.poll() is None:
        viewer_process.terminate()
        try:
            viewer_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            viewer_process.kill()
    viewer_process = None


def _wait_for_port(host: str, port: int, timeout_sec: float = 20.0, interval_sec: float = 0.2) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(interval_sec)
            if sock.connect_ex((host, port)) == 0:
                return True
        time.sleep(interval_sec)
    return False


def _corsify_response(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "*"
    resp.headers["Access-Control-Allow-Private-Network"] = "true"
    return resp


def _load_vite_manifest():
    try:
        if FRONTEND_MANIFEST.exists():
            import json

            return json.loads(FRONTEND_MANIFEST.read_text(encoding="utf-8"))
    except Exception:
        return None
    return None


@app.route("/")
def index():
    # 前端页面已迁移到 templates/index.html，直接渲染
    return render_template("index.html")


@app.route("/scan")
def scan():
    # 兼容旧入口
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload_file():
    global last_uploaded_file

    if "file" not in request.files:
        return jsonify({"ok": False, "error": "缺少 file 字段"}), 400

    f = request.files["file"]
    if not f.filename:
        return jsonify({"ok": False, "error": "未选择文件"}), 400

    if not _is_allowed(f.filename):
        return jsonify({"ok": False, "error": "仅支持 .ply / .splat 文件"}), 400

    ext = Path(f.filename).suffix.lower()
    safe_name = secure_filename(Path(f.filename).stem)
    final_name = f"{safe_name}_{uuid.uuid4().hex[:8]}{ext}"
    save_path = UPLOAD_DIR / final_name
    f.save(save_path)
    last_uploaded_file = save_path

    return jsonify({
        "ok": True,
        "filename": final_name,
        "path": str(save_path),
    })


@app.route("/files/<path:filename>", methods=["GET", "OPTIONS"])
def serve_uploaded_file(filename: str):
    # 供 https://antimatter15.com/splat/?url=... 拉取本地文件
    if request.method == "OPTIONS":
        return _corsify_response(make_response("", 204))

    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        return _corsify_response(make_response("Not Found", 404))

    resp = make_response(send_from_directory(str(UPLOAD_DIR), filename, as_attachment=False))
    resp.headers["Cache-Control"] = "no-store"
    return _corsify_response(resp)


@app.route("/api/point-mode/start", methods=["POST"])
def start_point_mode():
    global viewer_process, viewer_last_error

    if last_uploaded_file is None or not last_uploaded_file.exists():
        return jsonify({"ok": False, "error": "请先上传点云文件"}), 400

    _terminate_viewer()
    viewer_last_error = None

    backup_script = BASE_DIR / "backup.py"
    cmd = [
        sys.executable,
        str(backup_script),
        str(last_uploaded_file),
        "--port",
        str(POINT_VIEWER_PORT),
    ]

    viewer_process = subprocess.Popen(
        cmd,
        cwd=str(BASE_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )

    time.sleep(0.3)
    if viewer_process.poll() is not None:
        err_text = ""
        if viewer_process.stderr is not None:
            err_text = viewer_process.stderr.read() or ""
        viewer_last_error = (err_text.strip()[:2000] if err_text.strip() else "viewer 启动后立刻退出")
        return jsonify({
            "ok": False,
            "error": "点云模式启动失败",
            "details": viewer_last_error,
        }), 500

    if not _wait_for_port("127.0.0.1", POINT_VIEWER_PORT, timeout_sec=25.0, interval_sec=0.25):
        _terminate_viewer()
        viewer_last_error = "viewer 启动超时，端口未就绪"
        return jsonify({
            "ok": False,
            "error": "点云模式启动超时",
            "details": viewer_last_error,
        }), 504

    return jsonify({
        "ok": True,
        "viewer_url": f"http://localhost:{POINT_VIEWER_PORT}",
        "file": str(last_uploaded_file),
    })


@app.route("/api/render-mode/start", methods=["POST"])
def start_render_mode():
    if last_uploaded_file is None or not last_uploaded_file.exists():
        return jsonify({"ok": False, "error": "请先上传点云文件"}), 400

    file_url = f"http://127.0.0.1:{WEB_PORT}/files/{last_uploaded_file.name}"
    render_url = f"{SPLAT_URL}?url={quote(file_url, safe='')}"

    return jsonify({
        "ok": True,
        "message": "已生成自动加载链接并准备跳转",
        "render_url": render_url,
        "file_url": file_url,
        "file": str(last_uploaded_file),
    })


@app.route("/api/status", methods=["GET"])
def status():
    viewer_running = viewer_process is not None and viewer_process.poll() is None
    return jsonify({
        "ok": True,
        "last_file": str(last_uploaded_file) if last_uploaded_file else None,
        "viewer_running": viewer_running,
        "viewer_error": viewer_last_error,
        "viewer_url": f"http://localhost:{POINT_VIEWER_PORT}",
        "splat_url": SPLAT_URL,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=WEB_PORT, debug=True)

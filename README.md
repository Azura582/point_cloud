# 点云双模式网站（纯点云 + 真实渲染）

这个项目提供一个本地 Web 页面，支持：

1. 上传点云文件（`.ply` / `.splat`）
2. 点云模式：调用 `backup.py` 启动本地 `viser`，并跳转到独立 viewer 页面
3. 渲染模式：通过 `?url=` 自动把上传文件交给 https://antimatter15.com/splat/ 加载
渲染模式使用开源项目 WebGL 3D Gaussian Splat Viewer 
参考源码：https://github.com/antimatter15/splat.git
作者：Kevin Kwok.

## 安装

```bash
conda create -n plyshow python = 3.11
conda activate plyshow
pip install -r requirements.txt
```

## 运行

```bash
python app.py
```

打开浏览器访问：

- `http://localhost:5000`（主页面）
- `http://localhost:8080`（点云 viewer，由页面按钮启动后可访问）

## 使用说明

1. 在主页面上传 `.ply` 或 `.splat`
2. 点击 **点云模式**
   - 自动在新标签页打开 viewer
   - 支持 `.ply` 和 `.splat`（`.splat` 按纯点云方式解析显示）
3. 点击 **渲染模式**
   - 打开渲染点云界面
   - 若浏览器策略拦截跨域读取本地地址，会自动回退为手动打开网站


## 可选环境变量

- `WEB_PORT`：主页面端口（默认 `5000`）
- `POINT_VIEWER_PORT`：点云 viewer 端口（默认 `8080`）

## 浏览器兼容性

- 推荐：最新版 **Chrome / Edge**
- Firefox：多数功能可用，但在渲染模式场景下，可能出现策略拦截
- Safari：兼容性最不稳定，建议优先用 Chrome/Edge


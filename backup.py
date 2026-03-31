import numpy as np
import viser
import time
import argparse
from pathlib import Path


def _sigmoid_np(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))

def load_gaussian_ply(ply_path: str):
    """加载 3DGS 训练好的 .ply 文件"""
    from plyfile import PlyData
    plydata = PlyData.read(ply_path)
    v = plydata['vertex']
    means = np.stack([v['x'], v['y'], v['z']], axis=-1).astype(np.float32)

    # 不透明度（logit 空间），没有时给默认值
    if "opacity" in v.data.dtype.names:
        opacities = np.asarray(v['opacity'], dtype=np.float32).reshape(-1, 1)
    else:
        opacities = np.ones((means.shape[0], 1), dtype=np.float32)

    # 球谐系数（DC 分量），没有时尝试使用 rgb，否则默认白色
    if all(name in v.data.dtype.names for name in ["f_dc_0", "f_dc_1", "f_dc_2"]):
        features_dc = np.stack([v['f_dc_0'], v['f_dc_1'], v['f_dc_2']], axis=-1).astype(np.float32)
    elif all(name in v.data.dtype.names for name in ["red", "green", "blue"]):
        rgb = np.stack([v['red'], v['green'], v['blue']], axis=-1).astype(np.float32) / 255.0
        features_dc = (rgb - 0.5) / 0.2820948
    else:
        features_dc = np.zeros((means.shape[0], 3), dtype=np.float32)

    colors_np = (_sigmoid_np(opacities) * features_dc * 0.2820948 + 0.5)
    colors_np = np.clip(colors_np, 0.0, 1.0)
    colors_u8 = (colors_np * 255).astype(np.uint8)

    return means, colors_u8


def load_splat_file(splat_path: str):
    """加载 antimatter15 splat 二进制格式（每点 32 bytes）"""
    splat_dtype = np.dtype([
        ("x", "<f4"),
        ("y", "<f4"),
        ("z", "<f4"),
        ("scale_0", "<f4"),
        ("scale_1", "<f4"),
        ("scale_2", "<f4"),
        ("r", "u1"),
        ("g", "u1"),
        ("b", "u1"),
        ("a", "u1"),
        ("rot_0", "u1"),
        ("rot_1", "u1"),
        ("rot_2", "u1"),
        ("rot_3", "u1"),
    ])

    file_size = Path(splat_path).stat().st_size
    if file_size == 0 or file_size % splat_dtype.itemsize != 0:
        raise ValueError("无效的 .splat 文件：大小不是 32-byte 记录的整数倍")

    data = np.fromfile(splat_path, dtype=splat_dtype)
    means = np.stack([data["x"], data["y"], data["z"]], axis=-1).astype(np.float32)

    rgb = np.stack([data["r"], data["g"], data["b"]], axis=-1).astype(np.float32)
    alpha = data["a"].astype(np.float32).reshape(-1, 1) / 255.0
    colors_np = np.clip((rgb / 255.0) * alpha + (1.0 - alpha) * 0.12, 0.0, 1.0)
    colors_u8 = (colors_np * 255).astype(np.uint8)

    return means, colors_u8


def load_point_cloud_data(path: str):
    ext = Path(path).suffix.lower()
    if ext == ".ply":
        return load_gaussian_ply(path)
    if ext == ".splat":
        return load_splat_file(path)
    raise ValueError(f"不支持的文件格式: {ext}")


def launch_viewer(point_cloud_path: str, port: int = 8080):
    # 先启动服务，避免大文件加载期间端口不可访问
    server = viser.ViserServer(port=port)
    print(f"Viewer running at: http://localhost:{port}")
    print(f"Loading file: {point_cloud_path}")

    means, colors_u8 = load_point_cloud_data(point_cloud_path)

    server.scene.add_point_cloud(
        name="/gaussians",
        points=means,
        colors=colors_u8,
        point_size=0.005,
    )

    print(f"Loaded points: {means.shape[0]}")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
def main():
    parser = argparse.ArgumentParser(description="Launch viser point cloud viewer")
    parser.add_argument("point_cloud_path", type=str, help="Path to .ply or .splat file")
    parser.add_argument("--port", type=int, default=8080, help="Port for viser server")
    args = parser.parse_args()
    launch_viewer(args.point_cloud_path, args.port)


if __name__ == "__main__":
    main()

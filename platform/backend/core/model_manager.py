"""
VoxCPM Platform - Model Manager
自动下载和管理模型文件
"""
import os
import sys
import json
import time
from pathlib import Path
from typing import Optional

PLATFORM_ROOT = Path(__file__).parent.parent.parent
MODELS_DIR = PLATFORM_ROOT / "data" / "models"

# 模型配置
MODEL_CONFIGS = {
    "openbmb/VoxCPM2": {
        "name": "VoxCPM2 (2B)",
        "size_gb": 8.0,
        "description": "最新版本，20亿参数，支持30种语言+9种方言",
        "hf_repo": "openbmb/VoxCPM2",
        "modelscope_id": "OpenBMB/VoxCPM2",
        "config_file": "config.json",
    },
    "openbmb/VoxCPM1.5": {
        "name": "VoxCPM1.5 (1.5B)",
        "size_gb": 5.0,
        "description": "1.5B参数版本，适合中等配置",
        "hf_repo": "openbmb/VoxCPM1.5",
        "modelscope_id": "OpenBMB/VoxCPM1.5",
        "config_file": "config.json",
    },
}


def get_local_model_path(model_id: str) -> Optional[str]:
    """检查模型是否已本地下载"""
    # 检查平台data/models目录
    safe_name = model_id.replace("/", "__")
    local_path = MODELS_DIR / safe_name
    if (local_path / "config.json").exists():
        return str(local_path)

    # 检查VoxCPM项目内部models目录
    voxcpm_models = PLATFORM_ROOT.parent / "VoxCPM" / "models" / safe_name
    if (voxcpm_models / "config.json").exists():
        return str(voxcpm_models)

    # 检查HuggingFace缓存
    try:
        from huggingface_hub import try_to_load_from_cache
        cached = try_to_load_from_cache(model_id, "config.json")
        if cached and cached is not os.path.dirname(str(cached)):
            parent = Path(cached).parent
            if (parent / "config.json").exists():
                return str(parent)
    except Exception:
        pass

    return None


def download_model(
    model_id: str = "openbmb/VoxCPM2",
    use_mirror: bool = True,
    progress_callback=None,
) -> str:
    """下载模型，支持断点续传和国内镜像加速"""
    existing = get_local_model_path(model_id)
    if existing:
        print(f"模型已存在: {existing}")
        return existing

    safe_name = model_id.replace("/", "__")
    local_path = MODELS_DIR / safe_name
    local_path.mkdir(parents=True, exist_ok=True)

    print(f"正在下载模型: {model_id}")
    print(f"目标路径: {local_path}")

    # 设置镜像
    if use_mirror:
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

    try:
        from huggingface_hub import snapshot_download

        snapshot_download(
            repo_id=model_id,
            local_dir=str(local_path),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        print(f"模型下载完成: {local_path}")
        return str(local_path)

    except Exception as e:
        print(f"HuggingFace下载失败: {e}")
        print("尝试使用ModelScope...")

        try:
            from modelscope import snapshot_download as ms_download

            config = MODEL_CONFIGS.get(model_id, {})
            ms_id = config.get("modelscope_id", model_id)

            ms_download(
                ms_id,
                cache_dir=str(MODELS_DIR),
            )
            print(f"ModelScope下载完成")
            return str(local_path)

        except Exception as e2:
            print(f"ModelScope下载也失败: {e2}")
            raise RuntimeError(
                f"模型下载失败。请手动下载模型到: {local_path}\n"
                f"HuggingFace: https://huggingface.co/{model_id}\n"
                f"ModelScope: https://modelscope.cn/models/{model_id}"
            )


def list_available_models() -> list:
    """列出可用模型及下载状态"""
    result = []
    for model_id, config in MODEL_CONFIGS.items():
        local_path = get_local_model_path(model_id)
        result.append({
            "id": model_id,
            "name": config["name"],
            "description": config["description"],
            "size_gb": config["size_gb"],
            "downloaded": local_path is not None,
            "local_path": local_path,
        })
    return result

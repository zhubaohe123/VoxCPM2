"""
VoxCPM Platform - Hardware Detection Module
自动检测用户硬件配置，推荐最优模型和推理方案
"""
import platform
import json
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class HardwareInfo:
    """硬件信息检测结果"""
    os_type: str  # windows, linux, macos
    os_version: str
    arch: str  # x86_64, arm64
    cpu_brand: str
    cpu_cores_physical: int
    cpu_cores_logical: int
    ram_gb: float
    gpu_type: str  # nvidia, amd, intel, apple_silicon, none
    gpu_name: str
    vram_gb: float
    cuda_available: bool
    cuda_version: str
    mps_available: bool
    openvino_available: bool
    recommended_model: str  # 0.5b, 1.5b, 2b
    recommended_device: str  # cuda, mps, cpu
    recommended_quantization: str  # none, int8, int4
    recommended_backend: str  # nano-vllm, pytorch, openvino
    estimated_rtf: float
    optimization_notes: list

    def to_dict(self):
        return asdict(self)

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


def _detect_cpu_info():
    """检测CPU信息"""
    import multiprocessing
    try:
        import cpuinfo
        info = cpuinfo.get_cpu_info()
        brand = info.get("brand_raw", "Unknown CPU")
    except ImportError:
        brand = platform.processor() or "Unknown CPU"

    return {
        "brand": brand,
        "physical_cores": multiprocessing.cpu_count() // 2 or multiprocessing.cpu_count(),
        "logical_cores": multiprocessing.cpu_count(),
    }


def _detect_ram_gb():
    """检测内存大小(GB)"""
    try:
        import psutil
        return round(psutil.virtual_memory().total / (1024**3), 1)
    except ImportError:
        return 8.0  # 默认假设8GB


def _detect_gpu():
    """检测GPU信息"""
    gpu_info = {
        "type": "none",
        "name": "无独立显卡",
        "vram_gb": 0.0,
        "cuda_available": False,
        "cuda_version": "",
    }

    # 检测 NVIDIA GPU
    try:
        import torch
        if torch.cuda.is_available():
            gpu_info["cuda_available"] = True
            gpu_info["cuda_version"] = torch.version.cuda or ""
            gpu_info["type"] = "nvidia"
            gpu_info["name"] = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            gpu_info["vram_gb"] = round(props.total_mem / (1024**3), 1) if hasattr(props, 'total_mem') else round(props.total_memory / (1024**3), 1)
            return gpu_info
    except Exception:
        pass

    # 检测 Apple Silicon MPS
    try:
        import torch
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            gpu_info["type"] = "apple_silicon"
            gpu_info["name"] = "Apple Silicon (MPS)"
            gpu_info["mps_available"] = True
            return gpu_info
    except Exception:
        pass

    # 检测 Intel GPU (OpenVINO)
    try:
        import openvino as ov
        core = ov.Core()
        devices = core.available_devices
        for dev in devices:
            if "GPU" in dev:
                gpu_info["type"] = "intel"
                gpu_info["name"] = f"Intel GPU ({dev})"
                return gpu_info
    except Exception:
        pass

    return gpu_info


def _check_openvino():
    """检查OpenVINO是否可用"""
    try:
        import openvino as ov
        return True
    except ImportError:
        return False


def _check_mps():
    """检查Apple MPS是否可用"""
    try:
        import torch
        return hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    except Exception:
        return False


def _recommend_config(hw: dict) -> dict:
    """根据硬件配置推荐最优方案"""
    notes = []
    ram = hw["ram_gb"]
    vram = hw["vram_gb"]
    gpu_type = hw["gpu_type"]

    # 默认值
    model = "0.5b"
    device = "cpu"
    quantization = "int8"
    backend = "pytorch"
    rtf = 1.5

    if gpu_type == "nvidia" and hw["cuda_available"]:
        device = "cuda"
        gpu_name = hw['gpu_name']
        if not gpu_name.startswith("NVIDIA"):
            gpu_name = f"NVIDIA {gpu_name}"
            
        if vram >= 12:
            model = "2b"
            quantization = "none"
            backend = "nano-vllm"
            rtf = 0.15
            notes.append(f"{gpu_name} 显存充足({vram}GB)，推荐2B模型+FP16精度")
        elif vram >= 8:
            model = "2b"
            quantization = "int8"
            backend = "nano-vllm"
            rtf = 0.25
            notes.append(f"{gpu_name} 显存{vram}GB，推荐2B模型+INT8量化")
        elif vram >= 5:
            model = "0.5b"
            quantization = "none"
            backend = "pytorch"
            rtf = 0.4
            notes.append(f"{gpu_name} 显存{vram}GB，推荐0.5B模型")
        else:
            model = "0.5b"
            quantization = "int8"
            device = "cpu"
            backend = "pytorch"
            rtf = 1.0
            notes.append(f"{gpu_name} 显存不足({vram}GB)，回退到CPU运行")

    elif gpu_type == "apple_silicon":
        device = "mps"
        if ram >= 24:
            model = "2b"
            quantization = "none"
            backend = "pytorch"
            rtf = 0.4
            notes.append(f"Apple Silicon 统一内存{ram}GB，推荐2B模型+MPS加速")
        elif ram >= 16:
            model = "1.5b"
            quantization = "none"
            backend = "pytorch"
            rtf = 0.5
            notes.append(f"Apple Silicon 统一内存{ram}GB，推荐1.5B模型")
        else:
            model = "0.5b"
            quantization = "int8"
            backend = "pytorch"
            rtf = 0.8
            notes.append(f"Apple Silicon 统一内存{ram}GB较低，推荐0.5B量化模型")

    elif gpu_type == "intel" and hw.get("openvino_available"):
        device = "cpu"
        backend = "openvino"
        if ram >= 16:
            model = "2b"
            quantization = "int8"
            rtf = 0.6
            notes.append("Intel硬件+OpenVINO优化，推荐2B模型INT8量化")
        elif ram >= 8:
            model = "1.5b"
            quantization = "int8"
            rtf = 0.8
            notes.append("Intel硬件+OpenVINO优化，推荐1.5B模型INT8量化")
        else:
            model = "0.5b"
            quantization = "int8"
            rtf = 1.2
            notes.append("内存较低，推荐0.5B量化模型")

    else:
        # 纯CPU
        device = "cpu"
        backend = "pytorch"
        if ram >= 16:
            model = "1.5b"
            quantization = "int8"
            rtf = 0.8
            notes.append(f"CPU模式，内存{ram}GB，推荐1.5B模型INT8量化")
        elif ram >= 8:
            model = "0.5b"
            quantization = "int8"
            rtf = 1.0
            notes.append(f"CPU模式，内存{ram}GB，推荐0.5B模型INT8量化")
        else:
            model = "0.5b"
            quantization = "int8"
            rtf = 2.0
            notes.append(f"内存较低({ram}GB)，推荐0.5B小模型，性能可能受限")

    return {
        "recommended_model": model,
        "recommended_device": device,
        "recommended_quantization": quantization,
        "recommended_backend": backend,
        "estimated_rtf": rtf,
        "optimization_notes": notes,
    }


def detect_hardware() -> HardwareInfo:
    """执行完整的硬件检测并返回推荐配置"""
    cpu = _detect_cpu_info()
    gpu = _detect_gpu()
    ram = _detect_ram_gb()
    gpu["mps_available"] = _check_mps()
    gpu["openvino_available"] = _check_openvino()

    os_type = platform.system().lower()
    if os_type == "darwin":
        os_type = "macos"

    rec = _recommend_config({
        "ram_gb": ram,
        "vram_gb": gpu["vram_gb"],
        "gpu_type": gpu["type"],
        "gpu_name": gpu["name"],
        "cuda_available": gpu["cuda_available"],
        "openvino_available": gpu["openvino_available"],
    })

    return HardwareInfo(
        os_type=os_type,
        os_version=platform.version(),
        arch=platform.machine(),
        cpu_brand=cpu["brand"],
        cpu_cores_physical=cpu["physical_cores"],
        cpu_cores_logical=cpu["logical_cores"],
        ram_gb=ram,
        gpu_type=gpu["type"],
        gpu_name=gpu["name"],
        vram_gb=gpu["vram_gb"],
        cuda_available=gpu["cuda_available"],
        cuda_version=gpu.get("cuda_version", ""),
        mps_available=gpu.get("mps_available", False),
        openvino_available=gpu.get("openvino_available", False),
        **rec,
    )


if __name__ == "__main__":
    info = detect_hardware()
    print(info.to_json())

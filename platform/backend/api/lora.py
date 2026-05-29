"""
VoxCPM Platform - LoRA Fine-tuning API Routes
可视化 LoRA 微调接口
"""
import os
import sys
import json
import time
import subprocess
import threading
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel

router = APIRouter(prefix="/api/lora", tags=["lora"])

PLATFORM_ROOT = Path(__file__).parent.parent.parent
VOXCPM_DIR = PLATFORM_ROOT.parent / "VoxCPM"
LORA_DIR = PLATFORM_ROOT / "data" / "lora"
UPLOAD_DIR = PLATFORM_ROOT / "data" / "uploads"

LORA_DIR.mkdir(parents=True, exist_ok=True)

# 全局训练状态
_training_state = {
    "running": False,
    "task_id": None,
    "progress": 0,
    "log": "",
    "error": None,
    "output_dir": None,
}


class LoRATrainRequest(BaseModel):
    pretrained_path: str = "openbmb/VoxCPM2"
    lr: float = 1e-4
    max_iters: int = 2000
    batch_size: int = 4
    lora_rank: int = 8
    lora_alpha: int = 16
    save_interval: int = 500
    output_name: str = ""
    enable_lm: bool = True
    enable_dit: bool = True
    enable_proj: bool = False


class LoRAInferRequest(BaseModel):
    pretrained_path: str = "openbmb/VoxCPM2"
    lora_path: str = ""
    text: str = ""
    control: str = ""
    cfg_value: float = 2.0
    infer_steps: int = 10
    prompt_text: str = ""


@router.get("/status")
async def get_training_status():
    """获取训练状态"""
    return _training_state


@router.get("/checkpoints")
async def list_checkpoints():
    """列出已有的 LoRA 微调检查点"""
    checkpoints = []
    if LORA_DIR.exists():
        for d in sorted(LORA_DIR.iterdir()):
            if d.is_dir():
                ckpt_files = list(d.glob("*.pth")) + list(d.glob("*.ckpt"))
                if ckpt_files:
                    checkpoints.append({
                        "name": d.name,
                        "path": str(ckpt_files[-1]),  # 最新的检查点
                        "dir": str(d),
                        "created": os.path.getctime(str(d)),
                        "files": [f.name for f in ckpt_files],
                    })
    return {"checkpoints": checkpoints}


@router.post("/train")
async def start_training(
    background_tasks: BackgroundTasks,
    train_manifest: UploadFile = File(...),
    val_manifest: UploadFile = File(default=None),
    pretrained_path: str = Form(default="openbmb/VoxCPM2"),
    lr: float = Form(default=1e-4),
    max_iters: int = Form(default=2000),
    batch_size: int = Form(default=4),
    lora_rank: int = Form(default=8),
    lora_alpha: int = Form(default=16),
    save_interval: int = Form(default=500),
    output_name: str = Form(default=""),
    enable_lm: bool = Form(default=True),
    enable_dit: bool = Form(default=True),
):
    """启动 LoRA 微调训练"""
    global _training_state

    if _training_state["running"]:
        raise HTTPException(status_code=400, detail="已有训练任务在运行中")

    # 保存上传的训练数据清单
    timestamp = int(time.time())
    if output_name:
        output_name = os.path.basename(output_name)
    train_dir = LORA_DIR / (output_name or f"lora_{timestamp}")
    train_dir.mkdir(parents=True, exist_ok=True)

    train_content = await train_manifest.read()
    train_path = train_dir / "train.jsonl"
    train_path.write_bytes(train_content)

    val_path = None
    if val_manifest and val_manifest.filename:
        val_content = await val_manifest.read()
        val_path = train_dir / "val.jsonl"
        val_path.write_bytes(val_content)

    # 构建训练命令
    train_script = VOXCPM_DIR / "scripts" / "train_voxcpm_finetune.py"
    if not train_script.exists():
        raise HTTPException(status_code=500, detail="训练脚本不存在")

    cmd = [
        sys.executable, str(train_script),
        "--pretrained-path", pretrained_path,
        "--train-manifest", str(train_path),
        "--lr", str(lr),
        "--max-iters", str(max_iters),
        "--batch-size", str(batch_size),
        "--lora-rank", str(lora_rank),
        "--lora-alpha", str(lora_alpha),
        "--save-interval", str(save_interval),
        "--output-dir", str(train_dir),
    ]

    if val_path:
        cmd.extend(["--val-manifest", str(val_path)])
    if enable_lm:
        cmd.append("--enable-lm")
    if enable_dit:
        cmd.append("--enable-dit")

    # 后台启动训练
    _training_state = {
        "running": True,
        "progress": 0,
        "log": f"启动训练: {' '.join(cmd[:6])}...\n",
        "error": None,
        "output_dir": str(train_dir),
    }

    background_tasks.add_task(_run_training, cmd, str(train_dir))

    return {"status": "started", "output_dir": str(train_dir)}


def _run_training(cmd: list, output_dir: str):
    """后台执行训练"""
    global _training_state
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=str(VOXCPM_DIR),
        )
        _training_state["proc"] = proc

        for line in proc.stdout:
            _training_state["log"] += line
            # 解析进度
            if "iter" in line.lower() and "/" in line:
                try:
                    parts = line.split("iter")[-1].strip().split("/")
                    current = int(parts[0].strip().split()[-1])
                    total = int(parts[1].strip().split()[0])
                    _training_state["progress"] = int(current / total * 100)
                except Exception:
                    pass

        proc.wait()
        if proc.returncode == 0:
            _training_state["log"] += "\n训练完成！\n"
        else:
            _training_state["error"] = f"训练异常退出，返回码: {proc.returncode}"

    except Exception as e:
        _training_state["error"] = str(e)
    finally:
        _training_state["running"] = False


@router.post("/stop")
async def stop_training():
    """停止训练"""
    global _training_state
    if not _training_state["running"]:
        raise HTTPException(status_code=400, detail="没有正在运行的训练任务")
    
    if "proc" in _training_state and _training_state["proc"] is not None:
        _training_state["proc"].terminate()
        _training_state["proc"] = None
        
    _training_state["running"] = False
    _training_state["log"] += "\n用户手动停止训练\n"
    return {"status": "stopped"}


@router.delete("/checkpoints/{name}")
async def delete_checkpoint(name: str):
    """删除 LoRA 检查点"""
    import shutil
    target = LORA_DIR / name
    if target.exists():
        shutil.rmtree(target)
        return {"status": "ok"}
    raise HTTPException(status_code=404, detail="检查点不存在")

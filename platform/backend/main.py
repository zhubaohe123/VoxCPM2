"""
VoxCPM Platform - FastAPI Backend Server
本地语音合成平台后端API服务
"""
import os
import sys
import json
import time
import uuid
import asyncio
from pathlib import Path
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# 平台根目录
PLATFORM_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PLATFORM_ROOT))

from backend.core.hardware import detect_hardware, HardwareInfo
from backend.core.tts_engine import TTSEngine, TTSRequest, get_engine
from backend.db import database as db
from backend.core.model_manager import list_available_models, download_model, get_local_model_path
from backend.api.lora import router as lora_router


# ============ Models ============

class TTSRequestModel(BaseModel):
    text: str = Field(..., min_length=1, description="要合成的文本")
    control: str = Field("", description="音色/风格控制指令")
    cfg_value: float = Field(2.0, ge=0.1, le=10.0, description="CFG引导强度")
    dit_steps: int = Field(10, ge=1, le=50, description="扩散推理步数")
    normalize: bool = Field(False, description="是否文本规范化")
    denoise: bool = Field(False, description="是否降噪")
    speed: float = Field(1.0, ge=0.5, le=2.0, description="语速倍率")
    output_format: str = Field("wav", description="输出格式 wav/mp3")
    sample_rate: int = Field(48000, description="采样率")
    voice_preset_id: Optional[str] = Field(None, description="预设音色ID")
    reference_audio: Optional[str] = Field(None, description="参考音频路径(语音克隆)")


class VoicePresetModel(BaseModel):
    name: str
    description: str = ""
    preset_type: str = "designed"
    params: dict = {}
    reference_audio_path: Optional[str] = None


class TaskResponse(BaseModel):
    id: str
    status: str
    audio_url: Optional[str] = None
    duration_ms: int = 0
    rtf: float = 0
    processing_time_ms: int = 0


# ============ App ============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print("=== VoxCPM Platform 启动中... ===")

    # 初始化数据库
    db.init_db()

    # 硬件检测
    hw = detect_hardware()
    print(f"硬件: {hw.gpu_name} | 推荐模型: {hw.recommended_model} | 设备: {hw.recommended_device}")

    # 保存硬件信息到设置
    db.set_setting("hardware_info", hw.to_json())
    db.set_setting("recommended_device", hw.recommended_device)
    db.set_setting("recommended_model", hw.recommended_model)

    # 预加载模型（异步）
    try:
        get_engine(device=hw.recommended_device)
        print("=== 模型加载完成 ===")
    except Exception as e:
        print(f"模型加载失败: {e}")
        print("平台启动成功，但模型未加载，需要手动加载")

    yield

    print("=== VoxCPM Platform 关闭 ===")


app = FastAPI(
    title="VoxCPM Platform API",
    description="本地语音合成平台 - 所有数据处理均在本地完成",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS（局域网访问需要）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册子路由
app.include_router(lora_router)

# ============ 静态文件 ============
app.mount("/static", StaticFiles(directory=str(PLATFORM_ROOT / "frontend/static")), name="static")


# ============ 静态文件 ============

# 音频文件服务
AUDIO_DIR = PLATFORM_ROOT / "data" / "audio"
UPLOAD_DIR = PLATFORM_ROOT / "data" / "uploads"
FRONTEND_DIR = PLATFORM_ROOT / "frontend"

AUDIO_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ============ API Routes: 系统 ============

@app.get("/api/system/hardware")
async def get_hardware_info():
    """获取硬件检测信息"""
    hw = detect_hardware()
    return hw.to_dict()


@app.get("/api/system/status")
async def get_system_status():
    """获取系统状态"""
    hw_info = db.get_setting("hardware_info", "{}")
    engine = get_engine()
    return {
        "model_loaded": engine.is_loaded,
        "hardware": json.loads(hw_info),
        "tasks_pending": len(db.list_tasks(status="pending")),
        "audio_count": len(db.list_audio(limit=99999)),
    }


@app.post("/api/system/load-model")
async def load_model(
    model_id: str = Form(default="openbmb/VoxCPM2"),
    device: str = Form(default="auto"),
):
    """手动加载/重新加载模型"""
    try:
        if device == "auto":
            device = db.get_setting("recommended_device", "cpu")
        engine = get_engine(device=device, model_id=model_id)
        if not engine.is_loaded:
            engine.load_model(model_id)
        return {"status": "ok", "message": f"模型 {model_id} 加载成功"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============ API Routes: TTS ============

@app.post("/api/tts/generate")
def generate_tts(req: TTSRequestModel, background_tasks: BackgroundTasks):
    """生成语音"""
    engine = get_engine()
    if not engine.is_loaded:
        raise HTTPException(status_code=503, detail="模型未加载，请先加载模型")

    # 创建任务记录
    task_id = db.create_task(
        task_type="tts",
        input_text=req.text,
        control_instruction=req.control,
        voice_preset=req.voice_preset_id or "",
        params=req.model_dump(),
    )

    try:
        db.update_task_status(task_id, "processing")

        # 构建请求
        tts_req = TTSRequest(
            text=req.text,
            control=req.control,
            cfg_value=req.cfg_value,
            dit_steps=req.dit_steps,
            normalize=req.normalize,
            speed=req.speed,
            output_format=req.output_format,
            sample_rate=req.sample_rate,
        )

        # Wire direct reference audio from request
        if req.reference_audio:
            tts_req.reference_audio = req.reference_audio

        # 如果有预设音色，加载参数
        if req.voice_preset_id:
            preset = db.get_voice_preset(req.voice_preset_id)
            if preset:
                preset_params = json.loads(preset.get("params_json", "{}"))
                if preset.get("reference_audio_path"):
                    tts_req.reference_audio = preset["reference_audio_path"]
                    # 有参考音频时，清空控制指令以确保走纯克隆路径，保证音色一致
                    tts_req.control = ""
                elif "control" in preset_params:
                    tts_req.control = preset_params["control"]

        # 执行合成
        result = engine.generate(tts_req)

        # 保存音频记录
        db.save_audio_record(
            filename=Path(result.audio_path).name,
            filepath=result.audio_path,
            file_size=Path(result.audio_path).stat().st_size,
            duration_ms=result.duration_ms,
            sample_rate=result.sample_rate,
            fmt=req.output_format,
            task_id=task_id,
        )

        db.update_task_status(
            task_id, "completed",
            output_path=result.audio_path,
            duration_ms=result.duration_ms,
        )

        return TaskResponse(
            id=task_id,
            status="completed",
            audio_url=f"/api/audio/file/{Path(result.audio_path).name}",
            duration_ms=result.duration_ms,
            rtf=result.rtf,
            processing_time_ms=result.processing_time_ms,
        )

    except Exception as e:
        db.update_task_status(task_id, "failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tts/batch")
def batch_tts(
    file: UploadFile = File(...),
    control: str = Form(default=""),
    cfg_value: float = Form(default=2.0),
    dit_steps: int = Form(default=10),
    output_format: str = Form(default="wav"),
):
    """批量文本合成（上传TXT文件）"""
    engine = get_engine()
    if not engine.is_loaded:
        raise HTTPException(status_code=503, detail="模型未加载")

    content = file.file.read()
    text = content.decode("utf-8")

    # 按行分割，每行一个任务
    lines = [l.strip() for l in text.split("\n") if l.strip() and not l.strip().startswith("#")]

    if not lines:
        raise HTTPException(status_code=400, detail="文件中没有有效文本")

    results = []
    for i, line in enumerate(lines):
        task_id = db.create_task(
            task_type="batch_tts",
            input_text=line[:200],
            control_instruction=control,
            params={"index": i, "total": len(lines)},
        )
        try:
            db.update_task_status(task_id, "processing")
            tts_req = TTSRequest(
                text=line,
                control=control,
                cfg_value=cfg_value,
                dit_steps=dit_steps,
                output_format=output_format,
            )
            result = engine.generate(tts_req)

            db.save_audio_record(
                filename=Path(result.audio_path).name,
                filepath=result.audio_path,
                file_size=Path(result.audio_path).stat().st_size,
                duration_ms=result.duration_ms,
                fmt=output_format,
                task_id=task_id,
            )
            db.update_task_status(task_id, "completed", output_path=result.audio_path,
                                  duration_ms=result.duration_ms)
            results.append({"index": i, "task_id": task_id, "status": "completed",
                           "audio_url": f"/api/audio/file/{Path(result.audio_path).name}"})
        except Exception as e:
            db.update_task_status(task_id, "failed", error=str(e))
            results.append({"index": i, "task_id": task_id, "status": "failed", "error": str(e)})

    return {"total": len(lines), "results": results}


@app.post("/api/tts/stream")
def stream_tts(req: TTSRequestModel):
    """流式语音合成"""
    engine = get_engine()
    if not engine.is_loaded:
        raise HTTPException(status_code=503, detail="模型未加载")

    tts_req = TTSRequest(
        text=req.text,
        control=req.control,
        cfg_value=req.cfg_value,
        dit_steps=req.dit_steps,
        normalize=req.normalize,
        sample_rate=req.sample_rate,
    )

    def audio_generator():
        import numpy as np
        import struct
        import io

        # WAV header先占位
        sample_rate = req.sample_rate
        num_channels = 1
        bits_per_sample = 16
        header_size = 44

        yield b'\x00' * header_size  # 占位header

        total_bytes = 0
        for chunk in engine.generate_streaming(tts_req):
            pcm = (chunk * 32767).astype(np.int16)
            data = pcm.tobytes()
            total_bytes += len(data)
            yield data

        # 这里简化处理：实际场景可以使用 chunked transfer

    return StreamingResponse(
        audio_generator(),
        media_type="audio/wav",
        headers={"Content-Disposition": "attachment; filename=speech.wav"},
    )


# ============ API Routes: 音频管理 ============

@app.get("/api/audio/list")
async def list_audio_files(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    """获取音频文件列表"""
    files = db.list_audio(limit=limit, offset=offset)
    for f in files:
        f["audio_url"] = f"/api/audio/file/{Path(f['filepath']).name}"
        f["tags"] = json.loads(f.get("tags", "[]"))
    return {"files": files, "total": len(files)}


@app.get("/api/audio/file/{filename}")
async def serve_audio(filename: str):
    """提供音频文件下载/播放"""
    file_path = AUDIO_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="音频文件不存在")
    return FileResponse(str(file_path), media_type="audio/wav", filename=filename)


@app.delete("/api/audio/{audio_id}")
async def delete_audio_file(audio_id: str):
    """删除音频文件"""
    db.delete_audio(audio_id)
    return {"status": "ok"}


@app.put("/api/audio/{audio_id}/rename")
async def rename_audio_file(audio_id: str, new_name: str = Form(...)):
    """重命名音频"""
    db.rename_audio(audio_id, new_name)
    return {"status": "ok"}


@app.put("/api/audio/{audio_id}/tags")
async def update_audio_tags(audio_id: str, tags: str = Form(...)):
    """更新音频标签"""
    tag_list = json.loads(tags)
    db.tag_audio(audio_id, tag_list)
    return {"status": "ok"}


# ============ API Routes: 任务历史 ============

@app.get("/api/tasks")
async def list_tasks_api(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                         status: str = Query(None)):
    """获取任务列表"""
    tasks = db.list_tasks(limit=limit, offset=offset, status=status)
    for t in tasks:
        t["params"] = json.loads(t.get("params_json", "{}"))
    return {"tasks": tasks, "total": len(tasks)}


@app.get("/api/tasks/{task_id}")
async def get_task_api(task_id: str):
    """获取任务详情"""
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    task["params"] = json.loads(task.get("params_json", "{}"))
    return task


@app.delete("/api/tasks/{task_id}")
async def delete_task_api(task_id: str):
    """删除任务"""
    db.delete_task(task_id)
    return {"status": "ok"}


@app.post("/api/tasks/{task_id}/rerun")
async def rerun_task(task_id: str, background_tasks: BackgroundTasks):
    """用相同参数重新运行任务"""
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    params = json.loads(task.get("params_json", "{}"))
    new_req = TTSRequestModel(**{k: v for k, v in params.items() if k in TTSRequestModel.model_fields})
    return generate_tts(new_req, background_tasks)


# ============ API Routes: 音色预设 ============

@app.get("/api/voices")
async def list_voices():
    """获取音色预设列表"""
    presets = db.list_voice_presets()
    for p in presets:
        p["params"] = json.loads(p.get("params_json", "{}"))
        # Add reference audio URL if available
        if p.get("reference_audio_path"):
            ref_name = Path(p["reference_audio_path"]).name
            p["reference_audio_url"] = f"/api/uploads/{ref_name}"
        else:
            p["reference_audio_url"] = None
    return {"presets": presets}


@app.post("/api/voices")
async def create_voice(voice: VoicePresetModel):
    """创建音色预设"""
    preset_id = db.save_voice_preset(
        name=voice.name,
        description=voice.description,
        preset_type=voice.preset_type,
        reference_audio_path=voice.reference_audio_path,
        params=voice.params,
    )
    return {"id": preset_id, "status": "ok"}



class VoiceDesignRequest(BaseModel):
    name: str = Field(..., min_length=1, description="音色名称")
    description: str = Field("", description="音色描述")
    control: str = Field(..., min_length=1, description="音色控制指令")
    sample_text: str = Field("你好，欢迎使用语音合成平台。今天天气真不错。", description="示例文本")
    cfg_value: float = Field(2.0, ge=0.1, le=10.0)
    dit_steps: int = Field(10, ge=1, le=50)


@app.post("/api/voices/design")
def design_voice(req: VoiceDesignRequest):
    """声音设计：生成样本音频并保存为音色预设"""
    engine = get_engine()
    if not engine.is_loaded:
        raise HTTPException(status_code=503, detail="模型未加载")

    try:
        # Generate sample audio with control instructions
        tts_req = TTSRequest(
            text=req.sample_text,
            control=req.control,
            cfg_value=req.cfg_value,
            dit_steps=req.dit_steps,
        )
        result = engine.generate(tts_req)

        # Save the generated audio as permanent reference for this preset
        preset_id = str(uuid.uuid4())[:12]
        ref_filename = f"voice_preset_{preset_id}.wav"
        ref_dir = PLATFORM_ROOT / "data" / "uploads"
        ref_dir.mkdir(parents=True, exist_ok=True)
        ref_path = str(ref_dir / ref_filename)

        # Copy generated audio to uploads as the reference
        import shutil
        shutil.copy2(result.audio_path, ref_path)

        # Create preset in database
        db_preset_id = db.save_voice_preset(
            name=req.name,
            description=req.description,
            preset_type="designed",
            reference_audio_path=ref_path,
            params={"control": req.control},
        )

        return {
            "preset_id": db_preset_id,
            "name": req.name,
            "reference_audio_url": f"/api/uploads/{ref_filename}",
            "sample_audio_url": f"/api/audio/file/{Path(result.audio_path).name}",
            "duration_ms": result.duration_ms,
            "processing_time_ms": result.processing_time_ms,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/voices/{preset_id}/regenerate")
def regenerate_voice(preset_id: str, req: VoiceDesignRequest):
    """重新设计音色：用新的控制指令重新生成参考音频"""
    engine = get_engine()
    if not engine.is_loaded:
        raise HTTPException(status_code=503, detail="模型未加载")

    preset = db.get_voice_preset(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail="音色预设不存在")

    try:
        tts_req = TTSRequest(
            text=req.sample_text,
            control=req.control,
            cfg_value=req.cfg_value,
            dit_steps=req.dit_steps,
        )
        result = engine.generate(tts_req)

        # Save as new reference audio
        ref_filename = f"voice_preset_{preset_id}.wav"
        ref_path = str(PLATFORM_ROOT / "data" / "uploads" / ref_filename)

        import shutil
        shutil.copy2(result.audio_path, ref_path)

        # Update preset in database
        db.update_voice_preset_audio(preset_id, ref_path, {"control": req.control})

        return {
            "preset_id": preset_id,
            "reference_audio_url": f"/api/uploads/{ref_filename}",
            "sample_audio_url": f"/api/audio/file/{Path(result.audio_path).name}",
            "duration_ms": result.duration_ms,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/voices/{preset_id}")
async def delete_voice(preset_id: str):
    """删除音色预设"""
    db.delete_voice_preset(preset_id)
    return {"status": "ok"}


@app.post("/api/voices/{preset_id}/favorite")
async def toggle_voice_favorite(preset_id: str):
    """切换音色收藏"""
    db.toggle_favorite_preset(preset_id)
    return {"status": "ok"}


# ============ API Routes: 文件上传 ============

@app.post("/api/upload/audio")
async def upload_audio(file: UploadFile = File(...)):
    """上传参考音频文件"""
    suffix = Path(file.filename).suffix or ".wav"
    save_name = f"upload_{int(time.time()*1000)}{suffix}"
    save_path = UPLOAD_DIR / save_name

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return {
        "filename": save_name,
        "path": str(save_path),
        "size": len(content),
        "url": f"/api/uploads/{save_name}",
    }


@app.get("/api/uploads/{filename}")
async def serve_upload(filename: str):
    """提供上传文件访问"""
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(str(file_path))


# ============ API Routes: 模型管理 ============

@app.get("/api/models")
async def list_models():
    """列出可用模型及下载状态"""
    return {"models": list_available_models()}


@app.post("/api/models/download")
async def download_model_api(
    background_tasks: BackgroundTasks,
    model_id: str = Form(default="openbmb/VoxCPM2"),
):
    """下载模型（后台任务）"""
    background_tasks.add_task(download_model, model_id)
    return {"status": "downloading", "model_id": model_id}


# ============ API Routes: 批量下载 ============

@app.get("/api/audio/download-all")
async def download_all_audio():
    """打包下载所有音频文件"""
    import zipfile
    import io as bio
    import tempfile

    audio_files = db.list_audio(limit=99999)
    if not audio_files:
        raise HTTPException(status_code=404, detail="没有音频文件")

    # 创建临时zip文件
    zip_path = Path(tempfile.mktemp(suffix=".zip"))
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for af in audio_files:
            fp = Path(af["filepath"])
            if fp.exists():
                zf.write(str(fp), af["filename"])

    return FileResponse(
        str(zip_path),
        media_type="application/zip",
        filename="voxcpm_audio_all.zip",
        background=BackgroundTasks().add_task(lambda: zip_path.unlink(missing_ok=True)),
    )


# ============ 前端页面 ============

@app.get("/", response_class=HTMLResponse)
async def index():
    """主页面"""
    template_path = FRONTEND_DIR / "templates" / "index.html"
    if template_path.exists():
        return HTMLResponse(template_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>VoxCPM Platform</h1><p>前端页面尚未创建</p>")


# ============ 启动入口 ============

if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser(description="VoxCPM Platform Server")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口")
    parser.add_argument("--device", default="auto", help="推理设备")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


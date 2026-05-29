# VoxCPM Local Voice Synthesis Platform

基于 VoxCPM2 的完全本地化语音合成平台，所有数据处理均在本地完成。

## 快速开始

### Windows (一键启动)
```cmd
cd platform
start.bat
```

### Linux / macOS (一键启动)
```bash
cd platform
chmod +x start.sh
./start.sh
```

### Docker 部署
```bash
# 构建并启动
docker compose up -d

# 或手动构建
docker build -t voxcpm-platform .
docker run -p 8000:8000 -v ./platform/data:/app/platform/data voxcpm-platform
```

启动后访问: **http://localhost:8000**

## 功能特性

### 基础语音合成
- ✅ 30种语言 + 9种中文方言自动检测
- ✅ 48kHz 高保真音频输出 (WAV/MP3)
- ✅ 万字级长文本自动分段处理
- ✅ 流式合成与播放
- ✅ 语速可控 (0.5x-2.0x)

### 高级音色定制
- ✅ 文本描述音色设计（无需参考音频）
- ✅ 零样本语音克隆 (5-15秒参考音频)
- ✅ 可控风格克隆 (情感/节奏/语调)
- ✅ 极致保真克隆模式
- ✅ 自定义音色管理 (保存/复用/收藏)

### 平台化功能
- ✅ 批量文本处理 (TXT 文件上传)
- ✅ 批量音频打包下载 (ZIP)
- ✅ 本地音频管理 (预览/重命名/标签/删除)
- ✅ 任务历史记录 (一键重新生成)
- ✅ 局域网共享访问 (手机/平板可操作)
- ✅ 可视化 LoRA 微调界面
- ✅ 高级参数自定义 (CFG/扩散步数/采样率)

### 部署与硬件
- ✅ 自动硬件检测 (NVIDIA CUDA / Intel OpenVINO / Apple MPS / CPU)
- ✅ 一键启动脚本 (Windows/Linux/macOS)
- ✅ Docker 容器化部署
- ✅ 国内镜像自动下载模型 (HuggingFace镜像/ModelScope)
- ✅ 自动创建虚拟环境和依赖安装

## 项目结构

```
D:\daima\VoxCPM2\
├── platform/                    # 平台代码
│   ├── backend/
│   │   ├── api/
│   │   │   └── lora.py         # LoRA 微调 API
│   │   ├── core/
│   │   │   ├── hardware.py     # 硬件自动检测
│   │   │   ├── tts_engine.py   # TTS 推理引擎
│   │   │   └── model_manager.py # 模型下载管理
│   │   ├── db/
│   │   │   └── database.py     # SQLite 数据库
│   │   └── main.py             # FastAPI 主入口
│   ├── frontend/
│   │   └── templates/
│   │       └── index.html      # 响应式 Web UI
│   ├── data/                   # 本地数据存储
│   │   ├── audio/              # 生成的音频
│   │   ├── uploads/            # 上传文件
│   │   ├── models/             # 模型文件
│   │   └── lora/               # LoRA 检查点
│   ├── start.bat               # Windows 启动
│   ├── start.sh                # Linux/macOS 启动
│   └── requirements.txt
├── VoxCPM/                     # VoxCPM2 原始代码
├── Dockerfile                  # Docker 构建
└── docker-compose.yml          # Docker Compose
```

## API 接口

### 系统管理
- `GET  /api/system/hardware` — 硬件检测信息
- `GET  /api/system/status` — 系统状态
- `POST /api/system/load-model` — 加载/重载模型

### 语音合成
- `POST /api/tts/generate` — 单条文本合成
- `POST /api/tts/batch` — 批量文本合成
- `POST /api/tts/stream` — 流式合成

### 音频管理
- `GET  /api/audio/list` — 音频列表
- `GET  /api/audio/file/{name}` — 音频文件
- `DELETE /api/audio/{id}` — 删除音频
- `PUT  /api/audio/{id}/rename` — 重命名
- `PUT  /api/audio/{id}/tags` — 标签管理
- `GET  /api/audio/download-all` — 打包下载全部

### 任务历史
- `GET  /api/tasks` — 任务列表
- `GET  /api/tasks/{id}` — 任务详情
- `POST /api/tasks/{id}/rerun` — 重新运行
- `DELETE /api/tasks/{id}` — 删除任务

### 音色管理
- `GET  /api/voices` — 音色列表
- `POST /api/voices` — 创建音色
- `DELETE /api/voices/{id}` — 删除音色
- `POST /api/voices/{id}/favorite` — 收藏切换

### 模型管理
- `GET  /api/models` — 可用模型列表
- `POST /api/models/download` — 下载模型

### LoRA 微调
- `GET  /api/lora/status` — 训练状态
- `POST /api/lora/train` — 启动训练
- `POST /api/lora/stop` — 停止训练
- `GET  /api/lora/checkpoints` — 检查点列表
- `DELETE /api/lora/checkpoints/{name}` — 删除检查点

### 文件上传
- `POST /api/upload/audio` — 上传参考音频

## 硬件适配

| 硬件类型 | 最低要求 | 推荐配置 | 优化方案 |
|---------|---------|---------|---------|
| NVIDIA GPU | 显存 ≥5GB | 显存 ≥8GB | CUDA + Nano-vLLM |
| Intel CPU/iGPU | 内存 ≥8GB | 内存 ≥16GB | OpenVINO + INT8 |
| Apple Silicon | 统一内存 ≥16GB | 统一内存 ≥24GB | MPS 加速 |
| 纯 CPU | 内存 ≥8GB | 内存 ≥16GB | INT8 量化 |

## 隐私说明

- 所有数据处理均在本地完成
- 无任何云端数据上传
- 用户文本、音频保存在本地
- 平台无数据收集/上传逻辑

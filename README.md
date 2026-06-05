# VoxCPM2 本地语音合成平台

<p align="center">
  <a href="https://github.com/zhubaohe123/VoxCPM2"><img src="https://img.shields.io/badge/Open%20Source-Apache--2.0-blue" alt="Open Source"></a>
  <a href="https://github.com/zhubaohe123/VoxCPM2"><img src="https://img.shields.io/badge/Platform-VoxCPM2%20Local%20Speech%20Platform-brightgreen" alt="Platform"></a>
  <a href="https://github.com/zhubaohe123/VoxCPM2"><img src="https://img.shields.io/badge/Languages-30+-orange" alt="Languages"></a>
</p>

本项目是基于 **VoxCPM2** 的完整本地化语音合成平台，提供从模型管理、文本转语音、语音克隆、音色设计、批量处理到可视化微调的一体化能力。平台所有任务均在本地执行，适合对隐私、稳定性和可控性要求较高的个人与团队使用。

## 项目定位

`VoxCPM2` 在本仓库中的定位是一个 **生产可用的本地平台层**，重点解决三件事：

1. **降低使用门槛**：让 VoxCPM2 能力通过 Web 界面、脚本、API 三种方式快速落地  
2. **提升工程可维护性**：统一模型下载、任务记录、音频资产管理和参数管理  
3. **增强业务可扩展性**：支持音色管理、LoRA 微调、批量任务、流式合成、局域网共享等平台能力  

## 核心能力

### 1. 语音合成
- 支持 30 种语言与 9 种中文方言自动识别
- 输出 48kHz 高保真音频
- 支持长文本自动分段处理
- 支持流式合成与实时播放
- 支持语速调节（约 0.5x - 2.0x）

### 2. 音色能力
- 纯文本音色设计：仅通过自然语言描述生成新音色
- 零样本语音克隆：使用 5-15 秒参考音频
- 可控风格克隆：支持情感、节奏、语气、风格控制
- 极致保真克隆：结合参考音频与转录文本提升一致性
- 音色管理：支持创建、复用、收藏、删除预设音色

### 3. 平台能力
- 本地任务历史记录与一键重跑
- 批量 TXT 文本上传与批量合成
- 音频资产浏览、筛选、重命名、标签管理、打包下载
- 模型检测、下载、加载与状态监控
- LoRA 微调界面与检查点管理
- 局域网访问，可在多端使用
- Docker 一键部署

## 系统架构

```
platform/
  backend/
    main.py               # FastAPI 主入口
    api/                   # 业务接口
    core/                  # 硬件检测、推理引擎、模型管理
    db/                    # 本地任务与资产存储
  frontend/
    templates/index.html   # 页面主体
    static/                # 前端静态资源
  data/                    # 音频、任务、模型、微调数据
  start.bat / start.sh     # 本地启动脚本
VoxCPM/                    # VoxCPM2 上游代码与模型工程
Dockerfile                 # 容器构建
docker-compose.yml         # 容器编排
```

整体采用前后端一体化结构：
- 后端：`FastAPI + Uvicorn`
- 存储：本地文件系统 + SQLite
- 推理：对接 VoxCPM2 模型
- 部署：原生脚本或 Docker

## 适用场景

- 个人本地语音助手搭建
- 创作者音色实验与批量配音
- 企业内部语音能力测试
- 教育、科研场景下的 TTS 原型验证
- 对数据隐私敏感场景的私有化部署

## 快速开始

### Windows
```bash
cd platform
start.bat
```

### Linux / macOS
```bash
cd platform
chmod +x start.sh
./start.sh
```

### Docker
```bash
docker compose up -d
```

默认访问地址：
```bash
http://localhost:8000
```

## 接口概览

### 系统
- `GET /api/system/hardware`
- `GET /api/system/status`
- `POST /api/system/load-model`

### 语音合成
- `POST /api/tts/generate`
- `POST /api/tts/batch`
- `POST /api/tts/stream`

### 音频管理
- `GET /api/audio/list`
- `DELETE /api/audio/{id}`
- `PUT /api/audio/{id}/rename`
- `PUT /api/audio/{id}/tags`
- `GET /api/audio/download-all`

### 任务管理
- `GET /api/tasks`
- `POST /api/tasks/{id}/rerun`

### 音色管理
- `GET /api/voices`
- `POST /api/voices`
- `DELETE /api/{id}`

### 模型管理
- `GET /api/models`
- `POST /api/models/download`

### 微调
- `GET /api/lora/status`
- `POST /api/lora/train`
- `POST /api/lora/stop`
- `GET /api/lora/checkpoints`

## 硬件建议

| 场景 | 建议配置 |
|---|---|
| GPU 推理 | NVIDIA 显存 ≥ 8GB |
| 轻量推理 | 显存 ≥ 5GB |
| Apple Silicon | 统一内存 ≥ 16GB |
| CPU 推理 | 内存 ≥ 16GB |

## 开源说明

本项目以 **Apache License 2.0** 发布，属于正式开源项目，允许学习、修改、分发与商业使用（需遵守许可证条款）。

仓库中 `VoxCPM/` 目录保留了上游 VoxCPM 工程与许可证信息，相关代码许可证以该目录内 `LICENSE` 文件为准。  
本仓库主平台代码同样遵循开源路线，鼓励社区使用与二次开发。

## 免责声明

- 本项目主要用于技术研究、产品原型和本地语音应用验证
- 请在合法合规前提下使用语音克隆与生成能力
- 请勿将生成内容用于侵权、欺诈、冒充或违法场景
- 因使用本项目产生的任何风险由使用者自行承担

